"""Studio database snapshot and checks for a planned restart (INF-012). Reads only; never takes the write lock.

    python -m studio.backup check                  # is the queue idle? (read-only)
    python -m studio.backup snapshot DEST.sqlite3  # consistent copy plus a manifest of table hashes
    python -m studio.backup compare DEST.sqlite3   # does the live database still match the snapshot?
    python -m studio.backup verify DEST.sqlite3    # re-check a snapshot without changing it; records the result

DEST may also be a folder (existing, or a path without a suffix): the copy is then DEST/studio.sqlite3. A snapshot is
verified as soon as it is written (SQLite integrity_check plus the copy's table hashes against its manifest) and the
result is appended to the backup registry, `<Studio folder>/backups.jsonl`, which the System panel reads. The registry
holds only times, the destination path, file counts and sizes, the result and what the snapshot was taken under (the
environment name, release, revision, code hash and Clipr commit): never configuration, credentials or anything from .env.

On December 9 a backup was taken on the same connection that held `BEGIN IMMEDIATE` to keep the queue still. The
backup waited on that connection's own lock, the worker timed out with "database is locked" and the launcher stopped
Studio. Here every read uses its own read-only connection and the copy uses SQLite's online backup, which is consistent
while other connections write and needs no lock from the caller. Nothing here pauses the queue: check, snapshot, stop
Studio gracefully, then compare, so any change made between the snapshot and the stop is seen.
"""
import argparse
import datetime
import hashlib
import json
import os
import sqlite3
import subprocess
import sys
import time
from contextlib import closing
from pathlib import Path

from .store import root

LIVE_STATES = ("queued", "running", "cancelling")
REGISTRY = "backups.jsonl"
REPO = Path(__file__).resolve().parents[1]


def reader(path, immutable=False):
    """A read-only connection. immutable=1 also tells SQLite the file cannot change, so it takes no lock and creates no
    -wal or -shm file beside it: used to verify a finished snapshot without touching it.

    Callers close it (`with closing(reader(...))`). `with connection:` only ends a transaction and leaves the file open
    until the connection is collected, and on Windows an open file cannot be renamed or removed (INF-023)."""
    mode = "ro&immutable=1" if immutable else "ro"
    return sqlite3.connect(f"file:{Path(path).resolve()}?mode={mode}", uri=True, timeout=5, isolation_level=None)


def tables(db):
    return [row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]


def hashes(path, immutable=False):
    """{table: {rows, sha256}} of every table, in primary-key order, read in one read transaction."""
    with closing(reader(path, immutable)) as db:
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
    with closing(reader(path)) as db:
        rows = db.execute(f"SELECT state, COUNT(*) FROM jobs WHERE state IN ({','.join('?'*len(LIVE_STATES))}) GROUP BY state",
                          LIVE_STATES).fetchall()
    live = {state: count for state, count in rows}
    return dict(idle=not live, live=live)


def now_iso():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def resolve_dest(dest):
    """DEST itself, or DEST/studio.sqlite3 when DEST is a folder or a path without a suffix."""
    dest = Path(dest).expanduser()
    return dest/"studio.sqlite3" if dest.is_dir() or not dest.suffix else dest


def registry_path():
    return root()/REGISTRY


def git_head(short=False):
    """The Git commit of the code folder, if git answers within two seconds; None otherwise (a release folder has no
    Git files)."""
    try:
        done = subprocess.run(["git", "-C", str(REPO), "rev-parse", *(["--short=12"] if short else []), "HEAD"],
                              capture_output=True, text=True, timeout=2)
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout.strip() or None if done.returncode == 0 else None


def commit():
    """The Clipr commit, if git answers within two seconds; None otherwise."""
    return git_head(short=True)


def identity():
    """What a snapshot is taken under (INF-022): the environment name, the release and revision from the code folder's
    RELEASE.json (engine.runtime, as /api/runtime and the export record use), and the hash of the code files. A
    checkout has no release record: its release is None and its revision is the Git commit. `commit` stays for older
    readers; in a release folder, where git has nothing to read, it is the release's revision."""
    from engine import runtime
    record = runtime.release(REPO) or {}
    try:
        code = runtime.code_hash(REPO)
    except OSError:
        code = None
    recorded = record.get("revision") if isinstance(record.get("revision"), str) else None
    short = commit()
    revision = recorded or (git_head() if short else None)
    return dict(environment=runtime.environment(), release=record.get("release"), revision=revision, code=code,
                commit=short or (recorded[:12] if recorded else None))


