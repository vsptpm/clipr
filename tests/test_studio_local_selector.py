"""EDT-014: Studio's transcript highlights chosen on this computer, by the local model or the no-model rule. No provider."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from studio.api import app
from studio.worker import work

stamp = lambda t: f"00:{int(t)//60:02d}:{int(t)%60:02d},{int(t*1000)%1000:03d}"
CUES = "".join(f"{n+1}\n{stamp(n*5)} --> {stamp(n*5+4.5)}\nSentence number {n} talks about topic {n % 7} here.\n\n" for n in range(60))


class StudioLocalSelectorTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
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
