"""Split-screen captions sit on the seam between the two panels unless the owner chose a position (RFM-008)."""
import re
import tempfile
import unittest
from pathlib import Path

from engine.media import video_filters

CUE = {"start": 0.0, "end": 1.5, "text": "ഒന്ന് രണ്ട്"}


def dialogue(clip):
    with tempfile.TemporaryDirectory() as folder:
        video_filters(clip, Path(folder))
        text = (Path(folder)/"captions.ass").read_text(encoding="utf-8")
    return next(line for line in text.splitlines() if line.startswith("Dialogue:"))


class SplitCaptionTests(unittest.TestCase):
    def test_split_captions_default_to_the_seam(self):
        line = dialogue({"framing": {"mode": "split"}, "captions": [CUE], "captionAppearance": {"template": "minimal"}})
        self.assertIn(",0,0,885,,{\\an2}", line)
        self.assertTrue(re.sub(r"\{[^}]*\}", "", line).endswith("ഒന്ന് രണ്ട്"), "Malayalam text unchanged")

    def test_owner_position_and_other_layouts_are_unchanged(self):
        chosen = dialogue({"framing": {"mode": "split"}, "captions": [CUE],
                           "captionAppearance": {"template": "minimal", "position": "upper"}})
        self.assertNotIn("885", chosen)
        fit = dialogue({"framing": {"mode": "fit"}, "captions": [CUE], "captionAppearance": {"template": "minimal"}})
        self.assertIn(",0,0,0,,", fit, "style position, no override")


if __name__ == "__main__":
    unittest.main()
