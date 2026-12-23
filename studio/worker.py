"""Run a single Clipr Studio worker alongside the loopback API."""
import argparse
import json
import logging
import os
import re
import sqlite3
import subprocess
import sys
import time
from contextlib import closing, contextmanager, ExitStack
from pathlib import Path
from uuid import uuid4

import psutil

from engine import analysis_cache, duration as durations
from engine.captions import project as project_captions
from engine.story import source_annotations
from engine.transcript import caption_track
from engine.routing import Router, load_settings, slot
from engine.workspace import ResourceLimit, check_disk, check_memory, sweep
from . import expiry, local_files
from .external_processing import LOCAL_ONLY_REASON, LOCAL_ONLY_VIDEO, restricted_transcript
from .store import caption_appearance, caption_screens_for, database, defer, root, record_candidates, selection_summary, source_title, speech_arguments, transition

CODE_ROOT = Path(__file__).resolve().parents[1]    # INF-020: every engine subprocess runs from here


def heartbeat():
    """Let the API tell users when no worker is processing the queue."""
    try:
        (root()/"worker.heartbeat").touch()
    except OSError:
        pass


@contextmanager
def worker_slot():
    # Only the lock owner may remove the shared heartbeat; a second worker
    # interrupted while waiting for the lock must not hide the active worker.
    with ExitStack() as stack:
        while True:
            try:
                # A long SQLite busy wait delays Python's SIGTERM handler.
                # Retry bounded waits so a redundant worker can stop promptly.
                stack.enter_context(slot("studio-worker",timeout=1))
                break
            except sqlite3.OperationalError as exc:
                if getattr(exc,"sqlite_errorcode",None) not in (sqlite3.SQLITE_BUSY,sqlite3.SQLITE_LOCKED):
                    raise
        try:
            yield
        finally:
            (root()/"worker.heartbeat").unlink(missing_ok=True)


def log_reason(path):
    """Last meaningful line of a failed job log, without paths outside the message."""
    try:
        lines = [line.strip() for line in path.read_text(encoding="utf-8",errors="replace").splitlines() if line.strip()]
    except OSError:
        return ""
    return lines[-1][-300:] if lines else ""


def explain(failure):
    """Turn a recorded provider failure into a sentence a Studio user can act on."""
    if not isinstance(failure,dict):
        return str(failure or "Analysis could not complete")
    code, kind = failure.get("code"), failure.get("type","")
    from engine.provider_health import LOCAL_WORK, missing_models
    if failure.get("category")=="configuration":
        return missing_models()
    if failure.get("validation"):
        return f"Gemini answered, but no suggestion passed Clipr's checks ({failure['validation']}). Retry, or adjust the clip length limits."
    if code==429:
        return "Gemini rate or quota limit reached (HTTP 429). Requests are paused; retry explicitly after the cooldown. "+LOCAL_WORK
    if code in (500,502,503,504) or "Timeout" in kind or kind.startswith("Connect"):
        return f"Gemini was temporarily unavailable ({'HTTP '+str(code) if code else kind}). Analysis did not complete; your source and edits are kept. No automatic retry. Recovery is not yet verified. "+LOCAL_WORK
    if code==404:
        return "Gemini could not find the configured model (HTTP 404). Check the model ID and refresh discovery metadata; repeating this job will not repair configuration. "+LOCAL_WORK
    if code in (401,403):
        return f"Gemini refused the API key (HTTP {code}). Check GEMINI_API_KEY in .env."
    if code==400:
        return "Gemini rejected the analysis request (HTTP 400). Retrying will not help; this needs a Clipr fix. See the job report."
    return f"Analysis failed ({'HTTP '+str(code) if code else kind or 'unknown error'}). See the job report for details."


_reader = {}


def queued():
    """Whether a job may be ready to claim, read through one long-lived connection without taking the write lock.

    Opening a connection on every poll made SQLite create and delete its WAL files twice a second: about 100 KB/s of
    writes while idle, over the macOS daily disk-write advisory (INF-011). A read through a connection kept open costs
    a few hundred bytes. Any error answers True, so `claim` runs as before and reports it.
    """
    path = root()/"studio.sqlite3"
    try:
        db = _reader.get(path)
        if db is None:
            for old in _reader.values():
                old.close()
            _reader.clear()
            db = _reader[path] = sqlite3.connect(path, timeout=15, isolation_level=None)
        return bool(db.execute("""SELECT EXISTS(SELECT 1 FROM jobs LEFT JOIN job_schedule ON job_schedule.job=jobs.id
                                  WHERE state='queued' AND (due IS NULL OR due<=?))""", (time.time(),)).fetchall()[0][0])
    except sqlite3.Error:
        stale = _reader.pop(path, None)
        if stale is not None:
            stale.close()
        return True


def close_reader():
    """Close the connection `queued` keeps open; the next `queued` opens a new one. The worker itself never calls this.

    Windows refuses to delete a database file that is still open, so anything that removes a Studio folder in the same
    process (the tests' temporary folders, TST-013) closes the connection first.
    """
    for db in _reader.values():
        db.close()
    _reader.clear()


def claim():
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        # INF-013/INF-015 (experimental, off by default): CLIPR_STUDIO_RENDER_FIRST=1 claims a queued render before a
        # queued analysis or download, so a short export does not wait behind a long transcription. Jobs still run
        # one at a time, so heavy work never overlaps; a running job is never interrupted.
        order = "(kind='render') DESC, created" if os.getenv("CLIPR_STUDIO_RENDER_FIRST")=="1" else "created"
        job = db.execute(f"""SELECT jobs.* FROM jobs LEFT JOIN job_schedule ON job_schedule.job=jobs.id
                            WHERE state='queued' AND (due IS NULL OR due<=?) ORDER BY {order} LIMIT 1""",
                         (time.time(),)).fetchone()
        if job:
            stage = {"analysis":"selecting-clips","transcript-highlights":"building-transcript",
                     "source-download":"downloading-source",
                     "publishing-metadata":"writing-publishing-text"}.get(job["kind"],"rendering-media")
            db.execute("DELETE FROM job_schedule WHERE job=?",(job["id"],))
            transition(db,job["id"],"running",stage)
        return job


