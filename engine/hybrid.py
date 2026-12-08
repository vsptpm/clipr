"""Transcript ranking followed by selective, bounded visual verification."""
import json
import re
import time
from types import SimpleNamespace

from .routing import Deferred
from . import youtube


def distinct(clips):
    unique = []
    signatures = []
    for clip in sorted(clips,key=lambda item:item["editorialScore"],reverse=True):
        topic = " ".join(re.findall(r"\w+",clip.get("topicKey","").casefold()))
        words = set(re.findall(r"\w+",clip["summary"].casefold()))
        if any((topic and topic==other) or (words and len(words & tokens)/len(words | tokens)>=0.75)
               for other,tokens in signatures):
            continue
        signatures.append((topic,words))
        unique.append(clip)
    return unique


def project_usage(stages, elapsed):
    attempts = [attempt for stage in stages for attempt in stage.get("attempts",[])]
    totals = {}
    for key in ("input","output","thinking","toolUse","total"):
        amounts = [attempt["tokens"].get(key) for attempt in attempts]
        totals[key] = sum(value for value in amounts if value is not None)
    return dict(requests=len(attempts),knownTokens=totals,
                requestsWithUnreportedTokens=sum(a["tokens"].get("total") is None for a in attempts),
                youtubeSecondsReserved=sum(a["youtubeSecondsReserved"] for a in attempts),
                analysedSegmentSeconds=sum(a.get("analysedSegmentSeconds",0) for a in attempts),
                cacheHits=sum(stage.get("cacheHit",False) for stage in stages),
                wallSeconds=round(elapsed,3))


def run(args, router, track, warnings):
    started = time.monotonic()
    stages = []
    identifier = youtube.video_id(args.url)

    def stage(mode, *, model=None, **kwargs):
        options = SimpleNamespace(**vars(args))
        if model:
            options.model = model
        cameras = kwargs.get("windows",())
        if cameras:
            options.segment = (min(a for a,_ in cameras),max(b for _,b in cameras))
            options.clips = len(cameras)
        try:
            report = youtube.analyse(options,router,mode,track,warnings,**kwargs)
        except Deferred as exc:
            report = dict(status="deferred",mode=mode,retryAt=exc.until,reason=str(exc),
                          automaticRetry=getattr(exc,"automatic",True))
        except ValueError as exc:
            report = dict(status="failed",mode=mode,reason=str(exc))
        stages.append(report)
        return report

    base = stage("transcript",flag_visual=True) if track else None
    if base is None or (base.get("status")=="failed" and base.get("automaticRetry",True) and not any(
        attempt.get("failure",{}).get("code")==429 for attempt in base.get("attempts",[])
    )):
        # Established native capability is required for this automatic fallback.
        available = youtube.models_for(router,"low",args.model)
        known = {r[0] for r in router.db.execute(
            "SELECT id FROM evidence WHERE feature='youtube-low' AND passed"
        )}
        fallback = next((model for model in available if model in known),None)
        if fallback:
            base = stage("low",model=fallback)
    result = dict(base or {"status":"failed","reason":"No permitted captions or verified low-resolution model"},
                  videoId=identifier,mode="hybrid",sourceDurationSeconds=args.duration)
    if base and base.get("mode")=="transcript" and "clips" in base:
        originals = distinct(base["clips"])
        clips = [dict(clip,visualStatus="not-requested" if not clip.get("visualCheck") else "unverified")
                 for clip in originals]
        selected = []
        for index, clip in enumerate(clips):
            if len(selected)>=args.visual_budget:
                break
            if not clip.get("visualCheck") and not args.force_visual:
                continue
            window = (max(0,clip["startSeconds"]-2),min(args.duration,clip["endSeconds"]+2))
            if any(max(window[0],a)<min(window[1],b) for _,(a,b) in selected):
                continue
            selected.append((index,window))
            clip["visualStatus"] = "unverified"
        model_ids = youtube.models_for(router,"segment",args.model)
        batch_verified = any(router.db.execute(
            "SELECT 1 FROM evidence WHERE id=? AND feature='youtube-offset-batch' AND passed",(model,)
        ).fetchone() for model in model_ids[:1])
        if args.probe_batch or batch_verified:
            groups = [selected] if selected else []
        else:
            groups = [[candidate] for candidate in selected]
        revised = list(clips)
        for group in groups:
            windows = [window for _,window in group]
            candidates = [clips[index] for index,_ in group]
            visual = stage("segment",windows=windows,original=candidates)
            if visual.get("status")=="deferred" or visual.get("automaticRetry") is False or any(
                a.get("failure",{}).get("code")==429 for a in visual.get("attempts",[])
            ):
                break
            confirmed = 0
            for index,(a,b) in group:
                initial = clips[index]
                start,end = initial["startSeconds"],initial["endSeconds"]
                matches = [clip for clip in visual.get("clips",[])
                           if a<=clip["startSeconds"]<clip["endSeconds"]<=b
                           and min(end,clip["endSeconds"])-max(start,clip["startSeconds"])>=0.5*(end-start)]
                if len(matches)==1:
                    revised[index] = dict(matches[0],visualStatus="segment-reviewed",
                                          visualCheck=clips[index].get("visualCheck",""),
                                          topicKey=clips[index].get("topicKey",""))
                    evidence = {**initial.get("multimodalEvidence",{}),**matches[0].get("multimodalEvidence",{})}
                    if evidence:
                        revised[index]["multimodalEvidence"] = evidence
                    recommendation = revised[index].get("editingRecommendation",{})
                    if "speech" in evidence and recommendation.get("captionNeed")=="off":
                        revised[index]["editingRecommendation"] = dict(recommendation,captionNeed="unknown")
                    confirmed += 1
            if len(group)>1 and confirmed==len(group):
                router.record(visual["model"],"youtube-offset-batch",True,{"windows":len(group)})
        ranked,_ = youtube.editorial_clips(json.dumps({"clips":distinct(revised)}),args,(0,args.duration),track,enriched=True)
        statuses = {(clip["startSeconds"],clip["endSeconds"]):clip["visualStatus"] for clip in revised}
        result["clips"] = [dict(clip,visualStatus=statuses[(clip["startSeconds"],clip["endSeconds"])]) for clip in ranked]
        result["visualWindowsSelected"] = [list(window) for _,window in selected]
    usage = project_usage(stages,time.monotonic()-started)
    result.update(stages=stages,attempts=[a for s in stages for a in s.get("attempts",[])],
                  requests=usage["requests"],youtubeSecondsReserved=usage["youtubeSecondsReserved"],
                  cacheHit=bool(stages) and all(s.get("cacheHit",False) for s in stages),projectUsage=usage)
    return result
