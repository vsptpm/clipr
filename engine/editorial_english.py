"""English editorial rules for smart offline (Sprint 24, EDT-034). Language-specific; the shared parts stay shared.

The Malayalam rules in `editorial_refine` read endings from Malayalam verb forms; an English sentence never matches them,
so smart offline returned no English clip. This module supplies the English counterparts and nothing else:

- phrases: word-timed rows are cut at measured pauses (as for Malayalam) *and* after a word that ends a sentence
  (`.`, `?` or `!` as the recogniser wrote it), so a clip can end exactly where a sentence ends;
- ending: a completed thought needs a closing form (the phrase ends a sentence, or ends on an answer or a reaction) and
  a boundary after it (a settled pause heard as quiet, a heard reaction, a long break). A pause alone is never enough,
  and a sentence mark alone is never enough. A phrase that ends on a comma, a dangling article, preposition or
  conjunction, or that the next words carry on, is incomplete;
- standalone context: a start inside a sentence (the speech before has no sentence end), on a word that cannot open a
  sentence ("of", "which"), on a connective ("and", "so"), on a reference to something earlier ("he", "that"), or on the
  topic just before.

The opening (hook), spoken payoff, refinement, gates, fusion and ranking are shared and unchanged. Sentence marks are
recogniser output (faster-whisper writes them; subtitle files usually carry them): evidence, not truth. Cue lists and
thresholds are hypotheses from English grammar (EDT-004), checked on one public-domain podcast; they are not validated
against human ratings.
"""
from __future__ import annotations

import math
import re

from . import local_discovery as ld

NAME = "en"
TERMINAL = re.compile(r"[.?!][\"'”’)\]]*$")
SOFT_END = re.compile(r"(,|;|:|-|–|—|\.\.\.|…)[\"'”’)\]]*$")

# Words after which an English sentence cannot end: articles, prepositions, conjunctions, auxiliaries, possessives.
CONTINUING = frozenset("""the a an of to in on at for with from by into onto about over under after before between through
during without within upon than and but or nor so because if when while although though since unless until whether that
which who whom whose where as like my your our their his her its this these those is are was were be been being am have
has had do does did will would can could should may might must shall very really just also not gonna wanna""".split())
# Even before a sentence mark these cannot end a sentence ("... and the."): the mark is then a recogniser artefact.
DANGLING = frozenset("the a an of to and but or nor because with from by into onto than if my your our their".split())
# Words that cannot open a sentence: a clip starting on one began inside a sentence.
DEPENDENT_STARTS = frozenset("of to for with than which whom whose nor into onto from by".split())
CONNECTIVES = frozenset("and but so because then also or plus anyway however therefore".split())
REFERENCES = frozenset("he she they it that this these those him her them his its their there".split())
ANSWERS = frozenset("yes yeah yep yup no nope right exactly absolutely okay ok sure true correct definitely indeed".split())
REACTIONS = frozenset("wow haha hahaha ha oh omg whoa damn amazing incredible nice cool laughs laughter".split())
FILLERS = frozenset("um uh er erm hmm mm mhm ah eh".split())
EXPLAINS = frozenset("because cause since".split())

# Talk about the show rather than a story: credits, calls to rate or subscribe, contact details, the intro and outro.
# Two or more in one clip make it unsuitable as a highlight (found on the NASA podcast's intro, guest greeting,
# closing thanks and credits; development evidence from one episode, not validated).
HOUSEKEEPING = ("podcast", "this episode", "subscribe", "rating", "review us", "follow us", "social media", "producer",
                "audio engineer", "thanks for listening", "thank you for listening", "we'll be back", "next week",
                "email us", "let's get started", "brought to you by", "sponsored by", "check out", "link in", ".gov", ".com",
                # interview pleasantries: greeting the guest and thanking them
                "pleasure to be here", "thanks for having me", "thank you for having me", "thank you for inviting",
                "thanks for joining", "taking the time", "join us")

END_PAUSE_AT_SENTENCE = 0.25   # after a sentence mark, this much silence is not "speech running on"
START_PAUSE_AT_SENTENCE = 0.2  # after a sentence mark, this much silence is a clean start
SETTLED_PAUSE = 0.5            # a heard-quiet pause this long after a sentence end is a boundary (Malayalam: 1.2 s)
EARLY_REFERENCES = 3           # referring words in the first 12 that make the opening lean on earlier speech


def word(token):
    return token.lower().strip("\"'“”‘’()[]")


def sentence_end(item):
    return bool(item and item.get("text") and TERMINAL.search(item["text"].strip()))


def soft_end(item):
    return bool(item and item.get("text") and SOFT_END.search(item["text"].strip()))


def fragment(token):
    return len(word(token)) <= 1 and word(token) not in ("a", "i")


class Phrases(list):
    """A phrase list that carries the rules it was made with, so the shared engine applies the English checks."""
    rules = None


