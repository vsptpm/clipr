"""Follow one face where there is one, and say so when a layout could not be applied (RFM-016, RFM-017)."""
import json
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
