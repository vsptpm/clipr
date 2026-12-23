"""Follow one face where there is one, and say so when a layout could not be applied (RFM-016, RFM-017)."""
import json
import random
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import project, timeline
from engine.reframe import PARTIAL, crop_expression, partial_track
from studio import worker


def samples(start, end, centre, fps=4):
    return [(i/fps, centre) for i in range(round(start*fps), round(end*fps))]


class PartialTrack(unittest.TestCase):
    def test_face_for_part_of_the_clip_is_followed_there_only(self):
        keyframes, ranges = partial_track(samples(0, 4, 0.3), [], 8, 4, 1.5)
        self.assertEqual(ranges, [[3.875, 8]])
        self.assertTrue(all(x == 0.3 for _, x in keyframes))
        self.assertLessEqual(keyframes[-1][0], 3.875)
        crop_expression(keyframes)

    def test_two_stretches_hold_their_own_position_and_split_at_the_cut(self):
        found = samples(0, 3, 0.2)+samples(6, 10, 0.8)
        keyframes, ranges = partial_track(found, [6.0], 10, 4, 1.5)
        self.assertEqual(ranges, [[2.875, 6.0]])
        # The crop reaches the second face's position before that stretch is shown, not by panning into it.
        at = dict(keyframes)
        self.assertEqual(at[5.99], 0.2)
        self.assertEqual(at[6.0], 0.8)
        self.assertEqual([t for t, _ in keyframes], sorted({t for t, _ in keyframes}))
        crop_expression(keyframes)

    def test_adjacent_shots_leave_no_whole_picture_gap(self):
        keyframes, ranges = partial_track(samples(0, 3, 0.2)+samples(3, 6, 0.7), [3.0], 6, 4, 1.5)
        self.assertEqual(ranges, [])
        self.assertEqual(dict(keyframes)[3.0], 0.7)
        crop_expression(keyframes)

    def test_short_glimpses_are_not_followed(self):
        self.assertEqual(partial_track(samples(2, 2.5, 0.5), [], 8, 4, 1.5), ([], []))
        keyframes, ranges = partial_track(samples(0, 0.5, 0.9)+samples(4, 8, 0.4), [], 8, 4, 1.5)
        self.assertEqual(ranges, [[0, 3.875]])
        self.assertTrue(all(x == 0.4 for _, x in keyframes))

    def test_result_is_a_valid_timeline_framing(self):
        keyframes, ranges = partial_track(samples(1, 4, 0.3)+samples(7, 9, 0.6), [], 10, 4, 1.5)
        clip = dict(startSeconds=20, endSeconds=30)
        timeline.options(dict(clip, framing=dict(mode="track", keyframes=[list(k) for k in keyframes], fitRanges=ranges)))


def indexed(first, last, fps, centre=0.3):
    """Face samples at sample numbers first..last, timed as track_faces times them (number/rate)."""
    return [(i/fps, centre) for i in range(first, last+1)]


