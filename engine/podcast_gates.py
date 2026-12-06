"""Measured release gates for transcript highlights, and a blank rating sheet for the human ones.

The release plan (docs/MVP_RELEASE_PLAN.md) keeps two kinds of evidence apart. This module computes only the
measured gates that a highlight result, its transcript and optional reviewer annotations can settle. It never
fills in a human gate: `rating_sheet` writes the blank form a reviewer completes, without model scores.

A gate with no data is reported as "not measured", never as passed. No production code reads annotations.

    python -m engine.podcast_gates --result talk.highlights.json --transcript talk.transcript.json [--annotations talk.annotations.json]
    python -m engine.podcast_gates --result ... --transcript ... --sheet blank.json            write the blank reviewer sheet
    python -m engine.podcast_gates --result ... --transcript ... --ratings filled.json         report the human gates from a filled sheet
"""
import argparse
import bisect
import json
from pathlib import Path

from . import highlights

TARGETS = dict(leadSilenceSeconds=0.5, tailSeconds=0.3, boundaryToleranceSeconds=0.25, boundaryShare=0.9, returnedOfFive=4,
               pairOverlapShare=0.2, requestsPerSource=2)
HUMAN_GATES = [
    ("worthPosting", "Worth posting? 1 to 5", "At least 70% of the top five per source rated 4 or 5"),
    ("firstThreeSeconds", "Do the first three seconds make you keep watching? 1 to 5", "At least 60% rated 4 or 5"),
    ("understoodAlone", "Understood without the source? yes or no", "At least 80% yes"),
    ("finishedThought", "Does it end on a finished thought? yes or no", "At least 80% yes"),
    ("sameTopicAs", "Same topic as another clip in this pack? Give its number, or leave empty", "No two judged the same topic"),
]


def gate(name, passed, value, target, note=""):
    return dict(gate=name, status="not measured" if passed is None else "met" if passed else "not met", value=value, target=target, note=note)


