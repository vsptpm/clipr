"""INF-011: the idle Studio worker looks for work without taking the write lock or recreating SQLite's WAL files."""
import os
import sqlite3
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from studio import worker
from studio.store import database
from tests.studio_support import temporary_studio


class IdleWorkerTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.env = patch.dict(os.environ, {"CLIPR_STUDIO_DIR": self.folder.name, "CLIPR_STATE_DIR": self.folder.name})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.addCleanup(lambda: [db.close() for db in worker._reader.values()] and None or worker._reader.clear())
        with database():
            pass

    def add(self, state="queued", due=None):
        with database() as db:
            db.execute("INSERT INTO jobs (id,project,kind,payload,state,stage,created) VALUES (?,?,?,?,?,?,?)",
                       ("j1", None, "render", "{}", state, state, time.time()))
            if due is not None:
                db.execute("INSERT INTO job_schedule (job,due) VALUES (?,?)", ("j1", due))

    def test_an_empty_queue_is_seen_without_claiming(self):
        self.assertFalse(worker.queued())
        self.add(state="completed")
        self.assertFalse(worker.queued())

    def test_a_queued_job_is_seen_through_the_kept_connection(self):
        self.assertFalse(worker.queued())
        kept = dict(worker._reader)
        self.add()
        self.assertTrue(worker.queued())
        self.assertEqual(kept, worker._reader)

    def test_a_job_scheduled_later_is_not_ready(self):
        self.add(due=time.time()+3600)
        self.assertFalse(worker.queued())

    def test_a_database_error_falls_back_to_claiming(self):
        with patch("studio.worker.sqlite3.connect", side_effect=sqlite3.OperationalError("locked")):
            worker._reader.clear()
            self.assertTrue(worker.queued())

    def test_a_new_studio_folder_gets_a_new_connection(self):
        self.assertFalse(worker.queued())
        with temporary_studio() as other, patch.dict(os.environ, {"CLIPR_STUDIO_DIR": other}):
            with database():
                pass
            self.assertFalse(worker.queued())
            self.assertEqual(list(worker._reader), [Path(other).resolve()/"studio.sqlite3"])

    def test_the_idle_loop_does_not_claim(self):
        with patch("studio.worker.claim", side_effect=AssertionError("claimed while idle")):
            worker.work(once=True)


if __name__ == "__main__":
    unittest.main()
