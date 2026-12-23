"""The editor preview breaks a caption screen where the export does (sprint 19).

The export writes each two-line screen's break itself (engine.caption_screens.with_break) and turns the renderer's
wrapping off. apps/web/app/caption-lines.ts repeats the rule for the preview. This runs the TypeScript file with Node
and compares the two on English, Malayalam and mixed text, and on how a cue too long for two lines is cut into display
screens (engine.caption_screens.display_screens against `displayScreens` and `displayLinesAt`).
"""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

from engine.caption_screens import LINE_BREAK, display_screens, with_break

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT/"apps"/"web"/"app"/"caption-lines.ts"
TEXTS = [
    "So the first thing we did, when we landed, was find the hotel",
    "And that is why the mission matters to all of us here today.",
    "short line",
    "ഡാനി ചാച്ചൻ പാത്രം വാങ്ങിച്ചിട്ട് ഞാൻ പറഞ്ഞു",
    "കവറോടെയാണ് നമ്മുടെ കയ്യിൽ ഉള്ളത്ൈസ് അന്ന് നോക്കി നോക്കി",
    "അബുദാബിത് ആനി ഇതാണ് അബുദാബി അമ്മേരോടെ നീ നോക്ക്",
    "ഇനി നമ്മുടെ വണ്ടി ഏതാണ് നമുക്ക് നോക്കാം നമ്മൾ ഏത്",
    "നമ്മുടെ apartment ഒൻപതാം floor ആണ് guys, so let's go",
    "word",
    "ok xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx",
    "  extra   spaces   between  the words of a caption line here ",
    "日本語のキャプションです とても長い文章になります 二行に",
    "Party time 🎉🎉 with the whole family tonight 🎂 yes",
]

MALAYALAM = ("ഡാനി ചാച്ചൻ പാത്രം വാങ്ങിച്ചിട്ട് ഞാൻ പറഞ്ഞു, കവറോടെയാണ് നമ്മുടെ കയ്യിൽ ഉള്ളത് അന്ന് നോക്കി നോക്കി. അബുദാബിത് ആനി ഇതാണ് "
             "അബുദാബി അമ്മേരോടെ നീ നോക്ക് ഇനി നമ്മുടെ വണ്ടി ഏതാണ് നമുക്ക് നോക്കാം നമ്മൾ ഏത് വണ്ടിയിലാണ് പോകുന്നത് എന്ന് അറിയില്ല")
ENGLISH = ("So the first thing we did, when we landed in the city after a very long flight, was find the hotel and sleep for "
           "a while because none of us had slept at all on the plane. And then we went out for dinner with the whole family "
           "and talked about what we wanted to see")
MIXED = ("നമ്മുടെ apartment ഒൻപതാം floor ആണ് guys, so let's go and see the view from the balcony ഇവിടെ നിന്ന് നോക്കിയാൽ "
         "മുഴുവൻ city കാണാം, it is honestly the best thing about this place നമുക്ക് പോയി നോക്കാം")


def timed(text, start, end, pause_after=None, pieces=False):
    """Word times that spell the text: evenly spread, with a 1.2 s pause after word `pause_after`, and some words in two pieces."""
    tokens = text.split()
    step = (end-start-(1.2 if pause_after is not None else 0))/len(tokens)
    words, at = [], start
    for index, token in enumerate(tokens):
        if pieces and index % 5 == 2 and len(token) > 3:
            middle = len(token)//2
            words += [dict(text=token[:middle], start=round(at, 3), end=round(at+step*0.4, 3), timing="recognised"),
                      dict(text=token[middle:], start=round(at+step*0.45, 3), end=round(at+step*0.9, 3), timing="recognised")]
        else:
            words.append(dict(text=token, start=round(at, 3), end=round(at+step*0.9, 3), timing="recognised"))
        at += step+(1.2 if index == pause_after else 0)
    return words