def measure(result, transcript, annotations=None):
    """Measured gates for one source. `annotations` may hold `sentenceBoundaries`: reviewer-marked times in seconds."""
    clips = result["recommendations"]
    words = sorted((word for segment in transcript["segments"] for word in segment.get("words", [])), key=lambda word: word["start"])
    starts, ends = [word["start"] for word in words], [word["end"] for word in words]
    sentence_starts = [words[0]["start"]]+[b["start"] for a, b in zip(words, words[1:]) if highlights.ends_sentence(a["text"])] if words else []
    sentence_ends = [word["end"] for word in words if highlights.ends_sentence(word["text"])]
    out = []

    def nearest(values, at):
        i = bisect.bisect_left(values, at)
        return min((abs(values[j]-at) for j in (i-1, i) if 0 <= j < len(values)), default=None)

    if not words:
        out += [gate(name, None, None, target, "the transcript has no measured word times")
                for name, target in (("hook: starts at a sentence start", "every clip"), ("completeness: ends at a sentence end", "every clip"),
                                     ("no cut inside a word", "every clip"))]
    else:
        lead, tail, inside = [], [], 0
        for clip in clips:
            first = bisect.bisect_left(ends, clip["startSeconds"]+1e-6)          # first word still sounding after the cut
            last = bisect.bisect_right(starts, clip["endSeconds"]-1e-6)-1         # last word begun before the cut
            lead.append(dict(silence=round(max(0.0, starts[first]-clip["startSeconds"]), 3) if first < len(words) else None,
                             atSentenceStart=first < len(words) and nearest(sentence_starts, starts[first]) == 0))
            tail.append(dict(after=round(clip["endSeconds"]-ends[last], 3) if last >= 0 else None,
                             atSentenceEnd=last >= 0 and nearest(sentence_ends, ends[last]) == 0))
            inside += (first < len(words) and starts[first] < clip["startSeconds"]-0.02) or (last >= 0 and ends[last] > clip["endSeconds"]+0.02)
        good = sum(item["atSentenceStart"] and item["silence"] is not None and item["silence"] <= TARGETS["leadSilenceSeconds"] for item in lead)
        out.append(gate("hook: starts at a sentence start", good == len(clips), f"{good} of {len(clips)}",
                        f"every clip, at most {TARGETS['leadSilenceSeconds']} s before speech", "sentence starts come from the recogniser's punctuation"))
        good = sum(item["atSentenceEnd"] and item["after"] is not None and -0.02 <= item["after"] <= TARGETS["tailSeconds"] for item in tail)
        out.append(gate("completeness: ends at a sentence end", good == len(clips), f"{good} of {len(clips)}",
                        f"every clip, within {TARGETS['tailSeconds']} s after the last word"))
        out.append(gate("no cut inside a word", inside == 0, f"{inside} cuts inside a word", "0"))

    marks = sorted((annotations or {}).get("sentenceBoundaries") or [])
    if marks:
        points = [point for clip in clips for point in (clip["startSeconds"], clip["endSeconds"])]
        near = sum(nearest(marks, point) <= TARGETS["boundaryToleranceSeconds"] for point in points)
        out.append(gate("timestamp accuracy against annotated boundaries", near >= TARGETS["boundaryShare"]*len(points) if points else None,
                        f"{near} of {len(points)} cut points", f"at least {TARGETS['boundaryShare']:.0%} within {TARGETS['boundaryToleranceSeconds']} s"))
    else:
        out.append(gate("timestamp accuracy against annotated boundaries", None, None, f"at least {TARGETS['boundaryShare']:.0%} within "
                        f"{TARGETS['boundaryToleranceSeconds']} s", "no reviewer annotations for this source"))

    asked = result["limits"]["count"]
    long_enough = result["source"].get("durationSeconds", 0) >= 1200
    need = min(asked, TARGETS["returnedOfFive"]) if asked >= 5 else asked
    out.append(gate("diversity: enough recommendations", len(clips) >= need if long_enough else None, f"{len(clips)} of {asked}",
                    f"at least {need} on a source of 20 minutes or more", "" if long_enough else "source shorter than 20 minutes"))
    worst = 0.0
    for i, a in enumerate(clips):
        for b in clips[i+1:]:
            shared = min(a["endSeconds"], b["endSeconds"])-max(a["startSeconds"], b["startSeconds"])
            worst = max(worst, shared/min(a["durationSeconds"], b["durationSeconds"]))
    out.append(gate("diversity: no pair overlaps in source time", worst <= TARGETS["pairOverlapShare"], f"largest overlap {max(0.0, worst):.0%}",
                    f"at most {TARGETS['pairOverlapShare']:.0%}"))
    sent = result["requests"]["made"]+result["requests"]["reused"]
    out.append(gate("provider requests per source", sent <= TARGETS["requestsPerSource"], f"{sent} parts, one request each",
                    f"at most {TARGETS['requestsPerSource']}", "the transcript route sends one request per 30-minute part"))
    out.append(gate("an identical repeat makes no request", None, None, "0 requests", "run the stage twice and compare `requests.made`"))
    return dict(source=result["source"], measured=out,
                human=[dict(gate=key, question=question, target=target, status="needs an independent reviewer") for key, question, target in HUMAN_GATES],
                note="Measured gates only. Human gates are never filled in here, and model scores count towards no gate.")


def rating_sheet(result):
    """A blank form for an independent reviewer: clips in source order, no model scores, ranks or reasons."""
    clips = sorted(result["recommendations"], key=lambda clip: clip["startSeconds"])
    return dict(instructions="Rate each clip without looking at the source or at any score. Leave a field empty when unsure.",
                reviewer="", date="",
                clips=[dict(number=number, startSeconds=clip["startSeconds"], endSeconds=clip["endSeconds"], transcript=clip["text"],
                            ratings={key: None for key, _, _ in HUMAN_GATES}, notes="") for number, clip in enumerate(clips, 1)],
                questions={key: question for key, question, _ in HUMAN_GATES})


