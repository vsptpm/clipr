"""Measure a transcript against an independent reference. Evaluation only: nothing in production imports this.

Accuracy here is always a comparison with reference text written by people. Recogniser confidence is never
used as a measure of accuracy. Rules and results: docs/MULTILINGUAL_TRANSCRIPTION.md.
"""
import re
import unicodedata
from bisect import bisect_left
from statistics import median

import numpy as np

# Malayalam chillu letters have an older spelling: consonant, virama, zero-width joiner. Both are the same letter.
CHILLU = {"ണ്‍": "ൺ", "ന്‍": "ൻ", "ര്‍": "ർ",
          "ല്‍": "ൽ", "ള്‍": "ൾ", "ക്‍": "ൿ"}
EXACT_CELLS = 6_000_000      # largest table aligned exactly in one piece


def normalise(text):
    """The text as it is scored. The same rules apply to reference and hypothesis, in every language.

    1. Unicode NFC. 2. Malayalam chillu letters to their single-character form. 3. Zero-width characters removed.
    4. Case folded. 5. Apostrophes removed, so "we'll" is one token. 6. Every other punctuation mark or symbol
    becomes a space. 7. Whitespace collapsed. Digits, spelling, script and word choice are left as they are:
    a number written as digits does not match the same number in words, and a transliterated word does not
    match its original script.
    """
    text = unicodedata.normalize("NFC", text)
    for old, new in CHILLU.items():
        text = text.replace(old, new)
    text = re.sub("[​‌‍﻿]", "", text).casefold()
    text = re.sub("['’‘ʼ]", "", text)
    cleaned = "".join(character if unicodedata.category(character)[0] in "LMN" else " " for character in text)
    return " ".join(cleaned.split())


def tokens(text):
    return normalise(text).split()


def characters(text):
    """Scored characters: code points of the normalised text without spaces."""
    return list(normalise(text).replace(" ", ""))


def script_of(token):
    names = [unicodedata.name(character, "").split(" ")[0] for character in token if character.isalpha()]
    return max(set(names), key=names.count) if names else ("DIGIT" if token.isdigit() else "OTHER")


def _exact(ref, hyp):
    """Minimum edit alignment of two token lists as (operation, ref index or None, hyp index or None)."""
    n, m = len(ref), len(hyp)
    if not n or not m:
        return [("delete", i, None) for i in range(n)]+[("insert", None, j) for j in range(m)]
    index = {token: number for number, token in enumerate(dict.fromkeys([*ref, *hyp]))}
    a = np.fromiter((index[token] for token in ref), dtype=np.int64, count=n)
    b = np.fromiter((index[token] for token in hyp), dtype=np.int64, count=m)
    steps = np.arange(m+1, dtype=np.int32)
    table = np.empty((n+1, m+1), dtype=np.int32)
    table[0] = steps
    for i in range(1, n+1):
        row = np.empty(m+1, dtype=np.int32)
        row[0] = i
        row[1:] = np.minimum(table[i-1, 1:]+1, table[i-1, :-1]+(b != a[i-1]))
        table[i] = np.minimum.accumulate(row-steps)+steps      # insertions: the best earlier cell plus the distance to it
    operations, i, j = [], n, m
    while i or j:
        if i and j and table[i, j] == table[i-1, j-1]+(ref[i-1] != hyp[j-1]):
            operations.append(("match" if ref[i-1] == hyp[j-1] else "substitute", i-1, j-1))
            i, j = i-1, j-1
        elif i and table[i, j] == table[i-1, j]+1:
            operations.append(("delete", i-1, None))
            i -= 1
        else:
            operations.append(("insert", None, j-1))
            j -= 1
    return operations[::-1]


def _anchors(ref, hyp, size):
    """Runs of `size` tokens that occur once in each list, kept where they appear in the same order in both."""
    def unique(items):
        seen = {}
        for position in range(len(items)-size+1):
            key = tuple(items[position:position+size])
            seen[key] = position if key not in seen else -1
        return {key: position for key, position in seen.items() if position >= 0}
    left, right = unique(ref), unique(hyp)
    pairs = sorted((position, right[key]) for key, position in left.items() if key in right)
    tails, ends, links = [], [], []            # longest increasing run of hypothesis positions
    for number, (_, j) in enumerate(pairs):
        at = bisect_left(ends, j)
        links.append(tails[at-1] if at else None)
        if at == len(tails):
            tails.append(number)
            ends.append(j)
        else:
            tails[at], ends[at] = number, j
    chain, number = [], tails[-1] if tails else None
    while number is not None:
        chain.append(pairs[number])
        number = links[number]
    return chain[::-1]


def align(ref, hyp):
    """Edit alignment of two token lists. Exact for short lists.

    Long lists are first pinned at word runs that occur exactly once in each, then aligned exactly between the
    pins. The result is always a valid alignment, so its error count can never understate the true minimum.
    """
    if (len(ref)+1)*(len(hyp)+1) <= EXACT_CELLS:
        return _exact(ref, hyp)
    for size in (6, 4, 3, 2):
        pins = _anchors(ref, hyp, size)
        if pins:
            break
    else:
        # Nothing in common to pin on, as when the output is in another script. Halve both and align the halves:
        # still a valid alignment, and for texts this different every pairing costs about the same.
        a, b = len(ref)//2, len(hyp)//2
        left, right = align(ref[:a], hyp[:b]), align(ref[a:], hyp[b:])
        return left+[(kind, None if x is None else x+a, None if y is None else y+b) for kind, x, y in right]
    operations, i, j = [], 0, 0
    for a, b in pins:
        if a < i or b < j:
            continue
        gap = align(ref[i:a], hyp[j:b]) if (a-i+1)*(b-j+1) > EXACT_CELLS else _exact(ref[i:a], hyp[j:b])
        operations += [(kind, None if x is None else x+i, None if y is None else y+j) for kind, x, y in gap]
        operations.append(("match", a, b))
        i, j = a+1, b+1
    tail = _exact(ref[i:], hyp[j:]) if (len(ref)-i+1)*(len(hyp)-j+1) <= EXACT_CELLS else align(ref[i:], hyp[j:])
    return operations+[(kind, None if x is None else x+i, None if y is None else y+j) for kind, x, y in tail]


