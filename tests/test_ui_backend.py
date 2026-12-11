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

    def test_download_with_an_exact_total_gives_a_percentage_and_an_estimate(self):
        events = [ev("downloading-source", 0), ev("downloading-source", 2, "Downloading source · 0.0 MiB staged"),
                  ev("downloading-source", 4, "Downloaded: 20.0 of 80.0 MiB")]
        one = job_progress(events, "running", now=5)
        self.assertEqual(one["units"], {"label": "Downloaded", "done": 20.0, "total": 80.0, "unit": "MiB"})
        self.assertEqual(one["percent"], 25.0)
        self.assertEqual(one["stagedBytes"], 20*2**20)
        self.assertIsNone(one["remainingSeconds"], "one measurement is not a rate")
        two = job_progress(events+[ev("downloading-source", 6, "Downloaded: 40.0 of 80.0 MiB")], "running", now=7)
        self.assertEqual(two["percent"], 50.0)
        self.assertEqual(two["bytesPerSecond"], 10*2**20)
        self.assertEqual(two["remainingSeconds"], 4)    # 20 MiB in 2 s, 40 MiB left

    def test_export_reports_rendered_time_against_the_planned_length(self):
        events = [ev("rendering-media", 0), ev("rendering-media", 1, "Preparing the export")]
        self.assertIsNone(job_progress(events, "running", now=2)["percent"], "no measure before the encode")
        events += [ev("rendering-media", 6, "Rendered: 14.0 of 56.0 s"), ev("rendering-media", 8, "Rendered: 28.0 of 56.0 s")]
        value = job_progress(events, "running", now=9)
        self.assertEqual(value["units"]["unit"], "seconds")
        self.assertEqual(value["percent"], 50.0)
        self.assertEqual(value["remainingSeconds"], 4)
        self.assertIsNone(value["stagedBytes"])
        checking = job_progress(events+[ev("rendering-media", 12, "Checking the export")], "running", now=13)
        self.assertEqual(checking["percent"], 50.0, "the last measurement stands; nothing is invented after it")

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


