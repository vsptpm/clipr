"""Run today's framing and the opt-in speaker prototype over chosen excerpts and describe what each did (RFM-002).

    python tests/speaker_framing_dry_run.py SOURCE MODEL MANIFEST [--out FILE]

This is a description, not a score. It needs no annotation and makes no claim about who was speaking or whether a face
stayed in frame: `tests/speaker_framing_benchmark.py` answers those once a person has filled in the manifest. Here each
excerpt is cut out, framed once with `CLIPR_ACTIVE_SPEAKER` off and once with it on, and the two crop paths are
compared: did the prototype change anything, where did it abstain, how far the crop travels, how long it took.
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import active_speaker, media, reframe  # noqa: E402


def travel(points):
    return round(sum(abs(b[1]-a[1]) for a, b in zip(points, points[1:])), 4)


def describe(local, meta, clip, model):
    out = {}
    for name, enabled in (("existing", "0"), ("speaker", "1")):
        split = {}
        with patch.dict(os.environ, {"CLIPR_FACE_MODEL": str(model), "CLIPR_ACTIVE_SPEAKER": enabled}):
            clock = time.perf_counter()
            points, reason = reframe.track_faces(local, meta, clip, two_subjects=split)
            seconds = time.perf_counter()-clock
        out[name] = dict(points=[(round(float(at), 3), round(float(x), 4)) for at, x in points], keyframes=len(points), split=bool(split), reason=reason,
                         cropTravel=travel(points), largestStep=round(max((abs(b[1]-a[1]) for a, b in zip(points, points[1:])), default=0), 4), seconds=round(seconds, 2))
    shots = active_speaker.inspect(local, meta, clip, model)
    held = [vote for shot in shots for vote in shot["held"]]
    votes = [vote for shot in shots for vote in shot["votes"]]
    chosen = active_speaker.crop_points(shots, clip["startSeconds"])
    return dict(
        existing={key: value for key, value in out["existing"].items() if key != "points"},
        speaker={key: value for key, value in out["speaker"].items() if key != "points"},
        prototypeChangedTheCrop=out["existing"]["points"] != out["speaker"]["points"],
        prototype=dict(shots=len(shots), windows=len(votes), windowsWithAVote=sum(vote is not None for vote in votes),
                       windowsHeld=sum(vote is not None for vote in held), usedItsOwnPoints=bool(chosen),
                       switches=sum(a is not None and b is not None and a != b for a, b in zip(held, held[1:]))))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", type=Path)
    parser.add_argument("model", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--single-shots", type=Path, help="scout.json: also frame its three longest close shots and three longest wide shots, each alone, with no cut inside")
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text(encoding="utf-8-sig"))
    todo = [dict(item) for item in manifest["excerpts"]]
    if args.single_shots:
        scout = json.loads(args.single_shots.read_text(encoding="utf-8"))
        free = lambda shot: not any(shot["start"] < b and shot["end"] > a for a, b in scout["skipped"])
        for kind, label in (("close", "one close shot, no cut"), ("small faces", "one wide shot, no cut")):
            longest = sorted((shot for shot in scout["shots"] if shot["kind"] == kind and free(shot)), key=lambda shot: shot["start"]-shot["end"])[:3]
            for number, shot in enumerate(sorted(longest, key=lambda shot: shot["start"]), 1):
                begin = round(shot["start"]+0.5, 2)
                todo.append(dict(id=f"{kind[0]}{number}", category=label, excerptStart=begin, excerptEnd=round(min(shot["end"]-0.5, begin+60), 2)))
    with args.source.open("rb") as handle:
        identity = hashlib.file_digest(handle, "sha256").hexdigest()
    if identity != manifest["sourceSha256"]:
        raise SystemExit("The manifest was made for another file")
    results = []
    with tempfile.TemporaryDirectory() as folder:
        local = Path(folder)/"excerpt.mp4"
        for excerpt in todo:
            start, end = excerpt["excerptStart"], excerpt["excerptEnd"]
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", str(start), "-i", str(args.source), "-t", str(end-start),
                            "-c:v", "libx264", "-preset", "veryfast", "-c:a", "aac", str(local)], check=True)
            meta, clip = media.probe(local), dict(startSeconds=0, endSeconds=end-start)
            entry = dict(id=excerpt.get("id"), category=excerpt.get("category"), excerptStart=start, excerptEnd=end, **describe(local, meta, clip, args.model))
            results.append(entry)
            print(json.dumps(entry), flush=True)
    report = dict(sourceSha256=identity, note="A description of behaviour on unannotated excerpts. No accuracy is measured and none may be inferred.", results=results)
    if args.out:
        args.out.write_text(json.dumps(report, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
