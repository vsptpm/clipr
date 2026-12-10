"""Local editorial discovery (Sprint 21: EDT-025, EDT-026, EDT-022, EDT-024). No model, no provider, opt-in.

The rule-based route of sprint 11 (`local_selector.baseline`, "density-v1") reads the transcript in windows and scores each
window's candidates against that window's best, so every window's top moment scores 60. The global ranking then breaks the
tie by start time, and the first windows win: on the owner's 50-minute fitness vlog all five clips came from the first
40 % although all 32 windows were read and nominations were spread evenly (28/33/34 by third). Its word splitter also
drops Malayalam vowel signs, so "distinctive words" were fragments.

This module scores every candidate of the whole source on one scale, with no windows:

1. Phrases. A transcript row is cut at its measured internal pauses (word times where they exist, else the recogniser's
   token points, CAP-012). A clip can start and end inside a 12 s recogniser row at a pause (EDT-022); the caption track
   is cut at the same token, so no caption is lost or split mid-word.
2. Candidates. Every phrase-aligned span inside the duration limits that starts after a pause and ends before one.
3. Features, all read from timestamps: opening (question, surprising or concrete statement, reaction, energy, no generic
   introduction, no connective or reference to something earlier), ending (pause after the last word, no closing filler,
   no connective, no question answered right after, no drift into the next topic, reaction kept), content (distinctive
   words per second, whole-source weights, script-aware) and delivery energy when the audio is given.
4. A larger internal pool (non-overlapping best candidates, default 40) before the final choice, which is best first with a
   penalty for repeating a chosen topic. Coverage is reported, never forced: weak clips are not picked to fill a third.

Word lists are hypotheses for Malayalam, English and transliterated English; they are not calibrated against human
ratings. A visual payoff is invisible to this module (EDT-023): a clip can end before the event its speech leads into.
"""
import argparse
import json
import math
import re
import subprocess
import time
from collections import Counter
from pathlib import Path

VERSION = "local-discovery-v1"
MODEL_ID = "deterministic:editorial-v1"

PAUSE = 0.6              # a silence inside a row that may carry a cut (EDT-022 criterion: >= 0.6 s)
TOKEN_TAIL = 0.3         # a token point is where the token starts; the last token sounds about this long after it
START_PAUSE = 0.45       # a clip starts after at least this much silence, or at the first phrase
END_PAUSE = 0.45         # and ends before at least this much
REACTION_ROOM = 0.8      # silence kept after the last word, for a reaction
POOL = 40
CONTEXT_SECONDS = 20.0   # speech after the end read for topic drift

