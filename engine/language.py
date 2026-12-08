"""Spoken-language choice and evidence for a project (LNG-001).

The owner chooses Auto, English, Malayalam, Hindi or Mixed (Malayalam with English). Auto is resolved from evidence:
the uploader's declared language and the original-language caption tracks YouTube lists for the video, and the
language a local recogniser reported for the source's speech. The video title is never read: a title in English says
nothing reliable about the speech. When the evidence disagrees, is weak or is absent, the result says so and Studio
asks the owner instead of guessing.
"""
import re

CHOICES = ("auto", "en", "ml", "hi", "mixed")
SUPPORTED = ("en", "ml", "hi")
NAMES = dict(auto="Auto", en="English", ml="Malayalam", hi="Hindi", mixed="Mixed (Malayalam and English)",
             und="Undetermined")
UNDETERMINED = "und"
# Speech detection at or above this probability counts as strong evidence. Faster-whisper reports it per chunk.
STRONG_SPEECH = 0.8


def base(tag):
    return str(tag or "").lower().replace("_", "-").split("-", 1)[0]


def metadata_evidence(info):
    """Language facts from yt-dlp video metadata, without URLs or other payload.

    `automatic_captions` lists every machine-translation target YouTube offers, so only tracks marked as the original
    speech (`-orig`) are evidence of the spoken language. Manually uploaded subtitle tracks are listed as they are.
    """
    if not isinstance(info, dict):
        return None
    declared = info.get("language") if isinstance(info.get("language"), str) else None
    manual = sorted({key for key in (info.get("subtitles") or {}) if isinstance(key, str) and key != "live_chat"})
    original = sorted({key[:-5] for key in (info.get("automatic_captions") or {})
                       if isinstance(key, str) and key.endswith("-orig")})
    return dict(source="youtube-metadata", declared=declared, manualSubtitles=manual[:40],
                automaticOriginal=original[:10])


def speech_evidence(document):
    """The language a local recogniser reported in a saved transcript document, with its per-chunk probabilities."""
    if not isinstance(document, dict):
        return None
    language = document.get("language") or {}
    if language.get("detectedBy") != "recogniser":
        return None     # a declared subtitle language or a backend that does not detect is not speech evidence
    chunks = [item for item in document.get("chunks") or [] if item.get("language")]
    if not chunks and not language.get("detected"):
        return None
    probabilities = [item["probability"] for item in chunks if isinstance(item.get("probability"), (int, float))]
    return dict(source="local-speech", detected=language.get("detected"), detectedBy=language.get("detectedBy"),
                heard=sorted({base(item["language"]) for item in chunks}),
                minimumProbability=min(probabilities) if probabilities else None,
                model=(document.get("origin") or {}).get("model"), scripts=language.get("scripts"))


def votes(evidence):
    """(language, weight, reason) for each piece of evidence. Strong evidence weighs 2, moderate 1, weak 0."""
    found = []
    for item in evidence or ():
        if not item:
            continue
        if item.get("source") == "youtube-metadata":
            if item.get("declared"):
                found.append((base(item["declared"]), 1, f"uploader declared {item['declared']}"))
            for tag in item.get("automaticOriginal") or ():
                found.append((base(tag), 1, f"YouTube original-language captions in {tag}"))
            manual = {base(tag) for tag in item.get("manualSubtitles") or ()}
            if len(manual) == 1:
                tag = next(iter(manual))
                found.append((tag, 2, f"the only uploaded subtitle track is {tag}"))
        elif item.get("source") == "local-speech":
            heard = item.get("heard") or ([base(item["detected"])] if item.get("detected") else [])
            if len(heard) > 1:
                for tag in heard:
                    found.append((tag, 0, f"local speech detection heard {tag} in some parts"))
            elif heard:
                p = item.get("minimumProbability")
                strong = p is not None and p >= STRONG_SPEECH
                found.append((heard[0], 2 if strong else 0,
                              f"local speech detection heard {heard[0]}" + (f" (lowest chunk probability {p:.2f})" if p is not None else "")))
    return found


def resolve(choice, evidence=()):
    """What language Studio uses, and how sure it is.

    Returns selected (the concrete tag every route receives, or `und` when Auto cannot decide), detected (the language
    the evidence points to, if any), status (`chosen`, `confident`, `uncertain` or `none`), mixed, and the reasons.
    """
    if choice not in CHOICES:
        raise ValueError("Choose Auto, English, Malayalam, Hindi or Mixed")
    found = votes(evidence)
    weights = {}
    for tag, weight, _ in found:
        weights[tag] = weights.get(tag, 0) + weight
    named = sorted(weights, key=lambda tag: (-weights[tag], tag))
    detected, status = None, "none"
    if named:
        top = named[0]
        runner = weights[named[1]] if len(named) > 1 else None
        if weights[top] >= 2 and (runner is None or runner == 0):
            detected, status = top, "confident"
        else:
            detected, status = (top if weights[top] > (runner or 0) else None), "uncertain"
    mixed_heard = {tag for tag, _, _ in found} >= {"ml", "en"}
    reasons = [reason for _, _, reason in found]
    if choice == "auto":
        selected = detected if status == "confident" and detected in SUPPORTED else UNDETERMINED
        if status == "confident" and detected not in SUPPORTED:
            status, reasons = "uncertain", reasons + [f"{detected} is not a supported Studio language"]
        return dict(choice=choice, selected=selected, detected=detected, status=status, mixed=mixed_heard,
                    reasons=reasons)
    selected = "ml" if choice == "mixed" else choice
    conflict = status == "confident" and detected not in (selected, None) and not (choice == "mixed" and detected == "en")
    return dict(choice=choice, selected=selected, detected=detected, status="chosen", evidenceStatus=status,
                mixed=choice == "mixed" or mixed_heard, conflict=conflict, reasons=reasons)


def legacy_choice(config):
    """Projects saved before LNG-001 have only a language tag, chosen at creation (English was the default)."""
    choice = config.get("language_choice")
    if choice in CHOICES:
        return choice
    tag = base(config.get("language"))
    return tag if tag in SUPPORTED else "auto"


def is_tag(value):
    return bool(re.fullmatch(r"[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*", value or ""))
