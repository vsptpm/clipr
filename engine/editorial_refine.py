"""Editorial boundary refinement and separate quality dimensions (Sprint 22, EDT-028, EDT-029; evaluation only).

A candidate is judged on four dimensions kept apart: opening (hook), standalone context, spoken payoff and ending.
A strong opening never makes up for an unfinished ending: the ending and the context are gates, not weights.

Boundaries are refined from transcript evidence only: phrases cut at measured pauses (`local_discovery.phrases`),
orthographic sentence cues, the speech that follows, and the source's loudness. Nothing here invents punctuation, words
or meaning. A pause is never taken as proof of a finished thought: an ending is "complete" only when its last words read
as a finished clause (a finite verb form, an answer or a reaction) *and* nothing in the speech that follows shows the
sentence carrying on. The cue lists are hypotheses drawn from Malayalam vlog speech (EDT-004); they are not validated.

Visual payoff is not read (EDT-023): a clip whose payoff is only visual may be judged unfinished, and one that ends on
a spoken line may still miss what is shown.
"""
from __future__ import annotations

import math

from . import local_discovery as ld

VERSION = "editorial-refine-v1"

_CHILLU = {"ൺ": "ണ", "ൻ": "ന", "ർ": "ര", "ൽ": "ല", "ൾ": "ള", "ൿ": "ക",
           "ൔ": "മ", "ൕ": "യ", "ൖ": "ഴ"}
_VIRAMA = "്"


def key(word):
    """A spelling-tolerant form for list lookups: chillu letters and consonant+virama are one letter, joiners are dropped,
    and a final virama is ignored (the recogniser writes "നമ്മള്", "നമ്മൾ" and "നമ്മള" for the same word)."""
    text = word.replace("‍", "").replace("‌", "")
    text = "".join(_CHILLU[c]+_VIRAMA if c in _CHILLU else c for c in text)
    while _VIRAMA+_VIRAMA in text:
        text = text.replace(_VIRAMA+_VIRAMA, _VIRAMA)
    return text.rstrip(_VIRAMA).lower()


def _keys(words):
    return frozenset(key(w) for w in words)


CONTINUING = _keys(ld.CONTINUING | ld.CONNECTIVES | set("""ഇതുവരെ ഇപ്പോഴും എന്നിട്ടും ഒക്കെ ഓൺ ഓഫ് ഇൻ ടു ഫോർ വിത്ത് വിത
    ആൻഡ് ബട്ട് ഓർ ദ എ the a an of to in on for with and but or because like ലൈക്ക് ലൈക ലീകേ ബികോസ് ബകോസ് ബെക്കോസ്""".split()))
CONTINUING_SUFFIXES = tuple(key(s) for s in ld.CONTINUING_SUFFIXES+(
    "ോഴും", "ോളും", "ിലും", "െങ്കിലും", "െങ്കിൽ", "ങ്കി", "ന്നത്", "ണ്ടത്", "േണ്ടത്", "ുന്നതിന്", "ാനും", "ാതെ",
    "ിട്ടാ", "ിട്ടാണ്", "ത്തേക്കും", "ഴത്തേക്കും", "ോട്ടെ", "ുള്ള", "ള്ള"))
# Finite or sentence-final forms in spoken Malayalam (past -ു, future/habitual -ും, copula ആണ്/ഉണ്ട്, negatives, -ാം,
# spoken -ന്നെ). Orthographic only: a hypothesis, read after the continuing checks.
FINITE_SUFFIXES = tuple(key(s) for s in ("ു", "ും", "ാണ്", "ആണ്", "ണ്ട്", "ില്ല", "ല്ല", "ാം", "ന്നു", "ന്നെ", "ട്ടെ", "ണം",
                                        "ായി", "ട്ടോ", "ല്ലോ", "ണ്ടോ", "ാണ", "ിരുന്നു", "ുവാ"))
