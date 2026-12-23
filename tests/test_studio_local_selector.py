"""EDT-014: Studio's transcript highlights chosen on this computer, by the local model or the no-model rule. No provider."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from studio.api import app
from studio.worker import close_reader, work

stamp = lambda t: f"00:{int(t)//60:02d}:{int(t)%60:02d},{int(t*1000)%1000:03d}"
CUES = "".join(f"{n+1}\n{stamp(n*5)} --> {stamp(n*5+4.5)}\nSentence number {n} talks about topic {n % 7} here.\n\n" for n in range(60))


LINES_ML = ["ഇന്ന് രാവിലെ ജിമ്മിൽ പോയി ഒരുപാട് ഭാരം എടുത്തു", "ഷുഗർ മൂന്ന് മാസം തൊട്ടിട്ടില്ല ആദ്യമായി ഹണി കഴിച്ചപ്പോൾ ഞാൻ കരഞ്ഞു",
            "പത്ത് ദിവസം സീറോ കാർബ് കഴിഞ്ഞ് ചോറ് കഴിക്കുമ്പോൾ റഷ് കിട്ടും", "ട്രെയിനർ പറഞ്ഞു റെക്കോർഡ് ആണ് അടിപൊളി",
            "ഹോട്ടലുകാർ ഞെട്ടിപ്പോയി ബിരിയാണി ഒറ്റയ്ക്ക് തീർത്തു", "ഡോക്ടർ പോലും ഷോക്ക് ആയി പത്ത് കിലോ കുറഞ്ഞു"]
CUES_ML = "".join(f"{n+1}\n{stamp(n*5)} --> {stamp(n*5+3.5)}\n{LINES_ML[n % len(LINES_ML)]}\n\n" for n in range(60))


class StudioLocalSelectorTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.addCleanup(close_reader)          # runs before the folder is removed: Windows cannot delete an open database
        env = patch.dict(os.environ, {"CLIPR_STUDIO_DIR": str(Path(self.folder.name)/"studio"), "CLIPR_STATE_DIR": str(Path(self.folder.name)/"ai"),
                                      "CLIPR_STUDIO_HIGHLIGHT_ANSWERS": "", "GEMINI_API_KEY": "", "CLIPR_LOCAL_SELECTOR_MODEL": ""})
        env.start()
        self.addCleanup(env.stop)
        self.client = TestClient(app)
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)
        project = self.client.post("/api/projects", json=dict(url="https://youtu.be/OHOpb2fS-cM", duration=300, config={"count": 3})).json()
        self.route = "/api/projects/"+project["id"]
        self.assertEqual(self.client.post(self.route+"/assets", data={"kind": "subtitles", "rights": "true"},
                                          files={"file": ("talk.srt", CUES)}).status_code, 200)

    def test_status_says_whether_the_local_model_can_run(self):
        local = self.client.get("/api/status").json()["localSelector"]
        self.assertEqual((local["configured"], local["ready"]), (False, False))

    def test_the_local_model_is_refused_when_not_available(self):
        reply = self.client.post(self.route+"/transcript-highlights", json={"consent": True, "selector": "local"})
        self.assertEqual(reply.status_code, 409)
        self.assertIn("not available", reply.json()["detail"])

    def test_the_local_model_is_refused_for_a_project_not_in_english(self):
        # EDT-015: the approved model is the English selector.
        project = self.client.post("/api/projects", json=dict(url="https://youtu.be/OHOpb2fS-cM", duration=300,
                                                              config={"count": 3, "language_choice": "ml"})).json()
        route = "/api/projects/"+project["id"]
        self.client.post(route+"/assets", data={"kind": "subtitles", "rights": "true"}, files={"file": ("talk.srt", CUES)})
        with patch("studio.api.local_selector_status", return_value=dict(configured=True, ready=True, detail="ok")):
            reply = self.client.post(route+"/transcript-highlights", json={"consent": True, "selector": "local"})
            self.assertEqual(reply.status_code, 409, reply.text)
            self.assertIn("English transcripts only", reply.json()["detail"])
            self.assertIn("Malayalam", reply.json()["detail"])
            self.assertEqual(self.client.post(self.route+"/transcript-highlights", json={"consent": True, "selector": "local"}).status_code, 202)
        # The no-model rule does not read the language, so it stays available.
        self.assertEqual(self.client.post(route+"/transcript-highlights", json={"consent": True, "selector": "deterministic"}).status_code, 202)

    def test_the_no_model_rule_runs_without_provider_permission_and_labels_its_picks(self):
        with patch("engine.routing.client", side_effect=AssertionError("provider reached")):
            job = self.client.post(self.route+"/transcript-highlights", json={"consent": True, "selector": "deterministic"})
            self.assertEqual(job.status_code, 202, job.text)
            work(once=True)
        summary = self.client.get(self.route).json()
        status = summary["jobs"][0]
        self.assertEqual(status["state"], "completed", status)
        self.assertEqual(status["selector"], "deterministic")
        self.assertTrue(status["detail"].startswith("Rule-based highlights (no model)"), status["detail"])
        self.assertTrue(summary["clips"])
        for clip in summary["clips"]:
            self.assertEqual(clip["candidate"]["selectionSource"], "deterministic")
            self.assertIn("narrativeFlags", clip["candidate"]["transcriptGrounding"])

    def test_the_opt_in_editorial_discovery_runs_on_the_computer_and_labels_its_picks(self):
        # Sprint 21: not offered in the UI and not the default; a job asks for it by name.
        with patch("engine.routing.client", side_effect=AssertionError("provider reached")):
            job = self.client.post(self.route+"/transcript-highlights", json={"consent": True, "selector": "editorial"})
            self.assertEqual(job.status_code, 202, job.text)
            work(once=True)
        summary = self.client.get(self.route).json()
        status = summary["jobs"][0]
        self.assertEqual(status["state"], "completed", status)
        self.assertTrue(status["detail"].startswith("Local editorial discovery (no model, evaluation)"), status["detail"])
        self.assertIn("candidates across the whole source", status["detail"])
        self.assertTrue(summary["clips"])
        for clip in summary["clips"]:
            self.assertEqual(clip["candidate"]["selectionSource"], "deterministic")
            self.assertTrue(clip["candidate"]["captions"], "captions come from the phrase track")
            self.assertTrue(15 <= clip["candidate"]["endSeconds"]-clip["candidate"]["startSeconds"] <= 60)

    def test_smart_offline_runs_on_the_computer_and_labels_its_picks(self):
        # Opt-in (EVD-035, EDT-033): both no-model selectors fused, refined and gated. No provider, no model.
        # Its ending and context rules exist for Malayalam and English (EDT-034), so another language is refused plainly.
        hindi = self.client.post("/api/projects", json=dict(url="https://youtu.be/OHOpb2fS-cM", duration=300,
                                                            config={"count": 3, "language_choice": "hi"})).json()
        self.client.post("/api/projects/"+hindi["id"]+"/assets", data={"kind": "subtitles", "rights": "true"},
                         files={"file": ("talk.srt", CUES)})
        refused = self.client.post("/api/projects/"+hindi["id"]+"/transcript-highlights", json={"consent": True, "selector": "smart"})
        self.assertEqual(refused.status_code, 409, refused.text)
        self.assertIn("Malayalam and English sentence endings only", refused.json()["detail"])
        self.assertIn("This project's spoken language is set to Hindi", refused.json()["detail"])
        self.assertIn("Source assets › Change language", refused.json()["detail"])
        project = self.client.post("/api/projects", json=dict(url="https://youtu.be/OHOpb2fS-cM", duration=300,
                                                              config={"count": 3, "language_choice": "ml"})).json()
        route = "/api/projects/"+project["id"]
        self.assertEqual(self.client.post(route+"/assets", data={"kind": "subtitles", "rights": "true"},
                                          files={"file": ("talk.srt", CUES_ML)}).status_code, 200)
        with patch("engine.routing.client", side_effect=AssertionError("provider reached")):
            job = self.client.post(route+"/transcript-highlights", json={"consent": True, "selector": "smart"})
            self.assertEqual(job.status_code, 202, job.text)
            work(once=True)
        summary = self.client.get(route).json()
        status = summary["jobs"][0]
        self.assertEqual(status["selector"], "smart")
        self.assertEqual(status["state"], "completed", status)
        self.assertTrue(status["detail"].startswith("Smart offline highlights (no model, opt-in)"), status["detail"])
        self.assertIn("pass the ending and context checks", status["detail"])
        self.assertNotIn("Most Replayed", status["detail"])            # subtitles only: no source, no heatmap
        self.assertTrue(summary["clips"])
        for clip in summary["clips"]:
            self.assertEqual(clip["candidate"]["selectionSource"], "smart-offline")
            self.assertTrue(clip["candidate"]["captions"], "captions come from the phrase track")
            self.assertLessEqual(clip["candidate"]["endSeconds"]-clip["candidate"]["startSeconds"], 60.001)

    def test_smart_offline_reads_an_english_project_with_the_english_rules(self):
        # EDT-034: the English project from setUp (punctuated cues, half-second pauses) is judged by the English rules.
        with patch("engine.routing.client", side_effect=AssertionError("provider reached")):
            job = self.client.post(self.route+"/transcript-highlights", json={"consent": True, "selector": "smart"})
            self.assertEqual(job.status_code, 202, job.text)
            work(once=True)
        summary = self.client.get(self.route).json()
        status = summary["jobs"][0]
        self.assertEqual((status["selector"], status["state"]), ("smart", "completed"), status)
        self.assertTrue(status["detail"].startswith("Smart offline highlights (no model, opt-in)"), status["detail"])
        self.assertTrue(summary["clips"])
        for clip in summary["clips"]:
            self.assertEqual(clip["candidate"]["selectionSource"], "smart-offline")
            self.assertTrue(clip["candidate"]["captions"], "captions come from the English phrase track")
            self.assertLessEqual(clip["candidate"]["endSeconds"]-clip["candidate"]["startSeconds"], 60.001)

    def test_a_saved_heatmap_is_revalidated_and_only_a_usable_one_is_offered(self):
        from engine import replay
        from studio import worker
        from studio.store import database
        heat = replay.evidence(dict(id="OHOpb2fS-cM", heatmap=[dict(start_time=i*30.0, end_time=(i+1)*30.0, value=0.2+0.08*(i == 4))
                                                               for i in range(10)]), 300.0)
        self.assertTrue(heat["available"])
        with tempfile.TemporaryDirectory() as tmp:
            report = Path(tmp)/"source.json"
            report.write_text(json.dumps(dict(replayHeatmap=heat)), encoding="utf-8")
            self.assertTrue(worker.replay_metadata(report, 300.2)["replayHeatmap"]["available"])
            mismatch = worker.replay_metadata(report, 400.0)["replayHeatmap"]
            self.assertFalse(mismatch["available"])
            self.assertEqual(mismatch["markers"], [])
            self.assertEqual(worker.replay_metadata(Path(tmp)/"missing.json", 300.0), {})
            report.write_text(json.dumps(dict(languageEvidence={})), encoding="utf-8")
            self.assertEqual(worker.replay_metadata(report, 300.0), {})   # older downloads: nothing to add
        key = self.route.rsplit("/", 1)[1]
        with database() as db:
            db.execute("INSERT INTO asset_metadata VALUES(?,?,?)", ("a.mp4", key, json.dumps(dict(duration=300.0, replayHeatmap=heat))))
            db.execute("INSERT INTO asset_metadata VALUES(?,?,?)", ("b.mp4", key, json.dumps(dict(duration=300.0, replayHeatmap=mismatch))))
        self.assertEqual(worker.saved_heatmap(key, "a.mp4")["markers"], heat["markers"])
        self.assertIsNone(worker.saved_heatmap(key, "b.mp4"))
        self.assertIsNone(worker.saved_heatmap(key, "c.mp4"))

    def test_the_local_route_asks_the_local_model_and_never_gemini(self):
        commands = []

        def stage(key, command, log, *rest):
            commands.append(command)
            output = Path(command[command.index("--output")+1])
            if command[3] == "transcript":
                output.write_text(json.dumps({"source": {"sha256": "x"}, "coverage": {"unread": []}, "segments": [],
                                              "language": "en"}), encoding="utf-8")
            else:
                output.write_text(json.dumps({"complete": True, "requests": {"waiting": 0, "reused": 0}, "windows": [{}],
                                              "limits": {"count": 3}, "origin": {"kind": "local-ai"}, "recommendations": [
                    dict(rank=1, title="Local pick", reason="r", score=70, startSeconds=10.0, endSeconds=40.0, startRow="r00002",
                         endRow="r00007", measuredEdges=False, topic="t", text="x", source="local-ai", narrativeFlags=[])]}),
                    encoding="utf-8")
            return 0
        with patch("studio.api.local_selector_status", return_value=dict(configured=True, ready=True, detail="ok")):
            self.assertEqual(self.client.post(self.route+"/transcript-highlights", json={"consent": True, "selector": "local"}).status_code, 202)
        with patch("studio.worker.supervise", side_effect=stage), patch("studio.worker.caption_track", return_value=None), patch("studio.worker.project_captions", return_value=[]):
            from studio.worker import claim, execute
            execute(claim())
        highlights = commands[-1]
        self.assertIn("--local", highlights)
        self.assertNotIn("--live", highlights)
        summary = self.client.get(self.route).json()
        self.assertEqual(summary["jobs"][0]["state"], "completed", summary["jobs"][0])
        self.assertTrue(summary["jobs"][0]["detail"].startswith("Local AI highlights (experimental)"))
        self.assertEqual(summary["clips"][0]["candidate"]["selectionSource"], "local-ai")


if __name__ == "__main__":
    unittest.main()


class StudioConstructionTests(StudioLocalSelectorTests):
    """Sprint 13 hybrid route: nominations seed local clip building; uncertain clips are listed for review, not verified."""

    def test_rule_nominations_are_built_locally_and_listed_with_their_status(self):
        with patch("engine.routing.client", side_effect=AssertionError("provider reached")):
            job = self.client.post(self.route+"/transcript-highlights", json={"consent": True, "selector": "deterministic", "buildClips": True})
            self.assertEqual(job.status_code, 202, job.text)
            work(once=True)
        summary = self.client.get(self.route).json()
        status = summary["jobs"][0]
        self.assertIn(status["state"], ("completed", "failed"), status)
        if status["state"] == "failed":
            # A no-model run of rule nominations may find nothing it can build; it must say why instead of inventing clips.
            self.assertIn("No complete clip could be built", status["detail"])
            return
        self.assertIn("with local clip building", status["detail"])
        self.assertIn("for your review", status["detail"])
        self.assertTrue(summary["clips"])
        for clip in summary["clips"]:
            candidate = clip["candidate"]
            self.assertEqual(candidate["generationOrigin"], "local-construction")
            self.assertIn(candidate["editorialStatus"], ("recommended", "review"))
            self.assertNotIn("editorialScore", candidate)
            if candidate["editorialStatus"] == "review":
                # Rule nominations are not a language model's judgement: never recommended without a check.
                self.assertIn("not checked by a language model", candidate["editorialConcerns"])

    def test_construction_is_off_unless_asked(self):
        with patch("engine.routing.client", side_effect=AssertionError("provider reached")):
            self.client.post(self.route+"/transcript-highlights", json={"consent": True, "selector": "deterministic"})
            work(once=True)
        for clip in self.client.get(self.route).json()["clips"]:
            self.assertNotIn("editorialStatus", clip["candidate"])
