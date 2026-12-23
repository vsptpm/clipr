"""Automatic caption placement from local picture measurements.

For each cue the module decodes the clip through the same layout filters the export uses, measures how
much detail, movement and face area lies under the caption box at each candidate caption position,
and picks the least obstructive one. It measures pixels. It does not recognise objects, diagrams or text.

It runs only when the caption position is "auto". A named position is a manual choice and is never changed.
"""
import math
import os
import subprocess
import time
import unicodedata
from pathlib import Path

from .caption_styles import PLACEMENTS, TEMPLATES, settings

VERSION = "caption-placement-v1"
WIDTH, HEIGHT = 1080, 1920
MARGIN_LEFT, MARGIN_RIGHT = 115, 170          # as in the ASS style
ANALYSIS = (270, 480)                         # analysed picture, one quarter of the output
RATE = 2.0                                    # analysed frames per output second
MAX_FRAMES = 720
# Candidate positions with a small preference, used only to break near-ties. The lower safe area is the
# convention for vertical video, the edges sit closer to platform controls, and the middle is usually the subject.
PRIOR = {"lower": 0.0, "lower-edge": 0.004, "upper": 0.006, "upper-edge": 0.008, "raised": 0.012,
         "dropped": 0.012, "middle": 0.016}
ORDER = tuple(PRIOR)
DETAIL_SCALE, MOTION_SCALE = 24.0, 24.0       # mean gradient and mean frame difference that count as fully busy
FACE_WEIGHT = 2.0
INDIFFERENT = 0.004                           # positions closer than this over the whole clip are not told apart
LEAVE_GAIN, LEAVE_RATIO = 0.03, 0.5           # the lower safe area is left only for this gain, or for half the obstruction
OBSTRUCTED = 0.10                             # a cue leaves the clip's position only above this cost,
RELIEF = 0.5                                  # and only for a position at most this share as obstructive and this much better
UPPER = ("upper", "upper-edge", "dropped", "middle")  # where a face or the subject usually is when the picture fills the canvas
HEADROOM = 0.5                                # hair and forehead above a detected face, as a share of its height
CLEAR_TOP = 600                               # a surrounded picture starting below this leaves the upper positions on backdrop


def text_width(text, size, bold):
    """Approximate rendered width. Wide scripts take a full em, Latin letters a little over half."""
    width = 0.0
    for char in text:
        if unicodedata.east_asian_width(char) in "WF":
            width += size
        elif char.isspace():
            width += size*0.3
        else:
            width += size*(0.6 if bold else 0.55)
    return width


def anchored(left, right, height, position):
    """A caption block of known size at a named position, in output pixels (left, top, right, bottom)."""
    align, margin = PLACEMENTS[position]
    if align == 2:
        return left, max(0, HEIGHT-margin-height), right, HEIGHT-margin
    return left, margin, right, min(HEIGHT, margin+height)


