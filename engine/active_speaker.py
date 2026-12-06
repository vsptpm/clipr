"""Experimental CPU speaker framing from YuNet, picture motion and timestamped PCM.

Independently implemented after studying OpenShorts' MIT-licensed speaker scorer.
"""
from fractions import Fraction
import math
import re
from statistics import median
import subprocess

from .media import INPUT


WINDOW = 0.5
RATE = 16000
ACTIVITY_FLOOR = 2.5
MIN_MARGIN = 0.35


def winner(activity, level):
    """A pair must have two valid scores and audible PCM. Ambiguous motion abstains."""
    if activity is None or level is None or not math.isfinite(level) or level < 0.008:
        return None
    left, right = activity
    if max(left, right) < ACTIVITY_FLOOR or min(left, right) >= ACTIVITY_FLOOR:
        return None
    if abs(left-right) < MIN_MARGIN*(left+right):
        return None
    return int(right > left)


def hold(votes, minimum=3):
    """Unknown windows may hold a stable crop but break the challenger streak."""
    current = pending = None
    count = 0
    for vote in votes:
        if vote is None or vote == current:
            pending, count = None, 0
        elif vote == pending:
            count += 1
        else:
            pending, count = vote, 1
        if count >= minimum:
            current, pending, count = pending, None, 0
        yield current


def decode(source, meta, start, end):
    """Keep the original presentation clock after seeking. Anchor PCM to the clip start."""
    import numpy as np

    width = 320
    height = max(2, 2*round(width*meta["height"]/meta["width"]/2))
    if height > 576:
        raise ValueError("Picture dimensions exceed the speaker probe budget")
    command = ["ffmpeg", "-nostdin", "-v", "info", "-filter_threads", "1", "-threads", "1",
               "-ss", str(start), "-copyts", "-start_at_zero", *INPUT, "-i", str(source)]
    graph = (f"trim=start={start}:end={end},select='isnan(prev_selected_t)+gte(t-prev_selected_t,0.115)',"
             f"scale={width}:{height},format=gray,showinfo")
    video = subprocess.run([*command, "-map", f"0:{meta['videoStream']}", "-an", "-vf", graph,
                            "-fps_mode", "passthrough", "-threads", "1", "-f", "rawvideo", "-"],
                           capture_output=True, timeout=90, check=True)
    log = video.stderr.decode(errors="replace")
    base = re.search(r"config in time_base: (\d+/\d+)", log)
    stamps = re.findall(r"\bn:\s*\d+\s+pts:\s*(-?\d+)\s+pts_time:", log)
    frames = np.frombuffer(video.stdout, dtype=np.uint8).reshape(-1, height, width)
    if not base or len(stamps) != len(frames) or not stamps:
        raise ValueError("Missing or inconsistent picture timestamps")
    clock = Fraction(base[1])
    times = [float(int(pts)*clock) for pts in stamps]
    if (abs(times[0]-start) > 0.5 or end-times[-1] > 0.5
            or any(b <= a for a, b in zip(times, times[1:]))):
        raise ValueError("Picture timestamps do not match the requested clip")
    audio_filter = (f"atrim=start={start}:end={end},asetpts=PTS-({start})/TB,"
                    f"aresample={RATE}:async=1:first_pts=0")
    audio = subprocess.run([*command, "-map", "0:a:0", "-vn", "-af", audio_filter,
                            "-ac", "1", "-ar", str(RATE), "-f", "f32le", "-"],
                           capture_output=True, timeout=90)
    pcm = np.frombuffer(audio.stdout, dtype="<f4") if audio.returncode == 0 else None
    return zip(times, frames), pcm


def face_pair(detector, frame):
    import cv2

    height, width = frame.shape
    _, faces = detector.detect(cv2.cvtColor(frame, cv2.COLOR_GRAY2BGR))
    if faces is None or len(faces) != 2:
        return None
    pair = []
    for row in sorted(faces, key=lambda value: value[0]+value[2]/2):
        x, y, w, h = (float(v) for v in row[:4])
        mx, my = (float(row[10]+row[12])/2, float(row[11]+row[13])/2)
        mouth_width = abs(float(row[12]-row[10]))
        if not (row[14] >= 0.8 and w >= 24 and h >= 24 and 0 <= x < x+w <= width
                and 0 <= y < y+h <= height and x < mx < x+w and y+h*0.45 < my < y+h
                and mouth_width >= w*0.15):
            return None
        left, right = round(mx-w*0.25), round(mx+w*0.25)
        top, bottom = round(my-h*0.11), round(my+h*0.11)
        if not (x <= left < right <= x+w and y <= top < bottom <= y+h):
            return None
        mouth = cv2.resize(frame[top:bottom, left:right], (24, 12)).astype("int16")
        upper = cv2.resize(frame[round(y+h*0.20):round(y+h*0.42), left:right], (24, 12)).astype("int16")
        pair.append((x+w/2, my, w, h, mouth, upper))
    return pair if pair[1][0]-pair[0][0] >= width*0.22 else None


