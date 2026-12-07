import json
import os
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

from engine.timeline import story_mapping, validate
from engine.editorial_quality import assess, evidence_windows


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
        CREATE TABLE IF NOT EXISTS analysis_sources (
          video TEXT PRIMARY KEY, title TEXT NOT NULL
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


def speech_model(language):
    """The local speech model Studio may use for this language, or None.

    CLIPR_STUDIO_WHISPER_MODEL names one for every language. Without it, the installed Whisper Small is used for
    English only: it was measured at 6.5% word error on English and writes no usable Malayalam (CAP-012).
    """
    configured = os.getenv("CLIPR_STUDIO_WHISPER_MODEL")
    if configured:
        return configured if Path(configured).is_dir() else None
    default = root().parent/"models"/"faster-whisper-small"
    return str(default) if language.split("-")[0].lower()=="en" and (default/"model.bin").is_file() else None


def caption_source(row):
    """Where an export of this project gets its captions when the clip has none of its own, in words a user can act on."""
    language = json.loads(row["config"])["language"]
    if row["subtitles"]:
        return dict(source="subtitle-file",note="")
    if speech_model(language):
        return dict(source="local-speech",note="Captions will be recognised from the clip's sound on this computer.")
    return dict(source="none",note="No subtitle file is attached and no local speech model is available for this language, "
                                   "so the export will have no captions unless you add them in the editor. Attach subtitles under Source assets.")


def event(db, job, stage, detail=""):
    db.execute("INSERT INTO events(job,stage,at,detail) VALUES(?,?,?,?)",(job,stage,time.time(),detail))


def source_title(db, video, verified_title=""):
    """Freeze the first source title seen before analysis, including an unknown title."""
    db.execute("INSERT OR IGNORE INTO analysis_sources VALUES(?,?)",(video,verified_title))
    return db.execute("SELECT title FROM analysis_sources WHERE video=?",(video,)).fetchone()[0]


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

    old = {}
    for entry in db.execute("SELECT id,candidate FROM clips WHERE project=?",(project,)):
        item = json.loads(entry["candidate"])
        old[signature(item)] = (entry["id"],item)
    template = json.loads(row["config"])["caption"]
    # New clips of a project set to normalised audio start with the engine's loudness normalisation on. The editor's
    # Audio control turns it off per clip. A project saved before the setting has no value: its clips keep the source level.
    normalised = json.loads(row["config"]).get("audio")=="normalised"
    profile = report.get("contentIntelligence",{})
    category = profile.get("primaryCategory") if isinstance(profile,dict) else None
    records = report.get("editorialEvidence",[])
    evidence = evidence_windows(records,row["video"],row["duration"]) if isinstance(records,list) else []
    for candidate in candidates:
        candidate = dict(candidate,editorialCompleteness=assess(candidate,candidate.get("category",category),evidence))
        key = signature(candidate)
        if key in old:
            identifier, earlier = old[key]
            review = candidate["editorialCompleteness"]
            if review.get("evidence"):
                earlier["editorialCompleteness"] = review
                db.execute("UPDATE clips SET candidate=? WHERE id=?",(json.dumps(earlier),identifier))
            continue
        identifier = uuid4().hex
        old[key] = (identifier,candidate)
        if "segments" in candidate:
            edit = dict(title=candidate["title"],output=candidate.get("output",{}),segments=[
                dict(segment,captionAppearance={"template":template,**segment.get("captionAppearance",{})},
                     **({"normaliseAudio":True} if normalised else {}))
                for segment in candidate["segments"]])
            edit["mapping"] = story_mapping(edit,row["duration"],row["video"]).describe()
        else:
            edit = {field:candidate[field] for field in ("title","startSeconds","endSeconds")}
            if candidate.get("transcriptGrounding") and "captions" in candidate:
                edit["captions"] = candidate["captions"]
            edit["captionAppearance"] = {"template":template}
            if normalised:
                edit["normaliseAudio"] = True
            recommendation = candidate.get("editingRecommendation")
            if isinstance(recommendation,dict) and recommendation.get("layout") in ("full-frame","fit","center","track","split"):
                # Saved analyses may still recommend padding. Automatic clips fill the surround instead.
                edit["framing"] = {"mode":"fit" if recommendation["layout"]=="full-frame" else recommendation["layout"]}
        db.execute("INSERT INTO clips VALUES(?,?,?,?,'pending',1,NULL)",
                   (identifier,project,json.dumps(candidate),json.dumps(edit)))