def stop(process):
    try:
        children = psutil.Process(process.pid).children(recursive=True)
    except psutil.NoSuchProcess:
        children = []
    for child in reversed(children):
        try:
            child.terminate()
        except psutil.NoSuchProcess:
            pass
    process.terminate()
    _,remaining = psutil.wait_procs(children,timeout=2)
    for child in remaining:
        try:
            child.kill()
        except psutil.NoSuchProcess:
            pass
    try:
        process.wait(timeout=3)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


def end_orphans(key):
    """End processes left running by a worker that was killed outright (INF-014). Only a stage command qualifies:
    a Python process running `-m engine…` that names this job's folder (a unique job ID under this Studio's root, so
    another Studio or sandbox is never matched) and whose parent is gone (re-parented to launchd, PID 1). A shell, an
    editor or any other process that merely mentions the folder is left alone (final review, Dec 11). The ffmpeg or
    other children of an orphaned stage command are ended with it. On Windows, where no process is ever re-parented,
    the stage processes a dead worker recorded are ended instead (`recorded_orphans`, INF-024). Returns the number of
    processes ended."""
    folder = str(root()/"jobs"/key)
    found = []
    for process in psutil.process_iter(["pid","ppid","name","cmdline"]):
        try:
            cmdline = process.info["cmdline"] or []
            stage = (process.info["name"] or "").lower().startswith("python") and any(
                cmdline[index]=="-m" and cmdline[index+1].split(".")[0]=="engine" for index in range(len(cmdline)-1))
            if (process.pid!=os.getpid() and process.info["ppid"]==1 and stage
                    and any(folder in part for part in cmdline)):
                found.append(process)
                found.extend(process.children(recursive=True))
        except (psutil.NoSuchProcess,psutil.AccessDenied,psutil.ZombieProcess):
            continue
    if os.name=="nt":
        found.extend(recorded_orphans(key))   # INF-024: no process is ever re-parented to PID 1 on Windows
    for process in found:
        try:
            process.kill()
        except (psutil.NoSuchProcess,psutil.AccessDenied):
            pass
    psutil.wait_procs(found,timeout=3)
    return len(found)


STAGE_RECORD = "stage-process-*.json"


def record_stage(key, process):
    """Windows only (INF-024): note which process this worker started for a job, so that the next worker can end it
    when this one is killed outright. Windows keeps a dead parent's number on its children and never re-parents them to
    PID 1, so `end_orphans` cannot recognise them the POSIX way. The note holds the process ID and creation time of
    both the stage process and this worker: together they name one process exactly, even after Windows reuses the ID.
    Returns the note's path, or None when nothing was recorded (not Windows, or the note could not be written)."""
    if os.name!="nt":
        return None
    try:
        path = root()/"jobs"/key/STAGE_RECORD.replace("*",str(process.pid))
        path.write_text(json.dumps({"pid":process.pid,"created":psutil.Process(process.pid).create_time(),
                                    "worker":os.getpid(),"workerCreated":psutil.Process().create_time()}),
                        encoding="utf-8")
        return path
    except (psutil.Error,OSError,AttributeError,TypeError,ValueError):
        return None     # the note is best effort: failing to write it must never fail the job


def forget_stage(path):
    """Remove the note `record_stage` wrote, once its process has ended."""
    if path is not None:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass


def recorded_orphans(key):
    """The processes `record_stage` noted for this job whose worker is gone, each with its children (INF-024).

    A process is returned only when all of these hold: a note in this job's own folder names it; a process with that
    ID exists now and was created at exactly the recorded time (so it is that process, not a later one given the same
    ID); and no process with the recording worker's ID and creation time exists (that worker is dead). Anything
    uncertain (an unreadable note, a process that cannot be inspected, a worker that may be alive) ends nothing. Notes
    of a dead worker are removed; a live worker's notes are left for it."""
    found = []
    for path in sorted((root()/"jobs"/key).glob(STAGE_RECORD)):
        try:
            note = json.loads(path.read_text(encoding="utf-8"))
            pid, created = int(note["pid"]), float(note["created"])
            worker, worker_created = int(note["worker"]), float(note["workerCreated"])
        except (OSError,ValueError,KeyError,TypeError):
            forget_stage(path)                  # not a note this code can act on
            continue
        try:
            if psutil.Process(worker).create_time()==worker_created:
                continue                        # the worker that started it is alive (or is this one)
        except psutil.NoSuchProcess:
            pass
        except psutil.Error:
            continue                            # cannot tell whether that worker is alive: end nothing
        try:
            process = psutil.Process(pid)
            if pid!=os.getpid() and process.create_time()==created:
                found.append(process)
                found.extend(process.children(recursive=True))
        except psutil.NoSuchProcess:
            pass
        except psutil.Error:
            continue                            # cannot inspect it: end nothing and keep the note
        forget_stage(path)
    return found


def execute(job):
    if job["kind"] in ("source-download","analysis") and local_files.enabled():
        raise ResourceLimit(local_files.REASON)       # queued before local-files-only mode was turned on (DSC-012)
    if job["kind"]=="source-download":
        return run_download(job)
    if job["kind"]=="transcript-highlights":
        return run_transcript_highlights(job)
    if job["kind"]=="publishing-metadata":
        from . import publishing                # one text request for a finished clip (PUB-001); no media work
        return publishing.run(job)
    if job["kind"]!="analysis":
        return run_job(job)
    pending = root()/"jobs"/job["id"]/f"cache-{uuid4().hex}.pending"
    with slot("analysis"):
        with database() as db:
            if db.execute("SELECT state FROM jobs WHERE id=?",(job["id"],)).fetchone()[0]=="cancelling":
                transition(db,job["id"],"cancelled","cancelled")
                return
        try:
            completed = run_job(job,pending)
            if completed and pending.exists():
                try:
                    router = Router()
                    with closing(router.db):
                        analysis_cache.publish(router.db,json.loads(pending.read_text(encoding="utf-8")))
                except (OSError,sqlite3.Error,ValueError):
                    logging.getLogger(__name__).exception("Could not publish analysis cache for completed job %s",job["id"])
        finally:
            pending.unlink(missing_ok=True)


