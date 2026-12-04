import argparse
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from itertools import count
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from engine import clock_timestamps, temporal_evidence, youtube
from engine.observation_replay import capture, replay
from engine.routing import Router
from test_youtube import example


def row(start, end, start_clock, end_clock, kind="reveal"):
    return dict(startSeconds=start, endSeconds=end, startClock=start_clock, endClock=end_clock, kind=kind,
                modality="picture", description="A rock arch fills the frame", timing="approximate")


class DualClockTests(unittest.TestCase):
    def test_comparison_keeps_received_values_and_names_each_outcome(self):
        report = clock_timestamps.compare(row(144, 155, "1:44", "1:55"), 115.897)
        self.assertEqual(report["startSeconds"], dict(seconds=144, clock="1:44", status="clock-digits-copied",
                                                      clockSeconds=104.0, clockInsideSource=True, secondsInsideSource=False))
        self.assertFalse(report["agree"])
        self.assertTrue(clock_timestamps.compare(row(104, 114.5, "1:44", "01:54.500"), 115.897)["agree"])
        self.assertEqual(clock_timestamps.compare(row(144, 155, "2:24", "2:35"), 115.897)["startSeconds"]["clockInsideSource"], False)
        odd = clock_timestamps.compare(row(90, "x", "one forty", None), 115.897)
        self.assertEqual((odd["startSeconds"]["status"], odd["startSeconds"]["clock"]), ("invalid-clock", None))
        self.assertEqual(odd["endSeconds"]["status"], "invalid-clock")
        self.assertEqual(clock_timestamps.cross_check(float("nan"), "1:00"), "invalid-number")
        self.assertEqual(clock_timestamps.cross_check(70, "1:44"), "disagree")

    def test_disputed_rows_are_rejected_and_never_repaired(self):
        rows = [row(104, 114, "1:44", "1:54"), row(144, 155, "1:44", "1:55"), row(20, 45, "0:20", "0:50", "action"),
                row(0, 15, "0:00", "15", "hook"), {key: value for key, value in row(50, 60, "0:50", "1:00").items() if key != "endClock"}]
        kept, diagnostics = temporal_evidence.collect(rows, "fixture", 115.897, provider=True, clock=True)
        self.assertEqual([(item["startSeconds"], item["endSeconds"]) for item in kept], [(104, 114)])
        self.assertNotIn("startClock", kept[0])
        self.assertEqual(diagnostics["counts"], {"clock-digits-copied": 2, "outside-source": 2, "clock-disagree": 1,
                                                 "invalid-clock": 1, "missing-field": 1})
        # Without the option the clock fields remain unexpected, as before.
        _, plain = temporal_evidence.collect(rows[:1], "fixture", 115.897, provider=True)
        self.assertEqual(plain["counts"], {"unexpected-field": 2})

    def test_replay_reproduces_clock_diagnostics_without_descriptions(self):
        rows = [row(104, 114, "1:44", "1:54"), row(144, 155, "1:44", "1:55"), row(1, 2, "secret words", "0:02")]
        config = dict(promptDigest="p", schemaDigest="s", videoInputDigest="v")
        document, envelope = capture(json.dumps({"timedObservations": rows}), config, "fixture", 115.897, None,
                                     ((0, 115.897),), clock=True)
        self.assertNotIn("secret words", json.dumps(envelope))
        self.assertNotIn("rock arch", json.dumps(envelope))
        self.assertEqual(envelope["payload"]["rows"][1]["startClock"], "1:44")
        _, live = temporal_evidence.collect(document["timedObservations"], "fixture", 115.897, provider=True,
                                            bounds=((0, 115.897),), clock=True)
        offline = replay(json.loads(json.dumps(envelope)))
        self.assertEqual(offline["counts"], live["counts"])
        self.assertEqual([item["id"] for item in offline["issues"]], [item["id"] for item in live["issues"]])
        self.assertEqual(offline["kept"], 1)

    def test_mocked_request_is_opt_in_and_withholds_disputed_candidates(self):
        ticks = count(1_800_000_000, 30)
        with (
            tempfile.TemporaryDirectory() as temp,
            patch.dict(os.environ, {"CLIPR_STATE_DIR": temp, "GEMINI_API_KEY": "", "CLIPR_YOUTUBE_TOKEN": "",
                                    "CLIPR_GEMINI_DAILY_REQUESTS": "10"}),
            patch("engine.routing.time", SimpleNamespace(time=lambda: next(ticks))),
            patch("engine.youtube.client") as client,
            redirect_stdout(StringIO()),
        ):
            router = Router()
            router.catalogue([SimpleNamespace(name="models/test", display_name="Gemini 3.1 Flash Lite", supported_actions=[])])
            router.db.close()
            provider = client.return_value.__enter__.return_value.interactions.create
            good = dict(example(20, 37), startClock="0:20", endClock="0:37")
            disputed = dict(example(103, 115), startClock="1:03", endClock="1:15")
            provider.return_value = SimpleNamespace(status="completed", steps=[], usage=None, output_text=json.dumps(dict(
                clips=[good, disputed], timedObservations=[row(104, 114, "1:44", "1:54"), row(144, 155, "1:44", "1:55")])))
            parser = argparse.ArgumentParser()
            youtube.arguments(parser)
            output = Path(temp)/"report.json"
            shared = ["https://youtu.be/GvVR1SV95UU", "--duration", "115.897", "--mode", "low", "--output-mode", "auto",
                      "--temporal-evidence", "--confirm-analysis", "--output", str(output)]
            self.assertEqual(youtube.execute(parser.parse_args(shared)), 0)
            plain = json.loads(output.read_text(encoding="utf-8"))
            self.assertNotIn("clockComparison", plain["attempts"][0])
            self.assertNotIn("startClock", json.dumps(provider.call_args.kwargs["response_format"]))
            self.assertEqual(youtube.execute(parser.parse_args([*shared, "--dual-clock-timestamps"])), 0)
            report = json.loads(output.read_text(encoding="utf-8"))
            sent = provider.call_args.kwargs
            self.assertEqual(provider.call_count, 2)
            self.assertNotEqual(report["cacheIdentity"], plain["cacheIdentity"])
            for name in ("clips", "timedObservations"):
                item = sent["response_format"]["schema"]["properties"][name]["items"]
                self.assertIn("startClock", item["required"])
                self.assertEqual(item["properties"]["endClock"], {"type": "string"})
            self.assertIn("startClock and endClock", sent["input"][0]["text"])
            attempt = report["attempts"][0]
            self.assertEqual(attempt["requestConfig"]["visualEvidencePrompt"], temporal_evidence.VERSION+"+dual-clock-v1")
            comparison = attempt["clockComparison"]
            self.assertEqual([item["agree"] for item in comparison["observations"]], [True, False])
            self.assertEqual([item["agree"] for item in comparison["clips"]], [True, False])
            self.assertEqual(comparison["withheldClips"], 1)
            self.assertEqual(comparison["clips"][1]["startSeconds"]["status"], "clock-digits-copied")
            self.assertEqual([(clip["startSeconds"], clip["endSeconds"]) for clip in report["clips"]], [(20, 37)])
            self.assertEqual([item["startSeconds"] for item in report["timedObservations"]], [104])
            self.assertEqual(replay(attempt["observationReplay"])["counts"], attempt["timedObservationDiagnostics"]["counts"])
            self.assertEqual(youtube.execute(parser.parse_args([*shared, "--dual-clock-timestamps"])), 0)
            self.assertTrue(json.loads(output.read_text(encoding="utf-8"))["cacheHit"])
            self.assertEqual(provider.call_count, 2)


if __name__ == "__main__":
    unittest.main()