# Cue words. Malayalam, English, and English as the Malayalam recogniser writes it. Hypotheses, not calibrated.
QUESTIONS = frozenset("""എന്ത് എന്താ എന്താണ് എന്തിനാ എന്തിന് എന്തുകൊണ്ട് എങ്ങനെ എങ്ങനാ എങ്ങിനെ എവിടെ എവിടാ എപ്പോ എപ്പോൾ ആര് ആരാ
ആരാണ് എത്ര ഏത് ഏതാ ഏതാണ് what why how when where who which really വാട്ട് വൈ ഹൗ ഹൌ റിയലി""".split())
SURPRISE = frozenset("""ശരിക്കും ഭയങ്കര ഭയങ്കരം ഭീകര ഭീകരം കിടിലൻ കിടിലം അടിപൊളി പൊളി പൊളിച്ചു സൂപ്പർ ലെവൽ ഞെട്ടി ഞെട്ടിപ്പോയി ഷോക്ക്
ആദ്യമായി ആദ്യം ഇതുവരെ ഒരിക്കലും മാരക മാസ് സീക്രട്ട് രഹസ്യം ഫസ്റ്റ് ബെസ്റ്റ് വേഴ്സ്റ്റ് ക്രേസി ഇൻസെയ്ൻ റെക്കോർഡ് never ever best worst
crazy insane secret record first shocking unbelievable amazing""".split())
NUMBERS = frozenset("""ഒന്ന് രണ്ട് മൂന്ന് നാല് അഞ്ച് ആറ് ഏഴ് എട്ട് ഒമ്പത് പത്ത് ഇരുപത് അമ്പത് നൂറ് ആയിരം ലക്ഷം കോടി ശതമാനം രൂപ കിലോ
ത്രീ ഫോർ ഫൈവ് സിക്സ് സെവൻ എയ്റ്റ് നൈൻ ടെൻ ട്വന്റി ഫിഫ്റ്റി ഹണ്ട്രഡ് തൗസന്റ് കലോറി കാലാറി പ്രോട്ടീൻ പേഴ്സന്റ് കെജി
hundred thousand million percent calories kilo kg protein rupees""".split())
REACTIONS = frozenset("""ഹഹ ഹാഹാ ഹഹഹ ഹാ ഹ വൗ വാവ് അടിപൊളി പൊളി കൊള്ളാം നൈസ് സൂപ്പർ ഓ ഓഹ് അയ്യോ ദൈവമേ wow nice haha oh omg damn""".split())
INTRO = frozenset("""വെൽക്കം വെല്ക്കം വെല്ക്കമ വെൽക്കമ ഹായ് ഹലോ ഗയ്സ് സബ്സ്ക്രൈബ് സബ്സ്ക്രൈബ ചാനൽ ചാനലിലേക്ക് ചൈനഏല ലൈക്ക്
കമന്റ് ബെൽ ഷെയർ ബൈ ഇന്നത്തെ welcome hi hello guys subscribe channel like comment bell share bye""".split())
CONNECTIVES = frozenset("""അപ്പൊ അപ്പോ അപ്പോൾ പിന്നെ എന്നിട്ട് അതുകൊണ്ട് അതോണ്ട് പക്ഷെ പക്ഷേ അല്ലെങ്കിൽ അങ്ങനെ കാരണം ഇനി സോ ആൻഡ് ബട്ട്
ബിക്കോസ് and but so because then also or plus anyway""".split())
REFERENCES = frozenset("""അത് അതാ അതാണ് അതിന്റെ അതിനെ അതിൽ അവൻ അവന് അവന്റെ അവൾ അവര് അവർ അവരുടെ അവിടെ അതുപോലെ അതേ he she they it that
these those him her them his its their there""".split())
FILLERS = frozenset("""ആ അ ഏ ഓ ഉം ഹ്മ് ഹും ഹാ ഓക്കെ ഓകെ ഒക്കെ സോ യ യാ ah uh um hmm ok okay so yeah ya""".split())
ANNOUNCING = CONNECTIVES | frozenset("ആണ് എന്ന് എന്നാൽ the a to of with is".split())
# Words after which a Malayalam sentence carries on (SOV: the finite verb comes last). Determiners, quantifiers and subject
# pronouns, then suffixes of conjunctive participles (-ഇട്ട്, -ത്ത്), "when" (-ുമ്പോ), conditionals (-ാൽ), relative participles
# (-ുന്ന) and genitives (-ുടെ, -ന്റെ). Transliterated English function words too. Hypotheses, read from the grammar.
CONTINUING = frozenset("""ഒരു ഈ ഞാൻ നമ്മൾ നമ്മള നിങ്ങൾ എന്റെ നമ്മുടെ അവന്റെ നിന്റെ വളരെ കുറെ കുറച്ച് നല്ല എല്ലാ ഓഫ് ഓൾസോ ദ ഇൻ ഓൺ
ഫോർ വിത്ത് ആൻഡ് the of in on for with and a an my our""".split())
CONTINUING_SUFFIXES = ("ിട്ട്", "ിട്ട", "ത്ത്", "ുമ്പോ", "ുമ്പോൾ", "മ്പോ", "ാൽ", "ാലും", "ുന്ന", "ുടെ", "ന്റെ", "ൻ്റെ")


def continues(word):
    """Whether a sentence usually carries on after this word (see CONTINUING). A single letter is a recogniser fragment."""
    return bool(word) and (word in CONTINUING or word in CONNECTIVES or word.endswith(CONTINUING_SUFFIXES))


def fragment(word):
    return bool(word) and len(word) <= 1

WORD = re.compile(r"[\wഀ-ൿऀ-ॿ]+", re.UNICODE)


def words(text):
    """Whole words of any script, lower case. Combining vowel signs stay inside their word (unlike `highlights.terms`)."""
    return [token.lower() for token in WORD.findall(text or "") if not token.isdigit()]


def numeric(text):
    return bool(re.search(r"\d", text or "")) or any(word in NUMBERS for word in words(text))


# ---- phrases ------------------------------------------------------------------------------------------------------------

