"""Shared fixtures for the transcript tests: a synthetic source with known sounds and a recogniser that needs no model.

The recogniser reports every tone burst it finds in the chunk it is given. It validates timing, chunking,
recovery and cleanup. It says nothing about speech recognition accuracy.
"""
import subprocess
import time
import wave
from array import array

PERIOD, LENGTH, FIRST = 7.3, 0.4, 4.3


def bursts(duration):
    """Source times of the tone bursts in a synthetic file."""
    found, start = [], FIRST
    while start+LENGTH <= duration:
        found.append((round(start, 3), round(start+LENGTH, 3)))
        start += PERIOD
    return found


def make_source(path, duration, shift=0.0):
    """An MP4 with sound only: silence with a 0.4 s tone every 7.3 s, the first at 4.3 s (plus `shift`)."""
    expression = f"0.5*sin(2*PI*880*t)*lt(mod(t+{PERIOD-FIRST-shift:g},{PERIOD:g}),{LENGTH:g})"
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-f", "lavfi", "-i", f"aevalsrc='{expression}':s=16000:d={duration}",
                    "-c:a", "aac", "-b:a", "32k", "-f", "mp4", str(path)], check=True, timeout=600)


def tone_recogniser(calls=None, delay=0.0, fail=None, words=True, language="ml"):
    """Finds tone bursts by loudness. `fail(span, attempt)` may raise to simulate a failure."""
    calls = [] if calls is None else calls

    def recognise(audio, requested, span, cancelled):
        calls.append(tuple(span))
        if fail:
            fail(tuple(span), sum(item == tuple(span) for item in calls))
        waited = time.monotonic()
        while time.monotonic()-waited < delay:
            if cancelled():
                from engine.workspace import Cancelled
                raise Cancelled()
            time.sleep(0.02)
        with wave.open(str(audio)) as handle:
            rate = handle.getframerate()
            samples = array("h", handle.readframes(handle.getnframes()))
        step = rate//200
        loud = [max(samples[index:index+step], key=abs) for index in range(0, len(samples), step)]
        loud = [abs(value) > 4000 for value in loud]
        segments, begin = [], None
        for index, on in enumerate([*loud, False]):
            if on and begin is None:
                begin = index
            elif not on and begin is not None:
                a, b = begin*step/rate, index*step/rate
                row = dict(start=a, end=b, text="tone", confidence=0.9)
                if words:
                    row["words"] = [dict(start=a, end=b, text="tone", probability=0.9)]
                segments.append(row)
                begin = None
        return dict(language=language, probability=0.95, segments=segments)
    recognise.calls = calls
    return recognise
