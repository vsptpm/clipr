"""INF-012: a Studio snapshot never takes the write lock, stays consistent while others write, and detects later changes."""
import os
import sqlite3
import tempfile
import threading
import time
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from studio import backup
from studio.store import database


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.env = patch.dict(os.environ, {"CLIPR_STUDIO_DIR": self.folder.name})
        self.env.start()
        self.addCleanup(self.env.stop)
        with database() as db:
            db.execute("INSERT INTO projects (id,title) VALUES ('p1','One')")
        self.live = Path(self.folder.name)/"studio.sqlite3"

    def job(self, state, number=1):
        with database() as db:
            db.execute("INSERT INTO jobs (id,project,kind,state,created) VALUES (?,?,?,?,?)", (f"j{number}", "p1", "render", state, time.time()))

    def test_check_reports_live_jobs_without_a_lock(self):
        self.assertTrue(backup.check()["idle"])
        self.job("queued")
        with closing(sqlite3.connect(self.live, timeout=0.1)) as holder:
            holder.execute("BEGIN IMMEDIATE")                  # another process holds the write lock
            self.assertEqual(backup.check(), dict(idle=False, live={"queued": 1}))
            holder.rollback()

    def test_a_snapshot_is_taken_while_another_connection_holds_the_write_lock(self):
        dest = Path(self.folder.name)/"snap"/"s.sqlite3"
        with closing(sqlite3.connect(self.live, timeout=0.1)) as holder:
            holder.execute("BEGIN IMMEDIATE")
            holder.execute("INSERT INTO projects (id,title) VALUES ('p2','uncommitted')")
            manifest = backup.snapshot(dest)
            holder.rollback()
        self.assertEqual(manifest["integrity"], "ok")
        self.assertEqual(manifest["tables"]["projects"]["rows"], 1)   # the uncommitted row is not in the copy
        self.assertTrue(Path(str(dest)+".json").is_file())
        self.assertTrue(backup.compare(dest)["same"])

    def test_writers_are_not_blocked_by_a_snapshot(self):
        with database() as db:
            db.executemany("INSERT INTO events (job,stage,at,detail) VALUES (NULL,'x',?,?)", [(i, "y"*2000) for i in range(3000)])
        errors = []

        def write():
            try:
                for i in range(20):
                    with closing(sqlite3.connect(self.live, timeout=2)) as db, db:
                        db.execute("INSERT INTO projects (id,title) VALUES (?,?)", (f"w{i}", "w"))
            except sqlite3.Error as exc:
                errors.append(exc)
        thread = threading.Thread(target=write)
        thread.start()
        manifest = backup.snapshot(Path(self.folder.name)/"busy.sqlite3")
        thread.join()
        self.assertEqual(errors, [])
        self.assertEqual(manifest["integrity"], "ok")

    def test_compare_names_a_changed_table_and_overwrite_is_refused(self):
        dest = Path(self.folder.name)/"s.sqlite3"
        backup.snapshot(dest)
        self.job("completed")
        self.assertEqual(backup.compare(dest), dict(same=False, changed=["jobs"], tables=len(backup.hashes(self.live))))
        with self.assertRaises(FileExistsError):
            backup.snapshot(dest)

    def parts(self):
        return sorted(path.name for path in Path(self.folder.name).rglob("*.part"))

    def test_a_snapshot_completes_verifies_and_leaves_no_part_file(self):
        """INF-023: on Windows an open file cannot be renamed or removed, so every connection to the staged copy must
        be closed before it is published. The files are renamed and removed here to show that none is still open."""
        dest = Path(self.folder.name)/"snap"/"s.sqlite3"
        manifest = backup.snapshot(dest)
        self.assertEqual(manifest["integrity"], "ok")
        self.assertEqual(manifest["registry"]["verification"]["result"], "ok", manifest["registry"])
        self.assertEqual(sorted(path.name for path in dest.parent.iterdir()), ["s.sqlite3", "s.sqlite3.json"])
        self.assertEqual(self.parts(), [])
        self.assertTrue(backup.compare(dest)["same"])
        self.assertEqual(backup.verify(dest)["verification"]["result"], "ok")
        moved = dest.with_name("moved.sqlite3")
        os.replace(dest, moved)                                # fails on Windows while any connection is open
        moved.unlink()
        os.replace(self.live, self.live.with_name("live-moved.sqlite3"))   # the live database was closed as well

    def test_cli_snapshot_exits_zero_and_leaves_no_part_file(self):
        dest = Path(self.folder.name)/"cli"
        with patch("sys.stdout"):
            self.assertEqual(backup.main(["snapshot", str(dest)]), 0)
        self.assertEqual(sorted(path.name for path in dest.iterdir()), ["studio.sqlite3", "studio.sqlite3.json"])
        self.assertEqual(self.parts(), [])

    def test_a_failed_snapshot_leaves_no_part_file(self):
        dest = Path(self.folder.name)/"snap"/"s.sqlite3"
        for failing in ("check", "hashes"):                    # after the copy is staged, before and during the manifest
            with self.subTest(failing=failing), patch.object(backup, failing, side_effect=sqlite3.OperationalError("boom")):
                with self.assertRaises(sqlite3.OperationalError):
                    backup.snapshot(dest)
                self.assertEqual(list(dest.parent.iterdir()), [])
        real = os.replace
        with patch.object(backup.os, "replace", side_effect=lambda a, b: (_ for _ in ()).throw(OSError("disk full"))
                          if str(b).endswith(".json") else real(a, b)):
            with self.assertRaises(OSError):                   # the copy was published, the manifest was not
                backup.snapshot(dest)
        self.assertEqual(self.parts(), [])
        dest.unlink()
        self.assertEqual(backup.snapshot(dest)["registry"]["verification"]["result"], "ok")   # the retry succeeds
        self.assertEqual(self.parts(), [])


if __name__ == "__main__":
    unittest.main()
