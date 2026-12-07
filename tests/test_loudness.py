"""Two-pass loudness normalisation (AUD-004): the exported file is measured, not the filter's settings."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import media


def source(folder, name, sound):
    path = Path(folder)/name
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=30", "-f", "lavfi", "-i", sound, "-t", "8",
                    "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", "-b:a", "160k", str(path)], check=True)
    return path


class LoudnessTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)
        env = patch.dict(os.environ, {"CLIPR_STATE_DIR": str(self.folder/"state")})
        env.start()
        self.addCleanup(env.stop)
        (self.folder/"state").mkdir()

    def export(self, path, clip, name):
        work = self.folder/("work-"+name)
        work.mkdir()
        output = self.folder/(name+".mp4")
        return output, media.render(path, media.probe(path), clip, output, work)

    def test_quiet_and_loud_sound_both_reach_the_gate_and_the_original_mode_changes_nothing(self):
        for name, sound in (("quiet", "anoisesrc=r=48000:seed=7:color=pink:amplitude=0.08"), ("loud", "anoisesrc=r=48000:seed=7:color=pink:amplitude=0.9,volume=9dB,alimiter=limit=0.95:level=false")):
            path = source(self.folder, name+"-source.mp4", sound)
            clip = dict(title=name, startSeconds=1.0, endSeconds=7.0, framing={"mode": "fit"}, output={"width": 720, "height": 1280})
            plain, details = self.export(path, clip, name+"-original")
            self.assertNotIn("loudness", details)
            before = media.rendered_loudness(plain)
            self.assertGreater(abs(before["integratedLufs"]-media.LOUDNESS), 3)
            levelled, details = self.export(path, dict(clip, normaliseAudio=True), name+"-normalised")
            report = details["loudness"]
            self.assertEqual(report["mode"], "two-pass")
            after = media.rendered_loudness(levelled)
            self.assertLessEqual(abs(after["integratedLufs"]-media.LOUDNESS), media.LOUDNESS_TOLERANCE, (name, after))
            self.assertLessEqual(after["truePeakDbfs"], media.PEAK_GATE, (name, after))
            self.assertTrue(report["withinGate"])
            self.assertEqual(report["integratedLufs"], after["integratedLufs"])
            streams = media.rendered_streams(levelled)
            self.assertLess(streams["avStartOffsetSeconds"], 0.045)
            self.assertLess(streams["avDurationDifferenceSeconds"], 0.045)

    def test_silence_is_left_alone_and_said_so(self):
        path = source(self.folder, "silent-source.mp4", "anullsrc=r=48000:cl=stereo")
        self.assertIsNone(media.loudness_pass(path, 1.0, 6.0))
        self.assertEqual(media.loudness_filter(None), "")
        output, details = self.export(path, dict(title="s", startSeconds=1.0, endSeconds=7.0, framing={"mode": "fit"}, output={"width": 720, "height": 1280}, normaliseAudio=True), "silent")
        self.assertEqual(details["loudness"]["mode"], "left alone: silent")
        self.assertNotIn("withinGate", details["loudness"])
        self.assertTrue(output.is_file())

    def test_a_story_levels_each_normalised_segment_and_reports_the_whole(self):
        path = source(self.folder, "jump-source.mp4", "anoisesrc=r=48000:seed=7:color=pink:amplitude=0.5,volume='if(lt(t,4),0.05,1)':eval=frame")
        part = lambda number, start, end: dict(id=f"s{number}", sourceVideoId="x", startSeconds=start, endSeconds=end, framing={"mode": "fit"}, normaliseAudio=True)
        output, details = self.export(path, dict(title="story", output={"width": 720, "height": 1280}, segments=[part(1, 0.5, 3.5), part(2, 4.5, 7.5)]), "story")
        report = details["loudness"]
        self.assertEqual([item["mode"] for item in report["segments"]], ["two-pass", "two-pass"])
        self.assertLessEqual(abs(report["integratedLufs"]-media.LOUDNESS), media.LOUDNESS_TOLERANCE, report)
        self.assertLessEqual(report["truePeakDbfs"], media.PEAK_GATE, report)

    def test_the_second_pass_is_told_what_the_first_measured(self):
        text = media.loudness_filter(dict(input_i=-22.61, input_tp=-6.77, input_lra=14.2, input_thresh=-32.43, target_offset=-1.18))
        for part in ("I=-16.0", "TP=-2.0", "LRA=15", "measured_I=-22.61", "measured_TP=-6.77", "measured_LRA=14.2", "measured_thresh=-32.43", "offset=-1.18", "linear=true", "alimiter=limit=0.7079", "latency=true"):
            self.assertIn(part, text)

    def test_encoded_audio_correction_preserves_the_picture_and_obeys_opt_out(self):
        path = source(self.folder,"under-gate.mp4","sine=frequency=1000:r=48000,volume=3dB")
        before = media.rendered_loudness(path)
        self.assertLess(before["integratedLufs"],-17.0)
        self.assertTrue(-19.0 < before["integratedLufs"])
        picture = media.rendered_streams(path)
        original = path.read_bytes()
        skipped = media.verify_audio_gate(path,30,allow_correction=False)
        self.assertEqual(skipped["correction"]["status"],"skipped")
        self.assertEqual(path.read_bytes(),original)
        after = media.verify_audio_gate(path,30)
        self.assertEqual(after["correction"]["status"],"accepted")
        self.assertTrue(after["withinGate"])
        streams = media.rendered_streams(path)
        self.assertEqual(streams["frameCount"],picture["frameCount"])
        self.assertEqual(streams["videoDurationSeconds"],picture["videoDurationSeconds"])
        self.assertLess(streams["avStartOffsetSeconds"],1/30)


if __name__ == "__main__":
    unittest.main()
