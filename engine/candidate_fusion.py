"""Experimental candidate fusion (Sprint 22, EDT-030; evaluation only, never the production selector).

Both local selectors stay intact and are run as they are:
- A, `deterministic:density-v1` (the production rule): its five picks and every per-window nomination;
- B, `deterministic:editorial-v1` (Sprint 21, `local_discovery`): its internal pool of the best 40 spans over the whole
  source.
Their candidates are mapped onto the same phrases, overlapping candidates are merged into one story, each story's
boundaries are refined (`editorial_refine`), and every refined candidate is judged on the same four dimensions. Only
candidates that pass the gates (complete ending, context not failing, no broken join) can be recommended. Stories that
either selector picked come first (same credit for both); inside that tier and after it, one rank value orders all, with a
penalty for repeating a chosen story. Fewer clips are returned when fewer pass; coverage is never forced.

Rank values are hypotheses for ordering, not calibrated confidence and not a prediction of views.
"""
from __future__ import annotations

import argparse
import json
import math
import time
from pathlib import Path

from . import editorial_refine as er
from . import local_discovery as ld

VERSION = "candidate-fusion-v1"
MODEL_ID = "deterministic:fusion-v1"
MERGE_OVERLAP = 0.5      # two candidates sharing more than half of the shorter are one story
SAME_STORY = 0.35        # distinctive-word likeness above which a second clip repeats a chosen story


def phrase_span(items, start, end):
    """The phrases a source interval holds: from the first phrase that sounds after `start` to the last that starts
    before `end`."""
    first = next((i for i, p in enumerate(items) if p["end"] > start+0.05), None)
    last = next((i for i in range(len(items)-1, -1, -1) if items[i]["start"] < end-0.05), None)
    if first is None or last is None or last < first:
        return None
    return first, last


def run_baseline(transcript, *, count=5, minimum=15.0, maximum=60.0, excluded=()):
    """The production rule (density-v1) run in this process with no stage store, as `engine highlights --deterministic`
    runs it. Never contacts a provider."""
    import os
    from . import highlights, local_selector
    previous = os.environ.get("CLIPR_HIGHLIGHT_PROMPT")
    os.environ["CLIPR_HIGHLIGHT_PROMPT"] = "v3"
    try:
        rules = local_selector.settings()
        window = local_selector.window_rules(rules, row_list=highlights.rows(transcript), minimum=minimum, maximum=maximum,
                                             excluded=excluded)
        return highlights.build(transcript, local_selector.baseline(transcript), count=count, minimum=minimum, maximum=maximum,
                                model_id="deterministic:density-v1", store=None, excluded=excluded, window_rules=window)
    finally:
        if previous is None:
            os.environ.pop("CLIPR_HIGHLIGHT_PROMPT", None)
        else:
            os.environ["CLIPR_HIGHLIGHT_PROMPT"] = previous


def gather(items, transcript, baseline, editorial):
    """Every candidate from both selectors as phrase spans, with where it came from."""
    from . import highlights
    rows = {row["id"]: row for row in highlights.rows(transcript)}
    found = []
    for item in baseline.get("recommendations") or []:
        span = phrase_span(items, float(item["startSeconds"]), float(item["endSeconds"]))
        if span:
            found.append(dict(span=span, source="density-v1", picked=True, sourceRank=item["rank"], sourceScore=item.get("score")))
    for window in baseline.get("windows") or []:
        for item in window.get("accepted") or []:
            a, b = rows.get(item["startRow"]), rows.get(item["endRow"])
            if not a or not b:
                continue
            span = phrase_span(items, a["start"], b["end"])
            if span:
                found.append(dict(span=span, source="density-v1", picked=False, sourceScore=item.get("score")))
    index = {p["id"]: i for i, p in enumerate(items)}
    picked = {(r["startPhrase"], r["endPhrase"]) for r in editorial.get("recommendations") or []}
    for item in editorial.get("pool") or []:
        found.append(dict(span=(index[item["startPhrase"]], index[item["endPhrase"]]), source="editorial-v1",
                          picked=(item["startPhrase"], item["endPhrase"]) in picked, sourceRank=item["rank"],
                          sourceScore=item.get("score")))
    return found