# Words that cannot open a sentence: prepositions and conjunctions (English in Malayalam speech) and postpositions or
# clitics that lean on what came before. Different from CONTINUING: "ഞാൻ" or "ഒരു" continue at an end but open freely.
DEPENDENT_STARTS = _keys("""ഓൺ ഓഫ് ഇൻ ടു ഫോർ വിത്ത് വിത ആൻഡ് ബട്ട് ഓർ ദാൻ ദാറ്റ് ആസ് of to in on for with and but or than that as
    ആണ് ഉം ഒക്കെ കൂടി തന്നെ പോലെ വരെ ശേഷം മുമ്പ് ആയിട്ട് ആയി എന്ന് എന്നുള്ള എന്നൊക്കെ ആയിരുന്നു""".split())
ANSWERS = _keys("""യെസ് യെസ യാ അതെ ശരി ഓക്കെ ഓകെ നോ ഡൺ താങ്ക്സ് താങ്ക് yes yeah no okay ok thanks done""".split())
FILLERS = _keys(ld.FILLERS | set("ഏർ എർ അർ ഉം ആഹ് ഓഹ് er uh um".split()))
REFERENCES = _keys(ld.REFERENCES | set("ഇത് ഇതാ ഇതാണ് ഇവൻ ഇവന് ഇവിടെ അതിന് അതുകൊണ്ട് അങ്ങനെ ഇങ്ങനെ".split()))
REACTIONS = _keys(ld.REACTIONS)

EDIT_GAP = 1.5        # a silence this long before a start looks like an edit point: a mid-sentence start is a weaker concern
SCENE_GAP = 3.0       # a break this long after an end is structure (an edit), still not proof of a finished thought
BRIDGE_GAP = 2.5      # a short phrase this close after the end, ending mid-sentence, carries the sentence on
SOUND_ROOM = 4.0      # untranscribed sound kept after a finished clause, as a possible reaction


_WEIGHTS = {}


def weight_for(items):
    """One distinctive-word weighting per phrase list (kept with the list it was made from)."""
    found = _WEIGHTS.get(id(items))
    if found is None or found[0] is not items:
        _WEIGHTS.clear()
        found = _WEIGHTS[id(items)] = (items, ld.weigher(items))
    return found[1]


def continuing(word):
    k = key(word)
    return k in CONTINUING or (len(k) > 3 and k.endswith(CONTINUING_SUFFIXES))


def finite(word):
    k = key(word)
    return len(k) >= 3 and not continuing(word) and k.endswith(FINITE_SUFFIXES)


def fragment(word):
    """A cut-off piece: a single letter, or the recogniser's own fragment rule."""
    k = key(word)
    return len(k) <= 1 or ld.fragment(word)


def heard_silence(audio, start, end, least=0.3):
    """True if some `least` seconds of [start, end] are quiet, False if none are, None without audio."""
    if audio is None or audio.envelope is None or end-start < ld.FRAME:
        return None
    step, at, found = ld.FRAME, start, 0.0
    while at < end:
        quiet = audio.silent(at, min(end, at+step))
        if quiet is None:
            return None
        found = found+step if quiet else 0.0
        if found >= least:
            return True
        at += step
    return False


def quiet_share(audio, start, end):
    """The share of 50 ms frames in [start, end] heard as quiet, or None without audio."""
    if audio is None or audio.envelope is None or end-start < ld.FRAME:
        return None
    frames = [audio.silent(at, at+ld.FRAME) for at in [start+k*ld.FRAME for k in range(int((end-start)/ld.FRAME))]]
    frames = [f for f in frames if f is not None]
    return sum(frames)/len(frames) if frames else None


# ---- dimensions ------------------------------------------------------------------------------------------------------