def verification(dest):
    """Re-check a snapshot read-only: integrity_check, then every table hash against `<dest>.json`. Never writes."""
    dest = Path(dest)
    files = [item for item in (dest, Path(str(dest)+".json")) if item.is_file()]
    result = dict(destination=str(dest.resolve()), files=len(files), bytes=sum(item.stat().st_size for item in files),
                  takenAt=None)
    manifest_path = Path(str(dest)+".json")
    if not dest.is_file():
        return dict(result, ok=False, detail="Snapshot file not found")
    if not manifest_path.is_file():
        return dict(result, ok=False, detail="Manifest (.json) not found")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        result["takenAt"] = manifest.get("takenAt")
        with closing(reader(dest, immutable=True)) as copy:
            integrity = copy.execute("PRAGMA integrity_check").fetchone()[0]
        if integrity != "ok":
            return dict(result, ok=False, detail=f"integrity_check: {integrity[:120]}")
        expected, found = manifest.get("tables") or {}, hashes(dest, immutable=True)
        changed = sorted(name for name in set(expected) | set(found) if expected.get(name) != found.get(name))
        if changed:
            return dict(result, ok=False, detail=f"{len(changed)} table(s) differ from the manifest: {', '.join(changed[:5])}")
    except (OSError, ValueError, sqlite3.Error) as exc:
        return dict(result, ok=False, detail=f"Could not read the snapshot: {str(exc)[:120]}")
    return dict(result, ok=True, detail=f"integrity_check ok; {len(found)} table hashes match the manifest")


def record(event, checked):
    """Append one line to the registry, flushed and fsynced. Only the fields named here are written."""
    entry = dict(event=event, at=now_iso(), takenAt=checked.get("takenAt"), destination=checked["destination"],
                 files=checked["files"], bytes=checked["bytes"],
                 verification=dict(result="ok" if checked["ok"] else "failed", detail=checked["detail"]), **identity())
    line = json.dumps(entry, ensure_ascii=False)+"\n"
    with open(registry_path(), "a", encoding="utf-8") as handle:
        handle.write(line)
        handle.flush()
        os.fsync(handle.fileno())
    return entry


def verify(dest):
    """Verify an existing snapshot without changing it and record a "verified" line."""
    return record("verified", verification(resolve_dest(dest)))


def snapshot(dest, path=None):
    """A consistent copy of the live database and `<dest>.json` with its table hashes, verified and then registered.
    Refuses to overwrite."""
    path, dest = Path(path or root()/"studio.sqlite3"), resolve_dest(dest)
    if dest.exists():
        raise FileExistsError(f"{dest} exists; choose a new name")
    dest.parent.mkdir(parents=True, exist_ok=True)
    # Staged, then published: the copy and its manifest are written beside DEST under ".part" names and renamed into
    # place only when both are complete, so a failure never leaves a DEST that blocks the retry.
    staged, staged_manifest = dest.with_name(dest.name+".part"), dest.with_name(dest.name+".json.part")
    started = time.monotonic()
    try:
        for leftover in (staged, staged_manifest):
            leftover.unlink(missing_ok=True)
        target = sqlite3.connect(staged)
        try:
            with closing(reader(path)) as source:
                source.backup(target, pages=256, sleep=0.01)    # in steps, so a writer is never held up for long
            target.execute("PRAGMA journal_mode=DELETE")         # one self-contained file: no -wal or -shm beside the copy
            target.commit()
        finally:
            target.close()
        with closing(reader(staged)) as copy:
            integrity = copy.execute("PRAGMA integrity_check").fetchone()[0]
        manifest = dict(source=str(path), snapshot=str(dest), takenAt=time.strftime("%Y-%m-%dT%H:%M:%S%z"), integrity=integrity,
                        seconds=round(time.monotonic()-started, 3), queue=check(staged), tables=hashes(staged))
        staged_manifest.write_text(json.dumps(manifest, indent=1), encoding="utf-8")
        os.replace(staged, dest)
        os.replace(staged_manifest, Path(str(dest)+".json"))
    except BaseException:
        for leftover in (staged, staged_manifest):
            try:
                leftover.unlink(missing_ok=True)
            except OSError:
                pass    # the failure being raised is the one to report; the next file is still removed
        raise
    manifest["registry"] = record("snapshot", verification(dest))
    return manifest


def compare(dest, path=None):
    """Tables whose content differs between the live database and a snapshot."""
    path, dest = Path(path or root()/"studio.sqlite3"), resolve_dest(dest)
    then, now = hashes(dest), hashes(path)
    changed = sorted(name for name in set(then) | set(now) if then.get(name) != now.get(name))
    return dict(same=not changed, changed=changed, tables=len(now))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check")
    commands.add_parser("snapshot").add_argument("dest", type=Path)
    commands.add_parser("compare").add_argument("dest", type=Path)
    commands.add_parser("verify").add_argument("dest", type=Path)
    args = parser.parse_args(argv)
    if args.command == "check":
        result = check()
    elif args.command == "snapshot":
        result = {key: value for key, value in snapshot(args.dest).items() if key != "tables"}
        result["same"] = result["registry"]["verification"]["result"] == "ok"
    elif args.command == "verify":
        entry = verify(args.dest)
        result = dict(entry, same=entry["verification"]["result"] == "ok")
    else:
        result = compare(args.dest)
    print(json.dumps(result))
    return 0 if result.get("idle", result.get("same", True)) else 1


if __name__ == "__main__":
    sys.exit(main())
