"""Low-cost evidence and explainable routing for YouTube analysis."""
import re
from dataclasses import dataclass

from .captions import Track, normalize

CATEGORY_TERMS = {
    "daily-vlog": ("daily vlog", "day in my life", "week in my life"),
    "lifestyle": ("lifestyle", "morning routine", "room makeover"),
    "travel": ("travel", "travel vlog", "scenic drive", "walking tour", "road trip"),
    "education": ("lecture", "educational", "tutorial", "explained", "lesson"),
    "gaming": ("gaming", "gameplay", "speedrun", "esports", "playthrough"),
    "beauty": ("makeup", "beauty", "skincare", "hair tutorial"),
    "food": ("cooking", "recipe", "baking", "food preparation"),
    "tech": ("tech", "software", "hardware", "coding"),
    "product-review": ("product review", "unboxing", "hands-on review"),
    "reaction": ("reaction", "reacts"),
    "comedy": ("comedy", "stand up", "sketch comedy"),
    "behind-the-scenes": ("behind the scenes", "making of"),
    "podcast": ("podcast",),
    "interview": ("interview",),
    "mixed": ("mixed content", "variety vlog"),
}
CATEGORIES = tuple(CATEGORY_TERMS)
VISUAL_CATEGORIES = {"travel", "gaming"}
AUDIOVISUAL_CATEGORIES = {"gaming", "reaction", "comedy"}
DIALOGUE_CATEGORIES = {"podcast", "interview", "education"}

STYLE_BY_CATEGORY = {
    "travel": "cinematic", "gaming": "gaming", "education": "educational",
    "podcast": "minimal", "interview": "minimal", "reaction": "fast-paced",
    "comedy": "fast-paced", "food": "creator", "beauty": "creator",
    "product-review": "creator",
}


@dataclass(frozen=True)
class ContentIntelligence:
    primary: str
    secondary: tuple[str, ...]
    confidence: str
    evidence: tuple[dict, ...]
    caption_coverage: float | None
    caption_track_available: bool
    likely_style: str

    def report(self):
        return {
            "primaryCategory": self.primary,
            "secondaryCategories": list(self.secondary),
            "confidence": self.confidence,
            "evidence": list(self.evidence),
            "signals": {
                "captionTrackAvailable": self.caption_track_available,
                "captionCoverage": self.caption_coverage,
                "speechDensity": None,
                "visualImportance": None,
                "audioImportance": None,
                "sceneStructure": None,
                "faces": None,
                "objects": None,
                "screenOrGameplay": None,
                "textOrGraphics": None,
                "narrativeStructure": None,
                "suggestedEditingStyle": self.likely_style,
            },
        }


def classify(duration: float, track: Track | None, *, title: str = "",
             description: str = "", category: str | None = None) -> ContentIntelligence:
    cues = normalize(track.cues, 0, duration) if track else []
    coverage = min(1.0, sum(c.end-c.start for c in cues) / duration) if track else None
    # Bounded text matching produces hints. Neither a title nor a caption track establishes
    # what is visible or audible in the source.
    sources = {
        "title": title[:300],
        "description": description[:2000],
        "captions": " ".join(c.text[:300] for c in cues[:24]),
    }
    sources = {key:" ".join(re.findall(r"\w+", text.casefold())) for key,text in sources.items()}
    evidence = []
    strengths = {}
    for candidate, terms in CATEGORY_TERMS.items():
        for source, text in sources.items():
            matched = next((term for term in terms if f" {term.replace('-', ' ')} " in f" {text} "), None)
            if matched:
                evidence.append({"source": source, "category": candidate, "hint": matched})
                strengths[candidate] = strengths.get(candidate, 0) + {"title": 3,"description": 2,"captions": 1}[source]
    ordered = sorted(strengths, key=lambda item: (-strengths[item], item))
    if category:
        evidence.append({"source": "override", "category": category})
        primary, confidence = category, "user-specified"
    elif not ordered:
        primary, confidence = "unknown", "unknown"
    else:
        top = ordered[0]
        tied = len(ordered)>1 and strengths[top] == strengths[ordered[1]]
        primary = "mixed" if tied else top
        confidence = "medium" if strengths[top]>=3 and not tied else "low"
    return ContentIntelligence(primary, tuple(item for item in ordered if item!=primary),
                               confidence, tuple(evidence), coverage, track is not None,
                               STYLE_BY_CATEGORY.get(primary, "auto"))


def decide_route(requested: str, profile: ContentIntelligence, captions_qualify: bool,
                 *, segment: bool = False) -> dict:
    if requested != "auto":
        strategy = {"transcript":"transcript-first","low":"visual-first","segment":"segment-specific"}.get(requested, requested)
        return dict(mode=requested, strategy=strategy, reason="Explicit analysis mode")
    if segment:
        return dict(mode="segment", strategy="segment-specific", reason="User supplied a source interval")
    if profile.confidence=="user-specified":
        categories = {profile.primary}
    else:
        categories = {item["category"] for item in profile.evidence if item["source"] in ("title","description")}
    if categories & AUDIOVISUAL_CATEGORIES:
        return dict(mode="low", strategy="audio-visual", reason="Content hints suggest action, reactions or audiovisual timing")
    if categories & VISUAL_CATEGORIES:
        return dict(mode="low", strategy="visual-first", reason="Content hints suggest visual highlights across the source")
    if not captions_qualify:
        return dict(mode="low", strategy="visual-first", reason="A qualifying caption track is unavailable")
    if profile.primary in DIALOGUE_CATEGORIES and not categories - DIALOGUE_CATEGORIES:
        return dict(mode="transcript", strategy="transcript-first", reason="Single speech-led category and a qualifying caption track")
    return dict(mode="hybrid", strategy="hybrid", reason="Use available dialogue and verify candidate visuals selectively")