def phrases(transcript, pause=PAUSE):
    """The transcript as phrases: rows cut at measured internal pauses. Each phrase keeps its row and its timing evidence.

    Word times cut exactly. Recogniser token points (Sherpa, CAP-012) cut only before a token that starts a word, so no
    word is split; the end of the last token is estimated as its point plus `TOKEN_TAIL`, never past the next token.
    A row with neither stays whole. `speechStart` and `speechEnd` are the first and last points of speech in the phrase.
    """
    found = []
    for row, segment in enumerate(transcript["segments"]):
        start, end, text = float(segment["start"]), float(segment["end"]), (segment.get("text") or "").strip()
        if not text:
            continue
        spoken = [w for w in segment.get("words") or [] if str(w.get("text", "")).strip()]
        native = segment.get("native") or {}
        points, tokens = native.get("timestamps") or [], native.get("tokens") or []
        groups = []
        if spoken:
            current = []
            for word in spoken:
                item = (float(word["start"]), float(word["end"]), str(word["text"]).strip())
                if current and item[0]-current[-1][1] >= pause:
                    groups.append(current)
                    current = []
                current.append(item)
            groups.append(current)
            for group in groups:
                found.append(dict(row=row, start=group[0][0], end=group[-1][1], speechStart=group[0][0], speechEnd=group[-1][1],
                                  text=" ".join(item[2] for item in group), timing="word"))
        elif (native.get("relativeTo") == "segment-start" and points and len(points) == len(tokens)
              and all(isinstance(p, (int, float)) for p in points)):
            current = []
            for index, (point, token) in enumerate(zip(points, tokens)):
                if current and point-current[-1][0] >= pause and token.startswith(" "):
                    groups.append(current)
                    current = []
                current.append((float(point), token))
            groups.append(current)
            for number, group in enumerate(groups):
                first, last = start+group[0][0], start+group[-1][0]
                following = start+groups[number+1][0][0] if number+1 < len(groups) else end
                begin = start if number == 0 else max(start, first-0.1)
                finish = min(max(last+TOKEN_TAIL, last), following-0.05 if number+1 < len(groups) else end)
                found.append(dict(row=row, start=round(begin, 3), end=round(max(finish, last), 3), speechStart=round(first, 3),
                                  speechEnd=round(last, 3), text="".join(token for _, token in group).strip(), timing="token"))
        else:
            found.append(dict(row=row, start=start, end=end, speechStart=start, speechEnd=end, text=text, timing="segment"))
    for index, item in enumerate(found):
        item["index"] = index
        item["id"] = f"p{index:05d}"
        item["words"] = words(item["text"])
    for index, item in enumerate(found):
        after = found[index+1] if index+1 < len(found) else None
        # Silence after the phrase: from the end of its last sound to the first point of the next phrase.
        item["pauseAfter"] = round(after["speechStart"]-max(item["speechEnd"]+(TOKEN_TAIL if item["timing"] == "token" else 0.0),
                                                            item["speechEnd"]), 3) if after else math.inf
        item["pauseBefore"] = found[index-1]["pauseAfter"] if index else math.inf
        item["inRow"] = bool(after and after["row"] == item["row"])          # ends at a pause inside its row
    return found


def caption_track(transcript, language, pause=PAUSE):
    """A caption track cut at the same phrase boundaries as the clips, so a clip cut inside a row keeps whole captions."""
    from .captions import Track, cue
    return Track("whole-source-transcript", language, True, [
        cue(item["start"], item["end"], item["text"],
            [(w["start"], w["end"], w["text"]) for w in transcript["segments"][item["row"]].get("words") or []
             if item["start"]-1e-6 <= float(w["start"]) and float(w["end"]) <= item["end"]+1e-6] if item["timing"] == "word" else ())
        for item in phrases(transcript, pause)])


# ---- audio --------------------------------------------------------------------------------------------------------------

FRAME = 0.05


def loudness(source, ffmpeg="ffmpeg", rate=8000):
    """Speech loudness every 50 ms in dB, streamed from the source so a long file never sits in memory (list arguments)."""
    import numpy
    command = [ffmpeg, "-nostdin", "-v", "error", "-i", str(source), "-vn", "-ac", "1", "-ar", str(rate), "-f", "s16le", "-"]
    step = int(rate*FRAME)
    values, rest = [], b""
    with subprocess.Popen(command, stdout=subprocess.PIPE) as process:
        while True:
            chunk = process.stdout.read(step*2*2000)
            if not chunk:
                break
            data = rest+chunk
            usable = len(data)//(step*2)*(step*2)
            rest = data[usable:]
            frames = numpy.frombuffer(data[:usable], dtype=numpy.int16).astype(numpy.float32).reshape(-1, step)/32768.0
            values.append(20*numpy.log10(numpy.sqrt((frames**2).mean(axis=1))+1e-5))
        if process.wait():
            raise RuntimeError("ffmpeg could not decode the source audio")
    return numpy.concatenate(values) if values else numpy.zeros(0, dtype=numpy.float32)


class Audio:
    """Loudness lookups relative to the source's own speech level. Absent audio answers None everywhere."""

    def __init__(self, envelope=None, events=()):
        import numpy
        self.envelope = envelope
        self.events = [dict(e) for e in events]
        if envelope is not None and len(envelope):
            loud = envelope[envelope > numpy.percentile(envelope, 30)]
            self.speech, self.spread = float(numpy.median(loud)), float(numpy.std(loud) or 1.0)
            self.quiet = float(numpy.percentile(envelope, 15))

    def level(self, start, end):
        if self.envelope is None or not len(self.envelope) or end <= start:
            return None
        a, b = int(start/FRAME), max(int(start/FRAME)+1, int(end/FRAME))
        part = self.envelope[a:b]
        return None if not len(part) else (float(part.mean())-self.speech)/self.spread

    def silent(self, start, end):
        """Whether the interval is quiet: the source's quietest 15 % plus a margin. None without audio."""
        if self.envelope is None or not len(self.envelope) or end-start < FRAME:
            return None
        part = self.envelope[int(start/FRAME):max(int(start/FRAME)+1, int(end/FRAME))]
        return bool(len(part)) and float(part.mean()) <= self.quiet+6.0

    def reaction(self, start, end):
        return [e for e in self.events if e["start"] < end and e["end"] > start]


