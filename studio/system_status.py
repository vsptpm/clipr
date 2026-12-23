"""Read-only operational summary for the Settings page (GET /api/system). Reports only: it never deletes, moves or
writes anything, and never opens the database for writing. Storage sizes come from bounded os.scandir walks and are
cached in memory for a minute so opening Settings stays cheap."""
import datetime
import json
import os
import shutil
import sqlite3
import subprocess
import threading
import time
from contextlib import closing
from pathlib import Path

from .store import root

HEARTBEAT_STALE_SECONDS = 15   # the same threshold /api/status uses for "worker active"
STORAGE_TTL = 60
BACKUP_STALE_DAYS = 7
JOB_STATES = ("queued", "running", "cancelling", "completed", "cancelled", "failed")
KIND_NAMES = {"analysis": "Video analysis", "transcript-highlights": "Transcript and highlights",
              "source-download": "Source download", "render": "Export",
              "publishing-metadata": "Publishing text"}
MEDIA = {".mp4", ".mov", ".mkv", ".webm", ".m4v", ".avi", ".mp3", ".m4a", ".wav", ".aac", ".flac", ".srt", ".vtt"}
IMAGES = {".jpg", ".jpeg", ".png", ".webp"}

_lock = threading.Lock()
_walk_lock = threading.Lock()      # one storage walk at a time; a second caller then reads its result
REFRESH_MIN_SECONDS = 10           # Refresh re-measures at most this often (final review: no unthrottled scans)
_database_cache: dict = {}
_storage_cache = {}
_ffmpeg_version = {}


def models_dir():
    """Where Studio's speech models live: beside the Studio folder, as store.speech_model looks for Whisper."""
    return root().parent/"models"


def model_store():
    """The code folder's own model folder. A checkout has one; a release folder does not."""
    return Path(__file__).resolve().parents[1]/"storage"/"models"


def model_stores():
    """The model folders this Studio uses, measured for the storage summary (UIX-056): the folder beside the Studio
    folder that the health section and store.speech_model read (in an isolated environment a link to the shared models
    folder), the code folder's own, and the Sherpa and Whisper folders when configuration names them. Each existing
    folder is returned once, by its real path, and a folder inside another one is left out, so nothing is counted
    twice."""
    named = [os.getenv("CLIPR_STUDIO_SHERPA_MODEL"), os.getenv("CLIPR_STUDIO_WHISPER_MODEL")]
    found = []
    for folder in (models_dir(), model_store(), *(Path(value) for value in named if value)):
        try:
            real = folder.resolve()
        except OSError:
            continue
        if real.is_dir() and real not in found:
            found.append(real)
    return [folder for folder in found if not any(other in folder.parents for other in found)]


def sandbox_store():
    """Where the browser regression runner keeps its sandboxes (tests/run_browser_regression.py): the code folder's own
    storage/regression. A checkout that has run the suites has one; a release folder does not."""
    return Path(__file__).resolve().parents[1]/"storage"/"regression"


def state_dir():
    return Path(os.getenv("CLIPR_STATE_DIR", Path(__file__).resolve().parents[1]/"storage"/"ai"))


def _walk(folder):
    """(bytes, files) under folder, by os.scandir, without following links. Missing folders count as empty."""
    total = files = 0
    stack = [str(folder)]
    while stack:
        try:
            entries = os.scandir(stack.pop())
        except OSError:
            continue
        with entries:
            for entry in entries:
                try:
                    if entry.is_dir(follow_symlinks=False):
                        stack.append(entry.path)
                    elif entry.is_file(follow_symlinks=False):
                        total += entry.stat(follow_symlinks=False).st_size
                        files += 1
                except OSError:
                    continue   # the worker can remove temporary files during the walk
    return total, files


def _entries(folder):
    try:
        with os.scandir(folder) as found:
            return list(found)
    except OSError:
        return []


def _size(entry):
    try:
        return entry.stat(follow_symlinks=False).st_size
    except OSError:
        return 0


def _job_states(store):
    """{job id: state} read through a read-only connection; empty when there is no database yet."""
    path = store/"studio.sqlite3"
    if not path.is_file():
        return {}
    try:
        with closing(_reader(path)) as db:
            return dict(db.execute("SELECT id, state FROM jobs").fetchall())
    except sqlite3.Error:
        return {}


def _reader(path):
    return sqlite3.connect(f"file:{Path(path).resolve()}?mode=ro", uri=True, timeout=2, isolation_level=None)


