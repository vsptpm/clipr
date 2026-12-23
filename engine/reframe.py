"""Estimate a stable horizontal portrait crop from single-face samples."""
import math
import os
import statistics
import subprocess
from pathlib import Path

from .media import INPUT, run


def smooth(samples, window=5):
    baseline = [position for _,position in samples]
    half = window//2
    medians = [statistics.median(baseline[max(0,i-half):i+half+1]) for i in range(len(baseline))]
    result = []
    for (seconds,_),position in zip(samples,medians):
        if result:
            previous_time,previous_position = result[-1]
            max_step = 0.25*(seconds-previous_time)
            position = min(previous_position+max_step,max(previous_position-max_step,position))
        result.append((seconds,position))
    return result


PARTIAL = "A single face was followed for part of the clip; the rest shows the whole picture"


def partial_track(found, scene_cuts, duration, fps, max_gap):
    """Follow one face where there is one (RFM-016). `found` holds (seconds, centre) samples with exactly one face.
    Samples closer together than `max_gap` and not separated by a picture cut form a stretch; stretches shorter than
    a second are ignored. Returns (keyframes, whole-picture ranges), both clip-relative, or ([], []) when no stretch
    is long enough to follow. The ranges are the parts of the clip outside every stretch."""
    step = 1/fps
    runs = []
    for sample in found:
        last = runs[-1][-1][0] if runs else None
        if runs and sample[0]-last<=max_gap and not any(last<cut<=sample[0] for cut in scene_cuts):
            runs[-1].append(sample)
        else:
            runs.append([sample])

    def edge(at, direction):
        # A picture cut next to the stretch is its true edge; otherwise the face appeared or left between two samples.
        # A cut exactly two samples away counts (RFM-022): sample and cut times are separate divisions by the
        # sampling rate, so without the margin the comparison missed it at rates that are not a power of two.
        reach = 2*step+1e-6
        cuts = [cut for cut in scene_cuts if (at-reach<=cut<=at if direction<0 else at<cut<=at+reach)]
        if cuts:
            return max(cuts) if direction<0 else min(cuts)
        if direction<0:
            return 0 if at<=1.5*step else at-step/2
        return duration if at>=duration-1.5*step else at+step/2

    stride = max(1,round(fps))
    keyframes = []
    ranges = []
    covered = 0
    for run in runs:
        if run[-1][0]-run[0][0]<1:
            continue
        start = max(covered,edge(run[0][0],-1))
        end = min(duration,max(start,edge(run[-1][0],1)))
        if start-covered>=0.2:
            ranges.append([round(covered,3),round(start,3)])
        stable = smooth(run)
        if keyframes:
            # Hold each stretch's own position up to its edge, so no pan from the other stretch shows.
            hold = start-0.01
            if hold>keyframes[-1][0]:
                keyframes.append((hold,keyframes[-1][1]))
            if keyframes[-1][0]<start<stable[0][0]:
                keyframes.append((start,stable[0][1]))
        keyframes.extend(stable[::stride])
        if keyframes[-1]!=stable[-1]:
            keyframes.append(stable[-1])
        covered = end
    if not keyframes:
        return [],[]
    if duration-covered>=0.2:
        ranges.append([round(covered,3),round(duration,3)])
    if len(keyframes)>240 or len(ranges)>120:
        return [],[]
    return keyframes,ranges


