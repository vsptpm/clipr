"""INF-016: old browser-regression sandbox folders are pruned by a bounded rule, and nothing else is ever removed."""
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from tests import run_browser_regression as runner

DAY = 86400


def link(source, target):
    """A directory link from source to target: a junction on Windows (no privilege needed), a symlink elsewhere."""
    if os.name=="nt":
        subprocess.run(["cmd","/c","mklink","/J",str(source),str(target)],check=True,capture_output=True)
    else:
        os.symlink(target,source,target_is_directory=True)


class SandboxRetention(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)/"storage"/"regression"
        self.base.mkdir(parents=True)
        self.now = time.time()

    def sandbox(self, days_old, suffix="abc123"):
        stamp = time.strftime("%Y%m%d-%H%M%S",time.localtime(self.now-days_old*DAY))
        folder = self.base/f"run-{stamp}-{suffix}"
        (folder/"studio").mkdir(parents=True)
        (folder/"studio"/"data.bin").write_bytes(b"x"*10)
        return folder

    def test_keeps_the_newest_and_removes_only_older_sandbox_folders(self):
        old = [self.sandbox(days) for days in range(2,12)]            # ten sandboxes, 2 to 11 days old
        current = self.sandbox(0,"cur000")
        removed = runner.prune_sandboxes(self.base,current,now=self.now)
        self.assertEqual(sorted(removed),sorted(folder.resolve() for folder in old[5:]))
        self.assertTrue(all(folder.is_dir() for folder in old[:5]),"the five newest are kept")
        self.assertFalse(any(folder.exists() for folder in old[5:]))
        self.assertTrue((current/"studio"/"data.bin").is_file(),"the run that is starting is never removed")
        self.assertEqual(runner.prune_sandboxes(self.base,current,now=self.now),[],"a second pass removes nothing")

    def test_the_current_run_is_kept_even_when_it_would_be_the_oldest(self):
        current = self.sandbox(30,"cur000")
        others = [self.sandbox(days) for days in range(2,5)]
        self.assertEqual(runner.prune_sandboxes(self.base,current,keep=0,now=self.now),[folder.resolve() for folder in others])
        self.assertTrue(current.is_dir())

    def test_a_sandbox_made_in_the_last_day_is_never_removed(self):
        recent = [self.sandbox(hours/24,f"00000{hours}") for hours in (1,2,3,4,5,6,7,8)]
        self.assertEqual(runner.prune_sandboxes(self.base,keep=0,now=self.now),[])
        self.assertTrue(all(folder.is_dir() for folder in recent))

    def test_anything_that_is_not_the_runners_own_folder_is_left_alone(self):
        for days in range(2,5):
            self.sandbox(days)
        outside = Path(self.temp.name)/"owner-data"
        outside.mkdir()
        (outside/"keep.txt").write_text("keep")
        strangers = [self.base/"run-notes", self.base/"run-20200101-000000-ABCDEF", self.base/"run-20200101-000000-abc12",
                     self.base/"xrun-20200101-000000-abc123", self.base/"run-20200101-000000-abc123-copy",
                     self.base/"run-20201350-000000-abc123"]              # the last: not a date
        for folder in strangers:
            folder.mkdir()
            (folder/"keep.txt").write_text("keep")
        (self.base/"run-20200102-000000-abc123").write_text("a file with a sandbox name")
        linked = self.base/"run-20200103-000000-abc123"                  # a link with a sandbox name
        link(linked,outside)
        inner = self.sandbox(20,"0ddba1")   # a real old sandbox holding a link
        link(inner/"linked",outside)
        nested = self.base/"run-notes"/"run-20200104-000000-abc123"      # right name, but not directly inside
        nested.mkdir()
        removed = runner.prune_sandboxes(self.base,keep=0,now=self.now)
        self.assertEqual(len(removed),4,"the three plain old sandboxes and the one holding a link")
        self.assertFalse(inner.exists())
        self.assertEqual((outside/"keep.txt").read_text(),"keep","a link is unlinked or skipped, never followed")
        self.assertTrue(all((folder/"keep.txt").is_file() for folder in strangers))
        self.assertTrue((self.base/"run-20200102-000000-abc123").is_file())
        self.assertTrue(os.path.lexists(linked))
        self.assertTrue(nested.is_dir())
        self.assertTrue(all(path.parent==self.base.resolve() and runner.SANDBOX_NAME.fullmatch(path.name) for path in removed))

    def test_the_setting_changes_how_many_are_kept_and_a_bad_one_removes_nothing(self):
        folders = [self.sandbox(days) for days in range(2,10)]            # eight
        for value in ("many","-1",""):
            with self.subTest(value=value), mock.patch.dict(os.environ,{"CLIPR_REGRESSION_KEEP":value}):
                self.assertEqual(runner.prune_sandboxes(self.base,now=self.now),[])
        self.assertTrue(all(folder.is_dir() for folder in folders))
        with mock.patch.dict(os.environ,{"CLIPR_REGRESSION_KEEP":"2"}):
            self.assertEqual(len(runner.prune_sandboxes(self.base,now=self.now)),6)
        self.assertEqual([folder.is_dir() for folder in folders],[True,True]+[False]*6)
        self.assertEqual(runner.prune_sandboxes(Path(self.temp.name)/"missing",now=self.now),[])

    def test_the_default_keeps_five(self):
        self.assertEqual(runner.SANDBOX_KEEP,5)
        with mock.patch.dict(os.environ):
            os.environ.pop("CLIPR_REGRESSION_KEEP",None)
            folders = [self.sandbox(days) for days in range(2,9)]
            self.assertEqual(len(runner.prune_sandboxes(self.base,now=self.now)),2)
        self.assertEqual(sum(folder.is_dir() for folder in folders),5)


if __name__=="__main__":
    unittest.main()