def rendered_sizes(clip, style, duration):
    """Measure each cue as the subtitle renderer draws it: (left, right, height) in output pixels.

    The captions are drawn alone on a black canvas with the export's own subtitle file, so wrapping and
    line count are exact. A cue that cannot be measured is None and falls back to the estimate in `box`.
    """
    import numpy as np
    from .media import video_filters
    from .workspace import workspace
    captions = clip["captions"]
    # LFA-012: an owned, marked folder (engine.workspace), swept later if this process is stopped mid-measurement.
    with workspace("captions") as work:
        appearance = dict(clip.get("captionAppearance") or {}, position=TEMPLATES[style["template"]]["position"])
        filters = video_filters(dict(captions=captions, captionAppearance=appearance, framing={"mode": "full-frame"}, output={}), work)
        filters = filters.replace(",fps=30", "")+f",scale={ANALYSIS[0]}:{ANALYSIS[1]}:flags=area,format=gray"
        result = subprocess.run(
            ["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i", f"color=black:s={WIDTH}x{HEIGHT}:r={RATE}:d={duration:.3f}",
             "-vf", filters, "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, cwd=work, timeout=300)
    if result.returncode:
        return [None]*len(captions)
    size = ANALYSIS[0]*ANALYSIS[1]
    count = len(result.stdout)//size
    frames = np.frombuffer(result.stdout, dtype=np.uint8, count=count*size).reshape(count, ANALYSIS[1], ANALYSIS[0])
    scale = WIDTH/ANALYSIS[0]
    pad = style["stroke"]+style["shadow"]+scale
    sizes = []
    for cue in captions:
        inside = [index for index in range(count) if cue["start"] <= index/RATE < cue["end"]]
        if not inside:
            inside = [index for index in (int((cue["start"]+cue["end"])/2*RATE),) if index < count]
        rows, columns = np.nonzero(np.max(frames[inside], axis=0) > 24) if inside and cue.get("textMode") != "overlay" else ((), ())
        if not len(rows):
            sizes.append(None)
            continue
        sizes.append((max(0.0, columns.min()*scale-pad), min(WIDTH, (columns.max()+1)*scale+pad),
                      (rows.max()+1-rows.min())*scale+2*pad))
    return sizes


def box(style, text, position):
    """Estimated area of a cue at a position when it cannot be measured. Errs on the large side."""
    size = style["size"]
    bold = style["template"] in ("bold", "dynamic")
    available = WIDTH-MARGIN_LEFT-MARGIN_RIGHT
    width = text_width(text, size, bold)
    lines = max(1, min(6, math.ceil(width/(available*0.9))))
    pad = style["stroke"]+style["shadow"]+10
    height = lines*size*1.2+2*pad
    span = min(available, width*1.05)+2*pad if lines == 1 else available+2*pad
    centre = MARGIN_LEFT+available/2
    left, right = max(0, centre-span/2), min(WIDTH, centre+span/2)
    align, margin = PLACEMENTS[position]
    if align == 2:
        bottom = HEIGHT-margin+pad
        return left, max(0, bottom-height), right, bottom
    top = margin-pad
    return left, top, right, min(HEIGHT, top+height)


def face_detector():
    """A frontal-face detector if one is installed locally. None otherwise, and faces are then not measured."""
    try:
        import cv2
    except ImportError:
        return None, "OpenCV unavailable"
    model = Path(os.getenv("CLIPR_FACE_MODEL", "models/face_detection_yunet_2026may.onnx"))
    if model.is_file():
        try:
            detector = cv2.FaceDetectorYN.create(str(model), "", ANALYSIS, 0.75, 0.3, 50)
        except cv2.error:
            return None, "YuNet face model could not be loaded"
        def detect(grey):
            _, faces = detector.detect(cv2.cvtColor(grey, cv2.COLOR_GRAY2BGR))
            return [] if faces is None else [tuple(float(value) for value in face[:4]) for face in faces]
        return detect, "yunet"
    cascade = Path(getattr(cv2, "data", None) and cv2.data.haarcascades or "")/"haarcascade_frontalface_default.xml"
    if cascade.is_file():
        classifier = cv2.CascadeClassifier(str(cascade))
        def detect(grey):
            return [tuple(float(value) for value in face) for face in classifier.detectMultiScale(grey, 1.1, 5, minSize=(36, 36))]
        return detect, "haar-cascade"
    return None, "No local face detector installed"


def sample(source, meta, clip, start, end, speed=1.0, rate=RATE):
    """Decode the clip as it will be laid out, small and grey. Returns frames and their output times."""
    import numpy as np
    from .media import INPUT, video_filters
    duration = (end-start)/speed
    rate = min(rate, MAX_FRAMES/max(duration, 0.001))
    layout = video_filters(dict(clip, captions=None, output={}), Path(".")).replace(",fps=30", "")
    # Frames are thinned before the layout runs, so only the analysed ones are scaled.
    filters = f"setpts=(PTS-STARTPTS)/{speed:.12f},fps={rate:.8f}:round=up,{layout},scale={ANALYSIS[0]}:{ANALYSIS[1]},format=gray"
    result = subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-threads", "2", "-ss", str(start), *INPUT, "-i", str(source), "-t", str(end-start),
         "-map", f"0:{meta['videoStream']}", "-an", "-vf", filters, "-f", "rawvideo", "-pix_fmt", "gray", "-"],
        capture_output=True, timeout=int(os.getenv("CLIPR_TIMEOUT_SECONDS", "900")))
    if result.returncode:
        raise ValueError(result.stderr.decode(errors="replace")[-300:] or "Frames could not be decoded")
    size = ANALYSIS[0]*ANALYSIS[1]
    count = len(result.stdout)//size
    frames = np.frombuffer(result.stdout, dtype=np.uint8, count=count*size).reshape(count, ANALYSIS[1], ANALYSIS[0])
    return frames, [index/rate for index in range(count)]


