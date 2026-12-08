import json
import os
import struct
import subprocess
import tempfile
import unittest
from argparse import ArgumentParser
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from engine import evidence_plans, youtube
from engine.director import EditingDirector, cached_evidence
from engine.gemini_diagnostics import provider_error, transient
from engine.media import probe, render, rendered_streams
from engine.routing import Router
from test_story import fixture, scene

SOURCE = "rYsuUmx6sQ0"
ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT/"examples"/"stabilisation-manhattan-evidence.json"


class StabilisationTests(unittest.TestCase):
    def test_compact_plan_binds_to_reviewed_source_ranges(self):
        report = json.loads(EVIDENCE.read_text(encoding="utf-8"))
        pool = cached_evidence(report,SOURCE,322.28,report["sourceVersion"])
        self.assertEqual(pool,cached_evidence(report,SOURCE,322.28,report["sourceVersion"]))
        director = EditingDirector("story","cinematic",10,"travel")
        args = SimpleNamespace(duration=322.28,min_duration=8,max_duration=12)
        opening,closing = pool[0],pool[2]
        payload = dict(type="story",title="Two views",objective="Show progression",rationale="Wide reveal",
                       cuts=[dict(evidenceId=opening["id"],role="Opening",start=14),
                             dict(evidenceId=closing["id"],role="Closing")])
        compiled = evidence_plans.compile_plan(payload,args,director,SOURCE,pool)["stories"][0]
        self.assertEqual(compiled["intendedDurationSeconds"],9)
        self.assertEqual(compiled["segments"][0]["evidence"],opening["evidence"])
        self.assertFalse(compiled["segments"][0]["captionsEnabled"])
        highlight = evidence_plans.compile_plan(dict(payload,type="highlight",cuts=payload["cuts"][:1]),
            SimpleNamespace(duration=322.28,min_duration=1,max_duration=12),
            EditingDirector("auto","cinematic",None,"travel"),SOURCE,pool)["clips"][0]
        self.assertEqual(highlight["evidenceId"],opening["id"])
        for cuts in ([payload["cuts"][1],payload["cuts"][0]],
                     [dict(evidenceId=opening["id"],role="Past bounds",start=12),payload["cuts"][1]],
                     [dict(evidenceId="unknown",role="Invented"),payload["cuts"][1]]):
            with self.subTest(cuts=cuts), self.assertRaises(ValueError):
                evidence_plans.compile_plan(dict(payload,cuts=cuts),args,director,SOURCE,pool)

    def test_interactions_error_body_preserves_only_allowlisted_diagnostics(self):
        class InteractionsUnavailable(Exception):
            status_code = 503
            message = "Wrapped error with secret-key and private source text"
            body = {"error":{"status":"UNAVAILABLE","message":"The model is overloaded. private source text secret-key",
                             "details":[{"reason":"CAPACITY"},{"reason":"echo private source text"}],
                             "request":{"api_key":"secret-key"}}}
        result = provider_error(InteractionsUnavailable())
        self.assertEqual((result["code"],result["providerStatus"],result["providerReasons"]),(503,"UNAVAILABLE",["CAPACITY"]))
        self.assertEqual(result["providerMessageClass"],"the model is overloaded")
        self.assertNotIn("secret-key",json.dumps(result))
        self.assertNotIn("private source text",json.dumps(result))

    def test_provider_failure_retains_attempt_and_uses_labelled_fallback(self):
        class Unavailable(Exception):
            code = 503
            details = {"error":{"status":"UNAVAILABLE","details":[{"reason":"CAPACITY"}],
                                "message":"The service is currently unavailable."}}

        failure = provider_error(Unavailable())
        self.assertEqual((failure["providerStatus"],failure["providerReasons"]),("UNAVAILABLE",["CAPACITY"]))
        self.assertTrue(transient(failure))
        self.assertTrue(transient(provider_error(type("APITimeoutError",(Exception,),{})())))
        with (
            tempfile.TemporaryDirectory() as temp,
            patch.dict(os.environ,{"CLIPR_STATE_DIR":temp,"CLIPR_GEMINI_DAILY_REQUESTS":"10"}),
            redirect_stdout(StringIO()),
            patch("engine.youtube.client") as client,
        ):
            router = Router()
            router.catalogue([SimpleNamespace(name="models/test",display_name="Gemini 3.1 Flash Lite",supported_actions=[])])
            router.db.close()
            sdk = client.return_value.__enter__.return_value
            sdk.interactions.create.side_effect = Unavailable()
            output = Path(temp)/"report.json"
            parser = ArgumentParser()
            youtube.arguments(parser)
            flags = [f"https://youtu.be/{SOURCE}","--duration","322.28","--version","commons-1254797415",
                     "--output-mode","story","--reuse-analysis",str(EVIDENCE),"--plan-schema","compact",
                     "--min-duration","10","--max-duration","15","--target-duration","15","--local-fallback",
                     "--no-retry-transient","--confirm-analysis","--output",str(output)]
            self.assertEqual(youtube.execute(parser.parse_args(flags)),0)
            report = json.loads(output.read_text())
            self.assertEqual(report["generationOrigin"],"deterministic-fallback")
            self.assertEqual(report["remoteStatus"],"failed")
            self.assertEqual(report["projectUsage"]["requests"],1)
            self.assertEqual(report["projectUsage"]["youtubeSecondsReserved"],0)
            self.assertEqual(report["attempts"][0]["failure"]["providerStatus"],"UNAVAILABLE")
            self.assertEqual(len(report["directorTimeline"]["clips"][0]["segments"]),3)
            self.assertEqual(youtube.execute(parser.parse_args(flags+["--local-only"])),0)
            self.assertEqual(json.loads(output.read_text())["projectUsage"]["requests"],0)
            sdk.interactions.create.assert_called_once()

    def test_ungrouped_evidence_does_not_create_a_fallback_story(self):
        report = json.loads(EVIDENCE.read_text(encoding="utf-8"))
        for clip in report["clips"]:
            clip.pop("storyGroup")
        candidates = cached_evidence(report,SOURCE,322.28,report["sourceVersion"])
        args = SimpleNamespace(duration=322.28,min_duration=10,max_duration=20)
        local = evidence_plans.assemble_local(args,EditingDirector("story","natural",15,"travel"),SOURCE,candidates)
        self.assertEqual(local,{"clips":[],"stories":[]})

    def test_duplicate_trim_and_multiple_speeds_keep_picture_audio_and_frames(self):
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            source, output = work/"source.mp4", work/"output.mp4"
            fixture(source)
            clip = dict(title="Repeated red",segments=[
                scene("first",.3,.7,playbackSpeed=.5,framing={"mode":"center"},normaliseAudio=True),
                scene("blue",3.2,4.2,playbackSpeed=2,framing={"mode":"full-frame"},audioFadeMs=12),
                scene("duplicate",.31,.71,framing={"mode":"center"},audioFadeMs=12),
            ])
            render(source,probe(source),clip,output,work)
            info = rendered_streams(output)
            self.assertEqual(info["frameCount"],51)
            self.assertAlmostEqual(info["videoDurationSeconds"],1.7,delta=1/30)
            self.assertLessEqual(info["avDurationDifferenceSeconds"],1/30)
            for at, expected in ((.24,440),(.95,880),(1.42,440)):
                frame = subprocess.check_output(["ffmpeg","-v","error","-ss",str(at),"-i",str(output),
                    "-frames:v","1","-vf","scale=54:96,format=rgb24","-f","rawvideo","-"])
                self.assertGreater(frame[(48*54+27)*3+(2 if expected==880 else 0)],100)
                pcm = subprocess.check_output(["ffmpeg","-v","error","-ss",str(at),"-i",str(output),
                    "-t","0.12","-vn","-ac","1","-ar","8000","-f","s16le","-"])
                audio = [value for (value,) in struct.iter_unpack("<h",pcm)]
                self.assertAlmostEqual(sum(a<0<=b for a,b in zip(audio,audio[1:]))/.12,expected,delta=22)