def error_rate(operations, reference_length):
    counts = {kind: sum(item[0] == kind for item in operations) for kind in ("match", "substitute", "delete", "insert")}
    errors = counts["substitute"]+counts["delete"]+counts["insert"]
    return dict(reference=reference_length, **counts, errors=errors,
                rate=round(errors/reference_length, 4) if reference_length else None)


def runs(operations, kind, minimum=5):
    """Stretches of at least `minimum` consecutive operations of one kind: missed speech (delete) or invented speech (insert)."""
    found, current = [], []
    for item in operations:
        if item[0] == kind:
            current.append(item)
            continue
        if item[0] == "substitute" and current:      # a substitution inside a run does not end it
            continue
        if len(current) >= minimum:
            found.append(current)
        current = []
    if len(current) >= minimum:
        found.append(current)
    return found


def score(reference, hypothesis):
    """Word and character error rates with missed and invented stretches."""
    ref, hyp = tokens(reference), tokens(hypothesis)
    operations = align(ref, hyp)
    missed, invented = runs(operations, "delete"), runs(operations, "insert")
    ref_chars, hyp_chars = characters(reference), characters(hypothesis)
    return dict(words=error_rate(operations, len(ref)), characters=error_rate(align(ref_chars, hyp_chars), len(ref_chars)),
                hypothesisWords=len(hyp),
                missedRuns=dict(count=len(missed), words=sum(len(run) for run in missed)),
                inventedRuns=dict(count=len(invented), words=sum(len(run) for run in invented)),
                operations=operations)


def by_script(operations, ref):
    """Reference words per writing system and how many were recognised exactly. Used for code-switched text."""
    result = {}
    for kind, i, _ in operations:
        if i is None:
            continue
        entry = result.setdefault(script_of(ref[i]), dict(words=0, correct=0))
        entry["words"] += 1
        entry["correct"] += kind == "match"
    return result


def spread(errors):
    """Summary of absolute timing errors in seconds."""
    values = sorted(abs(value) for value in errors)
    if not values:
        return None
    at = lambda share: round(values[min(len(values)-1, int(share*len(values)))], 3)
    return dict(count=len(values), medianSeconds=round(median(values), 3), p90Seconds=at(0.9), p95Seconds=at(0.95),
                within100ms=round(sum(value <= 0.1+1e-9 for value in values)/len(values), 3),
                within250ms=round(sum(value <= 0.25+1e-9 for value in values)/len(values), 3),
                within500ms=round(sum(value <= 0.5+1e-9 for value in values)/len(values), 3),
                meanSignedSeconds=round(sum(errors)/len(errors), 3))


def word_timing(operations, ref_words, hyp_words):
    """Start and end error of every correctly recognised word, hypothesis minus reference. Words carry start and end."""
    starts, ends = [], []
    for kind, i, j in operations:
        if kind == "match" and ref_words[i].get("start") is not None and hyp_words[j].get("start") is not None:
            starts.append(hyp_words[j]["start"]-ref_words[i]["start"])
            ends.append(hyp_words[j]["end"]-ref_words[i]["end"])
    return dict(start=spread(starts), end=spread(ends))


def boundary_agreement(operations, ref_ends, hyp_ends):
    """How segment ends agree with reference boundaries (sentence ends or speaker changes).

    `ref_ends` and `hyp_ends` are sets of token indices that end a unit. A hypothesis end counts when the word it
    aligns to ends a reference unit. Returns precision (hypothesis ends that are real) and recall (real ends found).
    """
    partner = {j: i for kind, i, j in operations if kind in ("match", "substitute")}
    mapped = {partner[j] for j in hyp_ends if j in partner}
    hits = len(mapped & set(ref_ends))
    return dict(referenceBoundaries=len(ref_ends), hypothesisBoundaries=len(hyp_ends), alignedHypothesisBoundaries=len(mapped),
                precision=round(hits/len(mapped), 3) if mapped else None, recall=round(hits/len(ref_ends), 3) if ref_ends else None)


def readability(segments):
    """Reading load of the segments as captions would show them: speed, length and duration. Not a rendered-cue measure."""
    rows = [(len(item["text"]), item["end"]-item["start"]) for item in segments if item["end"] > item["start"]]
    if not rows:
        return None
    speed = sorted(length/duration for length, duration in rows)
    return dict(segments=len(rows), medianCharactersPerSecond=round(median(speed), 1), p90CharactersPerSecond=round(speed[int(0.9*len(speed))], 1),
                over20CharactersPerSecond=round(sum(value > 20 for value in speed)/len(speed), 3),
                medianCharacters=median(length for length, _ in rows), over84Characters=round(sum(length > 84 for length, _ in rows)/len(rows), 3),
                medianSeconds=round(median(duration for _, duration in rows), 2),
                under1Second=round(sum(duration < 1 for _, duration in rows)/len(rows), 3),
                over7Seconds=round(sum(duration > 7 for _, duration in rows)/len(rows), 3))
