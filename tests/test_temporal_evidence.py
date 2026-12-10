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

from engine import evidence_plans, story_selection, temporal_evidence, youtube
from engine.director import EditingDirector, cached_evidence
from engine.observation_replay import capture, replay
from engine.routing import Router
from test_youtube import example


FIXTURES = Path(__file__).resolve().parents[1]/"examples"/"temporal-evidence-reviewed.json"


class TemporalEvidenceTests(unittest.TestCase):
    def test_invalid_observations_and_provider_provenance(self):
        row = dict(startSeconds=1,endSeconds=2,description="A drum sounds",modality="sound",
                   kind="audio-event",timing="approximate")
        rows = [row,row,dict(row,startSeconds=-1),dict(row,endSeconds=11),dict(row,endSeconds=1),
                dict(row,startSeconds=True),dict(row,endSeconds=float("nan")),dict(row,description=" "),
                dict(row,timing="certain"),dict(row,modality="unknown"),dict(row,origin="local-media-review")]
        events,rejected = temporal_evidence.collect(rows,"fixture",10,provider=True)
        self.assertEqual(rejected["counts"],{"duplicate":1,"outside-source":2,"invalid-interval":1,
            "incorrect-field-type":1,"non-finite-timestamp":1,"empty-description":1,
            "unsupported-uncertainty":1,"unknown-modality":1,"unexpected-field":1})
        self.assertEqual(events[0]["origin"],"model")
        self.assertEqual(events[0]["kind"],"audio-event")
        self.assertEqual(temporal_evidence.collect(rows,"fixture",10,provider=True,bounds=((3,5),))[0],[])

    def test_redacted_replay_preserves_diagnostics_and_normalisation(self):
        secret = "example-secret-value-must-never-be-persisted"
        good = dict(startSeconds=" 104.25 ",endSeconds=114,kind=" REVEAL ",modality="Picture",
                    description=secret,timing="Approximate")
        bad = dict(good,endSeconds=None,modality=["picture"],kind="unknown",timing="exact",description=" ")
        bad.pop("startSeconds")
        bad["startMs"] = 104250
        input_rows = [good,bad,good,dict(good,startSeconds=102),dict(good,startSeconds=104000,endSeconds=114000),
                      dict(good,description=secret*100),dict(good,endSeconds=float("inf")),None]
        config = dict(promptDigest="prompt",schemaDigest="schema",videoInputDigest="video")
        text = json.dumps({"timedObservations":input_rows,"other":secret})
        original,envelope = capture(text,config,"source",115.897,"revision",((104,115.897),))
        self.assertNotIn(secret,json.dumps(envelope))
        kept, live = temporal_evidence.collect(original["timedObservations"],"source",115.897,
            provider=True,bounds=((104,115.897),),revision="revision")
        self.assertNotIn(secret,json.dumps(live))
        offline = replay(json.loads(json.dumps(envelope)))
        self.assertEqual(offline["counts"],live["counts"])
        self.assertEqual([item["id"] for item in offline["issues"]],[item["id"] for item in live["issues"]])
        self.assertEqual(offline["kept"],1)
        self.assertEqual(kept[0]["startSeconds"],104.25)
        self.assertIn("outside-segment",offline["counts"])
        self.assertIn("outside-source",offline["counts"])
        self.assertIn("missing-field",offline["counts"])
        self.assertIn("unexpected-field",offline["counts"])
        self.assertEqual(next(item["received"] for item in offline["issues"]
                              if item["reason"]=="unsupported-uncertainty"),"exact")
        self.assertEqual(offline["fingerprints"]["schemaDigest"],"schema")
        _, invalid = capture('{"item":'+secret,config,"source",10,None,((0,10),))
        self.assertEqual(replay(invalid)["parse"]["status"],"invalid-json")
        self.assertNotIn(secret,json.dumps(invalid))
        for structured in ({}, {"timedObservations":None}, {"timedObservations":{}}, {"timedObservations":[]}):
            _, envelope = capture(json.dumps(structured),config,"source",10,None,((0,10),))
            expected = ({"missing-observation-list":1} if not structured else
                        {"incorrect-container-type":1} if structured["timedObservations"]!=[] else {})
            self.assertEqual(replay(envelope)["counts"],expected)
        _, bounded = capture(json.dumps({"timedObservations":[good]*120}),config,"source",115.897,None,((0,115.897),))
        self.assertEqual(len(bounded["payload"]["rows"]),96)
        self.assertEqual(replay(bounded)["counts"]["observation-limit"],24)

    def test_only_reviewed_origins_count_as_reviewed(self):
        # EVD-028: an origin other than the two a person produces (a local model's, say) stays provisional.
        clip = lambda: dict(example(100,115),title="Finished dish")       # ground() edits the clip it is given
        base = dict(id="o1",videoId="source",startSeconds=104,endSeconds=110,description="The dish is plated",kind="result",
                    modality="picture",timing="approximate")
        reviewed = temporal_evidence.ground(clip(),[dict(base,origin="local-media-review")])["editorialGrounding"]["status"]
        local = temporal_evidence.ground(clip(),[dict(base,origin="local-model:qwen3.5:2b-q4_K_M")])["editorialGrounding"]["status"]
        provider = temporal_evidence.ground(clip(),[dict(base,origin="model")])["editorialGrounding"]["status"]
        self.assertEqual(reviewed,"located-observations")
        self.assertEqual(local,"model-observations")
        self.assertEqual(provider,"model-observations")

    def test_revision_uncertainty_and_legacy_rounding(self):
        entry = dict(videoId="source",sourceVersion="v2",startSeconds=104,endSeconds=115.897,description="Scenery",
                     kind="reveal",modality="picture",timing="uncertain",origin="local-media-review")
        good,issues = temporal_evidence.collect([entry,dict(entry,videoId="other")],"source",115.897,revision="v2")
        self.assertEqual(issues["counts"],{"source-mismatch":1})
        self.assertEqual(temporal_evidence.collect([entry],"source",115.897,revision="old")[1]["counts"],{"revision-mismatch":1})
        clip = dict(example(100,115.897),title="Final reveal")
        self.assertEqual(temporal_evidence.ground(clip,good)["editorialGrounding"]["status"],"missing-evidence")
        args = SimpleNamespace(duration=115.897,min_duration=15,max_duration=60,clips=2,allow_excerpt=False)
        encoded=json.dumps({"clips":[example(96,116)]})
        self.assertEqual(youtube.editorial_clips(encoded,args,(0,115.897),None)[0][0]["endSeconds"],115.897)
        self.assertEqual(youtube.editorial_clips(encoded,args,(0,115.897),None,observations=[])[0],[])

    def test_saved_ranges_without_payoffs_and_genre_generalisation(self):
        # The food and travel ranges come from the saved benchmark. The added claims
        # in the other fixtures exercise the mechanism without any source-specific rules.
        for title,span,kind in (
            ("Scenic overlook",(19.5,53),"reveal"),
            ("Finished dish",(103,136),"result"),
            ("A comprehensive, and engaging demonstration",(0,60),"result"),
            ("This shows the entire step-by-step cooking process",(4,53),"completion"),
            ("Complete step-by-step demonstration",(8,24),"completion"),
            ("Complete explanation",(19.32,69.92),"completion"),
            ("Gameplay outcome",(54,103),"completion"),
            ("Full recipe",(4.5,26.5),"completion"),
            ("Complete journey",(8,23),"completion"),
            ("Final verdict",(15,40),"conclusion"),
            ("Before and after transformation",(9,25),"result"),
            ("The punchline",(17,35),"conclusion"),
        ):
            with self.subTest(title=title):
                clip = temporal_evidence.ground(dict(example(*span),title=title,description=title),[])
                self.assertEqual(clip["title"],"Source excerpt")
                self.assertIn("lacks eligible evidence",clip["description"])
                self.assertEqual(clip["editorialScore"],0)
                self.assertEqual(clip["editorialGrounding"]["missingKinds"],[kind])
                self.assertEqual(clip["editorialGrounding"]["scope"],"step-level")
        for title,event_type,modality in (
            ("The final verdict","conclusion","speech"),
            ("Before and after transformation","result","picture"),
            ("The punchline","conclusion","sound"),
            ("The complete journey","completion","picture"),
        ):
            entry = dict(videoId="fixture",startSeconds=20,endSeconds=24,description="Reviewed concluding moment",
                         kind=event_type,modality=modality,timing="approximate",origin="local-media-review")
            events,_ = temporal_evidence.collect([entry],"fixture",60)
            self.assertEqual(temporal_evidence.ground(dict(example(15,35),title=title),events)["title"],title)
        for title in ("0 A.D. Map Showcase","Protons and magnetic fields","Chef reveals the secret to preparing tofu"):
            baseline = dict(example(),title=title)
            result = temporal_evidence.ground(dict(baseline),[])
            self.assertEqual(result["title"],title)
            self.assertEqual(result["editorialScore"],baseline["editorialScore"])

    def test_reviewed_story_cuts_reach_both_planners_including_reveal_first(self):
        fixtures = json.loads(FIXTURES.read_text(encoding="utf-8"))
        for key in ("food","travel"):
            report = fixtures[key]
            video, duration = report["videoId"],report["sourceDurationSeconds"]
            candidates = cached_evidence(report,video,duration,None)
            expected = len(report["timedObservations"])
            self.assertEqual(len(candidates),expected)
            observations = [event for row in candidates for event in row["timedObservations"]]
            args = SimpleNamespace(duration=duration,min_duration=15,max_duration=60,clips=4,ground_temporal=True)
            director = EditingDirector("auto","auto",None,key)
            for order in (candidates, [candidates[-1],*candidates[:-1]]):
                title = "Journey to the scenic overlook" if key=="travel" else "Prepare and show the finished dish"
                compact = dict(type="story",title=title,objective="Show the process",
                               rationale="The proposed edit uses the reviewed windows.",
                               cuts=[dict(evidenceId=item["id"],role="Source moment") for item in order])
                short = evidence_plans.compile_plan(compact,args,director,video,candidates)["stories"][0]
                segments = [dict(startSeconds=item["startSeconds"],endSeconds=item["endSeconds"],
                                 purpose="Source moment",rationale="Reviewed scene",layout="fit") for item in order]
                story = dict(title=title,summary="A sequence",hook="An opening",rationale="Reviewed source",
                             narrativeStructure="A source sequence",category=key,segments=segments)
                full,rejected = story_selection.proposals(json.dumps({"stories":[story]}),args,(0,duration),
                                                          video,"evidence",director=director,cached=candidates)
                self.assertEqual(rejected,0)
                for plan in (short,full[0]):
                    temporal_evidence.ground(plan,observations)
                    grounded = plan["editorialGrounding"]
                    self.assertEqual(plan["title"],title)
                    self.assertEqual(grounded["status"],"located-observations")
                    self.assertEqual(grounded["observationOrigins"],["local-media-review"])
                    self.assertEqual(len(grounded["selectedObservationIds"]),expected)
                    self.assertLessEqual(plan["intendedDurationSeconds"],60)
                    self.assertEqual([s["startSeconds"] for s in plan["segments"]],[r["startSeconds"] for r in order])

    def test_post_validation_grounding_prefers_supported_candidate_and_marks_model_claims(self):
        args = SimpleNamespace(duration=100,min_duration=15,max_duration=60,clips=2,allow_excerpt=False)
        bad = dict(example(20,50),title="The finished dish",editorialScore=100)
        good = dict(example(25,49),title="Prepare the ingredients",editorialScore=75)
        clips,rejected = youtube.editorial_clips(json.dumps({"clips":[bad,good]}),args,(0,100),None,observations=[])
        self.assertEqual(rejected,1)
        self.assertEqual(clips[0]["title"],good["title"])
        row = dict(startSeconds=40,endSeconds=42,description="A plate on the table",modality="picture",kind="result",timing="approximate")
        observations,_ = temporal_evidence.collect([row],"fixture",100,provider=True)
        suggested = temporal_evidence.ground(dict(bad),observations)
        self.assertEqual(suggested["editorialGrounding"]["status"],"model-observations")
        self.assertEqual(suggested["title"],"Source excerpt")

    def test_opt_in_mock_request_preserves_late_event_outside_all_valid_candidates(self):
        ticks = count(1_800_000_000,30)
        with (
            tempfile.TemporaryDirectory() as temp,
            patch.dict(os.environ,{
                "CLIPR_STATE_DIR":temp,"GEMINI_API_KEY":"","CLIPR_YOUTUBE_TOKEN":"","CLIPR_GEMINI_DAILY_REQUESTS":"10",
            }),
            patch("engine.routing.time",SimpleNamespace(time=lambda:next(ticks))),
            patch("engine.youtube.client") as client,
            redirect_stdout(StringIO()),
        ):
            router = Router()
            router.catalogue([SimpleNamespace(name="models/test",display_name="Gemini 3.1 Flash Lite",supported_actions=[])])
            router.db.close()
            provider = client.return_value.__enter__.return_value.interactions.create
            reveal = dict(startSeconds=104,endSeconds=114,description="A rock arch fills the frame",
                          modality="picture",kind="reveal",timing="approximate")
            provider.return_value = SimpleNamespace(status="completed",steps=[],usage=None,
                output_text=json.dumps(dict(clips=[dict(example(19.5,53),title="Journey to the scenic overlook"),example(130,150)],
                                             timedObservations=[reveal,dict(reveal,endSeconds=116)])))
            parser = argparse.ArgumentParser()
            youtube.arguments(parser)
            output = Path(temp)/"report.json"
            shared = ["https://youtu.be/GvVR1SV95UU","--duration","115.897","--mode","low",
                      "--output-mode","auto","--confirm-analysis","--output",str(output)]
            self.assertEqual(youtube.execute(parser.parse_args(shared)),0)
            control = json.loads(output.read_text(encoding="utf-8"))
            self.assertNotIn("timedObservations",control)
            self.assertEqual(youtube.execute(parser.parse_args([*shared,"--temporal-evidence"])),0)
            report = json.loads(output.read_text(encoding="utf-8"))
            self.assertFalse(report["cacheHit"])
            self.assertNotEqual(report["cacheIdentity"],control["cacheIdentity"])
            self.assertEqual(report["attempts"][0]["rejectedClips"],1)
            self.assertEqual(report["attempts"][0]["timedObservationCounts"]["kept"],1)
            capture_result = replay(report["attempts"][0]["observationReplay"])
            self.assertEqual(capture_result["counts"],{"outside-source":1})
            self.assertEqual(capture_result["kept"],1)
            self.assertIsNone(report["evidenceCoverage"]["actualProviderFrameTimestamps"])
            self.assertEqual(report["clips"][0]["editorialGrounding"]["status"],"missing-evidence")
            evidence = cached_evidence(report,report["videoId"],115.897,None)
            self.assertEqual([item["startSeconds"] for item in evidence],[19.5,104])
            provider.return_value.output_text = json.dumps(dict(clips="malformed",timedObservations=[reveal]))
            code = youtube.execute(parser.parse_args([*shared,"--temporal-evidence","--preferences","other edit"]))
            observations_only=json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(code,0,observations_only.get("attempts"))
            self.assertEqual(observations_only["clips"],[])
            self.assertIn("candidateEnvelopeError",observations_only["attempts"][0])
            last, = cached_evidence(observations_only,report["videoId"],115.897,None)
            saved = Path(temp)/"observations-only.json"
            saved.write_text(json.dumps(observations_only),encoding="utf-8")
            provider.return_value.output_text = json.dumps(dict(type="highlight",title="The scenic reveal",
                objective="Show the landscape",rationale="A location is visible",cuts=[dict(evidenceId=last["id"],role="Reveal")]))
            self.assertEqual(youtube.execute(parser.parse_args([*shared,"--reuse-analysis",str(saved),
                                                               "--min-duration","5","--plan-schema","compact"])),0)
            plan = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(plan["attempts"][0]["requestConfig"]["evidenceInputIds"],[last["id"]])
            self.assertEqual(plan["directorTimeline"]["clips"][0]["editorialGrounding"]["status"],"model-observations")
            self.assertEqual(plan["youtubeSecondsReserved"],0)
