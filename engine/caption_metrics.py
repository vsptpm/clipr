"""Font-aware caption width (CAP-023): how wide a caption line is drawn, from advances measured through the export's
renderer (engine/caption_metrics.json, built by engine.caption_metrics_build).

A caption style that names a Malayalam font (`malayalamFont`) is fitted by these widths against the caption safe area
(1080 px less the 115 and 170 px margins). A style without it keeps the earlier estimate (caption_screens.width), so
clips made before this are laid out exactly as they were. apps/web/app/caption-lines.ts repeats `advance` for the
preview from the same table; tests compare the two.

Malayalam is measured per orthographic cluster: the consonant stack (a measured conjunct, or the widest sum of its
measured parts), plus the vowel sign. Signs and viramas with no consonant before them take no room: the export does not
draw them (engine.malayalam_text). Other text is measured per character in the Latin caption font.
"""
import json
import os
import unicodedata
from functools import lru_cache
from pathlib import Path

USABLE_WIDTH = 795
ADVANCE = 0.52                 # the earlier estimate's average glyph advance: widths are returned in these units
VIRAMA = "\u0d4d"
U_SIGNS = "\u0d41\u0d42\u0d43"
VOWEL_SIGNS = frozenset(chr(c) for c in [*range(0x0d3e, 0x0d45), *range(0x0d46, 0x0d49), *range(0x0d4a, 0x0d4d), 0x0d57, 0x0d62, 0x0d63])
MARKS = "\u0d02\u0d03"         # anusvara and visarga: drawn after any cluster
# The Malayalam caption fonts on offer. `family` is the name libass and the browser look up; `files` are looked for in
# the font folders to tell whether the font is installed. Malayalam Sangam MN ships with macOS.
FONTS = {
    "noto": dict(label="Noto Sans Malayalam SemiBold", family="Noto Sans Malayalam", files=("NotoSansMalayalam-SemiBold.ttf",)),
    "sangam": dict(label="Malayalam Sangam MN Bold", family="Malayalam Sangam MN", files=("Malayalam Sangam MN.ttc",)),
}
PREFERRED, FALLBACK = "noto", "sangam"


@lru_cache(maxsize=1)
def table():
    return json.loads(Path(__file__).with_name("caption_metrics.json").read_text(encoding="utf-8"))


def font_folders():
    extra = [Path(item) for item in os.getenv("CLIPR_FONT_DIRS", "").split(os.pathsep) if item]
    return [*extra, Path.home()/"Library"/"Fonts", Path("/Library/Fonts"), Path("/System/Library/Fonts/Supplemental"),
            Path("/System/Library/Fonts"), Path.home()/".fonts", Path("/usr/share/fonts"), Path(os.getenv("WINDIR", "C:/Windows"))/"Fonts"]


def installed(key):
    """Whether the font's file is in a font folder on this computer."""
    return any((folder/name).is_file() for folder in font_folders() for name in FONTS[key]["files"])


def available():
    return {key: installed(key) for key in FONTS}


def default_font():
    """The Malayalam font new clips start with: Noto Sans Malayalam SemiBold when it is installed."""
    return PREFERRED if installed(PREFERRED) else FALLBACK


def resolve(style):
    """The Malayalam font this style is drawn and measured with, or None for a style from before font-aware fitting.
    A chosen font that is not installed here is drawn in the installed one, and measured as that one."""
    key = (style or {}).get("malayalamFont")
    if key not in FONTS:
        return None
    return key if installed(key) else next((other for other in (FALLBACK, PREFERRED) if installed(other)), key)


def is_malayalam(char):
    return "\u0d00" <= char <= "\u0d7f"


def is_consonant(char):
    return "\u0d15" <= char <= "\u0d3a"


def legacy_units(char):
    """The earlier per-character estimate, for characters the table does not hold."""
    category = unicodedata.category(char)
    if category in ("Mn", "Me", "Cf") or char in "\u200c\u200d":
        return 0.0
    if category == "Mc":
        return 0.6
    if "\u0900" <= char <= "\u0dff":
        return 1.35
    if unicodedata.east_asian_width(char) in ("W", "F"):
        return 1.9
    return 1.0


