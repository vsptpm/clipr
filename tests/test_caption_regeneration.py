"""CAP-016: existing clips rebuild their captions from the stored transcript as two-line screens, without analysis."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from engine import caption_screens as cs
from engine.caption_styles import settings

TEXT = ("ഡാനി ചാച്ചൻ പാത്രം വാങ്ങിച്ചിട്ട് ഞാൻ പറഞ്ഞു അപ്പൊ അമ്മയൊക്കെ ഒരു ലോഡ് പാത്രം വാങ്ങിച്ച് ഞങ്ങക്ക് "
        "തന്നേച്ചു ഇവിടന്നപ്പോ ഡാനി ചാച്ചൻ ചോയിക്കണ ഇതെന്തിന് വാങ്ങിച്ചിട്ട് വന്ന്")


class CaptionRegenerationTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.env = patch.dict(os.environ, {"CLIPR_STUDIO_DIR": str(Path(self.folder.name)/"studio"),
                                           "CLIPR_STATE_DIR": str(Path(self.folder.name)/"ai"), "GEMINI_API_KEY": ""})
        self.env.start()
        from studio.api import app, database
        from studio.store import enqueue, record_candidates, root, transition
        self.client = TestClient(app).__enter__()
        project = self.client.post("/api/projects", json=dict(url="", title="ml", duration=60,
                                                               config={"count": 3, "language": "ml", "language_choice": "ml", "caption": "minimal"})).json()
        self.project = project
        with database() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT source,subtitles FROM projects WHERE id=?", (project["id"],)).fetchone()
            job = enqueue(db, project["id"], "transcript-highlights", dict(source=row["source"], subtitles=row["subtitles"],
                                                                           config={"language": "ml"}))
            transition(db, job, "completed", "completed")
            folder = root()/"jobs"/job
            folder.mkdir(parents=True)
            (folder/"transcript.json").write_text(json.dumps({"version": "transcript-v1", "segments": [
                dict(start=10.0, end=22.0, text=TEXT), dict(start=30.0, end=34.0, text="ശരി")]}, ensure_ascii=False), encoding="utf-8")
            long_cue = [dict(start=10.0, end=22.0, text=TEXT)]
            record_candidates(db, project["id"], dict(videoId=project["video"], clips=[], stories=[
                dict(title="Story", segments=[dict(id="s1", sourceVideoId=project["video"], startSeconds=10.0, endSeconds=22.0, captions=long_cue),
                                              dict(id="s2", sourceVideoId=project["video"], startSeconds=40.0, endSeconds=45.0, captionsEnabled=False)])]))
        self.clip = self.client.get("/api/projects/"+project["id"]).json()["clips"][0]

    def tearDown(self):
        self.client.__exit__(None, None, None)
        self.env.stop()
        self.folder.cleanup()

    def test_a_long_saved_cue_is_rebuilt_as_estimated_two_line_screens(self):
        answer = self.client.post(f"/api/clips/{self.clip['id']}/captions", json={})
        self.assertEqual(answer.status_code, 200, answer.text)
        self.assertEqual(answer.json()["timing"], ["estimated"])
        clip = self.client.get("/api/projects/"+self.project["id"]).json()["clips"][0]
        first, silent = clip["timeline"]["segments"]
        self.assertGreater(len(first["captions"]), 2)
        self.assertEqual([w for cue in first["captions"] for w in cue["text"].split()], TEXT.split())
        # A Malayalam project's clips name their Malayalam font (CAP-023), so screens are fitted by measured widths.
        from engine import caption_metrics
        self.assertIn(first["captionAppearance"].get("malayalamFont"), ("noto", "sangam"))
        rule = caption_metrics.fit(settings(first["captionAppearance"]))
        self.assertTrue(rule.measured)
        self.assertTrue(all(cs.fits(cue["text"].split(), rule.limit, rule.width) for cue in first["captions"]))
        self.assertTrue(all(10.0 <= cue["start"] < cue["end"] <= 22.0 for cue in first["captions"]), "inside the cut's source interval")
        self.assertNotIn("captions", silent, "a cut with captions off stays without captions")
        self.assertGreater(clip["revision"], self.clip["revision"])

    def test_edited_captions_are_kept_unless_the_user_asks(self):
        timeline = self.clip["timeline"]
        timeline["segments"][0]["captions"] = [dict(start=10.0, end=22.0, text="എന്റെ തിരുത്ത്")]
        saved = self.client.patch(f"/api/clips/{self.clip['id']}", json=dict(decision="pending", revision=self.clip["revision"], timeline=timeline))
        self.assertEqual(saved.status_code, 200, saved.text)
        refused = self.client.post(f"/api/clips/{self.clip['id']}/captions", json={})
        self.assertEqual(refused.status_code, 409)
        kept = self.client.get("/api/projects/"+self.project["id"]).json()["clips"][0]["timeline"]["segments"][0]["captions"]
        self.assertEqual([c["text"] for c in kept], ["എന്റെ തിരുത്ത്"])
        replaced = self.client.post(f"/api/clips/{self.clip['id']}/captions", json={"replaceEdited": True})
        self.assertEqual(replaced.status_code, 200, replaced.text)
        again = self.client.post(f"/api/clips/{self.clip['id']}/captions", json={})
        self.assertEqual(again.status_code, 200, "regenerated captions are the new unedited baseline")


if __name__ == "__main__":
    unittest.main()
