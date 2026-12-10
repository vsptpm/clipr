"""The editor preview breaks a caption screen where the export does (sprint 19).

The export writes each two-line screen's break itself (engine.caption_screens.with_break) and turns the renderer's
wrapping off. apps/web/app/caption-lines.ts repeats the rule for the preview. This runs the TypeScript file with Node
and compares the two on English, Malayalam and mixed text.
"""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

from engine.caption_screens import LINE_BREAK, with_break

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


@unittest.skipUnless(shutil.which("node"), "Node.js is needed to run the preview's rule")
class CaptionLineParityTests(unittest.TestCase):
    def test_preview_breaks_where_the_export_breaks(self):
        script = (f"import {{captionLines}} from {json.dumps(MODULE.as_uri())};"
                  f"const texts = {json.dumps(TEXTS, ensure_ascii=False)};"
                  "for (const size of [60, 66, 80]) console.log(JSON.stringify(texts.map(t => captionLines(t, size))));")
        result = subprocess.run(["node", "--experimental-strip-types", "--no-warnings", "--input-type=module", "-e", script],
                                capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        for size, line in zip([60, 66, 80], result.stdout.strip().splitlines()):
            preview = json.loads(line)
            export = [[" ".join(part.split()) for part in with_break(text, size).split(LINE_BREAK)] if LINE_BREAK in with_break(text, size)
                      else [text] for text in TEXTS]
            self.assertEqual(preview, export, f"size {size}")

    def test_some_screens_need_two_lines(self):
        self.assertTrue(any(LINE_BREAK in with_break(text, 60) for text in TEXTS))
        self.assertEqual(with_break("short line", 60), "short line")


if __name__ == "__main__":
    unittest.main()