def neighbourhood(values, size=9):
    """Mean over a size x size neighbourhood, with edges repeated."""
    import numpy as np
    half = size//2
    padded = np.pad(values, half, mode="edge")
    total = np.cumsum(np.cumsum(padded, axis=0), axis=1)
    total = np.pad(total, ((1, 0), (1, 0)))
    return (total[size:, size:]-total[:-size, size:]-total[size:, :-size]+total[:-size, :-size])/(size*size)


def importance(frames, detect=None):
    """Per frame: picture detail plus movement, each from 0 to 1, and any face rectangles.

    Movement counts only where there is detail nearby. A blurred backdrop moves but shows nothing.
    """
    import numpy as np
    maps, faces = [], []
    previous = None
    for index, frame in enumerate(frames):
        grey = frame.astype(np.float32)
        detail = np.zeros_like(grey)
        detail[:, 1:] += np.abs(np.diff(grey, axis=1))
        detail[1:, :] += np.abs(np.diff(grey, axis=0))
        motion = np.zeros_like(grey) if previous is None else np.abs(grey-previous)
        previous = grey
        nearby = np.minimum(neighbourhood(detail)/(DETAIL_SCALE/4), 1.0)
        maps.append(np.minimum(detail/DETAIL_SCALE, 1.0)+np.minimum(motion/MOTION_SCALE, 1.0)*nearby)
        faces.append(detect(frame) if detect else [])
    return maps, faces


def picture_area(meta, clip):
    """Where the source picture sits on the canvas when the layout surrounds it, in analysis pixels.

    Blurred-fit and full-frame keep the whole picture and fill the rest with a backdrop or black. The backdrop
    is known to carry nothing, so it is never counted. Other layouts fill the canvas and return None.
    """
    if (clip.get("framing") or {}).get("mode") not in ("fit", "full-frame") or "width" not in meta:
        return None
    crop = clip.get("sourceCrop")
    width, height = (crop[0], crop[1]) if crop else (meta["width"], meta["height"])
    scale = min(WIDTH/width, HEIGHT/height)
    shown_width, shown_height = width*scale, height*scale
    left, top = (WIDTH-shown_width)/2, (HEIGHT-shown_height)/2
    ratio_x, ratio_y = ANALYSIS[0]/WIDTH, ANALYSIS[1]/HEIGHT
    return (int(left*ratio_x), int(top*ratio_y), math.ceil((left+shown_width)*ratio_x), math.ceil((top+shown_height)*ratio_y))


def cost(maps, faces, rectangle):
    """Mean importance under a caption box over the given frames, plus the largest share of it that a face fills."""
    scale_x, scale_y = ANALYSIS[0]/WIDTH, ANALYSIS[1]/HEIGHT
    left, top = int(rectangle[0]*scale_x), int(rectangle[1]*scale_y)
    right, bottom = max(left+1, math.ceil(rectangle[2]*scale_x)), max(top+1, math.ceil(rectangle[3]*scale_y))
    area = (right-left)*(bottom-top)
    busy = sum(float(item[top:bottom, left:right].mean()) for item in maps)/len(maps)/2
    covered = 0.0
    for found in faces:
        overlap = 0.0
        for x, y, width, height in found:
            # A face needs room around it: a tenth on each side and below, and the hair above it.
            x0, y0, x1, y1 = x-width*0.1, y-height*HEADROOM, x+width*1.1, y+height*1.1
            overlap += max(0.0, min(right, x1)-max(left, x0))*max(0.0, min(bottom, y1)-max(top, y0))
        covered = max(covered, min(1.0, overlap/area))
    return busy+FACE_WEIGHT*covered


