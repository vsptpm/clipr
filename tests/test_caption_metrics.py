"""CAP-023: font-aware caption fitting. Widths come from advances measured through the export's renderer; lines are
wrapped by those widths inside the safe area; a style without a Malayalam font is laid out exactly as before."""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import caption_metrics as metrics
from engine import caption_screens as cs
from engine import media
from engine.caption_screens import LINE_BREAK
from engine.caption_styles import settings

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT/"apps"/"web"/"app"/"caption-lines.ts"
WEB_TABLE = ROOT/"apps"/"web"/"app"/"caption-metrics.json"
JOINED = "സമൂഹമാണ്ത്തശ്മാണ്ടായിരുന്നില്ലോ"                # one recognised "word" wider than the safe area in Noto
MANNAN = ["മന്നാൻ സമുദായത്തിൻ്റെ ആചാരനുഷ്ഠാന", "അതായത് ഞങ്ങളുടെ ഉള്ളിൽ തന്നെ മുപ്പത്തി ഏഴ്", "വനവിവങ്ങൾ കഴിച്ച് രുചിിയറിഞ്ഞ പൂർവികന്മാർ",
          "അദ്ദേഹം പിത ഇീതിലേക്ക് കടന്നു വരികയാണ് നാല്", JOINED, "സ്ത്രീകളെയും കുട്ടികളെയും ഒക്കെ"]
MIXED = ["Mannan tribe 2024, ഒമ്പത്!", "Kerala യിലെ tribal സമൂഹം ഇവിടെ താമസിക്കുന്നു, about 400 families",
         "നമ്മുടെ apartment ഒൻപതാം floor ആണ് guys, so let's go and see the view from the balcony"]
LONG = ("കേരളത്തിലെ ഏറ്റവും വലിയ നദിയായ പെരിയാർ പശ്ചിമഘട്ടത്തിൽ നിന്ന് ഉത്ഭവിച്ച് അറബിക്കടലിൽ ചേരുന്നു, അതിന്റെ തീരത്ത് നിരവധി "
        "പട്ടണങ്ങൾ സ്ഥിതി ചെയ്യുന്നു, Mannan tribe അവിടെ നൂറ്റാണ്ടുകളായി താമസിക്കുന്നു.")
BOTH = patch.object(metrics, "installed", lambda key: True)       # the tests do not depend on this computer's fonts


def style(font=None, template="minimal", **more):
    return settings({"template": template, **({"malayalamFont": font} if font else {}), **more})


def clusters(text):
    """Orthographic clusters: a base with its viramas, joined consonants and signs. A line break never falls inside one."""
    return re.findall(r"[ക-ഺ](?:്[ക-ഺ])*[ാ-്ൗംഃ]*|.", text, re.S)


