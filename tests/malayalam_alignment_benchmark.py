"""Score isolated recogniser or aligner exports against blind, independently timed words."""
import argparse
import json
import math
from pathlib import Path

from engine import transcript_eval as scoring

PROVENANCE = {"audio-aligned", "recognised", "interpolated", "wildcard", "unavailable"}


def evaluate(reference, run):
    if not reference.get("annotator") or not reference.get("independentOfModel"):
        raise ValueError("A named independent reference is required")
    identity = ("sourceSha256", "startSeconds", "endSeconds")
    if not reference.get("sourceSha256") or any(reference[key] != run[key] for key in identity):
        raise ValueError("The run must use the identical media and source interval")
    start, end = reference["startSeconds"], reference["endSeconds"]
    if not (math.isfinite(start) and math.isfinite(end) and 0 <= start < end):
        raise ValueError("Invalid source interval")
    ref, generated = reference["words"], run["words"]
    if not ref:
        raise ValueError("Reference is missing timed words")
    expected = []
    for row in ref:
        unit = scoring.tokens(row["text"])
        if len(unit) != 1 or not (start <= row["start"] < row["end"] <= end):
            raise ValueError("Each reference row must name one timed scoring token")
        expected.append(unit[0])
    timings = {name: 0 for name in sorted(PROVENANCE)}
    hypotheses, words = [], []
    for row in generated:
        status = row["timing"]
        if status not in timings:
            raise ValueError(f"Unknown timing provenance: {status}")
        pieces = scoring.tokens(row["text"])
        timings[status] += len(pieces)
        hypotheses.extend(pieces)
        usable = len(pieces) == 1 and status == "audio-aligned" and row.get("start") is not None and row.get("end") is not None
        if usable and not start <= row["start"] < row["end"] <= end:
            raise ValueError("Audio-aligned word lies outside the source interval")
        words.extend([row if usable else {} for _ in pieces])
    operations = scoring.align(expected, hypotheses)
    timing = scoring.word_timing(operations, ref, words)
    timed = timing["start"]["count"] if timing["start"] else 0
    stages = {}
    for name in ("decode", "recognition", "alignment"):
        stage = run["stages"].get(name)
        if stage is not None:
            elapsed, peak = stage["seconds"], stage["peakRssMiB"]
            if not (math.isfinite(elapsed) and elapsed >= 0 and math.isfinite(peak) and peak > 0):
                raise ValueError(f"Invalid resource measurement for {name}")
            stages[name] = dict(**stage, rtf=round(elapsed/(end-start), 4))
    return dict(backend=run["backend"], text=scoring.score(" ".join(expected), " ".join(hypotheses))["characters"],
                words=scoring.error_rate(operations, len(ref)), byScript=scoring.by_script(operations, expected),
                timing=timing, alignedCorrectWords=timed, alignedReferenceShare=round(timed/len(ref), 4),
                provenance=timings, stages=stages)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("results", nargs="+", type=Path)
    args = parser.parse_args()
    reference = json.loads(args.reference.read_text(encoding="utf-8-sig"))
    print(json.dumps([evaluate(reference, json.loads(path.read_text(encoding="utf-8-sig")))
                      for path in args.results], indent=2))
