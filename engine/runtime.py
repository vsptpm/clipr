"""Runtime identity and isolation guards (INF-020).

Every Studio process and every engine subprocess runs from one code root: a release directory under ~/Clipr/releases,
or a development checkout. This module tells which one, and refuses to work when that is no longer true.

* **Code identity.** `code_hash()` is a SHA-256 over the files of `engine/` and `studio/` (paths and contents). A
  process records it when it starts (`begin`). Before each job the worker calls `verify()`, which hashes the files
  again and refuses the job when they changed: the job would otherwise run code the process was not started with.
  A release directory carries `RELEASE.json`; a process started from a release refuses to start when the files no
  longer match it.
* **Engine identity.** The worker passes its start hash to every engine subprocess (`CLIPR_EXPECTED_CODE`); the
  engine checks its own files against it before doing anything (`check_engine`) and prints where it runs from.
* **Storage.** A Studio started for a named environment (`CLIPR_ENVIRONMENT`) needs absolute `CLIPR_STUDIO_DIR` and
  `CLIPR_STATE_DIR`, each holding a `.clipr-environment` marker with that name. Storage marked for one environment is
  refused by every other, including a launch without an environment name. Unmarked storage (the stable Studio before
  its migration) keeps working only for launches without an environment name.
* **Configuration.** A named environment reads only its own configuration file (`CLIPR_ENV_FILE`, mode 600), never
  the repository's `.env` (`engine.routing.load_settings`).

Launches without `CLIPR_ENVIRONMENT` behave as before, apart from the code-change check.
"""
from __future__ import annotations

import hashlib
import json
import os
import stat
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CODE_DIRECTORIES = ("engine", "studio")
CODE_SUFFIXES = (".py", ".json")
MARKER = ".clipr-environment"
RELEASE_FILE = "RELEASE.json"

_started: dict | None = None


class IsolationError(RuntimeError):
    """The process may not run here: wrong storage, changed code or leaking configuration."""


def code_files(root=ROOT):
    for directory in CODE_DIRECTORIES:
        for path in sorted((Path(root)/directory).rglob("*")):
            if path.is_file() and path.suffix in CODE_SUFFIXES and "__pycache__" not in path.parts:
                yield path


def code_hash(root=ROOT):
    """SHA-256 over the relative paths and contents of the code files, as 64 hex characters."""
    digest = hashlib.sha256()
    for path in code_files(root):
        digest.update(path.relative_to(root).as_posix().encode()+b"\0")
        digest.update(path.read_bytes()+b"\0")
    return digest.hexdigest()