LONG_CUES = [
    dict(start=0, end=12, text=MALAYALAM),
    dict(start=3.217, end=15.9, text=MALAYALAM, words=timed(MALAYALAM, 3.217, 15.9, pause_after=9)),
    dict(start=1.1, end=14.37, text=ENGLISH, words=timed(ENGLISH, 1.1, 14.37, pieces=True)),
    dict(start=0.5, end=9.75, text=ENGLISH, textMode="condensed"),
    dict(start=20.004, end=31.3, text=MIXED, words=timed(MIXED, 20.004, 31.3, pause_after=14)),
    dict(start=2, end=10, text=MIXED, words=[dict(text="wrong", start=2, end=3, timing="recognised")]),
    dict(start=0, end=0.2, text=ENGLISH),
    dict(start=0, end=4, text="ok "+"x"*120+" and then a few more words after it to fill the screen out"),
    dict(start=0, end=3, text="And that is why the mission matters."),
    dict(start=0, end=9, text=ENGLISH, textMode="overlay"),
]


def export_lines(text, size):
    broken = with_break(text, size)
    return [" ".join(part.split()) for part in broken.split(LINE_BREAK)] if LINE_BREAK in broken else [text]


def node(script):
    # The script goes in on standard input, as UTF-8: Windows limits a command line to about 32,000 characters and
    # reads a pipe in the system code page unless told otherwise (TST-013).
    return subprocess.run(["node", "--experimental-strip-types", "--no-warnings", "--input-type=module"],
                          input=script, capture_output=True, encoding="utf-8", timeout=120)


@unittest.skipUnless(shutil.which("node"), "Node.js is needed to run the preview's rule")
class CaptionLineParityTests(unittest.TestCase):
    def test_preview_breaks_where_the_export_breaks(self):
        script = (f"import {{captionLines}} from {json.dumps(MODULE.as_uri())};"
                  f"const texts = {json.dumps(TEXTS, ensure_ascii=False)};"
                  "for (const size of [60, 66, 80]) console.log(JSON.stringify(texts.map(t => captionLines(t, size))));")
        result = node(script)
        self.assertEqual(result.returncode, 0, result.stderr)
        for size, line in zip([60, 66, 80], result.stdout.strip().splitlines()):
            preview = json.loads(line)
            export = [[" ".join(part.split()) for part in with_break(text, size).split(LINE_BREAK)] if LINE_BREAK in with_break(text, size)
                      else [text] for text in TEXTS]
            self.assertEqual(preview, export, f"size {size}")

    def test_preview_cuts_long_cues_into_the_export_screens(self):
        sizes = [60, 66, 80]
        times = []
        for cue in LONG_CUES:
            moments = {round(cue["start"]-0.1+0.037*step, 4) for step in range(int((cue["end"]-cue["start"]+0.2)/0.037)+1)}
            for size in sizes:
                for screen in display_screens(cue, size):
                    for edge in (screen["start"], screen["end"]):
                        moments |= {edge, edge-0.0005, edge+0.0005}
            times.append(sorted(moments))
        script = (f"import {{displayScreens, displayLinesAt}} from {json.dumps(MODULE.as_uri())};"
                  f"const cues = {json.dumps(LONG_CUES, ensure_ascii=False)}; const times = {json.dumps(times)};"
                  f"for (const size of {json.dumps(sizes)}) console.log(JSON.stringify({{"
                  "screens: cues.map(c => displayScreens(c, size)),"
                  "at: cues.map((c, i) => times[i].map(t => displayLinesAt(c, t, size)))}));")
        result = node(script)
        self.assertEqual(result.returncode, 0, result.stderr)
        cut = 0
        for size, line in zip(sizes, result.stdout.strip().splitlines()):
            preview = json.loads(line)
            for index, cue in enumerate(LONG_CUES):
                screens = display_screens(cue, size)
                cut += len(screens) > 1
                self.assertEqual(preview["screens"][index], [dict(start=s["start"], end=s["end"], text=s["text"]) for s in screens],
                                 f"size {size} cue {index}")
                for moment, lines in zip(times[index], preview["at"][index]):
                    shown = next((s for s in screens if s["start"] <= moment < s["end"]), None)
                    expected = None if shown is None else [shown["text"]] if cue.get("textMode") == "overlay" else export_lines(shown["text"], size)
                    self.assertEqual(lines, expected, f"size {size} cue {index} at {moment}")
                    if lines is not None and cue.get("textMode") != "overlay" and len(screens) > 1:
                        self.assertLessEqual(len(lines), 2)
        self.assertGreaterEqual(cut, 15)      # most long cues are cut at every size

    def test_some_screens_need_two_lines(self):
        self.assertTrue(any(LINE_BREAK in with_break(text, 60) for text in TEXTS))
        self.assertEqual(with_break("short line", 60), "short line")


if __name__ == "__main__":
    unittest.main()
