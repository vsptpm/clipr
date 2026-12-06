"""Measure caption screens on recogniser output that is already on disk (CAP-003). No model is run.

For each saved transcript: the recogniser's cues as they are, cut into two-line screens, and rejoined into
sentences before cutting, with brief screens held when the time is free. Writes storage/validation/transcription/results/caption-screens.json, outside Git.

    python tests/caption_screen_study.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from engine import caption_screens as screens

HOME = Path("storage/validation/transcription/results")
SIZE = 66          # the default template's font size


def cues(path):
    rows = json.loads(path.read_text(encoding="utf-8"))["segments"]
    return [dict(start=row["start"], end=row["end"], text=row["text"],
                 **({"words": [dict(text=word["text"], start=word["start"], end=word["end"], timing="recognised") for word in row["words"]]}
                    if row.get("words") else {})) for row in rows if row.get("text", "").strip()]


def facts(rows):
    out = screens.report(rows, SIZE)
    out["ordered"] = all(a["start"] <= b["start"] and a["end"] <= b["end"]+1e-6 for a, b in zip(rows, rows[1:]))
    out["overlapping"] = sum(a["end"] > b["start"]+1e-6 for a, b in zip(rows, rows[1:]))
    out["withWordTimes"] = sum(bool(row.get("words")) for row in rows)
    return out


def main():
    result = {}
    for path in sorted(HOME.glob("*.transcript.json")):
        before = cues(path)
        cut = screens.shape(before, SIZE)
        joined = screens.join(before)
        both = screens.hold(screens.shape(joined, SIZE))
        words = lambda rows: " ".join(row["text"] for row in rows).split()
        name = path.name.replace(".transcript.json", "")
        result[name] = dict(recogniser=facts(before), cutOnly=facts(cut), rejoinedThenCut=facts(both), cuesAfterRejoining=len(joined),
                            wordsKept=words(before) == words(cut) == words(both))
        show = lambda row: (row["screens"], row["overTwoLines"], row["endOnSentence"], row["endOnClause"], row["endOnDanglingWord"],
                            row["shorterThanMinimum"], row["fasterThanReadingSpeed"])
        print(name, "kept" if result[name]["wordsKept"] else "WORDS LOST", "| screens, over two lines, end on sentence, clause, dangling, short, fast |",
              show(result[name]["recogniser"]), show(result[name]["cutOnly"]), show(result[name]["rejoinedThenCut"]), flush=True)
    (HOME/"caption-screens.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
