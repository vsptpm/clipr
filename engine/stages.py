"""Persistent records of analysis stages, so interrupted work continues instead of starting again.

A stage is one unit of work on one source: a transcript chunk today, a discovery request or a verification
window later. Its key is a fingerprint of its inputs (source revision, kind, settings, interval and the keys
it depends on). Its output has a separate fingerprint. A completed stage is reused by any later run that
declares the same inputs, and is invalidated when a stage it read has since produced a different output.

Nothing here calls a provider. docs/LONG_FORM_ANALYSIS.md describes the lifecycle.
"""
import json
import sqlite3
import time
from uuid import uuid4

from . import long_form
from .routing import digest, state_dir
from .workspace import Cancelled, alive, owner

VERSION = "stage-store-v1"
STATES = ("pending", "running", "completed", "failed", "cancelled")
SCHEMA = """
CREATE TABLE IF NOT EXISTS stages (
  key TEXT PRIMARY KEY, source TEXT NOT NULL, kind TEXT NOT NULL, span TEXT, settings TEXT, needs TEXT, cost TEXT,
  state TEXT NOT NULL, attempts INTEGER NOT NULL, progress REAL, detail TEXT, owner TEXT, run TEXT, beat REAL,
  reads TEXT, consumed TEXT, output TEXT, value TEXT, seconds REAL, created REAL, updated REAL
);
CREATE TABLE IF NOT EXISTS runs (
  id TEXT PRIMARY KEY, source TEXT, state TEXT NOT NULL, detail TEXT, created REAL, updated REAL
);
CREATE TABLE IF NOT EXISTS run_stages (
  run TEXT NOT NULL, key TEXT NOT NULL, position INTEGER NOT NULL, PRIMARY KEY (run, key)
);
"""


def stage_key(source, kind, settings=None, span=None, needs=()):
    """Input fingerprint of a stage. Any change to what it reads gives a different key."""
    return long_form.stage_key(source, kind, [VERSION, settings, sorted(needs)], list(span) if span else None)


