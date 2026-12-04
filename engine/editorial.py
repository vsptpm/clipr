"""Versioned multimodal evidence, scoring and editable recommendations."""
import math

from .content import CATEGORIES

VERSION = "multimodal-v1"
DIMENSIONS = ("hook", "context", "completeness", "information", "visual",
              "emotion", "pacing", "novelty", "entertainment", "payoff")
PROFILES = {
    "default": (15, 15, 12, 10, 10, 8, 10, 5, 5, 10),
    "travel": (12, 8, 9, 4, 27, 9, 9, 6, 6, 10),
    "education": (12, 18, 14, 25, 7, 4, 8, 4, 2, 6),
    "gaming": (15, 8, 6, 5, 17, 8, 10, 5, 15, 11),
    "comedy": (12, 10, 13, 4, 6, 10, 14, 3, 13, 15),
    "transformation": (12, 8, 11, 8, 21, 5, 9, 5, 6, 15),
}
PROFILES_BY_CATEGORY = {"food": "transformation", "beauty": "transformation",
                        "product-review": "transformation", "tech": "education",
                        "reaction": "comedy", "podcast": "education", "interview": "education"}

SIGNALS = ("speechDensity","visualImportance","audioImportance","sceneStructure",
           "faces","objects","screenOrGameplay","textOrGraphics","narrativeStructure")
RECOMMENDATION_FIELDS = {
    "subject": {"type":"string"},
    "captionNeed": {"type":"string","enum":["useful","optional","off","unknown"]},
    "audioTreatment": {"type":"string","enum":["original","normalise","unknown"]},
    "pacing": {"type":"string","enum":["measured","balanced","fast","unknown"]},
    "layout": {"type":"string","enum":["full-frame","fit","center","track","split","unknown"]},
}


def configure(schema):
    fields = schema["properties"]["clips"]["items"]
    properties = fields["properties"]
    properties["evidence"] = {"type":"object","properties":{
        k:{"type":"string"} for k in ("speech","visual","audioEvent")}}
    properties["dimensionScores"] = {"type":"object","properties":{
        k:{"type":"number"} for k in DIMENSIONS}}
    properties["direction"] = {"type":"object","properties":RECOMMENDATION_FIELDS}
    schema["properties"]["observedSignals"] = {"type":"object","properties":{
        key:{"type":"string"} for key in SIGNALS}}
    category = {"type":"string","enum":[*CATEGORIES,"unknown"]}
    schema["properties"]["observedClassification"] = {"type":"object","properties":{
        "primary":category,"secondary":{"type":"array","items":category},
        "evidence":{"type":"string"}}}


def clean_fields(value, keys, limit=240):
    if not isinstance(value,dict):
        return {}
    return {key:value[key].strip()[:limit] for key in keys
            if isinstance(value.get(key),str) and value[key].strip()}


def observed_classification(value):
    fields = clean_fields(value, ("primary","evidence"))
    if fields.get("primary") not in CATEGORIES or not fields.get("evidence"):
        return {}
    secondary = value.get("secondary")
    if isinstance(secondary,list):
        fields["secondary"] = [key for key in CATEGORIES if key!=fields["primary"] and key in secondary]
    return fields


def enrich(clip, profile, mode):
    keys = ("speech",) if mode=="transcript" else ("speech","visual","audioEvent")
    evidence = clean_fields(clip.get("evidence"), keys)
    scores = clip.get("dimensionScores")
    weights = dict(zip(DIMENSIONS,PROFILES.get(PROFILES_BY_CATEGORY.get(profile,profile),PROFILES["default"])))
    if mode=="transcript":
        weights.pop("visual")
    if isinstance(scores,dict) and all(
        type(scores.get(key)) in (int,float) and math.isfinite(scores[key]) and 0<=scores[key]<=100
        for key in weights
    ):
        values = {key:scores[key] for key in weights}
        clip["adaptiveScoring"] = dict(profile=profile, weights=weights,dimensions=values,
                                       version=VERSION,origin="model dimensions",modelScore=clip["editorialScore"])
        clip["editorialScore"] = round(sum(values[k]*w for k,w in weights.items())/sum(weights.values()),1)
    if evidence:
        clip["multimodalEvidence"] = evidence
    supplied = clean_fields(clip.get("direction"), RECOMMENDATION_FIELDS)
    for key,definition in RECOMMENDATION_FIELDS.items():
        if "enum" in definition and supplied.get(key) not in definition["enum"]:
            supplied.pop(key,None)
    layout = supplied.get("layout","unknown")
    # Protect screen elements unless the reviewer elects to crop. Scenery has no interface or text to
    # lose, and black padding left a real travel export with the picture in a quarter of the frame.
    # Protection means no cropping. It is rendered as a blurred fit: black padding left real gaming and
    # food exports with the picture in a third of the frame. Full frame stays a manual choice.
    if profile in ("gaming","education","tech") or layout=="full-frame":
        layout = "fit"
    elif layout=="unknown" or profile=="travel" and layout not in ("center","fit"):
        layout = "center" if profile=="travel" else "fit"
    caption_need = supplied.get("captionNeed","unknown")
    if caption_need=="off" and (evidence.get("speech") or not evidence.get("visual")):
        caption_need = "unknown"
    clip["editingRecommendation"] = dict(
        supplied, layout=layout, captionNeed=caption_need, tracking="single-face" if layout=="track" else "none",
        cropTarget=supplied.get("subject",""), segmentPolicy="continuous",
        sourceBounds=[clip["startSeconds"],clip["endSeconds"]],
        confidence="proposed", captionStyle=clip["captionStyle"],
    )


def editorial_guidance(profile, strategy, mode):
    if mode=="transcript":
        return ("Use caption text as speech evidence. Leave visual and audio observations absent. "
                "Flag a concrete visual question when an edit would depend on it. ")
    return (
        f"Analysis strategy: {strategy}. Content hint: {profile}. "
        "Use the available picture, audio and spoken content to find self-contained moments. "
        "Silent or speech-light actions, visual transformations, demonstrations and reveals can stand alone. "
        "Look for setup and payoff. Audio energy alone is insufficient. "
        "Support a sound-driven highlight with a specific named event or reaction in audioEvent. "
        "If the category differs from the initial hint, report it with concrete evidence. "
        "Give concrete evidence only for signals inspected. Omit unknown observations. "
        "Identify subjects or screen regions to preserve, and suggest captions only when useful. "
    )
