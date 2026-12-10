"""Framing measurements on story cuts (RFM-008): which layout each cut gets, and what the viewer would see.

    python tests/framing_eval.py --source storage/studio/assets/<project>/<source>.mp4 --cuts cuts.json --output report.json

`cuts.json` is a list of {"clip": label, "startSeconds": s, "endSeconds": e}. For every cut it samples faces once
with the approved YuNet weights (`group_framing.sample`) and measures four layouts with `group_framing.measure`:
the blurred whole picture (`fit`; black-bar `full-frame` shows the same picture area), a fixed centre crop,
single-face tracking (`reframe.track_faces`), and the per-shot group plan (`group_framing.plan`). It reports what
automatic layout now picks, in the order the renderer tries: one face, two people split, group plan, whole picture.
No model download, no provider request.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import group_framing  # noqa: E402
from engine.media import probe  # noqa: E402
from engine.reframe import track_faces  # noqa: E402


def share(measures):
    faces = measures.get("faceSamples") or 0
    return round(measures["containedSamples"]/faces, 3) if faces else None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--cuts", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    meta = probe(options.source)
    cuts = json.loads(options.cuts.read_text(encoding="utf-8"))
    report = dict(source=options.source.name, width=meta["width"], height=meta["height"], cuts=[])
    for cut in cuts:
        clip = dict(startSeconds=cut["startSeconds"], endSeconds=cut["endSeconds"])
        duration = clip["endSeconds"]-clip["startSeconds"]
        frames, shot_cuts, error = group_framing.sample(options.source, meta, clip)
        if error:
            raise SystemExit(error)
        split = {}
        points, warning = track_faces(options.source, meta, dict(clip), two_subjects=split)
        group = group_framing.plan(frames, shot_cuts, duration, group_framing.crop_width(meta))
        layouts = {
            "fit": group_framing.measure(frames, None, meta, duration),
            "centre-crop": group_framing.measure(frames, dict(mode="track", keyframes=[[0, 0.5], [duration, 0.5]]), meta, duration),
            "track-one-face": group_framing.measure(frames, dict(mode="track", keyframes=points), meta, duration) if points else None,
            "group-plan": group_framing.measure(frames, group["framing"], meta, duration) if group["framing"] else None,
        }
        chosen = "track-one-face" if points else "split" if split else "group-plan" if group["framing"] else "fit"
        report["cuts"].append(dict(
            cut, seconds=round(duration, 2), faceSamples=layouts["fit"]["faceSamples"], samples=len(frames),
            facesPerSample=round(sum(len(b) for _, b in frames)/max(1, len(frames)), 2),
            trackWarning=None if points else warning, groupReason=group.get("reason") or "; ".join(sorted({row["reason"] for row in group["shots"]})), automaticPicks=chosen,
            layouts={name: None if m is None else dict(contained=share(m), medianFaceHeight=m.get("medianFaceHeight"),
                                                       croppedSeconds=m.get("croppedSeconds"),
                                                       movement=m.get("maxSpeed", m.get("cropSpeed")))
                     for name, m in layouts.items()}))
        print(json.dumps(report["cuts"][-1], ensure_ascii=False))
    options.output.parent.mkdir(parents=True, exist_ok=True)
    options.output.write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