REACTION_CLASSES = ("Laughter", "Baby laughter", "Cheering", "Applause", "Gasp", "Screaming")


def reaction_events(source, duration, ffmpeg="ffmpeg", chunk=300.0):
    """Laughter, cheering and gasps from the installed YAMNet (sprint 12), read in `chunk`-second pieces so a 50-minute
    source never sits in memory whole (whole-file analysis peaked at 3.75 GB). Uncalibrated thresholds; reported, not trusted."""
    from . import audio_events
    rules = audio_events.verify()
    names = audio_events.class_names(rules["classes"])
    watch = {label: audio_events.WATCH[label] for label in REACTION_CLASSES}
    model = audio_events.session(rules)
    found, offset = [], 0.0
    while offset < duration:
        wave = audio_events.decode(source, start=offset, duration=chunk+audio_events.PATCH_SECONDS, ffmpeg=ffmpeg)
        if not len(wave):
            break
        batch, starts = audio_events.patches(wave)
        values = audio_events.score(model, batch)
        found += [e for e in audio_events.events(values, starts, names, watch, offset=offset) if e["start"] < offset+chunk]
        offset += chunk
    return [dict(label=e["label"], start=round(e["start"], 3), end=round(min(e["end"], duration), 3), peak=round(e["peak"], 3))
            for e in sorted(found, key=lambda e: e["start"])]


# ---- candidates and features --------------------------------------------------------------------------------------------

def weigher(items):
    counts = Counter(word for item in items for word in set(item["words"]))
    total = max(1, len(items))
    return lambda word: math.log((1+total)/(1+counts.get(word, 0)))


def vector(word_list, weight):
    counts = Counter(word for word in word_list if len(word) >= 3)
    values = {word: (1+math.log(count))*weight(word) for word, count in counts.items()}
    size = math.sqrt(sum(v*v for v in values.values()))
    return {word: value/size for word, value in values.items()} if size else {}


def cosine(a, b):
    return sum(value*b.get(word, 0.0) for word, value in a.items())


def edges(items, first, last):
    """Source times of phrases `first` to `last`: a little air, never into the neighbouring phrase's speech."""
    begin = items[first]["start"]-0.15
    if first:
        before = items[first-1]
        begin = max(begin, (before["speechEnd"]+(TOKEN_TAIL if before["timing"] == "token" else 0)+items[first]["speechStart"])/2)
    finish = items[last]["end"]+0.25
    if last+1 < len(items):
        finish = min(finish, items[last+1]["speechStart"]-0.05)
    return round(max(begin, 0.0), 3), round(max(finish, items[last]["end"]), 3)


def opening(items, first, audio, seconds=6.0):
    """Features of the first seconds of a candidate, with the phrases they come from."""
    start = items[first]["start"]
    span = [item for item in items[first:first+6] if item["start"] < start+seconds] or [items[first]]
    text = " ".join(item["text"] for item in span)
    found = words(text)
    head = items[first]["words"][:2]
    cues, evidence = {}, []

    def note(name, value, item):
        cues[name] = value
        evidence.append(dict(cue=name, phrase=item["id"], atSeconds=item["start"], text=item["text"][:80]))

    for item in span:
        here = item["words"]
        if "question" not in cues and ("?" in item["text"] or any(w in QUESTIONS for w in here)
                                       or any(w.endswith("ോ") and len(w) > 2 for w in here)):
            note("question", 1.0, item)
        if "surprise" not in cues and any(w in SURPRISE for w in here):
            note("surprise", 1.0, item)
        if "concrete" not in cues and numeric(item["text"]):
            note("concrete", 1.0, item)
        if "reaction" not in cues and any(w in REACTIONS for w in here):
            note("reaction", 1.0, item)
    if any(w in INTRO for w in found):
        note("generic-introduction", 1.0, next(item for item in span if any(w in INTRO for w in item["words"])))
    if head and head[0] in CONNECTIVES:
        note("starts-on-connective", 1.0, items[first])
    elif head and head[0] in REFERENCES and first:
        note("starts-on-reference", 1.0, items[first])
    if items[first]["pauseBefore"] < START_PAUSE:
        note("starts-mid-flow", 1.0, items[first])
    elif first and items[first-1]["words"] and continues(items[first-1]["words"][-1]):
        note("starts-mid-sentence", 1.0, items[first])
    if len(items[first]["words"]) <= 1 and items[first]["words"] and items[first]["words"][0] in FILLERS:
        note("starts-on-filler", 1.0, items[first])
    energy = audio.level(start, start+min(seconds, 4.0)) if audio else None
    if energy is not None and energy > 0.5:
        cues["energetic"] = round(energy, 2)
    events = audio.reaction(start, start+seconds) if audio else []
    if events:
        cues["heard-reaction"] = 1.0
        evidence.append(dict(cue="heard-reaction", atSeconds=round(events[0]["start"], 2), text=events[0]["label"]))
    value = (0.35*("question" in cues)+0.25*("surprise" in cues)+0.15*("concrete" in cues)+0.15*("reaction" in cues or "heard-reaction" in cues)
             + 0.15*("energetic" in cues)+0.1*(items[first]["pauseBefore"] >= 1.0)
             - 0.5*("generic-introduction" in cues)-0.35*("starts-on-connective" in cues)-0.2*("starts-on-reference" in cues)
             - 0.4*("starts-mid-flow" in cues)-0.35*("starts-mid-sentence" in cues)-0.2*("starts-on-filler" in cues))
    return max(-1.0, min(1.0, value)), cues, evidence


