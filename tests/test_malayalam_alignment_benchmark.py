import unittest

from malayalam_alignment_benchmark import evaluate


class OfflineBenchmarkTests(unittest.TestCase):
    def test_recognition_and_estimated_timestamps_do_not_pass_as_alignment(self):
        origin = dict(sourceSha256="test", startSeconds=10, endSeconds=20)
        ref = dict(**origin, independentOfModel=True, annotator="fixture",
                   words=[dict(text="\u0d7b", start=11, end=11.4), dict(text="hello", start=12, end=12.4)])
        run = dict(**origin, backend="fixture", stages={"alignment": {"seconds": 5, "peakRssMiB": 100}}, words=[
            dict(text="\u0d28\u0d4d\u200d", start=11.1, end=11.4, timing="audio-aligned"),
            dict(text="hello", start=12, end=12.4, timing="wildcard"),
        ])
        scored = evaluate(ref, run)
        self.assertEqual(scored["words"]["errors"], 0)
        self.assertEqual(scored["timing"]["start"]["medianSeconds"], 0.1)
        self.assertEqual(scored["alignedReferenceShare"], 0.5)
        self.assertEqual(scored["stages"]["alignment"]["rtf"], 0.5)
        run["words"][0]["end"] = 21
        with self.assertRaisesRegex(ValueError, "outside"):
            evaluate(ref, run)
