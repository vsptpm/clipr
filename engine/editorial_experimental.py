"""Experimental story completion and ranking (Sprints 27 and 28; EDT-032, EDT-035, EDT-036, EDT-038). Opt-in only.

Nothing here runs unless `candidate_fusion.fuse(..., experimental=True)` is called. Fast offline (density-v1),
editorial-v1 and Smart offline (fusion with its defaults) do not import this module, and Studio does not offer it.

Story completion (English only; Malayalam keeps the Sprint 22 rules unchanged):
- a finished sentence that sets up what follows is not a finished thought (EDT-035): an announcement ("here's the
  thing", "let me explain"), a list announced on the last sentence ("there are two aspects"), a question left for the
  answer, a sentence that opens the next point ("Well, in 2003 ...");
- one closing, greeting, introduction, credit or promotion passage is enough to refuse a clip when it opens the clip
  (its first two sentences) or makes up a quarter of its words, and two such sentences always are (EDT-038); a single
  short passage inside a longer story is kept as a concern;
- subtitle-only input (cue times, no word times, no audio): cue punctuation and cue gaps are not proof of a natural
  boundary (EDT-036). Such an ending is reported as "uncertain" with its reason; with `subtitle_policy="provisional"`
  the clip may still be offered, labelled, when the text evidence is strict (sentence end, a cue gap of 1.2 s, the next
  cue opening a new sentence); with "strict" it is never offered;
- an opening that answers something outside the clip ("Yeah, ...") is a context concern, so the start is moved back;
- a spoken change of topic late in the clip ("anyway", "moving on") makes the ending incomplete; the clip is tried
  again ending before the change.

Ranking (any language): one explainable value from local evidence only. Components are kept apart in the output. The
values order candidates; they are hypotheses (EDT-004), not calibrated confidence and not a prediction of views,
retention or virality. Most Replayed intensity stays out of the value by default (EVD-035: a nomination, never a score).
Selection spreads over the source: a third that already holds its share gives way to a passing story from another third
unless it leads by a clear margin.

Cue lists come from general English usage and from the defects recorded in the roadmap. They are not validated against
human ratings and were not tuned on EVL-022.
"""
from __future__ import annotations

import math
import re

from . import editorial_english as en
from . import editorial_refine as er
from . import local_discovery as ld

VERSION = "editorial-experimental-v1"
NAME = "en-experimental"

# ---- story completion: set-up endings (EDT-035) ----------------------------------------------------------------------

_COUNT = r"(?:two|three|four|five|six|seven|eight|nine|ten|several|a few|a couple of|a number of|many|multiple|some|\d+)"
_LIST_NOUN = (r"(?:things?|reasons?|aspects?|ways?|parts?|points?|kinds?|types?|options?|steps?|questions?|pieces?|"
              r"categories|factors?|sides?|problems?|issues?|areas?|examples?|lessons?|rules?|stages?|phases?|pillars?|"
              r"components?|elements?|approaches|scenarios?|cases?|buckets?|levels?|layers?|challenges?|ideas?|tips?)")
ANNOUNCES = re.compile(
    r"\b(?:here(?:'s| is| are) (?:the thing|the deal|why|what|how|where|an example|the problem|the catch|the question)"
    r"|let me (?:explain|tell you|give you|show you|walk you|put it|back up|ask you|start)"
    r"|i(?:'ll| will) (?:explain|tell you|give you|show you|walk you)"
    r"|let(?:'s| us) (?:talk about|get into|dig into|dive into|start with|look at|move on|go through|break (?:it|that) down)"
    r"|the (?:reason|question|point|thing|problem|answer|key|trick|catch|truth|issue|idea) is"
    r"|what (?:happened|i mean|i found|we found|i learned|we did|i did) (?:was|is)"
    r"|which brings (?:me|us)|that brings (?:me|us)|as follows|the following"
    r"|for example|for instance|in other words|that is to say|think about it this way|picture this|imagine this)\b", re.I)