def _reactive(item):
    """A phrase that answers or reacts rather than says something new: only fillers or cut-off pieces, or a short phrase
    opening on an answer or a reaction word ("അതെ ഞാൻ")."""
    found = item["words"]
    if not found:
        return True
    if all(key(w) in FILLERS or fragment(w) for w in found):
        return True
    return len(found) <= 3 and (key(found[0]) in ANSWERS or key(found[0]) in REACTIONS)


def absorb(items, last, gap=1.5):
    """The index of the last phrase of the reaction tail after `last`: answers, reactions and hesitations that follow
    within `gap` seconds belong to the ending, not to what comes next."""
    through = last
    while through+1 < len(items) and items[through]["pauseAfter"] < gap and _reactive(items[through+1]):
        through += 1
    return through


def _sound_end(item):
    return item["speechEnd"]+(ld.TOKEN_TAIL if item["timing"] == "token" else 0.0)


def ending(items, first, last, audio):
    """The ending dimension: verdict complete / uncertain / incomplete, with each cue and its transcript evidence.

    Incomplete: the last words cannot end a sentence (filler, cut-off word, a word that continues), or the speech straight
    after carries the sentence on (speech runs on, a short phrase added within a second, a bridging phrase), or the last
    phrase belongs to the next topic. Complete needs both a closing form (a finite verb form, an answer, a reaction) and a
    boundary after the reaction tail: a heard reaction or untranscribed sound in a transcript gap, a long break, a settled
    pause that is heard as quiet. Word likeness with the next speech is reported but not used: with noisy recognition it is low everywhere.
    Everything else is uncertain.

    A phrase list made with other language rules (`editorial_english.phrases`) is judged by those rules instead."""
    rules = getattr(items, "rules", None)
    if rules is not None:
        return rules.ending(items, first, last, audio)
    item = items[last]
    tail = item["words"]
    gap = item["pauseAfter"]
    through = absorb(items, last)
    end_item = items[through]
    cues, evidence = {}, []

    def note(name, value=True, where=item, at=None):
        cues[name] = value
        evidence.append(dict(cue=name, phrase=where["id"], atSeconds=round(at if at is not None else where["end"], 3),
                             text=where["text"][-80:]))

    incomplete = []
    if through > last:
        note("reaction-tail-kept", " / ".join(p["text"] for p in items[last+1:through+1])[:60], where=end_item)
    if gap < ld.END_PAUSE and through == last:
        note("speech-runs-on", round(gap, 2)); incomplete.append("speech-runs-on")
    if tail and len(tail) > 1 and (fragment(tail[-1]) or key(tail[-1]) in FILLERS) and not continuing(tail[-2]) \
            and key(tail[-2]) not in FILLERS and not fragment(tail[-2]) and finite(tail[-2]):
        # A hesitation after a finished clause ("ഞാൻ കരഞ്ഞു ഞ"): the clause is judged, the hesitation is noted.
        note("trailing-hesitation", tail[-1])
        tail = tail[:-1]
    if tail:
        last_word = tail[-1]
        if key(last_word) in FILLERS:
            note("ends-on-filler", last_word); incomplete.append("ends-on-filler")
        elif fragment(last_word):
            note("ends-on-fragment", last_word); incomplete.append("ends-on-fragment")
        elif continuing(last_word):
            note("ends-mid-sentence", last_word); incomplete.append("ends-mid-sentence")
        elif finite(last_word):
            note("finite-form", last_word)
        if key(last_word) in ANSWERS:
            note("ends-on-answer", last_word)
        if any(key(w) in REACTIONS for w in tail[-2:]):
            note("ends-on-reaction")
    after_gap = end_item["pauseAfter"]
    following = items[through+1] if through+1 < len(items) else None
    if following and following["words"]:
        if after_gap < 1.0 and len(following["words"]) <= 3:
            note("next-phrase-adds-on", following["text"], where=following, at=following["start"])
            incomplete.append("next-phrase-adds-on")
        elif after_gap < BRIDGE_GAP and len(following["words"]) <= 4 and continuing(following["words"][-1]) \
                and through+2 < len(items) and following["pauseAfter"] < BRIDGE_GAP:
            note("next-phrase-bridges-on", following["text"], where=following, at=following["start"])
            incomplete.append("next-phrase-bridges-on")
        if after_gap < 1.0 and key(following["words"][0]) in _keys(["കാരണം", "ബികോസ്", "ബകോസ്", "because"]):
            note("next-phrase-explains", following["text"][:40], where=following, at=following["start"])
    weight = weight_for(items)
    moved = ld.drift(items, first, last, weight)
    if moved and moved["withNext"] > moved["withClip"]+0.05 and moved["clipWithNext"] < 0.1:
        note("topic-drift", moved); incomplete.append("topic-drift")
    boundary = []
    if audio is not None and following is not None and after_gap >= 0.3:
        quiet = heard_silence(audio, _sound_end(end_item), following["speechStart"]-0.02)
        share = quiet_share(audio, _sound_end(end_item), following["speechStart"]-0.02)
        cues["silence-heard"] = quiet
        if share is not None:
            cues["quiet-share"] = round(share, 2)
        if share is not None and share < 0.4 and after_gap >= 1.0:
            note("sound-in-gap", round(after_gap, 2), where=end_item, at=_sound_end(end_item)); boundary.append("sound-in-gap")
        elif quiet is True and after_gap >= 1.2:
            boundary.append("settled-pause")
    elif audio is None and after_gap >= 1.2:
        boundary.append("settled-pause")
    if audio is not None and audio.reaction(end_item["end"]-1.0, end_item["end"]+1.5):
        note("heard-reaction", where=end_item); boundary.append("heard-reaction")
    if after_gap >= SCENE_GAP:
        note("long-break-after", round(min(after_gap, 99.0), 2), where=end_item); boundary.append("long-break-after")
    if following is not None:
        body = [w for p in items[first:through+1] for w in p["words"]]
        nxt = [w for p in items[through+1:through+12] if p["start"] < end_item["end"]+ld.CONTEXT_SECONDS for w in p["words"]]
        if len(nxt) >= 6 and body:
            shared = ld.cosine(ld.vector(body, weight), ld.vector(nxt, weight))
            cues["next-likeness"] = round(shared, 3)     # reported only: noisy recognition keeps it low everywhere
    else:
        boundary.append("end-of-source")
    answered = any(key(w) in ANSWERS or key(w) in REACTIONS for p in items[last+1:through+1] for w in p["words"])
    closing = [c for c in ("finite-form", "ends-on-answer", "ends-on-reaction") if c in cues] or (["reaction-tail"] if answered else [])
    if incomplete:
        verdict = "incomplete"
    elif closing and boundary and "next-phrase-explains" not in cues:
        verdict = "complete"
    else:
        verdict = "uncertain"
    return dict(verdict=verdict, cues=cues, evidence=evidence, against=incomplete, closing=closing, boundary=boundary,
                through=through)


