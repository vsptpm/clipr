"""Duration policy shared by Studio and the local processing routes."""
import math
import os

NATIVE_SECONDS = 60 * 60
LONG_SECONDS = 4 * NATIVE_SECONDS


def english(language):
    return language.lower().split("-", 1)[0] == "en"


def studio_policy():
    enabled = os.getenv("CLIPR_LONG_FORM") == "1"
    return dict(nativeSeconds=NATIVE_SECONDS, englishSeconds=transcript_limit("en") if enabled else NATIVE_SECONDS,
                otherSeconds=NATIVE_SECONDS, mediaSeconds=media_limit())


def transcript_limit(language):
    configured = float(os.getenv("CLIPR_LOCAL_MAX_SECONDS",str(LONG_SECONDS))) or LONG_SECONDS
    if not math.isfinite(configured) or configured < 0:
        raise ValueError("CLIPR_LOCAL_MAX_SECONDS must be finite and nonnegative")
    return min(LONG_SECONDS if english(language) else NATIVE_SECONDS,configured)


def media_limit():
    if os.getenv("CLIPR_LONG_FORM") == "1":
        return LONG_SECONDS
    return min(LONG_SECONDS, int(os.getenv("CLIPR_MAX_SECONDS", str(NATIVE_SECONDS))))


def check(seconds, ceiling, route):
    if not math.isfinite(seconds) or not 0 < seconds <= ceiling:
        raise ValueError(f"{route} supports sources up to {ceiling/60:g} minutes")


def project(seconds, language):
    policy = studio_policy()
    ceiling = policy["englishSeconds"] if english(language) else policy["otherSeconds"]
    check(seconds, ceiling, "English transcript analysis" if english(language) else "This language")