def analyse(frames, pcm, detector, start, end):
    """Measure the same half-second intervals in picture PTS and audio samples."""
    import numpy as np

    shots = []
    previous = None
    for stamp, frame in frames:
        pair = face_pair(detector, frame)
        thumbnail = frame[::12, ::12].astype("int16")
        if previous is None or stamp-previous[0] > 0.28 or np.mean(np.abs(thumbnail-previous[1])) > 36:
            shots.append(dict(start=stamp, windows={}, centre={}))
            previous = None
        shot = shots[-1]
        bucket = int((stamp-shot["start"])/WINDOW)
        window = shot["windows"].setdefault(bucket, [])
        centres = shot["centre"].setdefault(bucket, [])
        if previous is None or pair is None or previous[2] is None:
            if pair is None:
                window.append(None)
        else:
            old = previous[2]
            stable = all(abs(a[0]-b[0]) <= b[2]*0.2 and abs(a[1]-b[1]) <= b[3]*0.2
                         and 0.8 <= a[2]/b[2] <= 1.25 and 0.8 <= a[3]/b[3] <= 1.25 for a, b in zip(pair, old))
            if stable and int((previous[0]-shot["start"])/WINDOW) == bucket:
                window.append([max(0, np.mean(np.abs(a[4]-b[4]))-np.mean(np.abs(a[5]-b[5])))
                               for a, b in zip(pair, old)])
                centres.append([a[0]/frame.shape[1] for a in pair])
            elif not stable:
                window.append(None)
        previous = stamp, thumbnail, pair

    for i, shot in enumerate(shots):
        stop = shots[i+1]["start"] if i+1 < len(shots) else end
        shot["end"] = stop
        votes, centres = [], []
        for bucket, samples in shot.pop("windows").items():
            lo = shot["start"]+bucket*WINDOW
            hi = min(lo+WINDOW, stop)
            a, b = round((lo-start)*RATE), round((hi-start)*RATE)
            level = None if pcm is None or not 0 <= a < b <= len(pcm) else float(np.sqrt(np.mean(pcm[a:b]**2)))
            activity = np.median(samples, axis=0) if len(samples) >= 2 and all(s is not None for s in samples) else None
            votes.append(winner(activity, level))
            available = shot["centre"][bucket]
            centres.append(np.median(available, axis=0).tolist() if available else None)
        shot.update(votes=votes, held=list(hold(votes)), centres=centres)
        del shot["centre"]
    return shots


def crop_points(shots, start):
    """Use stable holds in a verified pair. An unresolved shot keeps the existing layout."""
    if not shots or any(not any(v is not None for v in shot["held"]) for shot in shots):
        return []
    points = []
    for shot in shots:
        pairs = [pair for pair in shot["centres"] if pair is not None]
        stable = [median(side) for side in zip(*pairs)]
        if any(abs(x-y) > 0.08 for pair in pairs for x, y in zip(pair, stable)):
            return []
        first = next(i for i, vote in enumerate(shot["held"]) if vote is not None)
        # No retroactive selection during the unconfirmed lead-in.
        if first*WINDOW > 1.0:
            return []
        position = sum(stable)/2
        at = max(0.0, shot["start"]-start)
        if points and at > points[-1][0]+0.001:
            points.append((at-0.001, points[-1][1]))
        points.append((at, position))
        for i, (held, vote) in enumerate(zip(shot["held"], shot["votes"])):
            if held is None or held != vote:
                continue
            updated = stable[held]
            if abs(updated-position) > 0.025:
                stamp = at+i*WINDOW
                points.extend(((stamp-0.001, position), (stamp, updated)))
                position = updated
    return points if len(points) <= 240 else []


def inspect(source, meta, clip, model):
    import cv2

    start, end = clip["startSeconds"], clip["endSeconds"]
    frames, pcm = decode(source, meta, start, end)
    detector = cv2.FaceDetectorYN.create(str(model), "", (320, 320), 0.8, 0.3, 50)
    detector.setInputSize((320, max(2, 2*round(160*meta["height"]/meta["width"]))))
    return analyse(frames, pcm, detector, start, end)
