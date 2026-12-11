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


def rules_for(transcript):
    """The language rules for a transcript: English rules for an English transcript (EDT-034), otherwise the Malayalam
    rules of Sprint 22, unchanged. Read from the requested language, never from the title."""
    from .language import base
    language = transcript.get("language") or {}
    requested = language.get("requested") if isinstance(language, dict) else language
    if base(requested) == "en":
        from . import editorial_english
        return editorial_english.RULES
    return None


def phrases_for(transcript):
    """The phrase list the shared engine works on, made with the transcript's language rules."""
    rules = rules_for(transcript)
    return rules.phrases(transcript) if rules is not None else ld.phrases(transcript)


def caption_track(transcript, language):
    """Captions cut at the same phrases as the clips (as `local_discovery.caption_track`), for either language."""
    if rules_for(transcript) is None:
        return ld.caption_track(transcript, language)
    from .captions import Track, cue
    return Track("whole-source-transcript", language, True, [
        cue(item["start"], item["end"], item["text"],
            [(w["start"], w["end"], w["text"]) for w in transcript["segments"][item["row"]].get("words") or []
             if item["start"]-1e-6 <= float(w["start"]) and float(w["end"]) <= item["end"]+1e-6] if item["timing"] == "word" else ())
        for item in phrases_for(transcript)])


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
    own = getattr(items, "rules", None) is not None      # language rules phrase differently: map editorial-v1 by time
    for item in editorial.get("pool") or []:
        span = phrase_span(items, float(item["startSeconds"]), float(item["endSeconds"])) if own else \
            (index[item["startPhrase"]], index[item["endPhrase"]])
        if span:
            found.append(dict(span=span, source="editorial-v1", picked=(item["startPhrase"], item["endPhrase"]) in picked,
                              sourceRank=item["rank"], sourceScore=item.get("score")))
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
         allow_multicut=True, picks_first=True, replay=None, structure=False, visual=None, excluded=(),
         experimental=False, subtitle_policy="provisional", durations=False):
    """`replay` (validated Most Replayed evidence, EVD-035) adds its peaks as nominations only; `structure` adds the
    report-only diagnostics (EDT-033), with `visual(start, seconds)` for the opening picture; `excluded` source intervals
    (already used or rejected) are never recommended. Without them the result is the frozen Sprint 22 one.

    `experimental=True` (Sprints 27 and 28, evaluation only, never set by Studio) uses `editorial_experimental`: stricter
    English story completion, an explainable rank and a spread over the source; `subtitle_policy` ("provisional" or
    "strict") says whether a subtitle-only ending may be offered, and `durations` adds 15 to 90 s alternatives. With
    `experimental=False` none of that code is imported and the result is unchanged."""
    started = time.monotonic()
    ex = None
    if experimental:
        from . import editorial_experimental as ex
    items = ex.phrases_for(transcript) if ex else phrases_for(transcript)
    duration = float(transcript["source"]["durationSeconds"])
    weight = er.weight_for(items)
    found = gather(items, transcript, baseline, editorial)
    stories = merge(items, found)
    nominated = []
    if replay:
        from . import replay as audience
        nominated = audience.nominations(items, replay, minimum=minimum, maximum=maximum)
        stories = attach(items, stories, nominated)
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
            choice, alternatives = (ex.refine if ex else er.refine)(items, first, last, audio, maximum=maximum, minimum=minimum, limit=duration,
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
        if excluded and any(ld.overlap((a, b), (float(x), float(y))) > 0 for a, b in best["cuts"] for x, y in excluded):
            continue
        best.update(sources=sources, pickedBy=sorted({c["source"] for c in group if c["picked"]}), proposals=len(group),
                    tried=tried)
        peaks = sorted({(c["replayPeak"]["startSeconds"], c["replayPeak"]["endSeconds"], c["replayPeak"]["value"])
                        for c in group if c.get("replayPeak")})
        if peaks:
            # Kept for the report only: replay intensity never enters the rank value or the gates.
            best["replayPeaks"] = [dict(startSeconds=a, endSeconds=b, value=v) for a, b, v in peaks]
        if structure or ex:
            from . import structure as diagnostics
            best["structure"] = diagnostics.diagnose(items, best["cuts"], audio, visual)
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
    report = ex.finish(items, refined, audio, duration=duration, subtitle_policy=subtitle_policy, picks_first=picks_first) if ex else None
    admissible = [x for x in refined if x["admissible"]]
    chosen, rest = [], sorted(admissible, key=lambda x: (-x["rankValue"], ld.neutral(x["begin"], x["finish"])))
    if ex:
        chosen, rest = ex.select(admissible, count, duration, picks_first=picks_first), []
        for x in chosen:
            x["experimental"]["selection"] = x.pop("selection")
            if durations:
                x["experimental"]["durations"] = ex.duration_alternatives(items, x, audio, duration)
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
    extra = {}
    if replay:
        from . import replay as audience
        extra["replayHeatmap"] = dict(
            source=replay.get("source"), videoId=replay.get("videoId"), markers=len(replay.get("markers") or []),
            peaks=audience.peaks(replay), nominations=len(nominated),
            storiesWithPeak=sum(1 for x in refined if x.get("replayPeaks")),
            recommendedWithPeak=sum(1 for x in chosen if x.get("replayPeaks")),
            note="Peaks only nominate places to look; intensity is not a score and never ranks or approves a clip.")
    if excluded:
        extra["excluded"] = [[float(x), float(y)] for x, y in excluded]
    if structure:
        extra["structure"] = dict(visual=visual is not None, note="report-only diagnostics (EDT-033); they never gate or rank")
    if report:
        extra["experimental"] = report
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
        **extra,
        **({"editorialRules": items.rules.name} if getattr(items, "rules", None) is not None else {}),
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
        narrativeFlags=er.plain_flags(dims)+x.get("extraFlags", []), admissible=x["admissible"],
        text=" … ".join(" ".join(p["text"] for p in items[a:b+1]) for a, b in x["pieces"]),
        **({"replayPeaks": x["replayPeaks"]} if x.get("replayPeaks") else {}),
        **({"structure": x["structure"]} if "structure" in x else {}),
        **({"experimental": x["experimental"]} if "experimental" in x else {}))