def for_result(sheet, result):
    """The part of a rating sheet that concerns one result's recommendations.

    A sheet from `engine.review_page` can hold the clips of several runs. A clip judged the same topic as one that
    this run did not recommend counts as distinct here. Raises ValueError when a recommendation is not on the sheet.
    """
    wanted = [(clip["startSeconds"], clip["endSeconds"]) for clip in result["recommendations"]]
    near = lambda clip, edge: abs(clip.get("startSeconds", -1)-edge[0]) < 0.01 and abs(clip.get("endSeconds", -1)-edge[1]) < 0.01
    kept = [clip for clip in sheet.get("clips") or [] if any(near(clip, edge) for edge in wanted)]
    if len(kept) != len(wanted):
        raise ValueError(f"The sheet covers {len(kept)} of this result's {len(wanted)} recommendations")
    numbers = {clip.get("number") for clip in kept}
    clips = [dict(clip, ratings={key: None if key == "sameTopicAs" and value not in numbers else value for key, value in (clip.get("ratings") or {}).items()})
             for clip in kept]
    return dict(sheet, clips=clips)


def score_ratings(sheet):
    """Human gates from a sheet a reviewer filled in. Nothing is guessed.

    A gate is "not measured" when no reviewer is named or any clip is unanswered for it. A model must never fill
    the sheet: the reviewer's name is the claim that a person who did not build the clips rated them.
    """
    clips = sheet.get("clips") or []
    named = bool(str(sheet.get("reviewer") or "").strip())
    out = []

    def answers(key, allowed):
        values = [(clip.get("ratings") or {}).get(key) for clip in clips]
        values = [value.strip().lower() if isinstance(value, str) else value for value in values]
        bad = [value for value in values if value not in (None, "") and not allowed(value)]
        if bad:
            raise ValueError(f"{key}: unexpected answer {bad[0]!r}")
        return [value for value in values if value not in (None, "")]

    def share(key, allowed, good, need, target):
        given = answers(key, allowed)
        if not named or not clips or len(given) < len(clips):
            return gate(key, None, f"{len(given)} of {len(clips)} answered", target, "needs a named reviewer and an answer for every clip")
        count = sum(good(value) for value in given)
        return gate(key, count/len(given) >= need, f"{count} of {len(given)}", target)

    targets = {key: target for key, _, target in HUMAN_GATES}
    score = lambda value: type(value) is int and 1 <= value <= 5
    word = lambda value: value in ("yes", "no")
    out.append(share("worthPosting", score, lambda value: value >= 4, 0.7, targets["worthPosting"]))
    out.append(share("firstThreeSeconds", score, lambda value: value >= 4, 0.6, targets["firstThreeSeconds"]))
    out.append(share("understoodAlone", word, lambda value: value == "yes", 0.8, targets["understoodAlone"]))
    out.append(share("finishedThought", word, lambda value: value == "yes", 0.8, targets["finishedThought"]))
    numbers = {clip.get("number") for clip in clips}
    same = answers("sameTopicAs", lambda value: type(value) is int and value in numbers)
    judged = named and bool(clips) and all("sameTopicAs" in (clip.get("ratings") or {}) for clip in clips)
    out.append(gate("sameTopicAs", (not same) if judged else None, f"{len(same)} clips judged to repeat another", targets["sameTopicAs"],
                    "an empty answer means a distinct topic" if judged else "needs a named reviewer"))
    return dict(reviewer=str(sheet.get("reviewer") or "").strip(), date=sheet.get("date") or "", clips=len(clips), human=out,
                note="From a reviewer's answers only. Model scores count towards no gate.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--result", type=Path, required=True)
    parser.add_argument("--transcript", type=Path, required=True)
    parser.add_argument("--annotations", type=Path)
    parser.add_argument("--sheet", type=Path, help="Also write the blank rating sheet here")
    parser.add_argument("--ratings", type=Path, help="A rating sheet a reviewer filled in: report the human gates from it")
    args = parser.parse_args()
    load = lambda path: json.loads(path.read_text(encoding="utf-8"))
    result = load(args.result)
    report = measure(result, load(args.transcript), load(args.annotations) if args.annotations else None)
    if args.sheet:
        args.sheet.write_text(json.dumps(rating_sheet(result), ensure_ascii=False, indent=1), encoding="utf-8")
    if args.ratings:
        report["reviewed"] = score_ratings(for_result(load(args.ratings), result))
    print(json.dumps(report, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