def release(root=ROOT):
    """The release record of a release directory, or None for a development checkout."""
    try:
        value = json.loads((Path(root)/RELEASE_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return value if isinstance(value, dict) else None


def environment():
    return os.getenv("CLIPR_ENVIRONMENT") or None


def read_marker(folder):
    try:
        value = json.loads((Path(folder)/MARKER).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return value.get("environment") if isinstance(value, dict) else None


def write_marker(folder, name):
    """Mark a storage folder as belonging to environment `name` (used when an environment is created)."""
    folder = Path(folder)
    existing = read_marker(folder)
    if existing and existing != name:
        raise IsolationError(f"{folder} already belongs to the {existing} environment")
    folder.mkdir(parents=True, exist_ok=True)
    (folder/MARKER).write_text(json.dumps({"environment": name, "created": time.strftime("%Y-%m-%dT%H:%M:%S%z")})+"\n",
                               encoding="utf-8")


def storage_folders():
    from studio.store import root
    state = os.getenv("CLIPR_STATE_DIR")
    return {"CLIPR_STUDIO_DIR": root(), "CLIPR_STATE_DIR": Path(state).resolve() if state else ROOT/"storage"/"ai"}


def state_storage():
    """The folder for engine state when this process was given one (`CLIPR_STATE_DIR`), else None.

    A named environment always has one (`check_storage`); an ordinary checkout launched without it has none."""
    state = os.getenv("CLIPR_STATE_DIR")
    return Path(state).resolve() if state else None


def caption_cache():
    """Default caption cache (INF-021). It belongs to the environment's storage, never to the release directory.

    Without `CLIPR_STATE_DIR` it is the path it always was, relative to the working directory (the Studio worker runs
    the engine from the repository root), so an existing cache is still found."""
    state = state_storage()
    return state/"transcripts"/"cache.sqlite3" if state else Path("storage/transcripts/cache.sqlite3")


def semantic_cache():
    """Default semantic-check embedding cache (INF-021): under the environment's storage, else where it always was."""
    state = state_storage()
    return state/"cache"/"semantic-check" if state else ROOT/"storage"/"cache"/"semantic-check"


# Every default location the engine writes to. tests/test_environment_caches.py fails when one of them resolves inside
# the code root while an environment's storage is set. Add a new mutable default here, not as a path beside the code.
MUTABLE_DEFAULTS = {"caption cache": caption_cache, "semantic-check cache": semantic_cache}


def check_storage():
    """Refuse storage that belongs to another environment, and unmarked storage for a named environment."""
    name = environment()
    for variable, folder in storage_folders().items():
        owner = read_marker(folder)
        if name is None:
            if owner:
                raise IsolationError(f"{folder} belongs to the {owner} environment. Start it with its launcher "
                                     f"(clipr start {owner}); it cannot be opened from {ROOT}.")
            continue
        given = os.getenv(variable)
        if not given or not Path(given).is_absolute():
            raise IsolationError(f"The {name} environment needs an absolute {variable}.")
        if owner != name:
            raise IsolationError(f"{folder} is not storage of the {name} environment"
                                 + (f" (it belongs to {owner})." if owner else " (no environment marker)."))


def check_configuration():
    """A named environment reads only its own private configuration file."""
    name = environment()
    if name is None:
        return
    path = os.getenv("CLIPR_ENV_FILE")
    if not path or not Path(path).is_file():
        raise IsolationError(f"The {name} environment needs CLIPR_ENV_FILE naming its configuration file.")
    mode = stat.S_IMODE(Path(path).stat().st_mode)
    if mode & 0o077:
        raise IsolationError(f"{path} must be readable by its owner only (mode 600), not {oct(mode)}.")


def check_release(root=ROOT):
    """A release directory must still hold exactly the code it was built with."""
    record = release(root)
    if record and record.get("code") != code_hash(root):
        raise IsolationError(f"The release in {root} was modified after it was built: its code no longer matches RELEASE.json.")
    return record


def begin(role):
    """Check isolation and record what this process runs. Called once by the API, the worker and the launcher."""
    global _started
    check_configuration()
    record = check_release()
    check_storage()
    _started = dict(role=role, environment=environment(), root=str(ROOT), python=sys.executable, pid=os.getpid(),
                    code=code_hash(), release=(record or {}).get("release"), revision=(record or {}).get("revision"),
                    started=time.strftime("%Y-%m-%dT%H:%M:%S%z"), configFile=os.getenv("CLIPR_ENV_FILE"),
                    storage={key: str(value) for key, value in storage_folders().items()})
    return _started


def started():
    return _started


def verify():
    """Before a job: the code files must be the ones this process started with. Without `begin`, nothing is checked."""
    if _started is None:
        return None
    now = code_hash()
    if now != _started["code"]:
        raise IsolationError(f"The code in {ROOT} changed after this {_started['role']} started "
                             f"({_started['code'][:12]} → {now[:12]}). Restart it to use the new code; the job was not run.")
    return now


def engine_environment(base=None):
    """The environment for an engine subprocess: this process's own, plus the code it must find."""
    value = dict(os.environ if base is None else base)
    if _started is not None:
        value["CLIPR_EXPECTED_CODE"] = _started["code"]
    return value


def check_engine():
    """In an engine subprocess: refuse to run code other than the worker's, and say where it runs from."""
    expected = os.getenv("CLIPR_EXPECTED_CODE")
    actual = code_hash()
    record = release() or {}
    print(f"CLIPR engine root={ROOT} python={sys.executable} code={actual[:16]} release={record.get('release') or '-'} "
          f"environment={environment() or '-'} config={os.getenv('CLIPR_ENV_FILE') or '-'}", file=sys.stderr, flush=True)
    if expected and expected != actual:
        raise SystemExit(f"Engine code in {ROOT} ({actual[:12]}) is not the code the worker started with ({expected[:12]}). Not run.")
    return actual


def summary():
    """For the API: what this process runs, and whether its files are still the ones it started with."""
    if _started is None:
        return dict(environment=environment(), root=str(ROOT), guarded=False)
    try:
        now = code_hash()
    except OSError:
        now = None
    return dict(_started, guarded=True, codeNow=now, unchanged=now == _started["code"])
