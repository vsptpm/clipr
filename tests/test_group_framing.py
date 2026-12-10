import os
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import group_framing
from engine.director import compile_segment
from engine.media import video_filters
from engine.timeline import validate

WIDTH = (9/16)/(16/9)   # crop share of a 16:9 source


def frames(start, end, boxes, fps=4):
    return [(start+i/fps, list(boxes)) for i in range(int((end-start)*fps))]


class GroupFramingPlanTests(unittest.TestCase):
    def test_crops_only_shots_whose_people_fit_and_keeps_whole_picture_elsewhere(self):
        pair_close = [(0.40, 0.3, 0.05, 0.1), (0.50, 0.3, 0.05, 0.1)]      # fits a 0.316 window
        pair_apart = [(0.10, 0.3, 0.05, 0.1), (0.80, 0.3, 0.05, 0.1)]      # does not
        samples = frames(0, 4, pair_close)+frames(4, 8, [])+frames(8, 12, pair_apart)
        result = group_framing.plan(samples, [4, 8], 12, WIDTH)
        self.assertEqual([row["layout"] for row in result["shots"]], ["crop", "fit", "fit"])
        self.assertEqual([row["reason"] for row in result["shots"][1:]], ["no faces", "group wider than a portrait crop"])
        framing = result["framing"]
        self.assertEqual(framing["mode"], "track")
        self.assertEqual(framing["fitRanges"], [[4.0, 12.0]])
        # Centred on the group, not on one face.
        self.assertAlmostEqual(framing["keyframes"][0][1], 0.475, places=3)
        times = [t for t, _ in framing["keyframes"]]
        self.assertEqual(times, sorted(set(times)))

    def test_a_shot_too_short_for_a_stable_crop_keeps_the_whole_picture(self):
        pair_close = [(0.40, 0.3, 0.05, 0.1), (0.50, 0.3, 0.05, 0.1)]
        samples = frames(0, 2, pair_close)+frames(2, 8, pair_close)
        result = group_framing.plan(samples, [2], 8, WIDTH)
        self.assertEqual([row["layout"] for row in result["shots"]], ["fit", "crop"])
        self.assertEqual(result["shots"][0]["reason"], "shot too short for a stable crop")

    def test_no_crop_when_no_shot_qualifies(self):
        result = group_framing.plan(frames(0, 6, []), [], 6, WIDTH)
        self.assertIsNone(result["framing"])

    def test_faces_in_too_few_samples_keep_whole_picture(self):
        samples = frames(0, 1, [(0.4, 0.3, 0.05, 0.1)])+frames(1, 6, [])
        self.assertIsNone(group_framing.plan(samples, [], 6, WIDTH)["framing"])

    def test_tiny_detections_are_ignored(self):
        samples = frames(0, 4, [(0.4, 0.3, 0.01, 0.02)])
        self.assertIsNone(group_framing.plan(samples, [], 4, WIDTH)["framing"])

    def test_crop_jumps_at_cuts_instead_of_panning_across_them(self):
        left = [(0.20, 0.3, 0.05, 0.1)]
        right = [(0.75, 0.3, 0.05, 0.1)]
        framing = group_framing.plan(frames(0, 4, left)+frames(4, 8, right), [4], 8, WIDTH)["framing"]
        before = [x for t, x in framing["keyframes"] if t < 4]
        after = [x for t, x in framing["keyframes"] if t >= 4]
        self.assertTrue(all(abs(x-before[0]) < 1e-6 for x in before))
        self.assertTrue(all(abs(x-after[0]) < 1e-6 for x in after))
        self.assertNotIn("fitRanges", framing)

    def test_measure_counts_containment_and_size_against_fit(self):
        samples = frames(0, 4, [(0.45, 0.3, 0.05, 0.2)])
        framing = group_framing.plan(samples, [], 4, WIDTH)["framing"]
        meta = dict(width=1920, height=1080)
        result = group_framing.measure(samples, framing, meta, 4)
        self.assertEqual(result["containedSamples"], result["faceSamples"])
        self.assertAlmostEqual(result["medianFaceHeight"], 0.2)
        self.assertAlmostEqual(result["medianFaceHeightFit"], 0.2*0.31640625)
        self.assertEqual(result["croppedSeconds"], 4)


