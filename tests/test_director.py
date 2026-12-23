import json
import os
import tempfile
import unittest
from argparse import ArgumentParser
from contextlib import redirect_stdout
from io import StringIO
from importlib.util import find_spec
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from engine import youtube
from engine.director import EditingDirector, cached_evidence, compile_segment
from engine.editorial_quality import assess
from engine.evidence_plans import compile_plan
from engine.editorial_review import STORY_RUBRIC, evaluate_review, review_sheet
from engine.media import rendered_streams
from engine.routing import Router
from test_story import fixture
from tests.studio_support import temporary_studio

ID = "iZtwPJCZzws"


def mock_story():
    first = dict(startSeconds=.25,endSeconds=1.25,purpose="Setup",rationale="Establish the first picture",
                 layout="track",subject="scenery",captionNeed="off",captionTreatment="none",speechState="none",
                 audioTreatment="soften-cut",playbackSpeed=1,visual="Red frame")
    second = dict(first,startSeconds=3.25,endSeconds=4.25,purpose="Payoff",visual="Blue frame",playbackSpeed=2,
                  speedRationale="The static frame remains clear with a shorter hold.")
    story = dict(title="Colour sequence",summary="Red followed by blue",hook="A colour opens",
                 rationale="The contrast is the payoff",narrativeStructure="Setup and change",
                 category="travel",objective="Show a clear change",pacing="cinematic",segments=[first,second])
    return dict(clips=[],stories=[story],director=dict(preferredOutput="story",reason="The change spans two cuts"))


