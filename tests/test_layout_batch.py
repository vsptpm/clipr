"""RFM-012/RFM-013: recalculating Automatic framing and batch layout controls. Only cut layouts change: cut times,
captions, decisions and exports are kept; Automatic is planned per clip and shot, never copied; no transcript,
analysis or provider request."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

CUE = [dict(start=10.0, end=12.0, text="മന്നാൻ സമുദായത്തിന്റെ")]


class LayoutBatchTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.env = patch.dict(os.environ, {"CLIPR_STUDIO_DIR": str(Path(self.folder.name)/"studio"),
                                           "CLIPR_STATE_DIR": str(Path(self.folder.name)/"ai"), "GEMINI_API_KEY": ""})
        self.env.start()
        from studio.api import app, database
        from studio.store import record_candidates, root
        self.database, self.root, self.record = database, root, record_candidates
        self.client = TestClient(app).__enter__()
        self.project = self.make_project()
        self.other = self.make_project()

    def make_project(self):
        project = self.client.post("/api/projects", json=dict(url="", title="p", duration=600,
                                                               config={"count": 3, "language": "ml", "caption": "minimal"})).json()
        key = project["id"]
        folder = self.root()/"assets"/key
        folder.mkdir(parents=True)
        (folder/"s.mp4").write_bytes(b"x")
        with self.database() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("UPDATE projects SET source='s.mp4' WHERE id=?", (key,))
            with patch("studio.store.story_mapping") as mapping:
                mapping.return_value.describe.return_value = {}
                self.record(db, key, dict(videoId=project["video"], clips=[
                    dict(title="Highlight", startSeconds=100.0, endSeconds=130.0, captions=[])], stories=[
                    dict(title="Story", segments=[
                        dict(id="s1", sourceVideoId=project["video"], startSeconds=10.0, endSeconds=14.0, captions=CUE),
                        dict(id="s2", sourceVideoId=project["video"], startSeconds=20.0, endSeconds=24.0,
                             framing={"mode": "center", "centre": .3}),
                        dict(id="s3", sourceVideoId=project["video"], startSeconds=40.0, endSeconds=44.0)])]))
        return project

    def tearDown(self):
        self.client.__exit__(None, None, None)
        self.env.stop()
        self.folder.cleanup()

    def clips(self, project=None):
        with self.database() as db:
            rows = db.execute("SELECT * FROM clips WHERE project=? ORDER BY rowid", ((project or self.project)["id"],)).fetchall()
            return [dict(row, edit=json.loads(row["edit"])) for row in rows]

    def story(self, project=None):
        return next(clip for clip in self.clips(project) if "segments" in clip["edit"])

    def apply(self, **body):
        return self.client.post(f"/api/projects/{self.project['id']}/layout/apply", json=body)

    def test_dry_run_counts_and_changes_nothing(self):
        before = self.clips()
        result = self.apply(layout="fit")
        self.assertEqual(result.status_code, 200, result.text)
        counts = result.json()
        self.assertEqual((counts["clips"], counts["cuts"], counts["keptManual"], counts["considered"], counts["applied"]),
                         (2, 3, 1, 2, False), "highlight + two Automatic story cuts; the hand-chosen centre crop is kept")
        self.assertEqual(self.clips(), before)
        self.assertEqual(self.apply(layout="fit", replaceManual=True).json()["cuts"], 4)

    def test_apply_keeps_manual_layouts_times_captions_decision_and_export(self):
        story = self.story()
        with self.database() as db:
            db.execute("UPDATE clips SET decision='approved', media='run-1/clip-01.mp4' WHERE id=?", (story["id"],))
        result = self.apply(layout="fit", dryRun=False)
        self.assertEqual(result.status_code, 200, result.text)
        self.assertTrue(result.json()["applied"])
        after = self.story()
        self.assertEqual([cut["framing"] for cut in after["edit"]["segments"]],
                         [{"mode": "fit"}, {"mode": "center", "centre": .3}, {"mode": "fit"}])
        for old, new in zip(story["edit"]["segments"], after["edit"]["segments"]):
            self.assertEqual({k: v for k, v in old.items() if k != "framing"}, {k: v for k, v in new.items() if k != "framing"})
        self.assertEqual(after["edit"]["segments"][0]["captions"], CUE)
        self.assertEqual((after["decision"], after["media"]), ("approved", "run-1/clip-01.mp4"), "decision and export kept")
        self.assertEqual(after["revision"], story["revision"]+1)
        listed = {c["id"]: c for c in self.client.get(f"/api/projects/{self.project['id']}").json()["clips"]}
        self.assertTrue(listed[story["id"]]["exportLayoutStale"])
        self.assertTrue(listed[story["id"]]["hasMedia"], "the export stays linked")
        with self.database() as db:
            db.execute("UPDATE clips SET media='run-2/clip-01.mp4' WHERE id=?", (story["id"],))
        listed = {c["id"]: c for c in self.client.get(f"/api/projects/{self.project['id']}").json()["clips"]}
        self.assertFalse(listed[story["id"]]["exportLayoutStale"], "a new export clears the mark")

    def test_replace_manual_and_automatic_is_never_copied_as_coordinates(self):
        with self.database() as db:
            story = self.story()
            edit = story["edit"]
            edit["segments"][0]["framing"] = {"mode": "track", "keyframes": [[0, .4]]}
            db.execute("UPDATE clips SET edit=? WHERE id=?", (json.dumps(edit), story["id"]))
        self.apply(layout="auto", replaceManual=True, dryRun=False)
        frames = [cut["framing"] for cut in self.story()["edit"]["segments"]]
        self.assertEqual(frames, [{"mode": "auto"}]*3)

    def test_one_clip_only_and_other_projects_untouched(self):
        story = self.story()
        result = self.apply(layout="split", clip=story["id"], dryRun=False).json()
        self.assertEqual(result["clipIds"], [story["id"]])
        highlight = next(c for c in self.clips() if c["id"] != story["id"])
        self.assertEqual(highlight["edit"]["framing"], {"mode": "auto"})
        self.assertEqual(self.story(self.other)["edit"]["segments"][0]["framing"], {"mode": "auto"})
        foreign = self.story(self.other)["id"]
        self.assertEqual(self.apply(layout="fit", clip=foreign).status_code, 404)
        self.assertEqual(self.apply(layout="sideways").status_code, 422)

    def test_recalculate_plans_each_clip_on_its_own_without_changing_timelines(self):
        before = self.clips()
        seen = []

        def decide(source, meta, clip, *args):
            seen.append(clip["startSeconds"])
            return {"mode": "track", "keyframes": [[0, .5]]}, None, {}
        with patch("studio.api.probe", return_value={"duration": 600}), patch("studio.api.validate"), \
             patch("engine.project.automatic_framing", side_effect=decide):
            result = self.client.post(f"/api/projects/{self.project['id']}/layout/recalculate")
            self.assertEqual(result.status_code, 200, result.text)
            self.assertEqual((result.json()["clips"], result.json()["cuts"], result.json()["failed"]), (2, 3, []))
            self.assertEqual(sorted(seen), [10.0, 40.0, 100.0], "every Automatic cut planned from its own times")
            self.client.post(f"/api/projects/{self.project['id']}/layout/recalculate")
        self.assertEqual(len(seen), 6, "recalculating reads the faces again rather than reusing the earlier result")
        self.assertEqual(self.clips(), before, "timelines, decisions and exports unchanged")
        with self.database() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM jobs").fetchone()[0], 0, "no transcription or analysis job")
            self.assertGreater(db.execute("SELECT COUNT(*) FROM layout_plans WHERE project=?", (self.project["id"],)).fetchone()[0], 0)

    def test_layout_plan_refresh_recalculates_one_segment(self):
        story = self.story()["edit"]
        calls = []
        with patch("studio.api.probe", return_value={"duration": 600}), patch("studio.api.validate"), \
             patch("engine.project.automatic_framing", side_effect=lambda *a: calls.append(1) or ({"mode": "fit"}, None, {})):
            url = f"/api/projects/{self.project['id']}/layout-plan"
            self.client.post(url, json=story)
            self.client.post(url, json=story)
            self.assertEqual(len(calls), 2, "the same cuts are answered from memory")
            one = {**story, "segments": [story["segments"][0]]}
            self.assertEqual(sorted(self.client.post(url+"?refresh=true", json=one).json()["plans"]), ["s1"])
        self.assertEqual(len(calls), 3)

    def test_default_layout_applies_to_new_clips_only(self):
        self.assertEqual(self.client.get("/api/settings/layout").json(), {"defaultLayout": "auto"})
        self.assertEqual(self.client.put("/api/settings/layout", json={"layout": "fit"}).json(), {"defaultLayout": "fit"})
        self.assertEqual(self.client.put("/api/settings/layout", json={"layout": "nope"}).status_code, 422)
        self.assertEqual(self.story()["edit"]["segments"][0]["framing"], {"mode": "auto"}, "existing clips keep theirs")
        fresh = self.make_project()
        cuts = self.story(fresh)["edit"]["segments"]
        self.assertEqual([cut["framing"] for cut in cuts], [{"mode": "fit"}, {"mode": "center", "centre": .3}, {"mode": "fit"}])

    def test_project_with_an_outdated_export_can_be_deleted(self):
        story = self.story()
        with self.database() as db:
            db.execute("UPDATE clips SET media='run-1/clip-01.mp4' WHERE id=?", (story["id"],))
        self.apply(layout="fit", dryRun=False)
        with self.database() as db:            # INF-020: the engine identity recorded for the export
            db.execute("INSERT INTO export_identity VALUES(?,?,?,?,?,?,?,?,?)",
                       (story["id"], "run-1/clip-01.mp4", "dev", "rc", "abc", "c"*64, "/release", "/python", 0))
        listed = {c["id"]: c for c in self.client.get(f"/api/projects/{self.project['id']}").json()["clips"]}
        self.assertEqual(listed[story["id"]]["exportEngine"]["environment"], "dev")
        self.assertEqual(self.client.delete(f"/api/projects/{self.project['id']}").status_code, 200)
        with self.database() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM export_outdated").fetchone()[0], 0)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM export_identity").fetchone()[0], 0)


if __name__ == "__main__":
    unittest.main()