def run_job(job, pending=None):
    key,project,kind = job["id"],job["project"],job["kind"]
    payload = json.loads(job["payload"])
    folder = root()/"jobs"/key
    folder.mkdir(parents=True,exist_ok=True)
    check_disk(folder)
    check_memory()
    execution = uuid4().hex
    assets = root()/"assets"/project
    config = payload["config"]
    source_caption = assets/payload["subtitles"] if payload["subtitles"] else None
    command = [sys.executable,"-m","engine"]
    if kind=="analysis":
        if payload["video"]==LOCAL_ONLY_VIDEO:
            with database() as db:
                transition(db,key,"failed","failed",LOCAL_ONLY_REASON)
            return
        report = folder/f"analysis-{execution}.json"
        command.extend(["youtube",f"https://www.youtube.com/watch?v={payload['video']}",
                        "--duration",str(payload["duration"]),"--mode",config["mode"],
                        "--clips",str(config["count"]),"--min-duration",str(config["minimum"]),
                        "--max-duration",str(config["maximum"]),"--preferences",config["instructions"],
                        "--language",config["language"],"--confirm-analysis","--output",str(report),
                        "--stage-cache",str(pending)])
        title = payload.get("source_title")
        if title is None:  # Jobs queued by earlier builds contain only a cosmetic project title.
            with database() as db:
                title = source_title(db,payload["video"])
        if title:
            command.extend(["--source-title",title])
        if category := config.get("content_category"):
            command.extend(["--content-category",category])
        if output_mode := config.get("output_mode"):
            command.extend(["--output-mode",output_mode,"--pacing",config.get("pacing","auto")])
        if target := config.get("target_duration"):
            command.extend(["--target-duration",str(target)])
        if source_caption:
            command.extend(["--captions",str(source_caption)])
        else:
            command.append("--youtube-captions")
    else:
        plan = folder/"timeline.json"
        version = 3 if "segments" in payload["timeline"] else 2
        timeline = dict(version=version,sourceDurationSeconds=payload["duration"],
                        sourceReference={"asset":payload["source"],"project":project},clips=[payload["timeline"]])
        local = payload["video"].startswith("local-")
        if not local:
            timeline["youtubeId"] = payload["video"]
        plan.write_text(json.dumps(timeline,ensure_ascii=False),encoding="utf-8")
        command.extend(["process","--input",str(assets/payload["source"]),"--timeline",str(plan),
                        "--language",config["language"],"--confirm-rights","--max-duration","180",
                        "--output",str(folder)])
        if cache := os.getenv("CLIPR_RENDER_CACHE"):
            command.extend(["--cache",cache])
        framing = payload["timeline"].get("framing",{})
        if framing.get("mode") in ("auto","track") and not framing.get("keyframes"):
            command.extend(["--framing",framing["mode"],"--tracking-fallback","fit"])
        if source_caption:
            command.extend(["--subtitles",config["language"],str(source_caption)])
        elif not local:
            command.extend(["--youtube-id",payload["video"]])
        command.extend(speech_arguments(config,"--speech-backend"))
        if model := os.getenv("CLIPR_STUDIO_ALIGN_MODEL"):
            command.extend(["--align-model",model])
    job_log = folder/f"worker-{execution}.log"
    environment, measured, shown = None, None, None
    if kind!="analysis":
        measured = folder/f"render-progress-{execution}.txt"
        environment = dict(os.environ,CLIPR_RENDER_PROGRESS=str(measured))
    with job_log.open("xb") as log:
        # INF-020: the engine runs from this worker's own code root, with its expected code identity.
        process = subprocess.Popen(command,stdout=log,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,cwd=CODE_ROOT,
                                   env=engine_environment(environment))
        noted = record_stage(key,process)
        tick = 0
        try:
            while process.poll() is None:
                with database() as db:
                    state = db.execute("SELECT state FROM jobs WHERE id=?",(key,)).fetchone()[0]
                    if measured is not None and tick%5==0 and state=="running":
                        detail = render_progress(measured)
                        if detail!=shown:
                            transition(db,key,"running","rendering-media",detail)
                            shown = detail
                if state=="cancelling":
                    stop(process)
                    sweep()   # a stopped process cannot remove its own temporary folder
                    sweep(folder)
                    break
                if tick%5==0:
                    check_memory()
                    check_disk(folder)
                tick += 1
                heartbeat()
                time.sleep(0.4)
        finally:
            if process.poll() is None:
                stop(process)
            forget_stage(noted)
            sweep(folder)
            if measured is not None:
                measured.unlink(missing_ok=True)
                measured.with_name(measured.name+".json").unlink(missing_ok=True)

    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        analysis = json.loads(report.read_text(encoding="utf-8")) if kind=="analysis" and report.exists() else None
        if analysis is not None:
            usage = analysis.get("projectUsage",{})
            db.execute("INSERT INTO analysis_runs VALUES(?,?,?,?,?)",
                       (execution,key,time.time(),usage.get("cacheHits",0),
                        sum(bool(attempt.get("retryAttempt")) for attempt in analysis.get("attempts",[]))))
        if db.execute("SELECT state FROM jobs WHERE id=?",(key,)).fetchone()[0]=="cancelling":
            transition(db,key,"cancelled","cancelled")
            return
        if process.returncode:
            if analysis and analysis.get("retryAt") and analysis.get("automaticRetry",True):
                defer(db,key,max(time.time()+1,float(analysis["retryAt"])),
                      analysis.get("retryReason") or analysis.get("reason") or "Waiting for Gemini quota")
                return
            if analysis is not None:
                detail = analysis.get("reason") or explain((analysis.get("attempts") or [{}])[-1].get("failure"))
            else:
                detail = log_reason(job_log) or "The job stopped without a message. See the worker log for this job."
            transition(db,key,"failed","failed",detail)
            return
        completion_detail = ""
        if kind=="analysis":
            if analysis is None:
                raise ValueError("Analysis produced no report")
            record_candidates(db,project,analysis)
            route = analysis.get("analysisRoute",{})
            if route.get("strategy") and route.get("reason"):
                completion_detail = f"{route['strategy'].replace('-', ' ').capitalize()} · {route['reason']}"
            shortfall = selection_summary(analysis,int(payload.get("config",{}).get("count",5)))
            if shortfall and shortfall["shortfall"]:
                completion_detail += (" · " if completion_detail else "")+shortfall["sentence"]
            chosen = analysis.get("director",{}).get("selectedOutput")
            if chosen in ("highlight","story"):
                completion_detail += f" · Recommended {chosen}"
            if analysis.get("cacheHit"):
                completion_detail += " · Reused compatible analysis"
            elif analysis.get("projectUsage",{}).get("cacheHits"):
                completion_detail += " · Reused compatible analysis stage"
        else:
            result = next(folder.glob("run-*/clip-01.mp4"))
            media = result.relative_to(root()/"jobs").as_posix()
            published = db.execute("UPDATE clips SET media=? WHERE id=? AND revision=? AND decision='approved'",
                       (media,payload["clip"],payload["revision"]))
            if not published.rowcount:
                transition(db,key,"completed","completed","Saved an earlier revision; render the current edit to publish it")
                return
            record_export_identity(db,payload["clip"],media)
            completion_detail = framing_note(result.with_name("report.json"))
        transition(db,key,"completed","completed",completion_detail)
    return True