LIST_ANNOUNCED = re.compile(
    rf"\b(?:there(?: are| were|'re|'s| is| was)|we have|you have|i have|it has|we've got|you've got|i've got|comes down to|boils down to)"
    rf"\b[^.?!]{{0,40}}?\b{_COUNT}\b[^.?!]{{0,30}}?\b{_LIST_NOUN}\b"
    rf"|\b{_COUNT} (?:\w+ ){{0,2}}{_LIST_NOUN}\b[^.?!]{{0,12}}$", re.I)
ENUMERATES = re.compile(r"^\W*(?:first(?:ly)?|one|number one|the first|on (?:the )?one hand|a\)|1[.)]|to begin with|to start with)\b", re.I)
NEW_POINT = re.compile(r"^\W*(?:well|now|so|okay|ok|alright|all right|anyway|anyways)\b\s*,", re.I)
SCENE_SETTING = re.compile(r"^\W*(?:well,? |so,? |now,? )?(?:in \d{4}|back in|at the time|at that time|one day|years ago|"
                           r"when i was|when we were|it was \d{4})\b", re.I)
TAG_QUESTION = 3   # a question of this many words or fewer is a tag ("right?", "you know?"), not a set-up

# ---- story completion: show passages (EDT-038) -------------------------------------------------------------------------

PASSAGES = {
    "closing-thanks": re.compile(
        r"\bthank(?:s| you)(?: so much| very much| again)?,? (?:for (?:joining|coming|being (?:here|on|with)|having me|"
        r"listening|watching|tuning in|your time|taking the time|sharing|stopping by|spending)|to (?:our|my|the) "
        r"(?:guest|listeners|viewers|audience|sponsors?|producers?|team))|\bthanks again\b|\bthank you (?:so|very) much\.?$", re.I),
    "greeting": re.compile(
        r"\b(?:welcome (?:back )?to\b|welcome back\b|welcome,? everyone|(?:hello|hi|hey|greetings),? (?:everyone|everybody|"
        r"folks|guys|friends|and welcome|all)|good (?:morning|afternoon|evening),? (?:everyone|everybody|folks|and welcome))", re.I),
    "host-introduction": re.compile(r"\b(?:i(?:'m| am|'ll be| will be) your host|my name is|this is your host|your host today)\b", re.I),
    "guest-introduction": re.compile(
        r"\b(?:joining (?:me|us) (?:today|now|is|are)|(?:my|our|today's) guest(?: today)?\b|(?:is|are) joining (?:me|us)|"
        r"we(?:'re| are) joined by|i(?:'m| am) joined by|(?:with|have with) (?:me|us) today|please welcome|"
        r"today (?:we|i) have\b|welcome to the (?:show|program|podcast)|great to have you|good to have you|glad to have you)", re.I),
    "episode-introduction": re.compile(
        r"\b(?:(?:in|on) (?:this|today's) (?:episode|show|video|podcast)|today's (?:episode|show|topic)|this week on|"
        r"today (?:we(?:'re| are|'ll| will)|i(?:'m| am|'ll| will)) (?:going to |gonna )?(?:be )?(?:talk|discuss|look|cover|explor)"
        r"|in this video|before we (?:start|begin|get started|dive in))", re.I),
    "outro": re.compile(
        r"\b(?:see you (?:next|in the next|soon|all)|until next time|that(?:'s| is) (?:all|it) for (?:today|this|now)|"
        r"look(?:ing)? forward to (?:talking|chatting|speaking|having you)|talk to you (?:again|soon|next)|stay tuned|"
        r"we(?:'ll| will) be (?:right )?back|thanks for (?:listening|watching)|thank you for (?:listening|watching)|"
        r"that wraps|signing off|take care,? everyone|bye(?:-| )bye|goodbye)", re.I),
    "promotion": re.compile(
        r"\b(?:subscribe|hit the (?:bell|like)|like and (?:share|subscribe)|leave (?:us )?a (?:review|rating|comment)|"
        r"give us a (?:rating|review)|sponsored by|brought to you by|our sponsor|promo code|discount code|"
        r"link (?:is )?in the (?:description|show notes|bio)|check out (?:our|my|the) (?:website|channel|page|newsletter|merch)|"
        r"follow (?:us|me) on|patreon|sign up (?:at|for our)|visit (?:us at|our website))", re.I),
    "credits": re.compile(
        r"\b(?:produced by|edited by|recorded (?:on|at|in)|audio engineer|(?:our|the) producers? (?:is|are)|music (?:is )?by|"
        r"special thanks to|executive producer)", re.I),
}
PASSAGE_SHARE = 0.25   # show passages making up this share of a clip's words leave it without independent value

