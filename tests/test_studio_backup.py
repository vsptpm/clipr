"""INF-012: a Studio snapshot never takes the write lock, stays consistent while others write, and detects later changes."""
import os
import sqlite3
import tempfile
import threading
import time
import unittest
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
        with sqlite3.connect(self.live, timeout=0.1) as holder:
            holder.execute("BEGIN IMMEDIATE")                  # another process holds the write lock
            self.assertEqual(backup.check(), dict(idle=False, live={"queued": 1}))
            holder.rollback()

    def test_a_snapshot_is_taken_while_another_connection_holds_the_write_lock(self):
        dest = Path(self.folder.name)/"snap"/"s.sqlite3"
        with sqlite3.connect(self.live, timeout=0.1) as holder:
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
                    with sqlite3.connect(self.live, timeout=2) as db:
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


if __name__ == "__main__":
    unittest.main()
