"""Per-shot group framing for people in landscape sources (RFM-006).

Automatic layout used to fall back to the whole picture (`fit`) for an entire clip as soon as a single face was not
visible in most samples. Vlogs cut between people, objects and scenery, so that fallback made people small even in
shots where a portrait crop would have held everyone. This module plans per shot instead:

- The clip is split at picture cuts. Each sample records every YuNet face box.
- A shot is cropped only when faces appear in at least half its samples and, in at least 80% of those, every face
  (with a margin) fits inside one 9:16 window. The crop is centred on the group, not on one face.
- Every other shot keeps the whole picture: shots without people, and groups too wide for a crop.

The renderer draws the crop and the whole-picture layout from the same frames and switches between them at shot
boundaries (`fitRanges`), so nothing is cut off in shots that cannot be cropped. Nothing here chooses who is speaking.
"""
import math
import os
import statistics
from pathlib import Path

from .media import INPUT, run
from .reframe import smooth

SIZE = 320
CUT_THRESHOLD = 52          # mean absolute thumbnail difference treated as a picture cut, as in reframe.track_faces
FACE_SHARE = 0.5            # a shot needs faces in at least this share of its samples
FIT_SHARE = 0.8             # and all faces inside one crop in at least this share of those samples
MARGIN = 0.35               # face widths added either side of the group, for hair and shoulders
MIN_FACE_HEIGHT = 0.04      # smaller detections (share of source height) are ignored as unreliable
MIN_CROP_SECONDS = 2.5      # shorter shots keep the whole picture: a brief crop flips the layout and can cut off someone
                            # facing away, whom face detection cannot see (RFM-008, Paalukachal sample)


def crop_width(meta):
    """Width of a 9:16 full-height crop as a share of the source width."""
    return min(1.0, (9/16)/(meta["width"]/meta["height"]))


def group_span(boxes):
    """Horizontal extent of all faces with a margin, as (left, right) shares of the source width."""
    pad = MARGIN*max(w for _, _, w, _ in boxes)
    return min(x for x, _, _, _ in boxes)-pad, max(x+w for x, _, w, _ in boxes)+pad


def shots_between(cuts, duration):
    edges = [0.0, *[c for c in cuts if 0 < c < duration], duration]
    return [(a, b) for a, b in zip(edges, edges[1:]) if b > a]


def plan(frames, cuts, duration, width):
    """Plan crop or whole picture per shot.

    frames: [(seconds, [(x, y, w, h), ...]), ...] for every sample, boxes as shares of the source picture.
    Returns a dict with `shots` (one row per shot) and, when at least one shot is cropped, a `framing` for the
    renderer: mode `track`, keyframes of the crop centre and the clip-relative `fitRanges` that keep the whole picture.
    """
    rows = []
    for a, b in shots_between(cuts, duration):
        samples = [(t, [box for box in boxes if box[3] >= MIN_FACE_HEIGHT]) for t, boxes in frames if a <= t < b]
        with_faces = [(t, boxes) for t, boxes in samples if boxes]
        fitting = []
        for t, boxes in with_faces:
            left, right = group_span(boxes)
            if right-left <= width:
                fitting.append((t, min(1-width/2, max(width/2, (left+right)/2))))
        fits = bool(samples) and len(with_faces) >= max(1, FACE_SHARE*len(samples)) and len(fitting) >= FIT_SHARE*len(with_faces)
        crop = fits and b-a >= MIN_CROP_SECONDS
        reason = ("no samples" if not samples else "no faces" if not with_faces else
                  "faces in too few samples" if len(with_faces) < FACE_SHARE*len(samples) else
                  "group wider than a portrait crop" if not fits else
                  "shot too short for a stable crop" if not crop else "group fits a portrait crop")
        rows.append(dict(startSeconds=a, endSeconds=b, samples=len(samples), faceSamples=len(with_faces),
                         fittingSamples=len(fitting), layout="crop" if crop else "fit", reason=reason,
                         centres=smooth(fitting) if crop else []))
    if not any(row["layout"] == "crop" for row in rows):
        return dict(shots=rows, framing=None)
    keyframes, fit_ranges = [], []
    held = next(row["centres"][0][1] for row in rows if row["centres"])
    for row in rows:
        a, b = row["startSeconds"], row["endSeconds"]
        if row["layout"] == "fit":
            if fit_ranges and math.isclose(fit_ranges[-1][1], a):
                fit_ranges[-1][1] = b
            else:
                fit_ranges.append([a, b])
            points = [(a, held)]
        else:
            points = [(a, row["centres"][0][1])]
            # About one keyframe a second keeps the crop expression short; the last sample is always kept.
            stride = max(1, round(len(row["centres"])/max(1, b-a)))
            points += [p for p in row["centres"][::stride] if p[0] > a]
            if row["centres"][-1][0] > points[-1][0]:
                points.append(row["centres"][-1])
            held = points[-1][1]
        if keyframes and a > keyframes[-1][0]+0.02:
            # Hold the previous position until just before the cut so the crop jumps at the cut, never pans across it.
            keyframes.append((a-0.01, keyframes[-1][1]))
        keyframes += [p for p in points if not keyframes or p[0] > keyframes[-1][0]]
    if len(keyframes) > 240:
        return dict(shots=rows, framing=None, reason="Too many camera cuts for stable automatic framing")
    framing = dict(mode="track", keyframes=[[round(t, 3), round(x, 6)] for t, x in keyframes])
    if fit_ranges:
        framing["fitRanges"] = [[round(a, 3), round(b, 3)] for a, b in fit_ranges]
    return dict(shots=rows, framing=framing)


