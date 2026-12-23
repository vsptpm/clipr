"""EVD-033: a stopped vision survey resumes and asks only the windows it has no answer for.
The model caller and the frame decoder are fakes: no model runs and no media is read."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import visual_benchmark  # noqa: E402
from engine import visual_events  # noqa: E402

MODEL, DIGEST = "fake-vision:1", "sha256:fake"


class Stop(Exception):
    pass


class Caller:
    def __init__(self, stop_after=None, fail_at=()):
        self.asked, self.stop_after, self.fail_at = [], stop_after, set(fail_at)

    def __call__(self, system, user, schema, images):
        if self.stop_after is not None and len(self.asked) >= self.stop_after:
            raise Stop()
        self.asked.append(user)
        if len(self.asked) in self.fail_at:
            return {}, dict(error="model failed")
        return dict(event=f"event for {user}", change="minor", interest="low"), dict(seconds=0.1, promptTokens=10, outputTokens=5)


def fake_frame(source, seconds, width=448, ffmpeg="ffmpeg"):
    return numpy.zeros((10, 10, 3), numpy.uint8)


class VisualResumeTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = Path(self.folder.name)/"answers.json"
        self.windows = visual_events.plan(120.0, max_calls=12)
        frames = patch.object(visual_events, "frame_at", side_effect=fake_frame)
        self.decoded = frames.start()
        self.addCleanup(frames.stop)

    def run_survey(self, ask):
        answered = visual_benchmark.load_answers(self.path, MODEL, DIGEST)
        return visual_events.survey("x.mp4", self.windows, ask, answered=answered,
                                    saved=lambda done: visual_benchmark.save_answers(self.path, MODEL, DIGEST, 120.0, len(self.windows), done))

    def test_default_survey_is_unchanged(self):
        ask = Caller()
        records = visual_events.survey("x.mp4", self.windows, ask)
        self.assertEqual(len(ask.asked), len(self.windows))
        self.assertEqual([sorted(record) for record in records], [["answer", "end", "frames", "start", "usage"]]*len(self.windows))
        self.assertFalse(any("reused" in record["usage"] for record in records))
        self.assertFalse(self.path.exists())

    def test_a_stopped_survey_resumes_and_asks_only_unanswered_windows(self):
        total = len(self.windows)
        self.assertGreater(total, 6)
        uninterrupted = visual_events.survey("x.mp4", self.windows, Caller())
        first = Caller(stop_after=5)
        with self.assertRaises(Stop):
            self.run_survey(first)
        saved = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual((len(saved["survey"]), saved["windows"], saved["complete"], saved["model"]), (5, total, False, MODEL))
        self.assertFalse(self.path.with_name("answers.json.partial").exists())
        decoded = self.decoded.call_count
        second = Caller()
        records = self.run_survey(second)
        self.assertEqual(len(second.asked), total-5)
        self.assertEqual(second.asked, [f"Frames 1-4 at {', '.join(visual_events.clock(t) for t in w['frames'])}." for w in self.windows[5:]])
        self.assertEqual(self.decoded.call_count-decoded, 4*(total-5))          # answered windows are not decoded either
        self.assertEqual([(r["start"], r["end"], r["frames"], r["answer"]) for r in records],
                         [(r["start"], r["end"], r["frames"], r["answer"]) for r in uninterrupted])
        self.assertEqual([bool(r["usage"].get("reused")) for r in records], [True]*5+[False]*(total-5))
        saved = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual((len(saved["survey"]), saved["complete"]), (total, True))
        third = Caller()
        self.assertEqual(len(self.run_survey(third)), total)
        self.assertEqual(third.asked, [])

    def test_failed_windows_are_asked_again_and_a_stopped_report_can_be_resumed(self):
        records = visual_events.survey("x.mp4", self.windows, Caller(fail_at={2, 4}))
        # The report a stopped run wrote: every window, with empty answers where the model had failed.
        report = dict(model=MODEL, digest=DIGEST, windows=len(self.windows), calls=len(records),
                      survey=[{k: r[k] for k in ("start", "end", "frames", "answer")} for r in records])
        self.path.write_text(json.dumps(report), encoding="utf-8")
        again = Caller()
        resumed = self.run_survey(again)
        self.assertEqual(len(again.asked), 2)
        self.assertTrue(all(record["answer"] for record in resumed))
        self.assertEqual([record["usage"].get("reused", False) for record in resumed][:5], [True, False, True, False, True])

    def test_answers_from_another_model_or_plan_are_not_reused(self):
        with self.assertRaises(Stop):
            self.run_survey(Caller(stop_after=3))
        with self.assertRaisesRegex(ValueError, "another model"):
            visual_benchmark.load_answers(self.path, "other-model", DIGEST)
        with self.assertRaisesRegex(ValueError, "another model"):
            visual_benchmark.load_answers(self.path, MODEL, "sha256:changed")
        # A different plan has different windows: nothing matches, so everything is asked.
        other = visual_events.plan(120.0, max_calls=7)
        ask = Caller()
        visual_events.survey("x.mp4", other, ask, answered=visual_benchmark.load_answers(self.path, MODEL, DIGEST))
        self.assertEqual(len(ask.asked), len(other)-sum(visual_events.window_key(w) in {visual_events.window_key(v) for v in self.windows[:3]} for w in other))
        self.assertEqual(visual_benchmark.load_answers(Path(self.folder.name)/"absent.json", MODEL, DIGEST), {})


if __name__ == "__main__":
    unittest.main()