def drift(items, first, last, weight):
    """EDT-024: does the last phrase belong with what follows rather than with the clip? (tail likeness, body likeness)."""
    if last <= first or last+1 >= len(items):
        return None
    tail = items[last]["words"]
    body = [w for item in items[first:last] for w in item["words"]]
    end = items[last]["end"]
    after = [w for item in items[last+1:last+12] if item["start"] < end+CONTEXT_SECONDS for w in item["words"]]
    if len([w for w in tail if len(w) >= 3]) < 2 or not after or not body:
        return None
    t, b, a = vector(tail, weight), vector(body, weight), vector(after, weight)
    return dict(withClip=round(cosine(t, b), 3), withNext=round(cosine(t, a), 3), clipWithNext=round(cosine(b, a), 3))


def ending(items, first, last, audio, weight):
    item = items[last]
    cues, evidence = {}, []

    def note(name, value, where=item):
        cues[name] = value
        evidence.append(dict(cue=name, phrase=where["id"], atSeconds=where["end"], text=where["text"][-80:]))

    gap = item["pauseAfter"]
    if gap >= 1.0:
        note("long-pause-after", round(min(gap, 99.0), 2))
    elif gap >= END_PAUSE:
        note("pause-after", round(gap, 2))
    else:
        note("speech-runs-on", round(gap, 2))
    tail = item["words"]
    if tail and len(tail) <= 2 and all(w in FILLERS for w in tail):
        note("ends-on-filler", 1.0)
    elif tail and tail[-1] in ANNOUNCING:
        note("ends-announcing-more", 1.0)
    elif tail and continues(tail[-1]):
        note("ends-mid-sentence", 1.0)
    elif tail and fragment(tail[-1]):
        note("ends-on-fragment", 1.0)
    if (tail and (tail[-1] in QUESTIONS or tail[-1].endswith("ോ") or "?" in item["text"]) and gap < 1.0):
        note("ends-on-question-answered-after", 1.0)
    if tail and any(w in REACTIONS for w in tail):
        note("ends-on-reaction", 1.0)
    moved = drift(items, first, last, weight)
    if moved and moved["withNext"] > moved["withClip"]+0.05 and moved["clipWithNext"] < 0.1:
        cues["topic-drift"] = moved
        evidence.append(dict(cue="topic-drift", phrase=item["id"], atSeconds=item["start"], text=item["text"][:80]))
    quiet = audio.silent(item["speechEnd"]+TOKEN_TAIL, item["speechEnd"]+TOKEN_TAIL+max(0.1, min(gap, 1.0))) if audio and gap < 50 else None
    if quiet is not None:
        cues["silence-heard"] = quiet
    events = audio.reaction(item["end"]-1.0, item["end"]+1.5) if audio else []
    if events:
        cues["heard-reaction"] = 1.0
    value = (0.5*("long-pause-after" in cues)+0.3*("pause-after" in cues)-0.6*("speech-runs-on" in cues)
             - 0.3*("ends-on-filler" in cues)-0.3*("ends-announcing-more" in cues)-0.4*("ends-mid-sentence" in cues)
             - 0.2*("ends-on-fragment" in cues)-0.3*("ends-on-question-answered-after" in cues)
             + 0.2*("ends-on-reaction" in cues or "heard-reaction" in cues)-0.4*("topic-drift" in cues)
             + 0.1*(cues.get("silence-heard") is True)-0.2*(cues.get("silence-heard") is False))
    return max(-1.0, min(1.0, value)), cues, evidence