def choose(cues, style, maps, faces, times, sizes=None, allowed=None):
    """Pick one position for the whole clip, then move single cues only where that position is obstructed.

    Deterministic. One position per clip keeps captions still. A cue moves only when the picture under it
    is busy and another position is at most half as busy, and neighbouring moved cues share a position.
    `allowed` limits the positions that may be chosen. The template's own position is always allowed.
    """
    default = TEMPLATES[style["template"]]["position"]
    names = [name for name in ORDER if allowed is None or name in allowed or name == default]
    measured = []
    for cue in cues:
        if cue.get("textMode") == "overlay":
            measured.append(None)
            continue
        inside = [index for index, at in enumerate(times) if cue["start"] <= at < cue["end"]]
        if not inside:
            middle = (cue["start"]+cue["end"])/2
            inside = [min(range(len(times)), key=lambda index: abs(times[index]-middle))]
        here = ([maps[index] for index in inside], [faces[index] for index in inside])
        known = sizes[len(measured)] if sizes else None
        area = (lambda name: anchored(*known, name)) if known else (lambda name: box(style, cue["text"], name))
        measured.append(dict(frames=len(inside), seconds=max(0.001, cue["end"]-cue["start"]), sized="rendered" if known else "estimated",
                             costs={name: round(cost(*here, area(name)), 4) for name in ORDER}))
    spoken = [item for item in measured if item]
    if not spoken:
        return measured, None
    total = sum(item["seconds"] for item in spoken)
    overall = {name: sum(item["costs"][name]*item["seconds"] for item in spoken)/total+PRIOR[name] for name in ORDER}
    base = min(names, key=lambda name: overall[name])
    raw = {name: overall[name]-PRIOR[name] for name in names}
    # The lower safe area is where viewers expect captions. Another position has to be clearly better.
    if base != ORDER[0] and raw[ORDER[0]]-raw[base] < LEAVE_GAIN and raw[base] > LEAVE_RATIO*raw[ORDER[0]]:
        base = ORDER[0]
    # Nothing to tell the positions apart: keep what the template would have done. A position with nothing at all
    # under it (backdrop, or a blank picture) is certain, so it still beats a template position that touches something.
    undecided = max(raw.values())-min(raw.values()) < INDIFFERENT and not (raw[default] > 0 and min(raw.values()) == 0)
    if undecided:
        base = default
    previous = None
    for item in spoken:
        costs = item["costs"]
        position = base
        if costs[base] >= OBSTRUCTED:
            relief = [name for name in names if costs[name] <= RELIEF*costs[base] and costs[base]-costs[name] >= OBSTRUCTED]
            if relief:
                position = previous if previous in relief else min(relief, key=lambda name: costs[name]+PRIOR[name])
        previous = position if position != base else None
        item.update(position=position, confidence="low" if undecided else "measured")
        del item["seconds"]
    # obstructed: even the chosen position has busy picture or a face under it. No clear area was found.
    return measured, dict(position=base, confidence="low" if undecided else "measured", obstructed=raw[base] >= OBSTRUCTED,
                          costs={name: round(value, 4) for name, value in overall.items()})


