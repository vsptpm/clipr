"""Offline check of the highlight stage on a real long transcript. Not a unit test and not editorial evidence.

The model is replaced by a mechanical stand-in: in every window it nominates the stretches that follow the
first few questions, and it also returns deliberately bad answers. This exercises rows, windows, validation,
merging, ranking, budgets and resumption on real speech. It says nothing about which moments are good.

    python tests/highlights_offline_check.py storage/validation/transcription/results/court-argument-en.transcript.json
"""
import itertools
import json
import random
import re
import statistics
import sys
import tempfile
import time
from pathlib import Path

import psutil

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import highlights                      # noqa: E402
from engine.stages import Store                    # noqa: E402
from engine.timeline import validate               # noqa: E402

MINIMUM, MAXIMUM, COUNT = 15, 60, 5


def stand_in(rows, asked, faults=True):
    """Answers by rule, so the same window always gets the same answer."""
    def call(request):
        asked.append(request["window"])
        ids = [line.split("|")[0] for line in request["text"].splitlines()]
        first, last = int(ids[0][1:]), int(ids[-1][1:])
        found, at = [], first
        while at <= last and len(found) < 3:
            if rows[at]["text"].endswith("?") and len(rows[at]["text"].split()) > 6:
                end = at
                while end+1 <= last and rows[end+1]["end"]-rows[at]["start"] <= 45:
                    end += 1
                if rows[end]["end"]-rows[at]["start"] >= 20:
                    found.append(dict(startRow=rows[at]["id"], endRow=rows[end]["id"], title=" ".join(rows[at]["text"].split()[:8]),
                                      reason="Stand-in rule: a question and what follows.", score=50+len(rows[at]["text"]) % 40))
                    at = end+40                       # leave room so the three are far apart
                    continue
            at += 1
        # The last question of the window too: in an overlap the next window finds the same one.
        tail = next((i for i in range(last-12, first, -1) if rows[i]["text"].endswith("?") and len(rows[i]["text"].split()) > 6), None)
        if tail is not None:
            end = tail
            while end+1 <= last and rows[end+1]["end"]-rows[tail]["start"] <= 45:
                end += 1
            found.append(dict(startRow=rows[tail]["id"], endRow=rows[end]["id"], title=" ".join(rows[tail]["text"].split()[:8]),
                              reason="Stand-in rule: the last question of the part.", score=55))
        if faults:
            found = found[:3]+[
                dict(startRow=rows[first+5]["id"], endRow=rows[first+3]["id"], title="Reversed", reason="", score=90),
                dict(startRow="r99999", endRow=rows[first+3]["id"], title="No such row", reason="", score=90),
                dict(startRow=rows[max(0, first-1)]["id"] if first else "r-0001", endRow=rows[first+3]["id"], title="Before the part", reason="", score=90),
                dict(startRow=rows[first+2]["id"], endRow=rows[min(last, first+60)]["id"], title="Far too long", reason="", score=95),
                dict(startRow=rows[first+2]["id"], title="No end", reason="", score=90),
                dict(startRow=rows[first+2]["start"], endRow=rows[first+4]["end"], title="Times, not rows", reason="", score=90),
            ]+found[3:]
        return dict(highlights=found)
    return call


