import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import shot_index, workspace

CHILD = ("import sys,time\nfrom engine import workspace\n"
         "with workspace.workspace('child') as path:\n"
         "    (path/'big.bin').write_bytes(b'x'*4096)\n    print(path, flush=True)\n    time.sleep(60)\n")


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="ws-test-")).resolve()
        self.addCleanup(shutil.rmtree, self.root, True)
        patcher = patch.dict(os.environ, {"CLIPR_TEMP_DIR": str(self.root)})
        patcher.start()
        self.addCleanup(patcher.stop)

    def folders(self):
        return sorted(path.name for path in self.root.iterdir())

    def test_folder_is_removed_on_success_and_on_failure(self):
        with workspace.workspace("ok") as path:
            (path/"a.txt").write_text("x")
            self.assertTrue(workspace.owned(path, self.root))
        self.assertEqual(self.folders(), [])
        with self.assertRaises(RuntimeError):
            with workspace.workspace("bad") as path:
                (path/"a.txt").write_text("x")
                raise RuntimeError("decode failed")
        with self.assertRaises(workspace.Cancelled):
            with workspace.workspace("stop"):
                raise workspace.Cancelled()
        self.assertEqual(self.folders(), [])

    def test_a_killed_process_leaves_a_folder_that_the_next_sweep_removes(self):
        child = subprocess.Popen([sys.executable, "-c", CHILD], stdout=subprocess.PIPE, text=True,
                                 cwd=Path(__file__).resolve().parents[1])
        try:
            left = Path(child.stdout.readline().strip())
            self.assertTrue((left/"big.bin").exists())
            self.assertEqual(workspace.sweep(), [])                 # the owner is alive: an active job is never touched
            self.assertTrue(left.exists())
        finally:
            workspace.stop_tree(child)      # the whole tree, as the Studio worker stops a job
            child.wait()
            child.stdout.close()
        self.assertTrue(left.exists())                              # a killed process cannot clean up after itself
        self.assertEqual(workspace.sweep(), [left.name])
        self.assertEqual(self.folders(), [])

    def test_only_folders_that_are_provably_clipr_s_are_removed(self):
        dead = dict(app="clipr", pid=2**22+12345, started=1.0)
        cases = {
            "clipr-unmarked": None,
            "clipr-other-app": dict(dead, app="other", folder="clipr-other-app"),
            "clipr-wrong-name": dict(dead, folder="clipr-somewhere-else"),
            "clipr-live": dict(workspace.owner(), folder="clipr-live"),
            "unrelated": dict(dead, folder="unrelated"),
            "clipr-dead": dict(dead, folder="clipr-dead"),
        }
        for name, marker in cases.items():
            (self.root/name).mkdir()
            (self.root/name/"data.txt").write_text("keep")
            if marker:
                (self.root/name/workspace.MARKER).write_text(json.dumps(marker))
        (self.root/"clipr-bad-json").mkdir()
        (self.root/"clipr-bad-json"/workspace.MARKER).write_text("{")
        (self.root/"clipr-file").write_text("a file, not a folder")
        self.assertEqual(workspace.sweep(), ["clipr-dead"])
        self.assertEqual(self.folders(), sorted([*(set(cases)-{"clipr-dead"}), "clipr-bad-json", "clipr-file"]))
        # A reused process number with another start time is not the owner.
        (self.root/"clipr-reused").mkdir()
        (self.root/"clipr-reused"/workspace.MARKER).write_text(json.dumps(dict(app="clipr", pid=os.getpid(), started=1.0, folder="clipr-reused")))
        self.assertEqual(workspace.sweep(), ["clipr-reused"])

    def test_limits_are_configurable_and_enforced(self):
        self.assertEqual(workspace.limits()["maxSourceSeconds"], 14400)
        with patch.dict(os.environ, {"CLIPR_LOCAL_MAX_TEMP_BYTES": "1000", "CLIPR_LOCAL_MAX_MEMORY_BYTES": "1"}):
            with self.assertRaises(workspace.ResourceLimit):
                workspace.check_disk(self.root, 2000)
            with self.assertRaises(workspace.ResourceLimit):
                workspace.check_memory()
        with patch.dict(os.environ, {"CLIPR_LOCAL_MIN_FREE_BYTES": str(2**62)}):
            with self.assertRaises(workspace.ResourceLimit):
                with workspace.workspace("full"):
                    pass
        with patch.dict(os.environ, {"CLIPR_LOCAL_MAX_MEMORY_BYTES": "0"}):
            self.assertEqual(workspace.check_memory(), 0)
        with patch.dict(os.environ, {"CLIPR_LOCAL_MAX_TEMP_BYTES": "-1"}):
            with self.assertRaises(ValueError):
                workspace.limits()
        self.assertEqual(self.folders(), [])

    def test_a_media_process_stops_on_cancellation_and_on_timeout(self):
        sleeper = [sys.executable, "-c", "import time; time.sleep(60)"]
        started = time.monotonic()
        flag = []
        with self.assertRaises(workspace.Cancelled):
            workspace.run(sleeper, cancelled=lambda: flag.append(1) or len(flag) > 1)
        with self.assertRaises(subprocess.TimeoutExpired):
            workspace.run(sleeper, timeout=0.3)
        self.assertLess(time.monotonic()-started, 10)
        code, out, _ = workspace.run([sys.executable, "-c", "print('done')"])
        self.assertEqual((code, out.strip()), (0, b"done"))

    @unittest.skipUnless(shutil.which("ffmpeg"), "FFmpeg is required")
    def test_shot_index_leaves_nothing_after_a_decode_failure(self):
        broken = self.root/"broken.mp4"
        broken.write_bytes(b"not a video"*100)
        with self.assertRaises(ValueError):
            shot_index.measure(broken, shot_index.SETTINGS)
        self.assertEqual(self.folders(), ["broken.mp4"])

    def test_a_stopped_shot_index_leaves_no_temporary_files(self):
        # The index is held in the middle of its measuring pass, then its process tree is stopped as the worker stops a job.
        child = chr(10).join([
            "import sys, time",
            "from engine import shot_index",
            "def held(*args, **options):",
            "    open(str(options['cwd'])+'/score.txt', 'w').write('x'*100000)",
            "    print(str(options['cwd']), flush=True)",
            "    time.sleep(60)",
            "shot_index.subprocess.run = held",
            "shot_index.measure(sys.argv[1], shot_index.SETTINGS)"])
        process = subprocess.Popen([sys.executable, "-c", child, str(self.root/"source.mp4")], stdout=subprocess.PIPE, text=True,
                                   cwd=Path(__file__).resolve().parents[1])
        try:
            left = Path(process.stdout.readline().strip())
            self.assertTrue((left/"score.txt").exists())
            self.assertEqual(left.parent, self.root)
        finally:
            workspace.stop_tree(process)
            process.wait()
            process.stdout.close()
        self.assertEqual(workspace.sweep(), [left.name])
        self.assertEqual(self.folders(), [])


if __name__ == "__main__":
    unittest.main()
