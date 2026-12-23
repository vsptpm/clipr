"""INF-020: runtime identity and isolation guards, and the environment launcher's checks."""
import json
import os
import sqlite3
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import runtime


def tree(folder, files):
    for name, text in files.items():
        path = Path(folder)/name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)


# The environment launcher (studio/environment.py, INF-020) is built for macOS and Linux. TST-013: each test below that
# cannot run on Windows says which POSIX feature it needs.
POSIX_MODES = unittest.skipIf(sys.platform == "win32", "POSIX file modes: a private config.env is mode 600, which Windows "
                              "cannot set or report (chmod only toggles read-only there)")
POSIX_LINKS = unittest.skipIf(sys.platform == "win32", "the launcher's `create` makes symbolic links (storage/models, "
                              "current), which need a privilege on Windows, and a mode-600 config.env")


class CodeIdentityTests(unittest.TestCase):
    def test_the_hash_covers_engine_and_studio_code_only(self):
        with tempfile.TemporaryDirectory() as folder:
            tree(folder, {"engine/a.py": "x = 1", "studio/b.py": "y = 2", "engine/table.json": "{}", "docs/c.md": "text",
                          "engine/__pycache__/a.cpython-313.pyc": "compiled"})
            first = runtime.code_hash(folder)
            tree(folder, {"docs/c.md": "changed", "engine/__pycache__/a.cpython-313.pyc": "other"})
            self.assertEqual(runtime.code_hash(folder), first, "documents and bytecode are not code")
            tree(folder, {"engine/table.json": '{"a": 1}'})
            self.assertNotEqual(runtime.code_hash(folder), first, "a data file read by the engine is code")
            second = runtime.code_hash(folder)
            (Path(folder)/"studio"/"b.py").rename(Path(folder)/"studio"/"c.py")
            self.assertNotEqual(runtime.code_hash(folder), second, "a renamed file changes the identity")

    def test_a_modified_release_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            tree(folder, {"engine/a.py": "x = 1", "studio/b.py": ""})
            (Path(folder)/runtime.RELEASE_FILE).write_text(json.dumps({"release": "r1", "code": runtime.code_hash(folder)}))
            self.assertEqual(runtime.check_release(folder)["release"], "r1")
            tree(folder, {"engine/a.py": "x = 2"})
            with self.assertRaises(runtime.IsolationError):
                runtime.check_release(folder)

    def test_verify_refuses_a_job_after_the_code_changed(self):
        with patch.object(runtime, "_started", dict(role="worker", code="0"*64)), patch.object(runtime, "code_hash", return_value="1"*64):
            with self.assertRaises(runtime.IsolationError) as caught:
                runtime.verify()
            self.assertIn("changed after this worker started", str(caught.exception))
        with patch.object(runtime, "_started", None):
            self.assertIsNone(runtime.verify(), "not begun (tests, tools): nothing to compare")

    def test_the_engine_refuses_code_other_than_the_workers(self):
        with patch.dict(os.environ, {"CLIPR_EXPECTED_CODE": "f"*64}):
            with self.assertRaises(SystemExit):
                runtime.check_engine()
        with patch.dict(os.environ, {"CLIPR_EXPECTED_CODE": runtime.code_hash()}):
            self.assertEqual(runtime.check_engine(), runtime.code_hash())
        with patch.object(runtime, "_started", dict(code="a"*64)):
            self.assertEqual(runtime.engine_environment({"X": "1"}), {"X": "1", "CLIPR_EXPECTED_CODE": "a"*64})


class StorageAndConfigurationTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.base = Path(self.folder.name)
        self.studio, self.state = self.base/"studio", self.base/"state"
        self.config = self.base/"config.env"
        self.config.write_text("CLIPR_ENVIRONMENT=dev\n")
        self.config.chmod(0o600)

    def tearDown(self):
        self.folder.cleanup()

    def env(self, **values):
        base = {"CLIPR_STUDIO_DIR": str(self.studio), "CLIPR_STATE_DIR": str(self.state)}
        return patch.dict(os.environ, {**base, **values}, clear=False)

    def test_marked_storage_is_refused_by_other_environments_and_by_unnamed_launches(self):
        runtime.write_marker(self.studio, "dev")
        runtime.write_marker(self.state, "dev")
        with self.env(CLIPR_ENVIRONMENT="dev", CLIPR_ENV_FILE=str(self.config)):
            runtime.check_storage()
        with self.env(CLIPR_ENVIRONMENT="stable", CLIPR_ENV_FILE=str(self.config)):
            with self.assertRaisesRegex(runtime.IsolationError, "belongs to dev"):
                runtime.check_storage()
        with self.env(), patch.dict(os.environ, {}, clear=False):
            os.environ.pop("CLIPR_ENVIRONMENT", None)
            with self.assertRaisesRegex(runtime.IsolationError, "belongs to the dev environment"):
                runtime.check_storage()
        with self.assertRaises(runtime.IsolationError):
            runtime.write_marker(self.studio, "stable")

    def test_a_named_environment_needs_marked_absolute_storage(self):
        self.studio.mkdir()
        self.state.mkdir()
        with self.env(CLIPR_ENVIRONMENT="dev"):
            with self.assertRaisesRegex(runtime.IsolationError, "no environment marker"):
                runtime.check_storage()
        runtime.write_marker(self.studio, "dev")
        runtime.write_marker(self.state, "dev")
        with self.env(CLIPR_ENVIRONMENT="dev", CLIPR_STATE_DIR="relative/state"):
            with self.assertRaisesRegex(runtime.IsolationError, "absolute CLIPR_STATE_DIR"):
                runtime.check_storage()

    def test_unmarked_storage_still_works_without_an_environment_name(self):
        self.studio.mkdir()
        with self.env():
            os.environ.pop("CLIPR_ENVIRONMENT", None)
            runtime.check_storage()

    @POSIX_MODES
    def test_a_named_environment_reads_only_its_own_private_file(self):
        from engine import routing
        with self.env(CLIPR_ENVIRONMENT="dev"):
            os.environ.pop("CLIPR_ENV_FILE", None)
            with self.assertRaises(runtime.IsolationError):
                runtime.check_configuration()
            from engine.provider_health import ConfigurationError
            with self.assertRaises(ConfigurationError):
                routing.load_settings()
        self.config.write_text("CLIPR_ENVIRONMENT=dev\nCLIPR_CANARY_ONE=from-dev-file\nOTHER=ignored\n")
        with self.env(CLIPR_ENVIRONMENT="dev", CLIPR_ENV_FILE=str(self.config)):
            os.environ.pop("CLIPR_CANARY_ONE", None)
            runtime.check_configuration()
            routing.load_settings()
            self.assertEqual(os.environ.pop("CLIPR_CANARY_ONE"), "from-dev-file")
            self.assertNotIn("OTHER", os.environ)
            self.config.chmod(0o644)
            with self.assertRaisesRegex(runtime.IsolationError, "mode 600"):
                runtime.check_configuration()


class LauncherTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.home = Path(self.folder.name)
        from studio import environment
        self.env = environment
        self.patches = [patch.object(environment, name, self.home/part) for name, part in
                        (("HOME", "."), ("RELEASES", "releases"), ("ENVIRONMENTS", "environments"), ("MODELS", "models"), ("BIN", "bin"))]
        for item in self.patches:
            item.start()

    def tearDown(self):
        for item in self.patches:
            item.stop()
        self.folder.cleanup()

    def fake_release(self, name):
        folder = self.home/"releases"/name
        tree(folder, {"engine/a.py": "x = 1", "studio/b.py": "", "apps/web/package.json": "{}"})
        (folder/runtime.RELEASE_FILE).write_text(json.dumps({"release": name, "revision": "abc", "code": runtime.code_hash(folder)}))
        return folder

    @POSIX_LINKS
    def test_create_makes_private_config_marked_storage_and_shared_models(self):
        self.fake_release("r1")
        source = self.home/"old"/"studio"
        source.mkdir(parents=True)
        with sqlite3.connect(source/"studio.sqlite3") as db:
            db.execute("CREATE TABLE projects (id TEXT)")
            db.execute("INSERT INTO projects VALUES ('p')")
        (source/"jobs").mkdir()
        (source/"jobs"/"clip.mp4").write_bytes(b"video")
        record = self.env.create("dev", "r1", 8020, 3020, from_studio=str(source))
        folder = self.home/"environments"/"dev"
        self.assertEqual(stat.S_IMODE((folder/"config.env").stat().st_mode), 0o600)
        config = self.env.read_config("dev")
        self.assertEqual((config["CLIPR_ENVIRONMENT"], config["CLIPR_DISCOVER_LIVE"], config["CLIPR_STUDIO_RENDER_FIRST"], config["GEMINI_API_KEY"]),
                         ("dev", "0", "0", ""))
        self.assertEqual(runtime.read_marker(folder/"storage"/"studio"), "dev")
        self.assertEqual(runtime.read_marker(folder/"storage"/"state"), "dev")
        self.assertEqual((folder/"storage"/"models").resolve(), (self.home/"models").resolve())
        with sqlite3.connect(folder/"storage"/"studio"/"studio.sqlite3") as db:
            self.assertEqual(db.execute("SELECT id FROM projects").fetchall(), [("p",)])
        self.assertEqual((folder/"storage"/"studio"/"jobs"/"clip.mp4").read_bytes(), b"video")
        self.assertEqual(record["apiPort"], 8020)
        with self.assertRaisesRegex(self.env.EnvironmentError_, "overlap"):
            self.env.create("other", "r1", 8020, 3999)

    @POSIX_LINKS
    def test_verify_lists_every_isolation_problem(self):
        release = self.fake_release("r1")
        self.env.create("dev", "r1", 8020, 3020)
        problems = self.env.verify("dev")["problems"]
        self.assertEqual(problems, ["the web interface is not built"])
        (release/"engine"/"a.py").write_text("x = 2")
        (self.home/"environments"/"dev"/"config.env").chmod(0o644)
        problems = self.env.verify("dev")["problems"]
        self.assertIn("release r1 was modified after it was built", problems)
        self.assertIn("config.env is readable by others", problems)

    @POSIX_LINKS
    def test_the_clean_environment_holds_only_essentials_and_this_configuration(self):
        self.fake_release("r1")
        self.env.create("dev", "r1", 8020, 3020)
        with patch.dict(os.environ, {"GEMINI_API_KEY": "from-shell", "CLIPR_REMOTE_HOST": "elsewhere", "PYTHONPATH": "/x"}):
            values = self.env.clean_environment("dev")
        self.assertEqual(values["GEMINI_API_KEY"], "")
        self.assertNotIn("CLIPR_REMOTE_HOST", values)
        self.assertNotIn("PYTHONPATH", values)
        self.assertEqual(values["CLIPR_ENV_FILE"], str(self.home/"environments"/"dev"/"config.env"))

    @unittest.skipIf(sys.platform == "win32", "POSIX paths: the audit looks for the old environment's path as written in "
                     "a POSIX venv (/old/venv under lib/pythonX.Y/site-packages); a Windows path has another spelling")
    def test_a_cloned_environment_that_still_names_its_source_is_found(self):
        venv = self.home/"venv"
        site = venv/self.env.SITE
        tree(site, {"good/__init__.py": "", "bad.pth": "/old/venv/lib\n", "pkg-1.0.dist-info/direct_url.json": '{"url": "file:///old/venv/src"}'})
        self.assertEqual(sorted(self.env.audit_venv(venv, Path("/old/venv"))),
                         sorted([str(Path(self.env.SITE)/"bad.pth"), str(Path(self.env.SITE)/"pkg-1.0.dist-info"/"direct_url.json")]))

    def test_a_pid_is_only_stopped_when_it_is_still_the_same_service(self):
        entry = dict(service="api", pid=os.getpid(), cwd="/nowhere", created=0)
        self.assertFalse(self.env.alive(entry))
        self.assertFalse(self.env.terminate(entry))


class SchemaRollbackTests(unittest.TestCase):
    def test_new_tables_are_additive(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {"CLIPR_STUDIO_DIR": folder}):
            from studio.store import database
            with database() as db:
                tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                columns = [row[1] for row in db.execute("PRAGMA table_info(clips)")]
            self.assertTrue({"export_identity", "export_outdated"} <= tables)
            self.assertEqual(columns, ["id", "project", "candidate", "edit", "decision", "revision", "media"], "existing tables unchanged")


if __name__ == "__main__":
    unittest.main()
