"""Split recognised caption cues into screens of at most two lines, at clause boundaries.

A cue from a recogniser or a subtitle track can hold a long sentence, which burns in as three or more lines
and breaks wherever the renderer runs out of width. `shape` cuts such a cue into screens that fit two lines,
choosing the cut points by cost: after a sentence end, after a clause mark, at a pause, before a
conjunction, and only as a last resort in the middle of a phrase. Every word is kept, in order. Times come
from measured word times when the cue has them, and are shared out by length when it does not.

The two-line screen and clause-first cutting follow AutoClip's subtitle layout (MIT, commit be2b1bc,
docs/AUTOCLIP_EVALUATION.md). No AutoClip code is used here.
"""
import re
import unicodedata

SENTENCE_END = re.compile(r"[.!?…।॥][\"'”’)\]]*$")
CLAUSE_END = re.compile(r"[,;:—–][\"'”’)\]]*$")
# Words a line should not end on, and words a new screen may well start with. English only: other languages
# fall back to punctuation and pauses.
DANGLING = {"a", "an", "the", "of", "to", "in", "on", "at", "for", "with", "by", "from", "and", "or", "but", "that", "which", "who",
            "is", "are", "was", "were", "be", "been", "has", "have", "had", "will", "would", "can", "could", "should", "not", "no",
            "my", "your", "his", "her", "its", "our", "their", "this", "these", "those", "if", "as", "so", "than", "into", "about", "i",
            "we", "you", "he", "she", "they", "it", "mr.", "mrs.", "ms.", "dr."}
OPENERS = {"and", "but", "or", "because", "so", "that", "which", "who", "when", "where", "while", "if", "although", "though", "then",
           "since", "unless", "until", "whether", "before", "after"}
# Usable caption width on the 1080 px canvas (margins 115 and 170 in engine/caption_styles.py), and average
# glyph advance as a share of the font size. Wide scripts are counted wider.
USABLE_WIDTH = 795
ADVANCE = 0.52
READING_SPEED = 20.0      # characters per second above which a screen is hard to read
MINIMUM_SECONDS = 0.7


def width(text):
    """Display width in average Latin glyphs. Combining marks take no room, and Indic and East Asian letters take more."""
    total = 0.0
    for char in text:
        category = unicodedata.category(char)
        if category in ("Mn", "Me", "Cf") or char in "‌‍":
            continue
        if category == "Mc":
            total += 0.6
        elif "ऀ" <= char <= "෿":
            total += 1.35
        elif unicodedata.east_asian_width(char) in ("W", "F"):
            total += 1.9
        else:
            total += 1.0
    return total


def per_line(size=66):
    """About how many average glyphs fit one caption line at this font size."""
    return max(8, int(USABLE_WIDTH/(size*ADVANCE)))


def lines(tokens, limit, width=width):
    """The tokens laid out as lines no wider than `limit`, breaking at the best point when two lines are needed."""
    text = " ".join(tokens)
    if width(text) <= limit or len(tokens) == 1:
        return [text]
    best = None
    for cut in range(1, len(tokens)):
        first, second = " ".join(tokens[:cut]), " ".join(tokens[cut:])
        if width(first) > limit or width(second) > limit:
            continue
        cost = abs(width(first)-width(second))+boundary_cost(tokens, cut, None)*2
        if best is None or cost < best[0]:
            best = (cost, [first, second])
    if best:
        return best[1]
    out, row = [], []
    for token in tokens:                               # more than two lines: fill greedily
        if row and width(" ".join(row+[token])) > limit:
            out.append(" ".join(row))
            row = []
        row.append(token)
    return out+[" ".join(row)]


LINE_BREAK = "\u2028"      # stands for the chosen line break inside a cue's text; one character, so offsets stay valid


def with_break(text, size=66, limit=None, fit=None):
    """The text with LINE_BREAK where its two lines divide, when it fits two lines and needs both; else the text as it is.

    The renderer wraps by its own font measure, which can differ from this estimate by a few glyphs, and then a screen
    cut to two lines burns in as three (2 of 116 Malayalam screens measured in sprint 19). Writing the break and turning
    the renderer's wrapping off for that cue keeps exactly these two lines; a line a little wider than the estimate
    still has the right-hand margin to spread into."""
    limit, measure = (fit.limit, fit.width) if fit else (limit or per_line(size), width)
    tokens = text.split()
    if len(tokens) < 2:
        return text
    rows = lines(tokens, limit, measure)
    # Measured fitting (CAP-023) keeps the two lines even when one holds a word wider than the line: that screen is
    # drawn smaller (caption_metrics.scale) instead of being left to the renderer's wrapping.
    if len(rows) != 2 or (not fit and any(measure(row) > limit for row in rows)):
        return text                                   # one word wider than a line: the renderer wraps it
    # The first whitespace character after the first line's last word becomes the break; other spacing is kept.
    words = len(rows[0].split())
    gaps = [match.start() for match in re.finditer(r"\s+", text.strip())]
    cut = gaps[words-1]+(len(text)-len(text.lstrip()))
    return text[:cut]+LINE_BREAK+text[cut+1:]


