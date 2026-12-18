"""Regression guard for the existing layouts and content routes (TST-014), recorded before any work on adaptive
framing or a music profile. The filter graph and encoder arguments of every existing layout, and the category tables
the podcast and lifestyle workflows read, must stay exactly as they were on `aca4be3`. New categories and new framing
modes may be added; nothing recorded here may change without an owner decision and a new baseline.

    python tests/test_framing_regression.py --record     rewrite examples/framing-regression-baseline.json
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASELINE = ROOT/"examples"/"framing-regression-baseline.json"

KEYFRAMES = [[0, 0.42], [1.0, 0.44], [2.5, 0.61], [2.99, 0.61], [3.0, 0.38], [8.0, 0.4]]
CLIPS = {
    # podcast: one speaker followed, two speakers split, a fixed manual crop
    "podcast-track": dict(framing=dict(mode="track", keyframes=KEYFRAMES)),
    "podcast-split": dict(framing=dict(mode="split", left=0.27, right=0.71)),
    "podcast-split-headroom": dict(framing=dict(mode="split", left=0.3, right=0.7, headroom=0.3)),
    "podcast-manual-crop": dict(framing=dict(mode="center", centre=0.37)),
    "podcast-default": dict(),
    # lifestyle vlog: whole picture over a blur, a face followed in parts, black bars, baked bars removed
    "vlog-fit": dict(framing=dict(mode="fit")),
    "vlog-track-with-whole-picture": dict(framing=dict(mode="track", keyframes=KEYFRAMES, fitRanges=[[3.0, 5.5], [7.0, 8.0]])),
    "vlog-full-frame": dict(framing=dict(mode="full-frame")),
    "vlog-fit-source-crop": dict(framing=dict(mode="fit"), sourceCrop=[1920, 800, 0, 140]),
    "vlog-centre-source-crop": dict(framing=dict(mode="center", centre=0.5), sourceCrop=[1920, 800, 0, 140]),
    # output settings
    "output-720": dict(framing=dict(mode="center", centre=0.5), output=dict(width=720, height=1280)),
    "output-25fps-crf18": dict(framing=dict(mode="fit"), output=dict(fps=25, crf=18)),
}
CATEGORIES = ("podcast", "interview", "education", "daily-vlog", "lifestyle", "travel", "food", "beauty")


def current():
    sys.path.insert(0, str(ROOT))
    from engine import content, editorial, media, moments, reframe
    graphs = {}
    with tempfile.TemporaryDirectory() as work:
        for name, clip in CLIPS.items():
            graphs[name] = dict(filters=media.video_filters(clip, Path(work)),
                                encoder=media.encoder("2", clip.get("output", {})))
    routes = {}
    for category in CATEGORIES:
        profile = content.classify(600, None, category=category)
        routes[category] = dict(
            route=content.decide_route("auto", profile, True),
            routeWithoutCaptions=content.decide_route("auto", profile, False),
            style=content.STYLE_BY_CATEGORY.get(category, "auto"),
            policy=moments.policy_for(category),
            scoring=editorial.PROFILES_BY_CATEGORY.get(category, category if category in editorial.PROFILES else "default"))
    return dict(recordedAt="aca4be3", graphs=graphs, cropExpression=reframe.crop_expression(KEYFRAMES),
                routes=routes, categories=sorted(content.CATEGORIES), scoringProfiles=editorial.PROFILES)


class FramingRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.saved = json.loads(BASELINE.read_text(encoding="utf-8"))
        cls.now = json.loads(json.dumps(current()))

    def test_every_existing_layout_builds_the_same_filter_graph_and_encoder(self):
        for name, saved in self.saved["graphs"].items():
            with self.subTest(layout=name):
                self.assertEqual(self.now["graphs"][name], saved)

    def test_crop_expression_is_unchanged(self):
        self.assertEqual(self.now["cropExpression"], self.saved["cropExpression"])

    def test_podcast_and_lifestyle_routes_policies_and_styles_are_unchanged(self):
        for category, saved in self.saved["routes"].items():
            with self.subTest(category=category):
                self.assertEqual(self.now["routes"][category], saved)

    def test_existing_categories_and_scoring_profiles_are_kept(self):
        self.assertLessEqual(set(self.saved["categories"]), set(self.now["categories"]))
        for name, weights in self.saved["scoringProfiles"].items():
            with self.subTest(profile=name):
                self.assertEqual(self.now["scoringProfiles"][name], weights)


if __name__ == "__main__":
    if "--record" in sys.argv:
        BASELINE.write_text(json.dumps(current(), indent=1, ensure_ascii=False), encoding="utf-8")
        print("recorded", BASELINE)
    else:
        unittest.main()
