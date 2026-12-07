"""Temporary folders that Clipr owns, and the limits for local processing.

A process that is terminated cannot remove its own temporary folder. Every folder made here therefore
carries a marker naming the process that owns it, and `sweep` removes folders whose owner is gone.
Nothing without a valid marker is ever removed.
"""
import json
import os
import shutil
import subprocess
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

import psutil
from .duration import transcript_limit

PREFIX = "clipr-"
MARKER = ".clipr-owner"


class Cancelled(Exception):
    """The work was cancelled on request."""


class ResourceLimit(ValueError):
    """A configured ceiling for local processing would be exceeded."""


def limits():
    """Configured safeguards for local processing. Zero switches a ceiling off."""
    def number(name, default):
        value = float(os.getenv(name, default))
        if value < 0:
            raise ValueError(f"{name} must not be negative")
        return value
    return dict(
        maxSourceSeconds=transcript_limit("en"),
        chunkSeconds=number("CLIPR_TRANSCRIPT_CHUNK_SECONDS", 600),
        overlapSeconds=number("CLIPR_TRANSCRIPT_OVERLAP_SECONDS", 15),
        stepTimeoutSeconds=number("CLIPR_LOCAL_STEP_TIMEOUT_SECONDS", 1800),
        maxTempBytes=number("CLIPR_LOCAL_MAX_TEMP_BYTES", 1 << 30),
        minFreeBytes=number("CLIPR_LOCAL_MIN_FREE_BYTES", 512 << 20),
        maxMemoryBytes=number("CLIPR_LOCAL_MAX_MEMORY_BYTES", 4 << 30),
        threads=int(os.getenv("CLIPR_THREADS", "2")),
    )


def temp_root():
    root = Path(os.getenv("CLIPR_TEMP_DIR") or tempfile.gettempdir()).resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def owner():
    me = psutil.Process()
    return dict(app="clipr", pid=me.pid, started=me.create_time())


def alive(record):
    """Whether the process named by an owner record still runs. A reused process number does not count."""
    try:
        pid = int(record["pid"])
        process = psutil.Process(pid)
        # An exited process can stay visible while another process holds a handle to it, so ask three ways.
        return (abs(process.create_time()-float(record["started"])) < 2 and psutil.pid_exists(pid)
                and process.is_running() and process.status() != psutil.STATUS_ZOMBIE)
    except (psutil.Error, KeyError, TypeError, ValueError):
        return False


def owned(path, root):
    """The owner record of a Clipr temporary folder, or None when the folder is not provably Clipr's."""
    path = Path(path)
    junction = getattr(path, "is_junction", lambda: False)()
    if (path.is_symlink() or junction or not path.is_dir() or not path.name.startswith(PREFIX)
            or path.parent.resolve() != Path(root).resolve()):
        return None
    try:
        record = json.loads((path/MARKER).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(record, dict) or record.get("app") != "clipr" or record.get("folder") != path.name:
        return None
    return record


def sweep(root=None):
    """Remove temporary folders whose owning process has gone. Returns the names removed."""
    root = Path(root).resolve() if root else temp_root()
    removed = []
    for path in root.glob(PREFIX+"*"):
        record = owned(path, root)
        if record is None or alive(record):
            continue
        shutil.rmtree(path, ignore_errors=True)
        if not path.exists():
            removed.append(path.name)
    return removed


def folder_bytes(path):
    return sum(item.stat().st_size for item in Path(path).rglob("*") if item.is_file())


def check_disk(root, needed=0):
    """Refuse work that would leave less free space than configured, or use more temporary space than allowed."""
    rules = limits()
    if rules["maxTempBytes"] and needed > rules["maxTempBytes"]:
        raise ResourceLimit(f"Step needs {int(needed)} temporary bytes, over the limit of {int(rules['maxTempBytes'])}")
    free = shutil.disk_usage(root).free
    if rules["minFreeBytes"] and free-needed < rules["minFreeBytes"]:
        raise ResourceLimit("Not enough free disk space for local processing")


def check_memory():
    """Refuse to continue when this process and its children hold more memory than configured."""
    ceiling = limits()["maxMemoryBytes"]
    if not ceiling:
        return 0
    me = psutil.Process()
    used = 0
    for process in [me, *me.children(recursive=True)]:
        try:
            used += process.memory_info().rss
        except psutil.Error:
            pass
    if used > ceiling:
        raise ResourceLimit(f"Local processing holds {used} bytes of memory, over the limit of {int(ceiling)}")
    return used


@contextmanager
def workspace(kind, root=None):
    """A temporary folder removed on success, failure and cancellation, and swept later if the process is killed."""
    root = Path(root).resolve() if root else temp_root()
    sweep(root)
    check_disk(root)
    path = Path(tempfile.mkdtemp(prefix=f"{PREFIX}{kind}-", dir=root))
    try:
        (path/MARKER).write_text(json.dumps(dict(owner(), folder=path.name, kind=kind, created=time.time())),
                                 encoding="utf-8")
        yield path
    finally:
        shutil.rmtree(path, ignore_errors=True)


def stop_tree(process):
    """Kill a process and everything it started, and wait until they are gone."""
    try:
        children = psutil.Process(process.pid).children(recursive=True)
    except psutil.Error:
        children = []
    for item in [*reversed(children), process]:
        try:
            item.kill()
        except (psutil.Error, OSError):
            pass
    psutil.wait_procs(children, timeout=10)     # so a sweep or recovery that follows sees the owners gone


def run(args, cwd=None, timeout=None, cancelled=None):
    """Run a media process that can be cancelled. Returns (exit code, stdout, stderr); the process never outlives the call."""
    timeout = timeout or limits()["stepTimeoutSeconds"]
    process = subprocess.Popen(args, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL)
    deadline = time.monotonic()+timeout
    try:
        while True:
            try:
                out, err = process.communicate(timeout=0.25)
                return process.returncode, out, err
            except subprocess.TimeoutExpired:
                if cancelled and cancelled():
                    raise Cancelled()
                if time.monotonic() > deadline:
                    raise subprocess.TimeoutExpired(args, timeout)
    finally:
        if process.poll() is None:
            stop_tree(process)
            process.communicate()