def fits(tokens, limit, width=width):
    rows = lines(tokens, limit, width)
    return len(rows) <= 2 and all(width(row) <= limit for row in rows)


def boundary_cost(tokens, cut, gaps):
    """How bad it is to break between tokens[cut-1] and tokens[cut]. Lower is better."""
    before, after = tokens[cut-1], tokens[cut]
    if SENTENCE_END.search(before):
        return 0.0
    if CLAUSE_END.search(before):
        return 1.0
    cost = 6.0
    if gaps and gaps[cut-1] >= 0.3:
        cost = 1.5
    elif after.lower().strip("\"'“‘(") in OPENERS:
        cost = 2.5
    if before.lower().strip("\"'“‘(") in DANGLING:
        cost += 6.0
    return cost


def split(tokens, limit, gaps=None, seconds=None, width=width):
    """Indexes where new screens start, chosen so every screen fits two lines and the breaks cost least."""
    count = len(tokens)
    if fits(tokens, limit, width):
        return [0]
    best = [(float("inf"), None)]*(count+1)
    best[0] = (0.0, None)
    for end in range(1, count+1):
        for start in range(end-1, -1, -1):
            piece = tokens[start:end]
            if not fits(piece, limit, width):
                if end-start > 1:
                    break
            if best[start][0] == float("inf"):
                continue
            cost = best[start][0]+(boundary_cost(tokens, end, gaps) if end < count else 0.0)
            cost += 3.0*sum(bool(SENTENCE_END.search(token)) for token in piece[:-1])   # a sentence should not end mid-screen
            if len(piece) == 1 and count > 1:
                cost += 5.0                                    # a lone word on a screen
            cost += max(0.0, 0.45-width(" ".join(piece))/(2*limit))*4   # prefer screens that are reasonably full
            if seconds and end < count:
                length = seconds[end]-seconds[start]
                if length < MINIMUM_SECONDS:
                    cost += 3.0
            if cost < best[end][0]:
                best[end] = (cost, start)
    starts, at = [], count
    while at:
        at = best[at][1]
        starts.append(at)
    return starts[::-1]


def token_times(cue, tokens, width=width):
    """(start, end) per token, whether they were measured, and the cue's word entries grouped by token.

    Measured word times are used only when the words spell the text in order and each starts after the one
    before. A token may be made of several word pieces, as a recogniser writes `23719,` in two.
    """
    words = cue.get("words") or []
    groups, at = [], 0
    usable = bool(words) and all(isinstance(word, dict) and isinstance(word.get("text"), str) and isinstance(word.get("start"), (int, float))
                                 and isinstance(word.get("end"), (int, float)) for word in words)
    if usable:
        for token in tokens:
            built, group = "", []
            while at < len(words) and len(built) < len(token):
                built += "".join(words[at]["text"].split())
                group.append(words[at])
                at += 1
            if built != token:
                usable = False
                break
            groups.append(group)
        # Each written word must start after the one before. A recogniser that loses its place stacks the last
        # words of a cue on one instant, and screens cut there would share a time.
        usable = (usable and at == len(words) and all(a["start"] <= b["start"] for a, b in zip(words, words[1:]))
                  and all(a[0]["start"] < b[0]["start"] for a, b in zip(groups, groups[1:])))
    if usable:
        return [(float(group[0]["start"]), float(group[-1]["end"])) for group in groups], True, groups
    weights = [max(1.0, width(token))+1 for token in tokens]
    total, at, out = sum(weights), cue["start"], []
    for weight in weights:
        step = (cue["end"]-cue["start"])*weight/total
        out.append((at, at+step))
        at += step
    return out, False, None


def join(cues, gap=0.5):
    """Rejoin a sentence the recogniser split across cues, so it can be cut again at better places.

    Two neighbouring cues are joined when the first does not end a sentence, the second starts within `gap`
    seconds, and both carry word times that spell their text. Nothing is joined without word times: the cut
    points inside the joined cue could not be timed.
    """
    out = []
    for cue in cues:
        tokens = cue.get("text", "").split()
        timed = cue.get("textMode", "verbatim") == "verbatim" and bool(tokens) and token_times(cue, tokens)[1]
        before = out[-1] if out else None
        if (timed and before is not None and before.get("joinable") and not SENTENCE_END.search(before["text"].split()[-1])
                and 0 <= cue["start"]-before["end"] <= gap and len(before["text"].split())+len(tokens) <= 60):
            merged = dict(before, end=cue["end"], text=before["text"]+" "+cue["text"], words=before["words"]+cue["words"])
            if "sourceEnd" in cue:
                merged["sourceEnd"] = cue["sourceEnd"]
            out[-1] = merged
        else:
            out.append(dict(cue, joinable=bool(timed)))
    return [{key: value for key, value in cue.items() if key != "joinable"} for cue in out]


