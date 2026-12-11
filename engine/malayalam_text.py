"""Malayalam caption text as it is drawn (CAP-020). The saved caption is never changed; only the drawn copy is repaired.

Measured on the Mannan documentary (December 11): the local Malayalam recogniser emits sequences no font can shape,
which every renderer draws with a dotted circle (U+25CC):
  * a dependent vowel sign with no consonant to attach to: doubled ("ചിി"), after an independent vowel ("ഇീ"), after
    a virama ("ശ്ി"), after a chillu, or at the start of a word;
  * the chillu-virama-ra spelling of NTA ("ൻ്റ", U+0D7B U+0D4D U+0D31). It is valid Unicode, but the installed Apple
    Malayalam fonts (Malayalam Sangam MN, Malayalam MN) draw it with a dotted circle. The older spelling "ന്റ"
    (U+0D28 U+0D4D U+0D31) is the same letter and shapes correctly in those fonts.
Valid Malayalam is left exactly as it is: chillus, conjuncts, a virama before a space (samvruthokaram), ZWJ/ZWNJ and
word spaces are kept. Text is NFC-normalised first. The same rules run in the browser (`apps/web/app/malayalam.ts`).
"""
from __future__ import annotations

import re
import unicodedata

VIRAMA = "്"
SIGNS = set(chr(c) for c in [*range(0x0d3e, 0x0d45), *range(0x0d46, 0x0d49), *range(0x0d4a, 0x0d4d), 0x0d57, 0x0d62, 0x0d63])
CONSONANTS = set(chr(c) for c in range(0x0d15, 0x0d3b))
NTA = re.compile("ൻ്റ")          # chillu N + virama + RA  ->  NA + virama + RA


def _attaches(previous: str) -> bool:
    """A dependent vowel sign or a virama needs a consonant (or a consonant's nukta-free form) right before it."""
    return previous in CONSONANTS


def display(text: str) -> str:
    """The caption text to draw: NFC, NTA in the widely supported spelling, and no sign without a consonant."""
    if not isinstance(text, str) or not any("ഀ" <= ch <= "ൿ" for ch in text):
        return text
    text = NTA.sub("ന്റ", unicodedata.normalize("NFC", text))
    out = []
    for ch in text:
        previous = out[-1] if out else ""
        if ch in SIGNS and not _attaches(previous):
            continue                                   # an orphan vowel sign: drawn as a dotted circle otherwise
        if ch == VIRAMA and not _attaches(previous):
            continue                                   # a virama after a vowel, sign, space or another virama
        out.append(ch)
    return "".join(out)


def is_malayalam(ch: str) -> bool:
    return "ഀ" <= ch <= "ൿ"