@BOTH
class MeasureTests(unittest.TestCase):
    def test_the_web_table_is_the_engine_table(self):
        self.assertEqual(WEB_TABLE.read_bytes(), (ROOT/"engine"/"caption_metrics.json").read_bytes())

    def test_noto_is_wider_than_sangam_and_both_are_measured_per_cluster(self):
        for text in MANNAN:
            self.assertGreater(metrics.pixels(text, style("noto")), 1.15*metrics.pixels(text, style("sangam")), text)
        font = metrics.table()["malayalam"]["noto"]
        # A conjunct is one measured stack, narrower than its consonants side by side.
        self.assertLess(font["stacks"]["ക്ക"], 2*font["stacks"]["ക"])
        self.assertAlmostEqual(metrics.advance("ക്ക", "noto", "arial"), font["stacks"]["ക്ക"])
        self.assertAlmostEqual(metrics.advance("കു", "noto", "arial"), font["stacks"]["കു"])          # a ligated sign
        self.assertAlmostEqual(metrics.advance("കാ", "noto", "arial"), font["stacks"]["ക"]+font["signs"]["ാ"])

    def test_what_is_not_drawn_takes_no_room(self):
        for raw, drawn in (("രുചിിയ", "രുചിയ"), ("ഇീതി", "ഇതി"), ("ശ്ി", "ശ്"), ("ക്്", "ക്"), ("കേരളത്തിൻ്റെ", "കേരളത്തിന്റെ"), ("ക‍ക", "കക")):
            for font in ("noto", "sangam"):
                self.assertAlmostEqual(metrics.advance(raw, font, "arial"), metrics.advance(drawn, font, "arial"), msg=raw)

    def test_mixed_script_uses_each_font_and_the_right_space(self):
        data = metrics.table()
        noto, arial = data["malayalam"]["noto"], data["latin"]["arial"]
        self.assertAlmostEqual(metrics.advance("ക ക", "noto", "arial"), 2*noto["stacks"]["ക"]+noto["space"])
        self.assertAlmostEqual(metrics.advance("ക a", "noto", "arial"), noto["stacks"]["ക"]+arial["space"]+arial["advance"]["a"])
        self.assertAlmostEqual(metrics.advance("2024,", "noto", "arial"), sum(arial["advance"][c] for c in "2024,"))
        self.assertGreater(metrics.advance("Wide", "noto", "arial-bold"), metrics.advance("Wide", "noto", "arial"))

    def test_a_long_stack_is_built_from_measured_pairs(self):
        font = metrics.table()["malayalam"]["noto"]["stacks"]
        expected = font["സ"]+(font["സ്ത"]-font["സ"])+(font["ത്ര"]-font["ത"])
        self.assertAlmostEqual(metrics.advance("സ്ത്ര", "noto", "arial"), expected)

    @unittest.skipUnless(shutil.which("ffmpeg") and all(metrics.FONTS[key]["files"][0] in {p.name for folder in metrics.font_folders() if folder.is_dir()
                                                                                         for p in folder.iterdir()} for key in metrics.FONTS),
                         "FFmpeg and both Malayalam fonts are needed to draw the lines")
    def test_the_table_matches_lines_drawn_by_the_export_renderer(self):
        from engine import caption_metrics_build
        rows = caption_metrics_build.check()
        self.assertTrue(rows)
        for line, font, template, drawn, measured, error in rows:
            self.assertLessEqual(abs(error), 1.5, (line, font, template, drawn, measured))
            self.assertGreaterEqual(measured, drawn-2, (line, font, "never narrower than drawn by more than rounding"))


