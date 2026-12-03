"""Source-time caption tracks and clip-time projections."""
from dataclasses import dataclass, replace
import html
import re
import unicodedata
from typing import Protocol, Iterable


@dataclass(frozen=True)
class Cue:
    start: float
    end: float
    text: str
    original_start: float
    original_end: float


@dataclass
class Track:
    provider: str
    language: str
    automatic: bool
    cues: list[Cue]


class CaptionProvider(Protocol):
    def tracks(self, start: float, end: float) -> Iterable[Track]: ...


def language_tag(tag):
    if not re.fullmatch(r"[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*", tag):
        raise ValueError("Expected a language tag such as en, en-US, hi or ml")
    return tag.lower()


def plain(text):
    text = html.unescape(re.sub(r"<[^>]*>", "", text))
    return " ".join(text.translate(str.maketrans({"{": "｛", "}": "｝", "\\": "＼", "\0": ""})).split())


def cue(start, end, text):
    return Cue(start, end, plain(text), start, end)


def timestamp(value):
    match = re.fullmatch(r"(?:(\d+):)?([0-5]\d):([0-5]\d)[.,](\d{3})", value)
    if not match:
        raise ValueError("Invalid subtitle timestamp")
    hours, minutes, seconds, millis = match.groups()
    return int(hours or 0)*3600 + int(minutes)*60 + int(seconds) + int(millis)/1000


def parse(text):
    cues = []
    for block in re.split(r"\n[ \t]*\n", text.lstrip("\ufeff").replace("\r\n", "\n").strip()):
        lines = block.strip().splitlines()
        if not lines or lines[0].split(" ", 1)[0] in {"WEBVTT", "NOTE", "STYLE", "REGION"}:
            continue
        index = next((i for i in range(min(2, len(lines))) if "-->" in lines[i]), None)
        if index is None:
            raise ValueError("Malformed subtitle cue")
        a, b = lines[index].split("-->", 1)
        if not b.strip():
            raise ValueError("Missing cue end")
        cues.append(cue(timestamp(a.strip()), timestamp(b.split()[0]), " ".join(lines[index+1:])))
    return cues


def normalize(cues, start, end):
    result = []
    for item in sorted(cues, key=lambda c: (c.start, c.end)):
        if not item.text or not any(ch.isalnum() for ch in item.text) or not 0 <= item.start < item.end:
            continue
        a, b = max(start, item.start), min(end, item.end)
        if a >= b:
            continue
        if result and a < result[-1].end:
            prev = result[-1]
            if prev.text.casefold() == item.text.casefold():
                result[-1] = replace(prev, end=max(prev.end, b), original_end=max(prev.original_end, item.original_end))
                continue
            # Simultaneous tracks share a display line. Keep earlier text until the next cue.
            if a == prev.start:
                if b <= prev.end:
                    continue
                result.pop()
            else:
                result[-1] = replace(prev, end=a)
        result.append(replace(item, start=a, end=b))
    return result


def project(track, start, end):
    return [dict(start=c.start-start, end=c.end-start, text=c.text, sourceStart=c.original_start,
                 sourceEnd=c.original_end, provider=track.provider, language=track.language)
            for c in normalize(track.cues, start, end)]


def choose(tracks, language, start, end, minimum):
    candidates = []
    for track in tracks:
        if track.language.split("-")[0].lower() != language.split("-")[0].lower():
            continue
        cues = normalize(track.cues, start, end)
        # Long titles, sound descriptions and corrupted text should not qualify as speech.
        cues = [c for c in cues if c.original_end-c.original_start <= 45 and "\ufffd" not in c.text
                and not re.fullmatch(r"\[[^\]]+\]|\([^()]+\)|[♪♫].*[♪♫]", c.text)]
        primary = language.split("-")[0]
        scripts = {"en":"LATIN", "hi":"DEVANAGARI", "ml":"MALAYALAM"}
        if primary in scripts and cues:
            letters = [ch for c in cues for ch in c.text if ch.isalpha()]
            if letters and not any(scripts[primary] in unicodedata.name(ch,"") for ch in letters):
                continue
        coverage = sum(c.end-c.start for c in cues) / (end-start)
        if cues and coverage >= minimum:
            filtered = replace(track, cues=cues)
            candidates.append((track.automatic, track.language.lower() != language.lower(), -coverage, filtered))
    return min(candidates, key=lambda item: item[:3])[-1] if candidates else None