class DirectorTests(unittest.TestCase):
    def test_reuse_keeps_timed_story_evidence_and_unverified_relationship(self):
        setup = dict(sourceVideoId=ID,startSeconds=19.5,endSeconds=53,
                     purpose="Journey",evidence={"visual":"Hiker on a forest trail"})
        payoff = dict(sourceVideoId=ID,startSeconds=104,endSeconds=114,
                      purpose="Destination reveal",evidence={"visual":"Rock arch"})
        story = dict(narrativeStructure="Journey and destination",segments=[setup,payoff])
        report = dict(videoId=ID,sourceDurationSeconds=115.897,sourceVersion=None,mode="low",
                      clips=[dict(title="Forest hike",startSeconds=19.5,endSeconds=53)],stories=[story])
        evidence = cached_evidence(report,ID,115.897,None)
        self.assertEqual([row["startSeconds"] for row in evidence],[19.5,104])
        context, = evidence[0]["narrativeContexts"]
        self.assertEqual(context["status"],"unverified")
        self.assertEqual(context["sequence"],[
            {"evidenceId":row["id"],"role":segment["purpose"]} for row,segment in zip(evidence,story["segments"])])
        result = compile_plan(dict(type="story",title="Journey to the rock arch",objective="Keep the destination",
            rationale="Connect the two observed steps",cuts=context["sequence"]),
            SimpleNamespace(duration=115.897,min_duration=15,max_duration=60),
            EditingDirector("auto","auto",None,"travel"),ID,evidence)
        edit, = result["stories"]
        self.assertEqual(edit["intendedDurationSeconds"],43.5)
        self.assertEqual(assess(edit,"travel")["status"],"unverified")
        for broken in (dict(payoff,evidence={}),dict(payoff,sourceVideoId="another"),
                       dict(payoff,endSeconds=118),dict(payoff,startSeconds=49)):
            report["stories"] = [dict(story,segments=[setup,broken])]
            unchanged, = cached_evidence(report,ID,115.897,None)
            self.assertNotIn("narrativeContexts",unchanged)
            self.assertEqual(unchanged["evidence"],{})

    def test_safe_compilation_and_continuous_fallback(self):
        director = EditingDirector("auto","educational",30,"education")
        choice = director.choose({"director":{"preferredOutput":"story"}},[{}],[])
        self.assertEqual(choice["selectedOutput"],"highlight")
        self.assertEqual(choice["pacing"],"educational")
        raw = mock_story()["stories"][0]["segments"][1]
        proposed = compile_segment(raw,{"visual":"Screen"},False)
        # Scenery fills the frame. Interfaces and other protected subjects keep the whole picture.
        self.assertEqual((proposed["playbackSpeed"],proposed["framing"]["mode"],proposed["audioFadeMs"]),(2,"center",12))
        self.assertEqual(compile_segment(dict(raw,subject="gameplay"),{"visual":"Screen"},False)["framing"]["mode"],"fit")
        self.assertFalse(proposed["captionsEnabled"])
        spoken = compile_segment(raw,{"visual":"Screen","speech":"Someone is speaking."},True)
        self.assertEqual(spoken["playbackSpeed"],1)
        self.assertTrue(spoken["captionsEnabled"])
        self.assertNotIn("audioFadeMs",compile_segment(dict(raw,audioTreatment="command"),{},True))

    @unittest.skipUnless(find_spec("fastapi") and find_spec("httpx"),"Install requirements-app.txt for Studio tests")
    def test_saved_evidence_to_studio_and_reexport(self):
        from fastapi.testclient import TestClient
        from studio.api import app
        from studio.store import database, root
        from studio.worker import work

        with temporary_studio() as temp, patch.dict(os.environ,{
            "CLIPR_STATE_DIR":str(Path(temp)/"ai"),"CLIPR_STUDIO_DIR":str(Path(temp)/"studio"),
            "CLIPR_GEMINI_DAILY_REQUESTS":"10",
        }), patch("engine.youtube.client") as client, redirect_stdout(StringIO()), TestClient(app) as api:
            router = Router()
            router.catalogue([SimpleNamespace(name="models/test",display_name="Gemini 3.1 Flash Lite",supported_actions=[])])
            router.db.close()
            stub = mock_story()
            output = Path(temp)/"report.json"
            evidence = Path(temp)/"evidence.json"
            evidence.write_text(json.dumps(dict(videoId=ID,sourceDurationSeconds=4.5,clips=[
                dict(startSeconds=.2,endSeconds=1.3,multimodalEvidence={"visual":"Red frame from saved evidence"}),
                dict(startSeconds=3.2,endSeconds=4.3,multimodalEvidence={"visual":"Blue frame from saved evidence"}),
            ])),encoding="utf-8")
            parser = ArgumentParser()
            youtube.arguments(parser)
            cmd = [f"https://youtu.be/{ID}","--duration","4.5","--output-mode","auto","--content-category","travel",
                   "--pacing","cinematic","--target-duration","1.5","--min-duration","1","--max-duration","3",
                   "--reuse-analysis",str(evidence),"--output",str(output),"--confirm-analysis"]
            sdk = client.return_value.__enter__.return_value
            sdk.interactions.create.return_value = SimpleNamespace(output_text=json.dumps(stub),
                status="completed",steps=[],usage=SimpleNamespace(total_input_tokens=24,total_output_tokens=64,total_tokens=88))
            self.assertEqual(youtube.execute(parser.parse_args(cmd)),0)
            report = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(report["directorTimeline"]["version"],3)
            self.assertEqual(report["director"]["selectedOutput"],"story")
            self.assertEqual(report["projectUsage"]["youtubeSecondsReserved"],0)
            self.assertEqual(report["projectUsage"]["knownTokens"]["total"],88)
            self.assertEqual(report["stories"][0]["segments"][0]["evidence"]["visual"],"Red frame from saved evidence")
            self.assertTrue(all(part["type"]=="text" for part in sdk.interactions.create.call_args.kwargs["input"]))
            self.assertEqual(youtube.execute(parser.parse_args(cmd)),0)
            self.assertTrue(json.loads(output.read_text(encoding="utf-8"))["cacheHit"])

            project = api.post("/api/projects",json=dict(url=f"https://youtu.be/{ID}",duration=4.5,
                config=dict(output_mode="auto",pacing="cinematic",minimum=1,maximum=3,target_duration=1.5))).json()
            route = "/api/projects/"+project["id"]
            source = Path(temp)/"fixture.mp4"
            fixture(source)
            with source.open("rb") as file:
                self.assertEqual(api.post(route+"/assets",data={"kind":"source","rights":"true"},
                                          files={"file":("fixture.mp4",file)}).status_code,200)
            self.assertEqual(api.post(route+"/candidates",json=report).status_code,200)
            for reverse in (False,True):
                candidate = api.get(route).json()["clips"][0]
                timeline = candidate["timeline"]
                if reverse:
                    timeline["segments"].reverse()
                clip_route = "/api/clips/"+candidate["id"]
                self.assertEqual(api.patch(clip_route,json=dict(timeline=timeline,decision="approved",
                    revision=candidate["revision"])).status_code,200)
                job = api.post(clip_route+"/render",json={"consent":True}).json()["job"]
                work(once=True)
                with database() as db:
                    self.assertEqual(db.execute("SELECT state FROM jobs WHERE id=?",(job,)).fetchone()[0],"completed")
                media = next((root()/"jobs"/job).glob("run-*/clip-01.mp4"))
                self.assertEqual(rendered_streams(media)["frameCount"],45)
                render_report = json.loads(media.with_name("report.json").read_text())
                first = render_report["renders"][0]["mapping"]["segments"][0]["id"]
                self.assertEqual(first,"cut-2" if reverse else "cut-1")
                self.assertEqual(render_report["geminiTokens"]["total"],0)
                self.assertEqual(render_report["localTranscribedSeconds"],0)
            sdk.interactions.create.assert_called_once()

    def test_story_human_scores_are_independent(self):
        analysis = dict(mock_story(),videoId=ID,sourceDurationSeconds=4.5)
        review = review_sheet(analysis)
        review["reviewer"] = "Fixture reviewer"
        self.assertTrue(all(value is None for value in review["stories"][0]["scores"].values()))
        review["stories"][0]["scores"] = dict.fromkeys(STORY_RUBRIC,4)
        result = evaluate_review(analysis,review)
        self.assertEqual(result["stories"][0]["humanScores"]["audioContinuity"],4)
