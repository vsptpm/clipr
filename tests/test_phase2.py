import json
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from engine import hybrid
from engine.editorial_review import evaluate_review, review_sheet, RUBRIC
from engine.reframe import crop_expression, smooth
from engine.routing import Router
from engine.youtube import analyse, CLIP_FIELDS


def clip(a,b,topic="",check=""):
    fields = {k:"Example" for k in CLIP_FIELDS}
    return dict(fields,startSeconds=a,endSeconds=b,editorialScore=90,
                summary=f"Scene starts at {a}",hashtags=[],topicKey=topic,visualCheck=check)


def options():
    return Namespace(url="https://www.youtube.com/watch?v=OHOpb2fS-cM",duration=180,segment=None,
                     min_duration=10,max_duration=60,clips=3,allow_excerpt=False,language="en",version=None,
                     preferences="",model=None,visual_budget=1,force_visual=False,probe_batch=False,
                     retry_transient=True)


class PhaseTwoTests(unittest.TestCase):
    def test_hybrid_checks_one_window_and_preserves_other_clips(self):
        opts = options()
        db = tempfile.TemporaryDirectory()
        self.addCleanup(db.cleanup)
        with patch.dict("os.environ",{"CLIPR_STATE_DIR":db.name}):
            router = Router()
            self.addCleanup(router.db.close)
            base = dict(mode="transcript",clips=[clip(10,24,"A","Visible demo?"),clip(50,70,"B"),
                                                clip(100,120,"B")],attempts=[])
            verified = dict(mode="segment",model="models/test",clips=[clip(11,23)],attempts=[])
            with patch("engine.youtube.analyse",side_effect=[base,verified]) as call:
                result = hybrid.run(opts,router,object(),[])
            self.assertEqual(call.call_args.kwargs["windows"],[(8,26)])
            self.assertEqual([c["visualStatus"] for c in result["clips"]],["segment-reviewed","not-requested"])

    def test_transient_failure_pauses_without_a_second_video_reservation(self):
        with tempfile.TemporaryDirectory() as root,patch.dict("os.environ",{"CLIPR_STATE_DIR":root}):
            router = Router()
            try:
                router.catalogue([SimpleNamespace(name="models/test",display_name="Gemini 3.1 Flash Lite",
                                                   supported_actions=[])])
                class Unavailable(Exception):
                    code = 503
                    status = "UNAVAILABLE"
                result = SimpleNamespace(status="completed",steps=[],usage=None,
                                         output_text=json.dumps({"clips":[clip(10,24)]}))
                with patch("engine.youtube.client") as setup,patch("engine.youtube.time.sleep") as sleep:
                    api = setup.return_value.__enter__.return_value
                    api.interactions.create.side_effect = [Unavailable(),result]
                    report = analyse(options(),router,"low",None,[])
                self.assertEqual(report["requests"],1)
                self.assertEqual(report["youtubeSecondsReserved"],180)
                self.assertEqual(report["attempts"][0]["failure"]["providerStatus"],"UNAVAILABLE")
                sleep.assert_not_called()
                self.assertFalse(report["automaticRetry"])
                self.assertEqual(api.interactions.create.call_count,1)
                again = analyse(options(),router,"low",None,[])
                self.assertEqual(again["requests"],0)
                self.assertFalse(again["automaticRetry"])
                self.assertEqual(router.db.execute("SELECT sum(seconds) FROM youtube_usage").fetchone()[0],180)
            finally:
                router.db.close()

    def test_hybrid_does_not_start_native_fallback_after_provider_outage(self):
        with tempfile.TemporaryDirectory() as root,patch.dict("os.environ",{"CLIPR_STATE_DIR":root}):
            router = Router()
            try:
                router.catalogue([SimpleNamespace(name="models/test",display_name="Gemini 3.1 Flash Lite",supported_actions=[])])
                router.record("models/test","youtube-low",True,{})
                outage = dict(status="failed",mode="transcript",automaticRetry=False,attempts=[],clips=[])
                with patch("engine.youtube.analyse",return_value=outage) as call:
                    result = hybrid.run(options(),router,object(),[])
                self.assertEqual(call.call_count,1)
                self.assertFalse(result['automaticRetry'])
            finally:
                router.db.close()

    def test_independent_review_and_smooth_crop(self):
        source = dict(videoId="OHOpb2fS-cM",sourceDurationSeconds=180,clips=[clip(10,24)])
        sheet = review_sheet(source)
        self.assertNotIn("editorialScore",sheet["clips"][0])
        sheet["reviewer"] = "test reviewer"
        sheet["clips"][0].update(referenceStart=9,referenceEnd=26,scores=dict.fromkeys(RUBRIC,3))
        report = evaluate_review(source,sheet)
        self.assertEqual((report["startMaeSeconds"],report["endMaeSeconds"]),(1,2))
        points = smooth([(0,0.1),(1,0.2),(2,0.95)],window=1)
        self.assertAlmostEqual(points[-1][1],0.45)
        self.assertIn("clip(iw*",crop_expression(points))