def measure(frames, framing, meta, duration):
    """Face containment, face size and crop movement for this framing against whole-picture `fit`.

    Face height is the median detected face height as a share of the 1920-pixel output height. Containment counts
    samples with faces whose every face lies inside what the viewer sees. Under `fit` the whole picture is visible.
    """
    width = crop_width(meta)
    picture = min(1.0, (1080/1920)/(meta["width"]/meta["height"]))   # picture height share under fit
    points = framing.get("keyframes", []) if framing else []
    ranges = framing.get("fitRanges", []) if framing else []

    def centre(t):
        if not points:
            return 0.5
        if t <= points[0][0]:
            return points[0][1]
        for (a, x), (b, y) in zip(points, points[1:]):
            if t < b:
                return x+(y-x)*(t-a)/(b-a)
        return points[-1][1]

    faces, contained, heights_fit, heights_auto = 0, 0, [], []
    for t, boxes in frames:
        boxes = [box for box in boxes if box[3] >= MIN_FACE_HEIGHT]
        if not boxes:
            continue
        faces += 1
        heights_fit += [h*picture for *_, h in boxes]
        if not framing or any(a <= t < b for a, b in ranges):
            contained += 1
            heights_auto += [h*picture for *_, h in boxes]
            continue
        c = min(1-width/2, max(width/2, centre(t)))
        if all(c-width/2-0.002 <= x and x+w <= c+width/2+0.002 for x, _, w, _ in boxes):   # rounding at picture edges
            contained += 1
        heights_auto += [h for *_, h in boxes]
    speeds = [abs(y-x)/(b-a) for (a, x), (b, y) in zip(points, points[1:]) if b-a > 0.05]
    return dict(faceSamples=faces, containedSamples=contained,
                medianFaceHeightFit=statistics.median(heights_fit) if heights_fit else None,
                medianFaceHeight=statistics.median(heights_auto) if heights_auto else None,
                croppedSeconds=round(duration-sum(b-a for a, b in ranges), 3) if framing else 0.0,
                maxCropSpeed=max(speeds, default=None))