def context(items, first, last):
    """The standalone-context dimension: can the clip be followed without what came before? pass / concern / fail.
    A phrase list made with other language rules is judged by those rules."""
    rules = getattr(items, "rules", None)
    if rules is not None:
        return rules.context(items, first, last)
    item = items[first]
    head = item["words"]
    before = items[first-1] if first else None
    gap = item["pauseBefore"]
    cues, evidence = {}, []

    def note(name, value=True, where=item):
        cues[name] = value
        evidence.append(dict(cue=name, phrase=where["id"], atSeconds=round(where["start"], 3), text=where["text"][:80]))

    edit = gap >= EDIT_GAP
    if head and key(head[0]) in DEPENDENT_STARTS:
        note("starts-on-continuing-word", head[0])
    if head and key(head[0]) in _keys(ld.CONNECTIVES):
        note("starts-on-connective", head[0])
    if before is not None and before["words"] and gap < EDIT_GAP and continuing(before["words"][-1]):
        note("starts-mid-sentence", before["words"][-1], where=before)
    elif before is not None and before["words"] and edit and continuing(before["words"][-1]):
        note("starts-after-edit-mid-sentence", before["words"][-1], where=before)
    if before is not None and gap < ld.START_PAUSE:
        note("starts-mid-flow", round(gap, 2))
    opening_words = [w for p in items[first:first+3] if p["start"] < item["start"]+8.0 for w in p["words"]]
    references = [w for w in opening_words[:12] if key(w) in REFERENCES]
    if head and key(head[0]) in REFERENCES:
        note("starts-on-reference", head[0])
    elif len(references) >= 2:
        note("early-references", references[:4])
    # Dependence on earlier explanation: the opening's distinctive words were already in play just before, and the clip
    # starts without a pause long enough to look like a new scene.
    if before is not None and not edit:
        weight = weight_for(items)
        prior = [w for p in items[max(0, first-8):first] if p["end"] > item["start"]-40.0 for w in p["words"]]
        shared = ld.cosine(ld.vector(opening_words, weight), ld.vector(prior, weight)) if prior and opening_words else 0.0
        if shared >= 0.3:
            note("continues-earlier-topic", round(shared, 2))
    severe = [c for c in ("starts-mid-sentence", "starts-on-continuing-word") if c in cues]
    mild = [c for c in ("starts-mid-flow", "starts-on-reference", "early-references", "continues-earlier-topic",
                        "starts-after-edit-mid-sentence", "starts-on-connective") if c in cues]
    verdict = "fail" if severe or len(mild) >= 3 else "concern" if mild else "pass"
    return dict(verdict=verdict, cues=cues, evidence=evidence, against=severe+mild)


