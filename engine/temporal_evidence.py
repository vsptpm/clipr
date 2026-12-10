"""Timed source observations, separate from editorial candidates and their scores."""
import re

from .observation_contract import KINDS, MODALITIES, REQUIRED, validate_rows

VERSION = "temporal-evidence-v2"
PROMPT = (
    " Return timedObservations independently of clips and stories. Look across the inspected beginning, middle "
    "and ending for distinct significant moments, including short or late events. Each row needs absolute "
    "startSeconds and endSeconds as JSON numbers in seconds from the start of the source, never offsets from a segment. Use the exact field names kind, modality, description and timing. Kinds: "+", ".join(KINDS)+". "
    "Use picture, speech or sound for modality. Use exactly approximate or uncertain for timing. Omit a row if its absolute interval is unknown. Describe only concrete "
    "visible or audible content. Avoid extrapolating an outcome. Include useful observations outside proposed cuts. "
    "An isolated demonstration can be a useful highlight. Claim a result only if the selected footage contains it."
)
CLAIM_FIELDS = ("title","summary","hook","description","rationale","objective","narrativeStructure")
CLAIMS = {
    "reveal": r"\b(?:visual reveal|scenic reveal|final reveal|the reveal|reveal of|scenic overlook|destination)\b",
    "result": r"\b(?:finished dish|finished product|final result|full transformation|comprehensive(?:[, ]+\w+){0,4}\s+demonstration|before.and.after|transformation)\b",
    "completion": r"\b(?:successful outcome|completed action|completes? the challenge|gameplay outcome|victory|defeat|wins? the match)\b",
    "conclusion": r"\b(?:final verdict|conclusion|punchline)\b",
}
SUPPORT = {
    "reveal": {"reveal","discovery"},
    "result": {"result"},
    "completion": {"completion","result"},
    "conclusion": {"conclusion","result"},
}


REVIEWED_ORIGINS = frozenset({"local-media-review", "reviewed-transcript"})


def configure(schema):
    properties = {name:{"type":"string"} for name in ("kind","modality","description","timing")}
    properties.update(startSeconds={"type":"number"},endSeconds={"type":"number"})
    schema["properties"]["timedObservations"] = {"type":"array","items":{
        "type":"object","properties":properties,"required":list(REQUIRED)}}


def collect(rows, video, duration, *, provider=False, bounds=(), revision=None, clock=False):
    return validate_rows(rows,video,duration,provider=provider,bounds=bounds,revision=revision,clock=clock)


def ground(candidate, observations):
    cuts = candidate.get("segments",[candidate])
    contained = [item for item in observations if any(
        cut["startSeconds"]<=item["startSeconds"]<item["endSeconds"]<=cut["endSeconds"] for cut in cuts)]
    text = " ".join(str(item.get(field,"")) for item in (candidate,*cuts)
                    for field in (*CLAIM_FIELDS,"purpose"))
    requirements = [kind for kind,pattern in CLAIMS.items() if re.search(pattern,text,re.IGNORECASE)]
    # An asserted complete sequence must be supported even without a named genre or payoff.
    if not requirements and re.search(r"\b(?:(?:complete|entire|full) (?:story|journey|recipe|experience|explanation|(?:step[- ]by[- ]step )?demonstration|(?:cooking|preparation|editing|production) process|(?:step[- ]by[- ]step )?(?:cooking|manufacturing) process))\b",text,re.IGNORECASE):
        requirements.append("completion")
    credible = [item for item in contained if item["timing"]!="uncertain"]
    available = {item["kind"] for item in credible}
    # Only origins a person produced count as reviewed (EVD-028); any other origin, including a local model's, is provisional.
    reviewed = {item["kind"] for item in credible if item["origin"] in REVIEWED_ORIGINS}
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
        reason = ("The selected footage lacks eligible evidence for the claimed "+", ".join(missing)+"."
                  if missing else "The reported outcome requires source review.")
        if "description" in candidate:
            candidate["description"] = reason
        report["reason"] = reason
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