class MeasuredSourcesTests(unittest.TestCase):
    """Where the measurements come from: the downloader's exact sizes and FFmpeg's progress file."""

    def test_render_progress_reads_ffmpeg_output_time(self):
        from studio.worker import render_progress
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"render-progress.txt"
            self.assertEqual(render_progress(path), "Preparing the export")
            Path(str(path)+".json").write_text('{"expectedSeconds": 56.5}')
            self.assertEqual(render_progress(path), "Rendered: 0.0 of 56.5 s")
            path.write_text("frame=1\nout_time_us=N/A\nprogress=continue\nframe=300\nout_time_us=10000000\nprogress=continue\n")
            self.assertEqual(render_progress(path), "Rendered: 10.0 of 56.5 s")
            path.write_text(path.read_text()+"out_time_us=56500000\nprogress=end\n")
            self.assertEqual(render_progress(path), "Checking the export")

    def test_progress_arguments_only_when_studio_asks(self):
        from engine.media import progress_arguments
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {}, clear=False):
            os.environ.pop("CLIPR_RENDER_PROGRESS", None)
            self.assertEqual(progress_arguments(10), [])
            target = str(Path(folder)/"p.txt")
            os.environ["CLIPR_RENDER_PROGRESS"] = target
            self.assertEqual(progress_arguments(12.3456), ["-progress", target])
            self.assertEqual(Path(target+".json").read_text(), '{"expectedSeconds": 12.346}')

    def _download(self, sizes, events):
        from engine import download
        progress_files = []

        class Fake:
            def __init__(self, options):
                self.options = options
            def __enter__(self):
                return self
            def __exit__(self, *exc):
                return False
            def extract_info(self, url, download=False):
                info = {"id": "abcdefghijk", "duration": 60, "requested_formats": [{"filesize": s} for s in sizes]}
                if download:
                    target = Path(self.options["outtmpl"].replace("%(ext)s", "mp4"))
                    for state in events:
                        for hook in self.options["progress_hooks"]:
                            hook(state)
                        progress_files.append(progress.read_text() if progress.exists() else None)
                    target.write_bytes(b"x")
                return info

        with tempfile.TemporaryDirectory() as folder:
            progress = Path(folder)/"progress.json"
            with patch.object(download, "probe", return_value={"duration": 60, "height": 480, "hasAudio": True}), \
                 patch.object(download, "metadata_evidence", return_value=None), \
                 patch.object(download.time, "monotonic", side_effect=[float(i) for i in range(1000)]):
                download.acquire("https://www.youtube.com/watch?v=abcdefghijk", Path(folder)/"out.mp4", 60, "en", 480,
                                 rights=True, factory=Fake, progress=progress)
        return progress_files

    def test_download_writes_bytes_against_the_exact_total(self):
        states = [{"status": "downloading", "filename": "v", "downloaded_bytes": 300},
                  {"status": "finished", "filename": "v", "total_bytes": 600, "downloaded_bytes": 600},
                  {"status": "downloading", "filename": "a", "downloaded_bytes": 100}]
        files = self._download([600, 400], states)
        self.assertEqual(files[-1], '{"doneBytes": 700, "totalBytes": 1000}')

    def test_download_without_exact_sizes_writes_nothing(self):
        files = self._download([600, None], [{"status": "downloading", "filename": "v", "downloaded_bytes": 300}])
        self.assertEqual(files, [None], "an approximate or missing size is never a total")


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
        self.assertEqual(row["clipCounts"], {"review": 0, "approved": 0, "exported": 0, "undecided": 0, "rejected": 0})
        self.assertGreaterEqual(row["updated"], row["created"])
        self.assertFalse(row["activeJob"])
        self.assertNotIn("score", str(row).lower())

    def test_to_review_counts_only_undecided_clips_like_the_clip_list(self):
        # UIX-035: the dashboard said "8 to review" for a project whose clips were all approved or rejected.
        import json
        with self.database() as db:
            for index, decision in enumerate(("pending", "approved", "rejected", "pending")):
                status = "review" if index < 3 else "recommended"
                db.execute("INSERT INTO clips VALUES(?,?,?,?,?,1,NULL)", (f"c{index}", self.project["id"],
                           json.dumps(dict(title="t", startSeconds=0, endSeconds=5, editorialStatus=status)), "{}", decision))
        row = next(p for p in self.client.get("/api/projects").json() if p["id"] == self.project["id"])
        self.assertEqual(row["clipCounts"], {"review": 1, "approved": 1, "exported": 0, "undecided": 2, "rejected": 1})

    def _job(self, key, kind, state, created, payload=None):
        import json
        with self.database() as db:
            db.execute("INSERT INTO jobs VALUES(?,?,?,?,?,?,?,1,?)", (key, self.project["id"], kind, json.dumps(payload or {}),
                                                                      state, state, "detail", created))

    def _clip(self):
        import json
        with self.database() as db:
            db.execute("INSERT INTO clips VALUES('c1',?,?,'{}','pending',1,NULL)",
                       (self.project["id"], json.dumps(dict(title="t", startSeconds=0, endSeconds=5))))

    def _status(self):
        listed = next(p for p in self.client.get("/api/projects").json() if p["id"] == self.project["id"])
        detail = self.client.get(f"/api/projects/{self.project['id']}").json()
        self.assertEqual((listed["status"], listed["providerIssue"]), (detail["status"], detail["providerIssue"]))
        return listed

    def test_failed_gemini_analysis_after_rule_based_clips_is_not_a_failed_project(self):
        # Owner's fitness vlog: rule-based highlights made clips, then optional Gemini analysis failed with a 503.
        self._job("j1", "transcript-highlights", "completed", 1, dict(localOnly=False, selector="deterministic"))
        self._clip()
        self._job("j2", "analysis", "failed", 2)
        row = self._status()
        self.assertEqual(row["status"], {"state": "completed", "stage": "completed"})
        self.assertEqual(row["providerIssue"]["kind"], "analysis")
        self.assertIn("Gemini", row["providerIssue"]["message"])

    def test_only_failed_job_keeps_the_project_failed(self):
        self._job("j1", "analysis", "failed", 1)
        row = self._status()
        self.assertEqual(row["status"], {"state": "failed", "stage": "failed"})
        self.assertIsNone(row["providerIssue"])

    def test_failed_local_job_with_clips_still_reports_failed(self):
        # Only provider failures are set apart; a local failure is the project's own state.
        self._job("j1", "transcript-highlights", "completed", 1, dict(selector="deterministic"))
        self._clip()
        for index, selector in enumerate(("deterministic", "local", "editorial")):
            self._job(f"f{index}", "transcript-highlights", "failed", 2+index, dict(selector=selector))
            row = self._status()
            self.assertEqual(row["status"]["state"], "failed", selector)
            self.assertIsNone(row["providerIssue"], selector)

    def test_a_failed_or_cancelled_export_does_not_fail_a_usable_project(self):
        # UIX-053: the owner's push-day vlog showed "Failed" after one interrupted export, with analysis and clips intact.
        self._job("j1", "transcript-highlights", "completed", 1, dict(selector="smart"))
        self._clip()
        self._job("r1", "render", "completed", 2)
        for index, state in enumerate(("failed", "cancelled")):
            self._job(f"r{index+2}", "render", state, 3+index)
            row = self._status()
            self.assertEqual(row["status"], {"state": "completed", "stage": "completed"}, state)
            self.assertEqual(row["exportIssue"]["state"], state)
            self.assertIn("earlier exports are unaffected", row["exportIssue"]["message"])
            self.assertEqual(row["statusByArea"]["analysis"]["state"], "completed")
            self.assertEqual(row["statusByArea"]["export"]["state"], state)
            self.assertIsNone(row["statusByArea"]["source"])
        self._job("r9", "render", "running", 9)
        row = self._status()
        self.assertEqual(row["status"]["state"], "running", "an export in progress still shows as activity")
        self.assertIsNone(row["exportIssue"])

    def test_a_failed_analysis_still_fails_the_project_after_a_good_export(self):
        self._job("r1", "render", "completed", 1)
        self._job("j1", "transcript-highlights", "failed", 2, dict(selector="smart"))
        self.assertEqual(self._status()["status"]["state"], "failed")

    def test_a_finished_export_can_be_shown_in_the_file_manager(self):
        key = self.project["id"]
        with self.database() as db:
            db.execute("INSERT INTO clips(id,project,candidate,edit,decision,revision,media) VALUES('c1',?,'{}','{}','approved',1,NULL)", (key,))
        self.assertEqual(self.client.post("/api/clips/c1/media/reveal").status_code, 404, "no export yet")
        export = self.root()/"jobs"/"j1"/"run-1"/"clip-01.mp4"
        export.parent.mkdir(parents=True)
        export.write_bytes(b"mp4")
        with self.database() as db:
            db.execute("UPDATE clips SET media='j1/run-1/clip-01.mp4' WHERE id='c1'")
        with patch("subprocess.Popen") as popen:
            result = self.client.post("/api/clips/c1/media/reveal")
        self.assertEqual(result.status_code, 200)
        self.assertIsInstance(popen.call_args[0][0], list, "arguments as a list")
        self.assertEqual(popen.call_args[0][0][-1], str(export.resolve()))
        with self.database() as db:
            db.execute("UPDATE clips SET media='../assets/elsewhere.mp4' WHERE id='c1'")
        with patch("subprocess.Popen") as popen:
            self.assertEqual(self.client.post("/api/clips/c1/media/reveal").status_code, 404, "only files under jobs/")
            popen.assert_not_called()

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

    def test_layout_plan_previews_only_automatic_cuts_on_source_time(self):
        """UIX-029: the export's own decision, read-only; story keyframes and whole-picture ranges move to source time."""
        key = self.project["id"]
        folder = self.root()/"assets"/key
        folder.mkdir(parents=True)
        (folder/"s.mp4").write_bytes(b"x")
        with self.database() as db:
            db.execute("UPDATE projects SET source='s.mp4' WHERE id=?", (key,))
        decisions = {10.0: ({"mode": "track", "keyframes": [[0, .4], [2, .6]], "fitRanges": [[1, 2]]}, None, {}),
                     30.0: ({"mode": "fit"}, "Insufficient single-face coverage", {})}
        story = {"title": "s", "segments": [
            {"id": "a", "sourceVideoId": "local", "startSeconds": 10, "endSeconds": 14, "framing": {"mode": "auto"}},
            {"id": "b", "sourceVideoId": "local", "startSeconds": 20, "endSeconds": 24, "framing": {"mode": "fit"}},
            {"id": "c", "sourceVideoId": "local", "startSeconds": 30, "endSeconds": 34, "framing": {"mode": "auto"}}]}
        with patch("studio.api.probe", return_value={"duration": 60}), \
             patch("engine.project.automatic_framing", side_effect=lambda src, meta, clip, *a: decisions[clip["startSeconds"]]) as decide, \
             patch("studio.api.validate"):
            result = self.client.post(f"/api/projects/{key}/layout-plan", json=story)
        self.assertEqual(result.status_code, 200, result.text)
        plans = result.json()["plans"]
        self.assertEqual(sorted(plans), ["a", "c"], "only Automatic cuts are planned")
        self.assertEqual(plans["a"]["framing"]["keyframes"], [[10.0, .4], [12.0, .6]])
        self.assertEqual(plans["a"]["framing"]["fitRanges"], [[11.0, 12.0]])
        self.assertEqual(plans["c"], {"framing": {"mode": "fit"}, "startSeconds": 30.0, "endSeconds": 34.0,
                                      "note": "Insufficient single-face coverage"})
        self.assertEqual(decide.call_count, 2)
        with self.database() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM clips").fetchone()[0], 0, "nothing is saved")

    def test_calculated_layout_is_saved_and_shown_only_while_it_matches(self):
        """RFM-010: a calculated plan is kept with its cut times, source file and engine revision; reading it never
        tracks, and any change to those leaves the cut not calculated."""
        key = self.project["id"]
        folder = self.root()/"assets"/key
        folder.mkdir(parents=True)
        (folder/"s.mp4").write_bytes(b"x")
        with self.database() as db:
            db.execute("UPDATE projects SET source='s.mp4' WHERE id=?", (key,))
        story = {"title": "s", "segments": [
            {"id": "a", "sourceVideoId": "local", "startSeconds": 10, "endSeconds": 14, "framing": {"mode": "auto"}},
            {"id": "b", "sourceVideoId": "local", "startSeconds": 20, "endSeconds": 24, "framing": {"mode": "fit"}}]}
        highlight = {"title": "h", "startSeconds": 40, "endSeconds": 46, "framing": {"mode": "auto"}}
        saved = f"/api/projects/{key}/layout-plan/saved"
        tracking = patch("engine.project.automatic_framing", side_effect=AssertionError("opening must not track"))
        with patch("studio.api.validate"), tracking:
            self.assertEqual(self.client.post(saved, json=story).json(), {"plans": {}}, "nothing saved yet: as before")
        decision = ({"mode": "split", "left": .3, "right": .7}, None, {})
        with patch("studio.api.probe", return_value={"duration": 60}), patch("studio.api.validate"), \
             patch("engine.project.automatic_framing", return_value=decision):
            calculated = self.client.post(f"/api/projects/{key}/layout-plan", json=story).json()["plans"]
            self.client.post(f"/api/projects/{key}/layout-plan", json=highlight)
        with patch("studio.api.validate"), tracking:
            self.assertEqual(self.client.post(saved, json=story).json(), {"plans": calculated})
            self.assertEqual(self.client.post(saved, json=highlight).json()["plans"]["highlight"]["framing"]["mode"], "split")
            moved = {**story, "segments": [{**story["segments"][0], "endSeconds": 15}, story["segments"][1]]}
            self.assertEqual(self.client.post(saved, json=moved).json(), {"plans": {}}, "new cut times")
            self.assertEqual(self.client.post(saved, json={**highlight, "startSeconds": 41}).json(), {"plans": {}})
            with patch("studio.api.layout_revision", return_value="engine-changed"):
                self.assertEqual(self.client.post(saved, json=story).json(), {"plans": {}}, "new engine revision")
            (folder/"s.mp4").write_bytes(b"another source")
            self.assertEqual(self.client.post(saved, json=story).json(), {"plans": {}}, "different source file")
        with self.database() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM clips").fetchone()[0], 0, "no clip made or changed")
            self.assertEqual(db.execute("SELECT COUNT(*) FROM layout_plans").fetchone()[0], 2)
        self.assertEqual(self.client.delete(f"/api/projects/{key}").status_code, 200)
        with self.database() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM layout_plans").fetchone()[0], 0, "removed with the project")

    def test_saved_layout_without_a_source_is_empty(self):
        with patch("engine.project.automatic_framing", side_effect=AssertionError("must not track")):
            result = self.client.post(f"/api/projects/{self.project['id']}/layout-plan/saved",
                                      json={"title": "h", "startSeconds": 1, "endSeconds": 5, "framing": {"mode": "auto"}})
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json(), {"plans": {}})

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

    def test_a_poster_whose_project_folder_vanished_is_a_404_not_a_500(self):
        # TST-011: the project was deleted while its poster was being made.
        key = self.project["id"]
        folder = self.root()/"assets"/key
        folder.mkdir(parents=True)
        (folder/"s.mp4").write_bytes(b"not a video")
        with self.database() as db:
            db.execute("UPDATE projects SET source='s.mp4', duration=20 WHERE id=?", (key,))
        self.assertEqual(self.client.post(f"/api/projects/{key}/manual-clips",
                                          json={"title": "c", "startSeconds": 4, "endSeconds": 10}).status_code, 201)
        clip = self.client.get(f"/api/projects/{key}").json()["clips"][0]["id"]
        import shutil
        shutil.rmtree(folder)
        with patch("studio.api.run", return_value=None):
            self.assertEqual(self.client.get(f"/api/clips/{clip}/poster").status_code, 404)
            self.assertEqual(self.client.get(f"/api/projects/{key}/poster").status_code, 404)


if __name__ == "__main__":
    unittest.main()