def attach(items, stories, nominated):
    """Replay nominations join the existing story they overlap by more than `MERGE_OVERLAP`, or else form stories of their
    own. Unlike `merge`, a nomination never bridges two existing stories into one."""
    span = lambda c: (items[c["span"][0]]["start"], items[c["span"][1]]["end"])
    stories = [list(g) for g in stories]
    alone = []
    for c in nominated:
        here = span(c)
        best, share = None, MERGE_OVERLAP
        for group in stories:
            value = max(ld.overlap(here, span(o)) for o in group if o["source"] != "replay-heatmap") \
                if any(o["source"] != "replay-heatmap" for o in group) else 0.0
            if value > share:
                best, share = group, value
        if best is not None:
            best.append(c)
        else:
            alone.append(c)
    return stories+merge(items, alone) if alone else stories


SMART_SOURCE = "smart-offline"


def smart_result(transcript, fused, items=None):
    """A fusion result in the shape Studio reads from the other selectors (`highlights.build`): one cut per clip, rows
    for captions, plain reasons, no request counts. `score` is the rank value: an order, not confidence or views."""
    items = items or phrases_for(transcript)
    index = {p["id"]: p for p in items}
    recommendations = []
    for r in fused["recommendations"]:
        first, last = index[r["startPhrase"]], index[r["endPhrase"]]
        flags = list(r["narrativeFlags"])+[f for f in (r.get("structure") or {}).get("flags", []) if f not in r["narrativeFlags"]]
        picked = ", ".join(r["pickedBy"]) if r["pickedBy"] else "neither selector's final pick"
        reason = (f"smart offline: proposed by {', '.join(r['sources'])} ({picked}); refined to {r['refinement']}; "
                  f"ending {r['dimensions']['ending']['verdict']}, context {r['dimensions']['context']['verdict']}")
        if r.get("replayPeaks"):
            reason += "; viewers replayed this part on YouTube (where to look, not a score)"
        recommendations.append(dict(
            rank=r["rank"], title=" ".join(first["text"].split()[:8]), topic="", score=r["rankValue"], reason=reason,
            startSeconds=r["startSeconds"], endSeconds=r["endSeconds"], durationSeconds=r["durationSeconds"],
            startRow=f"r{first['row']:05d}", endRow=f"r{last['row']:05d}", startPhrase=r["startPhrase"], endPhrase=r["endPhrase"],
            third=r["third"], measuredEdges=first["timing"] == "word" and last["timing"] == "word", text=r["text"],
            source=SMART_SOURCE, narrativeFlags=flags, refinement=r["refinement"], sources=r["sources"], pickedBy=r["pickedBy"],
            dimensions=r["dimensions"], **{k: r[k] for k in ("replayPeaks", "structure") if k in r}))
    source = fused["source"]
    return dict(
        version=VERSION, complete=True, origin=dict(fused["origin"], kind="deterministic"), source=source,
        limits=fused["limits"], recommendations=recommendations, held=fused["held"],
        windows=[dict(index=0, state="read", startSeconds=items[0]["start"] if items else 0.0,
                      endSeconds=items[-1]["end"] if items else 0.0, rows=len(items))],
        coverage=dict(fused["coverage"], stories=fused["stories"], refined=fused["refined"], admissible=fused["admissible"]),
        shortfall=fused["shortfall"], requests=dict(made=0, reused=0, waiting=0, failed=0, abandoned=0, retried=0),
        deferredUntil=None, automaticRetry=True, providerFailure=None, inputs=fused["inputs"],
        **{k: fused[k] for k in ("replayHeatmap", "excluded", "structure") if k in fused},
        note="Smart offline (opt-in): both local selectors, boundary refinement and the context and ending gates. No model, "
             "no network. Rank values order clips; they are not confidence or predicted views.",
        elapsedSeconds=fused["elapsedSeconds"])