def stack_advance(stack, font):
    """A consonant stack's advance: measured for one or two consonants. A longer stack is built up from its measured
    pairs: each further consonant adds what it adds to the consonant before it."""
    stacks = font["stacks"]
    if stack in stacks:
        return stacks[stack]
    consonants = stack.split(VIRAMA)
    single = lambda char: stacks.get(char, font["default"])
    total = single(consonants[0])
    for before, char in zip(consonants, consonants[1:]):
        pair = stacks.get(before+VIRAMA+char)
        total += max(0.0, pair-single(before)) if pair is not None else single(char)
    return total


@lru_cache(maxsize=20000)
def advance(text, malayalam, latin):
    """The drawn width of `text` per unit of font size, in the Malayalam font `malayalam` and the Latin face `latin`."""
    data = table()
    ml, la = data["malayalam"][malayalam], data["latin"][latin]
    text = text.replace("\u0d7b\u0d4d\u0d31", "\u0d28\u0d4d\u0d31")          # drawn as NA + virama + RA
    count, total, at = len(text), 0.0, 0
    while at < count:
        char = text[at]
        if is_consonant(char):
            stack = char
            at += 1
            while at+1 < count and text[at] == VIRAMA and is_consonant(text[at+1]):
                stack += VIRAMA+text[at+1]
                at += 2
            if at < count and text[at] == VIRAMA:
                total += stack_advance(stack, ml)+ml["virama"]
                at += 1
            elif at < count and text[at] in U_SIGNS:
                total += ml["stacks"].get(stack+text[at], stack_advance(stack, ml)+ml["signs"][text[at]])
                at += 1
            elif at < count and text[at] in VOWEL_SIGNS:
                total += stack_advance(stack, ml)+ml["signs"].get(text[at], 0.3)
                at += 1
            else:
                total += stack_advance(stack, ml)
        elif char in MARKS:
            total += ml["signs"][char]
            at += 1
        elif char in VOWEL_SIGNS or char == VIRAMA or char in "\u200c\u200d":
            at += 1                                    # not drawn: nothing to attach to, or a joiner
        elif is_malayalam(char):
            total += ml["stacks"].get(char, ml["default"])
            at += 1
        elif char == " ":
            before = at-1
            while before >= 0 and text[before] == " ":
                before -= 1
            after = at+1
            while after < count and text[after] == " ":
                after += 1
            inside = before >= 0 and after < count and is_malayalam(text[before]) and is_malayalam(text[after])
            total += ml["space"] if inside else la["space"]
            at += 1
        else:
            known = la["advance"].get(char)
            total += known if known is not None else legacy_units(char)*ADVANCE
            at += 1
    return total


def latin_face(style):
    return "arial-bold" if style.get("template") in ("bold", "dynamic") else "arial"


def pixels(text, style):
    """Width in pixels on the 1080 px canvas, for a style that names a Malayalam font."""
    return advance(text, resolve(style), latin_face(style))*style["size"]


class Fit:
    """How a style's lines are fitted: `width(text)` and the widest line allowed, in the same units."""
    def __init__(self, width, limit, measured=False):
        self.width, self.limit, self.measured = width, limit, measured


def fit(style):
    """The fitting rule for a caption style. Measured widths against the safe area when the style names a Malayalam
    font; otherwise the earlier estimate and its whole-glyph limit, unchanged."""
    from . import caption_screens
    key = resolve(style)
    if key is None:
        return Fit(caption_screens.width, caption_screens.per_line(style["size"]))
    face = latin_face(style)
    return Fit(lambda text: advance(text, key, face)/ADVANCE, USABLE_WIDTH/(style["size"]*ADVANCE), True)


def scale(text, style):
    """Font scale (1.0, or less) for a screen holding one word wider than the safe area: the only case where the size is
    reduced, because a word cannot be broken. Never below 60%."""
    if resolve(style) is None:
        return 1.0
    rule = fit(style)
    widest = max((rule.width(line) for line in text.replace("\\N", "\n").replace("\u2028", "\n").split("\n")), default=0.0)
    if widest <= rule.limit:
        return 1.0
    return max(0.6, int(100*rule.limit/widest)/100)
