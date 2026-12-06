"""Scout a multi-camera conversation recording for excerpts worth annotating (RFM-002, EVL-011).

    python tests/speaker_excerpt_scout.py SOURCE --model YUNET.onnx --out FOLDER --licence "CC BY 3.0" [--skip 0-95 4100-4897]

One decode of the source at one frame a second. Each sampled frame gets the face boxes YuNet finds, and FFmpeg's scene
score marks camera cuts. From those it lists shots, names each one (close, wide, small faces, no face) and proposes
excerpts of at most 120 s for five things a framing method has to cope with: camera cuts, cuts from one close-up to
another (where a speaker handoff is likely), small faces, wide shots and face loss.

What it writes is a draft for a person. The boxes are a detector's, so they must not be used as the reference a
detector is scored against, and a cut from one close-up to another is a guess at a handoff, not a speaker turn: the
picture cannot say who is talking. `manifest-unfilled.json` has the shape `tests/speaker_framing_benchmark.py` reads,
with empty `turns` and `faces` and no annotator, for a person to fill in. Detector output stays in `scout.json`.
`--skip` leaves source intervals out of every excerpt, for material that should not be used.
"""
import argparse
import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path

import cv2
import numpy as np

WIDTH, HEIGHT = 640, 360
CUT = 0.30                      # FFmpeg scene score that counts as a camera cut
CLOSE, SMALL = 0.22, 0.10       # face height as a share of the frame height
LENGTH = 60.0                   # seconds per proposed excerpt, half the benchmark's ceiling


def decode(source, step, end):
    """Yield (seconds, frame) once per `step`, and leave every frame's scene score in `scores`."""
    folder = tempfile.TemporaryDirectory()
    log = Path(folder.name)/"scene.txt"
    graph = (f"[0:v]scale={WIDTH}:{HEIGHT},split[a][b];[a]fps=1/{step}[frames];"
             f"[b]select='gte(scene,0)',metadata=print:key=lavfi.scene_score:file={log.name}[scores]")
    command = ["ffmpeg", "-nostdin", "-v", "error", *(["-t", str(end)] if end else []), "-i", str(source), "-filter_complex", graph,
               "-map", "[frames]", "-f", "rawvideo", "-pix_fmt", "bgr24", "-", "-map", "[scores]", "-f", "null", "-"]
    process = subprocess.Popen(command, stdout=subprocess.PIPE, cwd=folder.name)
    size, index = WIDTH*HEIGHT*3, 0
    while True:
        raw = process.stdout.read(size)
        if len(raw) < size:
            break
        yield index*step, np.frombuffer(raw, np.uint8).reshape(HEIGHT, WIDTH, 3)
        index += 1
    process.wait()
    scores = []
    at = None
    for line in log.read_text(encoding="utf-8", errors="replace").splitlines():
        moment = re.search(r"pts_time:([\d.]+)", line)
        if moment:
            at = float(moment.group(1))
        value = re.search(r"scene_score=([\d.]+)", line)
        if value and at is not None:
            scores.append((at, float(value.group(1))))
    decode.scores = scores
    folder.cleanup()


def kind(faces):
    if not faces:
        return "no face"
    tallest = max(face[3] for face in faces)
    if tallest < SMALL:
        return "small faces"
    if len(faces) >= 2 and tallest < CLOSE:
        return "wide"
    return "close" if tallest >= CLOSE else "medium"


def side(faces):
    """Which half of the frame a single close face sits in. Tells two close-up cameras apart only if they frame differently."""
    face = max(faces, key=lambda item: item[3])
    return "left" if face[0]+face[2]/2 < 0.5 else "right"


FONTS = ("C:/Windows/Fonts/arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/System/Library/Fonts/Helvetica.ttc")


