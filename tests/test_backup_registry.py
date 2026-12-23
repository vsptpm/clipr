"""Backup registry: a verified snapshot is recorded, verify is read-only, and the System panel reports the latest entry
(OK, Failed, Stale or Not recorded) without any secret."""
import json
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient

from studio import backup, system_status
from studio.store import database

SECRET = "sk-test-NEVER-IN-REGISTRY-1234567890"


def files(folder):
    return {str(p.relative_to(folder)): (p.stat().st_size, p.stat().st_mtime_ns) for p in Path(folder).rglob("*")}


class BackupRegistry(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)/"studio"
        env = mock.patch.dict(os.environ, {"CLIPR_STUDIO_DIR": str(self.root), "CLIPR_STATE_DIR": str(Path(self.temp.name)/"state"),
                                           "GEMINI_API_KEY": SECRET})
        env.start()
        self.addCleanup(env.stop)
        (self.root.parent/".env").write_text(f"GEMINI_API_KEY={SECRET}\n")
        with database() as db:
            db.execute("INSERT INTO projects (id,title) VALUES ('p1','One')")
        system_status._storage_cache.clear(); system_status._database_cache.clear()
        from studio import api
        self.client = TestClient(api.app)
        self.dest = Path(self.temp.name)/"backups"

    def entries(self):
        return [json.loads(line) for line in (self.root/"backups.jsonl").read_text().splitlines()]

    def panel(self):
        return self.client.get("/api/system").json()["health"]["backup"]

    def test_snapshot_records_a_verified_entry_and_the_panel_shows_it(self):
        self.assertEqual(self.panel()["status"], "Not recorded")
        self.dest.mkdir()
        manifest = backup.snapshot(self.dest)        # a folder: the copy is DEST/studio.sqlite3
        copy = self.dest/"studio.sqlite3"
        self.assertTrue(copy.is_file())
        self.assertEqual(sorted(p.name for p in self.dest.iterdir()), ["studio.sqlite3", "studio.sqlite3.json"])
        [entry] = self.entries()
        self.assertEqual(entry["event"], "snapshot")
        self.assertEqual(entry["verification"]["result"], "ok", entry)
        self.assertEqual(entry["destination"], str(copy.resolve()))
        self.assertEqual(entry["files"], 2)
        self.assertEqual(entry["bytes"], copy.stat().st_size+Path(str(copy)+".json").stat().st_size)
        self.assertEqual(entry["takenAt"], manifest["takenAt"])
        self.assertIn("at", entry)
        panel = self.panel()
        self.assertEqual(panel["status"], "OK")
        self.assertEqual(panel["result"], "ok")
        self.assertEqual(panel["destination"], str(copy.resolve()))
        self.assertEqual(panel["ageDays"], 0.0)

    def test_failed_verification_is_recorded_and_shown(self):
        copy = self.dest/"s.sqlite3"
        backup.snapshot(copy)
        manifest = json.loads(Path(str(copy)+".json").read_text())
        manifest["tables"]["projects"]["sha256"] = "0"*64      # the copy no longer matches its manifest
        Path(str(copy)+".json").write_text(json.dumps(manifest))
        entry = backup.verify(copy)
        self.assertEqual(entry["event"], "verified")
        self.assertEqual(entry["verification"]["result"], "failed")
        self.assertIn("projects", entry["verification"]["detail"])
        self.assertEqual(len(self.entries()), 2)
        panel = self.panel()
        self.assertEqual(panel["status"], "Failed")
        self.assertIn("Verification failed", panel["detail"])
        self.assertEqual(backup.verify(self.dest/"missing.sqlite3")["verification"]["result"], "failed")

    def test_verify_is_read_only_and_records_a_verified_line(self):
        copy = self.dest/"s.sqlite3"
        backup.snapshot(copy)
        before = files(self.dest)
        time.sleep(0.01)
        entry = backup.verify(copy)
        self.assertEqual(entry["verification"]["result"], "ok", entry)
        self.assertEqual(files(self.dest), before)                 # no file changed, none added (no -wal or -shm)
        self.assertEqual([e["event"] for e in self.entries()], ["snapshot", "verified"])

    def test_no_secret_in_registry_or_api(self):
        backup.snapshot(self.dest/"s.sqlite3")
        backup.verify(self.dest/"s.sqlite3")
        self.assertNotIn(SECRET, (self.root/"backups.jsonl").read_text())
        self.assertNotIn(SECRET, self.client.get("/api/system").text)
        self.assertEqual(set(self.entries()[0]), {"event", "at", "takenAt", "destination", "files", "bytes", "verification", "commit",
                                                  "environment", "release", "revision", "code"})

    def test_stale_after_seven_days_and_tail_read(self):
        backup.snapshot(self.dest/"s.sqlite3")
        lines = (self.root/"backups.jsonl").read_text().splitlines()
        old = json.loads(lines[-1])
        old["at"] = old["takenAt"] = time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime(time.time()-8*86400))
        padding = [json.dumps(dict(old, destination=f"/x/{i}")) for i in range(300)]   # tail read must still find the last
        (self.root/"backups.jsonl").write_text("\n".join(padding+[json.dumps(old)])+"\n")
        panel = self.panel()
        self.assertEqual(panel["status"], "Stale")
        self.assertGreater(panel["ageDays"], 7)
        self.assertEqual(panel["destination"], old["destination"])
        old["at"] = old["takenAt"] = time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime(time.time()-6*86400))
        with open(self.root/"backups.jsonl", "a") as handle:
            handle.write(json.dumps(old)+"\n{torn")
        self.assertEqual(self.panel()["status"], "OK")

    def test_cli_verify_exit_codes(self):
        backup.snapshot(self.dest/"s.sqlite3")
        with mock.patch("sys.stdout"):
            self.assertEqual(backup.main(["verify", str(self.dest/"s.sqlite3")]), 0)
            self.assertEqual(backup.main(["verify", str(self.dest/"none.sqlite3")]), 1)


    def test_reverifying_an_old_copy_keeps_its_age(self):
        backup.snapshot(self.dest/"s.sqlite3")
        entry = json.loads((self.root/"backups.jsonl").read_text().splitlines()[-1])
        entry["at"] = entry["takenAt"] = time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime(time.time()-8*86400))
        (self.root/"backups.jsonl").write_text(json.dumps(entry)+"\n")
        manifest_path = self.dest/"s.sqlite3.json"
        manifest = json.loads(manifest_path.read_text())
        manifest["takenAt"] = time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime(time.time()-8*86400))
        manifest_path.write_text(json.dumps(manifest))
        backup.verify(self.dest/"s.sqlite3")                       # verified now, but taken eight days ago
        self.assertEqual(self.panel()["status"], "Stale")

    def test_failed_check_elsewhere_does_not_hide_the_good_backup(self):
        backup.snapshot(self.dest/"s.sqlite3")
        backup.verify(self.dest/"missing")
        panel = self.panel()
        self.assertEqual((panel["status"], panel["destination"]), ("OK", str((self.dest/"s.sqlite3").resolve())))
        self.assertIn("later check", panel["detail"])

    def test_failed_check_of_the_same_copy_marks_it_failed(self):
        copy = self.dest/"s.sqlite3"
        backup.snapshot(copy)
        copy.write_bytes(b"corrupted")
        backup.verify(copy)
        self.assertEqual(self.panel()["status"], "Failed")

    def test_failed_snapshot_leaves_nothing_and_retry_succeeds(self):
        copy = self.dest/"s.sqlite3"
        with mock.patch.object(backup.os, "replace", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                backup.snapshot(copy)
        self.assertEqual(list(self.dest.iterdir()) if self.dest.exists() else [], [])
        backup.snapshot(copy)
        self.assertEqual(self.entries()[-1]["verification"]["result"], "ok")

    def test_compare_accepts_the_backup_folder(self):
        backup.snapshot(self.dest)                                 # folder form: DEST/studio.sqlite3
        self.assertTrue(backup.compare(self.dest)["same"])

    def release_folder(self, record=True):
        """A folder laid out like a release: engine/ and studio/ code, RELEASE.json, no Git files."""
        from engine import runtime
        folder = Path(self.temp.name)/"releases"/"candidate-0123abc"
        for name in ("engine", "studio"):
            (folder/name).mkdir(parents=True)
            (folder/name/"__init__.py").write_text(f"# {name}\n", encoding="utf-8")
        revision = "0123abc4567890def0123abc4567890def012345"
        if record:
            (folder/runtime.RELEASE_FILE).write_text(json.dumps(dict(release=folder.name, revision=revision, short=revision[:7],
                                                                     code=runtime.code_hash(folder))), encoding="utf-8")
        return folder, revision

    def test_a_snapshot_in_a_release_folder_records_the_release_identity(self):
        """INF-022: a release folder has no Git files; its RELEASE.json says what it is."""
        from engine import runtime
        folder, revision = self.release_folder()
        self.assertFalse((folder/".git").exists())
        with mock.patch.object(backup, "REPO", folder), mock.patch.dict(os.environ, {"CLIPR_ENVIRONMENT": "dev"}), \
                mock.patch.object(backup, "git_head", return_value=None) as git:   # as git answers outside a repository
            backup.snapshot(self.dest/"s.sqlite3")
            backup.verify(self.dest/"s.sqlite3")
        self.assertTrue(git.called)
        for entry in self.entries():
            self.assertEqual(entry["verification"]["result"], "ok", entry)
            self.assertEqual(entry["environment"], "dev")
            self.assertEqual(entry["release"], "candidate-0123abc")
            self.assertEqual(entry["revision"], revision)
            self.assertEqual(entry["code"], runtime.code_hash(folder))
            self.assertEqual(entry["code"], json.loads((folder/runtime.RELEASE_FILE).read_text())["code"])
            self.assertEqual(entry["commit"], revision[:12])       # no longer null
        self.assertEqual(self.panel()["status"], "OK")

    def test_git_finds_no_commit_in_a_folder_without_git_files(self):
        folder, revision = self.release_folder()
        with mock.patch.object(backup, "REPO", folder):
            if backup.git_head() is not None:
                self.skipTest("the temporary folder is inside a Git repository on this computer")
            found = backup.identity()
        self.assertEqual((found["release"], found["revision"], found["commit"]), (folder.name, revision, revision[:12]))

    def test_a_snapshot_in_a_checkout_records_the_commit_and_code_hash(self):
        from engine import runtime
        try:
            head = subprocess.run(["git", "-C", str(backup.REPO), "rev-parse", "HEAD"], capture_output=True, text=True, timeout=10)
        except (OSError, subprocess.SubprocessError):
            head = None
        if not (backup.REPO/".git").exists() or head is None or head.returncode:
            self.skipTest("the code folder is not a Git checkout, or git is not installed")
        self.assertIsNone(runtime.release(backup.REPO))
        with mock.patch.dict(os.environ):
            os.environ.pop("CLIPR_ENVIRONMENT", None)
            backup.snapshot(self.dest/"s.sqlite3")
        [entry] = self.entries()
        self.assertIsNone(entry["environment"])
        self.assertIsNone(entry["release"])
        self.assertEqual(entry["revision"], head.stdout.strip())
        self.assertRegex(entry["revision"], r"^[0-9a-f]{40}$")
        self.assertTrue(entry["revision"].startswith(entry["commit"]))
        self.assertGreaterEqual(len(entry["commit"]), 12)
        self.assertEqual(entry["code"], runtime.code_hash())
        self.assertRegex(entry["code"], r"^[0-9a-f]{64}$")

    def test_a_folder_with_neither_git_files_nor_a_release_record_still_records_the_code_hash(self):
        from engine import runtime
        folder, _ = self.release_folder(record=False)
        with mock.patch.object(backup, "REPO", folder), mock.patch.object(backup, "git_head", return_value=None):
            backup.snapshot(self.dest/"s.sqlite3")
        [entry] = self.entries()
        self.assertEqual((entry["release"], entry["revision"], entry["commit"]), (None, None, None))
        self.assertEqual(entry["code"], runtime.code_hash(folder))

    def test_entries_written_before_the_identity_fields_still_load(self):
        backup.snapshot(self.dest/"s.sqlite3")
        entry = self.entries()[0]
        old = {key: value for key, value in entry.items() if key not in ("environment", "release", "revision", "code")}
        old["commit"] = None                                       # as recorded in a release folder before INF-022
        (self.root/"backups.jsonl").write_text(json.dumps(old)+"\n")
        panel = self.panel()
        self.assertEqual((panel["status"], panel["result"], panel["destination"]), ("OK", "ok", entry["destination"]))
        backup.verify(self.dest/"s.sqlite3")                       # a new line beside the old one
        self.assertEqual([set(e) >= {"environment", "release", "revision", "code"} for e in self.entries()], [False, True])
        self.assertEqual(self.panel()["status"], "OK")


if __name__ == "__main__":
    unittest.main()
