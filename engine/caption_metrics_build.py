"""Build engine/caption_metrics.json: advance widths of the caption fonts, measured through the export's own renderer.

    python -m engine.caption_metrics_build            measure and write the table (and the web copy)
    python -m engine.caption_metrics_build --check    measure whole lines and compare them with the table

A development tool, not used at run time. Each item is drawn by libass (FFmpeg `ass` filter, HarfBuzz shaping) between
two marker bars at a large size; the distance between the bars, less the distance with nothing between them, is the
item's advance. Values are stored per unit of ASS font size, so `advance * size` is pixels on the 1080 px canvas.
Measured for Malayalam: every consonant, every two-consonant conjunct, consonant + u/uu/vocalic-r (they ligate), the
other vowel signs and the virama as additions, independent vowels, chillus, digits and the word space.
"""
import argparse
import json
import subprocess
import tempfile
from pathlib import Path

SIZE, WIDTH, ROW, ROWS, LEFT = 160, 2400, 240, 16, 40
OUT = Path(__file__).with_name("caption_metrics.json")
WEB = Path(__file__).resolve().parents[1]/"apps"/"web"/"app"/"caption-metrics.json"
MALAYALAM = {"noto": "Noto Sans Malayalam", "sangam": "Malayalam Sangam MN"}
LATIN = {"arial": ("Arial", 0), "arial-bold": ("Arial", 1)}
CONSONANTS = [chr(c) for c in range(0x0d15, 0x0d3b)]
VIRAMA = "്"
U_SIGNS = ["ു", "ൂ", "ൃ"]
SIGNS = [chr(c) for c in [0x0d02, 0x0d03, 0x0d3e, 0x0d3f, 0x0d40, 0x0d41, 0x0d42, 0x0d43, 0x0d44, 0x0d46, 0x0d47, 0x0d48, 0x0d4a, 0x0d4b, 0x0d4c, 0x0d57]]
SINGLES = [chr(c) for c in [*range(0x0d05, 0x0d0d), 0x0d0e, 0x0d0f, 0x0d10, 0x0d12, 0x0d13, 0x0d14, 0x0d3d, *range(0x0d66, 0x0d70), *range(0x0d7a, 0x0d80)]]
BASES = ["ക", "ത", "മ", "ന"]
ASCII = [chr(c) for c in range(0x21, 0x7f) if chr(c) not in "{}\\"]+list("“”‘’…—–·•")


def extents(lines, size=SIZE, WIDTH=WIDTH):
    """Ink extent in pixels, bar to bar, of each ASS text line, drawn one per row and one frame per ROWS lines."""
    frames = [lines[at:at+ROWS] for at in range(0, len(lines), ROWS)]
    height = ROW*ROWS
    head = (f"[Script Info]\nScriptType: v4.00+\nPlayResX: {WIDTH}\nPlayResY: {height}\nWrapStyle: 2\n\n[V4+ Styles]\n"
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, "
            "ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
            f"Style: M,Arial,{size},&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1\n\n[Events]\n"
            "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")
    stamp = lambda second: f"{second//3600}:{second//60%60:02d}:{second%60:02d}.00"
    events = [f"Dialogue: 0,{stamp(index)},{stamp(index+1)},M,,0,0,0,,{{\\an7\\pos({LEFT},{row*ROW+20})}}{text}\n"
              for index, frame in enumerate(frames) for row, text in enumerate(frame)]
    with tempfile.TemporaryDirectory() as folder:
        script = Path(folder)/"m.ass"
        script.write_text(head+"".join(events), encoding="utf-8")
        raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i", f"color=c=black:s={WIDTH}x{height}:r=1:d={len(frames)}",
                              "-vf", f"ass={script},format=gray,scale={WIDTH}:{ROWS}:flags=area", "-f", "rawvideo", "-"],
                             capture_output=True, check=True).stdout
    out = []
    for index, frame in enumerate(frames):
        for row in range(len(frame)):
            line = raw[(index*ROWS+row)*WIDTH:(index*ROWS+row+1)*WIDTH]
            ink = [x for x, value in enumerate(line) if value]
            if not ink or ink[-1] >= WIDTH-2:
                raise ValueError(f"Line does not fit the measuring canvas: {frame[row]!r}")
            out.append(ink[-1]-ink[0]+1)
    return out


def bars(text, font, bold):
    return "{\\fnArial\\b0}|{\\fn%s\\b%d}%s{\\fnArial\\b0}|" % (font, bold, text)