FRAMING_NOTES = (
    ("face model unavailable","The face detector is not set up on this computer, so this clip shows the whole picture "
                              "over a blurred background. Set CLIPR_FACE_MODEL to use this layout."),
    ("face model could not be loaded","The face detector could not be loaded, so this clip shows the whole picture "
                                      "over a blurred background."),
    ("OpenCV unavailable","The face detector is not installed on this computer, so this clip shows the whole picture "
                          "over a blurred background."),
    ("inference unavailable","The face detector could not run, so this clip shows the whole picture over a blurred "
                             "background."),
    ("Insufficient single-face coverage","No single face could be followed in this clip, so it shows the whole "
                                         "picture over a blurred background."),
    ("Too many camera cuts","This clip has too many camera cuts to follow a face, so it shows the whole picture over "
                            "a blurred background."),
    ("followed for part of the clip","A face was followed where there is one; the rest of the clip shows the whole "
                                     "picture over a blurred background."),
)


def framing_note(report):
    """A plain sentence for the finished export when the chosen layout could not be applied as asked (RFM-017).
    Reads the engine's own warnings; an export that was framed as asked gets no note."""
    try:
        warnings = json.loads(Path(report).read_text(encoding="utf-8")).get("warnings",[])
    except (OSError,ValueError,AttributeError):
        return ""
    for warning in warnings:
        for marker,sentence in FRAMING_NOTES:
            if marker in str(warning):
                return sentence
    return ""


def engine_environment(base=None):
    from engine import runtime
    return runtime.engine_environment(base)


def record_export_identity(db, clip, media):
    """INF-020: which engine made this export, so an export can always be traced to its code."""
    from engine import runtime
    identity = runtime.started() or {}
    from .store import engine_revision
    db.execute("INSERT OR REPLACE INTO export_identity VALUES(?,?,?,?,?,?,?,?,?)",
               (clip,media,identity.get("environment"),identity.get("release"),identity.get("revision") or engine_revision(),
                identity.get("code") or runtime.code_hash(),str(CODE_ROOT),sys.executable,time.time()))


def render_progress(path):
    """The export encode's progress from FFmpeg's `-progress` file (UIX-026): output time encoded against the planned
    output length. Before the encode starts (loudness measured, captions placed) and after it ends (the export is
    checked) there is no measure, and the sentence says what is happening instead."""
    try:
        expected = float(json.loads(Path(str(path)+".json").read_text(encoding="utf-8"))["expectedSeconds"])
    except (OSError,ValueError,KeyError,TypeError):
        return "Preparing the export"
    try:
        text = path.read_text(encoding="utf-8",errors="replace")
    except OSError:
        text = ""
    if "progress=end" in text:
        return "Checking the export"
    times = re.findall(r"^out_time_us=(\d+)$",text,re.M)
    done = int(times[-1])/1e6 if times else 0.0
    return f"Rendered: {min(done,expected):.1f} of {expected:.1f} s" if expected>0 else "Rendering"


def stage_progress(run, noun):
    """How far a run in the persistent stage store has come, as a sentence for the Processing list."""
    from engine.stages import Store
    try:
        with Store() as store:
            counts = store.status(run)["counts"]
    except sqlite3.Error:
        return ""
    total = sum(counts.values())
    return f"{noun}: {counts['completed']} of {total} parts done" if total else ""


def supervise(key, command, log_path, stage, progress, timeout_seconds=None):
    """Run one stage command. Reports progress, and stops it when the job is being cancelled. Returns the exit code, or None when cancelled."""
    shown, detail, tick = None, "", 0
    seconds = int(os.getenv("CLIPR_STUDIO_STAGE_TIMEOUT_SECONDS","21600") if timeout_seconds is None else timeout_seconds)
    if seconds<=0:
        raise ValueError("CLIPR_STUDIO_STAGE_TIMEOUT_SECONDS must be positive")
    deadline = time.monotonic()+seconds
    with log_path.open("xb") as log:
        process = subprocess.Popen(command,stdout=log,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,cwd=CODE_ROOT,
                                   env=engine_environment())
        noted = record_stage(key,process)
        try:
            while process.poll() is None:
                if tick%5==0:   # the stage store is read every two seconds, the cancel flag every 0.4 s
                    detail = progress()
                tick += 1
                with database() as db:
                    state = db.execute("SELECT state FROM jobs WHERE id=?",(key,)).fetchone()[0]
                    if state=="running" and detail and detail!=shown:
                        transition(db,key,"running",stage,detail)
                        shown = detail
                if state=="cancelling":
                    stop(process)
                    sweep()
                    return None
                try:
                    if time.monotonic()>deadline:
                        raise ResourceLimit(f"Stage exceeded its {seconds:g}-second processing timeout. Completed parts were kept.")
                    if tick%5==1:
                        check_memory()
                        check_disk(log_path.parent)
                except ResourceLimit as exc:
                    stop(process)
                    sweep()
                    log.write(f"\nclipr: {exc}\n".encode("utf-8"))
                    return 1
                heartbeat()
                time.sleep(0.4)
        finally:
            if process.poll() is None:
                stop(process)
            forget_stage(noted)
            sweep(log_path.parent)
    return process.returncode