def main(path):
    transcript = json.loads(Path(path).read_text(encoding="utf-8"))
    duration = transcript["source"]["durationSeconds"]
    process, started = psutil.Process(), time.monotonic()
    rows = highlights.rows(transcript)
    spans = highlights.windows(rows)
    words = [word for segment in transcript["segments"] for word in segment.get("words", [])]
    sentence_starts = {round(words[0]["start"], 3)} | {round(b["start"], 3) for a, b in zip(words, words[1:]) if highlights.ends_sentence(a["text"])}
    sentence_ends = {round(a["end"], 3) for a in words if highlights.ends_sentence(a["text"])}
    lengths = [row["end"]-row["start"] for row in rows]
    out = dict(source=dict(seconds=duration, segments=len(transcript["segments"]), words=len(words)),
               rows=dict(count=len(rows), measured=sum(row["measured"] for row in rows), seconds=round(time.monotonic()-started, 3),
                         medianSeconds=round(statistics.median(lengths), 2), longestSeconds=round(max(lengths), 2),
                         endOnSentencePunctuation=round(sum(bool(highlights.SENTENCE_END.search(row["text"])) for row in rows)/len(rows), 3),
                         cutByLengthLimit=sum(not highlights.SENTENCE_END.search(row["text"]) for row in rows),
                         wordsKept=sum(len(row["text"].split()) for row in rows) == len(words)),
               windows=[dict(start=rows[a]["start"], end=rows[b]["end"], rows=b-a+1,
                             requestBytes=len(highlights.prompt(rows, (a, b), MINIMUM, MAXIMUM, 4)["text"].encode())) for a, b in spans])
    out["overlapsSeconds"] = [round(rows[last]["end"]-rows[first]["start"], 1) for (_, last), (first, _) in zip(spans, spans[1:])]
    out["rowsCovered"] = sorted({i for a, b in spans for i in range(a, b+1)}) == list(range(len(rows)))

    with tempfile.TemporaryDirectory() as folder:
        with Store(Path(folder)/"stages.sqlite3") as store:
            asked = []
            clock = time.monotonic()
            first = highlights.build(transcript, stand_in(rows, asked), count=COUNT, minimum=MINIMUM, maximum=MAXIMUM, model_id="stand-in",
                                     store=store, max_requests=2)
            out["interrupted"] = dict(asked=list(asked), complete=first["complete"], waiting=first["requests"]["waiting"],
                                      unread=first["coverage"]["unread"], recommendations=len(first["recommendations"]),
                                      recommendedByThird=first["coverage"]["recommendedByThird"])
            before = len(asked)
            result = highlights.build(transcript, stand_in(rows, asked), count=COUNT, minimum=MINIMUM, maximum=MAXIMUM, model_id="stand-in", store=store)
            out["resumed"] = dict(asked=asked[before:], repeated=sorted(set(asked[:before]) & set(asked[before:])), complete=result["complete"],
                                  seconds=round(time.monotonic()-clock, 3))
            again = []
            clock = time.monotonic()
            reused = highlights.build(transcript, stand_in(rows, again), count=COUNT, minimum=MINIMUM, maximum=MAXIMUM, model_id="stand-in", store=store)
            out["reuse"] = dict(asked=again, seconds=round(time.monotonic()-clock, 3),
                                same=[r["startRow"] for r in reused["recommendations"]] == [r["startRow"] for r in result["recommendations"]])
    refused = {}
    for window in result["windows"]:
        for item in window["refused"]:
            refused[item["reason"]] = refused.get(item["reason"], 0)+1
    recs = result["recommendations"]
    out["result"] = dict(
        complete=result["complete"], unread=result["coverage"]["unread"], nominations=result["nominations"], refused=refused,
        duplicates=[dict(reason=re.sub(r" as .*", "", item["reason"]), window=item["window"]) for item in result["duplicates"]],
        nominatedByThird=result["coverage"]["nominatedByThird"], recommendedByThird=result["coverage"]["recommendedByThird"],
        recommendations=[dict(rank=r["rank"], start=r["startSeconds"], end=r["endSeconds"], seconds=r["durationSeconds"], third=r["third"],
                              windows=r["reportedBy"], title=r["title"]) for r in recs],
        withinLimits=all(MINIMUM <= r["durationSeconds"] <= MAXIMUM for r in recs),
        startOnMeasuredSentenceStart=sum(any(abs(r["startSeconds"]-s) <= 0.151 and r["startSeconds"] <= s for s in sentence_starts) for r in recs),
        endOnMeasuredSentenceEnd=sum(any(0 <= r["endSeconds"]-e <= 0.251 for e in sentence_ends) for r in recs),
        overlappingPairs=sum(min(a["endSeconds"], b["endSeconds"]) > max(a["startSeconds"], b["startSeconds"]) for a, b in itertools.combinations(recs, 2)),
        planValid=len(validate(highlights.to_plan(result), duration, MINIMUM, MAXIMUM)) == len(recs),
        shortfall=result["shortfall"])

    # How often the word-based likeness would call two different passages of this one-subject recording the same topic.
    random.seed(11)
    weight = highlights.weigher(rows)
    passages = []
    for _ in range(60):
        a = random.randrange(0, len(rows)-12)
        b = a
        while rows[b+1]["end"]-rows[a]["start"] <= 45:
            b += 1
        text = " ".join(row["text"] for row in rows[a:b+1])
        passages.append(dict(start=rows[a]["start"], end=rows[b]["end"], title="", topic="", vector=highlights.vector(text, weight)))
    apart = [(a, b) for a, b in itertools.combinations(passages, 2) if min(a["end"], b["end"]) <= max(a["start"], b["start"])]
    values = sorted(highlights.likeness(a, b) for a, b in apart)
    out["likenessOfDifferentPassages"] = dict(pairs=len(values), median=round(statistics.median(values), 3), p99=round(values[int(0.99*len(values))], 3),
                                              highest=round(values[-1], 3), atOrOverThreshold=sum(value >= 0.45 for value in values), threshold=0.45)
    out["peakMemoryMiB"] = round(process.memory_info().peak_wset/2**20, 1) if hasattr(process.memory_info(), "peak_wset") else None
    out["totalSeconds"] = round(time.monotonic()-started, 2)
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv[1])