def candidates(items, minimum, maximum, excluded=(), limit=math.inf):
    """(first, last, begin, finish) of every phrase-aligned span inside the limits; pause-bounded where the speech allows.

    A stretch where no pause-bounded span fits still offers its phrases as starts and ends (marked), so no part of the
    source is out of reach."""
    blocked = lambda a, b: any(a < float(y) and b > float(x) for x, y in excluded or ())
    found, covered = [], set()
    for strict in (True, False):
        for first in range(len(items)):
            if strict and not (first == 0 or items[first]["pauseBefore"] >= START_PAUSE):
                continue
            if not strict and first in covered:
                continue
            for last in range(first, len(items)):
                begin, finish = edges(items, first, last)
                finish = min(finish, limit)                      # never past the end of the source
                if finish-begin > maximum or blocked(begin, finish):
                    break
                if finish-begin < minimum:
                    continue
                if strict and items[last]["pauseAfter"] < END_PAUSE:
                    continue
                found.append((first, last, begin, finish, strict))
                if strict:
                    covered.update(range(first, last+1))
    return found


def extend_reaction(items, last, begin, finish, maximum, limit=math.inf):
    """Keep a short reaction that answers the last phrase, and a little silence after the last word (vlog reaction room)."""
    notes = []
    following = items[last+1] if last+1 < len(items) else None
    if (following and following["pauseBefore"] < 1.5 and following["end"]-following["start"] <= 1.6
            and following["words"] and all(w in REACTIONS for w in following["words"])):
        end = min(edges(items, last+1, last+1)[1], limit)
        if end-begin <= maximum:
            last, finish = last+1, end
            notes.append(f"reaction \"{following['text']}\" kept")
    room = items[last+1]["speechStart"]-0.05 if last+1 < len(items) else items[last]["end"]+REACTION_ROOM
    held = min(items[last]["speechEnd"]+(TOKEN_TAIL if items[last]["timing"] == "token" else 0)+REACTION_ROOM, room, limit)
    if held > finish and held-begin <= maximum:
        finish = round(held, 3)
    return last, finish, notes


def score(content, hook, close, body, seconds):
    """0-100. Weights are hypotheses (EDT-004): content 0.30, opening 0.25, ending 0.30, body 0.10, length 0.05."""
    length = 1.0 if 20 <= seconds <= 50 else 0.6
    value = 0.30*content+0.25*(hook+1)/2+0.30*(close+1)/2+0.10*body+0.05*length
    return 100*value