def replay_metadata(report, duration):
    """Most Replayed evidence from the download report (EVD-035), checked again against the published media. A missing or
    mismatched heatmap is kept as `available: False` with its reason: that is normal and changes nothing else."""
    from engine import replay
    try:
        saved = json.loads(report.read_text(encoding="utf-8")).get("replayHeatmap") if report.is_file() else None
    except (ValueError,AttributeError,OSError):
        saved = None
    if not isinstance(saved,dict) or saved.get("source")!=replay.SOURCE:
        return {}
    checked = replay.revalidate(saved,duration)
    if checked:
        return {"replayHeatmap":checked}
    return {"replayHeatmap":dict(saved,available=False,markers=[],
                                 reason=saved.get("reason") or "Most Replayed data does not match the downloaded media")}


def saved_heatmap(project, source):
    """The usable Most Replayed evidence saved with this project's source, or None (reads the database only)."""
    with database() as db:
        row = db.execute("SELECT metadata FROM asset_metadata WHERE project=? AND name=?",(project,source)).fetchone()
    try:
        heat = json.loads(row["metadata"]).get("replayHeatmap") if row else None
    except (ValueError,TypeError,AttributeError):
        return None
    return heat if isinstance(heat,dict) and heat.get("available") else None


def download_outcome(folder, staging, cancelled):
    """The sentence for a download that stopped: Clipr's own reason when the downloader gave one, and whether the
    bytes fetched so far are kept for Resume (SRC-006). Never the downloader's text, which may hold a signed address."""
    from engine.download import megabytes, staged_record
    kept = staged_record(staging)
    held = ""
    if kept:
        total = kept.get("totalBytes")
        held = (f"{megabytes(kept['bytes'])} of {megabytes(total)} is kept" if isinstance(total,(int,float)) and total>=kept["bytes"]
                else f"{megabytes(kept['bytes'])} is kept")
    if cancelled:
        return f"Download paused: {held}. Resume continues from there." if held else "Download stopped before any media was saved."
    reason = ""
    try:
        reason = str(json.loads((folder/"download-failure.json").read_text(encoding="utf-8")).get("message") or "")
    except (OSError,ValueError,AttributeError):
        pass
    if not reason:
        reason = ("YouTube download failed. The video may be unavailable, restricted, too large, or lack a compatible MP4 format. "
                  "You can retry or attach an authorised local copy.")
    if held and "resume continues" not in reason.lower():
        reason += f" {held[0].upper()+held[1:]}; Resume continues from there."
    return reason


def run_download(job):
    """Acquire in a subprocess, then attach only to the unchanged, uncancelled project. A transfer that stops keeps
    its bytes in the project's staging folder, and the next run for the same resolution continues them (SRC-006).
    With `replaces`, the new file takes the place of the named source once it is validated (SRC-007)."""
    from engine.download import byte_limit, clear_staging, identifier, staging_cap
    from engine.workspace import folder_bytes
    from .store import download_staging
    key = job["id"]
    payload = json.loads(job["payload"])
    if payload.get("rights") is not True:
        raise ValueError("Source download requires confirmed rights")
    identifier("https://www.youtube.com/watch?v="+payload["video"])
    durations.project(payload["duration"],payload["language"])
    with database() as db:
        row = db.execute("SELECT source,video FROM projects WHERE id=?",(job["project"],)).fetchone()
        if (row["source"] or None)!=(payload.get("replaces") or None) or row["video"]!=payload["video"]:
            raise ResourceLimit("The project's source changed; download was not started")
    folder = root()/"jobs"/key
    folder.mkdir(parents=True,exist_ok=True)
    staging = download_staging(job["project"])
    if payload.get("fresh") and job["attempt"]==1:
        clear_staging(staging)
    target = folder/"download.mp4"
    command = [sys.executable,"-m","engine","download","https://www.youtube.com/watch?v="+payload["video"],
               "--confirm-rights","--height",str(payload["height"]),"--duration",str(payload["duration"]),
               "--language",payload["language"],"--output",str(target)]
    measured = folder/"download-progress.json"
    command.extend(["--progress",str(measured),"--staging",str(staging),"--failure",str(folder/"download-failure.json")])
    def progress():
        used = folder_bytes(folder)+(folder_bytes(staging) if staging.is_dir() else 0)
        cap = staging_cap()
        if used>cap:
            raise ResourceLimit("Download staging exceeds its storage budget")
        # A percentage only from bytes done against the exact total the downloader reported (UIX-025).
        try:
            report = json.loads(measured.read_text(encoding="utf-8"))
            done,total = float(report["doneBytes"]),float(report["totalBytes"])
            if total>0:
                return f"Downloaded: {min(done,total)/2**20:.1f} of {total/2**20:.1f} MiB"
        except (OSError,ValueError,KeyError,TypeError):
            pass
        return f"Downloading source · {used/2**20:.1f} MiB staged"
    try:
        log = folder/f"download-{uuid4().hex}.log"
        code = supervise(key,command,log,"downloading-source",progress,
                         timeout_seconds=int(os.getenv("CLIPR_YOUTUBE_TIMEOUT_SECONDS","10800"))+60)
        replaced = None
        with database() as db:
            db.execute("BEGIN IMMEDIATE")
            state = db.execute("SELECT state FROM jobs WHERE id=?",(key,)).fetchone()[0]
            if code is None or state=="cancelling":
                transition(db,key,"cancelled","cancelled",download_outcome(folder,staging,True))
                return
            if code or not target.is_file():
                # yt-dlp diagnostics may include signed URLs; do not publish them in API errors.
                transition(db,key,"failed","failed",download_outcome(folder,staging,False))
                return
            row = db.execute("SELECT source,video,duration FROM projects WHERE id=?",(job["project"],)).fetchone()
            if ((row["source"] or None)!=(payload.get("replaces") or None) or row["video"]!=payload["video"]
                    or row["duration"]!=payload["duration"]):
                transition(db,key,"failed","failed","The source changed during download. The existing source was kept.")
                return
            from engine.media import probe
            meta = probe(target)
            report = target.with_suffix(".json")
            if report.is_file():
                try:
                    evidence = json.loads(report.read_text(encoding="utf-8")).get("languageEvidence")
                except (ValueError,AttributeError):
                    evidence = None
                if isinstance(evidence,dict):
                    meta["languageEvidence"] = evidence
                meta.update(replay_metadata(report,meta["duration"]))
            if abs(meta["duration"]-row["duration"])>2 or target.stat().st_size>byte_limit():
                raise ResourceLimit("Downloaded media does not match this project or its size limit")
            assets = root()/"assets"/job["project"]
            assets.mkdir(parents=True,exist_ok=True)
            name = uuid4().hex+".mp4"
            destination = assets/name
            target.rename(destination)
            try:
                db.execute("UPDATE projects SET source=? WHERE id=?",(name,job["project"]))
                db.execute("INSERT INTO asset_metadata VALUES(?,?,?)",(name,job["project"],json.dumps(meta)))
                transition(db,key,"completed","completed",
                           f"YouTube source replaced with the new download ({meta['width']} × {meta['height']}). Clips and edits are kept; "
                           "exports made before now still show the earlier picture until they are exported again."
                           if row["source"] else "YouTube source attached locally. No AI analysis was requested.")
                # The earlier file goes only when nothing queued still names it (SRC-007).
                if row["source"] and not db.execute("SELECT 1 FROM jobs WHERE project=? AND id!=? AND state IN ('queued','running','cancelling')",
                                                    (job["project"],key)).fetchone():
                    replaced = row["source"]
                    db.execute("DELETE FROM asset_metadata WHERE project=? AND name=?",(job["project"],replaced))
            except BaseException:
                destination.unlink(missing_ok=True)
                raise
        if replaced:
            (root()/"assets"/job["project"]/replaced).unlink(missing_ok=True)
            (root()/"assets"/job["project"]/replaced).with_suffix(".jpg").unlink(missing_ok=True)
            import shutil
            shutil.rmtree(root()/"assets"/job["project"]/"posters",ignore_errors=True)   # stills of the earlier picture
    finally:
        target.unlink(missing_ok=True)
        target.with_suffix(".json").unlink(missing_ok=True)
        measured.unlink(missing_ok=True)
        measured.with_name(measured.name+".part").unlink(missing_ok=True)
        (folder/"download-failure.json").unlink(missing_ok=True)
        sweep(folder)


