"""Studio database snapshot and checks for a planned restart (INF-012). Reads only; never takes the write lock.

    python -m studio.backup check                  # is the queue idle? (read-only)
    python -m studio.backup snapshot DEST.sqlite3  # consistent copy plus a manifest of table hashes
    python -m studio.backup compare DEST.sqlite3   # does the live database still match the snapshot?

On December 9 a backup was taken on the same connection that held `BEGIN IMMEDIATE` to keep the queue still. The
backup waited on that connection's own lock, the worker timed out with "database is locked" and the launcher stopped
Studio. Here every read uses its own read-only connection and the copy uses SQLite's online backup, which is consistent
while other connections write and needs no lock from the caller. Nothing here pauses the queue: check, snapshot, stop
Studio gracefully, then compare, so any change made between the snapshot and the stop is seen.
"""
import argparse
import hashlib
import json
import sqlite3
import sys
import time
from pathlib import Path

from .store import root

LIVE_STATES = ("queued", "running", "cancelling")


def reader(path):
    return sqlite3.connect(f"file:{Path(path).resolve()}?mode=ro", uri=True, timeout=5, isolation_level=None)


def tables(db):
    return [row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]


def hashes(path):
    """{table: {rows, sha256}} of every table, in primary-key order, read in one read transaction."""
    with reader(path) as db:
        db.execute("BEGIN")
        try:
            result = {}
            for name in tables(db):
                digest, count = hashlib.sha256(), 0
                for row in db.execute(f'SELECT * FROM "{name}" ORDER BY rowid'):
                    digest.update(json.dumps(row, default=repr, ensure_ascii=False).encode())
                    count += 1
                result[name] = dict(rows=count, sha256=digest.hexdigest())
            return result
        finally:
            db.execute("COMMIT")


def check(path=None):
    """Live jobs, read without a lock. A job can be queued a moment later: compare after the stop to catch that."""
    path = path or root()/"studio.sqlite3"
    with reader(path) as db:
        rows = db.execute(f"SELECT state, COUNT(*) FROM jobs WHERE state IN ({','.join('?'*len(LIVE_STATES))}) GROUP BY state",
                          LIVE_STATES).fetchall()
    live = {state: count for state, count in rows}
    return dict(idle=not live, live=live)


def snapshot(dest, path=None):
    """A consistent copy of the live database and `<dest>.json` with its table hashes. Refuses to overwrite."""
    path, dest = Path(path or root()/"studio.sqlite3"), Path(dest)
    if dest.exists():
        raise FileExistsError(f"{dest} exists; choose a new name")
    dest.parent.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    with reader(path) as source, sqlite3.connect(dest) as target:
        source.backup(target, pages=256, sleep=0.01)        # in steps, so a writer is never held up for long
    with sqlite3.connect(f"file:{dest.resolve()}?mode=ro", uri=True) as copy:
        integrity = copy.execute("PRAGMA integrity_check").fetchone()[0]
    manifest = dict(source=str(path), snapshot=str(dest), takenAt=time.strftime("%Y-%m-%dT%H:%M:%S%z"), integrity=integrity,
                    seconds=round(time.monotonic()-started, 3), queue=check(dest), tables=hashes(dest))
    Path(str(dest)+".json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    return manifest


def compare(dest, path=None):
    """Tables whose content differs between the live database and a snapshot."""
    path = Path(path or root()/"studio.sqlite3")
    then, now = hashes(dest), hashes(path)
    changed = sorted(name for name in set(then) | set(now) if then.get(name) != now.get(name))
    return dict(same=not changed, changed=changed, tables=len(now))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check")
    commands.add_parser("snapshot").add_argument("dest", type=Path)
    commands.add_parser("compare").add_argument("dest", type=Path)
    args = parser.parse_args(argv)
    if args.command == "check":
        result = check()
    elif args.command == "snapshot":
        result = {key: value for key, value in snapshot(args.dest).items() if key != "tables"}
    else:
        result = compare(args.dest)
    print(json.dumps(result))
    return 0 if result.get("idle", result.get("same", True)) else 1


if __name__ == "__main__":
    sys.exit(main())