def phrases(transcript, pause=ld.PAUSE):
    """Rows cut at measured pauses and after sentence-ending words. Word times cut exactly; a row without word times
    stays whole, as in `local_discovery.phrases`. The fields are the same, so the shared engine reads them unchanged."""
    found = Phrases()
    for row, segment in enumerate(transcript["segments"]):
        start, end, text = float(segment["start"]), float(segment["end"]), (segment.get("text") or "").strip()
        if not text:
            continue
        spoken = [w for w in segment.get("words") or [] if str(w.get("text", "")).strip()]
        if spoken:
            current = []
            for item in spoken:
                entry = (float(item["start"]), float(item["end"]), str(item["text"]).strip())
                if current and (entry[0]-current[-1][1] >= pause or TERMINAL.search(current[-1][2])):
                    found.append(_phrase(row, current))
                    current = []
                current.append(entry)
            found.append(_phrase(row, current))
        else:
            found.append(dict(row=row, start=start, end=end, speechStart=start, speechEnd=end, text=text, timing="segment"))
    for index, item in enumerate(found):
        item["index"] = index
        item["id"] = f"p{index:05d}"
        item["words"] = ld.words(item["text"])
    for index, item in enumerate(found):
        after = found[index+1] if index+1 < len(found) else None
        item["pauseAfter"] = round(after["speechStart"]-item["speechEnd"], 3) if after else math.inf
        item["pauseBefore"] = found[index-1]["pauseAfter"] if index else math.inf
        item["inRow"] = bool(after and after["row"] == item["row"])
    found.rules = RULES
    return found


def _phrase(row, group):
    return dict(row=row, start=group[0][0], end=group[-1][1], speechStart=group[0][0], speechEnd=group[-1][1],
                text=" ".join(item[2] for item in group), timing="word")


def continuing(token):
    return word(token) in CONTINUING


def _reactive(item):
    found = [word(w) for w in item["words"]]
    if not found:
        return True
    if all(w in FILLERS or fragment(w) for w in found):
        return True
    return len(found) <= 3 and (found[0] in ANSWERS or found[0] in REACTIONS)


def absorb(items, last, gap=1.5):
    through = last
    while through+1 < len(items) and items[through]["pauseAfter"] < gap and _reactive(items[through+1]):
        through += 1
    return through


def ending(items, first, last, audio):
    """Same verdicts and fields as the Malayalam `editorial_refine.ending`, from English evidence."""
    from . import editorial_refine as er
    item = items[last]
    tail = [word(w) for w in item["words"]]
    through = absorb(items, last)
    end_item = items[through]
    gap = item["pauseAfter"]
    cues, evidence = {}, []

    def note(name, value=True, where=item, at=None):
        cues[name] = value
        evidence.append(dict(cue=name, phrase=where["id"], atSeconds=round(at if at is not None else where["end"], 3),
                             text=where["text"][-80:]))

    incomplete = []
    closed = sentence_end(item)
    if through > last:
        note("reaction-tail-kept", " / ".join(p["text"] for p in items[last+1:through+1])[:60], where=end_item)
    if through == last and gap < (END_PAUSE_AT_SENTENCE if closed else ld.END_PAUSE):
        note("speech-runs-on", round(gap, 2)); incomplete.append("speech-runs-on")
    if tail:
        last_word = tail[-1]
        if last_word in FILLERS:
            note("ends-on-filler", last_word); incomplete.append("ends-on-filler")
        elif fragment(last_word):
            note("ends-on-fragment", last_word); incomplete.append("ends-on-fragment")
        elif soft_end(item) or last_word in (DANGLING if closed else CONTINUING):
            note("ends-mid-sentence", last_word); incomplete.append("ends-mid-sentence")
        elif closed:
            note("sentence-end", item["text"].strip()[-1])
        if last_word in ANSWERS:
            note("ends-on-answer", last_word)
        if any(w in REACTIONS for w in tail[-2:]):
            note("ends-on-reaction")
    after_gap = end_item["pauseAfter"]
    following = items[through+1] if through+1 < len(items) else None
    if following and following["words"]:
        head = word(following["words"][0])
        lower_start = following["text"].strip()[:1].islower()
        carries = not sentence_end(end_item) or lower_start or head in DEPENDENT_STARTS
        if after_gap < 1.0 and len(following["words"]) <= 3 and carries:
            note("next-phrase-adds-on", following["text"], where=following, at=following["start"])
            incomplete.append("next-phrase-adds-on")
        elif after_gap < er.BRIDGE_GAP and len(following["words"]) <= 4 and continuing(following["words"][-1]) \
                and not sentence_end(following) and through+2 < len(items) and following["pauseAfter"] < er.BRIDGE_GAP \
                and carries:
            note("next-phrase-bridges-on", following["text"], where=following, at=following["start"])
            incomplete.append("next-phrase-bridges-on")
        if after_gap < 1.0 and head in EXPLAINS:
            note("next-phrase-explains", following["text"][:40], where=following, at=following["start"])
    weight = er.weight_for(items)
    moved = ld.drift(items, first, last, weight)
    if moved and moved["withNext"] > moved["withClip"]+0.05 and moved["clipWithNext"] < 0.1:
        note("topic-drift", moved); incomplete.append("topic-drift")
    boundary = []
    settled = sentence_end(end_item) or through > last
    if audio is not None and following is not None and after_gap >= 0.3:
        quiet = er.heard_silence(audio, end_item["speechEnd"], following["speechStart"]-0.02)
        share = er.quiet_share(audio, end_item["speechEnd"], following["speechStart"]-0.02)
        cues["silence-heard"] = quiet
        if share is not None:
            cues["quiet-share"] = round(share, 2)
        if share is not None and share < 0.4 and after_gap >= 1.0:
            note("sound-in-gap", round(after_gap, 2), where=end_item, at=end_item["speechEnd"]); boundary.append("sound-in-gap")
        elif quiet is True and after_gap >= (SETTLED_PAUSE if settled else 1.2):
            boundary.append("settled-pause")
    elif audio is None and following is not None and after_gap >= (SETTLED_PAUSE if settled else 1.2):
        boundary.append("settled-pause")
    if audio is not None and audio.reaction(end_item["end"]-1.0, end_item["end"]+1.5):
        note("heard-reaction", where=end_item); boundary.append("heard-reaction")
    if after_gap >= er.SCENE_GAP:
        note("long-break-after", round(min(after_gap, 99.0), 2), where=end_item); boundary.append("long-break-after")
    if following is not None:
        body = [w for p in items[first:through+1] for w in p["words"]]
        nxt = [w for p in items[through+1:through+12] if p["start"] < end_item["end"]+ld.CONTEXT_SECONDS for w in p["words"]]
        if len(nxt) >= 6 and body:
            cues["next-likeness"] = round(ld.cosine(ld.vector(body, weight), ld.vector(nxt, weight)), 3)
    else:
        boundary.append("end-of-source")
    answered = any(word(w) in ANSWERS or word(w) in REACTIONS for p in items[last+1:through+1] for w in p["words"])
    closing = [c for c in ("sentence-end", "ends-on-answer", "ends-on-reaction") if c in cues] or (["reaction-tail"] if answered else [])
    if incomplete:
        verdict = "incomplete"
    elif closing and boundary and "next-phrase-explains" not in cues:
        verdict = "complete"
    else:
        verdict = "uncertain"
    return dict(verdict=verdict, cues=cues, evidence=evidence, against=incomplete, closing=closing, boundary=boundary,
                through=through)