def run_transcript_highlights(job):
    """Opt-in route: a whole-source transcript, then highlights grounded in its rows. Both run as stored stages,
    so a retried or resumed job repeats no finished transcript part and no answered provider request."""
    key,project = job["id"],job["project"]
    payload = json.loads(job["payload"])
    config = payload["config"]
    folder = root()/"jobs"/key
    folder.mkdir(parents=True,exist_ok=True)
    execution = uuid4().hex
    assets = root()/"assets"/project
    transcript, result = folder/"transcript.json", folder/"highlights.json"
    local_only = payload.get("localOnly") is True
    answers = os.getenv("CLIPR_STUDIO_HIGHLIGHT_ANSWERS")
    selector = payload.get("selector","gemini")
    on_device = selector in ("local","deterministic","editorial","smart")      # EDT-014: nothing leaves the computer

    def finish(state, detail=""):
        with database() as db:
            current = db.execute("SELECT state FROM jobs WHERE id=?",(key,)).fetchone()[0]
            if current=="cancelling" or state=="cancelled":
                transition(db,key,"cancelled","cancelled","Stopped. Finished parts are kept and a retry continues from them.")
            else:
                transition(db,key,state,state,detail)

    def granted(name):
        """`--retry-failed` for one command, the first time this job runs it. The owner's retry is spent once: when the
        job comes back after a deferral or a worker restart, parts that failed again are left alone."""
        marker = folder/f"retry-{name}.granted"
        if payload.get("failedParts")!="retry" or marker.exists():
            return []
        marker.write_text(str(time.time()),encoding="utf-8")
        return ["--retry-failed"]

    if not local_only and not answers and not on_device:
        if payload["video"]==LOCAL_ONLY_VIDEO:
            return finish("failed",LOCAL_ONLY_REASON)
        if payload.get("externalProcessing") is not True:
            return finish("failed","Start a new highlights run to confirm permission to send the transcript to Gemini.")

    durations.project(payload["duration"],config["language"])
    command = [sys.executable,"-m","engine","transcript","--confirm-rights","--language",config["language"],
               "--run",f"studio-{key}-transcript","--output",str(transcript),*granted("transcript")]
    if not local_only and not payload["video"].startswith("local-"):
        command.extend(["--youtube-id",payload["video"]])
    if payload.get("failedParts")=="skip":
        command.append("--allow-partial")
    if payload.get("source"):
        command.extend(["--input",str(assets/payload["source"])])
        command.extend(speech_arguments(config,"--backend"))
    else:
        command.extend(["--duration",str(payload["duration"])])
    if payload.get("subtitles"):
        command.extend(["--subtitles",str(assets/payload["subtitles"])])
    code = supervise(key,command,folder/f"transcript-{execution}.log","building-transcript",
                     lambda: stage_progress(f"studio-{key}-transcript","Transcript"))
    if code is None or code==4:
        return finish("cancelled")
    if (code and not (code==3 and payload.get("failedParts")=="skip")) or not transcript.is_file():
        return finish("failed",log_reason(folder/f"transcript-{execution}.log") or "The transcript could not be built. See the job log.")

    info = json.loads(transcript.read_text(encoding="utf-8"))
    unread_audio = info["coverage"]["unread"]
    if local_only:
        detail = "Local transcript ready."
        if unread_audio:
            detail += f" {len(unread_audio)} source intervals could not be read."
        return finish("completed",detail)
    if not answers and not on_device and restricted_transcript(info):
        return finish("failed",LOCAL_ONLY_REASON)
    with database() as db:
        current = db.execute("SELECT state FROM jobs WHERE id=?",(key,)).fetchone()[0]
        attached = db.execute("SELECT source,subtitles FROM projects WHERE id=?",(project,)).fetchone()
        assets_changed = tuple(attached)!=(payload.get("source"),payload.get("subtitles")) and not on_device
        if current!="cancelling" and (answers or not assets_changed):
            transition(db,key,"running","finding-highlights","Reading the transcript in parts")
    if current=="cancelling":
        return finish("cancelled")
    if not answers and assets_changed:
        return finish("failed","The attached assets changed. Confirm permission in a new highlights run.")
    command = [sys.executable,"-m","engine","highlights","--transcript",str(transcript),"--clips",str(config["count"]),
               "--min-duration",str(config["minimum"]),"--max-duration",str(config["maximum"]),
               "--preferences",config["instructions"],"--run",f"studio-{key}-highlights","--output",str(result),*granted("highlights")]
    if selector=="editorial":
        # Sprint 21, opt-in and not offered in the UI: local editorial discovery over the whole source, with the source's
        # loudness and reactions when it is attached. Not the default; activation needs the owner's approval.
        command.append("--editorial")
        if payload.get("source"):
            command.extend(["--source",str(assets/payload["source"])])
    elif selector=="smart":
        # Smart offline (opt-in): both no-model selectors fused, refined and gated, one cut per clip. A saved Most Replayed
        # heatmap that still matches the source adds nominations only (EVD-035); it never scores or approves a clip.
        command.append("--smart")
        if payload.get("source"):
            command.extend(["--source",str(assets/payload["source"])])
            heat = saved_heatmap(project,payload["source"])
            if heat:
                (folder/"replay-heatmap.json").write_text(json.dumps(heat),encoding="utf-8")
                command.extend(["--heatmap",str(folder/"replay-heatmap.json")])
    elif on_device:
        command.append("--local" if selector=="local" else "--deterministic")
    elif answers:
        command.extend(["--answers",answers])
    else:
        command.extend(["--live","--confirm-provider-requests",os.getenv("CLIPR_STUDIO_HIGHLIGHT_REQUESTS","8")])
    code = supervise(key,command,folder/f"highlights-{execution}.log","finding-highlights",
                     lambda: stage_progress(f"studio-{key}-highlights","Highlights"))
    if code is None:
        return finish("cancelled")
    found = json.loads(result.read_text(encoding="utf-8")) if result.is_file() else None
    if found is None:
        return finish("failed",log_reason(folder/f"highlights-{execution}.log") or "Highlights could not be chosen. See the job log.")
    requests = found["requests"]
    if not found["complete"] and requests["waiting"] and found.get("automaticRetry",True):
        with database() as db:
            if db.execute("SELECT state FROM jobs WHERE id=?",(key,)).fetchone()[0]=="cancelling":
                return finish("cancelled")
            defer(db,key,max(time.time()+1,float(found.get("deferredUntil") or time.time()+60)),
                  f"{requests['waiting']} of {len(found['windows'])} parts wait for the request allowance. Finished parts are kept.")
        return
    recommendations = found["recommendations"]
    causes = "; ".join((found.get("shortfall") or {}).get("causes",[]))
    clock = lambda value: f"{int(value)//3600}:{int(value)%3600//60:02d}:{int(value)%60:02d}"
    warning = ""
    if found.get("providerFailure"):
        warning = explain(found["providerFailure"])+" "
    elif found.get("automaticRetry") is False:
        warning = "Gemini requests are paused. Retry explicitly after the cooldown; the local transcript is kept. "
    if unread_audio:
        warning += ("Unrecognised source intervals: "+", ".join(f"{clock(a)} to {clock(b)}" for a,b in unread_audio[:4])
                   + (f" and {len(unread_audio)-4} more" if len(unread_audio)>4 else "")+" · ")
    if not recommendations:
        return finish("failed",warning+"No highlight passed the checks"+(f": {causes}" if causes else ""))
    built = None
    if payload.get("buildClips"):
        # Sprint 13 hybrid route: the nominations (Gemini's or the local selector's) seed local narrative construction,
        # which builds valid clips or stories, rejects invalid ones and lists uncertain ones for review.
        built = construct_clips(key,folder,execution,transcript,result,config,payload)
        if built is None:
            return finish("cancelled")
        if isinstance(built,str):
            return finish("failed",warning+built)
        if not built["recommendations"] and not built["review"]:
            return finish("failed",warning+"No complete clip could be built from the nominations: "+(built.get("shortfall") or ""))
    clips = [dict(title=item["title"],startSeconds=item["startSeconds"],endSeconds=item["endSeconds"],
                  editorialScore=item["score"],rationale=item["reason"],
                  selectionSource=item.get("source") or found["origin"].get("kind"),
                  transcriptGrounding=dict(startRow=item["startRow"],endRow=item["endRow"],measuredEdges=item["measuredEdges"],
                                           topic=item["topic"],rank=item["rank"],text=item["text"],
                                           narrativeFlags=item.get("narrativeFlags",[]),
                                           # Smart offline only, report-only: where viewers replayed (never a score) and
                                           # the structural diagnostics (EVD-035, EDT-033).
                                           **{k:item[k] for k in ("replayPeaks","structure") if item.get(k)}))
             for item in sorted(recommendations,key=lambda item: item["rank"])]
    stories = []
    if built is not None:
        from engine import moments
        clips, stories = moments.studio_candidates(built,payload["video"])
    if selector=="smart":
        # Captions are cut at the same phrases as the clips, with the transcript's language rules (EDT-022, EDT-034).
        from engine import candidate_fusion
        track = candidate_fusion.caption_track(info,config["language"])
    elif selector=="editorial":
        # Clips may start or end at a pause inside a recogniser row (EDT-022): captions are cut at the same phrases.
        from engine import local_discovery
        track = local_discovery.caption_track(info,config["language"])
    else:
        track = caption_track(info,config["language"])
    template = caption_appearance(config)        # the appearance the new clips are saved with: its font decides the fitting
    for clip in clips:
        clip["captions"] = caption_screens_for(project_captions(track,clip["startSeconds"],clip["endSeconds"]),template)
    for story in stories:
        for segment in story["segments"]:
            segment["captions"] = source_annotations(caption_screens_for(
                project_captions(track,segment["startSeconds"],segment["endSeconds"]),template),segment["startSeconds"])
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT state FROM jobs WHERE id=?",(key,)).fetchone()[0]=="cancelling":
            transition(db,key,"cancelled","cancelled")
            return
        record_candidates(db,project,dict(videoId=payload["video"],clips=clips,stories=stories))
        label = {"local":"Local AI highlights (experimental)","deterministic":"Rule-based highlights (no model)",
                 "editorial":"Local editorial discovery (no model, evaluation)",
                 "smart":"Smart offline highlights (no model, opt-in)"}.get(selector,"Transcript highlights")
        if built is not None:
            label += " with local clip building"
            detail = (f"{warning}{label} · {len(built['recommendations'])} of {found['limits']['count']} recommended, "
                      f"{len(built['review'])} for your review · {len(built['refused'])+len(built['rejected'])} moments could not become valid clips · "
                      f"{len(found['windows'])} parts read, {requests['reused']} reused")
        elif selector=="editorial":
            detail = (f"{warning}{label} · {len(clips)} of {found['limits']['count']} recommended · "
                      f"{found['coverage']['candidates']} candidates across the whole source, best {len(found.get('pool') or [])} compared")
        elif selector=="smart":
            coverage = found.get("coverage") or {}
            detail = (f"{warning}{label} · {len(clips)} of {found['limits']['count']} recommended · "
                      f"{coverage.get('refined',0)} stories refined, {coverage.get('admissible',0)} pass the ending and context checks"
                      +(" · YouTube Most Replayed peaks used as extra places to look" if found.get("replayHeatmapUsed") else ""))
        else:
            detail = (f"{warning}{label} · {len(clips)} of {found['limits']['count']} recommended · "
                      f"{len(found['windows'])} parts read, {requests['reused']} reused")
        if not found["complete"]:
            missed = [f"{entry['index']+1} ({clock(entry['startSeconds'])} to {clock(entry['endSeconds'])})"
                      for entry in found["windows"] if entry["state"] not in ("read","reused")]
            detail += " · some parts could not be read: "+", ".join(missed[:4])+". Retry unread parts sends them again"
        if causes:
            detail += f" · {causes}"
        transition(db,key,"completed","completed",detail[:600])
    return True