def payoff(items, first, last, audio):
    """Spoken payoff cues in the last 40 % of the clip: numbers, surprise, reactions, heard reactions. Visual payoff is not
    read (EDT-023), so a low value does not mean the clip has no payoff."""
    begin, end = items[first]["start"], items[last]["end"]
    late = [p for p in items[first:last+1] if p["start"] >= begin+0.6*(end-begin)] or [items[last]]
    cues = {}
    for p in late:
        if ld.numeric(p["text"]):
            cues.setdefault("concrete", p["id"])
        if any(w in ld.SURPRISE for w in p["words"]):
            cues.setdefault("surprise", p["id"])
        if any(key(w) in REACTIONS for w in p["words"]):
            cues.setdefault("reaction", p["id"])
    if audio is not None and audio.reaction(late[0]["start"], end+1.5):
        cues["heard-reaction"] = True
    value = min(1.0, 0.35*len(cues))
    return dict(value=round(value, 3), cues=cues, visual="not read (EDT-023)")


def hook(items, first, audio):
    value, cues, evidence = ld.opening(items, first, audio)
    return dict(value=round(value, 3), cues=cues, evidence=evidence)


def assess(items, pieces, audio):
    """All four dimensions for a clip made of one or more phrase spans (`pieces` = [(first, last), ...], chronological)."""
    first, last = pieces[0][0], pieces[-1][1]
    joins = [ending(items, a, b, audio) for a, b in pieces[:-1]]
    later = [context(items, a, b) for a, b in pieces[1:]]
    result = dict(hook=hook(items, first, audio), context=context(items, first, pieces[0][1]),
                  payoff=payoff(items, pieces[-1][0], last, audio), ending=ending(items, pieces[-1][0], last, audio))
    if len(pieces) > 1:
        # A join must not cut a sentence in two, and a later piece must not open mid-sentence.
        broken = [j for j in joins if j["verdict"] == "incomplete"]+[c for c in later if c["verdict"] == "fail"]
        result["joins"] = dict(count=len(pieces)-1, verdict="broken" if broken else "plausible",
                               note="a multi-part story keeps chronology; whether the meaning holds needs a human check")
    return result


