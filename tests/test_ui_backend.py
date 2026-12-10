"""Sprint 16 UI facts from the API: measured job progress, dashboard counts, source file and reveal (UIX-016/017/019)."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from studio.store import job_progress


def ev(stage, at, detail=""):
    return {"stage": stage, "at": at, "detail": detail}


class JobProgressTests(unittest.TestCase):
    def test_parts_give_a_percentage_and_an_estimate_only_after_two_parts(self):
        events = [ev("queued", 0), ev("building-transcript", 10), ev("building-transcript", 20, "Transcript: 1 of 4 parts done")]
        one = job_progress(events, "running", now=30)
        self.assertEqual(one["units"], {"label": "Transcript", "done": 1, "total": 4, "unit": "parts"})
        self.assertEqual(one["percent"], 25.0)
        self.assertIsNone(one["remainingSeconds"], "one part is not enough to estimate")
        self.assertEqual(one["elapsedSeconds"], 20)
        two = job_progress(events+[ev("building-transcript", 50, "Transcript: 2 of 4 parts done")], "running", now=50)
        self.assertEqual(two["remainingSeconds"], 40)   # 40 s for 2 parts, 2 parts left

    def test_stages_are_ordered_with_times_and_units_follow_the_current_stage(self):
        events = [ev("queued", 0), ev("building-transcript", 1), ev("building-transcript", 5, "Transcript: 4 of 4 parts done"),
                  ev("finding-highlights", 9, "Reading the transcript in parts")]
        value = job_progress(events, "running", now=12)
        self.assertEqual([s["stage"] for s in value["stages"]], ["building-transcript", "finding-highlights"])
        self.assertEqual(value["stages"][0]["endedAt"], 9)
        self.assertIsNone(value["units"], "the new stage has no measure yet: indeterminate, not 100%")
        self.assertIsNone(value["percent"])

    def test_download_reports_bytes_and_speed_but_no_percentage(self):
        events = [ev("downloading-source", 0), ev("downloading-source", 2, "Downloading source · 10.0 MiB staged"),
                  ev("downloading-source", 4, "Downloading source · 14.0 MiB staged")]
        value = job_progress(events, "running", now=5)
        self.assertEqual(value["stagedBytes"], 14*2**20)
        self.assertEqual(value["bytesPerSecond"], 2*2**20)
        self.assertIsNone(value["percent"], "total size unknown")

    def test_finished_job_keeps_its_elapsed_time_and_reports_reuse(self):
        events = [ev("finding-highlights", 0), ev("completed", 30, "Local AI highlights · 9 parts read, 3 reused")]
        value = job_progress(events, "completed", now=500)
        self.assertEqual(value["elapsedSeconds"], 30)
        self.assertEqual(value["reused"], 3)
        self.assertIsNone(value["bytesPerSecond"])

    def test_queued_job_has_not_started(self):
        value = job_progress([ev("queued", 0)], "queued", now=9)
        self.assertIsNone(value["startedAt"])
        self.assertIsNone(value["elapsedSeconds"])


class ProjectFactsTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.env = patch.dict(os.environ, {"CLIPR_STUDIO_DIR": str(Path(self.folder.name)/"studio"),
                                           "CLIPR_STATE_DIR": str(Path(self.folder.name)/"ai"), "GEMINI_API_KEY": ""})
        self.env.start()
        from studio.api import app, database
        from studio.store import root
        self.database, self.root = database, root
        self.client = TestClient(app).__enter__()
        self.project = self.client.post("/api/projects", json=dict(url="", title="p", duration=60, config={"count": 3})).json()

    def tearDown(self):
        self.client.__exit__(None, None, None)
        self.env.stop()
        self.folder.cleanup()

    def test_summary_counts_and_update_time_without_scores(self):
        row = next(p for p in self.client.get("/api/projects").json() if p["id"] == self.project["id"])
        self.assertEqual(row["clipCounts"], {"review": 0, "approved": 0, "exported": 0})
        self.assertGreaterEqual(row["updated"], row["created"])
        self.assertFalse(row["activeJob"])
        self.assertNotIn("score", str(row).lower())

    def test_source_file_size_and_reveal(self):
        key = self.project["id"]
        self.assertIsNone(self.client.get(f"/api/projects/{key}").json()["sourceFile"])
        self.assertEqual(self.client.post(f"/api/projects/{key}/source/reveal").status_code, 404)
        folder = self.root()/"assets"/key
        folder.mkdir(parents=True)
        (folder/"s.mp4").write_bytes(b"x"*1234)
        with self.database() as db:
            db.execute("UPDATE projects SET source='s.mp4' WHERE id=?", (key,))
        self.assertEqual(self.client.get(f"/api/projects/{key}").json()["sourceFile"], {"name": "s.mp4", "bytes": 1234})
        with patch("subprocess.Popen") as popen:
            result = self.client.post(f"/api/projects/{key}/source/reveal")
        self.assertEqual(result.status_code, 200)
        command = popen.call_args.args[0]
        self.assertIsInstance(command, list, "arguments as a list")
        self.assertTrue(command[-1].endswith("s.mp4") or command[-1].endswith(key))

    def test_clip_poster_is_a_cached_frame_of_the_first_cut(self):
        import shutil
        import subprocess
        if not shutil.which("ffmpeg"):
            self.skipTest("ffmpeg not on PATH")
        key = self.project["id"]
        folder = self.root()/"assets"/key
        folder.mkdir(parents=True)
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i", "color=c=red:s=160x90:r=10:d=20",
                        "-pix_fmt", "yuv420p", str(folder/"s.mp4")], check=True)
        before = (folder/"s.mp4").read_bytes()
        with self.database() as db:
            db.execute("UPDATE projects SET source='s.mp4', duration=20 WHERE id=?", (key,))
        self.assertEqual(self.client.post(f"/api/projects/{key}/manual-clips",
                                          json={"title": "c", "startSeconds": 4, "endSeconds": 10}).status_code, 201)
        clip = self.client.get(f"/api/projects/{key}").json()["clips"][0]["id"]
        first = self.client.get(f"/api/clips/{clip}/poster")
        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.headers["content-type"], "image/jpeg")
        self.assertEqual(len(list((folder/"posters").glob(f"{clip}-*.jpg"))), 1)
        self.assertEqual(self.client.get(f"/api/clips/{clip}/poster").content, first.content, "cached")
        self.assertEqual((folder/"s.mp4").read_bytes(), before, "source unchanged")


if __name__ == "__main__":
    unittest.main()
