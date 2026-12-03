"""Run a single Clipr Studio worker alongside the loopback API."""
import argparse
import json
import os
import subprocess
import sys
import time
from uuid import uuid4

import psutil

from engine.routing import load_settings, slot
from .store import database, defer, root, record_candidates, transition


def claim():
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        job = db.execute("""SELECT jobs.* FROM jobs LEFT JOIN job_schedule ON job_schedule.job=jobs.id
                            WHERE state='queued' AND (due IS NULL OR due<=?) ORDER BY created LIMIT 1""",
                         (time.time(),)).fetchone()
        if job:
            stage = "selecting-clips" if job["kind"]=="analysis" else "rendering-media"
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


def execute(job):
    key,project,kind = job["id"],job["project"],job["kind"]
    payload = json.loads(job["payload"])
    folder = root()/"jobs"/key
    folder.mkdir(parents=True,exist_ok=True)
    execution = uuid4().hex
    assets = root()/"assets"/project
    config = payload["config"]
    source_caption = assets/payload["subtitles"] if payload["subtitles"] else None
    command = [sys.executable,"-m","engine"]
    if kind=="analysis":
        report = folder/f"analysis-{execution}.json"
        command.extend(["youtube",f"https://www.youtube.com/watch?v={payload['video']}",
                        "--duration",str(payload["duration"]),"--mode",config["mode"],
                        "--clips",str(config["count"]),"--min-duration",str(config["minimum"]),
                        "--max-duration",str(config["maximum"]),"--preferences",config["instructions"],
                        "--language",config["language"],"--confirm-analysis","--output",str(report)])
        if title := payload.get("title"):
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
        plan.write_text(json.dumps(dict(version=version,youtubeId=payload["video"],sourceDurationSeconds=payload["duration"],
                                        sourceReference={"asset":payload["source"],"project":project},
                                        clips=[payload["timeline"]]),ensure_ascii=False),encoding="utf-8")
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
        else:
            command.extend(["--youtube-id",payload["video"]])
        for option,variable in (("--whisper-model","CLIPR_STUDIO_WHISPER_MODEL"),("--align-model","CLIPR_STUDIO_ALIGN_MODEL")):
            if model := os.getenv(variable):
                command.extend([option,model])
    with (folder/f"worker-{execution}.log").open("xb") as log:
        process = subprocess.Popen(command,stdout=log,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL)
        try:
            while process.poll() is None:
                with database() as db:
                    state = db.execute("SELECT state FROM jobs WHERE id=?",(key,)).fetchone()[0]
                if state=="cancelling":
                    stop(process)
                    break
                time.sleep(0.4)
        finally:
            if process.poll() is None:
                stop(process)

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
            if analysis and analysis.get("retryAt"):
                defer(db,key,max(time.time()+1,float(analysis["retryAt"])),
                      analysis.get("retryReason") or analysis.get("reason") or "Waiting for Gemini quota")
                return
            if analysis is not None:
                reason = analysis.get("reason") or (analysis.get("attempts") or [{}])[-1].get("failure")
                detail = str(reason or "Analysis could not complete")
            else:
                detail = "See the local worker log for this job"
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
            chosen = analysis.get("director",{}).get("selectedOutput")
            if chosen in ("highlight","story"):
                completion_detail += f" · Recommended {chosen}"
        else:
            result = next(folder.glob("run-*/clip-01.mp4"))
            published = db.execute("UPDATE clips SET media=? WHERE id=? AND revision=? AND decision='approved'",
                       (result.relative_to(root()/"jobs").as_posix(),payload["clip"],payload["revision"]))
            if not published.rowcount:
                transition(db,key,"completed","completed","Saved an earlier revision; render the current edit to publish it")
                return
        transition(db,key,"completed","completed",completion_detail)


def work(once=False):
    load_settings()
    with slot("studio-worker"):
        with database() as db:
            for row in db.execute("SELECT id,state FROM jobs WHERE state IN ('running','cancelling')"):
                state = "cancelled" if row["state"]=="cancelling" else "failed"
                transition(db,row["id"],state,state,"Previous worker exited before completing the job")
        while True:
            job = claim()
            if job:
                try:
                    execute(job)
                except Exception as exc:
                    with database() as db:
                        state = db.execute("SELECT state FROM jobs WHERE id=?",(job["id"],)).fetchone()[0]
                        state = "cancelled" if state=="cancelling" else "failed"
                        transition(db,job["id"],state,state,f"Worker error ({type(exc).__name__})")
            if once:
                return
            if not job:
                time.sleep(0.5)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--once",action="store_true")
    work(parser.parse_args().once)