@BOTH
class FittingTests(unittest.TestCase):
    def test_a_style_without_a_malayalam_font_is_laid_out_as_before(self):
        look = style()
        rule = metrics.fit(look)
        self.assertFalse(rule.measured)
        self.assertIs(rule.width, cs.width)
        self.assertEqual(rule.limit, cs.per_line(look["size"]))
        cue = dict(start=0.0, end=9.0, text=LONG)
        self.assertEqual(list(media.caption_lines(cue, look)), list(media.caption_lines(cue, settings({"template": "minimal"}))))
        self.assertEqual(metrics.scale(JOINED, look), 1.0)
        self.assertNotIn("\\fs", "".join(media.caption_lines(dict(start=0, end=2, text=JOINED), look)))

    def test_every_line_is_inside_the_safe_area_and_no_screen_has_more_than_two_lines(self):
        for font in ("noto", "sangam"):
            for template in ("minimal", "karaoke", "bold", "dynamic"):
                look = style(font, template)
                rule = metrics.fit(look)
                for text in MANNAN+MIXED+[LONG]:
                    screens = cs.display_screens(dict(start=0.0, end=12.0, text=text), look["size"], fit=rule)
                    self.assertEqual(" ".join(s["text"] for s in screens).split(), text.split(), "every word kept, in order")
                    for screen in screens:
                        broken = cs.with_break(screen["text"], look["size"], fit=rule)
                        rows = broken.split(LINE_BREAK)
                        self.assertLessEqual(len(rows), 2)
                        for row in rows:
                            if len(row.split()) > 1:
                                self.assertLessEqual(metrics.pixels(row, look), metrics.USABLE_WIDTH+1e-6, (font, template, row))
                            # A break falls on a space of the saved text, never inside a word or a cluster.
                            self.assertEqual(clusters(" ".join(rows)), clusters(" ".join(screen["text"].split())))

    def test_a_longer_caption_becomes_successive_timed_screens(self):
        look = style("noto")
        screens = cs.display_screens(dict(start=10.0, end=22.0, text=LONG), look["size"], fit=metrics.fit(look))
        self.assertGreater(len(screens), 2)
        self.assertEqual(screens[0]["start"], 10.0)
        self.assertEqual(screens[-1]["end"], 22.0)
        self.assertTrue(all(a["end"] <= b["start"]+1e-9 and a["start"] < a["end"] for a, b in zip(screens, screens[1:])))
        # Noto is wider, so the same caption needs at least as many screens as in the narrower font.
        narrow = cs.display_screens(dict(start=10.0, end=22.0, text=LONG), look["size"], fit=metrics.fit(style("sangam")))
        self.assertGreaterEqual(len(screens), len(narrow))

    def test_only_a_single_word_wider_than_the_safe_area_is_drawn_smaller(self):
        look = style("noto")
        self.assertGreater(metrics.pixels(JOINED, look), metrics.USABLE_WIDTH)
        factor = metrics.scale(JOINED, look)
        self.assertTrue(0.6 <= factor < 1, factor)
        self.assertLessEqual(metrics.pixels(JOINED, look)*factor, metrics.USABLE_WIDTH)
        [line] = list(media.caption_lines(dict(start=0.0, end=2.0, text=JOINED), look))
        self.assertIn("{\\fs%d}" % int(look["size"]*factor), line)
        for text in MANNAN[:4]+MIXED:                       # ordinary captions keep their size
            for line in media.caption_lines(dict(start=0.0, end=6.0, text=text), look):
                self.assertNotIn("\\fs", line, text)
        self.assertEqual(metrics.scale(JOINED, style("sangam")), 1.0, "fits in the narrower font at this size")
        # Sharing a screen with a short word: two lines are kept and the screen is scaled by its wider line.
        broken = cs.with_break(JOINED+" ശരി", look["size"], fit=metrics.fit(look))
        self.assertEqual(broken.split(LINE_BREAK), [JOINED, "ശരി"])
        self.assertEqual(metrics.scale(broken, look), factor)

    def test_export_draws_malayalam_in_the_chosen_font_and_latin_in_the_caption_font(self):
        for font, family in (("noto", "Noto Sans Malayalam"), ("sangam", "Malayalam Sangam MN")):
            line = " ".join(media.caption_lines(dict(start=0.0, end=3.0, text="Mannan tribe 2024, ഒമ്പത്!"), style(font)))
            self.assertIn("{\\fn%s\\b1}ഒമ്പത്{\\fnArial\\b0}" % family, line)
            self.assertNotIn("\\fn%s\\b1}Mannan" % family, line)

    def test_saved_text_is_never_changed(self):
        cue = dict(start=0.0, end=6.0, text="വനവിവങ്ങൾ കഴിച്ച് രുചിിയറിഞ്ഞ പൂർവികന്മാർ കേരളത്തിൻ്റെ")
        before = json.dumps(cue, ensure_ascii=False)
        list(media.caption_lines(cue, style("noto")))
        cs.display_screens(cue, 60, fit=metrics.fit(style("noto")))
        self.assertEqual(json.dumps(cue, ensure_ascii=False), before)


class FontChoiceTests(unittest.TestCase):
    def test_only_the_two_fonts_are_accepted(self):
        self.assertEqual(style("noto")["malayalamFont"], "noto")
        self.assertEqual(style("sangam")["malayalamFont"], "sangam")
        self.assertNotIn("malayalamFont", style())
        with self.assertRaises(ValueError):
            settings({"template": "minimal", "malayalamFont": "comic"})

    def test_a_font_that_is_not_installed_is_drawn_and_measured_as_the_installed_one(self):
        with patch.object(metrics, "installed", lambda key: key == "sangam"):
            self.assertEqual(metrics.resolve(style("noto")), "sangam")
            self.assertEqual(metrics.default_font(), "sangam")
            self.assertEqual(metrics.pixels("കേരളം", style("noto")), metrics.pixels("കേരളം", style("sangam")))
            self.assertIn("\\fnMalayalam Sangam MN\\b1", " ".join(media.caption_lines(dict(start=0, end=2, text="കേരളം"), style("noto"))))
        with patch.object(metrics, "installed", lambda key: True):
            self.assertEqual(metrics.default_font(), "noto")
            self.assertEqual(metrics.resolve(style("noto")), "noto")
        self.assertIsNone(metrics.resolve(style()))

    def test_new_malayalam_clips_name_the_font_and_other_projects_do_not(self):
        from studio.store import caption_appearance
        with patch.object(metrics, "installed", lambda key: True):
            self.assertEqual(caption_appearance({"caption": "minimal", "language": "ml"}), {"template": "minimal", "malayalamFont": "noto"})
            self.assertEqual(caption_appearance({"caption": "bold", "language": "en", "language_choice": "mixed"})["malayalamFont"], "noto")
            self.assertEqual(caption_appearance({"caption": "karaoke", "language": "en"}), {"template": "karaoke"})


