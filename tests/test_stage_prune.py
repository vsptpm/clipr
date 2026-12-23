"""LFA-011: explicit, opt-in pruning of the stage store. Every store here is a temporary file."""
import io
import shutil
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from engine import stages

DAY = 86400.0


class StagePruneTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp(prefix="stage-prune-"))
        self.path = self.folder/"stages.sqlite3"
        self.store = stages.Store(self.path)
        self.addCleanup(shutil.rmtree, self.folder, True)
        self.addCleanup(self.store.close)

    def run_plan(self, run, source="sha256:old", settings=None, finish=True, complete=True):
        chunks = self.store.declare(run, [dict(source=source, kind="chunk", settings=settings or {"language": "ml"}, span=[i*600, (i+1)*600])
                                          for i in range(2)])
        [rank] = self.store.declare(run, [dict(source=source, kind="rank", settings={"clips": 5}, needs=chunks)])
        if complete:
            for key in [*chunks, rank]:
                self.assertEqual(self.store.execute(run, key, lambda report: {"text": "x"*100})[0], "completed")
        if finish:
            self.store.finish(run)
        return [*chunks, rank]

    def age(self, days, runs=(), keys=()):
        then = time.time()-days*DAY
        for run in runs:
            self.store.db.execute("UPDATE runs SET updated=?,created=? WHERE id=?", (then, then, run))
        for key in keys:
            self.store.db.execute("UPDATE stages SET updated=?,created=? WHERE key=?", (then, then, key))

    def counts(self):
        return tuple(self.store.db.execute(f"SELECT count(*) FROM {table}").fetchone()[0] for table in ("runs", "stages", "run_stages"))

    def test_dry_run_is_the_default_and_deletes_nothing(self):
        keys = self.run_plan("old-run")
        self.age(40, ["old-run"], keys)
        before = self.counts()
        report = self.store.prune(30*DAY)
        self.assertFalse(report["applied"])
        self.assertEqual([run["id"] for run in report["runs"]], ["old-run"])
        self.assertEqual(sorted(stage["key"] for stage in report["stages"]), sorted(keys))
        self.assertGreater(report["bytes"], 300)
        self.assertEqual(self.counts(), before)
        self.assertEqual(self.store.value(keys[0]), {"text": "x"*100})

    def test_apply_removes_replaced_sources_changed_settings_and_abandoned_runs_only(self):
        replaced = self.run_plan("replaced", source="sha256:old")
        settings = self.run_plan("old-settings", source="sha256:new", settings={"language": "en"})
        abandoned = self.run_plan("abandoned", source="sha256:gone", finish=False, complete=False)
        self.age(60, ["replaced", "old-settings", "abandoned"], [*replaced, *settings, *abandoned])
        current = self.run_plan("current", source="sha256:new")
        self.assertFalse(set(current) & {*replaced, *settings, *abandoned})
        report = self.store.prune(30*DAY, apply=True)
        self.assertTrue(report["applied"])
        self.assertEqual(sorted(run["id"] for run in report["runs"]), ["abandoned", "old-settings", "replaced"])
        self.assertEqual(sorted(stage["key"] for stage in report["stages"]), sorted([*replaced, *settings, *abandoned]))
        self.assertEqual(report["kept"], dict(runs=1, stages=3))
        self.assertEqual(self.counts(), (1, 3, 3))
        for key in current:
            self.assertEqual(self.store.value(key), {"text": "x"*100})
        self.assertEqual(self.store.status("current")["counts"]["completed"], 3)
        self.assertIsNone(self.store.get(replaced[0]))
        again = self.store.prune(30*DAY, apply=True)
        self.assertEqual((again["runs"], again["stages"]), ([], []))

    def test_old_results_a_recent_run_reuses_or_reads_are_kept(self):
        keys = self.run_plan("first")
        self.age(60, ["first"], keys)
        # A later run declares the same work: it reuses the stored results, so they are not stale.
        self.assertEqual(self.run_plan("second", complete=False), keys)
        report = self.store.prune(30*DAY, apply=True)
        self.assertEqual([run["id"] for run in report["runs"]], ["first"])
        self.assertEqual(report["stages"], [])
        self.assertEqual(self.store.status("second")["counts"]["completed"], 3)
        # An old stage that a recently changed stage needs is kept with it, even when its own run is gone.
        chunks = self.run_plan("third", source="sha256:c", finish=True)
        self.age(60, ["third"], chunks[:2])
        report = self.store.prune(30*DAY, apply=True)
        self.assertEqual(report["stages"], [])
        self.assertEqual(self.store.value(chunks[2]), {"text": "x"*100})    # still valid: its inputs are present

    def test_a_live_run_is_never_touched(self):
        keys = self.run_plan("live", finish=False, complete=False)
        self.assertEqual(self.store.claim(keys[0], "live"), "claimed")
        self.age(60, ["live"], keys)
        self.store.db.execute("UPDATE stages SET beat=? WHERE key=?", (time.time(), keys[0]))    # held by this live process
        report = self.store.prune(30*DAY, apply=True)
        self.assertEqual((report["runs"], report["stages"]), ([], []))
        self.assertEqual(self.store.get(keys[0])["state"], "running")
        self.assertTrue(self.store.complete(keys[0], {"ok": True}))
        # Once its owner's lease has run out and nothing has moved for the whole period, it is an abandoned run.
        self.assertEqual(self.store.claim(keys[1], "live"), "claimed")
        self.age(60, ["live"], keys)
        self.store.db.execute("UPDATE stages SET beat=? WHERE key=?", (time.time()-60*DAY, keys[1]))
        self.assertEqual(len(self.store.prune(30*DAY)["stages"]), 3)

    def test_nothing_prunes_without_being_asked(self):
        keys = self.run_plan("old-run")
        self.age(400, ["old-run"], keys)
        before = self.counts()
        other = stages.Store(self.path)
        self.addCleanup(other.close)
        other.declare("new-run", [dict(source="sha256:n", kind="chunk")])
        other.recover()
        other.status("new-run")
        self.assertEqual(self.counts(), (before[0]+1, before[1]+1, before[2]+1))
        with self.assertRaises(ValueError):
            self.store.prune(0, apply=True)
        self.assertEqual(self.counts(), (before[0]+1, before[1]+1, before[2]+1))

    def test_command_line_reports_by_default_and_needs_apply_to_delete(self):
        keys = self.run_plan("old-run")
        self.age(40, ["old-run"], keys)
        before = self.counts()

        def call(*arguments):
            output = io.StringIO()
            with redirect_stdout(output):
                code = stages.main(["prune", "--store", str(self.path), *arguments])
            return code, output.getvalue()

        code, text = call("--older-than-days", "30")
        self.assertEqual(code, 0)
        self.assertIn("Would remove run old-run", text)
        self.assertIn("Would remove 1 runs and 3 stage results", text)
        self.assertIn("Nothing was deleted: add --apply", text)
        self.assertEqual(self.counts(), before)
        code, text = call("--older-than-days", "90", "--apply")
        self.assertIn("Removed 0 runs and 0 stage results", text)
        self.assertEqual(self.counts(), before)
        code, text = call("--older-than-days", "30", "--apply")
        self.assertIn("Removed 1 runs and 3 stage results", text)
        self.assertNotIn("add --apply", text)
        self.assertEqual(self.counts(), (0, 0, 0))
        missing = self.folder/"absent.sqlite3"
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(stages.main(["prune", "--store", str(missing), "--older-than-days", "1", "--apply"]), 0)
        self.assertIn("nothing to prune", output.getvalue())
        self.assertFalse(missing.exists())
        with self.assertRaises(SystemExit), redirect_stdout(io.StringIO()):
            import contextlib
            with contextlib.redirect_stderr(io.StringIO()):
                stages.main(["prune", "--store", str(self.path)])        # an age is always required


if __name__ == "__main__":
    unittest.main()
