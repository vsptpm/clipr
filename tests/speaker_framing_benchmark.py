"""Measure existing framing and the speaker experiment on an annotated local source."""
import argparse
from bisect import bisect_right
import hashlib
import json
import os
from pathlib import Path
import statistics
import subprocess
import tempfile
import time
from unittest.mock import patch

from engine import active_speaker, media, reframe


def centre_at(points, seconds):
    i = bisect_right([t for t, _ in points], seconds)
    if i == 0:
        return points[0][1]
    if i == len(points):
        return points[-1][1]
    a, x = points[i-1]
    b, y = points[i]
    return x+(y-x)*(seconds-a)/(b-a)


def visible(box, centres, source_aspect, output_aspect, headroom):
    x, y, w, h = box
    width, height = min(1, output_aspect/source_aspect), min(1, source_aspect/output_aspect)
    top = (1-height)*headroom
    return any(left <= x and x+w <= left+width and top <= y and y+h <= top+height
               for left in (max(0, min(1-width, centre-width/2)) for centre in centres))


def evaluate(clip, shape, layouts, shots):
    start = clip["excerptStart"]
    source_aspect = shape["width"]/shape["height"]
    turns = clip["turns"]
    faces = {}
    for row in clip["faces"]:
        faces.setdefault(row["seconds"], {})[row["speaker"]] = row["xywh"]
    # Use only human-sampled frames. Missing picture and off-screen speech are separate denominators.
    samples, offscreen, attribution, switches = [], [], [], []
    previous = None
    for at, boxes in sorted(faces.items()):
        speech = next((t["speaker"] for t in turns if t["start"] <= at < t["end"]), "unknown")
        here = at-start
        shot = next((s for s in shots if s["start"] <= here < s["end"]), None)
        ready = shot["held"][min(len(shot["held"])-1, int((here-shot["start"])/active_speaker.WINDOW))] if shot else None
        pair = sorted(boxes, key=lambda key: boxes[key][0]+boxes[key][2]/2)
        predicted = pair[ready] if ready is not None and len(pair) == 2 else None
        if speech == "offscreen" or speech in ("a", "b") and speech not in boxes:
            offscreen.append(ready)
        if speech not in boxes:
            continue
        output = {}
        for name, (points, split) in layouts.items():
            centres = [split["left"], split["right"]] if split else [centre_at(points, here) if points else 0.5]
            output[name] = visible(boxes[speech], centres, source_aspect, 1080/(960 if split else 1920), 0.4 if split else 0.5)
        samples.append((at, speech, output))
        if len(pair) == 2:
            attribution.append(predicted == speech if predicted else None)
        if previous and predicted and previous[2] and predicted != previous[2]:
            before, earlier_speech, _, earlier_shot = previous
            if earlier_speech == speech and earlier_shot is shot and not any(before < cut <= at for cut in clip["shotCuts"]):
                switches.append(at)
        previous = at, speech, predicted, shot

    handoffs = {name: [] for name in layouts}
    for left, right in zip(turns, turns[1:]):
        start_turn = right["start"]
        if not {left["speaker"], right["speaker"]} == {"a", "b"}:
            continue
        for name in layouts:
            handoffs[name].append(next((at-start_turn for at, speaker, modes in samples if start_turn <= at < right["end"]
                                         and speaker == right["speaker"] and modes[name]), None))

    return dict(speakingSamples=len(samples), twoVisibleScored=len(attribution), correct=sum(val is True for val in attribution),
                abstained=sum(val is None for val in attribution), falseSwitchSamples=switches,
                offscreenSamples=len(offscreen), offscreenHeld=sum(speaker is not None for speaker in offscreen),
                layouts={name: dict(contained=sum(modes[name] for _, _, modes in samples), handoffSeconds=handoffs[name],
                                    cropTravel=sum(abs(b[1]-a[1]) for a, b in zip(points, points[1:])),
                                    maxStep=max((abs(b[1]-a[1]) for a, b in zip(points, points[1:])), default=0))
                         for name, (points, _) in layouts.items()})


def run(source, model, manifest):
    with source.open("rb") as handle:
        identity = hashlib.file_digest(handle, "sha256").hexdigest()
    if identity != manifest["sourceSha256"] or not manifest.get("sourceLicense") or not manifest.get("annotator"):
        raise ValueError("Verified media rights and independent annotations are required")
    results = []
    with tempfile.TemporaryDirectory() as folder:
        local = Path(folder)/"excerpt.mp4"
        for clip in manifest["excerpts"]:
            start, end = clip["excerptStart"], clip["excerptEnd"]
            if not 0 <= start < end <= start+120:
                raise ValueError("Expected an annotated excerpt of at most 120 seconds")
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", str(start), "-i", str(source),
                            "-t", str(end-start), "-c:v", "libx264", "-preset", "veryfast", "-c:a", "aac", str(local)], check=True)
            meta, selection = media.probe(local), dict(startSeconds=0, endSeconds=end-start)
            layouts, elapsed = {"center": ([], {})}, {}
            for mode, enabled in (("existing", "0"), ("speaker", "1")):
                values = []
                with patch.dict(os.environ, {"CLIPR_FACE_MODEL": str(model), "CLIPR_ACTIVE_SPEAKER": enabled}):
                    for _ in range(3):
                        split = {}
                        clock = time.perf_counter()
                        points, _ = reframe.track_faces(local, meta, selection, two_subjects=split)
                        values.append(time.perf_counter()-clock)
                layouts[mode] = (points, split)
                elapsed[mode] = statistics.median(values)
            shots = active_speaker.inspect(local, meta, selection, model)
            results.append(dict(start=start, end=end, framingSeconds=elapsed, **evaluate(clip, meta, layouts, shots)))
    return dict(sourceSha256=identity, results=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("model", type=Path)
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.source, args.model, json.loads(args.manifest.read_text(encoding="utf-8-sig"))), indent=2))