class EdgeFaceTests(unittest.TestCase):
    def test_a_face_cut_by_the_picture_edge_is_kept_and_clamped(self):
        # RFM-007: the vlog's second person at 31 s had a box starting 2 px outside the picture and was dropped.
        for box, expected in (((-0.006, 0.4, 0.069, 0.12), (0.0, 0.4, 0.063, 0.12)),
                              ((0.2, 0.3, 0.1, 0.1), (0.2, 0.3, 0.1, 0.1))):
            for value, wanted in zip(group_framing.inside(box), expected):
                self.assertAlmostEqual(value, wanted)
        self.assertIsNone(group_framing.inside((-0.05, 0.4, 0.06, 0.12)))

    def test_an_edge_face_pulls_the_crop_to_include_both_people(self):
        pair = [(0.0, 0.3, 0.06, 0.1), (0.09, 0.3, 0.08, 0.1)]
        framing = group_framing.plan(frames(0, 4, pair), [], 4, WIDTH)["framing"]
        meta = dict(width=1920, height=1080)
        self.assertEqual(group_framing.measure(frames(0, 4, pair), framing, meta, 4)["containedSamples"], 16)


class GroupFramingRenderTests(unittest.TestCase):
    def test_filter_switches_between_crop_and_whole_picture(self):
        clip = dict(startSeconds=0, endSeconds=12, framing=dict(mode="track", keyframes=[[0, 0.4], [4, 0.4]],
                                                                fitRanges=[[4, 12]]))
        graph = video_filters(clip, Path("."))
        self.assertIn("[crop][whole]overlay=0:0:enable='between(t,4.000,11.999)'", graph)
        self.assertIn("boxblur", graph)
        self.assertTrue(graph.endswith("fps=30"))
        self.assertEqual(graph.count("fps="), 1)

    def test_without_ranges_tracking_is_unchanged(self):
        clip = dict(startSeconds=0, endSeconds=4, framing=dict(mode="track", keyframes=[[0, 0.4], [4, 0.6]]))
        self.assertNotIn("overlay", video_filters(clip, Path(".")))

    def test_timeline_validation_of_whole_picture_ranges(self):
        def plan(framing):
            return dict(version=2, sourceDurationSeconds=30,
                        clips=[dict(startSeconds=0, endSeconds=20, title="a", framing=framing)])
        good = dict(mode="track", keyframes=[[0, 0.5]], fitRanges=[[2, 5], [8, 20]])
        validate(plan(good), 30, 1, 60)
        for ranges in ([[5, 2]], [[2, 21]], [[4, 6], [5, 8]], [[1]]):
            with self.subTest(ranges=ranges), self.assertRaises(ValueError):
                validate(plan(dict(good, fitRanges=ranges)), 30, 1, 60)
        with self.assertRaises(ValueError):
            validate(plan(dict(mode="track", fitRanges=[[2, 5]])), 30, 1, 60)


class PeopleAutoFramingSwitchTests(unittest.TestCase):
    segment = dict(subject="two-people", layout="fit")

    def test_off_by_default(self):
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("CLIPR_PEOPLE_AUTO_FRAMING", None)
            self.assertEqual(compile_segment(dict(self.segment), {"visual": True}, False)["framing"], {"mode": "fit"})

    def test_opt_in_turns_people_fit_into_automatic_layout(self):
        with patch.dict(os.environ, {"CLIPR_PEOPLE_AUTO_FRAMING": "1"}):
            self.assertEqual(compile_segment(dict(self.segment), {"visual": True}, False)["framing"], {"mode": "auto"})
            self.assertEqual(compile_segment(dict(subject="product", layout="fit"), {"visual": True}, False)["framing"],
                             {"mode": "fit"})
            self.assertEqual(compile_segment(dict(self.segment), {}, False)["framing"], {"mode": "fit"})


if __name__ == "__main__":
    unittest.main()