def for_clip(source, meta, clip, start, end, speed=1.0):
    """Placement for one highlight or one story segment. None unless its caption position is "auto".

    `clip` carries the resolved framing, the source crop and captions timed from the start of its output.
    On any failure every cue keeps the template's own position and the reason is reported.
    """
    captions = clip.get("captions") or []
    style = settings(clip.get("captionAppearance"))
    if style["position"] != "auto" or not captions:
        return None
    started = time.monotonic()
    default = TEMPLATES[style["template"]]["position"]
    result = dict(version=VERSION, mode="auto", fallbackPosition=default)
    try:
        frames, times = sample(source, meta, clip, float(start), float(end), float(speed))
        if not len(frames):
            raise ValueError("No frames decoded")
        detect, detector = face_detector()
        maps, faces = importance(frames, detect)
        area = picture_area(meta, clip)
        if area:
            import numpy as np
            keep = np.zeros(maps[0].shape, dtype=bool)
            keep[area[1]:area[3], area[0]:area[2]] = True
            maps = [np.where(keep, item, 0.0) for item in maps]
        sizes = rendered_sizes(clip, style, (float(end)-float(start))/float(speed))
        # Skin and hair are smooth, so detail and movement alone cannot see a face. Without a detector the
        # upper and middle positions are used only where the upper ones are known to lie on backdrop above the picture.
        clear = bool(area) and area[1]*HEIGHT/ANALYSIS[1] >= CLEAR_TOP
        allowed = None if detect or clear else [name for name in ORDER if name not in UPPER]
        cues, base = choose(captions, style, maps, faces, times, sizes, allowed)
        result.update(status="measured", base=base, faceDetector=detector, analysedFrames=len(frames),
                      considered=[name for name in ORDER if allowed is None or name in allowed or name == default])
    except (ImportError, OSError, ValueError, subprocess.TimeoutExpired) as exc:
        cues = [None if cue.get("textMode") == "overlay" else dict(position=default, confidence="none") for cue in captions]
        result.update(status="fallback", reason=str(exc)[:200])
    positions = [item and item["position"] for item in cues]
    spoken = [item for item in positions if item]
    result.update(cues=cues, positions=positions, changes=sum(a != b for a, b in zip(spoken, spoken[1:])),
                  lowConfidence=sum(bool(item) and item["confidence"] != "measured" for item in cues),
                  elapsedSeconds=round(time.monotonic()-started, 3))
    return result


def plan(source, meta, timeline, video_id=None):
    """Placement for a saved or draft timeline, computed exactly as the export computes it.

    Returns {"cues": [...]} for a highlight and {"segments": {id: [...]}} for a story. Each entry is a position
    name or None, in the order of the timeline's own cue list. Layouts that are only resolved during export
    (face tracking, automatic) are analysed as the blurred-fit layout and marked approximate.
    """
    from .media import letterbox
    from .captions import trim_cue
    from .timeline import story_mapping

    def resolved(framing, default):
        framing = framing or {"mode": default}
        if framing.get("mode") in ("track", "auto") and not framing.get("keyframes"):
            return {"mode": "fit"}, True
        return framing, False

    if "segments" not in timeline:
        start, end = timeline["startSeconds"], timeline["endSeconds"]
        framing, approximate = resolved(timeline.get("framing"), "center")
        clip = dict(timeline, framing=framing, sourceCrop=letterbox(source, meta, start, end))
        span = end-start
        kept = [(index, mapped) for index, cue in enumerate(timeline.get("captions") or [])
                if (mapped := trim_cue(cue, 0, span))]
        found = for_clip(source, meta, dict(clip, captions=[cue for _, cue in kept]), start, end)
        cues = [None]*len(timeline.get("captions") or [])
        for (index, _), position in zip(kept, found["positions"] if found else []):
            cues[index] = position
        return dict(cues=cues, approximate=approximate, placement=found)
    mapping = story_mapping(timeline, meta["duration"], video_id)
    segments, details, approximate = {}, {}, False
    for segment in timeline["segments"]:
        cut = mapping.cuts[segment["id"]]
        cues = segment.get("captions") or []
        positions = [None]*len(cues)
        if segment.get("captionsEnabled", True):
            kept = [(index, mapped) for index, cue in enumerate(cues) for mapped in cut.captions([cue])]
            framing, rough = resolved(segment.get("framing"), "full-frame")
            approximate = approximate or rough
            framed = dict(segment, output=timeline.get("output", {}), framing=cut.framing(framing),
                          captions=[cue for _, cue in kept],
                          sourceCrop=letterbox(source, meta, float(cut.source_start), float(cut.source_end)))
            found = for_clip(source, meta, framed, float(cut.source_start), float(cut.source_end), float(cut.speed))
            for (index, _), position in zip(kept, found["positions"] if found else []):
                positions[index] = position
            details[segment["id"]] = found
        segments[segment["id"]] = positions
    return dict(segments=segments, approximate=approximate, placement=details)
