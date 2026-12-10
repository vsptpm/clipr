"""Local audio and visual evidence (EVD-027 phases 4 and 5): features, events, survey planning and verification logic.
No model is run: the vision model is a fake, and YAMNet is exercised only when its approved files are installed."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy

from engine import audio_events, evidence, visual_events


class AudioFeatureTests(unittest.TestCase):
    def test_mel_matrix_and_patch_framing_follow_upstream(self):
        weights = audio_events.mel_matrix()
        self.assertEqual(weights.shape, (257, 64))
        self.assertTrue((weights[0] == 0).all())                 # the DC bin is zeroed
        self.assertTrue((weights.sum(axis=0) > 0).all())          # every band receives energy
        batch, starts = audio_events.patches(numpy.zeros(3*16000))
        self.assertEqual(batch.shape, (6, 96, 64))
        self.assertEqual(starts[:3], [0.0, 0.48, 0.96])
        short, _ = audio_events.patches(numpy.zeros(100))
        self.assertEqual(short.shape[0], 1)                       # padded to one whole patch

    def test_events_merge_consecutive_patches_and_keep_raw_scores(self):
        names = ["Speech", "Boiling"]
        scores = numpy.array([[0.9, 0.0], [0.1, 0.3], [0.1, 0.5], [0.1, 0.0], [0.1, 0.0], [0.1, 0.2]])
        starts = [round(i*0.48, 2) for i in range(6)]
        found = audio_events.events(scores, starts, names, {"Boiling": 0.2})
        self.assertEqual([(e["start"], e["patches"], e["peak"]) for e in found], [(0.48, 2, 0.5), (2.4, 1, 0.2)])

    def test_unapproved_files_are_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            model, classes = Path(folder)/"m.onnx", Path(folder)/"c.csv"
            model.write_bytes(b"x")
            classes.write_text("index,mid,display_name\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "not the approved"):
                audio_events.verify(dict(model=model, classes=classes))
            with self.assertRaisesRegex(ValueError, "not installed"):
                audio_events.verify(dict(model=Path(folder)/"missing.onnx", classes=classes))

    @unittest.skipUnless(audio_events.settings()["model"].is_file(), "approved YAMNet files not installed")
    def test_installed_model_hears_silence_and_a_tone(self):
        rules = audio_events.verify()
        names = audio_events.class_names(rules["classes"])
        model = audio_events.session(rules)
        silence = audio_events.score(model, audio_events.patches(numpy.zeros(32000))[0]).mean(0)
        self.assertEqual(names[int(silence.argmax())], "Silence")
        tone = audio_events.score(model, audio_events.patches(0.5*numpy.sin(2*numpy.pi*1000*numpy.arange(32000)/16000))[0]).mean(0)
        self.assertIn(names[int(tone.argmax())], ("Beep, bleep", "Sine wave"))


class VisualLogicTests(unittest.TestCase):
    def test_the_survey_plan_covers_the_source_within_its_budget(self):
        for duration in (95.0, 958.0, 3600.0):
            windows = visual_events.plan(duration, max_calls=240)
            self.assertLessEqual(len(windows), 240 if duration/240 >= 4 else int(duration/4)+1)
            self.assertEqual(windows[0]["start"], 0.0)
            self.assertAlmostEqual(windows[-1]["end"], duration, places=2)
            for a, b in zip(windows, windows[1:]):
                self.assertEqual(a["end"], b["start"])
            self.assertTrue(all(w["start"] < t < w["end"] for w in windows for t in w["frames"]))

    def test_nomination_prefers_events_and_real_changes(self):
        records = [dict(start=s, end=s+4, answer=dict(a, objects=["table"], activity="talking")) for s, a in [
            (0, dict(event="", change="notable", interest="high")), (4, dict(event="cat jumps", change="notable", interest="low")),
            (8, dict(event="talking", change="none", interest="medium")), (12, dict(event="cake cut", change="minor", interest="high"))]]
        self.assertEqual([r["start"] for r in visual_events.nominate(records, limit=2)], [4, 12])

    def test_saturated_answers_still_give_nominations_across_the_whole_source(self):
        # EVD-031: every window "high interest, no change" with an event used to yield only the earliest windows.
        records = [dict(start=4.0*n, end=4.0*n+4, answer=dict(event="people talking", change="none", interest="high",
                                                                objects=["man", "woman"], activity="talking")) for n in range(240)]
        records[200]["answer"].update(objects=["pot", "stove", "milk"], activity="cooking")    # a concrete change late on
        picked = visual_events.nominate(records, limit=12)
        starts = [r["start"] for r in picked]
        self.assertEqual(len(picked), 12)
        self.assertTrue(all(any(a <= s < a+80 for s in starts) for a in range(0, 960, 80)), starts)
        self.assertIn(800.0, starts)
        self.assertFalse(visual_events.informative(records, "interest"))

    def test_no_event_and_no_change_means_no_nomination(self):
        records = [dict(start=4.0*n, end=4.0*n+4, answer=dict(event="", change="none", interest="high", objects=["wall"], activity="still"))
                   for n in range(20)]
        self.assertEqual(visual_events.nominate(records), [])

    def test_a_change_is_confirmed_only_from_consistent_before_then_after_frames(self):
        record = dict(start=100.0, end=104.0, frames=[100.5, 101.5, 102.5, 103.5],
                      answer=dict(event="milk spills", stateQuestion="Is milk spilling?", oppositeQuestion="Is the milk calm?"))
        answers = {}

        def fake_ask(system, question, schema, images):
            t = answers["t"]
            after = t >= 102.0
            yes = after if question == "Is milk spilling?" else not after
            return dict(answer="yes" if yes else "no"), dict(seconds=0.1)

        def fake_frame(source, seconds, width=448, ffmpeg="ffmpeg"):
            answers["t"] = seconds
            return numpy.zeros((10, 10, 3), numpy.uint8)
        with patch.object(visual_events, "frame_at", side_effect=fake_frame):
            check = visual_events.verify("x.mp4", record, fake_ask, frames=4, margin=0.0)
        self.assertTrue(check["confirmed"])
        self.assertEqual(check["eventSeconds"], 102.5)
        self.assertEqual(check["lastBeforeSeconds"], 101.5)

        def always_yes(system, question, schema, images):
            return dict(answer="yes"), {}
        with patch.object(visual_events, "frame_at", side_effect=fake_frame):
            self.assertFalse(visual_events.verify("x.mp4", record, always_yes, frames=4, margin=0.0)["confirmed"])

    def test_a_confirmed_change_becomes_a_candidate_with_no_transcript_row(self):
        record = dict(start=100.0, end=104.0, frames=[100.5, 101.5, 102.5, 103.5],
                      answer=dict(event="milk boils over", activity="cooking", change="notable", interest="high", stateQuestion="q", oppositeQuestion="o"))
        check = dict(confirmed=True, eventSeconds=102.5, lastBeforeSeconds=101.5)
        items, candidates = visual_events.to_evidence([record], [(record, check)], "qwen3.5:2b-q4_K_M", 600.0)
        self.assertEqual(len(candidates), 1)
        clip = candidates[0]["clip"]
        self.assertIsNone(clip["transcriptRows"])
        self.assertGreaterEqual(clip["endSeconds"]-clip["startSeconds"], 15)
        self.assertEqual(evidence.validate(candidates[0], items, 600.0), [])
        self.assertTrue(all(not e["reviewed"] for e in items))


if __name__ == "__main__":
    unittest.main()
