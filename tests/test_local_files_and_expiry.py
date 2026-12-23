"""Local-files-only mode (DSC-012) and the expiry of live API test evidence (DSC-011). No network access."""
import datetime
import json
import os
import sqlite3
import sys
import tempfile
import time
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient


class LocalFilesOnlyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        env = patch.dict(os.environ, {"CLIPR_STUDIO_DIR": self.temp.name, "CLIPR_LOCAL_FILES_ONLY": "",
                                      "CLIPR_YOUTUBE_API_KEY": "AIzaTEST-not-real", "CLIPR_YOUTUBE_MOCK": "",
                                      "CLIPR_DISCOVER_LIVE": "1"})
        env.start()
        self.addCleanup(env.stop)
        from studio.api import app
        self.client = TestClient(app)
        self.youtube = self.client.post("/api/projects", json={"url": "https://youtu.be/OHOpb2fS-cM",
                                                               "duration": 600}).json()

    def test_off_by_default(self):
        from studio import discover, local_files
        self.assertFalse(local_files.enabled())
        self.assertTrue(discover.live_enabled())
        with patch("studio.api.public_metadata", return_value=dict(videoId="OHOpb2fS-cM", title="T")) as lookup:
            self.assertEqual(self.client.get("/api/youtube/metadata", params={"url": "https://youtu.be/OHOpb2fS-cM"})
                             .status_code, 200)
        lookup.assert_called_once()

    def test_refuses_every_non_api_youtube_route(self):
        from studio import discover, local_files
        with patch.dict(os.environ, {"CLIPR_LOCAL_FILES_ONLY": "1"}), \
                patch("studio.api.public_metadata", side_effect=AssertionError("oEmbed called")), \
                patch("studio.api.lookup_language_metadata", side_effect=AssertionError("yt-dlp called")):
            url = {"url": "https://youtu.be/OHOpb2fS-cM"}
            refused = [
                self.client.post("/api/projects", json={**url, "duration": 600}),
                self.client.get("/api/youtube/metadata", params=url),
                self.client.get("/api/youtube/language", params=url),
                self.client.post(f"/api/projects/{self.youtube['id']}/download", json={"height": 720, "rights": True}),
                self.client.post(f"/api/projects/{self.youtube['id']}/analysis", json={"consent": True}),
            ]
            for response in refused:
                self.assertEqual(response.status_code, 403, response.text)
                self.assertEqual(response.json()["detail"], local_files.REASON)
            local = self.client.post("/api/projects", json={"url": "", "duration": 600, "title": "Recording"})
            self.assertEqual(local.status_code, 201, local.text)            # local recordings still work
            self.assertFalse(discover.live_enabled())                        # Discover live stays off too

    def test_worker_refuses_jobs_queued_before_the_switch(self):
        from engine.workspace import ResourceLimit
        from studio import local_files, worker
        for kind in ("source-download", "analysis"):
            with patch.dict(os.environ, {"CLIPR_LOCAL_FILES_ONLY": "1"}):
                with self.assertRaises(ResourceLimit) as caught:
                    worker.execute(dict(id="job", kind=kind, project=self.youtube["id"], payload="{}"))
            self.assertEqual(str(caught.exception), local_files.REASON)


class ExpiryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.project = Path(self.temp.name)/"project"
        self.base = self.project/"storage"/"validation"
        (self.base/"sprint32"/"live").mkdir(parents=True)
        (self.base/"sprint32"/"live"/"search.json").write_text("{}")
        (self.base/"sprint32"/"live-ui.log").write_text("x")
        self.evidence = (("storage/validation/sprint32/live", "2027-01-09", "answers"),
                         ("storage/validation/sprint32/live-ui.log", "2027-01-09", "log"))

    def run_expiry(self, day, evidence=None, stores=()):
        from studio import expiry
        return expiry.run(self.project, today=datetime.date.fromisoformat(day), evidence=evidence or self.evidence,
                          stores=stores)

    def test_kept_until_due_then_deleted_and_logged(self):
        self.assertEqual(self.run_expiry("2027-01-08"), [])
        self.assertTrue((self.base/"sprint32"/"live"/"search.json").exists())
        report = self.run_expiry("2027-01-09")
        self.assertEqual(len(report), 2, report)
        self.assertFalse((self.base/"sprint32"/"live").exists())
        self.assertFalse((self.base/"sprint32"/"live-ui.log").exists())
        self.assertIn("deleted storage/validation/sprint32/live", (self.base/"expiry-log.txt").read_text())
        self.assertEqual(self.run_expiry("2027-02-01"), [])                  # nothing left; runs again quietly

    def test_registry_matches_the_live_check_deadline(self):
        from studio import expiry
        deadline = datetime.date.fromisoformat(expiry.LIVE_CHECK_DEADLINE)
        self.assertEqual(deadline, datetime.date(2027, 1, 10))
        for path, expires, _ in expiry.EVIDENCE:
            self.assertTrue(path.startswith("storage/validation/"))
            self.assertLess(datetime.date.fromisoformat(expires), deadline)

    def test_refuses_paths_outside_validation_and_links(self):
        outside = self.project/"storage"/"studio"
        outside.mkdir(parents=True)
        (outside/"studio.sqlite3").write_text("owner data")
        target = Path(self.temp.name)/"elsewhere"
        target.mkdir()
        (target/"keep.txt").write_text("keep")
        try:
            (self.base/"link").symlink_to(target)
            (self.base/"linkdir").symlink_to(target, target_is_directory=True)
        except OSError as exc:
            if sys.platform != "win32" or getattr(exc, "winerror", None) != 1314:
                raise
            # TST-013: only this case is skipped; a Windows account that may create links still runs the test.
            self.skipTest("Windows: this account lacks the privilege to create symbolic links (WinError 1314); "
                          "the refusal of links cannot be set up")
        report = self.run_expiry("2027-01-09", evidence=(
            ("storage/studio", "2027-01-01", "owner projects"),
            ("storage/validation/../studio/studio.sqlite3", "2027-01-01", "escape"),
            ("storage/validation/link", "2027-01-01", "link"),
            ("storage/validation/linkdir/keep.txt", "2027-01-01", "through a link"),
            (str(outside), "2027-01-01", "absolute"),
        ))
        self.assertEqual(len(report), 5, report)
        self.assertTrue(all(line.startswith("refused") for line in report), report)
        self.assertTrue((outside/"studio.sqlite3").exists())
        self.assertTrue((target/"keep.txt").exists())

    def test_purges_saved_youtube_items_older_than_thirty_days_from_listed_stores(self):
        from studio import discover
        store = self.project/"storage"/"dev"/"studio"/"discover.sqlite3"
        store.parent.mkdir(parents=True)
        with patch.dict(os.environ, {"CLIPR_STUDIO_DIR": str(store.parent)}):
            with discover.closing(discover._db()) as db:
                old, recent = time.time()-31*86400, time.time()-86400
                db.execute("INSERT INTO watch VALUES ('aaaaaaaaaaa', ?, 'my note', 0, '{}', ?)", (old, old))
                db.execute("INSERT INTO watch VALUES ('bbbbbbbbbbb', ?, '', 0, '{}', ?)", (recent, recent))
                db.commit()
        report = self.run_expiry("2026-12-20", evidence=(), stores=("storage/dev/studio/discover.sqlite3",))
        self.assertEqual(len(report), 1, report)
        with closing(sqlite3.connect(store)) as db:     # closed, so Windows can remove the temporary folder
            self.assertEqual([row[0] for row in db.execute("SELECT video FROM watch")], ["bbbbbbbbbbb"])
            self.assertEqual([row[0] for row in db.execute("SELECT text FROM notes")], ["my note"])


if __name__ == "__main__":
    unittest.main()