def local_model_ready():
    """The approved local selector is configured, not evaluation-only, and its files verify (reads files only)."""
    from engine import local_selector
    rules = local_selector.settings()
    if not rules["model"] or rules["model"] in local_selector.EVALUATION_ONLY:
        return False
    try:
        local_selector.verify(rules["models"],rules["model"])
    except (local_selector.LocalModelError,OSError,ValueError):
        return False
    return True


def construct_clips(key, folder, execution, transcript, highlights_result, config, payload):
    """Run `engine.moments` on a finished highlights result. Returns the result, None when cancelled, or a failure reason.
    The local model checks clips only for English with a ready local selector; otherwise construction runs without a
    model and never invents a verdict (clips that keep a whole nominated moment are recommended, others go to review)."""
    from engine import moments
    output = folder/"moments.json"
    policy = moments.policy_for(config.get("content_category"),config.get("language"))
    maximum = config["maximum"]
    if policy=="podcast" and config.get("story_budget")==90:
        maximum = max(maximum,90)          # the owner's opt-in 90-second podcast stories
    command = [sys.executable,"-m","engine.moments","--transcript",str(transcript),"--seeds",str(highlights_result),
               "--policy",policy,"--clips",str(config["count"]),"--min-duration",str(config["minimum"]),
               "--max-duration",str(maximum),"--run",f"studio-{key}-moments","--output",str(output)]
    if not (config.get("language")=="en" and local_model_ready()):
        command.append("--no-model")
    with database() as db:
        if db.execute("SELECT state FROM jobs WHERE id=?",(key,)).fetchone()[0]=="cancelling":
            return None
        transition(db,key,"running","building-clips","Building complete clips from the nominations")
    code = supervise(key,command,folder/f"moments-{execution}.log","building-clips",
                     lambda: stage_progress(f"studio-{key}-moments","Clip building"))
    if code is None:
        return None
    if code or not output.is_file():
        return log_reason(folder/f"moments-{execution}.log") or "Clips could not be built from the nominations. See the job log."
    return json.loads(output.read_text(encoding="utf-8"))


