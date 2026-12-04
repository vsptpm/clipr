import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests import temporal_grounding_prototype as proto

VIDEO = "GvVR1SV95UU"


def row(start, end, kind="action", description="A hiker walks."):
    return dict(startSeconds=start, endSeconds=end, kind=kind, modality="picture",
                description=description, timing="approximate")


class Windows(unittest.TestCase):
    def test_windows_cover_the_source_and_repeat_exactly(self):
        first = proto.windows(115.897, 45, 5)
        self.assertEqual(first, [(0.0, 45.0), (40.0, 85.0), (80.0, 115.897)])
        self.assertEqual(first, proto.windows(115.897, 45, 5))
        for (_, end), (start, _) in zip(first, first[1:]):
            self.assertEqual(end-start, 5)

    def test_bad_window_settings_are_rejected(self):
        for arguments in ((100, 30, 30), (0, 30, 5), (100, 30, -1)):
            with self.assertRaises(ValueError):
                proto.windows(*arguments)

    def test_mapping_keeps_fractions(self):
        self.assertEqual(proto.to_source((80.0, 115.897), 22.533), 102.533)
        self.assertEqual(proto.to_source((40.0, 85.0), 0.1), 40.1)
        self.assertEqual(proto.to_source((80.0, 115.897), 35.897), 115.897)

    def test_time_outside_its_window_is_rejected(self):
        for local in (-0.001, 35.898, 144):
            with self.assertRaises(ValueError):
                proto.to_source((80.0, 115.897), local)

    def test_mapped_rows_pass_the_existing_contract(self):
        window = (80.0, 115.897)
        kept, diagnostics, failures = proto.map_window(
            [row(22.5, 35.8, "reveal", "A rock arch."), row(30, 64, "action")], window, VIDEO, 115.897)
        self.assertEqual([(item["startSeconds"], item["endSeconds"]) for item in kept], [(102.5, 115.8)])
        self.assertEqual(failures, [2])
        self.assertEqual(diagnostics["rejectedRows"], 0)

    def test_absolute_time_sent_for_a_relative_window_is_not_shifted_silently(self):
        # 104 s is a valid absolute time but lies outside a 35.897 s window.
        kept, _, failures = proto.map_window([row(104, 114, "reveal")], (80.0, 115.897), VIDEO, 115.897)
        self.assertEqual((kept, failures), ([], [1]))


class Merge(unittest.TestCase):
    def setUp(self):
        self.windows = proto.windows(115.897, 45, 5)

    def mapped(self, index, *rows, revision=None):
        return proto.map_window(list(rows), self.windows[index], VIDEO, 115.897, revision)[0]

    def test_event_crossing_a_window_edge_becomes_one_row(self):
        rows = self.mapped(0, row(38, 45, "action")) + self.mapped(1, row(0, 9, "action"))
        merged = proto.merge(rows, self.windows)
        self.assertEqual([(item["startSeconds"], item["endSeconds"]) for item in merged], [(38.0, 49.0)])
        self.assertEqual(len(merged[0]["mergedFrom"]), 2)

    def test_repeat_inside_an_overlap_is_dropped(self):
        rows = self.mapped(0, row(41, 44.5, "reveal")) + self.mapped(1, row(1.2, 4.4, "reveal"))
        merged = proto.merge(rows, self.windows)
        self.assertEqual([(item["startSeconds"], item["endSeconds"]) for item in merged], [(41.0, 44.5)])

    def test_different_kinds_and_distant_rows_stay_apart(self):
        rows = self.mapped(0, row(10, 20, "action"), row(41, 44, "reveal")) + self.mapped(1, row(2, 4, "action"))
        self.assertEqual(len(proto.merge(rows, self.windows)), 3)

    def test_rows_from_another_revision_are_refused(self):
        rows = self.mapped(0, row(10, 20)) + self.mapped(1, row(2, 4), revision="etag-2")
        with self.assertRaises(ValueError):
            proto.merge(rows, self.windows)


class Clock(unittest.TestCase):
    def test_clock_strings_parse_exactly(self):
        cases = {"1:44": 104.0, "01:55.897": 115.897, "0:07": 7.0, "12:03": 723.0, "1:02:03.5": 3723.5}
        for text, seconds in cases.items():
            self.assertEqual(proto.parse_clock(text), seconds)

    def test_ambiguous_or_malformed_clock_strings_are_rejected(self):
        for text in ("144", "1:60", "1:4", "1:44s", "", "1.44", ":44", "1:75:00", None, 104):
            with self.assertRaises(ValueError):
                proto.parse_clock(text)

    def test_saved_live_values_are_labelled_without_being_changed(self):
        travel, food = 115.897, 177.969
        # The three out-of-source reveal rows and the in-range food candidate.
        self.assertEqual(proto.clock_reading(143.5), 103.5)
        self.assertEqual(proto.clock_reading(155.897), 115.897)
        for value in (140.0, 143.5, 144, 155, 155.897):
            self.assertEqual(proto.clock_diagnosis(value, travel), "outside-source-clock-digits-fit")
        for value in (103.0, 136.0):
            self.assertEqual(proto.clock_diagnosis(value, food), "ambiguous-clock-digits")
        for value in (0, 15, 20, 45, 55.0, 80.0):
            self.assertEqual(proto.clock_diagnosis(value, travel), "plain-seconds")
        self.assertEqual(proto.clock_diagnosis(196.0, food), "outside-source")
        self.assertIsNone(proto.clock_reading(366))

    def test_two_fields_expose_copied_clock_digits(self):
        self.assertEqual(proto.cross_check(104, "1:44"), "agree")
        self.assertEqual(proto.cross_check(144, "1:44"), "clock-digits-copied")
        self.assertEqual(proto.cross_check(144, "2:24"), "agree")
        self.assertEqual(proto.cross_check(90, "1:44"), "disagree")
        self.assertEqual(proto.cross_check(104, "144"), "invalid-clock")


class Frames(unittest.TestCase):
    def test_frame_labels_match_decoded_content(self):
        try:
            import cv2
        except ImportError:
            self.skipTest("OpenCV is not installed")
        if not shutil.which("ffmpeg"):
            self.skipTest("FFmpeg is not installed")
        with tempfile.TemporaryDirectory() as folder:
            video = Path(folder)/"ramp.mp4"
            # Luma rises by 20 per second, so each frame carries its own time.
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=black:s=160x90:r=10:d=8",
                            "-vf", "geq=lum='40+20*floor(T)':cb=128:cr=128", "-pix_fmt", "yuv420p",
                            "-c:v", "libx264", "-g", "50", str(video)], check=True)
            tiles = proto.labelled_tiles(video, [0.5, 2.5, 5.5, 7.5])
        self.assertEqual([tile["decoded"] for tile in tiles], [0.5, 2.5, 5.5, 7.5])
        for tile in tiles:
            grey = cv2.cvtColor(tile["image"][40:, :], cv2.COLOR_BGR2GRAY).mean()
            limited = grey*219/255+16
            self.assertAlmostEqual((limited-40)/20, int(tile["decoded"]), delta=0.3)


if __name__ == "__main__":
    unittest.main()