# ---- story completion: context and topic ---------------------------------------------------------------------------

TOPIC_CHANGE = re.compile(
    r"^\W*(?:(?:okay|ok|alright|all right|so|now|well|and),? )?(?:anyway|anyways|moving on|let(?:'s| us) move on|"
    r"switching gears|changing (?:the )?(?:subject|topic|gears)|on (?:another|a different) note|next question|"
    r"(?:my|the|our) next question|let(?:'s| us) (?:switch|shift|turn to|change)|speaking of which|"
    r"i (?:also )?want(?:ed)? to (?:ask|switch|shift|move|turn)|let me (?:ask|switch|shift|turn) )", re.I)
LATE = 0.6             # a topic change after this share of the clip leaves the ending inside a new topic
SUBTITLE_GAP = 1.2     # cue gap taken as weak boundary evidence without audio (the Malayalam settled-pause value)

# ---- ranking (EDT-032) ----------------------------------------------------------------------------------------------------

CURIOSITY = frozenset("""why how what who when where which whose ever wonder wondered secret truth mistake mistakes nobody
    imagine guess question problem reason""".split())
CURIOSITY_PHRASES = ("what if", "did you know", "have you ever", "you won't believe", "the truth is", "the secret",
                     "nobody tells", "no one tells", "turns out", "the biggest", "the worst", "the best", "the first time",
                     "i'll never forget", "the real reason")
CONTRAST = frozenset("""but however actually instead although though yet except unlike despite whereas nevertheless
    surprisingly suddenly never nothing nobody wrong impossible crazy insane unbelievable shocked shocking incredible
    amazing terrible worst scary dangerous unexpected weird strange failed failure died crash accident""".split()) \
    | frozenset(ld.SURPRISE)
NUMBER_WORDS = frozenset("""hundred thousand million billion trillion percent dollars rupees years months days hours
    minutes miles kilometers twice half double triple""".split()) | frozenset(ld.NUMBERS)
INTRO_WORDS = frozenset("welcome subscribe channel episode podcast hello hi guys everyone".split()) | frozenset(ld.INTRO)
FILLER_WORDS = frozenset(en.FILLERS) | frozenset("like basically literally actually".split()) | frozenset(ld.FILLERS)
WEIGHTS = dict(content=0.30, opening=0.25, payoff=0.15, specifics=0.10, turns=0.10, reactions=0.10)
CONCERN = 5.0          # points off for a context concern (as in `editorial_refine.rank_value`)
STRUCTURE = 4.0        # points off per structural flag (EDT-033), two at most
FILLER = 10.0          # points off times the share of filler words above a tenth
PASSAGE = 8.0          # points off for a short show passage inside the clip
PICKED = 4.0           # points for a selector's final pick, only when `picks_first` is off (otherwise they come first outright)
REPLAY = 0.0           # Most Replayed stays a nomination (EVD-035); raising this needs a recorded owner decision
SAME_STORY = 0.35      # as `candidate_fusion.SAME_STORY`: word likeness above which a clip repeats a chosen story
THIRD_MARGIN = 15.0    # a story from a full third is still taken when it leads the best other story by this much


def sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.?!])[\"'”’)\]]*\s+", text.strip()) if s.strip()]


def setup_ending(last_sentence, following_text=""):
    """Why a finished sentence does not finish the thought: (cue, detail), or None. Text evidence only."""
    words = ld.words(last_sentence)
    if last_sentence.rstrip("\"'”’)]").endswith("?") and len(words) > TAG_QUESTION:
        return "ends-on-question", "a question whose answer comes after the end"
    found = ANNOUNCES.search(last_sentence)
    if found and len(words)-len(ld.words(last_sentence[:found.end()])) <= 8:
        return "ends-on-announcement", found.group(0).lower()
    found = LIST_ANNOUNCED.search(last_sentence)
    if found:
        if following_text and ENUMERATES.search(following_text):
            return "list-announced-not-delivered", found.group(0).lower()
        return "ends-on-list-announcement", found.group(0).lower()
    if following_text and (NEW_POINT.search(last_sentence) or SCENE_SETTING.search(last_sentence)) and len(words) <= 14:
        head = en.word(ld.words(following_text)[0]) if ld.words(following_text) else ""
        if head in en.REFERENCES or head in en.CONNECTIVES:
            return "opens-next-point", f"the next sentence carries it on ({head})"
    return None


def passages(text):
    """Show passages in a sentence: the kinds found."""
    return [kind for kind, pattern in PASSAGES.items() if pattern.search(text)]


def subtitle_only(items, audio):
    """True when nothing measures a boundary: no word times anywhere and no audio evidence."""
    return audio is None and bool(items) and all(p["timing"] == "segment" for p in items)


def ending(items, first, last, audio):
    """The English ending with the experimental checks added. Internally a subtitle-only ending that passes the strict
    text evidence keeps the verdict "complete" with `provisional` set, so boundary repair can find it; `relabel` turns it
    into "uncertain" with its reason before anything is reported."""
    close = en.ending(items, first, last, audio)
    item, through = items[last], close["through"]
    end_item = items[through]
    following = items[through+1] if through+1 < len(items) else None
    cues, against = close["cues"], close["against"]

    def note(name, value, where=item):
        cues[name] = value
        close["evidence"].append(dict(cue=name, phrase=where["id"], atSeconds=round(where["end"], 3), text=where["text"][-80:]))

    found = sentences(item["text"])
    setup = setup_ending(found[-1], following["text"] if following else "") if found and en.sentence_end(item) else None
    if setup:
        note(setup[0], setup[1])
        against.append(setup[0])
    # A spoken change of topic late in the clip: the clip ends inside a new topic.
    begin, finish = items[first]["start"], items[last]["end"]
    for index in range(first+1, last+1):
        if items[index]["start"] >= begin+LATE*(finish-begin) and TOPIC_CHANGE.search(items[index]["text"]):
            note("topic-change-before-end", index, where=items[index])
            against.append("topic-change-before-end")
            break
    if against:
        close["verdict"] = "incomplete"
    if item["timing"] == "segment" and audio is None:
        # Cue times are a subtitler's layout, not measured speech: a cue gap is weak evidence, a sentence mark is text.
        gap = end_item["pauseAfter"]
        boundary = [b for b in close["boundary"] if b != "settled-pause"]
        if following is not None and gap >= SUBTITLE_GAP and "long-break-after" not in boundary:
            boundary.append("cue-gap")
        close["boundary"] = boundary
        cues["subtitle-boundary-unverified"] = round(min(gap, 99.0), 2)
        head = en.word(following["words"][0]) if following and following["words"] else ""
        fresh = following is None or (following["text"].strip()[:1].isupper() and head not in en.CONNECTIVES
                                      and head not in en.DEPENDENT_STARTS and head not in en.REFERENCES)
        if close["verdict"] == "complete":
            if boundary and fresh:
                close["provisional"] = "subtitle timing only: no word times or audio confirm this boundary"
            else:
                close["verdict"] = "uncertain"
                close["reason"] = "subtitle timing only: a sentence mark and a cue gap do not show a natural boundary"
    return close


