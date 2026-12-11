"""Automatic expiry of live YouTube API test evidence (DSC-011).

YouTube API data kept as test evidence must go within 30 days (Developer Policies III.E.4). The registry below names
each piece of evidence and the day from which it is deleted. Deletion is guarded: a path must lie inside
storage/validation, must not be a symbolic link and must not pass through one. Discover stores listed in STORES get
Discover's own 30-day purge, one day early, which removes saved videos and channels not refreshed for 29 days
(and their IDs; the owner's notes are kept apart without them).

It runs when a Studio built from this code starts and whenever Discover status is read. It cannot run when no such
Studio is running, so the owner can also run it by hand from the project root:

    .venv/bin/python -m studio.expiry            # delete what is due
    .venv/bin/python -m studio.expiry --check    # list what is registered and when it expires, delete nothing
"""
import datetime
import json
import shutil
import sqlite3
import sys
import time
from contextlib import closing
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
BASE = Path("storage")/"validation"
LOG = BASE/"expiry-log.txt"

# The live check on 2026-12-11 fetched the data; 30 days later is 2027-01-10. Deletion starts a day early so the files
# are gone by the deadline even if the first run that day comes late.
LIVE_CHECK_DEADLINE = "2027-01-10"
EVIDENCE = (
    ("storage/validation/sprint32/live", "2027-01-09", "DSC-011 live API answers and quota files"),
    ("storage/validation/sprint32/live-ui", "2027-01-09", "DSC-011 screenshots of live results and browser profile"),
    ("storage/validation/sprint32/live-ui.log", "2027-01-09", "DSC-011 browser run log"),
)
# Discover stores that held live data (the development copy used for the live check). The running Studio's own store
# is purged by Discover itself.
MARGIN = 86400
STORES = ("storage/dev/sprint26/studio/discover.sqlite3",)


class Refused(Exception):
    pass


def _guarded(project, relative):
    """The absolute path for a registry entry, or Refused when it falls outside storage/validation or uses a link."""
    project = Path(project).resolve()
    base = (project/BASE).resolve()
    path = project/relative
    if ".." in Path(relative).parts or Path(relative).is_absolute():
        raise Refused(f"{relative}: not a plain relative path")
    for step in [path, *path.parents]:
        if step == project:
            break
        if step.is_symlink():
            raise Refused(f"{relative}: passes through a symbolic link")
    if base not in path.resolve().parents:
        raise Refused(f"{relative}: outside {BASE}")
    return path


def due(today=None, evidence=EVIDENCE):
    today = today or datetime.date.today()
    return [(path, expires, label) for path, expires, label in evidence if today >= datetime.date.fromisoformat(expires)]


def run(project=PROJECT, today=None, evidence=EVIDENCE, stores=STORES, now=None):
    """Delete evidence that is due and purge the listed Discover stores. Returns a list of report lines."""
    project = Path(project)
    report = []
    for relative, expires, label in due(today, evidence):
        try:
            path = _guarded(project, relative)
        except Refused as exc:
            report.append(f"refused {exc}")
            continue
        if not path.exists():
            continue
        try:
            if path.is_dir():
                shutil.rmtree(path)
            else:
                path.unlink()
        except OSError as exc:
            report.append(f"failed {relative}: {exc.__class__.__name__}")
            continue
        report.append(f"deleted {relative} (due {expires}: {label})")
    for relative in stores:
        path = project/relative
        if not path.is_file() or path.is_symlink():
            continue
        from . import discover
        try:
            with closing(sqlite3.connect(path, timeout=10)) as db:
                db.row_factory = sqlite3.Row
                before = db.execute("SELECT (SELECT COUNT(*) FROM watch)+(SELECT COUNT(*) FROM channels)").fetchone()[0]
                discover.purge(db, (now or time.time())+MARGIN)   # a day early, as for files
                after = db.execute("SELECT (SELECT COUNT(*) FROM watch)+(SELECT COUNT(*) FROM channels)").fetchone()[0]
        except sqlite3.Error as exc:
            report.append(f"failed purge {relative}: {exc.__class__.__name__}")
            continue
        if before != after:
            report.append(f"purged {before-after} saved YouTube items older than 30 days from {relative}")
    if report:
        log = project/LOG
        if log.parent.is_dir() and not log.is_symlink():
            stamp = datetime.datetime.now().isoformat(timespec="seconds")
            with log.open("a", encoding="utf-8") as handle:
                handle.writelines(f"{stamp} {line}\n" for line in report)
    return report


_last = 0.0


def run_quietly(interval=3600):
    """Run at most once an hour from inside Studio; a failure never stops Studio."""
    global _last
    if time.time()-_last < interval:
        return []
    _last = time.time()
    try:
        return run()
    except Exception as exc:                                  # noqa: BLE001 - evidence expiry must not break Studio
        return [f"failed {exc.__class__.__name__}"]


def check(project=PROJECT, today=None):
    today = today or datetime.date.today()
    rows = []
    for relative, expires, label in EVIDENCE:
        path = Path(project)/relative
        rows.append(dict(path=relative, expires=expires, label=label, present=path.exists(),
                         due=today >= datetime.date.fromisoformat(expires)))
    return dict(deadline=LIVE_CHECK_DEADLINE, evidence=rows, stores=list(STORES))


if __name__ == "__main__":
    if "--check" in sys.argv[1:]:
        print(json.dumps(check(), indent=2))
    else:
        lines = run()
        print("\n".join(lines) if lines else "Nothing due.")
