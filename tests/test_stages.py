import json
import shutil
import tempfile
import threading
import unittest
from pathlib import Path

from engine import stages
from engine.workspace import Cancelled

SOURCE = "sha256:abc"


class StageStoreTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp(prefix="stage-test-"))
        self.path = self.folder/"stages.sqlite3"
        self.store = stages.Store(self.path)
        self.addCleanup(shutil.rmtree, self.folder, True)
        self.addCleanup(self.store.close)

    def plan(self, run="run-1", source=SOURCE, settings=None, store=None):
        store = store or self.store
        chunks = store.declare(run, [dict(source=source, kind="chunk", settings=settings or {"language": "ml"}, span=[i*600, (i+1)*600],
                                          cost=dict(tokens=50_000, requests=1)) for i in range(3)])
        [rank] = store.declare(run, [dict(source=source, kind="rank", settings={"clips": 5}, needs=chunks, cost=dict(tokens=20_000, requests=1))])
        return chunks, rank

    def test_lifecycle_and_dependencies(self):
        chunks, rank = self.plan()
        self.assertEqual({self.store.get(key)["state"] for key in [*chunks, rank]}, {"pending"})
        self.assertEqual(self.store.claim(rank), "blocked")
        self.assertEqual(self.store.claim(chunks[0], "run-1"), "claimed")
        self.assertEqual(self.store.get(chunks[0])["state"], "running")
        self.assertTrue(self.store.beat(chunks[0], 0.5, "halfway"))
        self.assertEqual((self.store.get(chunks[0])["progress"], self.store.get(chunks[0])["detail"]), (0.5, "halfway"))
        self.assertTrue(self.store.complete(chunks[0], {"segments": [1]}))
        self.assertEqual(self.store.claim(chunks[0]), "completed")
        self.assertEqual(self.store.claim(chunks[1], "run-1"), "claimed")
        self.store.fail(chunks[1], "decode failed")
        record = self.store.get(chunks[1])
        self.assertEqual((record["state"], record["attempts"], record["detail"]), ("failed", 1, "decode failed"))
        status = self.store.status("run-1")
        self.assertEqual(status["counts"], dict(pending=2, running=0, completed=1, failed=1, cancelled=0))
        self.assertEqual(status["unread"], [[600, 1200]])            # the interval a failed stage left unread
        self.assertNotIn("value", status["stages"][0])

    def test_completion_is_atomic_and_belongs_to_the_claimer(self):
        chunks, _ = self.plan()
        other = stages.Store(self.path)
        self.addCleanup(other.close)
        self.assertEqual(self.store.claim(chunks[0]), "claimed")
        self.assertEqual(other.claim(chunks[0]), "busy")
        self.assertFalse(other.complete(chunks[0], {"stolen": True}))
        self.assertFalse(other.beat(chunks[0]))
        self.assertIsNone(other.value(chunks[0]))
        self.assertTrue(self.store.complete(chunks[0], {"a": 1}))
        self.assertFalse(self.store.complete(chunks[0], {"a": 2}))    # a finished stage is not written twice
        self.assertEqual(other.value(chunks[0]), {"a": 1})

    def test_input_and_output_fingerprints_are_separate(self):
        chunks, rank = self.plan()
        self.assertEqual(self.plan("run-2")[0], chunks)               # same inputs, same keys, whatever the run
        self.assertNotEqual(self.plan("run-3", settings={"language": "en"})[0], chunks)
        self.assertNotEqual(self.plan("run-4", source="sha256:other")[0], chunks)
        for key, value in zip(chunks[:2], ({"x": 1}, {"x": 1})):
            self.store.claim(key)
            self.store.complete(key, value)
        first, second = self.store.get(chunks[0]), self.store.get(chunks[1])
        self.assertNotEqual(first["key"], second["key"])
        self.assertEqual(first["output"], second["output"])           # equal results, different inputs
        self.assertEqual(len(first["output"]), 64)

    def test_a_resumed_run_repeats_no_completed_stage(self):
        chunks, rank = self.plan()
        ran = []

        def work(name, fail=False):
            def body(report):
                ran.append(name)
                if fail:
                    raise ValueError("provider failed")
                report(0.5, "working")
                return {"name": name}
            return body

        self.assertEqual(self.store.execute("run-1", chunks[0], work("c0")), ("completed", {"name": "c0"}))
        self.assertEqual(self.store.execute("run-1", chunks[1], work("c1", fail=True)), ("failed", None))
        # A new process and a new run declare the same work.
        again = stages.Store(self.path)
        self.addCleanup(again.close)
        chunks2, rank2 = self.plan("run-2", store=again)
        self.assertEqual((chunks2, rank2), (chunks, rank))
        self.assertEqual(again.execute("run-2", chunks[0], work("c0")), ("reused", {"name": "c0"}))
        self.assertEqual(again.execute("run-2", chunks[1], work("c1"))[0], "completed")
        self.assertEqual(again.execute("run-2", chunks[2], work("c2"))[0], "completed")
        self.assertEqual(again.execute("run-2", rank, work("rank"))[0], "completed")
        self.assertEqual(ran, ["c0", "c1", "c1", "c2", "rank"])
        self.assertEqual(again.get(rank)["consumed"], {key: again.get(key)["output"] for key in chunks})
        self.assertEqual(again.execute("run-3", rank, work("rank")), ("reused", {"name": "rank"}))

    def test_a_stage_that_keeps_failing_is_given_up_and_blocks_only_its_dependants(self):
        chunks, rank = self.plan()
        boom = lambda report: (_ for _ in ()).throw(ValueError("boom"))
        for _ in range(3):
            self.assertEqual(self.store.execute("run-1", chunks[1], boom, attempts=3)[0], "failed")
        self.assertEqual(self.store.execute("run-1", chunks[1], boom, attempts=3), ("abandoned", None))
        self.assertEqual(self.store.execute("run-1", chunks[2], lambda report: 1), ("completed", 1))
        plan = self.store.schedule("run-1", attempts=3)
        self.assertEqual((plan["run"], plan["abandoned"], plan["blocked"]), ([chunks[0]], [chunks[1]], [rank]))

    def test_interrupted_stages_recover_and_live_ones_are_left_alone(self):
        chunks, _ = self.plan()
        self.store.claim(chunks[0])
        self.store.claim(chunks[1])
        dead = json.dumps(dict(app="clipr", pid=2**22+999, started=1.0, token="gone"))
        self.store.db.execute("UPDATE stages SET owner=? WHERE key=?", (dead, chunks[0]))
        fresh = stages.Store(self.path)
        self.addCleanup(fresh.close)
        self.assertEqual(fresh.recover(), [chunks[0]])                # its process is gone
        self.assertEqual(fresh.get(chunks[0])["state"], "pending")
        self.assertEqual(fresh.get(chunks[1])["state"], "running")    # alive and within its lease
        self.assertEqual(fresh.claim(chunks[1]), "busy")
        expired = stages.Store(self.path, lease=0.0)
        self.addCleanup(expired.close)
        self.assertEqual(expired.claim(chunks[1]), "claimed")         # the lease ran out: taken over
        self.assertFalse(self.store.complete(chunks[1], {"late": True}))
        self.assertEqual(expired.get(chunks[1])["detail"], "resumed after interruption")

    def test_changed_inputs_invalidate_what_read_them(self):
        chunks, rank = self.plan()
        for key in chunks:
            self.store.execute("run-1", key, lambda report: {"v": 1})
        self.store.execute("run-1", rank, lambda report: {"rank": 1})
        self.assertEqual(self.store.value(rank), {"rank": 1})
        self.assertEqual(sorted(self.store.invalidate(chunks[0], "source re-read")), sorted([chunks[0], rank]))
        self.assertIsNone(self.store.value(rank))
        self.assertEqual(self.store.value(chunks[1]), {"v": 1})       # siblings are untouched
        # The dependency runs again and gives another answer: the dependant must not be reused silently.
        self.store.execute("run-1", chunks[0], lambda report: {"v": 1})
        self.store.execute("run-1", rank, lambda report: {"rank": 1})
        self.store.db.execute("UPDATE stages SET output='changed' WHERE key=?", (chunks[0],))
        self.assertIsNone(self.store.value(rank))
        self.assertEqual(self.store.get(rank)["detail"], f"input changed: {chunks[0]}")
        self.assertEqual(self.store.claim(rank), "claimed")
        # A stage may also read stages it could only name while running. They invalidate it the same way.
        [late] = self.store.declare("run-1", [dict(source=SOURCE, kind="summary")])
        self.store.claim(late)
        self.assertTrue(self.store.depend(late, [chunks[1]]))
        self.store.complete(late, {"summary": 1})
        self.assertEqual(self.store.get(late)["consumed"], {chunks[1]: self.store.get(chunks[1])["output"]})
        self.assertIn(late, self.store.invalidate(chunks[1], "re-read"))
        self.assertEqual(self.store.claim(late), "claimed")          # not blocked: it names its inputs again when it runs

    def test_budget_is_enforced_from_the_stored_state(self):
        chunks, rank = self.plan()
        first = self.store.schedule("run-1", tokens_left=120_000)
        self.assertEqual((first["run"], first["deferred"], first["blocked"]), (chunks[:2], chunks[2:], [rank]))
        for key in first["run"]:
            self.store.execute("run-1", key, lambda report: 1)
        second = self.store.schedule("run-1", tokens_left=120_000)
        self.assertEqual((second["run"], second["blocked"]), (chunks[2:], [rank]))
        self.assertEqual(self.store.schedule("run-1", requests_left=0)["deferred"], chunks[2:])
        self.store.execute("run-1", chunks[2], lambda report: 1)
        self.store.execute("run-1", rank, lambda report: 1)
        self.assertTrue(self.store.schedule("run-1")["complete"])

    def test_cancelling_a_run_stops_its_running_stage_and_keeps_finished_ones(self):
        chunks, _ = self.plan()
        self.store.execute("run-1", chunks[0], lambda report: {"kept": True})
        reached = threading.Event()

        def slow(report):
            reached.set()
            for _ in range(500):
                report(0.1, "working")
                threading.Event().wait(0.01)
            return {"finished": True}

        outcome = []

        def runner():
            with stages.Store(self.path) as other:
                try:
                    outcome.append(other.execute("run-1", chunks[1], slow))
                except Cancelled:
                    outcome.append("cancelled")

        thread = threading.Thread(target=runner)
        thread.start()
        reached.wait(5)
        self.store.cancel("run-1")
        thread.join(10)
        self.assertEqual(outcome, ["cancelled"])
        self.assertEqual(self.store.get(chunks[1])["state"], "cancelled")
        self.assertEqual(self.store.value(chunks[0]), {"kept": True})
        self.assertTrue(self.store.cancelled("run-1"))
        # Declaring the work again resumes it.
        self.plan()
        self.assertFalse(self.store.cancelled("run-1"))
        self.assertEqual(self.store.execute("run-1", chunks[1], lambda report: 2), ("completed", 2))

    def test_an_exhausted_stage_stays_abandoned_until_it_is_reopened_and_only_failed_stages_reopen(self):
        chunks, rank = self.plan()
        boom = lambda report: (_ for _ in ()).throw(RuntimeError("provider said 503"))
        self.assertEqual(self.store.execute("run-1", chunks[0], lambda report: {"ok": 0}), ("completed", {"ok": 0}))
        for _ in range(2):
            self.assertEqual(self.store.execute("run-1", chunks[1], boom, attempts=2), ("failed", None))
        calls = []
        again = lambda report: calls.append(1) or {"ok": 1}
        # Used up: no later run, and no other process, tries it again.
        self.assertEqual(self.store.execute("run-2", chunks[1], again, attempts=2), ("abandoned", None))
        self.plan("run-3")
        with stages.Store(self.path) as other:
            self.assertEqual(other.execute("run-3", chunks[1], again, attempts=2), ("abandoned", None))
        self.assertEqual(calls, [])
        self.assertEqual(self.store.claim(chunks[2], "run-1"), "claimed")          # a stage in flight
        self.assertEqual(self.store.reopen([*chunks, rank], "the owner asked"), [chunks[1]])
        record = self.store.get(chunks[1])
        self.assertEqual((record["state"], record["attempts"], record["retries"], record["detail"]), ("pending", 0, 1, "the owner asked"))
        self.assertEqual(self.store.value(chunks[0]), {"ok": 0})                   # finished work is kept
        self.assertEqual(self.store.get(chunks[2])["state"], "running")            # and work in flight is not taken away
        self.assertEqual(self.store.execute("run-3", chunks[1], again, attempts=2), ("completed", {"ok": 1}))
        self.assertEqual(self.store.reopen(chunks), [])                            # nothing failed: nothing to reopen
        self.assertEqual(calls, [1])
        self.assertEqual([stage["retries"] for stage in self.store.status("run-1")["stages"]][:3], [0, 1, 0])

    def test_a_store_made_before_retries_were_counted_is_upgraded_in_place(self):
        import sqlite3
        old = self.folder/"old.sqlite3"
        db = sqlite3.connect(old)
        db.executescript(stages.SCHEMA)
        db.execute("INSERT INTO stages(key,source,kind,state,attempts) VALUES('k','s','chunk','failed',3)")
        db.commit(); db.close()
        with stages.Store(old) as store, stages.Store(old) as second:
            self.assertEqual(store.get("k")["retries"], 0)
            self.assertEqual(second.reopen(["k"]), ["k"])
            self.assertEqual(store.get("k")["retries"], 1)

    def test_concurrent_claims_give_each_stage_to_one_worker(self):
        chunks, _ = self.plan()
        wins, lock = [], threading.Lock()

        def worker():
            with stages.Store(self.path) as store:
                for key in chunks:
                    state, _ = store.execute("run-1", key, lambda report: threading.Event().wait(0.05) or {"ok": 1})
                    with lock:
                        wins.append((key, state))

        threads = [threading.Thread(target=worker) for _ in range(4)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(20)
        for key in chunks:
            self.assertEqual(sum(1 for item in wins if item == (key, "completed")), 1)
        self.assertTrue(all(state in ("completed", "reused", "busy") for _, state in wins))


if __name__ == "__main__":
    unittest.main()