class Store:
    def __init__(self, path=None, lease=120.0):
        self.db = sqlite3.connect(path or state_dir()/"stages.sqlite3", timeout=30, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript(SCHEMA)
        if "retries" not in {row["name"] for row in self.db.execute("PRAGMA table_info(stages)")}:
            try:
                self.db.execute("ALTER TABLE stages ADD COLUMN retries INTEGER NOT NULL DEFAULT 0")
            except sqlite3.OperationalError:     # another process added it between the check and the change
                pass
        self.lease = lease
        self.owner = json.dumps(dict(owner(), token=uuid4().hex), sort_keys=True)

    def close(self):
        self.db.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    # ---- declaring work -------------------------------------------------------------------------------

    def declare(self, run, stages):
        """Record the stages of a run and return their keys. Stages that exist keep their state."""
        now, keys = time.time(), []
        self.db.execute("BEGIN IMMEDIATE")
        try:
            for stage in stages:
                needs = sorted(stage.get("needs", ()))
                key = stage_key(stage["source"], stage["kind"], stage.get("settings"), stage.get("span"), needs)
                self.db.execute(
                    "INSERT OR IGNORE INTO stages(key,source,kind,span,settings,needs,cost,state,attempts,progress,created,updated) "
                    "VALUES(?,?,?,?,?,?,?,'pending',0,0,?,?)",
                    (key, stage["source"], stage["kind"], json.dumps(stage.get("span")), json.dumps(stage.get("settings"), sort_keys=True),
                     json.dumps(needs), json.dumps(stage.get("cost") or {}), now, now))
                self.db.execute("INSERT OR IGNORE INTO runs VALUES(?,?,'active','',?,?)", (run, stage["source"], now, now))
                position = self.db.execute("SELECT COUNT(*) FROM run_stages WHERE run=?", (run,)).fetchone()[0]
                self.db.execute("INSERT OR IGNORE INTO run_stages VALUES(?,?,?)", (run, key, position))
                keys.append(key)
            self.db.execute("UPDATE runs SET state='active',updated=? WHERE id=? AND state!='active'", (now, run))
            self.db.execute("COMMIT")
        except BaseException:
            self.db.execute("ROLLBACK")
            raise
        self.recover()
        for key in keys:
            self.reconcile(key)
        return keys

    def row(self, key):
        return self.db.execute("SELECT * FROM stages WHERE key=?", (key,)).fetchone()

    def get(self, key):
        """A stage record with its JSON fields decoded, or None."""
        row = self.row(key)
        if row is None:
            return None
        record = dict(row)
        for field in ("span", "settings", "needs", "cost", "reads", "consumed", "value", "owner"):
            record[field] = json.loads(record[field]) if record[field] else None
        return record

    def value(self, key):
        """The output of a completed stage whose inputs still hold, otherwise None."""
        self.reconcile(key)
        row = self.row(key)
        return json.loads(row["value"]) if row is not None and row["state"] == "completed" else None

    # ---- compatibility --------------------------------------------------------------------------------

    def reconcile(self, key):
        """Reset a completed stage whose dependencies have produced different output since. True if it was reset."""
        row = self.row(key)
        if row is None or row["state"] != "completed":
            return False
        consumed = json.loads(row["consumed"] or "{}")
        for need in self.inputs(row):
            self.reconcile(need)
            other = self.row(need)
            if other is None or other["state"] != "completed" or other["output"] != consumed.get(need):
                self.invalidate(key, f"input changed: {need}")
                return True
        return False

    @staticmethod
    def inputs(row):
        """Every stage this one read: the dependencies it declared and those it found while running."""
        return sorted({*json.loads(row["needs"] or "[]"), *json.loads(row["reads"] or "[]")})

    def depend(self, key, keys):
        """Record stages that a running stage reads but could not name when it was declared."""
        return bool(self.db.execute("UPDATE stages SET reads=? WHERE key=? AND state='running' AND owner=?",
                                    (json.dumps(sorted(keys)), key, self.owner)).rowcount)

    def invalidate(self, key, reason="invalidated", cascade=True):
        """Discard a stage's result so it runs again, with everything that read it. Returns the keys reset."""
        reset, queue = [], [key]
        while queue:
            current = queue.pop()
            changed = self.db.execute(
                "UPDATE stages SET state='pending',value=NULL,output=NULL,consumed=NULL,reads=NULL,progress=0,attempts=0,detail=?,updated=? "
                "WHERE key=? AND state!='running'", (reason, time.time(), current)).rowcount
            if not changed:
                continue
            reset.append(current)
            if cascade:
                queue.extend(row["key"] for row in self.db.execute(
                    "SELECT key FROM stages WHERE (needs LIKE ? OR reads LIKE ?) AND state IN ('completed','failed')",
                    (f'%"{current}"%', f'%"{current}"%')))
        return reset

    def reopen(self, keys, reason="retry authorised"):
        """Let failed stages be tried again. Returns the keys reopened.

        A stage that has failed its allowed attempts is otherwise left alone for good, so that nothing retries a
        request without end. This is the way back, and it is for an explicit decision by whoever starts the run: no
        resume, deferral or restart calls it. Only failed stages change. A completed stage keeps its result, and a
        running one stays with its owner, so nothing finished is done twice and nothing in flight is sent twice. The
        attempt count starts again and `retries` records how many times that has been granted.
        """
        reopened, now = [], time.time()
        for key in keys:
            if self.db.execute("UPDATE stages SET state='pending',attempts=0,retries=retries+1,progress=0,detail=?,updated=? "
                               "WHERE key=? AND state='failed'", (str(reason)[:500], now, key)).rowcount:
                reopened.append(key)
        return reopened

    def recover(self):
        """Return stages left running by a process that has gone, or whose lease ran out, to pending."""
        recovered, now = [], time.time()
        for row in self.db.execute("SELECT key,owner,beat FROM stages WHERE state='running'").fetchall():
            if self.held(row, now):
                continue
            changed = self.db.execute(
                "UPDATE stages SET state='pending',owner=NULL,detail='interrupted; will resume',updated=? "
                "WHERE key=? AND state='running' AND owner=?", (now, row["key"], row["owner"])).rowcount
            if changed:
                recovered.append(row["key"])
        return recovered

    def held(self, row, now):
        record = json.loads(row["owner"] or "{}")
        return alive(record) and now-(row["beat"] or 0) <= self.lease

    # ---- running a stage ------------------------------------------------------------------------------

    def claim(self, key, run=None):
        """Take a stage for this process. Returns claimed, completed, busy or blocked."""
        self.reconcile(key)
        now = time.time()
        self.db.execute("BEGIN IMMEDIATE")
        try:
            row = self.row(key)
            if row is None:
                raise KeyError(key)
            if row["state"] == "completed":
                result = "completed"
            elif row["state"] == "running" and self.held(row, now):
                result = "busy"
            elif any(other is None or other["state"] != "completed"
                     for other in (self.row(need) for need in json.loads(row["needs"] or "[]"))):
                result = "blocked"
            else:
                detail = "resumed after interruption" if row["state"] == "running" else ""
                self.db.execute("UPDATE stages SET state='running',owner=?,run=?,beat=?,progress=0,detail=?,updated=? WHERE key=?",
                                (self.owner, run, now, detail, now, key))
                result = "claimed"
            self.db.execute("COMMIT")
        except BaseException:
            self.db.execute("ROLLBACK")
            raise
        return result

    def beat(self, key, progress=None, detail=None):
        """Report progress on a claimed stage. False when the stage is no longer this process's to run."""
        now = time.time()
        return bool(self.db.execute(
            "UPDATE stages SET beat=?,progress=COALESCE(?,progress),detail=COALESCE(?,detail),updated=? "
            "WHERE key=? AND state='running' AND owner=?", (now, progress, detail, now, key, self.owner)).rowcount)

    def complete(self, key, value, seconds=None):
        """Store the result and mark the stage completed in one statement. False if the stage was taken away."""
        text = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
        row = self.row(key)
        consumed = {need: self.row(need)["output"] for need in self.inputs(row)} if row else {}
        now = time.time()
        return bool(self.db.execute(
            "UPDATE stages SET state='completed',value=?,output=?,consumed=?,progress=1,detail='',seconds=?,owner=NULL,updated=? "
            "WHERE key=? AND state='running' AND owner=?",
            (text, digest(text), json.dumps(consumed), seconds, now, key, self.owner)).rowcount)

    def fail(self, key, detail):
        self.db.execute("UPDATE stages SET state='failed',attempts=attempts+1,detail=?,owner=NULL,updated=? "
                        "WHERE key=? AND state='running' AND owner=?", (str(detail)[:500], time.time(), key, self.owner))

    def release(self, key, state="cancelled", detail="cancelled"):
        self.db.execute("UPDATE stages SET state=?,detail=?,owner=NULL,updated=? WHERE key=? AND state='running' AND owner=?",
                        (state, detail, time.time(), key, self.owner))

    def execute(self, run, key, work, attempts=3):
        """Run one stage unless it is already done. `work(report)` returns the value; `report(progress, detail)`
        raises Cancelled when the run is cancelled. Returns (state, value)."""
        row = self.row(key)
        if row is not None and row["state"] == "failed" and row["attempts"] >= attempts:
            return "abandoned", None
        status = self.claim(key, run)
        if status == "completed":
            return "reused", self.value(key)
        if status != "claimed":
            return status, None
        started = time.monotonic()

        def report(progress=None, detail=None):
            if not self.beat(key, progress, detail) or self.cancelled(run):
                raise Cancelled()

        try:
            report()
            value = work(report)
        except Cancelled:
            self.release(key)
            raise
        except BaseException as exc:
            self.fail(key, f"{type(exc).__name__}: {exc}")
            if not isinstance(exc, Exception):
                raise
            return "failed", None
        if not self.complete(key, value, round(time.monotonic()-started, 3)):
            return "busy", None
        return "completed", value

    # ---- runs -----------------------------------------------------------------------------------------

    def cancel(self, run):
        """Ask a run to stop. Its running stages become cancelled; finished stages stay."""
        now = time.time()
        self.db.execute("UPDATE runs SET state='cancelled',updated=? WHERE id=?", (now, run))
        self.db.execute("UPDATE stages SET state='cancelled',detail='cancelled',owner=NULL,updated=? "
                        "WHERE state='running' AND run=?", (now, run))

    def cancelled(self, run):
        row = self.db.execute("SELECT state FROM runs WHERE id=?", (run,)).fetchone()
        return bool(row and row["state"] == "cancelled")

    def finish(self, run, state="completed", detail=""):
        self.db.execute("UPDATE runs SET state=?,detail=?,updated=? WHERE id=? AND state='active'", (state, detail, time.time(), run))

    def status(self, run):
        """Stage states, progress and diagnostics for a run, without the stored values."""
        rows = self.db.execute(
            "SELECT s.key,s.kind,s.span,s.state,s.attempts,s.retries,s.progress,s.detail,s.seconds,s.needs,s.cost FROM run_stages r "
            "JOIN stages s ON s.key=r.key WHERE r.run=? ORDER BY r.position", (run,)).fetchall()
        stages = [dict(row, span=json.loads(row["span"] or "null"), needs=json.loads(row["needs"] or "[]"),
                       cost=json.loads(row["cost"] or "{}")) for row in rows]
        counts = {state: sum(stage["state"] == state for stage in stages) for state in STATES}
        record = self.db.execute("SELECT state,detail FROM runs WHERE id=?", (run,)).fetchone()
        return dict(run=run, state=record["state"] if record else None, counts=counts, stages=stages,
                    unread=[stage["span"] for stage in stages if stage["state"] == "failed" and stage["span"]])

    def schedule(self, run, tokens_left=float("inf"), youtube_left=float("inf"), requests_left=float("inf"), attempts=3):
        """What may run now within a budget. Nothing over budget is returned in `run`."""
        stages = self.status(run)["stages"]
        plan = [dict(key=stage["key"], needs=stage["needs"], tokens=stage["cost"].get("tokens", 0),
                     youtubeSeconds=stage["cost"].get("youtubeSeconds", 0), requests=stage["cost"].get("requests", 0))
                for stage in stages]
        return long_form.schedule(
            plan, done=[stage["key"] for stage in stages if stage["state"] == "completed"],
            failed={stage["key"]: stage["attempts"] for stage in stages if stage["state"] == "failed"},
            tokens_left=tokens_left, youtube_left=youtube_left, requests_left=requests_left, attempts=attempts)

    # ---- housekeeping ---------------------------------------------------------------------------------

    def prune(self, older_than, apply=False, now=None):
        """List, and with `apply` delete, the runs and stage results nothing has used for `older_than` seconds (LFA-011).

        Nothing calls this automatically, and without `apply` it only reads. A replaced source or changed settings give
        new stage keys, so the old results are simply never declared again; an abandoned run is one nobody finished.
        Both are recognised the same way: by having had no activity since the cutoff. Kept, whatever their age:
        every run declared, cancelled or finished since the cutoff, or with a stage that changed since then; every
        stage of a kept run; every stage a live process holds, with its run; and every stage a kept stage read.
        """
        if not older_than > 0:
            raise ValueError("Give a positive age in seconds")
        now = time.time() if now is None else now
        cutoff = now-older_than
        self.db.execute("BEGIN IMMEDIATE" if apply else "BEGIN")
        try:
            stages = {row["key"]: row for row in self.db.execute(
                "SELECT key,source,kind,state,owner,run,beat,needs,reads,updated,length(value) AS size FROM stages")}
            runs = {row["id"]: row for row in self.db.execute("SELECT id,source,state,updated FROM runs")}
            members = {}
            for row in self.db.execute("SELECT run,key FROM run_stages"):
                members.setdefault(row["run"], set()).add(row["key"])
            held = {key for key, row in stages.items() if row["state"] == "running" and self.held(row, now)}
            recent = {key for key, row in stages.items() if (row["updated"] or 0) >= cutoff} | held
            kept_runs = {run for run, row in runs.items() if (row["updated"] or 0) >= cutoff or members.get(run, set()) & recent}
            kept_runs |= {stages[key]["run"] for key in held if stages[key]["run"] in runs}
            kept, queue = set(), [*recent, *(key for run in kept_runs for key in members.get(run, ()))]
            while queue:
                key = queue.pop()
                if key in kept or key not in stages:
                    continue
                kept.add(key)
                queue.extend(self.inputs(stages[key]))
            old_runs = sorted((run for run in runs if run not in kept_runs), key=lambda run: (runs[run]["updated"] or 0, run))
            old_stages = sorted((key for key in stages if key not in kept), key=lambda key: (stages[key]["updated"] or 0, key))
            if apply:
                self.db.executemany("DELETE FROM run_stages WHERE run=?", [(run,) for run in old_runs])
                self.db.executemany("DELETE FROM runs WHERE id=?", [(run,) for run in old_runs])
                self.db.executemany("DELETE FROM run_stages WHERE key=?", [(key,) for key in old_stages])
                self.db.executemany("DELETE FROM stages WHERE key=?", [(key,) for key in old_stages])
            self.db.execute("COMMIT")
        except BaseException:
            self.db.execute("ROLLBACK")
            raise
        return dict(applied=bool(apply), cutoff=cutoff,
                    runs=[dict(id=run, source=runs[run]["source"], state=runs[run]["state"], updated=runs[run]["updated"]) for run in old_runs],
                    stages=[dict(key=key, source=stages[key]["source"], kind=stages[key]["kind"], state=stages[key]["state"],
                                 updated=stages[key]["updated"], bytes=stages[key]["size"] or 0) for key in old_stages],
                    bytes=sum(stages[key]["size"] or 0 for key in old_stages),
                    kept=dict(runs=len(kept_runs), stages=len(kept)))


def main(argv=None):
    """`python -m engine.stages prune --older-than-days N [--apply]`. Without --apply nothing is deleted."""
    import argparse
    from pathlib import Path
    parser = argparse.ArgumentParser(description="Stage store housekeeping. Nothing here runs automatically.")
    commands = parser.add_subparsers(dest="command", required=True)
    prune = commands.add_parser("prune", help="List the runs and stage results unused for a given time; delete them only with --apply")
    prune.add_argument("--older-than-days", type=float, required=True, help="Remove only what has had no activity for this many days")
    prune.add_argument("--apply", action="store_true", help="Delete what is listed. Without this flag the command only reports")
    prune.add_argument("--store", type=Path, help="Stage store file (default: the configured state folder's stages.sqlite3)")
    args = parser.parse_args(argv)
    if not args.older_than_days > 0:
        parser.error("--older-than-days must be positive")
    path = args.store or state_dir()/"stages.sqlite3"
    if not Path(path).is_file():
        print(f"No stage store at {path}; nothing to prune.")
        return 0
    with Store(path) as store:
        report = store.prune(args.older_than_days*86400, apply=args.apply)
    verb = "Removed" if report["applied"] else "Would remove"
    for run in report["runs"]:
        print(f"{verb} run {run['id']} ({run['state']}, source {run['source']}, last change {time.strftime('%Y-%m-%d %H:%M', time.localtime(run['updated'] or 0))})")
    for stage in report["stages"]:
        print(f"{verb} stage {stage['key']} ({stage['kind']}, {stage['state']}, source {stage['source']}, {stage['bytes']} bytes, "
              f"last change {time.strftime('%Y-%m-%d %H:%M', time.localtime(stage['updated'] or 0))})")
    print(f"{verb} {len(report['runs'])} runs and {len(report['stages'])} stage results ({report['bytes']} bytes of results); "
          f"kept {report['kept']['runs']} runs and {report['kept']['stages']} stages."
          + ("" if report["applied"] else " Nothing was deleted: add --apply to delete."))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
