"""GET /api/system: a read-only report of health, storage and the queue (OPS panel on Settings)."""
import os
import sqlite3
import tempfile
import time
import unittest
from contextlib import closing
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient


def snapshot(folder):
    """Every path under folder with its size and modification time. SQLite's shared-memory index (-shm) is touched by
    any WAL reader, read-only ones included, so only its presence is compared."""
    return {str(path.relative_to(folder)): (path.stat().st_size, path.stat().st_mtime_ns) if not path.name.endswith("-shm")
            else "present" for path in Path(folder).rglob("*")}


class SystemStatus(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)/"studio"
        self.state = Path(self.temp.name)/"state"
        self.env = mock.patch.dict(os.environ, {"CLIPR_STUDIO_DIR": str(self.root), "CLIPR_STATE_DIR": str(self.state),
                                                "CLIPR_STUDIO_RENDER_FIRST": ""})
        self.env.start()
        from studio import api, system_status
        # INF-016: the sandbox category reads the code folder's storage/regression; tests measure a temporary one.
        self.sandboxes = Path(self.temp.name)/"regression"
        sandboxes = mock.patch.object(system_status, "sandbox_store", return_value=self.sandboxes)
        sandboxes.start()
        self.addCleanup(sandboxes.stop)
        system_status._storage_cache.clear(); system_status._database_cache.clear()
        self.client = TestClient(api.app)
        self.status = system_status

    def tearDown(self):
        self.env.stop()
        self.temp.cleanup()

    def seed(self):
        from studio.store import database
        with database() as db:
            db.execute("INSERT INTO projects(id,title,duration,config,created) VALUES('p1','Podcast one',60,'{}',1)")
            db.execute("INSERT INTO projects(id,title,duration,config,created) VALUES('p2','Vlog two',60,'{}',2)")
            rows = [("run1", "p1", "transcript-highlights", "running", "building-transcript", 1),
                    ("q1", "p2", "render", "queued", "queued", 2),
                    ("q2", "p2", "analysis", "queued", "queued", 3),
                    ("done", "p1", "render", "completed", "completed", 0),
                    ("bad", "p1", "render", "failed", "failed", 0)]
            for key, project, kind, state, stage, created in rows:
                db.execute("INSERT INTO jobs(id,project,kind,payload,state,stage,detail,attempt,created) VALUES(?,?,?,'{}',?,?,'',1,?)",
                           (key, project, kind, state, stage, created))
            db.execute("INSERT INTO job_schedule(job,due) VALUES('q2',?)", (time.time()+3600,))
        (self.root/"assets"/"p1"/"posters").mkdir(parents=True)
        (self.root/"assets"/"p1"/"source.mp4").write_bytes(b"v"*1000)
        (self.root/"assets"/"p1"/"posters"/"a.jpg").write_bytes(b"j"*10)
        (self.root/"assets"/"p1"/"upload.part").write_bytes(b"p"*7)
        run = self.root/"jobs"/"done"/"run-1"
        run.mkdir(parents=True)
        (run/"clip-01.mp4").write_bytes(b"c"*300)
        (self.root/"jobs"/"done"/"transcript.json").write_bytes(b"t"*40)
        (self.root/"jobs"/"done"/"render-progress-x.txt").write_bytes(b"r"*3)
        (self.root/"jobs"/"bad").mkdir()
        (self.root/"jobs"/"bad"/"clip.mp4").write_bytes(b"b"*50)
        self.state.mkdir()
        (self.state/"router.sqlite3").write_bytes(b"s"*20)

    def test_categories_sizes_and_only_temporary_is_disposable(self):
        self.seed()
        body = self.client.get("/api/system").json()
        cats = {c["key"]: c for c in body["storage"]["categories"]}
        self.assertEqual(set(cats), {"source", "posters", "exports", "transcripts", "temporary", "models", "caches",
                                     "sandboxes"})
        self.assertEqual((cats["sandboxes"]["bytes"], cats["sandboxes"]["files"]), (0, 0))
        self.assertIn("No browser test sandboxes", cats["sandboxes"]["note"])
        self.assertEqual(cats["source"]["bytes"], 1000)
        self.assertEqual(cats["posters"]["bytes"], 10)
        self.assertEqual(cats["exports"]["bytes"], 300)
        self.assertEqual(cats["transcripts"]["bytes"], 40)
        self.assertEqual(cats["temporary"]["bytes"], 7+3+50)   # staged upload, render progress, failed job folder
        self.assertEqual(cats["caches"]["bytes"], 20)
        self.assertEqual(body["storage"]["leftoverJobFolders"], 1)
        self.assertEqual([k for k, c in cats.items() if c["disposable"]], ["temporary"])
        self.assertIn("Nothing is deleted automatically", body["policy"])

    def test_browser_test_sandboxes_are_measured_and_never_changed(self):
        # INF-016: disk held by sandboxes of failed browser test runs is reported; only `run-*` folders are counted.
        run = self.sandboxes/"run-20261211-101010-abc123"
        (run/"studio"/"jobs").mkdir(parents=True)
        (run/"studio"/"jobs"/"clip.mp4").write_bytes(b"c"*700)
        (run/"build.log").write_bytes(b"l"*30)
        (self.sandboxes/"run-20261212-101010-def456").mkdir()
        (self.sandboxes/"notes.txt").write_bytes(b"n"*5)            # not a sandbox: not counted
        (self.sandboxes/"other").mkdir()
        (self.sandboxes/"other"/"big.bin").write_bytes(b"o"*900)    # not a sandbox: not counted
        before = snapshot(self.sandboxes)
        body = self.client.get("/api/system").json()
        cats = {c["key"]: c for c in body["storage"]["categories"]}
        self.assertEqual((cats["sandboxes"]["bytes"], cats["sandboxes"]["files"]), (730, 2))
        self.assertEqual(cats["sandboxes"]["label"], "Browser test sandboxes")
        self.assertIn("2 folder(s)", cats["sandboxes"]["note"])
        self.assertFalse(cats["sandboxes"]["disposable"])
        self.assertEqual(set(cats["sandboxes"]), set(cats["source"]), "the same fields as every other category")
        self.assertEqual(snapshot(self.sandboxes), before, "measured only")

    def test_storage_is_cached(self):
        self.seed()
        self.client.get("/api/system")
        (self.root/"assets"/"p1"/"more.mp4").write_bytes(b"m"*5)
        cached = {c["key"]: c["bytes"] for c in self.client.get("/api/system").json()["storage"]["categories"]}
        self.assertEqual(cached["source"], 1000)
        throttled = {c["key"]: c["bytes"] for c in self.client.get("/api/system?refresh=true").json()["storage"]["categories"]}
        self.assertEqual(throttled["source"], 1000)            # Refresh within REFRESH_MIN_SECONDS reuses the last walk
        with self.status._lock:                              # age the cached walk past the refresh throttle
            for key, (at, value) in list(self.status._storage_cache.items()):
                self.status._storage_cache[key] = (at-self.status.REFRESH_MIN_SECONDS-1, value)
        fresh = {c["key"]: c["bytes"] for c in self.client.get("/api/system?refresh=true").json()["storage"]["categories"]}
        self.assertEqual(fresh["source"], 1005)

    def test_repeated_refresh_walks_storage_once(self):
        self.seed()
        calls = []
        original = self.status._storage
        with mock.patch.object(self.status, "_storage", side_effect=lambda store: calls.append(1) or original(store)):
            for _ in range(5):
                self.assertEqual(self.client.get("/api/system?refresh=true").status_code, 200)
        self.assertEqual(len(calls), 1)

    def test_database_check_is_cached(self):
        self.seed()
        with mock.patch.object(self.status, "_database_check", wraps=self.status._database_check) as check:
            for _ in range(3):
                self.client.get("/api/system")
        self.assertEqual(check.call_count, 1)

    def test_heartbeat_missing_fresh_and_stale(self):
        self.root.mkdir(parents=True)
        worker = self.client.get("/api/system").json()["health"]["worker"]
        self.assertEqual((worker["status"], worker["active"]), ("Missing", False))
        beat = self.root/"worker.heartbeat"
        beat.touch()
        self.assertEqual(self.client.get("/api/system").json()["health"]["worker"]["status"], "OK")
        old = time.time()-120
        os.utime(beat, (old, old))
        worker = self.client.get("/api/system").json()["health"]["worker"]
        self.assertEqual((worker["status"], worker["active"]), ("Stale", False))
        self.assertGreaterEqual(worker["heartbeatAgeSeconds"], 119)

    def test_queue_counts_running_job_and_waiting_reasons(self):
        self.seed()
        queue = self.client.get("/api/system").json()["queue"]
        self.assertEqual(queue["counts"], dict(queued=2, running=1, cancelling=0, completed=1, cancelled=0, failed=1))
        self.assertEqual((queue["running"]["kind"], queue["running"]["project"], queue["running"]["stage"]),
                         ("transcript-highlights", "Podcast one", "building-transcript"))
        reasons = {w["id"]: w["reason"] for w in queue["waiting"]}
        self.assertEqual(reasons["q1"], "Waiting: Studio runs one heavy job at a time; transcript and highlights for Podcast one is running")
        self.assertTrue(reasons["q2"].startswith("Scheduled for later"), reasons["q2"])
        self.assertFalse(queue["renderFirst"])
        with mock.patch.dict(os.environ, {"CLIPR_STUDIO_RENDER_FIRST": "1"}):
            self.assertTrue(self.client.get("/api/system").json()["queue"]["renderFirst"])

    def test_health_reports_database_tools_disk_and_backup(self):
        self.seed()
        health = self.client.get("/api/system").json()["health"]
        self.assertEqual(health["database"]["status"], "OK")
        self.assertGreater(health["database"]["bytes"], 0)
        self.assertEqual([t["name"] for t in health["tools"]], ["ffmpeg", "ffprobe"])
        self.assertGreater(health["disk"]["freeBytes"], 0)
        self.assertIsNone(health["backup"]["takenAt"])
        self.assertEqual(health["backup"]["status"], "Not recorded")
        self.assertEqual(len(health["models"]), 3)
        self.assertTrue(all(m["status"] for m in health["models"]))

    def models(self):
        self.status._storage_cache.clear()
        body = self.client.get("/api/system").json()
        return ({c["key"]: c for c in body["storage"]["categories"]}["models"],
                {m["name"].split(" (")[0]: m["available"] for m in body["health"]["models"]})

    def test_models_of_an_isolated_environment_are_measured_and_agree_with_health(self):
        """UIX-056: a release folder has no storage/models. The models are beside the Studio folder (a link to the shared
        folder in an environment), where the health section looks."""
        release = Path(self.temp.name)/"release"                  # a code folder without storage/models
        with mock.patch.object(self.status, "model_store", return_value=release/"storage"/"models"), \
                mock.patch.dict(os.environ, {"CLIPR_STUDIO_SHERPA_MODEL": "", "CLIPR_STUDIO_WHISPER_MODEL": ""}):
            category, health = self.models()
            self.assertEqual((category["bytes"], category["files"]), (0, 0))
            self.assertIn("No models folder", category["note"])
            self.assertEqual((health["Whisper Small"], health["Sherpa Malayalam"]), (False, False))

            shared = Path(self.temp.name)/"models"                # <environment>/storage/models, beside storage/studio
            (shared/"faster-whisper-small").mkdir(parents=True)
            (shared/"faster-whisper-small"/"model.bin").write_bytes(b"w"*500)
            (shared/"sherpa-ml").mkdir()
            (shared/"sherpa-ml"/"model.int8.onnx").write_bytes(b"s"*70)
            category, health = self.models()
            self.assertEqual((category["bytes"], category["files"]), (570, 2))
            self.assertEqual(category["note"], "Speech and selector models. Kept.")
            self.assertEqual((health["Whisper Small"], health["Sherpa Malayalam"]), (True, True))

            # The environment's configuration names the Sherpa folder inside the shared folder: counted once.
            with mock.patch.dict(os.environ, {"CLIPR_STUDIO_SHERPA_MODEL": str(shared/"sherpa-ml"),
                                              "CLIPR_STUDIO_WHISPER_MODEL": str(shared/"faster-whisper-small")}):
                category, health = self.models()
                self.assertEqual((category["bytes"], category["files"]), (570, 2))
                self.assertTrue(health["Sherpa Malayalam"])

            # A model folder configured outside the shared folder is one the environment uses too.
            other = Path(self.temp.name)/"elsewhere"/"sherpa"
            other.mkdir(parents=True)
            (other/"model.onnx").write_bytes(b"o"*9)
            with mock.patch.dict(os.environ, {"CLIPR_STUDIO_SHERPA_MODEL": str(other)}):
                category, health = self.models()
                self.assertEqual((category["bytes"], category["files"]), (579, 3))
                self.assertTrue(health["Sherpa Malayalam"])

    def test_a_models_folder_reached_by_two_paths_is_counted_once(self):
        shared = Path(self.temp.name)/"models"
        shared.mkdir()
        (shared/"a.bin").write_bytes(b"a"*40)
        spelled = Path(self.temp.name)/"studio"/".."/"models"     # the same folder, written another way
        with mock.patch.object(self.status, "model_store", return_value=spelled), \
                mock.patch.dict(os.environ, {"CLIPR_STUDIO_SHERPA_MODEL": "", "CLIPR_STUDIO_WHISPER_MODEL": ""}):
            self.assertEqual(self.status.model_stores(), [shared.resolve()])
            category, _ = self.models()
            self.assertEqual((category["bytes"], category["files"]), (40, 1))

    def test_a_linked_models_folder_is_counted_once(self):
        shared = Path(self.temp.name)/"models"
        shared.mkdir()
        (shared/"a.bin").write_bytes(b"a"*40)
        link = Path(self.temp.name)/"link"/"models"
        link.parent.mkdir()
        try:
            link.symlink_to(shared, target_is_directory=True)     # as <environment>/storage/models -> ~/Clipr/models
        except (OSError, NotImplementedError) as exc:
            if os.name != "nt":
                raise
            try:                                                  # Windows without Developer Mode: a junction instead
                import _winapi
                _winapi.CreateJunction(str(shared), str(link))
            except (ImportError, OSError) as failed:
                self.skipTest(f"Windows: this account can create neither a symbolic link ({exc}) nor a junction ({failed})")
        with mock.patch.object(self.status, "model_store", return_value=link), \
                mock.patch.dict(os.environ, {"CLIPR_STUDIO_SHERPA_MODEL": "", "CLIPR_STUDIO_WHISPER_MODEL": ""}):
            self.assertEqual(self.status.model_stores(), [shared.resolve()])
            category, _ = self.models()
            self.assertEqual((category["bytes"], category["files"]), (40, 1))

    def test_in_a_checkout_the_code_folders_models_are_measured_as_before(self):
        """Default storage in a checkout: <code folder>/storage/studio with <code folder>/storage/models beside it. The
        one folder is measured once, exactly as before."""
        code = Path(self.temp.name)/"checkout"
        (code/"storage"/"models"/"yamnet").mkdir(parents=True)
        (code/"storage"/"models"/"yamnet"/"m.tflite").write_bytes(b"y"*33)
        (code/"storage"/"models"/"top.bin").write_bytes(b"t"*11)
        with mock.patch.object(self.status, "model_store", return_value=code/"storage"/"models"), \
                mock.patch.dict(os.environ, {"CLIPR_STUDIO_DIR": str(code/"storage"/"studio"),
                                             "CLIPR_STUDIO_SHERPA_MODEL": "", "CLIPR_STUDIO_WHISPER_MODEL": ""}):
            self.assertEqual(self.status.model_stores(), [(code/"storage"/"models").resolve()])
            self.assertEqual(self.status._walk(self.status.model_store()), (44, 2))        # what was measured before
            category, _ = self.models()
            self.assertEqual((category["bytes"], category["files"]), (44, 2))
            self.assertEqual(category["note"], "Speech and selector models. Kept.")

    def test_never_deletes_or_creates_anything(self):
        self.seed()
        before, state = snapshot(self.root), snapshot(self.state)
        def jobs_now():
            with closing(sqlite3.connect(f"file:{self.root/'studio.sqlite3'}?mode=ro", uri=True)) as db:
                return db.execute("SELECT id,state FROM jobs ORDER BY id").fetchall()
        jobs = jobs_now()
        before = snapshot(self.root)
        for query in ("", "?refresh=true"):
            self.assertEqual(self.client.get("/api/system"+query).status_code, 200)
        self.assertEqual(snapshot(self.root), before)
        self.assertEqual(snapshot(self.state), state)
        self.assertEqual(jobs_now(), jobs)

    def test_empty_root_creates_only_the_root_folder(self):
        response = self.client.get("/api/system")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(self.root.iterdir()), [])
        self.assertEqual(response.json()["health"]["database"]["status"], "Missing")
        self.assertEqual(sum(response.json()["queue"]["counts"].values()), 0)
        self.assertFalse(self.state.exists())


    def test_cross_site_gets_with_side_effects_are_refused(self):
        self.seed()
        os.environ["CLIPR_LANGUAGE_LOOKUP"] = "0"     # no YouTube request even if the guard ever regressed
        for path in ("/api/system?refresh=true", "/api/youtube/language?video=dQw4w9WgXcQ"):
            self.assertEqual(self.client.get(path, headers={"Sec-Fetch-Site": "cross-site"}).status_code, 403, path)
        self.assertEqual(self.client.get("/api/system", headers={"Sec-Fetch-Site": "same-origin"}).status_code, 200)
        self.assertEqual(self.client.get("/api/projects", headers={"Sec-Fetch-Site": "cross-site"}).status_code, 200)


if __name__ == "__main__":
    unittest.main()