def execute_smart(args, transcript, excluded=()):
    """`engine highlights --smart`: density-v1 and editorial-v1 run here, fused, one cut per clip. Never contacts a
    provider. With `--heatmap`, saved Most Replayed evidence (EVD-035) is revalidated and adds nominations only."""
    from . import replay as audience
    from . import structure as diagnostics
    clock = time.monotonic()
    duration = float(transcript["source"]["durationSeconds"])
    ffmpeg = getattr(args, "ffmpeg", "ffmpeg")
    audio, used = None, dict(used=False, reactions=False, seconds={}, events=0)
    if getattr(args, "source", None):
        audio, used = ld.evidence(args.source, duration, True, ffmpeg)
    heat = None
    heatmap = getattr(args, "heatmap", None)
    if heatmap and Path(heatmap).is_file():
        heat = audience.revalidate(json.loads(Path(heatmap).read_text(encoding="utf-8")), duration)
    visual = (lambda start, seconds: diagnostics.visual_activity(args.source, start, seconds, ffmpeg)) \
        if getattr(args, "source", None) else None
    baseline = run_baseline(transcript, count=args.clips, minimum=args.min_duration, maximum=args.max_duration, excluded=excluded)
    editorial = ld.discover(transcript, count=args.clips, minimum=args.min_duration, maximum=args.max_duration, excluded=excluded,
                            audio=audio)
    fused = fuse(transcript, baseline, editorial, audio=audio, count=args.clips, minimum=args.min_duration,
                 maximum=args.max_duration, allow_multicut=False, replay=heat, structure=True, visual=visual, excluded=excluded)
    result = smart_result(transcript, fused)
    result["audio"] = used
    result["replayHeatmapUsed"] = heat is not None
    result["elapsedSeconds"] = round(time.monotonic()-clock, 3)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(dict(source=SMART_SOURCE, model=MODEL_ID, complete=True,
                          recommendations=[[r["rank"], r["startSeconds"], r["endSeconds"], r["score"], r["narrativeFlags"]]
                                           for r in result["recommendations"]],
                          replayHeatmap=heat is not None, elapsed=result["elapsedSeconds"]), ensure_ascii=False))
    return 0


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