def sheet(source, start, end, target, count=12):
    """Twelve frames of an excerpt on one picture, each stamped with its source time when a font is found."""
    step = (end-start)/count
    font = next((item for item in FONTS if Path(item).is_file()), None)
    stamp = ""
    if font:
        escaped = font.replace(":", r"\:")
        colon = r"\:"
        stamp = f",drawtext=fontfile='{escaped}':text='%{{pts{colon}hms{colon}{start}}}':fontcolor=white:box=1:boxcolor=black@0.6:fontsize=14:x=4:y=4"
    with tempfile.TemporaryDirectory() as folder:
        script = Path(folder)/"sheet.filter"
        script.write_text(f"fps=1/{step:.3f},scale=320:180{stamp},tile={count//3}x3", encoding="utf-8")
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", str(start), "-t", str(end-start), "-i", str(source),
                        "-filter_script:v", str(script), "-frames:v", "1", str(target)], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", type=Path)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--licence", required=True)
    parser.add_argument("--step", type=float, default=1.0)
    parser.add_argument("--end", type=float, default=None)
    parser.add_argument("--skip", nargs="*", default=[], help="source intervals START-END, in seconds, kept out of every excerpt")
    parser.add_argument("--per-kind", type=int, default=3)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    skipped = [tuple(float(part) for part in item.split("-")) for item in args.skip]
    with args.source.open("rb") as handle:
        identity = hashlib.file_digest(handle, "sha256").hexdigest()
    detector = cv2.FaceDetectorYN.create(str(args.model), "", (WIDTH, HEIGHT), 0.75, 0.3, 50)
    samples = []
    for at, frame in decode(args.source, args.step, args.end):
        _, found = detector.detect(frame)
        faces = sorted(([round(float(x)/WIDTH, 4), round(float(y)/HEIGHT, 4), round(float(w)/WIDTH, 4), round(float(h)/HEIGHT, 4)] for x, y, w, h, *_ in (found if found is not None else [])),
                       key=lambda face: face[0])
        samples.append(dict(seconds=at, faces=faces, kind=kind(faces)))
    cuts = [round(at, 3) for at, score in decode.scores if score >= CUT]
    cuts = [cut for index, cut in enumerate(cuts) if not index or cut-cuts[index-1] > 0.5]
    duration = samples[-1]["seconds"]+args.step
    shots = []
    for start, end in zip([0.0, *cuts], [*cuts, duration]):
        inside = [item for item in samples if start <= item["seconds"] < end]
        if not inside:
            continue
        kinds = [item["kind"] for item in inside]
        name = max(set(kinds), key=kinds.count)
        with_face = [item for item in inside if item["faces"]]
        shots.append(dict(start=start, end=end, kind=name, samples=len(inside), noFaceSamples=kinds.count("no face"),
                          side=side(max(with_face, key=lambda item: max(face[3] for face in item["faces"]))["faces"]) if name == "close" and with_face else None))

    def free(start, end):
        return start >= 0 and end <= duration and not any(start < b and end > a for a, b in skipped)

    def around(centre):
        start = max(0.0, round(centre-LENGTH/2))
        return start, start+LENGTH

    def count_cuts(start, end):
        return sum(start <= cut < end for cut in cuts)

    proposals = {name: [] for name in ("camera cuts", "close-up to other close-up", "small faces", "wide shot", "face loss")}
    grid = [float(start) for start in range(0, int(duration-LENGTH), 15)]
    proposals["camera cuts"] = sorted(((count_cuts(start, start+LENGTH), start, start+LENGTH, f"{count_cuts(start, start+LENGTH)} detected cuts") for start in grid), reverse=True)
    for before, after in zip(shots, shots[1:]):
        if before["kind"] == after["kind"] == "close" and before["side"] != after["side"] and min(before["end"]-before["start"], after["end"]-after["start"]) >= 4:
            start, end = around(after["start"])
            proposals["close-up to other close-up"].append((min(before["end"]-before["start"], after["end"]-after["start"]), start, end, f"close-up on the {before['side']} cuts to close-up on the {after['side']} at {after['start']:.1f} s"))
    for shot in shots:
        length = shot["end"]-shot["start"]
        middle = (shot["start"]+shot["end"])/2
        if shot["kind"] == "small faces" and length >= 5:
            proposals["small faces"].append((length, *around(middle), f"{length:.0f} s shot whose tallest face is under {SMALL:.0%} of the frame height"))
        if shot["kind"] == "wide" and length >= 8:
            proposals["wide shot"].append((length, *around(middle), f"{length:.0f} s wide shot with two or more faces"))
        if shot["kind"] in ("close", "medium", "wide") and shot["noFaceSamples"] >= 2:
            proposals["face loss"].append((shot["noFaceSamples"], *around(middle), f"{shot['noFaceSamples']} of {shot['samples']} samples of a {shot['kind']} shot have no detected face"))
        if shot["kind"] == "no face" and 2 <= length <= 30:
            proposals["face loss"].append((length, *around(middle), f"{length:.0f} s shot with no detected face"))
    chosen = []
    for name, found in proposals.items():
        taken = 0
        for _, start, end, why in sorted(found, reverse=True):
            if taken == args.per_kind:
                break
            if not free(start, end) or any(start < item["excerptEnd"] and end > item["excerptStart"] for item in chosen):
                continue
            chosen.append(dict(excerptStart=start, excerptEnd=end, category=name, why=why))
            taken += 1
    chosen.sort(key=lambda item: item["excerptStart"])
    for number, item in enumerate(chosen, 1):
        item["id"] = f"e{number:02d}"
        item["detectedCuts"] = [cut for cut in cuts if item["excerptStart"] <= cut < item["excerptEnd"]]
        sheet(args.source, item["excerptStart"], item["excerptEnd"], args.out/f"{item['id']}.jpg")
    kinds = [item["kind"] for item in samples]
    (args.out/"scout.json").write_text(json.dumps(dict(
        source=args.source.name, sourceSha256=identity, seconds=duration, stepSeconds=args.step, detector="YuNet at 640x360, score 0.75", cutScore=CUT,
        note="Detector output. A draft to choose excerpts by. Not a reference: do not score a detector against it.",
        sampleKinds={name: kinds.count(name) for name in sorted(set(kinds))}, cuts=cuts, shots=shots, skipped=skipped, excerpts=chosen, samples=samples)), encoding="utf-8")
    (args.out/"manifest-unfilled.json").write_text(json.dumps(dict(
        sourceSha256=identity, sourceLicense=args.licence, annotator="",
        note="Unfilled. A person writes turns (start, end, speaker: a, b, overlap, offscreen or unknown), shotCuts and faces (seconds, speaker, xywh as shares of the frame) "
             "in absolute source seconds, without looking at detector output. Speaker a is on the left of the wide shot.",
        excerpts=[dict(id=item["id"], excerptStart=item["excerptStart"], excerptEnd=item["excerptEnd"], category=item["category"], turns=[], shotCuts=[], faces=[]) for item in chosen]), indent=1), encoding="utf-8")
    print(json.dumps(dict(seconds=duration, samples=len(samples), kinds={name: kinds.count(name) for name in sorted(set(kinds))}, cuts=len(cuts), shots=len(shots),
                          excerpts=[(item["id"], item["category"], item["excerptStart"], item["why"]) for item in chosen]), indent=1))


if __name__ == "__main__":
    main()
