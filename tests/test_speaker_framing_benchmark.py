import unittest

from speaker_framing_benchmark import evaluate


class SpeakerBenchmarkTests(unittest.TestCase):
    def test_geometry_attribution_handoff_and_offscreen_are_counted_separately(self):
        clip = dict(excerptStart=10, excerptEnd=12, shotCuts=[], turns=[
            dict(start=10, end=11, speaker="a"), dict(start=11, end=11.5, speaker="b"),
            dict(start=11.5, end=12, speaker="offscreen")], faces=[
            dict(seconds=t, speaker=s, xywh=(x, .2, .05, .1))
            for t in (10, 10.5, 11, 11.5) for s, x in (("a", .22), ("b", .73))])
        report = evaluate(clip, dict(width=1920, height=1080), {"center": ([], {}),
                          "speaker": ([(0, .25), (.999, .25), (1, .75)], {})}, [
            dict(start=0, end=2, held=[0, 0, 1, 1])])
        self.assertEqual(report["correct"], 3)
        self.assertEqual(report["offscreenHeld"], 1)
        self.assertEqual(report["layouts"]["center"]["contained"], 0)
        self.assertEqual(report["layouts"]["speaker"]["contained"], 3)
        self.assertEqual(report["layouts"]["speaker"]["handoffSeconds"], [0])