def sample(source, meta, clip, model=None, fps=None):
    """Every-face samples and picture cuts for one clip, from YuNet on CPU. Returns (frames, cuts, error)."""
    try:
        import cv2
        import numpy as np
    except ImportError:
        return [], [], "OpenCV unavailable"
    model = Path(model or os.getenv("CLIPR_FACE_MODEL", "models/face_detection_yunet_2026may.onnx"))
    if not model.is_file():
        return [], [], "YuNet face model unavailable"
    try:
        detector = cv2.FaceDetectorYN.create(str(model), "", (SIZE, SIZE), 0.75, 0.3, 50)
    except cv2.error:
        return [], [], "YuNet face model could not be loaded"
    duration = clip["endSeconds"]-clip["startSeconds"]
    configured = fps or float(os.getenv("CLIPR_TRACK_FPS", "4"))
    if not math.isfinite(configured) or not 1 <= configured <= 8:
        raise ValueError("CLIPR_TRACK_FPS must be between 1 and 8")
    fps = min(configured, 240/duration)
    cv2.setNumThreads(1)
    raw = run(["ffmpeg", "-nostdin", "-v", "error", "-ss", str(clip["startSeconds"]), *INPUT, "-i", str(source),
               "-t", str(duration), "-map", f"0:{meta['videoStream']}", "-filter_threads", "1",
               "-vf", f"fps={fps:.8f},scale={SIZE}:{SIZE}:force_original_aspect_ratio=decrease,"
               f"pad={SIZE}:{SIZE}:(ow-iw)/2:(oh-ih)/2,format=bgr24", "-threads", "1",
               "-f", "rawvideo", "-pix_fmt", "bgr24", "-"])
    size = SIZE*SIZE*3
    picture_width = min(SIZE, SIZE*meta["width"]/meta["height"])
    picture_height = min(SIZE, SIZE*meta["height"]/meta["width"])
    left, top = (SIZE-picture_width)/2, (SIZE-picture_height)/2
    frames, cuts, last = [], [], None
    for i in range(len(raw)//size):
        frame = np.frombuffer(raw, dtype=np.uint8, count=size, offset=i*size).reshape(SIZE, SIZE, 3)
        thumbnail = frame[::16, ::16].astype(np.int16)
        if last is not None and np.mean(np.abs(thumbnail-last)) > CUT_THRESHOLD:
            cuts.append(i/fps)
        last = thumbnail
        try:
            _, faces = detector.detect(frame)
        except cv2.error:
            return [], [], "YuNet inference unavailable"
        boxes = [] if faces is None else [
            (float((x-left)/picture_width), float((y-top)/picture_height),
             float(w/picture_width), float(h/picture_height)) for x, y, w, h, *_ in faces]
        frames.append((i/fps, [kept for box in boxes if (kept := inside(box))]))
    return frames, cuts, None


def inside(box):
    """Clamp a face box to the picture. A face cut by the frame edge still marks a person who must stay in view
    (RFM-007: dropping such boxes centred a crop on one person and cut off a second at the edge). Boxes mostly
    outside the picture are discarded."""
    x, y, w, h = box
    if w <= 0 or h <= 0:
        return None
    left, top, right, bottom = max(0.0, x), max(0.0, y), min(1.0, x+w), min(1.0, y+h)
    if (right-left) < 0.5*w or (bottom-top) < 0.5*h:
        return None
    return (left, top, right-left, bottom-top)


def frame(source, meta, clip, model=None):
    """Plan group framing for one clip. Returns (framing or None, report)."""
    frames, cuts, error = sample(source, meta, clip, model)
    if error:
        return None, dict(reason=error)
    duration = clip["endSeconds"]-clip["startSeconds"]
    cut_source = "thumbnail-difference"
    try:
        # The cached shot index finds cuts inside one room that the coarse thumbnail difference misses.
        from . import shot_index
        index = shot_index.load(Path(source))
        if index.get("summary", {}).get("complete"):
            cuts = [shot["startSeconds"]-clip["startSeconds"] for shot in index["shots"]
                    if clip["startSeconds"] < shot["startSeconds"] < clip["endSeconds"]]
            cut_source = "shot-index"
    except (ValueError, OSError, RuntimeError):
        pass
    result = plan(frames, cuts, duration, crop_width(meta))
    report = dict(cutSource=cut_source, shots=[{k: v for k, v in row.items() if k != "centres"} for row in result["shots"]],
                  reason=result.get("reason"), measures=measure(frames, result["framing"], meta, duration))
    return result["framing"], report
