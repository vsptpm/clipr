"""CAP-012 / LNG-001: a short reference transcript written by the owner, and the recogniser's error rates against it.

    # 1. Make the sheet and the excerpt audio from a saved transcript (three one-minute excerpts at 20%, 50% and 80%).
    python tests/reference_transcript.py prepare TRANSCRIPT.json SOURCE.mp4 --output storage/validation/reference/vlog
    # 2. The owner listens to excerpt-N.m4a and writes what is said under each `@` line of reference.txt.
    # 3. Score.
    python tests/reference_transcript.py score storage/validation/reference/vlog

Excerpts are chosen by position, not by content, so they are not picked for being easy. A reference typed while listening,
with the recogniser's text hidden (the default `--blank`), is unbiased. Correcting the recogniser's draft (`--draft`) is
faster but anchors the writer to it, so its error rates are a lower bound and are reported as such.

Scoring uses engine.transcript_eval: Unicode NFC, one spelling for Malayalam chillu letters, punctuation and case
removed, the same rules for both texts. Word error rate counts whole words, so one wrong vowel sign fails a Malayalam
word; character error rate is the fairer figure for Malayalam. Latin and Malayalam words are counted separately, so
English said as English and written in Malayalam script shows up. Captions stay segment-level whatever this finds:
no word timing is claimed.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine import transcript_eval            # noqa: E402

HEADER = """# Reference transcript for Clipr. Written by: {writer}
# Listen to excerpt-N.m4a and write exactly what is said under its @ line: every word, in the script it is spoken in
# (Malayalam in Malayalam script, English words said as English in Latin letters). Leave out noises and music.
# Do not change the @ lines. Mode: {mode}
"""


def prepare(args):
    data = json.loads(args.transcript.read_text(encoding="utf-8"))
    segments = [item for item in data["segments"] if item["text"].strip()]
    duration = float(data["source"]["durationSeconds"])
    excerpts = []
    for number, share in enumerate((0.2, 0.5, 0.8), 1):
        at = share*duration
        first = next((i for i, item in enumerate(segments) if item["start"] >= at), len(segments)-1)
        chosen = []
        for item in segments[first:]:
            if chosen and item["end"]-chosen[0]["start"] > args.seconds:
                break
            chosen.append(item)
        excerpts.append(dict(number=number, start=chosen[0]["start"], end=chosen[-1]["end"],
                             hypothesis=" ".join(item["text"] for item in chosen), segments=len(chosen)))
    args.output.mkdir(parents=True, exist_ok=True)
    mode = "draft (recogniser text shown: error rates are a lower bound)" if args.draft else "blank (typed from listening)"
    lines = [HEADER.format(writer="the owner", mode=mode)]
    for item in excerpts:
        lines.append(f"@ excerpt-{item['number']} {item['start']:.2f}-{item['end']:.2f}")
        lines.append(item["hypothesis"] if args.draft else "")
        lines.append("")
        subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{item['start']:.2f}",
                        "-to", f"{item['end']:.2f}", "-i", str(args.source), "-vn", "-ac", "1", "-c:a", "aac", "-b:a", "96k",
                        str(args.output/f"excerpt-{item['number']}.m4a")], check=True)
    (args.output/"reference.txt").write_text("\n".join(lines), encoding="utf-8")
    (args.output/"sample.json").write_text(json.dumps(dict(transcript=str(args.transcript), source=args.source.name,
                                                           origin=data.get("origin"), mode="draft" if args.draft else "blank",
                                                           excerpts=excerpts), indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps([[item["number"], round(item["start"], 1), round(item["end"], 1), item["segments"]] for item in excerpts]))


def read_reference(path):
    found, current = {}, None
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("#"):
            continue
        if line.startswith("@ "):
            current = line.split()[1]
            found[current] = []
        elif current:
            found[current].append(line.strip())
    return {key: " ".join(part for part in value if part) for key, value in found.items()}


def score(args):
    sample = json.loads((args.folder/"sample.json").read_text(encoding="utf-8"))
    written = read_reference(args.folder/"reference.txt")
    results, ref_all, hyp_all = [], [], []
    for item in sample["excerpts"]:
        reference = written.get(f"excerpt-{item['number']}", "")
        if not reference.strip():
            results.append(dict(number=item["number"], scored=False, reason="no reference written"))
            continue
        if sample["mode"] == "draft" and transcript_eval.normalise(reference) == transcript_eval.normalise(item["hypothesis"]):
            results.append(dict(number=item["number"], scored=False, reason="draft left unchanged: not a reference"))
            continue
        measured = transcript_eval.score(reference, item["hypothesis"])
        scripts = transcript_eval.by_script(measured["operations"], transcript_eval.tokens(reference))
        results.append(dict(number=item["number"], scored=True, seconds=round(item["end"]-item["start"], 1),
                            wordErrorRate=measured["words"]["rate"], characterErrorRate=measured["characters"]["rate"],
                            referenceWords=measured["words"]["reference"], words=measured["words"], characters=measured["characters"],
                            byScript=scripts, missedRuns=measured["missedRuns"], inventedRuns=measured["inventedRuns"]))
        ref_all.append(reference)
        hyp_all.append(item["hypothesis"])
    total = None
    if ref_all:
        measured = transcript_eval.score(" ".join(ref_all), " ".join(hyp_all))
        total = dict(wordErrorRate=measured["words"]["rate"], characterErrorRate=measured["characters"]["rate"],
                     referenceWords=measured["words"]["reference"],
                     byScript=transcript_eval.by_script(measured["operations"], transcript_eval.tokens(" ".join(ref_all))))
    report = dict(mode=sample["mode"], lowerBound=sample["mode"] == "draft", origin=sample.get("origin"), excerpts=results, total=total,
                  note="Reference written by the owner. Error rates of one recording; not a general accuracy figure.")
    (args.folder/"score.json").write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(dict(total=total, excerpts=[{k: v for k, v in item.items() if k in ("number", "scored", "reason", "wordErrorRate",
                                                                                         "characterErrorRate")} for item in results]),
                     ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    make = commands.add_parser("prepare")
    make.add_argument("transcript", type=Path)
    make.add_argument("source", type=Path)
    make.add_argument("--output", type=Path, required=True)
    make.add_argument("--seconds", type=float, default=60)
    group = make.add_mutually_exclusive_group()
    group.add_argument("--blank", dest="draft", action="store_false", default=False)
    group.add_argument("--draft", dest="draft", action="store_true")
    check = commands.add_parser("score")
    check.add_argument("folder", type=Path)
    args = parser.parse_args()
    prepare(args) if args.command == "prepare" else score(args)


if __name__ == "__main__":
    main()