def merge(items, found):
    """Union of candidates that overlap by more than `MERGE_OVERLAP` of the shorter: one story, several proposed spans."""
    times = [(items[c["span"][0]]["start"], items[c["span"][1]]["end"]) for c in found]
    parent = list(range(len(found)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    order = sorted(range(len(found)), key=lambda i: times[i][0])
    for n, i in enumerate(order):
        for j in order[n+1:]:
            if times[j][0] >= times[i][1]:
                break
            if ld.overlap(times[i], times[j]) > MERGE_OVERLAP:
                parent[root(j)] = root(i)
    groups = {}
    for i in range(len(found)):
        groups.setdefault(root(i), []).append(found[i])
    return list(groups.values())


def fuse(transcript, baseline, editorial, *, audio=None, count=5, minimum=15.0, maximum=60.0, spans_per_story=3,
         allow_multicut=True, picks_first=True):
    started = time.monotonic()
    items = ld.phrases(transcript)
    duration = float(transcript["source"]["durationSeconds"])
    weight = er.weight_for(items)
    found = gather(items, transcript, baseline, editorial)
    stories = merge(items, found)
    refined = []
    for group in stories:
        sources = sorted({c["source"] for c in group})
        # Spans to refine: the selectors' own picks first, then the rest by their own order, at most `spans_per_story`.
        spans = []
        for c in sorted(group, key=lambda c: (not c["picked"], c.get("sourceRank") or 99, -(c.get("sourceScore") or 0))):
            if c["span"] not in spans:
                spans.append(c["span"])
        best = None
        tried = []
        for first, last in spans[:spans_per_story]:
            choice, alternatives = er.refine(items, first, last, audio, maximum=maximum, minimum=minimum, limit=duration,
                                             allow_multicut=allow_multicut)
            if choice is None:
                continue
            tried.append(dict(original=[items[first]["start"], items[last]["end"]], chosen=choice["kind"],
                              alternatives=[dict(kind=a["kind"], cuts=a["cuts"], seconds=a["seconds"], admissible=a["admissible"],
                                                 ending=a["dimensions"]["ending"]["verdict"],
                                                 context=a["dimensions"]["context"]["verdict"]) for a in alternatives]))
            if best is None or (choice["admissible"], er.rank_value(choice["dimensions"], 0.5)) > \
                    (best["admissible"], er.rank_value(best["dimensions"], 0.5)):
                best = dict(choice, original=[round(items[first]["start"], 3), round(items[last]["end"], 3)])
        if best is None:
            continue
        best.update(sources=sources, pickedBy=sorted({c["source"] for c in group if c["picked"]}), proposals=len(group),
                    tried=tried)
        refined.append(best)
    # Distinctive content on one scale for every refined candidate, whichever selector proposed it.
    for item in refined:
        seen = {w for a, b in item["pieces"] for p in items[a:b+1] for w in p["words"] if len(w) >= 3}
        item["density"] = sum(weight(w) for w in seen)/max(item["seconds"], 1.0)
        item["vector"] = ld.vector([w for a, b in item["pieces"] for p in items[a:b+1] for w in p["words"]], weight)
    order = sorted(range(len(refined)), key=lambda i: refined[i]["density"])
    for position, i in enumerate(order):
        refined[i]["content"] = position/max(1, len(order)-1)
    for item in refined:
        item["rankValue"] = er.rank_value(item["dimensions"], item["content"])
        item["begin"], item["finish"] = item["cuts"][0][0], item["cuts"][-1][1]
    admissible = [x for x in refined if x["admissible"]]
    chosen, rest = [], sorted(admissible, key=lambda x: (-x["rankValue"], ld.neutral(x["begin"], x["finish"])))
    while rest and len(chosen) < count:
        scored = [(x["rankValue"]-ld.repetition(x, chosen, 25.0), x) for x in rest]
        scored = [(v, x) for v, x in scored if not any(ld.cosine(x["vector"], c["vector"]) >= SAME_STORY for c in chosen)]
        if not scored:
            break
        # A story either selector chose as a final pick comes first, with the same credit whichever selector chose it
        # (the original engine's strong picks are retained; Sprint 21's late finds are included). Inside a tier, and for
        # stories only nominated or pooled, the same rank value orders everything.
        key = (lambda pair: (bool(pair[1]["pickedBy"]), pair[0], ld.neutral(pair[1]["begin"], pair[1]["finish"]))) if picks_first \
            else (lambda pair: (pair[0], ld.neutral(pair[1]["begin"], pair[1]["finish"])))
        value, best = max(scored, key=key)
        rest.remove(best)
        chosen.append(best)
    held = sorted([x for x in refined if not x["admissible"]], key=lambda x: -x["rankValue"])
    third = lambda xs: [sum(1 for x in xs if min(2, int(3*x["begin"]/duration)) == k) for k in range(3)]
    recommendations = [output(items, x, n, duration) for n, x in enumerate(chosen, 1)]
    return dict(
        version=VERSION, complete=True, origin=dict(kind="deterministic", model=MODEL_ID, prompt=f"{VERSION}+{er.VERSION}", rows=None),
        source=dict(transcript.get("source", {})),
        limits=dict(count=count, minimumSeconds=minimum, maximumSeconds=maximum, multicut=allow_multicut, picksFirst=picks_first),
        inputs=dict(densityV1=dict(picks=len(baseline.get("recommendations") or []),
                                   nominations=sum(len(w.get("accepted") or []) for w in baseline.get("windows") or [])),
                    editorialV1=dict(pool=len(editorial.get("pool") or []), picks=len(editorial.get("recommendations") or []))),
        stories=len(stories), refined=len(refined), admissible=len(admissible),
        coverage=dict(storiesByThird=third(refined), admissibleByThird=third(admissible), recommendedByThird=third(chosen)),
        recommendations=recommendations,
        held=[output(items, x, None, duration) for x in held[:15]],
        shortfall=dict(requested=count, returned=len(chosen),
                       causes=[f"only {len(admissible)} refined candidates pass the gates (complete ending, context, joins)"])
        if len(chosen) < count else None,
        note="Rank values order candidates inside the gates; they are not calibrated confidence or predicted views. Visual payoff "
             "is not read (EDT-023).",
        elapsedSeconds=round(time.monotonic()-started, 3))


def output(items, x, rank, duration):
    first, last = x["pieces"][0][0], x["pieces"][-1][1]
    dims = x["dimensions"]
    return dict(
        rank=rank, startSeconds=x["begin"], endSeconds=x["finish"], durationSeconds=x["seconds"], cuts=x["cuts"],
        startPhrase=items[first]["id"], endPhrase=items[last]["id"], original=x["original"], refinement=x["kind"],
        refinementNote=x["note"], sources=x["sources"], pickedBy=x["pickedBy"], proposals=x["proposals"],
        third=min(3, int(3*x["begin"]/duration)+1) if duration else 1,
        rankValue=round(x["rankValue"], 1), content=round(x["content"], 3),
        dimensions=dict(hook=dict(value=dims["hook"]["value"], cues=dims["hook"]["cues"]),
                        context=dict(verdict=dims["context"]["verdict"], against=dims["context"]["against"],
                                     evidence=dims["context"]["evidence"]),
                        payoff=dims["payoff"],
                        ending=dict(verdict=dims["ending"]["verdict"], against=dims["ending"]["against"],
                                    closing=dims["ending"]["closing"], boundary=dims["ending"]["boundary"],
                                    evidence=dims["ending"]["evidence"]),
                        **({"joins": dims["joins"]} if dims.get("joins") else {})),
        narrativeFlags=er.plain_flags(dims), admissible=x["admissible"],
        text=" … ".join(" ".join(p["text"] for p in items[a:b+1]) for a, b in x["pieces"]))


def cached_audio(loudness=None, events=None):
    """Audio evidence saved by an earlier run (`--loudness` .npy, `--events` JSON), so a comparison never decodes twice."""
    if not loudness:
        return None
    import numpy
    found = json.loads(Path(events).read_text(encoding="utf-8")).get("events", []) if events else []
    return ld.Audio(numpy.load(loudness), found)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Experimental candidate fusion of density-v1 and editorial-v1 (Sprint 22, evaluation only)")
    parser.add_argument("--transcript", type=Path, required=True)
    parser.add_argument("--baseline", type=Path, help="A saved density-v1 result; without it the rule is run here")
    parser.add_argument("--editorial", type=Path, help="A saved editorial-v1 result with its pool; without it discovery is run here")
    parser.add_argument("--loudness", type=Path, help="Saved loudness envelope (.npy) from an earlier run")
    parser.add_argument("--events", type=Path, help="Saved reaction events (JSON) from an earlier run")
    parser.add_argument("--source", type=Path, help="Authorised local media, read for audio evidence when nothing is cached")
    parser.add_argument("--clips", type=int, default=5)
    parser.add_argument("--min-duration", type=float, default=15)
    parser.add_argument("--max-duration", type=float, default=60)
    parser.add_argument("--no-multicut", action="store_true")
    parser.add_argument("--rank-only", action="store_true", help="Order by rank value alone, without the selectors' picks first")
    parser.add_argument("--ffmpeg", default="ffmpeg")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    clock = time.monotonic()
    transcript = json.loads(args.transcript.read_text(encoding="utf-8"))
    timings = {}
    audio = cached_audio(args.loudness, args.events)
    if audio is None and args.source:
        audio, _ = ld.evidence(args.source, float(transcript["source"]["durationSeconds"]), True, args.ffmpeg)
        timings["audio"] = round(time.monotonic()-clock, 3)
    mark = time.monotonic()
    baseline = json.loads(args.baseline.read_text(encoding="utf-8")) if args.baseline else \
        run_baseline(transcript, minimum=args.min_duration, maximum=args.max_duration)
    timings["densityV1"] = round(time.monotonic()-mark, 3)
    mark = time.monotonic()
    editorial = json.loads(args.editorial.read_text(encoding="utf-8")) if args.editorial else \
        ld.discover(transcript, minimum=args.min_duration, maximum=args.max_duration, audio=audio)
    timings["editorialV1"] = round(time.monotonic()-mark, 3)
    result = fuse(transcript, baseline, editorial, audio=audio, count=args.clips, minimum=args.min_duration,
                  maximum=args.max_duration, allow_multicut=not args.no_multicut, picks_first=not args.rank_only)
    timings["fusion"] = result["elapsedSeconds"]
    timings["total"] = round(time.monotonic()-clock, 3)
    result["timings"] = timings
    result["audio"] = dict(used=audio is not None, cached=bool(args.loudness))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(dict(recommendations=[[r["rank"], r["startSeconds"], r["endSeconds"], r["refinement"], r["sources"], r["narrativeFlags"]]
                                           for r in result["recommendations"]], admissible=result["admissible"],
                          refined=result["refined"], coverage=result["coverage"], timings=timings), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
