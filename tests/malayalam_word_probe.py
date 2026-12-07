"""Experimental word records for CTC decoding and overlapping research windows."""
import math
import re
import unicodedata


def token_words(tokens, timestamps, duration, offset=0.0):
    """Group display text by whitespace. Only a token emission point is native."""
    if (len(tokens) != len(timestamps) or not math.isfinite(duration) or duration <= 0
            or not math.isfinite(offset) or offset < 0
            or any(not math.isfinite(t) or not 0 <= t <= duration for t in timestamps)
            or any(b < a for a, b in zip(timestamps, timestamps[1:]))):
        raise ValueError("Malformed CTC token timestamps")
    parts = [part.replace("\u2581", " ") for part in tokens]
    text = "".join(parts)
    positions = [i for i, part in enumerate(parts) for _ in part]
    groups = []
    for span in re.finditer(r"\S+", text):
        indices = sorted(set(positions[span.start():span.end()]))
        point, last = (offset+timestamps[i] for i in (indices[0], indices[-1]))
        groups.append(dict(text=unicodedata.normalize("NFC", span.group()), anchor=point, lastToken=last,
                           tokenIndices=indices, timing="inferred-token-group", anchorTiming="recognised-token-point"))
    for row, following in zip(groups, groups[1:]):
        if row["tokenIndices"][-1] != following["tokenIndices"][0] and row["lastToken"] < following["anchor"]:
            row["endEstimate"] = (row["lastToken"]+following["anchor"])/2
    return groups


def route(language, probability, scores):
    """Require both a confident language and headroom over the runner-up."""
    next_score = max((value for key, value in scores if key != language), default=0.0)
    if probability < 0.65 or probability-next_score < 0.20:
        return "uncertain"
    return language if language in ("ml", "en") else "uncertain"


def stitch(chunks, normalise):
    """Use half-open core ownership. Dedup matching edge words with near-identical anchors."""
    out, dropped, duplicate = [], 0, 0
    for left, right, words in chunks:
        first = True
        for row in words:
            anchor = row["anchor"]
            if not left <= anchor < right:
                dropped += 1
                continue
            if first and out and 0 <= anchor-out[-1]["anchor"] < 0.14:
                token = normalise(row["text"])
                if token and token == normalise(out[-1]["text"]):
                    duplicate += 1
                    continue
            first = False
            out.append(row)
    return out, dict(outsideCore=dropped, seamDuplicates=duplicate)