def admissible(dimensions):
    """The gates: a complete ending, context that is not failing, and no broken join."""
    return (dimensions["ending"]["verdict"] == "complete" and dimensions["context"]["verdict"] != "fail"
            and dimensions.get("joins", {}).get("verdict") != "broken")


# ---- boundary refinement -----------------------------------------------------------------------------------------

def span_times(items, pieces, audio, limit=math.inf):
    """Source times for each piece. The last piece keeps its reaction tail and a little air after the last word; after a
    complete ending, untranscribed sound (a possible reaction) is kept up to `SOUND_ROOM` seconds, never into the next
    transcribed speech."""
    times = []
    for index, (a, b) in enumerate(pieces):
        begin, finish = ld.edges(items, a, b)
        if index == len(pieces)-1:
            close = ending(items, a, b, audio)
            through = close["through"]
            finish = ld.edges(items, a, through)[1]
            room = items[through+1]["speechStart"]-0.05 if through+1 < len(items) else _sound_end(items[through])+ld.REACTION_ROOM
            finish = max(finish, min(_sound_end(items[through])+ld.REACTION_ROOM, room))
            if close["verdict"] == "complete" and "sound-in-gap" in close["cues"] and through+1 < len(items):
                finish = max(finish, min(room, _sound_end(items[through])+SOUND_ROOM))
        times.append((round(begin, 3), round(min(finish, limit), 3)))
    return times


def seconds_of(times):
    return sum(b-a for a, b in times)


def refine(items, first, last, audio, *, maximum=60.0, minimum=15.0, limit=math.inf, reach=12, setup=4, trim=10,
           allow_multicut=True):
    """Alternatives for a candidate span, each assessed. Returns (best, alternatives).

    Order of attempts, all chronological, none removing the candidate's central moment:
    1. the original span;
    2. setup recovery: move the start back (up to `setup` phrases, 15 s) while the opening depends on what came before;
    3. ending repair: move the end forward to the first complete ending within `reach` phrases, or back to a complete
       ending that keeps at least 70 % of the clip;
    4. if the repaired clip is too long: start later at a clean opening that keeps the centre;
    5. if that fails: a two-part story, the original opening then a later piece that reaches the complete ending.
    The best alternative passes the gates with the highest rank value; with none admissible, the original is returned."""
    centre = (items[first]["start"]+items[last]["end"])/2
    original = (first, last)
    tried = {}

    def add(kind, pieces, note=""):
        pieces = tuple(pieces)
        if pieces in tried:
            return
        times = span_times(items, pieces, audio, limit)
        seconds = seconds_of(times)
        if seconds > maximum+1e-6 or seconds < minimum-1e-6:
            return
        dims = assess(items, pieces, audio)
        tried[pieces] = dict(kind=kind, pieces=[list(p) for p in pieces], cuts=[list(t) for t in times],
                             seconds=round(seconds, 3), dimensions=dims, admissible=admissible(dims), note=note)

    add("original", [original])
    starts = [first]
    # 2. setup recovery
    a = first
    for _ in range(setup):
        if context(items, a, last)["verdict"] == "pass" or a == 0 or items[first]["start"]-items[a-1]["start"] > 15.0:
            break
        a -= 1
        while a > 0 and not items[a]["words"]:          # a phrase with no words is never a start
            a -= 1
        if not items[a]["words"]:
            break
        starts.append(a)
        add("setup-recovered", [(a, last)], f"start moved back to {items[a]['start']:.2f} s")
    # 3. ending repair, for each start tried
    for s in starts:
        for b in range(last, min(len(items), last+reach+1)):
            if ending(items, s, b, audio)["verdict"] == "complete":
                add("ending-extended" if b > last else ("original" if s == first else "setup-recovered"), [(s, b)],
                    f"end moved to {items[b]['end']:.2f} s" if b > last else "")
                break
        for b in range(last-1, s, -1):
            if items[b]["end"]-items[s]["start"] < 0.7*(items[last]["end"]-items[first]["start"]):
                break
            if ending(items, s, b, audio)["verdict"] == "complete":
                add("ending-shortened", [(s, b)], f"end moved back to {items[b]['end']:.2f} s")
                break
    # The first complete ending after the original end, whatever its length: the target for steps 4 and 5.
    target = next((b for b in range(last, min(len(items), last+reach+1)) if ending(items, first, b, audio)["verdict"] == "complete"), None)
    if target is not None:
        whole = seconds_of(span_times(items, [(first, target)], audio, limit))
        if whole > maximum:
            # 4. a later clean opening that keeps the centre
            for s in range(first+1, min(target, first+trim+1)):
                if items[s]["start"] > centre:
                    break
                if items[s]["pauseBefore"] >= ld.START_PAUSE and items[s]["words"]:
                    # Every pause-bounded start is kept for the report; the gates decide whether it may be recommended.
                    add("start-trimmed", [(s, target)], f"start moved on to {items[s]['start']:.2f} s to fit {maximum:.0f} s")
            # 5. two-part story: the original opening (up to 12 s, ending where the sentence is not cut), then a later piece
            if allow_multicut:
                for h in range(first, min(target, first+4)):
                    if items[h]["end"]-items[first]["start"] > 12.0:
                        break
                    if ending(items, first, h, audio)["verdict"] == "incomplete":
                        continue
                    for s in range(h+2, target+1):
                        if items[s]["start"] > centre:
                            break
                        if not items[s]["words"]:
                            continue
                        if context(items, s, target)["verdict"] == "fail":
                            continue
                        add("two-part", [(first, h), (s, target)],
                            f"keeps {items[first]['start']:.2f}-{items[h]['end']:.2f} s, then {items[s]['start']:.2f} s to the end")
    alternatives = sorted(tried.values(), key=lambda x: (not x["admissible"], -rank_value(x["dimensions"], 0.5), x["seconds"]))
    best = next((x for x in alternatives if x["admissible"]), tried.get((original,)) or (alternatives[0] if alternatives else None))
    return best, alternatives