class CutSnapping(unittest.TestCase):
    """A change between the crop and the whole picture lands on a picture cut within two samples of it (RFM-022).
    Without a cut the change is half a sample past the last (or before the first) face sample, so a cut one sample
    from that face sample is half a sample from the change, and a cut two samples from it is one and a half."""
    rates = (4, 3, 5, 240/61, 2)

    def test_face_leaves_one_sample_before_a_cut(self):
        for fps in self.rates:
            with self.subTest(fps=fps):
                keyframes, ranges = partial_track(indexed(0, 15, fps), [16/fps], 40/fps, fps, 1.5)
                self.assertEqual(ranges, [[round(16/fps, 3), round(40/fps, 3)]])
                self.assertEqual({x for _, x in keyframes}, {0.3})
                self.assertLessEqual(keyframes[-1][0], 16/fps)
                crop_expression(keyframes)

    def test_face_appears_one_sample_after_a_cut(self):
        for fps in self.rates:
            with self.subTest(fps=fps):
                keyframes, ranges = partial_track(indexed(21, 39, fps), [20/fps], 40/fps, fps, 1.5)
                self.assertEqual(ranges, [[0, round(20/fps, 3)]])
                self.assertEqual({x for _, x in keyframes}, {0.3})
                crop_expression(keyframes)

    def test_face_appears_on_the_first_sample_of_a_shot(self):
        for fps in self.rates:
            with self.subTest(fps=fps):
                self.assertEqual(partial_track(indexed(20, 39, fps), [20/fps], 40/fps, fps, 1.5)[1],
                                 [[0, round(20/fps, 3)]])

    def test_cut_exactly_two_samples_away(self):
        # At 3, 5 and 240/61 samples a second this comparison was missed before RFM-022: 15/fps+2/fps is not 17/fps.
        for fps in self.rates:
            with self.subTest(fps=fps):
                self.assertEqual(partial_track(indexed(0, 15, fps), [17/fps], 40/fps, fps, 1.5)[1],
                                 [[round(17/fps, 3), round(40/fps, 3)]])
                self.assertEqual(partial_track(indexed(22, 39, fps), [20/fps], 40/fps, fps, 1.5)[1],
                                 [[0, round(20/fps, 3)]])

    def test_cut_three_samples_away_changes_nothing(self):
        for fps in self.rates:
            with self.subTest(fps=fps):
                leaving, arriving = indexed(0, 15, fps), indexed(23, 39, fps)
                self.assertEqual(partial_track(leaving, [18/fps], 40/fps, fps, 1.5),
                                 partial_track(leaving, [], 40/fps, fps, 1.5))
                self.assertEqual(partial_track(leaving, [18/fps], 40/fps, fps, 1.5)[1],
                                 [[round(15.5/fps, 3), round(40/fps, 3)]])
                self.assertEqual(partial_track(arriving, [20/fps], 40/fps, fps, 1.5),
                                 partial_track(arriving, [], 40/fps, fps, 1.5))
                self.assertEqual(partial_track(arriving, [20/fps], 40/fps, fps, 1.5)[1], [[0, round(22.5/fps, 3)]])

    def test_no_cuts_changes_nothing(self):
        # The values the code gave before RFM-022.
        self.assertEqual(partial_track(indexed(0, 15, 4), [], 10, 4, 1.5)[1], [[3.875, 10]])
        self.assertEqual(partial_track(indexed(21, 39, 4), [], 10, 4, 1.5)[1], [[0, 5.125]])
        self.assertEqual(partial_track(indexed(4, 15, 4)+indexed(28, 35, 4), [], 10, 4, 1.5)[1],
                         [[0, 0.875], [3.875, 6.875], [8.875, 10]])

    def test_of_two_cuts_near_one_change_the_nearest_is_used(self):
        for fps in self.rates:
            with self.subTest(fps=fps):
                self.assertEqual(partial_track(indexed(0, 15, fps), [16/fps, 17/fps], 40/fps, fps, 1.5)[1],
                                 [[round(16/fps, 3), round(40/fps, 3)]])
                self.assertEqual(partial_track(indexed(22, 39, fps), [20/fps, 21/fps], 40/fps, fps, 1.5)[1],
                                 [[0, round(21/fps, 3)]])

    def test_crop_extended_to_a_cut_holds_the_known_position(self):
        # First face until sample 15, cut at 17; second face from sample 30, cut at 28. Each crop is extended by up
        # to two samples and must show its own stretch's position there, not a pan towards the other.
        keyframes, ranges = partial_track(indexed(0, 15, 4, 0.2)+indexed(30, 47, 4, 0.8), [4.25, 7.0], 12, 4, 1.5)
        self.assertEqual(ranges, [[4.25, 7.0]])
        self.assertEqual([x for t, x in keyframes if t < 7.0], [0.2]*sum(t < 7.0 for t, _ in keyframes))
        self.assertEqual(dict(keyframes)[6.99], 0.2)
        self.assertEqual(dict(keyframes)[7.0], 0.8)
        self.assertEqual([x for t, x in keyframes if t >= 7.0], [0.8]*sum(t >= 7.0 for t, _ in keyframes))
        crop_expression(keyframes)

    def test_random_cases_keep_the_ranges_valid_and_far_cuts_change_nothing(self):
        on_a_cut = far = 0
        for seed in range(400):
            rng = random.Random(seed)
            fps = rng.choice((4, 4, 4, 2, 3, 5, 8, 1, 240/61, 240/170))
            step, count = 1/fps, rng.randint(8, 80)
            # Clip lengths are kept to the millisecond, as the ranges are.
            duration = round(count/fps-rng.choice((0, 0, rng.random()*step)), 3)
            found, present = [], rng.random() < 0.5
            for i in range(count):
                if rng.random() < 0.12:
                    present = not present
                if present and i/fps <= duration:
                    found.append((i/fps, round(rng.random(), 3)))
            on_grid = rng.random() < 0.7
            cuts = sorted({rng.randrange(1, count)/fps if on_grid else round(rng.uniform(step, duration-step), 3)
                           for _ in range(rng.choice((0, 1, 1, 2, 3, 5)))})
            max_gap = max(1.5, 2/fps)
            with self.subTest(seed=seed):
                keyframes, ranges = partial_track(found, cuts, duration, fps, max_gap)
                if not keyframes:
                    self.assertEqual(ranges, [])
                end = round(duration, 3)
                previous = 0
                for a, b in ranges:
                    self.assertTrue(previous <= a < b <= end, (ranges, end))
                    self.assertGreaterEqual(round(b-a, 3), 0.2)
                    previous = b
                if keyframes:
                    crop_expression(keyframes)
                    self.assertLessEqual(keyframes[-1][0], duration)
                    timeline.options(dict(startSeconds=0, endSeconds=duration, framing=dict(
                        mode="track", keyframes=[list(k) for k in keyframes], fitRanges=ranges)))
                # A change with a cut within two samples of it is on a cut. Checked for cuts on the sample grid, as
                # track_faces finds them. At under two samples a second a stretch can be two samples long, and the
                # cut it starts on is then within two samples of its end: only a cut on the far side counts there.
                if on_grid:
                    for a, b in ranges:
                        for at, outward in ((a, 1), (b, -1)):
                            if at in (0, end):
                                continue
                            near = [cut for cut in cuts if abs(cut-at) <= 2*step+1e-9
                                    and (fps >= 2 or (cut-at)*outward > 0)]
                            if near:
                                self.assertTrue(any(abs(cut-at) <= 0.0006 for cut in cuts), (at, cuts, ranges))
                                on_a_cut += 1
                # Cuts more than two samples from every change the clip has without them, and not inside a stretch,
                # leave the result exactly as it is without cuts.
                runs = []
                for at, _ in found:
                    if runs and at-runs[-1][1] <= max_gap:
                        runs[-1][1] = at
                    else:
                        runs.append([at, at])
                if cuts and all(not a-2.5*step-1e-6 <= cut <= b+2.5*step+1e-6 for cut in cuts for a, b in runs):
                    self.assertEqual((keyframes, ranges), partial_track(found, [], duration, fps, max_gap))
                    far += 1
        # The cases must exercise both properties.
        self.assertGreater(on_a_cut, 50)
        self.assertGreater(far, 20)


