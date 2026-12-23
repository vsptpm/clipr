"""Malayalam caption drawing (CAP-020): repairs only what fonts cannot shape, keeps valid text, explicit font runs."""
import re
import subprocess
import unittest
from pathlib import Path

from engine import malayalam_text as ml
from engine import media
from engine.caption_styles import settings

ROOT = Path(__file__).resolve().parents[1]


class DisplayTests(unittest.TestCase):
    def test_valid_malayalam_is_unchanged(self):
        for text in ("കഴിച്ച് രുചിയറിഞ്ഞ പൂർവികന്മാർ",          # samvruthokaram before a space, chillu ർ
                     "സ്ത്രീകളെയും കുട്ടികളെയും ഒക്കെ",          # conjuncts, vowel signs
                     "ൽ ൾ ൺ ർ ൻ",                              # chillus
                     "ക്ഷേത്രം 2024, ഒമ്പത്! Mannan tribe",      # mixed script, numbers, punctuation
                     "ഗ്രാമപഞ്ചായത്തിലെ കോവിൽമല",                 # long words
                     "Plain English stays as it is."):
            self.assertEqual(ml.display(text), text, text)

    def test_orphan_signs_from_the_recogniser_are_left_out(self):
        self.assertEqual(ml.display("രുചിിയറിഞ്ഞ"), "രുചിയറിഞ്ഞ")          # doubled vowel sign
        self.assertEqual(ml.display("ഇീതിലേക്ക്"), "ഇതിലേക്ക്")             # sign after an independent vowel
        self.assertEqual(ml.display("ശ്ി"), "ശ്")                          # sign after a virama
        self.assertEqual(ml.display("ാ തുടക്കം"), " തുടക്കം")              # sign at the start
        self.assertEqual(ml.display("ൻി"), "ൻ")                            # sign after a chillu
        self.assertEqual(ml.display("ക്്"), "ക്")                           # doubled virama

    def test_nta_uses_the_widely_supported_spelling_and_text_is_nfc(self):
        self.assertEqual(ml.display("കേരളത്തിൻ്റെ"), "കേരളത്തിന്റെ")
        self.assertEqual(ml.display("\u0d15\u0d46\u0d3e"), "\u0d15\u0d4a")   # decomposed o sign composed by NFC

    def test_no_dotted_circle_on_the_mannan_captions(self):
        # Every repaired cue is free of sequences that need a dotted circle: a sign or virama after a non-consonant.
        bad = re.compile("(?:^|[^ക-ഺ])[ാ-്ൗൢൣ]")
        for text in ("വനവിവങ്ങൾ കഴിച്ച് രുചിിയറിഞ്ഞ പൂർവികന്മാർ", "അദ്ദേഹം പിത ഇീതിലേക്ക് കടന്നു വരികയാണ് നാല്",
                     "സമൂഹമാണ്ത്തശ്ിമാണ്ടായിരുന്നില്ലോ", "മന്നാൻ സമുദായത്തിൻ്റെ ആചാരനുഷ്ഠാന"):
            fixed = ml.display(text)
            self.assertIsNone(bad.search(fixed.replace("്", "")), fixed)
            self.assertNotIn("ൻ്റ", fixed)


class ExportTests(unittest.TestCase):
    def test_malayalam_runs_get_the_malayalam_font_and_the_saved_cue_is_untouched(self):
        cue = dict(start=1.0, end=3.0, text="സമൂഹമാണ്ത്തശ്ിമാണ് Mannan 2024 കേരളത്തിൻ്റെ")
        lines = list(media.caption_lines(cue, settings({"template": "minimal"})))
        joined = " ".join(lines)
        self.assertIn("{\\fn%s\\b1}" % media.MALAYALAM_FONT, joined)
        self.assertIn("{\\fnArial\\b0}", joined)
        self.assertIn("കേരളത്തിന്റെ", joined)
        self.assertNotIn("ശ്ി", joined)
        self.assertNotIn("\\fn%s\\b1}Mannan" % media.MALAYALAM_FONT, joined)    # Latin stays in the style font
        self.assertEqual(cue["text"], "സമൂഹമാണ്ത്തശ്ിമാണ് Mannan 2024 കേരളത്തിൻ്റെ")

    def test_font_runs_stay_outside_override_blocks(self):
        text = "{\\1c&H00FF00&}കേരളം{\\r} tribe"
        tagged = media.script_runs(text, settings({"template": "karaoke"}))
        self.assertTrue(tagged.startswith("{\\1c&H00FF00&}{\\fn"), tagged)
        self.assertTrue(all(block.count("{") == 1 for block in re.findall(r"\{[^}]*\}", tagged)))

    def test_ascii_lines_are_unchanged(self):
        self.assertEqual(media.script_runs("Hello world", settings(None)), "Hello world")

    def test_browser_twin_matches(self):
        # The preview runs apps/web/app/malayalam.ts; both must give the same drawn text.
        samples = ["രുചിിയറിഞ്ഞ", "ഇീതിലേക്ക്", "ശ്ി", "കേരളത്തിൻ്റെ", "കഴിച്ച് രുചി Mannan 2024", "ൻി ക്്"]
        script = ROOT/"apps"/"web"/"app"/"malayalam.ts"
        source = script.read_text(encoding="utf-8").replace("export function", "function")
        source = re.sub(r"\(text: string\): string", "(text)", source)
        source = re.sub(r"\(c: number\)", "(c)", source)
        source = source.replace("out.codePointAt(out.length-1)!", "out.codePointAt(out.length-1)").replace("ch.codePointAt(0)!", "ch.codePointAt(0)")
        program = source + "\nconst samples = JSON.parse(process.argv[1]);\nconsole.log(JSON.stringify(samples.map(malayalamDisplay)));"
        import json
        try:
            output = subprocess.run(["node", "-e", program, json.dumps(samples)], capture_output=True, encoding="utf-8", timeout=30, check=True).stdout
        except (FileNotFoundError, subprocess.CalledProcessError) as exc:
            self.skipTest(f"node unavailable: {exc}")
        self.assertEqual(json.loads(output), [ml.display(s) for s in samples])


if __name__ == "__main__":
    unittest.main()
