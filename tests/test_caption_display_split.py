"""A cue too long for two lines is drawn as two-line screens, for display only (engine.caption_screens.display_screens).

A cue written by hand or saved before screens were cut can hold 200 characters, which the renderer would draw as
four or more lines over the picture. engine.media.caption_lines cuts such a cue into consecutive screens of at most
two lines each, timed as `shape` times them, and leaves the saved cue as it is.
"""
import copy
import re
import unittest

from engine.caption_screens import display_screens, fits, per_line
from engine.caption_styles import settings
from engine.media import ass_time, caption_lines

MALAYALAM = ("ഡാനി ചാച്ചൻ പാത്രം വാങ്ങിച്ചിട്ട് ഞാൻ പറഞ്ഞു, കവറോടെയാണ് നമ്മുടെ കയ്യിൽ ഉള്ളത് അന്ന് നോക്കി നോക്കി. അബുദാബിത് ആനി ഇതാണ് "
             "അബുദാബി അമ്മേരോടെ നീ നോക്ക് ഇനി നമ്മുടെ വണ്ടി ഏതാണ് നമുക്ക് നോക്കാം നമ്മൾ ഏത് വണ്ടിയിലാണ് പോകുന്നത് എന്ന് അറിയില്ല")
DIALOGUE = re.compile(r"^Dialogue: (\d+),([^,]+),([^,]+),Clipr,,0,0,\d+,,(.*)$")


def words(text, start, end):
    tokens = text.split()
    step = (end-start)/len(tokens)
    return [dict(text=token, start=round(start+index*step, 3), end=round(start+index*step+step*0.9, 3), timing="recognised")
            for index, token in enumerate(tokens)]


def parse(lines):
    out = []
    for line in lines:
        match = DIALOGUE.match(line)
        assert match, line
        out.append((match[2], match[3], match[4]))
    return out


def plain(text):
    return re.sub(r"\{[^}]*\}", "", text)


class DisplaySplitTests(unittest.TestCase):
    def check(self, cue, template):
        style = settings({"template": template})
        saved = copy.deepcopy(cue)
        drawn = parse(caption_lines(cue, style))
        self.assertEqual(cue, saved, "the saved cue must not change")
        self.assertGreater(len(drawn), 1)
        screens = []
        for _, _, text in drawn:
            self.assertLessEqual(text.count("\\N"), 1, text)
            words_shown = plain(text).replace("\\N", " ").split()
            if not screens or screens[-1] != words_shown:          # a highlighted screen repeats its text per word
                screens.append(words_shown)
        self.assertEqual([word for screen in screens for word in screen], cue["text"].split(), "every word once, in order")
        limit = per_line(style["size"])
        self.assertTrue(all(fits(screen, limit) for screen in screens))
        self.assertEqual(drawn[0][0], ass_time(cue["start"]))
        self.assertEqual(drawn[-1][1], ass_time(cue["end"]))
        for before, after in zip(drawn, drawn[1:]):
            self.assertEqual(before[1], after[0], "screens follow one another with no gap or overlap")
        return drawn

    def test_long_malayalam_cue_is_drawn_as_two_line_screens(self):
        self.assertGreaterEqual(len(MALAYALAM), 230)
        for template in ("minimal", "karaoke", "bold", "dynamic"):
            with self.subTest(template=template):
                self.check(dict(start=4.0, end=16.0, text=MALAYALAM), template)

    def test_condensed_cue_is_cut_too(self):
        self.check(dict(start=0.0, end=12.0, text=MALAYALAM, textMode="condensed"), "minimal")

    def test_word_highlighting_survives_the_cut(self):
        cue = dict(start=2.0, end=14.0, text=MALAYALAM, words=words(MALAYALAM, 2.0, 14.0))
        drawn = self.check(cue, "karaoke")
        highlighted = [text for _, _, text in drawn if "\\1c&H" in text]
        self.assertEqual(len(highlighted), len(MALAYALAM.split()), "each word is highlighted once")

    def test_cue_that_fits_or_cannot_be_cut_is_drawn_as_before(self):
        style = settings({"template": "minimal"})
        short = dict(start=0.0, end=3.0, text="And that is why the mission matters.")
        self.assertEqual(display_screens(short, style["size"]), [short])
        self.assertEqual(len(list(caption_lines(short, style))), 1)
        hurried = dict(start=0.0, end=0.2, text=MALAYALAM)            # no time to share among screens
        self.assertEqual(display_screens(hurried, style["size"]), [hurried])
        overlay = dict(start=0.0, end=9.0, text=MALAYALAM, textMode="overlay")
        self.assertEqual(display_screens(overlay, style["size"]), [overlay])
        self.assertEqual(len(list(caption_lines(overlay, style))), 1)

    def test_screens_keep_their_own_words(self):
        cue = dict(start=2.0, end=14.0, text=MALAYALAM, words=words(MALAYALAM, 2.0, 14.0))
        screens = display_screens(cue, 66)
        self.assertGreater(len(screens), 1)
        for screen in screens:
            self.assertEqual([word["text"] for word in screen["words"]], screen["text"].split())
            self.assertNotIn("textMode", screen)


if __name__ == "__main__":
    unittest.main()
