"""Offline feasibility prototype for bounded windows, clock timestamps and labelled frames.

Nothing in the engine imports this module. It supports docs/TEMPORAL_LOCALISATION.md and makes
no provider request. Every function reports a problem. None of them repairs a timestamp.
"""
import re
from decimal import Decimal

from engine.observation_contract import validate_rows

CLOCK = re.compile(r"(?:(\d{1,2}):)?(\d{1,2}):(\d{2})(\.\d{1,3})?", re.ASCII)


def windows(duration, size, overlap):
    """Cover 0–duration with fixed windows. Each start is a multiple of size minus overlap."""
    duration, size, overlap = (Decimal(str(value)) for value in (duration, size, overlap))
    if not 0 <= overlap < size or duration <= 0:
        raise ValueError("Use a positive duration and an overlap shorter than the window")
    step, start, result = size-overlap, Decimal(0), []
    while True:
        end = min(start+size, duration)
        result.append((float(start), float(end)))
        if end == duration:
            return result
        start += step


def to_source(window, local_seconds):
    """Map a window-relative time to absolute source seconds without losing its fraction."""
    start, end = (Decimal(str(value)) for value in window)
    local = Decimal(str(local_seconds))
    if not 0 <= local <= end-start:
        raise ValueError("Time lies outside its window")
    return float(start+local)


def parse_clock(text):
    """Read M:SS, MM:SS or H:MM:SS with an optional fraction. Anything else is rejected."""
    match = CLOCK.fullmatch(text) if isinstance(text, str) else None
    if not match:
        raise ValueError("Expected a clock time such as 1:44 or 01:44.500")
    hours, minutes, seconds, fraction = match.groups()
    if int(seconds) >= 60 or hours is not None and int(minutes) >= 60:
        raise ValueError("Clock minutes and seconds must be below 60")
    whole = int(hours or 0)*3600 + int(minutes)*60 + int(seconds)
    return float(Decimal(whole) + Decimal(fraction or 0))


def clock_reading(value):
    """Seconds a decimal number would mean if its digits were a clock time (144 as 1:44).

    Returns None where the digits cannot be a clock time, as in 166 or 80.
    """
    number = Decimal(str(value))
    minutes, seconds = divmod(number, 100)
    if number < 100 or seconds >= 60 or minutes >= 60:
        return None
    return float(minutes*60 + seconds)


def clock_diagnosis(value, duration):
    """Classify one numeric timestamp. This labels the value and never changes it."""
    alternative = clock_reading(value)
    inside = 0 <= value <= duration
    if alternative is None or alternative > duration:
        return "plain-seconds" if inside else "outside-source"
    return "ambiguous-clock-digits" if inside else "outside-source-clock-digits-fit"


def cross_check(seconds, clock, tolerance=1.0):
    """Compare a numeric seconds field with a clock field from the same row."""
    try:
        parsed = parse_clock(clock)
    except ValueError:
        return "invalid-clock"
    if abs(parsed-seconds) <= tolerance:
        return "agree"
    return "clock-digits-copied" if clock_reading(seconds) is not None and abs(clock_reading(seconds)-parsed) <= tolerance else "disagree"


def map_window(rows, window, video, duration, revision=None):
    """Turn window-relative provider rows into validated absolute rows for one window."""
    mapped, failures = [], []
    for index, row in enumerate(rows, 1):
        try:
            mapped.append(dict(row, startSeconds=to_source(window, row["startSeconds"]),
                               endSeconds=to_source(window, row["endSeconds"])))
        except (KeyError, TypeError, ValueError, ArithmeticError):
            failures.append(index)
    kept, diagnostics = validate_rows(mapped, video, duration, provider=True, bounds=(window,), revision=revision)
    return kept, diagnostics, failures


def merge(observations, window_list, tolerance=1.0):
    """Join an event cut by a window edge and drop a repeat seen in an overlap.

    Rows from different sources or revisions raise instead of merging.
    """
    if len({(item["videoId"], item["sourceVersion"]) for item in observations}) > 1:
        raise ValueError("Observations come from different sources or revisions")
    edges = {edge for window in window_list for edge in window}
    result = []
    for item in sorted(observations, key=lambda row: (row["startSeconds"], row["endSeconds"])):
        for kept in result:
            same = kept["kind"] == item["kind"] and kept["modality"] == item["modality"]
            overlap = min(kept["endSeconds"], item["endSeconds"]) - max(kept["startSeconds"], item["startSeconds"])
            shorter = min(kept["endSeconds"]-kept["startSeconds"], item["endSeconds"]-item["startSeconds"])
            touches_edge = any(abs(kept["endSeconds"]-edge) <= tolerance or abs(item["startSeconds"]-edge) <= tolerance
                               for edge in edges)
            if same and (overlap >= 0.5*shorter or overlap >= -tolerance and touches_edge):
                kept["startSeconds"] = min(kept["startSeconds"], item["startSeconds"])
                kept["endSeconds"] = max(kept["endSeconds"], item["endSeconds"])
                kept["mergedFrom"] = [*kept.get("mergedFrom", [kept["id"]]), item["id"]]
                break
        else:
            result.append(dict(item))
    return result


def labelled_tiles(video, times, width=320):
    """Decode one frame per requested time and burn the decoded time into it.

    The label comes from the frame index that was actually read, not from the request.
    """
    import cv2
    capture = cv2.VideoCapture(str(video))
    rate = capture.get(cv2.CAP_PROP_FPS)
    tiles = []
    try:
        for requested in times:
            index = round(requested*rate)
            capture.set(cv2.CAP_PROP_POS_FRAMES, index)
            ok, frame = capture.read()
            if not ok:
                raise ValueError(f"No frame at {requested} s")
            decoded = round(index/rate, 3)
            height = round(frame.shape[0]*width/frame.shape[1])
            tile = cv2.resize(frame, (width, height), interpolation=cv2.INTER_AREA)
            cv2.rectangle(tile, (0, 0), (118, 22), (0, 0, 0), -1)
            cv2.putText(tile, f"{decoded:07.3f}s", (4, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
            tiles.append(dict(requested=requested, decoded=decoded, frame=index, image=tile))
    finally:
        capture.release()
    return tiles