def advances(items, font, bold):
    """Advance of each item, per unit of font size."""
    measured = extents([bars("", font, bold)]+[bars(item, font, bold) for item in items])
    return {item: round((extent-measured[0])/SIZE, 4) for item, extent in zip(items, measured[1:])}


def malayalam(font):
    pairs = [a+VIRAMA+b for a in CONSONANTS for b in CONSONANTS]
    ligated = [c+sign for c in CONSONANTS for sign in U_SIGNS]
    probes = [base+sign for base in BASES for sign in SIGNS+[VIRAMA]]+[base+" "+base for base in BASES]
    table = advances(CONSONANTS+SINGLES+pairs+ligated+probes, font, 1)
    mean = lambda values: round(sum(values)/len(values), 4)
    signs = {sign: max(0.0, mean([table[base+sign]-table[base] for base in BASES])) for sign in SIGNS}
    return dict(stacks={key: table[key] for key in CONSONANTS+SINGLES+pairs+ligated}, signs=signs,
                virama=max(0.0, mean([table[base+VIRAMA]-table[base] for base in BASES])),
                space=mean([table[base+" "+base]-2*table[base] for base in BASES]),
                default=mean([table[c] for c in CONSONANTS]))


def latin(font, bold):
    table = advances(ASCII+["a a", "aa"], font, bold)
    space = round(table.pop("a a")-table.pop("aa"), 4)
    return dict(advance=table, space=space, default=round(sum(table[c] for c in "abcdefghijklmnopqrstuvwxyz")/26, 4))


def build():
    data = dict(version=1, unit="advance per unit of ASS font size, measured through libass", measuredAtSize=SIZE,
                latin={key: latin(*value) for key, value in LATIN.items()},
                malayalam={key: malayalam(font) for key, font in MALAYALAM.items()})
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"), sort_keys=True)+"\n"
    OUT.write_text(text, encoding="utf-8")
    WEB.write_text(text, encoding="utf-8")
    return data


CHECK_LINES = ["മന്നാൻ സമുദായത്തിന്റെ", "ആചാരനുഷ്ഠാന", "അതായത് ഞങ്ങളുടെ ഉള്ളിൽ", "തന്നെ മുപ്പത്തി ഏഴ്", "സമൂഹമാണ്ത്തശ്മാണ്ടായിരുന്നില്ലോ",
               "വനവിവങ്ങൾ കഴിച്ച് രുചിയറിഞ്ഞ", "സ്ത്രീകളെയും കുട്ടികളെയും ഒക്കെ", "Mannan tribe 2024, ഒമ്പത്!", "ഗ്രാമപഞ്ചായത്തിലെ കോവിൽമല",
               "The quick brown fox, 2024!", "കേരളത്തിലെ ഏറ്റവും വലിയ നദിയായ", "പശ്ചിമഘട്ടത്തിൽ നിന്ന് ഉത്ഭവിച്ച്", "Kerala യിലെ tribal സമൂഹം",
               "ക്ഷേത്രത്തിൽ പ്രാർത്ഥിക്കുന്നു", "ഞങ്ങൾ ഇവിടെ വന്നിട്ട് നൂറ്റാണ്ടുകൾ"]


def check(lines=CHECK_LINES):
    """Whole lines as the export draws them against the table: (line, font, measured px, table px, error %) at size 60."""
    from . import caption_metrics as metrics
    from .media import script_runs
    rows = []
    for key in MALAYALAM:
        for template in ("minimal", "bold"):
            style = dict(font="Arial", template=template, malayalamFont=key, size=60)
            bold = 1 if template == "bold" else 0
            drawn = ["{\\fnArial\\b0}|{\\fnArial\\b%d}%s{\\fnArial\\b0}|" % (bold, script_runs(line, style)) for line in lines]
            measured = extents(["{\\fnArial\\b0}||"]+drawn, 120, 4000)
            for line, extent in zip(lines, measured[1:]):
                actual = (extent-measured[0])*60/120
                table = metrics.pixels(line, style)
                rows.append((line, key, template, round(actual, 1), round(table, 1), round(100*(table-actual)/actual, 1)))
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    if parser.parse_args().check:
        worst = 0.0
        for row in check():
            worst = max(worst, abs(row[-1]))
            print(*row, sep=" | ")
        print("largest error %", worst)
    else:
        built = build()
        print(OUT, {key: len(value["stacks"]) for key, value in built["malayalam"].items()})