def context(items, first, last):
    """The English context with single show passages (EDT-038) and answer openings added."""
    found = en.context(items, first, last)
    cues = found["cues"]

    def note(name, value, where):
        cues[name] = value
        found["evidence"].append(dict(cue=name, phrase=where["id"], atSeconds=round(where["start"], 3), text=where["text"][:80]))

    total, inside, kinds, opening_kinds, sentences_found = 0, 0, [], [], 0
    seen_sentences = 0
    for p in items[first:last+1]:
        for sentence in sentences(p["text"]):
            count = len(ld.words(sentence))
            here = passages(sentence)
            total += count
            if here:
                sentences_found += 1
                inside += count
                kinds += [k for k in here if k not in kinds]
                if seen_sentences < 2:
                    opening_kinds += [k for k in here if k not in opening_kinds]
                if "passage" not in cues:
                    cues["passage"] = True
                    found["evidence"].append(dict(cue="show-passage", phrase=p["id"], atSeconds=round(p["start"], 3), text=sentence[:80]))
            seen_sentences += 1
    cues.pop("passage", None)
    severe, mild = [], []
    if kinds:
        share = inside/max(1, total)
        opens = [k for k in opening_kinds if k in ("greeting", "host-introduction", "guest-introduction", "episode-introduction",
                                                   "closing-thanks", "outro")]
        if "show-housekeeping" not in cues and (share >= PASSAGE_SHARE or opens or sentences_found >= 2):
            cues["show-housekeeping"] = dict(kinds=kinds, sentences=sentences_found, share=round(share, 2), opensOn=opens)
            severe.append("show-housekeeping")
        elif "show-housekeeping" not in cues:
            cues["show-passage"] = dict(kinds=kinds, share=round(share, 2))
            mild.append("show-passage")
    head = [en.word(w) for w in items[first]["words"]]
    if first and head and head[0] in en.ANSWERS and items[first]["pauseBefore"] < er.EDIT_GAP:
        note("starts-on-answer", head[0], items[first])
        mild.append("starts-on-answer")
    if severe or mild:
        against = [c for c in found["against"] if c not in severe+mild]
        base_severe = [c for c in against if c in ("starts-mid-sentence", "starts-on-continuing-word", "show-housekeeping")]
        all_mild = [c for c in against if c not in base_severe]+mild
        all_severe = base_severe+severe
        found["verdict"] = "fail" if all_severe or len(all_mild) >= 3 else "concern"
        found["against"] = all_severe+all_mild
    return found


class _Rules:
    name = NAME
    phrases = staticmethod(lambda transcript: phrases(transcript))
    ending = staticmethod(ending)
    context = staticmethod(context)


RULES = _Rules()


def phrases(transcript):
    found = en.phrases(transcript)
    found.rules = RULES
    return found


def phrases_for(transcript):
    """Experimental phrase list: English transcripts get the experimental rules; every other language keeps exactly the
    phrases and rules of the default path (Malayalam stays on the validated Sprint 22 rules)."""
    from . import candidate_fusion as cf
    return phrases(transcript) if cf.rules_for(transcript) is en.RULES else cf.phrases_for(transcript)


def refine(items, first, last, audio, **options):
    """`editorial_refine.refine`, plus one more attempt when a late topic change spoils the ending: the same start,
    ending before the change."""
    best, alternatives = er.refine(items, first, last, audio, **options)
    if best is not None and not best["admissible"]:
        at = best["dimensions"]["ending"]["cues"].get("topic-change-before-end")
        if isinstance(at, int) and at-1 > first:
            again, more = er.refine(items, best["pieces"][0][0], at-1, audio, **options)
            if again is not None and again["admissible"]:
                again = dict(again, kind="topic-trimmed", note=f"ends before the change of topic at {items[at]['start']:.2f} s")
                return again, alternatives+more
    return best, alternatives