def rank_value(dimensions, content):
    """Order inside the gates: distinctive content 0.45, opening 0.35, spoken payoff 0.20. A hypothesis (EDT-004), not a
    calibrated confidence or a prediction of views. The ending and context are gates and add nothing here."""
    return 100*(0.45*content+0.35*(dimensions["hook"]["value"]+1)/2+0.20*dimensions["payoff"]["value"]
                - 0.05*(dimensions["context"]["verdict"] == "concern"))


def plain_flags(dimensions):
    names = {"speech-runs-on": "ends while speech carries on", "ends-on-filler": "ends on a filler",
             "ends-on-fragment": "ends on a cut-off word", "ends-mid-sentence": "ends mid-sentence",
             "next-phrase-bridges-on": "the sentence carries on after the end", "topic-drift": "last phrase belongs to the next topic",
             "next-phrase-explains": "an explanation follows straight after", "sound-in-gap": "sound after the last word is not transcribed",
             "starts-mid-sentence": "starts mid-sentence", "starts-on-continuing-word": "starts on a word that continues something",
             "starts-on-connective": "starts on a connective", "starts-mid-flow": "starts while speech is running",
             "starts-on-reference": "starts on a reference to something earlier", "early-references": "several early references",
             "continues-earlier-topic": "continues the topic of the speech just before",
             "starts-after-edit-mid-sentence": "starts after an edit, mid-sentence",
             "show-housekeeping": "talks about the show (credits, ratings, contact)"}
    found = list(dimensions["ending"]["cues"])+list(dimensions["context"]["cues"])
    flags = [text for name, text in names.items() if name in found]
    if dimensions["ending"]["verdict"] == "uncertain":
        flags.append("ending not established from the transcript")
    if dimensions.get("joins"):
        flags.append("two-part story: check the meaning holds")
    return flags
