"""Bounded per-shot framing for authorised excerpts, with explicit opt-in by the caller."""
import os
from pathlib import Path
from statistics import median
from subprocess import SubprocessError

from . import active_speaker, reframe


def plan(source, meta, index, start, end, model=None):
    if not 0 <= start < end <= meta["duration"] or end-start > 120:
        raise ValueError("Shot framing needs an excerpt up to 120 seconds")
    if not index.get("summary", {}).get("complete"):
        raise ValueError("Shot framing needs a complete shot index")
    shots = [shot for shot in index["shots"] if shot["startSeconds"] < end and shot["endSeconds"] > start]
    frame = index["summary"]["frameSeconds"]+.001
    if not shots or len(shots) > 32 or shots[0]["startSeconds"] > start+frame or shots[-1]["endSeconds"] < end-frame:
        raise ValueError("Shot framing needs bounded, contiguous coverage of the selection")
    model = Path(model or os.getenv("CLIPR_FACE_MODEL","models/face_detection_yunet_2026may.onnx"))
    rows = []
    for i, shot in enumerate(shots):
        a = start if i == 0 else shot["startSeconds"]
        b = end if i+1 == len(shots) else shots[i+1]["startSeconds"]
        span = dict(startSeconds=a, endSeconds=b)
        row = dict(span, framing={"mode":"fit"}, attribution="unknown")
        rows.append(row)
        if shot.get("black") or b-a < .75:
            row["reason"] = "black or short shot"
            continue
        split, samples = {}, []
        points, reason = reframe.track_faces(source, meta, span, two_subjects=split, model=model,
                                             allow_speaker=False, samples=samples)
        row["samples"] = samples
        if points and samples and median(box[3] for _, box in samples) >= .12:
            # Hold a stable crop if the face only moves across a small part of the available crop width.
            centres = [x for _, x in points]
            still_width = .2*min(1, (9/16)/(meta["width"]/meta["height"]))
            row["framing"] = (dict(mode="center", centre=median(centres)) if max(centres)-min(centres) <= still_width
                              else dict(mode="track", keyframes=points))
            continue
        row["reason"] = reason or "faces too small for a portrait crop"
        if split:
            row["framing"] = split
            if meta.get("hasAudio") and b-a >= 1.5:
                try:
                    held = active_speaker.crop_points(active_speaker.inspect(source, meta, span, model), a)
                except (ValueError, OSError, SubprocessError):
                    held = []
                if held:
                    row["framing"] = dict(mode="track", keyframes=held)
                    row["attribution"] = "experimental"
    return rows