def _storage(store):
    sizes = {name: [0, 0] for name in ("source", "posters", "exports", "transcripts", "temporary", "models", "caches",
                                         "sandboxes")}

    def add(name, size, files=1):
        sizes[name][0] += size
        sizes[name][1] += files

    for project in _entries(store/"assets"):
        if not project.is_dir(follow_symlinks=False):
            if project.name.endswith(".part"):
                add("temporary", _size(project))
            continue
        for entry in _entries(project.path):
            if entry.is_dir(follow_symlinks=False):
                add("posters" if entry.name in ("posters", "thumbnails") else "source", *_walk(entry.path))
            elif entry.name.endswith((".part", ".pending")):
                add("temporary", _size(entry))
            elif Path(entry.name).suffix.lower() in IMAGES:
                add("posters", _size(entry))
            else:
                add("source", _size(entry))

    states = _job_states(store)
    leftovers = 0
    for job in _entries(store/"jobs"):
        if not job.is_dir(follow_symlinks=False):
            continue
        if states.get(job.name) in ("failed", "cancelled") or (states and job.name not in states):
            # A folder of a failed, cancelled or unknown job: listed as a candidate only, never removed.
            add("temporary", *_walk(job.path))
            leftovers += 1
            continue
        for entry in _entries(job.path):
            name = entry.name
            if entry.is_dir(follow_symlinks=False):
                add("temporary" if name.startswith("clipr-export-") else "exports", *_walk(entry.path))
            elif name == "transcript.json":
                add("transcripts", _size(entry))
            elif name.startswith("render-progress-") or name.endswith((".part", ".pending")):
                add("temporary", _size(entry))
            else:
                add("exports", _size(entry))
    for entry in _entries(store):
        if entry.name.startswith("clipr-export-") and entry.is_dir(follow_symlinks=False):
            add("temporary", *_walk(entry.path))

    models = model_stores()
    for folder in models:
        add("models", *_walk(folder))
    for entry in _entries(state_dir()):
        if entry.is_file(follow_symlinks=False) and ".sqlite3" in entry.name:
            add("caches", _size(entry))
    # INF-016: sandboxes of failed or kept browser test runs, measured only. The runner prunes them, never Studio.
    kept = [entry for entry in _entries(sandbox_store())
            if entry.name.startswith("run-") and entry.is_dir(follow_symlinks=False)]
    for entry in kept:
        add("sandboxes", *_walk(entry.path))

    labels = dict(source="Source media", posters="Posters and thumbnails", exports="Exports and job outputs",
                  transcripts="Transcripts", temporary="Temporary artifacts", models="Local models", caches="Caches",
                  sandboxes="Browser test sandboxes")
    notes = dict(source="Owner media. Kept.", posters="Generated previews of your sources.",
                 exports="Rendered clips and job reports. Kept.", transcripts="Saved speech transcripts. Kept.",
                 temporary=f"Staged uploads, render progress and {leftovers} folder(s) of failed or cancelled jobs. "
                           "Candidates for cleanup only.",
                 models="Speech and selector models. Kept." if models else "No models folder on this computer.",
                 caches="Provider routing and stage caches.",
                 sandboxes=f"{len(kept)} folder(s) of failed or kept browser test runs in storage/regression. The test "
                           "runner keeps the newest and removes older ones." if kept
                           else "No browser test sandboxes on this computer.")
    return dict(categories=[dict(key=key, label=labels[key], bytes=value[0], files=value[1], disposable=key == "temporary",
                                 note=notes[key]) for key, value in sizes.items()],
                leftoverJobFolders=leftovers)


def storage(force=False):
    store = root()
    def fresh():
        with _lock:
            cached = _storage_cache.get(str(store))
        if not cached:
            return None
        age = time.monotonic()-cached[0]
        return cached if age < (REFRESH_MIN_SECONDS if force else STORAGE_TTL) else None
    if cached := fresh():
        return dict(cached[1], cachedSeconds=round(time.monotonic()-cached[0]))
    with _walk_lock:
        if cached := fresh():          # measured by another request while this one waited
            return dict(cached[1], cachedSeconds=round(time.monotonic()-cached[0]))
        result = _storage(store)
        result["measuredAt"] = time.time()
        with _lock:
            _storage_cache[str(store)] = (time.monotonic(), result)
    return dict(result, cachedSeconds=0)


def _tool(name):
    path = shutil.which(name)
    if not path:
        return dict(name=name, available=False, status="Missing", detail=f"{name} is not on PATH")
    if path not in _ffmpeg_version:
        try:   # once per process: `-version` only prints build information
            done = subprocess.run([path, "-version"], capture_output=True, text=True, timeout=5)
            _ffmpeg_version[path] = (done.stdout.splitlines() or [""])[0].split(" Copyright")[0]
        except (OSError, subprocess.SubprocessError):
            _ffmpeg_version[path] = ""
    return dict(name=name, available=True, status="OK", detail=_ffmpeg_version[path] or path)