@unittest.skipUnless(shutil.which("node"), "Node.js is needed to run the preview's rule")
@BOTH
class PreviewParityTests(unittest.TestCase):
    """apps/web/app/caption-lines.ts gives the same widths, breaks, screens and scale as the export."""
    def run_node(self, body):
        script = (f"import * as m from {json.dumps(MODULE.as_uri())}; import {{readFileSync}} from 'node:fs';"
                  f"const table = JSON.parse(readFileSync({json.dumps(str(WEB_TABLE))}, 'utf8'));"+body)
        result = subprocess.run(["node", "--experimental-strip-types", "--no-warnings", "--input-type=module", "-e", script],
                                capture_output=True, encoding="utf-8", timeout=120)   # UTF-8 on Windows too (TST-013)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_widths_match(self):
        texts = MANNAN+MIXED+[LONG, "", " ", "ക്ഷ്മ സ്ത്ര ന്ത്ര", "日本語 🎉 ok", "ാ ്", "a  b   ക  ഖ"]
        got = self.run_node(f"const texts = {json.dumps(texts, ensure_ascii=False)};"
                            "console.log(JSON.stringify(['noto','sangam'].map(f => ['arial','arial-bold'].map(l => texts.map(t => m.metricAdvance(t, table, f, l))))));")
        for i, font in enumerate(("noto", "sangam")):
            for j, face in enumerate(("arial", "arial-bold")):
                for text, value in zip(texts, got[i][j]):
                    self.assertAlmostEqual(value, metrics.advance(text, font, face), places=9, msg=(font, face, text))

    def test_breaks_screens_and_scale_match(self):
        cues = [dict(start=0.0, end=12.0, text=text) for text in MANNAN+MIXED+[LONG, JOINED+" ശരി", "ശരി "+JOINED, JOINED+" "+JOINED]]
        cues.append(dict(start=3.217, end=15.9, text=LONG, words=[
            dict(text=token, start=round(3.217+index*0.5, 3), end=round(3.217+index*0.5+0.4, 3), timing="recognised")
            for index, token in enumerate(LONG.split())]))
        cases = [(font, template) for font in ("noto", "sangam") for template in ("minimal", "bold")]
        got = self.run_node(
            f"const cues = {json.dumps(cues, ensure_ascii=False)}; const out = [];"
            f"for (const [font, template, size] of {json.dumps([(f, t, style(f, t)['size']) for f, t in cases])}) {{"
            "const fit = m.captionFit(table, size, font, template === 'bold');"
            "out.push(cues.map(c => { const screens = m.displayScreens(c, size, fit);"
            "return screens.map(s => { const lines = m.captionLines(s.text, size, fit); return {start: s.start, end: s.end, lines, scale: m.captionScale(lines, fit)}; }); })); }"
            "console.log(JSON.stringify(out));")
        for (font, template), preview in zip(cases, got):
            look = style(font, template)
            rule = metrics.fit(look)
            for cue, shown in zip(cues, preview):
                screens = cs.display_screens(cue, look["size"], fit=rule)
                expected = []
                for screen in screens:
                    broken = cs.with_break(screen["text"], look["size"], fit=rule)
                    lines = [" ".join(part.split()) for part in broken.split(LINE_BREAK)] if LINE_BREAK in broken else [screen["text"]]
                    expected.append(dict(start=screen["start"], end=screen["end"], lines=lines, scale=metrics.scale(broken, look)))
                self.assertEqual(shown, expected, (font, template, cue["text"][:30]))


if __name__ == "__main__":
    unittest.main()