def discover(transcript, *, count=5, minimum=15, maximum=60, excluded=(), audio=None, pool_size=POOL, diversity=25.0):
    """Recommendations for the whole source, in the shape `highlights.build` returns, plus the internal pool."""
    started = time.monotonic()
    if transcript.get("version") != "transcript-v1":
        raise ValueError("Expected a transcript-v1 transcript")
    if not 1 <= count <= 10 or not 0 < minimum <= maximum:
        raise ValueError("Check the number of highlights (1-10) and the duration limits")
    audio = audio or Audio()
    items = phrases(transcript)
    duration = float(transcript["source"]["durationSeconds"])
    if not items:
        return dict(version=VERSION, complete=True, recommendations=[], pool=[], windows=[], rows=0, phrases=0,
                    shortfall=dict(requested=count, returned=0, causes=["The transcript has no speech"]))
    weight = weigher(items)
    spans = candidates(items, minimum, maximum, excluded, limit=duration)
    distinct = [{w for w in item["words"] if len(w) >= 3} for item in items]
    raw, openings, endings = [], {}, {}
    for first, last, begin, finish, strict in spans:
        if first not in openings:
            openings[first] = opening(items, first, audio)
        if (first, last) not in endings:
            endings[(first, last)] = ending(items, first, last, audio, weight)
        seen = set().union(*distinct[first:last+1])
        density = sum(weight(w) for w in seen)/max(finish-begin, 1.0)
        body = sum(bool(any(w in SURPRISE or w in REACTIONS for w in item["words"]) or numeric(item["text"]))
                   for item in items[first:last+1])/max(1, last-first+1)
        raw.append(dict(first=first, last=last, begin=begin, finish=finish, strict=strict, density=density, body=min(1.0, 2*body)))
    # Content on one scale for the whole source: the percentile of a candidate's density among all candidates.
    # Equal densities share their average rank, so a tie never depends on where a candidate sits in the source.
    order = sorted(range(len(raw)), key=lambda i: raw[i]["density"])
    position = 0
    while position < len(order):
        same = position
        while same+1 < len(order) and abs(raw[order[same+1]]["density"]-raw[order[position]]["density"]) < 1e-9:
            same += 1
        for index in order[position:same+1]:
            raw[index]["content"] = (position+same)/2/max(1, len(order)-1)
        position = same+1
    scored = []
    for item in raw:
        hook, opened, opened_evidence = openings[item["first"]]
        close, closed, closed_evidence = endings[(item["first"], item["last"])]
        value = score(item["content"], hook, close, item["body"], item["finish"]-item["begin"])-(10 if not item["strict"] else 0)
        scored.append(dict(item, score=value, hook=hook, close=close, opening=opened, ending=closed,
                           evidence=opened_evidence+closed_evidence))
    # The internal pool: best first, no two overlapping by more than 30 % of the shorter.
    pool = []
    # Ties are broken by a hash of the span, not by its position: an earlier start must never win a tie (the density-v1 bias).
    for item in sorted(scored, key=lambda x: (-x["score"], neutral(x["begin"], x["finish"]))):
        span = (item["begin"], item["finish"])
        if all(overlap(span, (other["begin"], other["finish"])) <= 0.3 for other in pool):
            pool.append(item)
        if len(pool) >= pool_size:
            break
    for item in pool:
        item["vector"] = vector([w for p in items[item["first"]:item["last"]+1] for w in p["words"]], weight)
    chosen, rest = [], list(pool)
    while rest and len(chosen) < count:
        best = min(rest, key=lambda x: (-(x["score"]-repetition(x, chosen, diversity)), neutral(x["begin"], x["finish"])))
        rest.remove(best)
        chosen.append(best)
    recommendations = []
    for rank, item in enumerate(chosen, 1):
        last, finish, notes = extend_reaction(items, item["last"], item["begin"], item["finish"], maximum, limit=duration)
        flags = flags_for(item)
        recommendations.append(dict(
            rank=rank, title=" ".join(items[item["first"]]["text"].split()[:8]), topic="", score=round(item["score"], 1),
            reason=reason(item), startSeconds=item["begin"], endSeconds=finish, durationSeconds=round(finish-item["begin"], 3),
            startRow=f"r{items[item['first']]['row']:05d}", endRow=f"r{items[last]['row']:05d}",
            startPhrase=items[item["first"]]["id"], endPhrase=items[last]["id"],
            third=min(3, int(3*item["begin"]/duration)+1) if duration else 1, reportedBy=[0],
            measuredEdges=items[item["first"]]["timing"] == "word" and items[last]["timing"] == "word",
            text=" ".join(p["text"] for p in items[item["first"]:last+1]), source="deterministic", narrativeFlags=flags,
            cutInsideRow=dict(start=item["first"] > 0 and items[item["first"]-1]["row"] == items[item["first"]]["row"],
                              end=items[last]["inRow"]),
            features=dict(content=round(item["content"], 3), opening=round(item["hook"], 3), ending=round(item["close"], 3),
                          body=round(item["body"], 3)),
            openingCues=item["opening"], endingCues=item["ending"], evidence=item["evidence"], notes=notes))
    third = lambda items_: [sum(1 for x in items_ if min(2, int(3*x["begin"]/duration)) == k) for k in range(3)]
    return dict(
        version=VERSION, complete=True, origin=dict(kind="deterministic", model=MODEL_ID, prompt=VERSION, rows=None),
        source=dict(transcript.get("source", {}), transcriptOrigin=(transcript.get("origin") or {}).get("kind")),
        limits=dict(count=count, minimumSeconds=minimum, maximumSeconds=maximum, excluded=[list(x) for x in excluded or ()],
                    pause=PAUSE, startPause=START_PAUSE, endPause=END_PAUSE, pool=pool_size),
        rows=len(transcript["segments"]), phrases=len(items), phrasesInsideRows=sum(item["inRow"] for item in items),
        windows=[dict(index=0, state="read", startSeconds=items[0]["start"], endSeconds=items[-1]["end"], rows=len(items))],
        coverage=dict(readSeconds=round(items[-1]["end"]-items[0]["start"], 3), unread=[], candidates=len(spans),
                      candidatesByThird=third(raw), poolByThird=third(pool), recommendedByThird=third(chosen),
                      lastCandidateSeconds=max(x["begin"] for x in raw) if raw else None),
        recommendations=recommendations,
        pool=[dict(rank=n, startSeconds=x["begin"], endSeconds=x["finish"], score=round(x["score"], 1), startPhrase=items[x["first"]]["id"],
                   endPhrase=items[x["last"]]["id"], features=dict(content=round(x["content"], 3), opening=round(x["hook"], 3),
                                                                   ending=round(x["close"], 3), body=round(x["body"], 3)),
                   openingCues=x["opening"], endingCues=x["ending"])
              for n, x in enumerate(pool, 1)],
        nominations=len(pool), duplicates=[],
        shortfall=dict(requested=count, returned=len(chosen), causes=[f"only {len(pool)} distinct candidates fit the limits"])
        if len(chosen) < count else None,
        requests=dict(made=0, reused=0, waiting=0, failed=0, abandoned=0, retried=0), deferredUntil=None, automaticRetry=True,
        providerFailure=None, elapsedSeconds=round(time.monotonic()-started, 3))