def _database(store):
    """Database health, re-checked at most once per STORAGE_TTL (quick_check grows with the library)."""
    cached = _database_cache.get(str(store))
    if cached and time.monotonic()-cached[0] < STORAGE_TTL:
        return cached[1]
    value = _database_check(store)
    _database_cache[str(store)] = (time.monotonic(), value)
    return value


def _database_check(store):
    path = store/"studio.sqlite3"
    if not path.is_file():
        return dict(status="Missing", ok=False, detail="No Studio database yet", bytes=0)
    try:
        with closing(_reader(path)) as db:
            check = db.execute("PRAGMA quick_check").fetchone()[0]
            size = db.execute("PRAGMA page_count").fetchone()[0]*db.execute("PRAGMA page_size").fetchone()[0]
    except sqlite3.Error as exc:
        return dict(status="Error", ok=False, detail=f"Could not open the database read-only: {exc}", bytes=0)
    return dict(status="OK" if check == "ok" else "Problem", ok=check == "ok", detail=f"quick_check: {check}", bytes=size)


def _models(local_selector):
    folder = models_dir()
    whisper = folder/"faster-whisper-small"/"model.bin"
    sherpa = Path(os.getenv("CLIPR_STUDIO_SHERPA_MODEL") or folder/"sherpa-ml")
    sherpa_present = sherpa.is_dir() and any(True for _ in _entries(sherpa))
    return [
        dict(name="Whisper Small (English speech)", available=whisper.is_file(), status="OK" if whisper.is_file() else "Missing",
             detail="Installed" if whisper.is_file() else "faster-whisper-small/model.bin not found"),
        dict(name="Sherpa Malayalam (experimental)", available=sherpa_present, status="OK" if sherpa_present else "Missing",
             detail=("Files present; used only when CLIPR_STUDIO_SHERPA_MODEL is set" if not os.getenv("CLIPR_STUDIO_SHERPA_MODEL")
                     else "Configured") if sherpa_present else "Model folder not found"),
        dict(name="Local highlight selector (experimental)", available=bool(local_selector.get("ready")),
             status="OK" if local_selector.get("ready") else "Not set up" if not local_selector.get("configured") else "Not ready",
             detail=local_selector.get("detail", "")),
    ]


def _tail_entries(path, chunk=8192):
    """Complete JSON lines from the registry's tail, newest first."""
    try:
        with open(path, "rb") as handle:
            handle.seek(0, os.SEEK_END)
            handle.seek(max(0, handle.tell()-chunk))
            tail = handle.read().decode("utf-8", errors="replace")
    except OSError:
        return []
    entries = []
    for line in reversed(tail.splitlines()):
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict):
            entries.append(entry)
    return entries


def _result(entry):
    verification = entry.get("verification") if isinstance(entry.get("verification"), dict) else {}
    return verification.get("result") if verification.get("result") in ("ok", "failed") else "failed"


def _last_line(path, chunk=8192):
    """The last complete JSON line of the registry, read from the file's tail only; None when absent or unreadable."""
    try:
        with open(path, "rb") as handle:
            handle.seek(0, os.SEEK_END)
            handle.seek(max(0, handle.tell()-chunk))
            tail = handle.read().decode("utf-8", errors="replace")
    except OSError:
        return None
    for line in reversed(tail.splitlines()):
        try:
            entry = json.loads(line)
        except ValueError:
            continue   # a partial first line in the tail, or a torn write
        if isinstance(entry, dict):
            return entry
    return None


