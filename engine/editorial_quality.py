"""Conservative payoff checks against explicitly located source evidence."""
import re

from .timeline import migrate_highlight, seconds, validate

PAYOFFS = {
    "travel": ("scenic-reveal", r"\b(overlook|reveal|destination|viewpoint|rock arch)\b"),
    "gaming": ("gameplay-outcome", r"\b(achievement|win|victory|defeat|outcome|reaction)\b"),
    "food": ("finished-dish", r"\b(finished dish|final result|plating|plated|presentation)\b"),
    "beauty": ("transformation", r"\b(transformation|before.and.after|final look)\b"),
    "comedy": ("punchline", r"\b(punchline|payoff|twist)\b"),
    "education": ("conclusion", r"\b(conclusion|answer|final result|explains how)\b"),
    "tech": ("verdict", r"\b(verdict|comparison result|recommendation)\b"),
    "product-review": ("verdict", r"\b(verdict|comparison result|recommendation)\b"),
    "daily-vlog": ("activity-result", r"\b(outcome|result|finished|completed)\b"),
    "lifestyle": ("activity-result", r"\b(outcome|result|finished|completed)\b"),
    "behind-the-scenes": ("process-result", r"\b(outcome|result|finished|completed|final reveal)\b"),
}
TEXT_FIELDS = ("title","hook","summary","rationale","objective","narrativeStructure")
REVIEWED = ("local-media-review","reviewed-transcript")


def ranges(clip):
    return [(cut["startSeconds"],cut["endSeconds"]) for cut in clip.get("segments",[clip])]


def evidence_windows(records, video_id, duration):
    result = []
    for record in records:
        if not isinstance(record,dict) or record.get("videoId")!=video_id:
            continue
        if record.get("modality") not in ("speech","picture","sound") or not isinstance(record.get("event"),str):
            continue
        if record.get("origin") not in (*REVIEWED,"model") or not isinstance(record.get("observation"),str):
            continue
        try:
            start,end = seconds(record["startSeconds"]),seconds(record["endSeconds"])
        except (KeyError,ValueError):
            continue
        if 0<=start<end<=duration and record["observation"].strip():
            result.append({key:record[key] for key in (
                "videoId","event","modality","origin","observation","startSeconds","endSeconds")})
    return result


def assess(clip, category, records=()):
    rule = PAYOFFS.get(category) if isinstance(category,str) else None
    fields = [key for key in TEXT_FIELDS if rule and isinstance(clip.get(key),str)
              and re.search(rule[1],clip[key],re.IGNORECASE)]
    if not fields:
        return dict(status="unverified",category=category,
                    reason="No explicit payoff could be identified locally. Review the cut in context.")
    expected = rule[0]
    matching = [event for event in records if event["event"]==expected]
    reviewed = [event for event in matching if event["origin"] in REVIEWED]
    selected = ranges(clip)
    inside = [event for event in reviewed if any(
        start<=event["startSeconds"]<event["endSeconds"]<=end for start,end in selected)]
    if inside:
        status, reason = "payoff-included", "The selected cut contains the located payoff. Review context and presentation."
    elif reviewed:
        status, reason = "payoff-excluded", "The selected cuts exclude part or all of the reviewed payoff interval."
    else:
        status, reason = "unverified", "The promised payoff has no reviewed source interval. Check the source before approving."
    return dict(status=status,reason=reason,category=category,event=expected,claimFields=fields,evidence=matching)


def refine(clip, category, records, *, video_id, duration, minimum, maximum):
    """Propose a bounded edit only when a reviewed payoff occurs later in the source."""
    check = assess(clip,category,records)
    if check["status"]!="payoff-excluded" or "segments" in clip:
        return None
    start,end = clip["startSeconds"],clip["endSeconds"]
    later = sorted((item for item in check["evidence"] if item["origin"] in REVIEWED
                    and end<item["endSeconds"]),key=lambda item:item["startSeconds"])
    for evidence in later:
        a,b = evidence["startSeconds"],evidence["endSeconds"]
        if a>=start and a-end<=2 and b-start<=maximum:
            # Existing captions keep their timing. Review new speech before using the extension.
            candidate = dict(clip,endSeconds=b)
            version, strategy = 2, "extend-to-payoff"
        elif a>=end:
            candidate = migrate_highlight(clip,video_id)
            candidate["segments"][0].update(id="reviewed-setup",purpose="Setup")
            candidate["segments"].append(dict(id="reviewed-payoff",sourceVideoId=video_id,
                startSeconds=a,endSeconds=b,framing={"mode":"full-frame"},purpose="Payoff"))
            for key in TEXT_FIELDS:
                if key in clip:
                    candidate[key] = clip[key]
            version, strategy = 3, "add-reviewed-payoff"
        else:
            continue
        try:
            validate(dict(version=version,youtubeId=video_id,clips=[candidate]),duration,minimum,maximum)
        except ValueError:
            continue
        return dict(strategy=strategy,version=version,timeline=candidate,review=assess(candidate,category,records))
    return None


def description_grounding(candidate):
    """Whether the AI title and description are backed by anything Clipr can point at (BUG-002, EVD-009).

    Only timestamped observations inside the selected range locate a visual claim. A transcript excerpt supports
    what was said, not what is shown. Without either, the description is model text that nothing local has checked.
    """
    grounding = (candidate or {}).get("editorialGrounding") or {}
    status = grounding.get("status")
    if status == "located-observations":
        origins = grounding.get("observationOrigins") or []
        return dict(status="located", verified=bool(origins) and "model" not in origins,
                    label="" if origins and "model" not in origins else
                    "Supported by timestamped observations the model reported. Check them against the footage.")
    if status in ("model-observations", "missing-evidence"):
        return dict(status=status, verified=False,
                    label="The description claims more than the located observations show. Review the cut in context.")
    if str((candidate or {}).get("transcriptExcerpt") or "").strip():
        return dict(status="transcript", verified=False,
                    label="Wording is supported by the transcript excerpt. Visual claims are not checked.")
    return dict(status="unverified", verified=False,
                label="AI description, not checked against the footage: no timestamped observation supports it.")
