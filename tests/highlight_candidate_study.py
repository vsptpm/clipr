"""Constrained candidate selection against the row-range wordings, measured offline (EDT-010). No model is run.

    python tests/highlight_candidate_study.py TRANSCRIPT.json [SAVED-RAW-ANSWERS.json ...]

For one transcript: how many candidates `engine.highlights.candidates` offers, how much of the speech they reach,
what each request wording costs in bytes and estimated tokens, and what pruning would lose. With saved raw answers
of earlier live runs, how many of the moments a model nominated are still on offer.

Writes storage/validation/highlights/candidate-study.json, outside Git.
"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from engine import highlights

MINIMUM, MAXIMUM = 15, 60
# Bytes per input token charged on the two live runs: prose rows, and rows with identifiers and ranges.
MEASURED = {"highlight-prompt-v1": 3.3, "highlight-prompt-v2": 2.7}


def wording(row_list, spans, name):
    os.environ["CLIPR_HIGHLIGHT_PROMPT"] = name
    requests = [highlights.prompt(row_list, span, MINIMUM, MAXIMUM, highlights.settings()["perWindow"]) for span in spans]
    sizes = [len((request["system"]+request["text"]).encode()) for request in requests]
    version = requests[0]["version"]
    out = dict(version=version, bytesPerRequest=sizes, bytes=sum(sizes),
               reservedTokens=sum(highlights.reserve_estimate(request["system"]+request["text"], request["version"]) for request in requests))
    if version in MEASURED:
        out["estimatedInputTokens"] = round(sum(sizes)/MEASURED[version])
        out["basis"] = f"{MEASURED[version]} bytes per token, measured on a live run of this wording"
    else:
        out["estimatedInputTokens"] = [round(sum(sizes)/2.7), round(sum(sizes)/2.3)]
        out["basis"] = "not measured: between 2.7 bytes per token, as the range wording cost, and 2.3 for denser lines"
    return out


def offered(row_list, spans, **rules):
    """Candidates of every window, once each, as {start: set(ends)}."""
    found = {}
    for span in spans:
        for start, ends in highlights.candidates(row_list, span, MINIMUM, MAXIMUM, **rules).items():
            found.setdefault(start, set()).update(ends)
    return found


def reach(row_list, found):
    covered = set()
    for start, ends in found.items():
        covered.update(range(start, max(ends)+1))
    missing = [row for row in row_list if row["index"] not in covered]
    return dict(starts=len(found), candidates=sum(len(ends) for ends in found.values()),
                perStart=round(sum(len(ends) for ends in found.values())/max(1, len(found)), 1),
                rowsOutOfReach=len(missing), secondsOutOfReach=round(sum(row["end"]-row["start"] for row in missing), 1))


def recall(row_list, found, nominations):
    """Of the moments a model nominated before: still on offer exactly, start still offered, and for over-long ones a candidate wholly inside."""
    valid = [item for item in nominations if item["valid"]]
    long = [item for item in nominations if not item["valid"]]

    def inside(item):
        return any(start >= item["start"] and end <= item["end"] for start, ends in found.items() if item["start"] <= start <= item["end"] for end in ends)

    return dict(validNominations=len(valid), offeredExactly=sum(item["end"] in found.get(item["start"], ()) for item in valid),
                invalidNominations=len(long), invalidWithStartOffered=sum(item["start"] in found for item in long),
                invalidWithACandidateInside=sum(inside(item) for item in long))


def pruned(found, row_list, keep):
    gap = lambda index: row_list[index+1]["start"]-row_list[index]["end"] if index+1 < len(row_list) else 1e9
    return {start: set(sorted(ends, key=lambda end: -gap(end))[:keep]) for start, ends in found.items()}


def main():
    transcript = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    row_list = highlights.rows(transcript)
    spans = highlights.windows(row_list)
    at = {row["id"]: row["index"] for row in row_list}
    nominations = []
    for path in sys.argv[2:]:
        for entry in json.loads(Path(path).read_text(encoding="utf-8"))["raw"].values():
            for item in entry["answer"]["highlights"]:
                start, end = at[item["startRow"]], at[item["endRow"]]
                begin, finish = highlights.edges(row_list, start, end)
                nominations.append(dict(start=start, end=end, valid=MINIMUM <= finish-begin <= MAXIMUM))
    every = sum((span[1]-span[0]+1) for span in spans)
    pairs = 0
    for span in spans:
        for start in range(span[0], span[1]+1):
            allowed = highlights.end_range(row_list, span, start, MINIMUM, MAXIMUM)
            pairs += allowed[1]-allowed[0]+1 if allowed else 0
    found = offered(row_list, spans)
    variants = {"as built": found, "without the open-question rule": offered(row_list, spans, open_question=0),
                "three endings per start, by longest pause": pruned(found, row_list, 3), "one ending per start": pruned(found, row_list, 1)}
    out = dict(source=transcript["source"].get("durationSeconds"), rows=len(row_list), windows=len(spans), rowsShown=every, everyValidRange=pairs,
               wordings={name: wording(row_list, spans, name) for name in ("v1", "v2", "v3")},
               candidates={name: dict(reach(row_list, value), **(recall(row_list, value, nominations) if nominations else {})) for name, value in variants.items()})
    os.environ.pop("CLIPR_HIGHLIGHT_PROMPT", None)
    home = Path("storage/validation/highlights")
    home.mkdir(parents=True, exist_ok=True)
    saved = json.loads((home/"candidate-study.json").read_text(encoding="utf-8")) if (home/"candidate-study.json").is_file() else {}
    saved[Path(sys.argv[1]).name] = out
    (home/"candidate-study.json").write_text(json.dumps(saved, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
