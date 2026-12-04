"""Compare numeric timestamps with clock strings. Diagnostic only: no value is ever changed."""
import re
from decimal import Decimal

CLOCK = re.compile(r"(?:(\d{1,2}):)?(\d{1,2}):(\d{2})(\.\d{1,3})?", re.ASCII)
SAFE = re.compile(r"[0-9:.]{1,16}", re.ASCII)
FIELDS = {"startSeconds":"startClock","endSeconds":"endClock"}
TOLERANCE = 1.0
PROMPT = (" Also give startClock and endClock for the same two instants as M:SS strings measured from the start "
          "of the source, in every clip and every timedObservations row.")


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


def cross_check(seconds, clock, tolerance=TOLERANCE):
    """Compare a numeric seconds field with a clock field from the same row."""
    try:
        parsed = parse_clock(clock)
    except ValueError:
        return "invalid-clock"
    if type(seconds) not in (int, float) or seconds != seconds or abs(seconds) == float("inf"):
        return "invalid-number"
    if abs(parsed-seconds) <= tolerance:
        return "agree"
    alternative = clock_reading(seconds) if seconds >= 0 else None
    return "clock-digits-copied" if alternative is not None and abs(alternative-parsed) <= tolerance else "disagree"


def compare(item, duration):
    """Report both representations of one row or candidate exactly as received."""
    report = {}
    for number, clock in FIELDS.items():
        seconds, text = item.get(number), item.get(clock)
        status = cross_check(seconds, text)
        entry = dict(seconds=seconds if type(seconds) in (int, float) else None,
                     clock=text if isinstance(text, str) and SAFE.fullmatch(text) else None, status=status)
        if status not in ("invalid-clock",):
            entry["clockSeconds"] = parse_clock(text)
            entry["clockInsideSource"] = 0 <= entry["clockSeconds"] <= duration
        if entry["seconds"] is not None:
            entry["secondsInsideSource"] = 0 <= entry["seconds"] <= duration
        report[number] = entry
    report["agree"] = all(report[number]["status"] == "agree" for number in FIELDS)
    return report


def configure(schema):
    """Add the two experimental string fields beside the numeric ones."""
    for name in ("clips", "timedObservations"):
        item = schema["properties"][name]["items"]
        for clock in FIELDS.values():
            item["properties"][clock] = {"type": "string"}
            item["required"] = [*item["required"], clock]
