"""Timed source observations, separate from editorial candidates and their scores."""
import re

from .editorial import clean_fields
from .routing import digest
from .timeline import seconds

VERSION = "temporal-evidence-v1"
KINDS = ("hook","introduction","action","demonstration","state-change","transition","discovery",
         "reveal","completion","result","conclusion","reaction","speech","audio-event")
MODALITIES = {"picture":"visual","speech":"speech","sound":"audioEvent"}
ORIGINS = ("model","local-media-review","reviewed-transcript")
PROMPT = (
    " Return timedObservations independently of clips and stories. Look across the inspected beginning, middle "
    "and ending for distinct significant moments, including short or late events. Each row needs absolute "
    "startSeconds and endSeconds, kind, modality, description and timing. Kinds: "+", ".join(KINDS)+". "
    "Use picture, speech or sound for modality and approximate or uncertain for timing. Describe only concrete "
    "visible or audible content. Avoid extrapolating an outcome. Include useful observations outside proposed cuts. "
    "An isolated demonstration can be a useful highlight. Claim a result only if the selected footage contains it."
)
CLAIM_FIELDS = ("title","summary","hook","description","rationale","objective","narrativeStructure")
CLAIMS = {
    "reveal": r"\b(?:visual reveal|scenic reveal|the reveal|reveal of|scenic overlook|destination)\b",
    "result": r"\b(?:finished dish|final result|comprehensive(?:[, ]+\w+){0,4}\s+demonstration|before.and.after|transformation)\b",
    "completion": r"\b(?:completed action|completes? the challenge|gameplay outcome|victory|defeat|wins? the match)\b",
    "conclusion": r"\b(?:final verdict|conclusion|punchline)\b",
}
SUPPORT = {
    "reveal": {"reveal","discovery"},
    "result": {"result"},
    "completion": {"completion","result"},
    "conclusion": {"conclusion","result"},
}


def configure(schema):
    properties = {name:{"type":"string"} for name in ("kind","modality","description","timing")}
    properties.update(startSeconds={"type":"number"},endSeconds={"type":"number"})
    schema["properties"]["timedObservations"] = {"type":"array","items":{"type":"object","properties":properties}}


def collect(rows, video, duration, *, provider=False, bounds=()):
    """Keep source-valid rows, without snapping or relying on a valid candidate."""
    kept = {}
    rejected = {"invalid":0,"out-of-range":0,"duplicate":0,"limit":0}
    if not isinstance(rows,list):
        rejected["invalid"] = int(rows is not None)
        return [],rejected
    windows = bounds or ((0,duration),)
    for row in rows[:96]:
        if not isinstance(row,dict) or (not provider and row.get("videoId")!=video):
            rejected["invalid"] += 1
            continue
        details = clean_fields(row,("kind","modality","description","timing"))
        origin = "model" if provider else row.get("origin")
        try:
            start,end = seconds(row.get("startSeconds")),seconds(row.get("endSeconds"))
            if (details.get("kind") not in KINDS or details.get("modality") not in MODALITIES
                    or details.get("timing") not in ("approximate","uncertain") or not details.get("description")
                    or origin not in ORIGINS):
                raise ValueError("Incomplete observation")
        except (TypeError,ValueError):
            rejected["invalid"] += 1
            continue
        if not (0<=start<end<=duration and any(a<=start<end<=b for a,b in windows)):
            rejected["out-of-range"] += 1
            continue
        identifier = digest([video,float(start),float(end),origin,details])[:20]
        if identifier in kept:
            rejected["duplicate"] += 1
            continue
        kept[identifier] = dict(details,id=identifier,videoId=video,origin=origin,startSeconds=start,endSeconds=end)
    rejected["limit"] = max(0,len(rows)-96)
    return list(kept.values()),rejected


def ground(candidate, observations):
    cuts = candidate.get("segments",[candidate])
    contained = [item for item in observations if any(
        cut["startSeconds"]<=item["startSeconds"]<item["endSeconds"]<=cut["endSeconds"] for cut in cuts)]
    text = " ".join(str(item.get(field,"")) for item in (candidate,*cuts)
                    for field in (*CLAIM_FIELDS,"purpose"))
    requirements = [kind for kind,pattern in CLAIMS.items() if re.search(pattern,text,re.IGNORECASE)]
    # An asserted complete sequence must be supported even without a named genre or payoff.
    if not requirements and re.search(r"\b(?:complete (?:story|journey|recipe|experience)|full recipe)\b",text,re.IGNORECASE):
        requirements.append("completion")
    credible = [item for item in contained if item["timing"]!="uncertain"]
    available = {item["kind"] for item in credible}
    reviewed = {item["kind"] for item in credible if item["origin"]!="model"}
    missing = [kind for kind in requirements if not available & SUPPORT[kind]]
    provisional = not missing and any(not reviewed & SUPPORT[kind] for kind in requirements)
    report = dict(status="missing-evidence" if missing else "model-observations" if provisional
                  else "located-observations" if contained else "unverified",
                  scope="sequence" if "segments" in candidate else "highlight",
                  requiredKinds=requirements,missingKinds=missing,selectedObservationIds=[item["id"] for item in contained],
                  observationOrigins=sorted({item["origin"] for item in contained}))
    if missing or provisional:
        # The model may locate a usable interval. Its description remains a reported
        # observation and does not become an unconditional claim in the active copy.
        for field in CLAIM_FIELDS:
            if field in candidate:
                candidate[field] = "Source excerpt" if field=="title" else ""
        for cut in candidate.get("segments",[]):
            cut.update(purpose="Source excerpt",rationale="")
            cut.pop("evidence",None)
        candidate.pop("multimodalEvidence",None)
        if "hashtags" in candidate:
            candidate["hashtags"] = []
    if missing:
        if "editorialScore" in candidate:
            report["originalEditorialScore"] = candidate["editorialScore"]
            candidate["editorialScore"] = 0
            candidate.pop("adaptiveScoring",None)
        report["scope"] = "step-level" if "segments" not in candidate else "incomplete-sequence"
    candidate["editorialGrounding"] = report
    return candidate
