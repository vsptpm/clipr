import json
import os
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

from engine.timeline import story_mapping, validate


def root():
    path = Path(os.getenv("CLIPR_STUDIO_DIR", Path(__file__).resolve().parents[1]/"storage"/"studio")).resolve()
    path.mkdir(parents=True,exist_ok=True)
    return path


@contextmanager
def database():
    conn = sqlite3.connect(root()/"studio.sqlite3",timeout=15)
    conn.row_factory = sqlite3.Row
    try:
        conn.executescript("""
        PRAGMA journal_mode=WAL;
        PRAGMA foreign_keys=ON;
        CREATE TABLE IF NOT EXISTS projects (
          id TEXT PRIMARY KEY, title TEXT, video TEXT, duration REAL, config TEXT,
          source TEXT, subtitles TEXT, created REAL
        );
        CREATE TABLE IF NOT EXISTS clips (
          id TEXT PRIMARY KEY, project TEXT REFERENCES projects(id), candidate TEXT,
          edit TEXT, decision TEXT, revision INTEGER, media TEXT
        );
        CREATE TABLE IF NOT EXISTS asset_metadata (
          name TEXT PRIMARY KEY, project TEXT REFERENCES projects(id), metadata TEXT
        );
        CREATE TABLE IF NOT EXISTS jobs (
          id TEXT PRIMARY KEY, project TEXT REFERENCES projects(id), kind TEXT, payload TEXT,
          state TEXT, stage TEXT, detail TEXT, attempt INTEGER, created REAL
        );
        CREATE TABLE IF NOT EXISTS events (
          id INTEGER PRIMARY KEY, job TEXT REFERENCES jobs(id), stage TEXT, at REAL, detail TEXT
        );
        CREATE TABLE IF NOT EXISTS analysis_runs (
          id TEXT PRIMARY KEY, job TEXT REFERENCES jobs(id), at REAL NOT NULL,
          cache_hits INTEGER, provider_retries INTEGER
        );
        CREATE TABLE IF NOT EXISTS job_schedule (
          job TEXT PRIMARY KEY REFERENCES jobs(id), due REAL NOT NULL
        );
        CREATE UNIQUE INDEX IF NOT EXISTS one_live_job
          ON jobs(project,kind) WHERE state IN ('queued','running','cancelling');
        """)
        with conn:
            yield conn
    finally:
        conn.close()


def event(db, job, stage, detail=""):
    db.execute("INSERT INTO events(job,stage,at,detail) VALUES(?,?,?,?)",(job,stage,time.time(),detail))


def enqueue(db, project, kind, payload, attempt=1):
    identifier = uuid4().hex
    db.execute("INSERT INTO jobs VALUES(?,?,?,?,'queued','queued','',?,?)",
               (identifier,project,kind,json.dumps(payload),attempt,time.time()))
    event(db,identifier,"queued")
    return identifier


def transition(db, job, state, stage, detail=""):
    db.execute("UPDATE jobs SET state=?,stage=?,detail=? WHERE id=?",(state,stage,detail,job))
    event(db,job,stage,detail)


def defer(db, job, due, reason):
    db.execute("INSERT OR REPLACE INTO job_schedule VALUES(?,?)",(job,due))
    transition(db,job,"queued","waiting-for-quota",reason)


def record_candidates(db, project, report):
    row = db.execute("SELECT * FROM projects WHERE id=?",(project,)).fetchone()
    if report.get("videoId")!=row["video"] or not isinstance(report.get("clips"),list):
        raise ValueError("Analysis must contain clips for this YouTube video")
    stories = report.get("stories",[])
    if not isinstance(stories,list) or any(not isinstance(story,dict) or "segments" not in story for story in stories):
        raise ValueError("Invalid story candidates")
    candidates = []
    decision = report.get("director")
    selected = decision.get("selectedOutput") if isinstance(decision,dict) else None
    for kind, version, entries in (("highlight",1,report["clips"]),("story",3,stories)):
        if selected in ("highlight","story") and selected!=kind:
            continue
        if entries:
            candidates.extend(validate(dict(version=version,youtubeId=row["video"],clips=entries),row["duration"],1,180))

    def signature(candidate):
        if "segments" in candidate:
            return tuple((s["startSeconds"],s["endSeconds"],s.get("playbackSpeed",1)) for s in candidate["segments"])
        return ((candidate["startSeconds"],candidate["endSeconds"],1),)

    old = {signature(json.loads(entry["candidate"])) for entry in db.execute(
        "SELECT candidate FROM clips WHERE project=?",(project,))}
    template = json.loads(row["config"])["caption"]
    for candidate in candidates:
        key = signature(candidate)
        if key in old:
            continue
        old.add(key)
        if "segments" in candidate:
            edit = dict(title=candidate["title"],output=candidate.get("output",{}),segments=[
                dict(segment,captionAppearance={"template":template,**segment.get("captionAppearance",{})})
                for segment in candidate["segments"]])
            edit["mapping"] = story_mapping(edit,row["duration"],row["video"]).describe()
        else:
            edit = {field:candidate[field] for field in ("title","startSeconds","endSeconds")}
            edit["captionAppearance"] = {"template":template}
            recommendation = candidate.get("editingRecommendation")
            if isinstance(recommendation,dict) and recommendation.get("layout") in ("full-frame","fit","center","track","split"):
                edit["framing"] = {"mode":recommendation["layout"]}
        db.execute("INSERT INTO clips VALUES(?,?,?,?,'pending',1,NULL)",
                   (uuid4().hex,project,json.dumps(candidate),json.dumps(edit)))