FLAGS = {"ends-on-question": "ends on a question the clip does not answer",
         "ends-on-announcement": "ends on a sentence that announces what comes next",
         "ends-on-list-announcement": "ends on a list announced, not delivered in the clip",
         "list-announced-not-delivered": "ends on a list announced; the items come after the end",
         "opens-next-point": "last sentence opens the next point",
         "topic-change-before-end": "the topic changes before the end",
         "subtitle-boundary-unverified": "boundary from subtitle timing only (no word times or audio)",
         "show-passage": "holds a short passage about the show",
         "starts-on-answer": "starts on an answer to something before the clip"}


def relabel(dimensions):
    """Make a provisional subtitle-only ending explicit: verdict "uncertain", with the reason. Returns True if it was."""
    close = dimensions["ending"]
    if close.get("provisional"):
        close["verdict"], close["reason"] = "uncertain", close["provisional"]
        return True
    return False


def extra_flags(dimensions):
    found = list(dimensions["ending"]["cues"])+list(dimensions["context"]["cues"])
    return [text for name, text in FLAGS.items() if name in found]


# ---- ranking ------------------------------------------------------------------------------------------------------------

def _names(text):
    """Capitalised words inside a sentence (not its first word, not "I"): a rough count of names. Latin script only."""
    count = 0
    for sentence in sentences(text):
        for token in sentence.split()[1:]:
            bare = token.strip("\"'“”‘’()[],.;:!?")
            if len(bare) >= 3 and bare[0].isupper() and bare[0].isascii() and not bare.isupper() and bare not in ("I'm", "I've", "I'll", "I'd"):
                count += 1
    return count


def _spoken(items, pieces):
    return [p for a, b in pieces for p in items[a:b+1]]


def opening(items, first, audio, seconds=6.0):
    """The shared opening value with English curiosity, contrast, name, introduction and filler cues added. -1 to 1."""
    value, cues, _ = ld.opening(items, first, audio, seconds)
    start = items[first]["start"]
    span = [p for p in items[first:first+6] if p["start"] < start+seconds] or [items[first]]
    text = " ".join(p["text"] for p in span)
    # About the first six seconds of speech: a row without word times may run much longer than that.
    lowered = [en.word(w) for w in text.split()][:max(8, int(seconds*3))]
    head_text = " ".join(lowered)
    added = {}
    if "question" not in cues and (any(w in CURIOSITY for w in lowered[:8]) or any(p in head_text for p in CURIOSITY_PHRASES)):
        added["curiosity"] = 0.3
    if "surprise" not in cues and any(w in CONTRAST for w in lowered):
        added["contrast-or-surprise"] = 0.2
    if "concrete" not in cues and (any(w in NUMBER_WORDS for w in lowered) or _names(text)):
        added["number-or-name"] = 0.15
    if "generic-introduction" not in cues and (any(w in INTRO_WORDS for w in lowered) or passages(text)):
        added["generic-introduction"] = -0.5
    fillers = sum(1 for w in lowered if w in FILLER_WORDS)
    if lowered and fillers/len(lowered) >= 0.2:
        added["filler-heavy"] = -0.2
    value = max(-1.0, min(1.0, value+sum(added.values())))
    return round(value, 3), dict(cues, **added)


