import json
from copy import deepcopy
import tempfile
import unittest
from argparse import ArgumentParser, Namespace
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from engine.routing import Deferred, Router
from engine.captions import Track, cue
from engine.content import classify, decide_route
from engine.editorial import DIMENSIONS
from engine.story_selection import proposals
from engine.youtube import CLIP_FIELDS, analyse, arguments, editorial_clips, execute, trace, video_id, video_part
from engine.youtube_preview import write_preview

ID = "OHOpb2fS-cM"
URL = "https://www.youtube.com/watch?v="+ID


def example(start=30,end=60):
    clip = {key:"Text" for key in CLIP_FIELDS}
    return dict(clip,startSeconds=start,endSeconds=end,editorialScore=90,hashtags=["#film"])


class YoutubeTests(unittest.TestCase):
    def test_category_hints_and_unknown_observations(self):
        profile = classify(100,None,title="Scenic travelogue")
        self.assertEqual(profile.primary,"unknown")
        self.assertIsNone(profile.report()["signals"]["speechDensity"])
        self.assertIsNone(profile.caption_coverage)
        track = Track("fixture","en",False,[cue(5,25,"Welcome to the tutorial")])
        profile = classify(100,track,title="Gameplay tutorial")
        self.assertEqual((profile.primary,profile.secondary,profile.caption_coverage),
                         ("education",("gaming",),0.2))
        self.assertEqual(decide_route("auto",profile,True)["strategy"],"audio-visual")
        self.assertEqual(classify(100,None,title="Gaming podcast").primary,"mixed")
        override = classify(100,track,title="Gameplay",category="podcast")
        self.assertEqual(decide_route("auto",override,True)["mode"],"transcript")
        self.assertEqual(decide_route("auto",override,False)["mode"],"low")
        self.assertEqual(decide_route("auto",profile,True,segment=True)["mode"],"segment")

    def test_captioned_travel_reaches_visual_request(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict("os.environ",{"CLIPR_STATE_DIR":temp}), \
                patch("engine.youtube.analyse",return_value={"clips":[]}) as analyse_request, redirect_stdout(StringIO()):
            caption = Path(temp)/"captions.srt"
            caption.write_text(
                "1\n00:00:01,000 --> 00:00:45,000\nWelcome to this road trip\n\n"
                "2\n00:00:45,000 --> 00:01:30,000\nWe are driving through the mountains\n",encoding="utf-8")
            output = Path(temp)/"result.json"
            parser = ArgumentParser()
            arguments(parser)
            args = parser.parse_args([URL,"--duration","100","--captions",str(caption),"--source-title",
                                      "Scenic travel vlog","--output",str(output),"--confirm-analysis"])
            self.assertEqual(execute(args),0)
            self.assertEqual(analyse_request.call_args.args[2],"low")
            report = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(report["analysisRoute"]["strategy"],"visual-first")
            self.assertAlmostEqual(report["contentIntelligence"]["signals"]["captionCoverage"],0.89)

    def test_editorial_evidence_respects_analysis_mode(self):
        args = Namespace(duration=100,min_duration=15,max_duration=60,clips=4,allow_excerpt=False,
                         content_context={"profile":"travel"})
        clip = dict(example(),evidence={"visual":"Mountain reveal","audioEvent":"A train whistle"},
                    direction={"layout":"center","captionNeed":"off"},
                    dimensionScores={key:20 for key in DIMENSIONS})
        payload = json.dumps({"clips":[clip]})
        visuals,_ = editorial_clips(payload,args,(0,100),None,mode="low")
        speech,_ = editorial_clips(payload,args,(0,100),None,mode="transcript")
        self.assertEqual(visuals[0]["editorialScore"],20)
        self.assertEqual(visuals[0]["editingRecommendation"]["layout"],"center")
        args.content_context = {"profile":"gaming"}
        protected,_ = editorial_clips(payload,args,(0,100),None,mode="low")
        self.assertEqual(protected[0]["editingRecommendation"]["layout"],"full-frame")
        self.assertEqual(visuals[0]["editingRecommendation"]["captionNeed"],"off")
        self.assertEqual(visuals[0]["multimodalEvidence"]["audioEvent"],"A train whistle")
        self.assertNotIn("multimodalEvidence",speech[0])
        self.assertNotIn("visual",speech[0]["adaptiveScoring"]["dimensions"])
        self.assertEqual(speech[0]["editingRecommendation"]["captionNeed"],"unknown")

    def test_story_proposals_from_mocked_response(self):
        args = Namespace(duration=100,min_duration=15,max_duration=60,clips=2)
        setup = dict(startSeconds=20,endSeconds=28,purpose="Setup",rationale="Introduces a problem",
                     layout="full-frame",captionNeed="optional",speech="A question",visual="A slide")
        story = dict(title="One complete story",summary="Setup and answer",hook="Question",
                     rationale="Shows the resolution",narrativeStructure="Problem then answer",category="education",
                     intendedDurationSeconds=0,segments=[setup,dict(setup,startSeconds=40,endSeconds=52,purpose="Answer")])
        overlap = deepcopy(story)
        overlap["segments"][1]["startSeconds"] = 24
        payload = json.dumps({"stories":[overlap,story]})
        valid,rejected = proposals(payload,args,(20,70),ID,"transcript")
        self.assertEqual(rejected,1)
        self.assertEqual(valid[0]["intendedDurationSeconds"],20)
        self.assertEqual(valid[0]["segments"][0]["evidence"],{"speech":"A question"})

    def test_urls_video_options_and_trace(self):
        self.assertEqual(video_id("https://youtu.be/"+ID+"?t=52"),ID)
        for url in ("https://youtube.com.evil.example/watch?v="+ID,"https://evil@youtube.com/watch?v="+ID):
            with self.assertRaises(ValueError):
                video_id(url)
        self.assertEqual(video_part(URL,"agentic",(0,60))["processing"],"agentic")
        self.assertEqual(video_part(URL,"segment",(20,50))["processing"]["start_offset"],"20s")
        call = SimpleNamespace(type="processing_call",id="x")
        result = SimpleNamespace(type="processing_result",call_id="x")
        self.assertFalse(trace([call])["agenticVerified"])
        self.assertTrue(trace([call,result])["agenticVerified"])

    def test_validation_removes_bad_and_overlapping_candidates(self):
        args = Namespace(duration=100,min_duration=15,max_duration=60,clips=4,allow_excerpt=False)
        clips,rejected = editorial_clips(json.dumps({"clips":[example(),example(31,61),example(2,5)]}),
                                        args,(20,90),None)
        self.assertEqual(rejected,2)
        self.assertEqual(clips[0]["transcriptExcerpt"],"")

    def test_visual_comparison_holds_inputs_constant_and_records_dropped_evidence(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict("os.environ",{"CLIPR_STATE_DIR":temp}), \
                patch("engine.youtube.client") as client, redirect_stdout(StringIO()):
            router = Router()
            router.catalogue([SimpleNamespace(name="models/test",display_name="Gemini 3.1 Flash Lite",
                                              supported_actions=[])])
            router.db.close()
            api = client.return_value.__enter__.return_value
            api.interactions.create.return_value = SimpleNamespace(status="completed",steps=[],usage=None,
                output_text=json.dumps({"clips":[dict(example(20,50),evidence={"visual":"Setup"}),
                                                dict(example(120,140),evidence={"visual":"Reported outcome"})]}))
            parser = ArgumentParser()
            arguments(parser)
            output = Path(temp)/"report.json"
            shared = [URL,"--duration","100","--mode","low","--model","models/test","--output-mode","auto",
                      "--confirm-analysis","--output",str(output)]
            calls = []
            for arm in ("original","revised"):
                options = shared+["--compare-visual-prompt",arm]
                self.assertEqual(execute(parser.parse_args(options)),0)
                result = json.loads(output.read_text(encoding="utf-8"))
                calls.append(api.interactions.create.call_args.kwargs)
                self.assertEqual(result["evidenceCoverage"]["providerCandidates"]["clips"][1]["startSeconds"],120)
                self.assertEqual(result["evidenceCoverage"]["providerCandidates"]["clips"][1]["observations"],
                                 {"visual":"Reported outcome"})
                self.assertIsNone(result["evidenceCoverage"]["actualProviderFrameTimestamps"])
                self.assertEqual(result["attempts"][0]["rejectedClips"],1)
                self.assertEqual(len(result["directorTimeline"]["clips"]),1)
                self.assertEqual(execute(parser.parse_args(options)),0)
                self.assertTrue(json.loads(output.read_text(encoding="utf-8"))["cacheHit"])
            self.assertEqual(api.interactions.create.call_count,2)
            before,after = calls
            before_text,after_text = before.pop("input"),after.pop("input")
            self.assertEqual(before,after)
            self.assertEqual(before_text[1:],after_text[1:])
            self.assertEqual(after_text[0]["text"].split(" Before calling an edit complete")[0],before_text[0]["text"])

    def test_native_request_cache_and_duration_quota(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict("os.environ",{
                "CLIPR_STATE_DIR":temp,"CLIPR_GEMINI_DAILY_REQUESTS":"10"}), \
                patch("engine.youtube.client") as client:
            router = Router()
            try:
                router.catalogue([SimpleNamespace(name="models/test",display_name="Gemini 3.1 Flash Lite",
                                                   supported_actions=[])])
                args = Namespace(url=URL,duration=100,segment=None,min_duration=15,max_duration=60,clips=3,
                                 allow_excerpt=False,language="en",version="v1",preferences="",model=None)
                api = client.return_value.__enter__.return_value
                api.interactions.create.return_value = SimpleNamespace(
                    output_text=json.dumps({"clips":[example()]}),status="completed",steps=[],usage=None)
                live = analyse(args,router,"low",None,[])
                self.assertEqual(live["requests"],1)
                self.assertEqual(api.interactions.create.call_args.kwargs["input"][1]["uri"],URL)
                self.assertTrue(analyse(args,router,"low",None,[])["cacheHit"])
                api.interactions.create.assert_called_once()
                self.assertEqual(router.db.execute("SELECT sum(seconds) FROM youtube_usage").fetchone()[0],100)
                with self.assertRaises(Deferred):
                    router.reserve("models/test",100,28800)
                args.content_context = {"profile":"travel","strategy":"visual-first","secondary":[]}
                api.interactions.create.return_value.output_text = json.dumps({
                    "clips":[dict(example(),evidence={"visual":"Mountain reveal"})],
                    "observedSignals":{"visualImportance":"The reveal makes the cut work"},
                    "observedClassification":{"primary":"travel","secondary":["daily-vlog"],"evidence":"Trail and destination"},
                })
                updated = analyse(args,router,"low",None,[])
                self.assertEqual(updated["clips"][0]["multimodalEvidence"],{"visual":"Mountain reveal"})
                self.assertEqual(updated["observedClassification"]["primary"],"travel")
                self.assertFalse(updated["cacheHit"])
                self.assertTrue(analyse(args,router,"low",None,[])["cacheHit"])
                self.assertEqual(api.interactions.create.call_count,2)
                args.story = True
                cut = dict(startSeconds=10,endSeconds=22,purpose="Setup",rationale="Establishes place",
                           layout="full-frame",captionNeed="off",visual="Wide view")
                api.interactions.create.return_value.output_text = json.dumps({
                    "clips":[],
                    "stories":[dict(title="Two cuts",summary="Setup and reveal",hook="View",
                                    rationale="Has an ending",narrativeStructure="Setup then reveal",
                                    category="travel",intendedDurationSeconds=24,
                                    segments=[cut,dict(cut,startSeconds=40,endSeconds=52,purpose="Reveal")])],
                })
                story = analyse(args,router,"low",None,[])
                self.assertEqual(len(story["stories"]),1)
                self.assertFalse(story["cacheHit"])
                response_schema = api.interactions.create.call_args.kwargs["response_format"]["schema"]
                self.assertIn("stories",response_schema["properties"])
                self.assertTrue(analyse(args,router,"low",None,[])["cacheHit"])
                self.assertEqual(api.interactions.create.call_count,3)
                path = Path(temp)/"preview.html"
                write_preview(path,live,15,60)
                self.assertIn("www.youtube.com/embed/",path.read_text(encoding="utf-8"))
            finally:
                router.db.close()