def shape(cues, size=66, limit=None, fit=None):
    """Cues cut into screens of at most two lines. Overlay and condensed cues, and cues that already fit, are returned as they are.

    A cue whose word times do not spell its text is still cut, with the time shared out by length and its word
    times dropped: the renderer could not have highlighted those words either.
    """
    limit, measure = (fit.limit, fit.width) if fit else (limit or per_line(size), width)
    out = []
    for cue in cues:
        tokens = cue.get("text", "").split()
        if cue.get("textMode", "verbatim") != "verbatim" or len(tokens) < 2 or fits(tokens, limit, measure):
            out.append(cue)
            continue
        times, measured, groups = token_times(cue, tokens, measure)
        gaps = [times[i+1][0]-times[i][1] for i in range(len(tokens)-1)] if measured else None
        starts = split(tokens, limit, gaps, [start for start, _ in times]+[cue["end"]], measure)
        if cue["end"]-cue["start"] < 0.1*len(starts):         # a cue with no time to share: screens would overlap
            out.append(cue)
            continue
        for index, first in enumerate(starts):
            last = starts[index+1] if index+1 < len(starts) else len(tokens)
            begin = cue["start"] if index == 0 else max(cue["start"], times[first][0])
            end = cue["end"] if last == len(tokens) else min(cue["end"], times[last][0])
            if measured and last < len(tokens):
                end = min(end, times[last-1][1]+0.6)             # do not hold a screen through a long pause
            piece = dict(cue, start=round(begin, 3), end=round(max(end, begin+0.05), 3), text=" ".join(tokens[first:last]))
            if "sourceStart" in cue:
                offset = cue["sourceStart"]-cue["start"]
                piece["sourceStart"], piece["sourceEnd"] = round(piece["start"]+offset, 3), round(piece["end"]+offset, 3)
            if groups:
                piece["words"] = [word for group in groups[first:last] for word in group]
            else:
                piece.pop("words", None)
            out.append(piece)
    return out


def display_screens(cue, size=66, limit=None, fit=None):
    """The screens a verbatim or condensed cue is drawn as, so that none needs more than two lines. The cue is not changed.

    A cue that fits two lines is one screen. A longer one, such as a cue written by hand or saved before screens were
    cut, is cut for display only, with the same cut points and timing rules as `shape`; each screen keeps its own words
    when the cue's word times spell its text. A cue `shape` cannot cut (one long word, too little time) stays one
    screen, and text with its own line breaks is left as written. apps/web/app/caption-lines.ts repeats this for the
    editor preview.
    """
    mode = cue.get("textMode", "verbatim")
    text = cue.get("text", "")
    if mode not in ("verbatim", "condensed") or "\n" in text or "\\N" in text:
        return [cue]
    pieces = shape([dict(cue, textMode="verbatim")], size, limit, fit)
    if len(pieces) < 2:
        return [cue]
    out = []
    for piece in pieces:
        piece = dict(piece)
        if "textMode" in cue:
            piece["textMode"] = mode
        else:
            piece.pop("textMode", None)
        out.append(piece)
    return out


def hold(cues, minimum=MINIMUM_SECONDS):
    """Keep a brief screen up for `minimum` seconds when the time before the next screen is free.

    Only the end moves, never past the start of the next screen and never for the last screen, whose end is the
    cue's own. Word times are untouched. A screen that is brief because the next one follows at once stays brief.
    """
    out = []
    for index, cue in enumerate(cues):
        after = cues[index+1]["start"] if index+1 < len(cues) else None
        length = cue["end"]-cue["start"]
        if after is not None and cue.get("textMode", "verbatim") == "verbatim" and 0 < length < minimum and after > cue["end"]:
            end = round(min(cue["start"]+minimum, after), 3)
            cue = dict(cue, end=end, **({"sourceEnd": round(cue["sourceEnd"]+end-cue["end"], 3)} if "sourceEnd" in cue else {}))
        out.append(cue)
    return out


def report(cues, size=66, limit=None, fit=None):
    """Layout facts about a list of cues, for measurement: line counts, break quality and reading speed."""
    limit, measure = (fit.limit, fit.width) if fit else (limit or per_line(size), width)
    rows = [lines(cue["text"].split(), limit, measure) for cue in cues if cue.get("text")]
    lengths = [cue["end"]-cue["start"] for cue in cues if cue.get("text")]
    speeds = [width(cue["text"])/max(0.05, length) for cue, length in zip([c for c in cues if c.get("text")], lengths)]
    last = [cue["text"].split()[-1] for cue in cues if cue.get("text")]
    return dict(screens=len(rows), overTwoLines=sum(len(row) > 2 for row in rows), overWidth=sum(any(measure(line) > limit for line in row) for row in rows),
                endOnSentence=sum(bool(SENTENCE_END.search(word)) for word in last), endOnClause=sum(bool(CLAUSE_END.search(word)) for word in last),
                endOnDanglingWord=sum(word.lower() in DANGLING for word in last),
                fasterThanReadingSpeed=sum(speed > READING_SPEED for speed in speeds), shorterThanMinimum=sum(length < MINIMUM_SECONDS for length in lengths),
                words=sum(len(cue["text"].split()) for cue in cues if cue.get("text")), charactersPerLine=limit)