def components(items, x, audio, replay_peak=False, picks_first=True):
    """Every part of the experimental rank value, each 0 to 1 (penalties in points), with what it was read from."""
    spoken = _spoken(items, x["pieces"])
    text = " ".join(p["text"] for p in spoken)
    words = [en.word(w) for w in text.split()]
    count = max(1, len(words))
    hook, hook_cues = opening(items, x["pieces"][0][0], audio)
    numbers = sum(1 for p in spoken if ld.numeric(p["text"]))+sum(1 for w in words if w in NUMBER_WORDS)
    names = _names(text)
    turns = sum(1 for w in words if w in CONTRAST)
    heard = len(audio.reaction(x["cuts"][0][0], x["cuts"][-1][1]+1.5)) if audio is not None else 0
    fillers = sum(1 for w in words if w in FILLER_WORDS)/count
    flags = [f for f in (x.get("structure") or {}).get("flags", [])]
    dims = x["dimensions"]
    parts = dict(content=round(x["content"], 3), opening=round((hook+1)/2, 3), payoff=dims["payoff"]["value"],
                 specifics=round(min(1.0, (numbers+names)/count*100/8), 3),       # 8 per 100 words saturates
                 turns=round(min(1.0, turns/count*100/4), 3),                     # 4 per 100 words saturates
                 reactions=round(min(1.0, heard/2), 3))
    penalties = dict(contextConcern=CONCERN*(dims["context"]["verdict"] == "concern"),
                     structure=STRUCTURE*min(2, len(flags)), filler=round(FILLER*max(0.0, min(0.5, fillers)-0.1), 2),
                     showPassage=PASSAGE*("show-passage" in dims["context"]["cues"]))
    bonus = dict(pickedBySelector=PICKED*bool(x.get("pickedBy") and not picks_first), replayPeak=REPLAY*bool(replay_peak))
    value = 100*sum(WEIGHTS[k]*parts[k] for k in WEIGHTS)-sum(penalties.values())+sum(bonus.values())
    return dict(value=round(value, 2), parts=parts, weights=WEIGHTS, penalties=penalties, bonus=bonus,
                openingCues=hook_cues, counts=dict(words=len(words), numbers=numbers, names=names, turns=turns, heardReactions=heard,
                                                   fillerShare=round(fillers, 3)),
                note="an order from local evidence; not calibrated confidence, not predicted views or virality")


def third_of(x, duration):
    return min(2, int(3*x["begin"]/duration)) if duration else 0


def select(admissible, count, duration, margin=THIRD_MARGIN, picks_first=True):
    """Greedy choice by experimental rank with the baseline's repetition penalty and same-story refusal. As in the
    baseline, a story either selector chose as a final pick comes before one that was only nominated (`picks_first`).
    Two additions: no two clips share source time, and the choice is spread over the source: each third holds at most
    ceil(count/3) clips while another third still offers a passing, distinct story of the same tier, unless the story
    from the full third leads that one by `margin` points. Coverage is never forced: with no passing story elsewhere,
    the full third keeps supplying clips, and a selector's pick is never passed over for a story neither selector chose."""
    cap = math.ceil(count/3)
    chosen, rest = [], sorted(admissible, key=lambda x: (-x["rankValue"], ld.neutral(x["begin"], x["finish"])))
    tier = (lambda x: bool(x.get("pickedBy"))) if picks_first else (lambda x: False)
    order = lambda pair: (tier(pair[1]), pair[0], ld.neutral(pair[1]["begin"], pair[1]["finish"]))
    while rest and len(chosen) < count:
        scored = [(x["rankValue"]-ld.repetition(x, chosen, 25.0), x) for x in rest]
        scored = [(v, x) for v, x in scored if not any(ld.cosine(x["vector"], c["vector"]) >= SAME_STORY for c in chosen)
                  and not any(min(x["finish"], c["finish"])-max(x["begin"], c["begin"]) > 0 for c in chosen)]
        if not scored:
            break
        held = [sum(1 for c in chosen if third_of(c, duration) == k) for k in range(3)]
        value, best = max(scored, key=order)
        note = "highest remaining rank"+(" among the selectors' picks" if tier(best) else "")
        if held[third_of(best, duration)] >= cap:
            open_ = [pair for pair in scored if held[third_of(pair[1], duration)] < cap and tier(pair[1]) == tier(best)]
            if open_:
                other_value, other = max(open_, key=order)
                if value-other_value < margin:
                    note = (f"taken from third {third_of(other, duration)+1} ahead of a story ranked {value-other_value:.1f} "
                            f"points higher in third {third_of(best, duration)+1}, which already holds {cap}")
                    value, best = other_value, other
                else:
                    note = f"third {third_of(best, duration)+1} already holds {cap}, kept: it leads by {value-other_value:.1f} points"
        best["selection"] = note
        rest.remove(best)
        chosen.append(best)
    return chosen