def work(once=False):
    load_settings()
    from engine import runtime
    runtime.begin("worker")                    # INF-020: storage, configuration and code identity checked once here
    with worker_slot():
        sweep()   # folders left by a worker that was interrupted
        for folder in (root()/"jobs").glob("*"):
            if folder.is_dir():
                sweep(folder)
        with database() as db:
            for row in db.execute("SELECT id,state,kind FROM jobs WHERE state IN ('running','cancelling')").fetchall():
                end_orphans(row["id"])
                if row["kind"]=="source-download":
                    # A killed worker may leave the validated file between
                    # subprocess completion and attachment. It is still staging.
                    staged = root()/"jobs"/row["id"]/"download.mp4"
                    staged.unlink(missing_ok=True)
                    staged.with_suffix(".json").unlink(missing_ok=True)
                if row["state"]=="running" and row["kind"]=="transcript-highlights":
                    # Its finished parts are in the stage store, so it continues instead of failing.
                    transition(db,row["id"],"queued","queued","Continuing after a worker restart. Finished parts are kept.")
                    continue
                state = "cancelled" if row["state"]=="cancelling" else "failed"
                transition(db,row["id"],state,state,"Previous worker exited before completing the job")
        while True:
            heartbeat()
            if not once:
                expiry.run_quietly()            # DSC-011: hourly, deletes live API test evidence once it is due
            job = claim() if queued() else None
            if job:
                try:
                    runtime.verify()            # the code must still be what this worker started with
                except runtime.IsolationError as exc:
                    with database() as db:
                        transition(db,job["id"],"failed","failed",str(exc))
                    if once:
                        return
                    continue
                try:
                    execute(job)
                except Exception as exc:
                    with database() as db:
                        state = db.execute("SELECT state FROM jobs WHERE id=?",(job["id"],)).fetchone()[0]
                        state = "cancelled" if state=="cancelling" else "failed"
                        detail = str(exc) if isinstance(exc,ResourceLimit) else f"Worker error ({type(exc).__name__})"
                        transition(db,job["id"],state,state,detail)
            if once:
                return
            if not job:
                time.sleep(0.5)


if __name__=="__main__":
    import signal
    def interrupted(*_):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM,interrupted)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--once",action="store_true")
    try:
        work(parser.parse_args().once)
    except KeyboardInterrupt:
        pass