class AutomaticFraming(unittest.TestCase):
    clip = dict(startSeconds=0, endSeconds=8)

    def test_follow_one_face_keeps_partial_tracking(self):
        def track(source, meta, clip, *, two_subjects=None, gaps=None):
            self.assertIsNone(two_subjects)
            gaps.append([4, 8])
            return [(0, 0.3), (3.75, 0.3)], PARTIAL
        with patch.object(project, "track_faces", track):
            framing, warning, report = project.automatic_framing("s", {}, self.clip, "track")
        self.assertEqual(framing, dict(mode="track", keyframes=[(0, 0.3), (3.75, 0.3)], fitRanges=[[4, 8]]))
        self.assertEqual(warning, PARTIAL)

    def test_automatic_does_not_ask_for_partial_tracking(self):
        seen = {}
        def track(source, meta, clip, *, two_subjects=None, gaps=None):
            seen.update(gaps=gaps)
            return [], "Insufficient single-face coverage"
        with patch.object(project, "track_faces", track), \
             patch.object(project.group_framing, "frame", return_value=(None, None)):
            framing, warning, _ = project.automatic_framing("s", {}, self.clip, "auto")
        self.assertIsNone(seen["gaps"])
        self.assertEqual((framing, warning), (dict(mode="fit"), "Insufficient single-face coverage"))


class FramingNote(unittest.TestCase):
    def note(self, warnings):
        with tempfile.TemporaryDirectory() as folder:
            report = Path(folder)/"report.json"
            report.write_text(json.dumps(dict(warnings=warnings)), encoding="utf-8")
            return worker.framing_note(report)

    def test_missing_detector_is_named(self):
        self.assertIn("face detector is not set up", self.note(["Clip 1: YuNet face model unavailable"]))

    def test_no_face_and_partial_face_are_explained(self):
        self.assertIn("No single face", self.note(["Clip 1: Insufficient single-face coverage"]))
        self.assertIn("where there is one", self.note([f"Clip 1: {PARTIAL}"]))

    def test_other_warnings_and_missing_report_leave_no_note(self):
        self.assertEqual(self.note(["Clip 1 needs caption review"]), "")
        self.assertEqual(worker.framing_note(Path("does-not-exist")/"report.json"), "")


if __name__ == "__main__":
    unittest.main()