def neutral(begin, finish):
    """A tie-break that carries no position: a stable hash of the span's times."""
    import hashlib
    return hashlib.sha256(f"{begin:.3f}-{finish:.3f}".encode()).hexdigest()


def repetition(item, chosen, diversity, scene=120.0, nearby=8.0):
    """Penalty for repeating a chosen clip: shared distinctive words, and being in the same scene (within about `scene`
    seconds). Distinct moments, not even coverage: a strong late clip is never displaced by a weak one to fill a third."""
    words_ = max((cosine(item["vector"], c["vector"]) for c in chosen), default=0.0)
    gap = min((max(c["begin"]-item["finish"], item["begin"]-c["finish"], 0.0) for c in chosen), default=math.inf)
    return diversity*words_+nearby*math.exp(-gap/scene)


def overlap(a, b):
    shared = min(a[1], b[1])-max(a[0], b[0])
    return max(0.0, shared)/max(1e-9, min(a[1]-a[0], b[1]-b[0]))


def flags_for(item):
    """Plain-language concerns, the same kind `highlights.narrative_flags` gives. An empty list is not proof of quality."""
    names = {"starts-on-connective": "starts on a connective", "starts-on-reference": "starts on a reference to something earlier",
             "starts-mid-flow": "starts while speech is running", "generic-introduction": "opens on a generic introduction",
             "speech-runs-on": "ends while speech carries on", "ends-on-filler": "ends on a filler",
             "ends-announcing-more": "ends announcing more", "ends-on-question-answered-after": "ends on a question answered right after",
             "topic-drift": "last phrase belongs to the next topic"}
    return [text for key, text in names.items() if key in item["opening"] or key in item["ending"]]


def reason(item):
    good = [name for name in ("question", "surprise", "concrete", "reaction", "heard-reaction", "energetic") if name in item["opening"]]
    close = "ends at a pause" if "long-pause-after" in item["ending"] or "pause-after" in item["ending"] else "ending needs review"
    return f"rule: opening {', '.join(good) or 'plain'}; {close}; distinctive content {round(100*item['content'])}th percentile"


def evidence(source, duration, reactions=True, ffmpeg="ffmpeg"):
    """Loudness and (when the installed YAMNet verifies) reaction events for a local source, with timings. Never downloads."""
    timings, note, events = {}, None, []
    clock = time.monotonic()
    envelope = loudness(source, ffmpeg)
    timings["loudness"] = round(time.monotonic()-clock, 3)
    if reactions:
        clock = time.monotonic()
        try:
            events = reaction_events(source, duration, ffmpeg)
        except (ValueError, OSError, ImportError) as error:
            note = f"reactions not read: {error}"
        timings["reactions"] = round(time.monotonic()-clock, 3)
    return Audio(envelope, events), dict(used=True, reactions=reactions and note is None, seconds=timings, events=len(events),
                                         **(dict(note=note) if note else {}))


def execute(args, transcript, excluded=()):
    """`engine highlights --editorial`: the same result file Studio reads from the other selectors."""
    audio, used = None, dict(used=False, reactions=False, seconds={}, events=0)
    if getattr(args, "source", None):
        audio, used = evidence(args.source, float(transcript["source"]["durationSeconds"]), getattr(args, "reactions", True),
                               getattr(args, "ffmpeg", "ffmpeg"))
    result = discover(transcript, count=args.clips, minimum=args.min_duration, maximum=args.max_duration, excluded=excluded,
                      audio=audio, pool_size=getattr(args, "pool", POOL))
    result["audio"] = used
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(dict(source=result["origin"]["kind"], model=MODEL_ID, complete=result["complete"],
                          recommendations=[[r["rank"], r["startSeconds"], r["endSeconds"], r["score"], r["narrativeFlags"]]
                                           for r in result["recommendations"]], coverage=result["coverage"],
                          elapsed=result["elapsedSeconds"], audio=used), ensure_ascii=False))
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="Local editorial discovery: no model, whole source (Sprint 21, opt-in)")
    parser.add_argument("--transcript", type=Path, required=True)
    parser.add_argument("--source", type=Path, help="Authorised local media, for loudness and pause evidence (optional)")
    parser.add_argument("--reactions", action="store_true", help="Also read laughter and cheering with the installed YAMNet")
    parser.add_argument("--clips", type=int, default=5)
    parser.add_argument("--min-duration", type=float, default=15)
    parser.add_argument("--max-duration", type=float, default=60)
    parser.add_argument("--pool", type=int, default=POOL)
    parser.add_argument("--ffmpeg", default="ffmpeg")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    return execute(args, json.loads(args.transcript.read_text(encoding="utf-8")))


if __name__ == "__main__":
    raise SystemExit(main())