def _backup(store):
    """The latest line of the backup registry (`python -m studio.backup snapshot|verify` writes it). Reports only times,
    the destination path and the verification result; nothing from configuration."""
    # The newest good backup is reported, aged from when it was taken (re-verifying an old copy does not make it
    # young). A later failed check of the same copy marks it Failed; a failed check of another path (for example a
    # mistyped folder) is mentioned but does not hide the good backup (final review, Dec 11).
    entries = _tail_entries(store/"backups.jsonl")
    good = next((e for e in entries if _result(e) == "ok"), None)
    entry = good or (entries[0] if entries else None)
    later_failure = next((e for e in entries if _result(e) == "failed"), None) if good else None
    if later_failure is not None and entries.index(later_failure) > entries.index(good):
        later_failure = None
    if later_failure is not None and later_failure.get("destination") == good.get("destination"):
        entry, later_failure = later_failure, None
    if not entry:
        return dict(takenAt=None, verifiedAt=None, destination=None, result=None, ageDays=None, status="Not recorded",
                    detail="Not recorded: no snapshot has been taken and verified with python -m studio.backup")
    verification = entry.get("verification") if isinstance(entry.get("verification"), dict) else {}
    result = _result(entry)
    at = entry.get("at")
    try:
        age = max(0.0, (time.time()-datetime.datetime.fromisoformat(entry.get("takenAt") or at).timestamp())/86400)
    except (TypeError, ValueError):
        age = None
    status = "Failed" if result == "failed" else "Stale" if age is None or age > BACKUP_STALE_DAYS else "OK"
    when = at if age is None else f"{at} ({age:.1f} days ago)"
    detail = (f"{'Verified' if result == 'ok' else 'Verification failed'} {when} · {entry.get('destination')}"
              + (f" · {str(verification.get('detail'))[:160]}" if verification.get("detail") else "")
              + (f" · A later check of {later_failure.get('destination')} failed." if later_failure else ""))
    return dict(takenAt=entry.get("takenAt"), verifiedAt=at, destination=entry.get("destination"), result=result,
                event=entry.get("event"), ageDays=None if age is None else round(age, 1), status=status, detail=detail)


def _queue(store):
    counts = {state: 0 for state in JOB_STATES}
    result = dict(counts=counts, running=None, waiting=[],
                  renderFirst=os.getenv("CLIPR_STUDIO_RENDER_FIRST") == "1")
    path = store/"studio.sqlite3"
    if not path.is_file():
        return result
    try:
        with closing(_reader(path)) as db:
            for state, count in db.execute("SELECT state, COUNT(*) FROM jobs GROUP BY state"):
                counts[state] = count
            live = db.execute("""SELECT jobs.id, jobs.kind, jobs.state, jobs.stage, jobs.detail, jobs.created,
                                        projects.title, job_schedule.due
                                 FROM jobs LEFT JOIN projects ON projects.id=jobs.project
                                 LEFT JOIN job_schedule ON job_schedule.job=jobs.id
                                 WHERE jobs.state IN ('running','cancelling','queued') ORDER BY jobs.created""").fetchall()
    except sqlite3.Error as exc:
        result["error"] = str(exc)
        return result
    names = ("id", "kind", "state", "stage", "detail", "created", "title", "due")
    live = [dict(zip(names, row)) for row in live]
    active = next((job for job in live if job["state"] in ("running", "cancelling")), None)
    if active:
        result["running"] = dict(id=active["id"], kind=active["kind"], kindName=KIND_NAMES.get(active["kind"], active["kind"]),
                                 project=active["title"] or "Untitled project", state=active["state"],
                                 stage=active["stage"], detail=active["detail"])
    now = time.time()
    for job in live:
        if job["state"] != "queued":
            continue
        kind = KIND_NAMES.get(job["kind"], job["kind"])
        if job["due"] and job["due"] > now:
            reason = "Scheduled for later: due " + time.strftime("%d %b %H:%M", time.localtime(job["due"]))
        elif active:
            reason = (f"Waiting: Studio runs one heavy job at a time; {result['running']['kindName'].lower()} for "
                      f"{result['running']['project']} is running")
        else:
            reason = "Waiting for the worker to pick it up"
        result["waiting"].append(dict(id=job["id"], kind=job["kind"], kindName=kind,
                                      project=job["title"] or "Untitled project", reason=reason))
    return result


def summary(local_selector=None, force=False):
    store = root()
    heartbeat = store/"worker.heartbeat"
    try:
        age = max(0.0, time.time()-heartbeat.stat().st_mtime)
    except OSError:
        age = None
    worker = dict(heartbeatAgeSeconds=None if age is None else round(age, 1),
                  status="Missing" if age is None else "OK" if age < HEARTBEAT_STALE_SECONDS else "Stale",
                  active=age is not None and age < HEARTBEAT_STALE_SECONDS)
    worker["detail"] = ("No heartbeat: the worker is not running" if age is None else
                        f"Last heartbeat {round(age)} s ago" + ("" if worker["active"] else "; the worker looks stopped"))
    try:
        disk = shutil.disk_usage(store)
        free = dict(path=str(store), freeBytes=disk.free, totalBytes=disk.total,
                    status="OK" if disk.free > 5e9 else "Low")
    except OSError:
        free = dict(path=str(store), freeBytes=None, totalBytes=None, status="Unknown")
    return dict(
        health=dict(worker=worker, tools=[_tool("ffmpeg"), _tool("ffprobe")], models=_models(local_selector or {}),
                    database=_database(store), disk=free, backup=_backup(store)),
        storage=storage(force),
        queue=_queue(store),
        policy="Read-only report. Nothing is deleted automatically.",
    )