# ---- flexible duration ------------------------------------------------------------------------------------------------------

BANDS = ((15.0, 30.0), (30.0, 45.0), (45.0, 60.0), (60.0, 90.0))


def duration_alternatives(items, x, audio, limit=math.inf, bands=BANDS):
    """Other lengths of one chosen story, 15 to 90 s: the same start, ending at each complete ending found on the way, the
    longest per band. One continuous span, so chronology is kept. Single-cut stories only."""
    if len(x["pieces"]) != 1:
        return []
    first = x["pieces"][0][0]
    found = {}
    for last in range(first, len(items)):
        times = er.span_times(items, [(first, last)], audio, limit)
        seconds = er.seconds_of(times)
        if seconds > bands[-1][1]+1e-6:
            break
        if seconds < bands[0][0]-1e-6:
            continue
        close = er.ending(items, first, last, audio)
        if close["verdict"] != "complete":
            continue
        band = next((b for b in bands if b[0] <= seconds < b[1]), bands[-1])
        found[band] = dict(band=f"{band[0]:.0f}-{band[1]:.0f} s", startSeconds=times[0][0], endSeconds=times[-1][1],
                           durationSeconds=round(seconds, 3), endPhrase=items[close["through"]]["id"],
                           ending="uncertain" if close.get("provisional") else "complete",
                           **({"reason": close["provisional"]} if close.get("provisional") else {}))
    return [found[b] for b in bands if b in found]


# ---- fusion hooks -------------------------------------------------------------------------------------------------------------

def finish(items, refined, audio, *, duration, subtitle_policy="provisional", picks_first=True):
    """After refinement: make provisional endings explicit, apply the subtitle policy, add the experimental flags and
    replace the rank value (the baseline's is kept as `baseRankValue`)."""
    weak = subtitle_only(items, audio)
    for x in refined:
        dims = x["dimensions"]
        provisional = relabel(dims)
        if provisional:
            x["provisional"] = True
            x["admissible"] = bool(x["admissible"]) and subtitle_policy == "provisional"
        x["extraFlags"] = extra_flags(dims)
        ranked = components(items, x, audio, replay_peak=bool(x.get("replayPeaks")), picks_first=picks_first)
        x["baseRankValue"] = x["rankValue"]
        x["rankValue"] = ranked["value"]
        x["experimental"] = dict(rank=ranked, baseRankValue=round(x["baseRankValue"], 1), provisional=provisional,
                                 **({"endingReason": dims["ending"]["reason"]} if dims["ending"].get("reason") else {}))
    listed = [dict(startSeconds=x["begin"], endSeconds=x["finish"], speechEndSeconds=items[x["pieces"][-1][1]]["speechEnd"],
                   admissible=bool(x["admissible"]), provisional=bool(x.get("provisional")),
                   ending=x["dimensions"]["ending"]["verdict"], context=x["dimensions"]["context"]["verdict"]) for x in refined]
    return dict(version=VERSION, candidates=listed, rules=getattr(getattr(items, "rules", None), "name", "default (unchanged)"),
                subtitleOnly=weak, subtitlePolicy=subtitle_policy, thirdCap="ceil(count/3)", thirdMargin=THIRD_MARGIN,
                note="Experimental (Sprints 27 and 28): opt-in, not used by Studio. Rank values order candidates; they are "
                     "not calibrated confidence and not a prediction of views, retention or virality.")