def track_faces(source, meta, clip, *, two_subjects=None, model=None, allow_speaker=True, samples=None, gaps=None):
    """Keyframes that keep one face in a portrait crop. Without `gaps` the face must be present for the whole clip.
    With `gaps` (a list) a clip where the face is present only some of the time is still followed there, and the list
    receives the clip-relative ranges that should show the whole picture instead (RFM-016)."""
    try:
        import cv2
        import numpy as np
    except ImportError:
        return [],"OpenCV unavailable"
    model = model or Path(os.getenv("CLIPR_FACE_MODEL","models/face_detection_yunet_2026may.onnx"))
    if not model.is_file():
        return [],"YuNet face model unavailable"
    try:
        detector = cv2.FaceDetectorYN.create(str(model),"",(320,320),0.75,0.3,50)
    except cv2.error:
        return [],"YuNet face model could not be loaded"
    duration = clip["endSeconds"]-clip["startSeconds"]
    if (allow_speaker and two_subjects is not None and os.getenv("CLIPR_ACTIVE_SPEAKER") == "1"
            and meta.get("hasAudio") and 1.5 <= duration <= 120):
        from . import active_speaker

        try:
            cv2.setNumThreads(1)
            shots = active_speaker.inspect(source, meta, clip, model)
            speaker_points = active_speaker.crop_points(shots, clip["startSeconds"])
        except (ValueError, OSError, subprocess.SubprocessError, cv2.error):
            speaker_points = []
        if speaker_points:
            return speaker_points, None
    configured_fps = float(os.getenv("CLIPR_TRACK_FPS","4"))
    if not math.isfinite(configured_fps) or not 1<=configured_fps<=8:
        raise ValueError("CLIPR_TRACK_FPS must be between 1 and 8")
    fps = min(configured_fps,240/duration)
    cv2.setNumThreads(1)
    frames = run(["ffmpeg","-nostdin","-v","error","-ss",str(clip["startSeconds"]),
                  *INPUT,"-i",str(source),"-t",str(duration),"-map",f"0:{meta['videoStream']}",
                  "-filter_threads","1","-vf",f"fps={fps:.8f},scale=320:320:force_original_aspect_ratio=decrease,"
                  "pad=320:320:(ow-iw)/2:(oh-ih)/2,format=bgr24","-threads","1",
                  "-f","rawvideo","-pix_fmt","bgr24","-"])
    size = 320*320*3
    picture_width = min(320,320*meta["width"]/meta["height"])
    left = (320-picture_width)/2
    picture_height = min(320,320*meta["height"]/meta["width"])
    top = (320-picture_height)/2
    found = []
    pairs = []
    scene_cuts = []
    last_thumbnail = None
    for i in range(len(frames)//size):
        frame = np.frombuffer(frames,dtype=np.uint8,count=size,offset=i*size).reshape(320,320,3)
        thumbnail = frame[::16,::16].astype(np.int16)
        if last_thumbnail is not None and np.mean(np.abs(thumbnail-last_thumbnail))>52:
            scene_cuts.append(i/fps)
        last_thumbnail = thumbnail
        try:
            _,faces = detector.detect(frame)
        except cv2.error:
            return [],"YuNet inference unavailable"
        if faces is None:
            continue
        if samples is not None:
            boxes = [(float((x-left)/picture_width),float((y-top)/picture_height),
                      float(w/picture_width),float(h/picture_height)) for x,y,w,h,*_ in faces]
            valid = [0 <= x < x+w <= 1 and 0 <= y < y+h <= 1 for x,y,w,h in boxes]
            samples.extend((i/fps, box) for box, keep in zip(boxes,valid) if keep)
            faces = faces[valid]
        if len(faces)==2:
            centres = sorted(float((face[0]+face[2]/2-left)/picture_width) for face in faces)
            if 0<=centres[0]<centres[1]<=1 and centres[1]-centres[0]>=0.22:
                pairs.append(centres)
        if len(faces)!=1:
            continue
        x,_,width,_ = faces[0][:4]
        centre = float((x+width/2-left)/picture_width)
        if 0<=centre<=1:
            found.append((i/fps,centre))
    max_gap = max(1.5,2/fps)
    times = [0,*(t for t,_ in found),duration]
    if two_subjects is not None and len(pairs)>=max(3,len(frames)//size*0.7) and not scene_cuts:
        left_centre,right_centre = map(statistics.median,zip(*pairs))
        if all(abs(a-left_centre)<=0.12 and abs(b-right_centre)<=0.12 for a,b in pairs):
            two_subjects.update(mode="split",left=left_centre,right=right_centre)
    if len(found)<max(2,len(frames)//size*0.6) or any(b-a>max_gap for a,b in zip(times,times[1:])):
        if gaps is not None:
            keyframes,ranges = partial_track(found,scene_cuts,duration,fps,max_gap)
            if keyframes:
                gaps.extend(ranges)
                return keyframes,PARTIAL if ranges else None
        return [],"Insufficient single-face coverage"
    # One keyframe per second keeps the FFmpeg crop expression small.
    stride = max(1,round(fps))
    keyframes = []
    for a,b in zip([0,*scene_cuts],[*scene_cuts,duration+1]):
        stable = smooth([(t,x) for t,x in found if a<=t<b])
        if not stable:
            continue
        if a and keyframes:
            boundary = a-min(0.01,(a-keyframes[-1][0])/2)
            if boundary>keyframes[-1][0]:
                keyframes.append((boundary,keyframes[-1][1]))
            if a<stable[0][0]:
                keyframes.append((a,stable[0][1]))
        keyframes.extend(stable[::stride])
        if keyframes[-1]!=stable[-1]:
            keyframes.append(stable[-1])
    if len(keyframes)>240:
        return [],"Too many camera cuts for stable automatic framing"
    return keyframes,None


def crop_expression(points):
    """Piecewise-linear normalized face centre, expressed in crop-filter seconds."""
    for i,(t,x) in enumerate(points):
        if type(t) not in (int,float) or not math.isfinite(t) or t<0 or not 0<=x<=1 or (i and t<=points[i-1][0]):
            raise ValueError("Invalid crop keyframes")
    result = f"{points[-1][1]:.6f}"
    for (a,x),(b,y) in reversed(list(zip(points,points[1:]))):
        result = f"if(lt(t,{b:.6f}),{x:.6f}+({y-x:.6f})*(max(t,{a:.6f})-{a:.6f})/{b-a:.6f},{result})"
    return f"clip(iw*({result})-ow/2,0,iw-ow)"
