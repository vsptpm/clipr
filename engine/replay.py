"""YouTube Most Replayed as audience evidence (EVD-035). No model and no extra request.

yt-dlp returns `heatmap` with the video metadata Clipr already fetches to download a source. This module keeps it,
validates it against the source, and turns its meaningful peaks into optional candidate *nominations* for the
experimental fusion pipeline. A nomination is only a place to look: it passes the same boundary refinement and the same
context and ending gates as every other candidate.

Replay intensity is not a virality score, a quality score or an approval criterion. Viewers also replay to skip an
intro, look for information or re-hear a word. The heatmap is coarse (about 100 markers whatever the length, so a
50-minute video gets 30 s markers) and exists only for published videos with enough views; a missing heatmap is normal.
"""
from __future__ import annotations

import math
import statistics
import time

SOURCE = "youtube-most-replayed"
MIN_MARKERS, MAX_MARKERS = 10, 400


def _version():
    try:
        from yt_dlp.version import __version__
        return __version__
    except ImportError:          # pragma: no cover - yt-dlp is installed with the app
        return None


def validate(markers, duration):
    """(clean markers as [[start, end, value], ...], problems). Empty markers with problems means the data is refused.

    Checks: finite numbers, 0 <= start < end, value in [0, 1], ordered and not overlapping, a plausible count, the first
    marker at the start, and the last marker ending at the source's duration (within one marker or 2 s)."""
    problems = []
    if not isinstance(markers, list) or not markers:
        return [], ["no markers"]
    clean = []
    for index, marker in enumerate(markers):
        try:
            if isinstance(marker, dict):
                start, end, value = float(marker["start_time"]), float(marker["end_time"]), float(marker["value"])
            else:
                start, end, value = (float(x) for x in marker)
        except (KeyError, TypeError, ValueError):
            return [], [f"marker {index} is not three numbers"]
        if not all(math.isfinite(x) for x in (start, end, value)):
            return [], [f"marker {index} is not finite"]
        if not 0 <= start < end:
            return [], [f"marker {index} has impossible times"]
        if not -1e-6 <= value <= 1+1e-6:
            return [], [f"marker {index} intensity {value} is outside 0-1"]
        if clean and start < clean[-1][1]-0.01:
            return [], [f"marker {index} overlaps or goes back in time"]
        clean.append([round(start, 3), round(end, 3), round(min(1.0, max(0.0, value)), 4)])
    if not MIN_MARKERS <= len(clean) <= MAX_MARKERS:
        problems.append(f"{len(clean)} markers is outside {MIN_MARKERS}-{MAX_MARKERS}")
    width = statistics.median(b-a for a, b, _ in clean)
    if duration is None or not duration > 0:
        problems.append("source duration unknown")
    else:
        if clean[0][0] > max(2.0, width):
            problems.append(f"first marker starts at {clean[0][0]:.1f} s, not at the start")
        if abs(clean[-1][1]-float(duration)) > max(2.0, width):
            problems.append(f"markers end at {clean[-1][1]:.1f} s but the source is {float(duration):.1f} s")
    return ([] if problems else clean), problems


def evidence(info, duration, video_id=None):
    """The heatmap from yt-dlp metadata already fetched for a download, validated against `duration`, with provenance.
    Never makes a request. A missing heatmap gives `available: False` with the reason; that is normal."""
    base = dict(source=SOURCE, extractor="yt-dlp", extractorVersion=_version(),
                videoId=video_id or (info.get("id") if isinstance(info, dict) else None),
                retrievedAt=time.strftime("%Y-%m-%dT%H:%M:%S%z"), request="the download's own metadata request (no extra request)",
                sourceDurationSeconds=round(float(duration), 3) if duration else None,
                note="Audience replay intensity: where to look, not a virality score or an approval criterion.")
    raw = info.get("heatmap") if isinstance(info, dict) else None
    if not raw:
        return dict(base, available=False, reason="YouTube offered no Most Replayed data for this video", markers=[])
    markers, problems = validate(raw, duration)
    if problems:
        return dict(base, available=False, reason="Most Replayed data refused: "+"; ".join(problems), markers=[])
    return dict(base, available=True, markers=markers, metadataDurationSeconds=info.get("duration"))


def revalidate(saved, duration):
    """Saved evidence checked again against the media actually published (its probed duration). None unless usable."""
    if not isinstance(saved, dict) or saved.get("source") != SOURCE or not saved.get("available"):
        return None
    markers, problems = validate(saved.get("markers"), duration)
    return None if problems else dict(saved, markers=markers)


def peaks(saved, *, limit=8, separation=60.0, skip_opening=True):
    """Meaningful replay peaks: local maxima clearly above the video's own typical level (median + 2 MAD and 1.5 x the
    median) and standing out from their surroundings (prominence >= 0.1). The opening marker is skipped by default:
    every viewer starts there, so its intensity says little. At most `limit` peaks, `separation` seconds apart."""
    markers = (saved or {}).get("markers") or []
    if len(markers) < 3:
        return []
    values = [m[2] for m in markers]
    median = statistics.median(values)
    spread = statistics.median(abs(v-median) for v in values)
    floor = max(median+2*spread, 1.5*median, 1e-6)
    found = []
    for i in range(1 if skip_opening else 0, len(markers)):
        v = values[i]
        left, right = values[i-1] if i else -1.0, values[i+1] if i+1 < len(values) else -1.0
        if v < floor or v < left or v < right:
            continue
        valley_left = min(values[max(0, i-5):i] or [v])
        valley_right = min(values[i+1:i+6] or [v])
        prominence = v-max(valley_left, valley_right)
        if prominence < 0.1:
            continue
        found.append(dict(index=i, startSeconds=markers[i][0], endSeconds=markers[i][1], value=v, prominence=round(prominence, 4)))
    chosen = []
    for peak in sorted(found, key=lambda p: (-p["value"], p["index"])):
        centre = (peak["startSeconds"]+peak["endSeconds"])/2
        if all(abs(centre-(c["startSeconds"]+c["endSeconds"])/2) >= separation for c in chosen):
            chosen.append(peak)
        if len(chosen) >= limit:
            break
    return sorted(chosen, key=lambda p: p["startSeconds"])


def nominations(items, saved, *, minimum=15.0, maximum=60.0, spans=(30.0, 50.0)):
    """Candidate proposals around each peak, as phrase spans: windows of `spans` seconds centred on the peak marker,
    within the duration limits. Each carries its peak for the report; none carries a score."""
    from .candidate_fusion import phrase_span
    found = []
    for peak in peaks(saved):
        centre = (peak["startSeconds"]+peak["endSeconds"])/2
        for size in spans:
            size = min(max(size, minimum), maximum)
            span = phrase_span(items, max(0.0, centre-size/2), centre+size/2)
            if span and span not in [f["span"] for f in found]:
                found.append(dict(span=span, source="replay-heatmap", picked=False, replayPeak=peak))
    return found
