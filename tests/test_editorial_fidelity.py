import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine.caption_fidelity import inspect, tokens
from engine.captions import Track, cue
from engine.editorial_quality import assess, evidence_windows, refine
from engine.media import caption_lines
from engine.timeline import validate

try:
    from fastapi.testclient import TestClient
    from studio.api import app
except ImportError:
    TestClient = None

ROOT = Path(__file__).resolve().parents[1]


class EditorialCompletenessTests(unittest.TestCase):
    def setUp(self):
        proof = json.loads((ROOT/"examples"/"editorial-travel-evidence.json").read_text())
        self.video = proof["videoId"]
        self.duration = proof["sourceDurationSeconds"]
        self.evidence = evidence_windows(proof["editorialEvidence"],self.video,self.duration)
        self.travel = dict(title="Forest hike and scenic reveal",hook="Follow the hiker",
                           summary="Journey towards a scenic overlook.",startSeconds=19.5,endSeconds=53)

    def test_travel_payoff_is_outside_valid_highlight(self):
        self.assertEqual(assess(self.travel,"travel")["status"],"unverified")
        self.assertEqual(assess(self.travel,"travel",self.evidence)["status"],"payoff-excluded")
        model = [dict(self.evidence[0],origin="model",startSeconds=49,endSeconds=50)]
        self.assertEqual(assess(self.travel,"travel",model)["status"],"unverified")
        edit = refine(self.travel,"travel",self.evidence,video_id=self.video,duration=self.duration,minimum=15,maximum=60)
        self.assertEqual(edit["strategy"],"add-reviewed-payoff")
        self.assertEqual([(cut["startSeconds"],cut["endSeconds"]) for cut in edit["timeline"]["segments"]],
                         [(19.5,53),(104,114)])
        self.assertEqual(edit["review"]["status"],"payoff-included")

    def test_only_nearby_reviewed_payoff_allows_bounded_extension(self):
        earlier = [dict(self.evidence[0],startSeconds=53.7,endSeconds=57)]
        edit = refine(self.travel,"travel",earlier,video_id=self.video,duration=self.duration,minimum=15,maximum=60)
        self.assertEqual(edit["strategy"],"extend-to-payoff")
        self.assertEqual(edit["timeline"]["endSeconds"],57)
        self.assertIsNone(refine(self.travel,"travel",earlier,video_id=self.video,duration=self.duration,minimum=15,maximum=35))


class FidelityTests(unittest.TestCase):
    def setUp(self):
        self.reference = Track("fixture","en",False,[
            cue(19.32,25.42,"MRIs use protons. All protons spin creating a small"),
            cue(25.42,31.39,"magnetic charge."),cue(40,43,"A different segment entirely.")
        ])
        self.captions = [dict(start=0,end=6.1,text="MRIs use protons."),
                         dict(start=6.1,end=12.07,text="magnetic charge.")]

    def test_identical_timing_can_hide_omitted_words(self):
        clip = dict(startSeconds=19.32,endSeconds=31.39,captions=self.captions)
        result = inspect(clip,self.reference)
        self.assertEqual(result["findings"],[dict(kind="missing-words",reference="all protons spin creating a small".split(),
                                                 edited=[],reviewLevel="warning")])
        self.assertFalse(result["referenceVerified"])
        self.assertEqual(inspect(clip)["status"],"unverified")
        self.assertEqual(clip["captions"][0]["text"],"MRIs use protons.")

    def test_modes_and_multilingual_fidelity(self):
        track = Track("fixture","ml",False,[cue(0,2,"മലയാളം नमस्ते 大家 Clipr")])
        items = [dict(start=0,end=2,text="മലയാളം नमस्ते 大家 Clipr"),
                 dict(start=.1,end=1.5,text="Example overlay",textMode="overlay")]
        clip = dict(title="Mixed scripts",startSeconds=0,endSeconds=2,captions=items)
        validate(dict(version=2,clips=[clip]),2,1,3)
        self.assertEqual(inspect(clip,track)["status"],"matches-reference")
        self.assertEqual(tokens(items[0]["text"]),["മലയാളം","नमस्ते","大","家","clipr"])
        self.assertIn(r"{\an8}",list(caption_lines(items[-1]))[0])
        items[0] = dict(items[0],text="മലയാളം Clipr",textMode="condensed")
        self.assertEqual(inspect(clip,track)["findings"][0]["reviewLevel"],"note")

    def test_timing_and_caption_on_wrong_segment(self):
        story = dict(segments=[dict(id="a",startSeconds=19,endSeconds=31.5,captions=[
            dict(start=19.7,end=25.42,text=self.reference.cues[0].text),
            dict(start=25.5,end=31.6,text=self.reference.cues[2].text)])])
        findings = inspect(story,self.reference)["findings"]
        self.assertTrue({"timing-difference","outside-cut","possible-wrong-segment","substituted-words"}
                        <= {item["kind"] for item in findings})


@unittest.skipUnless(TestClient,"Install requirements-app.txt for Studio tests")
class StudioEditorialTests(unittest.TestCase):
    def test_evidence_import_and_caption_warning_preserve_manual_revision(self):
        source = json.loads((ROOT/"examples"/"editorial-travel-evidence.json").read_text())
        video = source["videoId"]
        candidate = dict(title="Journey to a scenic overlook",startSeconds=21,endSeconds=53)
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,{"CLIPR_STUDIO_DIR":tmp}), TestClient(app) as client:
            request = client.post("/api/projects",json=dict(url=f"https://youtu.be/{video}",duration=115.897,
                                  config={"content_category":"travel"}))
            request.raise_for_status()
            route = "/api/projects/"+request.json()["id"]
            client.post(route+"/candidates",json=dict(videoId=video,clips=[candidate])).raise_for_status()
            item = client.get(route).json()["clips"][0]
            client.post(route+"/candidates",json=dict(source,clips=[candidate],
                contentIntelligence={"primaryCategory":"travel"})).raise_for_status()
            reviewed, = client.get(route).json()["clips"]
            self.assertEqual(reviewed["revision"],item["revision"])
            self.assertEqual(reviewed["editorialCompleteness"]["status"],"payoff-excluded")
            self.assertEqual(len(reviewed["editorialRefinement"]["timeline"]["segments"]),2)
            srt = "1\n00:00:21,000 --> 00:00:24,000\nHere is the complete sentence.\n"
            client.post(route+"/assets",data={"kind":"subtitles","rights":"true"},
                        files={"file":("source.srt",srt)}).raise_for_status()
            captions = [dict(start=0,end=3,text="Here is the sentence.")]
            edit = dict(reviewed["timeline"],captions=captions)
            save = client.patch("/api/clips/"+item["id"],json=dict(decision="pending",revision=item["revision"],timeline=edit))
            save.raise_for_status()
            self.assertEqual(save.json()["captionFidelity"]["findings"][0]["reference"],["complete"])
            persisted = client.get(route).json()["clips"][0]
            self.assertEqual(persisted["timeline"]["captions"],captions)
            self.assertEqual(persisted["captionFidelity"]["status"],"review")