def context(items, first, last):
    """Same verdicts and fields as the Malayalam `editorial_refine.context`, from English evidence."""
    from . import editorial_refine as er
    item = items[first]
    head = [word(w) for w in item["words"]]
    before = items[first-1] if first else None
    gap = item["pauseBefore"]
    cues, evidence = {}, []

    def note(name, value=True, where=item):
        cues[name] = value
        evidence.append(dict(cue=name, phrase=where["id"], atSeconds=round(where["start"], 3), text=where["text"][:80]))

    edit = gap >= er.EDIT_GAP
    if head and head[0] in DEPENDENT_STARTS:
        note("starts-on-continuing-word", head[0])
    if head and head[0] in CONNECTIVES:
        note("starts-on-connective", head[0])
    open_before = before is not None and before["words"] and not sentence_end(before)
    if open_before and not edit:
        note("starts-mid-sentence", before["words"][-1], where=before)
    elif open_before and edit:
        note("starts-after-edit-mid-sentence", before["words"][-1], where=before)
    if before is not None and gap < (START_PAUSE_AT_SENTENCE if sentence_end(before) else ld.START_PAUSE):
        note("starts-mid-flow", round(gap, 2))
    opening_words = [w for p in items[first:first+3] if p["start"] < item["start"]+8.0 for w in p["words"]]
    references = [w for w in opening_words[:12] if word(w) in REFERENCES]
    if head and head[0] in REFERENCES:
        note("starts-on-reference", head[0])
    elif len(references) >= EARLY_REFERENCES:
        note("early-references", references[:4])
    if before is not None and not edit:
        weight = er.weight_for(items)
        prior = [w for p in items[max(0, first-8):first] if p["end"] > item["start"]-40.0 for w in p["words"]]
        shared = ld.cosine(ld.vector(opening_words, weight), ld.vector(prior, weight)) if prior and opening_words else 0.0
        if shared >= 0.3:
            note("continues-earlier-topic", round(shared, 2))
    spoken = " ".join(p["text"] for p in items[first:last+1]).lower()
    found = [h for h in HOUSEKEEPING if h in spoken]
    if len(found) >= 2:
        note("show-housekeeping", found[:4])
    severe = [c for c in ("starts-mid-sentence", "starts-on-continuing-word", "show-housekeeping") if c in cues]
    mild = [c for c in ("starts-mid-flow", "starts-on-reference", "early-references", "continues-earlier-topic",
                        "starts-after-edit-mid-sentence", "starts-on-connective") if c in cues]
    verdict = "fail" if severe or len(mild) >= 3 else "concern" if mild else "pass"
    return dict(verdict=verdict, cues=cues, evidence=evidence, against=severe+mild)


class _Rules:
    name = NAME
    phrases = staticmethod(phrases)
    ending = staticmethod(ending)
    context = staticmethod(context)


RULES = _Rules()
