"""Draft sentence-boundary and speaker-turn annotations for a podcast fixture, from its official transcript.

    python tests/podcast_annotations.py nasa-hwhap-418

The words, sentence ends and speaker turns come from the official transcript, which is independent of Clipr. The
times do not: each reference word is aligned to the recogniser's words and takes the recogniser's time. So this file
is a draft. It also writes a spot-check sheet of evenly spread boundaries for a person to time by ear; until that is
filled in, timestamp accuracy against these boundaries is the recogniser checked against itself.

Reads storage/validation/transcription/{references,results}. Writes storage/validation/transcription/annotations/,
outside Git. No production code reads annotations.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT/"tests"))

import transcription_benchmark as bench
from engine import transcript_eval as ev


def main(name, language="en"):
    reference = json.loads((bench.REFERENCES/f"{name}.json").read_text(encoding="utf-8"))
    result = json.loads((bench.RESULTS/f"{name}-{language}.transcript.json").read_text(encoding="utf-8"))
    words, _ = bench.hypothesis(result)
    ref, sentence_ends, turns = [], [], []
    for turn in reference["turns"]:
        base = len(ref)
        sentence_ends += [base+index for index in bench.sentence_ends(turn["text"])]
        ref += ev.tokens(turn["text"])
        turns.append(dict(speaker=turn["speaker"], first=base, last=len(ref)-1))
    operations = ev.align(ref, [word["text"] for word in words])
    partner = {i: j for kind, i, j in operations if kind == "match"}
    timed = lambda index, edge: words[partner[index]][edge] if index in partner and words[partner[index]][edge] is not None else None

    boundaries = [round(time, 3) for time in (timed(index, "end") for index in sentence_ends) if time is not None]
    out_turns = []
    for number, turn in enumerate(turns):
        inside = [index for index in range(turn["first"], turn["last"]+1) if index in partner]
        start = next((timed(index, "start") for index in inside if timed(index, "start") is not None), None)
        end = next((timed(index, "end") for index in reversed(inside) if timed(index, "end") is not None), None)
        out_turns.append(dict(number=number, speaker=turn["speaker"], startSeconds=start, endSeconds=end, referenceWords=turn["last"]-turn["first"]+1,
                              wordsAligned=len(inside), firstWordAligned=turn["first"] in partner, lastWordAligned=turn["last"] in partner))
    excluded = []
    for mark in reference.get("music", []):
        before, after = out_turns[mark["afterTurn"]], out_turns[mark["afterTurn"]+1] if mark["afterTurn"]+1 < len(out_turns) else None
        excluded.append(dict(reason=f"{mark['marker']}: third-party material, not credited on the episode page", startSeconds=before["endSeconds"],
                             endSeconds=after["startSeconds"] if after else result["source"]["durationSeconds"]))
    step = max(1, len(boundaries)//20)
    out = dict(
        fixture=name, status="draft: times are the recogniser's, taken through word alignment. Not yet checked by a person",
        provenance="Words, sentence ends and speaker turns: the official transcript. Times: Clipr's local recogniser, aligned word by word.",
        referenceSentenceEnds=len(sentence_ends), sentenceBoundaries=boundaries, speakerTurns=out_turns, excluded=excluded,
        spotCheck=dict(instructions="Listen around each time and write the second at which the sentence really ends in heardAtSeconds. Leave it empty if unsure.",
                       checkedBy="", boundaries=[dict(draftSeconds=time, heardAtSeconds=None) for time in boundaries[::step][:20]]))
    home = bench.HOME/"annotations"
    home.mkdir(parents=True, exist_ok=True)
    (home/f"{name}.annotations.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(dict(referenceSentenceEnds=len(sentence_ends), boundariesTimed=len(boundaries), turns=len(out_turns),
                          turnsWithBothEdges=sum(turn["startSeconds"] is not None and turn["endSeconds"] is not None for turn in out_turns),
                          turnsWithFirstAndLastWordAligned=sum(turn["firstWordAligned"] and turn["lastWordAligned"] for turn in out_turns),
                          excluded=excluded, spotCheckBoundaries=len(out["spotCheck"]["boundaries"])), ensure_ascii=False))


if __name__ == "__main__":
    main(*sys.argv[1:])
