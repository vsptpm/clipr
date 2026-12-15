"""Private, loopback Clipr API. The application worker owns media processing."""
import json
import os
import sqlite3
import stat
import time
from functools import lru_cache
from pathlib import Path
from typing import Literal
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request, UploadFile, File, Form
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from pydantic import BaseModel, Field, StrictBool, field_validator
from starlette.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from engine.captions import Track, language_tag, parse, project as project_captions, trim_cue
from engine.caption_fidelity import inspect as caption_fidelity
from engine.caption_placement import plan as place_captions
from engine.editorial_quality import assess, description_grounding, evidence_windows, refine
from engine.content import CATEGORIES
from engine.director import PACING
from engine import duration as durations, highlights, narrative
from engine import language as languages
from engine.story import source_annotations
from engine.transcript import caption_track
from engine.media import INPUT, probe, run
from engine.routing import Router, load_settings
from engine.timeline import migrate_highlight, story_mapping, validate
from engine.youtube import video_id
from . import layout_batch, local_files
from .external_processing import LOCAL_ONLY_REASON, LOCAL_ONLY_VIDEO
from .store import REJECTION_REASONS, caption_baseline, caption_layout, caption_screens_for, caption_source, database, job_progress, root, enqueue, transition, record_candidates, selection_summary, source_title, speech_backend

load_settings()
from engine import runtime                    # INF-020: refuse other environments' storage, record the code identity
runtime.begin("api")
app = FastAPI(title="Clipr Studio")
from . import publishing                      # Publishing Package routes (PUB-001…PUB-006)
app.include_router(publishing.router)
app.add_middleware(TrustedHostMiddleware,allowed_hosts=["localhost","127.0.0.1","testserver"])
# The browser uploads media straight to this API because the Next.js proxy truncates bodies above 10 MB.
app.add_middleware(CORSMiddleware,allow_methods=["POST"],allow_origin_regex=os.getenv(
    "CLIPR_STUDIO_ORIGIN_REGEX",r"http://(127\.0\.0\.1|localhost):3011"))


@app.middleware("http")
async def local_mutations(request: Request, call_next):
    from urllib.parse import urlsplit
    origin = request.headers.get("origin")
    if request.method not in ("GET","HEAD","OPTIONS") and origin:
        site = urlsplit(origin)
        if site.scheme not in ("http","https") or site.hostname not in ("127.0.0.1","localhost"):
            return JSONResponse({"detail":"Local Studio origin required"},403)
    # Two GETs have side effects: the language lookup contacts YouTube and a System refresh walks the store. A page on
    # another site could trigger them with an <img> or fetch; browsers label such requests cross-site (final review).
    if (request.method=="GET" and (request.url.path in ("/api/youtube/language","/api/system")
            or request.url.path.startswith("/api/discover/"))
            and request.headers.get("sec-fetch-site")=="cross-site"):
        return JSONResponse({"detail":"Local Studio origin required"},403)
    return await call_next(request)


class Config(BaseModel):
    count: int = Field(5,ge=1,le=10)
    minimum: int = Field(15,ge=1,le=180)
    maximum: int = Field(60,ge=1,le=180)
    mode: Literal["auto","transcript","low","hybrid","visual-first","audio-visual"] = "auto"
    content_category: str | None = None
    output_mode: Literal["auto","highlight","story"] = "auto"
    pacing: str = "auto"
    target_duration: float | None = Field(None,gt=0,le=180)
    language: str = Field("en",max_length=16)
    # The owner's spoken-language choice (LNG-001). `language` above stays the concrete tag every route receives:
    # the chosen language, Malayalam for Mixed, or `und` while Auto has no confident evidence.
    language_choice: Literal["auto","en","ml","hi","mixed"] | None = None
    caption: Literal["minimal","karaoke","bold","dynamic"] = "karaoke"
    # Export loudness for clips this project creates. Projects saved before this setting have no value and keep the
    # source level, as they always did (AUD-003).
    audio: Literal["normalised","original"] = "normalised"
    instructions: str = Field("",max_length=2000)
    story_budget: Literal[60,90] = 60

    @field_validator("content_category")
    @classmethod
    def validate_content_category(cls, value):
        if value is not None and value not in CATEGORIES:
            raise ValueError("Unsupported content category")
        return value

    @field_validator("pacing")
    @classmethod
    def validate_pacing(cls, value):
        if value not in PACING:
            raise ValueError("Unsupported pacing")
        return value


class ProjectInput(BaseModel):
    url: str = Field("",max_length=400)
    title: str = Field("",max_length=150)
    duration: float = Field(gt=0,le=durations.LONG_SECONDS)
    config: Config = Field(default_factory=Config)


class Edit(BaseModel):
    decision: Literal["approved","rejected","pending"]
    revision: int
    timeline: dict


class Consent(BaseModel):
    consent: Literal[True]


class TranscriptRequest(Consent):
    localOnly: StrictBool = False
    externalProcessing: StrictBool = False
    # Who chooses the highlights (EDT-014): Gemini (needs permission to send the transcript), the experimental local
    # model on this computer, or the no-model rule. Local choices send nothing anywhere. "smart" is smart offline (EVD-035,
    # EDT-033, opt-in): both no-model selectors fused with boundary refinement and the context and ending gates.
    selector: Literal["gemini","local","deterministic","editorial","smart"] = "gemini"
    # Sprint 13 hybrid route: build complete clips locally from the chosen nominations (off unless asked for).
    buildClips: StrictBool = False


# Smart offline judges endings and context with language rules: Malayalam sentence forms (engine.editorial_refine) and
# English punctuation and pauses (engine.editorial_english, EDT-034). Other languages have no rules, so they are refused.
# The UI reads this list from the project detail (UIX-040), so offering another language is a change here only.
SMART_LANGUAGES = ("ml","mixed","en")
SMART_LANGUAGE_REASON = ("Smart offline reads Malayalam and English sentence endings only for now, so it is offered for "
                         "Malayalam, English and mixed Malayalam-English projects.")


def smart_language_ok(language):
    return languages.base(language) in SMART_LANGUAGES


def smart_language_reason(language):
    """Why smart offline is refused, naming the project's applied language and where to change it (UIX-040)."""
    name = languages.NAMES.get(languages.base(language)) or str(language or "not set")
    return (f"This project's spoken language is set to {name}. {SMART_LANGUAGE_REASON} If the speech is in one of "
            "those, change it under Source assets › Change language. Otherwise use Highlights without AI (offline).")


def local_language_refusal(config):
    from engine import local_selector
    return local_selector.language_refusal(config.get("language"))


def face_detector_status():
    """Whether Automatic crop and Follow one face can find faces here (RFM-017): the optional OpenCV package and the
    local YuNet model file. Reads files only; nothing is loaded or downloaded."""
    from importlib.util import find_spec
    model = Path(os.getenv("CLIPR_FACE_MODEL") or "models/face_detection_yunet_2026may.onnx")
    if not model.is_file():
        return dict(ready=False,detail="Face model not found (CLIPR_FACE_MODEL)")
    if find_spec("cv2") is None:
        return dict(ready=False,detail="OpenCV is not installed")
    return dict(ready=True,detail="Ready")


def local_selector_status():
    """Whether the experimental local selector can run: configured, runtime present and the model on disk. Reads files only."""
    from engine import local_selector
    rules = local_selector.settings()
    if not rules["model"]:
        return dict(configured=False,ready=False,detail="Not configured (CLIPR_LOCAL_SELECTOR_MODEL)")
    if not Path(rules["binary"]).is_file():
        return dict(configured=True,ready=False,model=rules["model"],detail="The local runtime is not installed")
    if rules["model"] in local_selector.EVALUATION_ONLY:
        return dict(configured=True,ready=False,model=rules["model"],detail="This model is approved for evaluation only, not as Studio's selector")
    try:
        local_selector.verify(rules["models"],rules["model"])
    except ValueError as exc:
        return dict(configured=True,ready=False,model=rules["model"],detail=str(exc))
    return dict(configured=True,ready=True,model=rules["model"],detail="Experimental local model on this computer")


class RetryInput(BaseModel):
    # For a transcript-highlights job: what to do with parts that failed. "retry" tries them again, once; "skip"
    # lets the transcript go on without chunks that could not be recognised. Finished parts are always kept.
    failedParts: Literal["retry","skip"] | None = None


class DownloadRequest(BaseModel):
    rights: StrictBool
    height: Literal[480,720,1080] = 720
    # SRC-007: download again and put the new file in place of the attached source once it is validated.
    replace: StrictBool = False
    # SRC-006: throw away a partial transfer kept from an earlier run instead of continuing it.
    fresh: StrictBool = False


def download_state(key):
    """A partial download kept for this project (SRC-006): {height, bytes, totalBytes}, or None."""
    from engine.download import staged_record
    from .store import download_staging
    kept = staged_record(download_staging(key))
    return dict(height=kept["height"],bytes=kept["bytes"],totalBytes=kept.get("totalBytes")) if kept else None


def download_payload(row, height, rights, replace=False, fresh=False):
    from engine.download import identifier
    if rights is not True:
        raise HTTPException(403,"Confirm permission to download and edit this source")
    try:
        identifier("https://www.youtube.com/watch?v="+row["video"])
        durations.project(row["duration"],json.loads(row["config"])["language"])
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from exc
    if row["source"] and not replace:
        raise HTTPException(409,"A source is already attached; the downloader will not replace it")
    payload = dict(video=row["video"],duration=row["duration"],language=json.loads(row["config"])["language"],
                   height=height,rights=True)
    if row["source"]:
        payload["replaces"] = row["source"]
    if fresh:
        payload["fresh"] = True
    return payload


def refuse_in_local_files_mode():
    """DSC-012: no YouTube access outside the official API while CLIPR_LOCAL_FILES_ONLY=1."""
    if local_files.enabled():
        raise HTTPException(403,local_files.REASON)


@app.post("/api/projects/{key}/download",status_code=202)
def download_source(key: str, body: DownloadRequest):
    refuse_in_local_files_mode()
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        payload = download_payload(required(db,"projects",key),body.height,body.rights,body.replace,body.fresh)
        if payload.get("replaces") and db.execute(
                "SELECT 1 FROM jobs WHERE project=? AND state IN ('queued','running','cancelling')",(key,)).fetchone():
            raise HTTPException(409,"Wait for this project's running work to finish before replacing its source")
        try:
            return {"job":enqueue(db,key,"source-download",payload)}
        except sqlite3.IntegrityError as exc:
            raise HTTPException(409,"A source download is already active") from exc


@app.delete("/api/projects/{key}/download")
def discard_download(key: str):
    """Throw away the partial download kept for Resume (SRC-006). Refused while a download is active."""
    from engine.download import clear_staging, staged_bytes
    from .store import download_staging
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        required(db,"projects",key)
        if db.execute("SELECT 1 FROM jobs WHERE project=? AND kind='source-download' AND state IN ('queued','running','cancelling')",
                      (key,)).fetchone():
            raise HTTPException(409,"Pause the download before discarding it")
        folder = download_staging(key)
        freed = staged_bytes(folder)
        clear_staging(folder)
    return {"discarded":True,"freedBytes":freed}


def public_metadata(identifier):
    """Title and channel from YouTube's public oEmbed endpoint. No media is transferred."""
    from urllib.error import HTTPError
    from urllib.parse import urlencode
    from urllib.request import Request as Fetch, urlopen
    query = urlencode({"url":f"https://www.youtube.com/watch?v={identifier}","format":"json"})
    try:
        with urlopen(Fetch("https://www.youtube.com/oembed?"+query,headers={"User-Agent":"Clipr-Studio"}),timeout=8) as response:
            data = json.loads(response.read(200_000))
    except HTTPError as exc:
        exc.close()
        raise HTTPException(404,"YouTube reports this video as unavailable, private or not embeddable") from exc
    except (OSError,ValueError) as exc:
        raise HTTPException(502,"YouTube metadata could not be reached. Enter the title manually.") from exc
    text = lambda key: data[key][:300] if isinstance(data.get(key),str) else ""
    return dict(videoId=identifier,title=text("title"),author=text("author_name"),authorUrl=text("author_url"))


@app.get("/api/youtube/metadata")
def youtube_metadata(url: str):
    refuse_in_local_files_mode()
    try:
        identifier = video_id(url)
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from exc
    metadata = public_metadata(identifier)
    with database() as db:
        if metadata.get("title"):
            source_title(db,identifier,metadata["title"])
        metadata["languageSuggestion"] = language_suggestion(known_language_evidence(db,identifier))
    return metadata


# UIX-042: an early language suggestion for a video never downloaded here. yt-dlp reads YouTube's watch page and
# player data for this (a measured probe made about six HTTP requests and resolved the format list even with
# `process=False`); no media is downloaded and nothing is sent to Gemini. Limits: one lookup at a time across Studio,
# about 15 s of wall-clock time per lookup, confident answers kept on disk, empty or weak answers kept for 6 hours,
# failures remembered in memory (bounded) so the same video is not asked again in this run.
import hashlib as _hashlib
import threading as _threading
from collections import OrderedDict as _OrderedDict
LOOKUP_DEADLINE_SECONDS = 15
LOOKUP_WEAK_TTL_SECONDS = 6*3600
LOOKUP_FAILED_LIMIT = 256
_lookup_lock = _threading.Lock()
_lookup_slot = _threading.BoundedSemaphore(1)
_lookups_running: set = set()
_lookups_failed: "_OrderedDict[str,float]" = _OrderedDict()


def lookup_language_metadata(identifier):
    """The language facts in YouTube's metadata for one video (yt-dlp, `download=False`; no media is fetched)."""
    os.environ["YTDLP_NO_PLUGINS"] = "1"
    from yt_dlp import YoutubeDL
    options = dict(quiet=True,no_warnings=True,noplaylist=True,skip_download=True,socket_timeout=10,retries=1,
                   extractor_retries=0,js_runtimes={"node":{}},remote_components=set(),plugin_dirs=[],cachedir=False,usenetrc=False)
    with YoutubeDL(options) as downloader:
        info = downloader.extract_info(f"https://www.youtube.com/watch?v={identifier}",download=False,process=False)
    if not isinstance(info,dict) or info.get("id") not in (None,identifier):
        return None
    return languages.metadata_evidence(info)


def _lookup_file(identifier):
    # Video IDs differ only by case ("aB" and "Ab" are two videos); a hash keeps them apart on case-insensitive disks.
    return root()/"language-lookups"/(_hashlib.sha256(identifier.encode()).hexdigest()[:40]+".json")


def _cached_evidence(identifier):
    """(found, evidence) from the disk cache. A file for another ID, a broken file or an expired weak answer is a miss."""
    saved = _lookup_file(identifier)
    try:
        data = json.loads(saved.read_text(encoding="utf-8"))
    except (OSError,ValueError):
        return False, None
    if not isinstance(data,dict) or data.get("videoId")!=identifier or not isinstance(data.get("at"),(int,float)):
        return False, None
    evidence = data.get("evidence") if isinstance(data.get("evidence"),dict) else None
    if language_suggestion(evidence) is None and time.time()-data["at"]>LOOKUP_WEAK_TTL_SECONDS:
        return False, None
    return True, evidence


def _remember_failure(identifier):
    with _lookup_lock:
        _lookups_failed[identifier] = time.time()
        _lookups_failed.move_to_end(identifier)
        while len(_lookups_failed)>LOOKUP_FAILED_LIMIT:
            _lookups_failed.popitem(last=False)


def _run_lookup(identifier, done):
    """Worker thread: look up, cache, then free the slot. It may outlive an abandoned request; its answer is still kept."""
    try:
        evidence = lookup_language_metadata(identifier)
        saved = _lookup_file(identifier)
        saved.parent.mkdir(parents=True,exist_ok=True)
        staged = saved.with_suffix(".part")
        staged.write_text(json.dumps(dict(videoId=identifier,evidence=evidence,at=time.time())),encoding="utf-8")
        os.replace(staged,saved)
        done["evidence"] = evidence
    except Exception:               # unavailable, network or downloader error: no suggestion, no retry this run
        _remember_failure(identifier)
        done["failed"] = True
    finally:
        with _lookup_lock:
            _lookups_running.discard(identifier)
        _lookup_slot.release()


def looked_up_language_evidence(identifier, deadline=None):
    """Cached language evidence for a video, looking it up at most once. Returns (evidence, state).

    States: cached, looked-up, failed, pending (this video is being looked up by another request) and busy (another
    video is being looked up). Pending and busy return at once; nothing waits for another request."""
    found, evidence = _cached_evidence(identifier)
    if found:
        return evidence, "cached"
    with _lookup_lock:
        if identifier in _lookups_failed:
            return None, "failed"
        if identifier in _lookups_running:
            return None, "pending"
        if not _lookup_slot.acquire(blocking=False):
            return None, "busy"
        _lookups_running.add(identifier)
    done: dict = {}
    worker = _threading.Thread(target=_run_lookup,args=(identifier,done),daemon=True,name="language-lookup")
    worker.start()
    worker.join(LOOKUP_DEADLINE_SECONDS if deadline is None else deadline)
    if worker.is_alive():
        _remember_failure(identifier)   # abandoned: the request answers now; a late answer still lands in the cache
        return None, "timed-out"
    if done.get("failed"):
        return None, "failed"
    return done.get("evidence"), "looked-up"


@app.get("/api/youtube/language")
def youtube_language(url: str):
    """An early spoken-language suggestion for a new URL (UIX-042). Only a suggestion: nothing is applied."""
    refuse_in_local_files_mode()
    try:
        identifier = video_id(url)
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from exc
    with database() as db:
        evidence = known_language_evidence(db,identifier)
    if evidence:
        return dict(videoId=identifier,languageSuggestion=language_suggestion(evidence),lookup="saved")
    if os.getenv("CLIPR_LANGUAGE_LOOKUP","1")=="0":
        return dict(videoId=identifier,languageSuggestion=None,lookup="disabled")
    evidence, state = looked_up_language_evidence(identifier)
    suggestion = language_suggestion(evidence)
    if suggestion:
        suggestion["source"] = "YouTube metadata for this video (looked up once, no media downloaded)"
    return dict(videoId=identifier,languageSuggestion=suggestion,lookup=state)


def known_language_evidence(db, identifier):
    """YouTube's language metadata for this video saved by an earlier download in any project (UIX-038).

    The creation preflight reads only YouTube's oEmbed answer, which carries no language. This reads the local
    database and makes no request; a video never downloaded here has no evidence on file. Never the title."""
    for saved in db.execute("SELECT asset_metadata.metadata FROM asset_metadata JOIN projects ON projects.id=asset_metadata.project "
                            "WHERE projects.video=? ORDER BY asset_metadata.rowid DESC",(identifier,)):
        try:
            evidence = json.loads(saved["metadata"]).get("languageEvidence")
        except (ValueError,AttributeError):
            continue
        if isinstance(evidence,dict) and evidence.get("source")=="youtube-metadata":
            return evidence
    return None


def language_suggestion(evidence):
    """A spoken language to propose at creation: only when the metadata is confident and Studio supports it."""
    if not evidence:
        return None
    found = languages.resolve("auto",[evidence])
    if found["status"]!="confident" or found["detected"] not in languages.SUPPORTED:
        return None
    return dict(language=found["detected"],name=languages.NAMES[found["detected"]],reasons=found["reasons"],
                source="YouTube metadata saved by an earlier download of this video")


@app.get("/api/system")
def system(refresh: bool = False):
    """Read-only health, storage and queue summary for Settings. Never deletes or writes; storage is cached for 60 s."""
    from .system_status import summary
    return summary(local_selector_status(),force=refresh)


@app.get("/api/status")
def status():
    import shutil
    import time
    from .__main__ import gemini_status
    ready, detail = gemini_status()
    store = root()
    used = 0
    for path in store.rglob("*"):
        try:
            info = path.stat()
        except FileNotFoundError:
            continue  # The worker and SQLite can remove temporary files during the scan.
        if stat.S_ISREG(info.st_mode):
            used += info.st_size
    heartbeat = store/"worker.heartbeat"
    seen = heartbeat.stat().st_mtime if heartbeat.is_file() else 0
    from engine.provider_health import snapshot
    provider = snapshot()
    gemini = dict(provider,credentialsConfigured=ready)
    if not ready:
        gemini.update(ready=False,state="configuration-error",detail=detail)
    # Saved-answer regression fixtures require no provider; real transcript routing has its own
    # capability-qualified candidates and cooldowns, independent of native video routing.
    gemini["transcriptReady"] = bool(os.getenv("CLIPR_STUDIO_HIGHLIGHT_ANSWERS")) or ready and snapshot("highlights")["ready"]
    return dict(gemini=gemini,localSelector=local_selector_status(),faceDetector=face_detector_status(),
                worker=dict(active=time.time()-seen<15),
                limits=durations.studio_policy(),
                storage=dict(path=str(store),usedBytes=used,freeBytes=shutil.disk_usage(store).free))


def required(db, table, identifier):
    # Table names are only supplied by fixed API routes.
    value = db.execute(f"SELECT * FROM {table} WHERE id=?",(identifier,)).fetchone()
    if value is None:
        raise HTTPException(404,"Record not found")
    return value


def language_evidence(db, row):
    """Spoken-language evidence on file for this project: download metadata and local speech detection. Never the title."""
    evidence = []
    if row["source"]:
        saved = db.execute("SELECT metadata FROM asset_metadata WHERE project=? AND name=?",(row["id"],row["source"])).fetchone()
        if saved:
            evidence.append(json.loads(saved["metadata"]).get("languageEvidence"))
    for job in db.execute("SELECT id,payload FROM jobs WHERE project=? AND kind='transcript-highlights' AND state='completed' "
                          "ORDER BY created DESC LIMIT 5",(row["id"],)):
        payload = json.loads(job["payload"])
        file = root()/"jobs"/job["id"]/"transcript.json"
        if payload.get("source")==row["source"] and row["source"] and file.is_file():
            try:
                found = languages.speech_evidence(json.loads(file.read_text(encoding="utf-8")))
            except ValueError:
                found = None
            if found:
                evidence.append(found)
                break
    return [item for item in evidence if item]


def language_state(db, row):
    config = json.loads(row["config"])
    choice = languages.legacy_choice(config)
    resolved = languages.resolve(choice,language_evidence(db,row))
    resolved["applied"] = config["language"]
    resolved["legacy"] = "language_choice" not in config
    resolved["names"] = {key:languages.NAMES[key] for key in (*languages.CHOICES,"und")}
    backend = speech_backend(config)
    resolved["recognition"] = {key:backend.get(key) for key in ("backend","experimental","available","reason")}
    offered = smart_language_ok(config["language"])
    resolved["smartOffline"] = dict(languages=list(SMART_LANGUAGES),offered=offered,
                                    reason=None if offered else smart_language_reason(config["language"]))
    return resolved


def configured_language(config, evidence=()):
    """Fill `language` from `language_choice`. Projects saved without a choice keep their tag exactly as before."""
    choice = config.get("language_choice")
    if choice is None:
        return {name:value for name,value in config.items() if name!="language_choice"}
    return dict(config,language=languages.resolve(choice,evidence)["selected"])


def require_language(config, action):
    if languages.base(config.get("language"))==languages.UNDETERMINED:
        raise HTTPException(409,f"Choose the spoken language before {action}. Auto could not establish it from the "
                                "evidence on file; the video title is not used.")


def youtube_url(video):
    return "https://www.youtube.com/watch?v="+video


def original_url(db, row):
    """UIX-057: the original YouTube address of a project and where it comes from. A YouTube project's is built from its
    video ID; a project made from a local file has one only when the owner added it (project_links)."""
    video = row["video"] or ""
    if not video:
        return None, None                  # a project without any video reference has no address
    if not video.startswith("local-"):
        return youtube_url(video), "source"
    found = db.execute("SELECT url FROM project_links WHERE project=?",(row["id"],)).fetchone()
    return (found["url"], "owner") if found else (None, None)


def summary(db,row):
    value = {k:row[k] for k in ("id","title","video","duration","created")}
    value["originalUrl"], value["originalUrlFrom"] = original_url(db,row)
    value["config"] = json.loads(row["config"])
    value["hasSource"] = bool(row["source"])
    value["hasSubtitles"] = bool(row["subtitles"])
    value["clipCount"] = db.execute("SELECT count(*) FROM clips WHERE project=?",(row["id"],)).fetchone()[0]
    # UIX-053: an export that failed or was cancelled says nothing about the project's source or analysis, so it never
    # sets the project status; it is reported apart (exportIssue) and on the clip. A queued or running export still
    # shows, as activity. Earlier exports and the clips are untouched by a later failure.
    latest = db.execute("SELECT state,stage,kind,json_extract(payload,'$.localOnly') AS localOnly,"
                        "json_extract(payload,'$.selector') AS selector FROM jobs WHERE project=? "
                        "AND NOT (kind='render' AND state IN ('failed','cancelled')) AND kind!='publishing-metadata' "
                        "ORDER BY created DESC LIMIT 1",
                        (row["id"],)).fetchone()
    value["status"] = dict(state=latest["state"],stage=latest["stage"]) if latest else None
    areas = {"source":("source-download",),"analysis":("analysis","transcript-highlights"),"export":("render",)}
    value["statusByArea"] = {}
    for area,kinds in areas.items():
        found = db.execute(f"SELECT state,stage FROM jobs WHERE project=? AND kind IN ({','.join('?'*len(kinds))}) "
                           "ORDER BY created DESC LIMIT 1",(row["id"],*kinds)).fetchone()
        value["statusByArea"][area] = dict(found) if found else None
    last_export = value["statusByArea"]["export"]
    value["exportIssue"] = None
    if last_export and last_export["state"] in ("failed","cancelled"):
        value["exportIssue"] = dict(state=last_export["state"],message=("The last export failed." if last_export["state"]=="failed"
            else "The last export was cancelled.")+" Clips and earlier exports are unaffected.")
    value["providerIssue"] = None
    # A failed optional Gemini run does not undo the project's clips. With clips on file the project keeps the
    # state of its latest completed job and the provider failure is reported apart. Without clips it stays Failed.
    provider = latest is not None and latest["state"]=="failed" and (latest["kind"]=="analysis" or
        latest["kind"]=="transcript-highlights" and not latest["localOnly"] and (latest["selector"] or "gemini") not in ("local","deterministic","editorial","smart"))
    if provider and value["clipCount"]:
        done = db.execute("SELECT state,stage FROM jobs WHERE project=? AND state='completed' ORDER BY created DESC LIMIT 1",
                          (row["id"],)).fetchone()
        if done:
            value["status"] = dict(done)
            value["providerIssue"] = dict(kind=latest["kind"],message="Gemini analysis unavailable. Existing clips are unaffected.")
    # Dashboard facts (UIX-019): counts by review state, never a score, and the time of the last recorded change.
    # "To review" counts what the clip list shows under Needs review: undecided clips the checker doubted. A clip that
    # was approved or rejected is decided, whatever the checker said (UIX-035).
    counts = db.execute("""SELECT
        sum(json_extract(candidate,'$.editorialStatus')='review' AND coalesce(decision,'pending') NOT IN ('approved','rejected')) AS review,
        sum(decision='approved') AS approved, sum(media IS NOT NULL) AS exported,
        sum(coalesce(decision,'pending') NOT IN ('approved','rejected')) AS undecided, sum(decision='rejected') AS rejected
        FROM clips WHERE project=?""",
        (row["id"],)).fetchone()
    # "undecided" is every clip still waiting for a decision, recommended or not (Sprint 26 dashboard, UIX-051).
    value["clipCounts"] = {k:int(counts[k] or 0) for k in ("review","approved","exported","undecided","rejected")}
    changed = db.execute("SELECT max(events.at) FROM events JOIN jobs ON jobs.id=events.job WHERE jobs.project=?",
                         (row["id"],)).fetchone()[0]
    value["updated"] = max(changed or 0,row["created"])
    value["activeJob"] = db.execute("SELECT kind FROM jobs WHERE project=? AND state IN ('queued','running','cancelling') "
                                    "ORDER BY created DESC LIMIT 1",(row["id"],)).fetchone() is not None
    return value


@lru_cache(maxsize=4)
def caption_reference(path, language):
    # Uploaded reference filenames are immutable. A replacement receives a new filename.
    try:
        return Track("provided-caption-track",language,False,parse(path.read_text(encoding="utf-8-sig")))
    except (OSError,ValueError):
        return None


def reference_for(project):
    if not project["subtitles"]:
        return None
    return caption_reference(root()/"assets"/project["id"]/project["subtitles"],
                             json.loads(project["config"])["language"])


@app.get("/api/projects")
def projects():
    with database() as db:
        return [summary(db,row) for row in db.execute("SELECT * FROM projects ORDER BY created DESC LIMIT 50")]


@app.post("/api/projects",status_code=201)
def create(body: ProjectInput):
    import time
    key = uuid4().hex
    if body.url.strip():
        refuse_in_local_files_mode()
    try:
        identifier = video_id(body.url) if body.url.strip() else "local-"+key
        config = configured_language(body.config.model_dump())
        language_tag(config["language"])
        durations.project(body.duration,config["language"])
        if body.config.minimum>body.config.maximum:
            raise ValueError("Minimum length exceeds maximum")
        if body.config.target_duration is not None and not body.config.minimum<=body.config.target_duration<=body.config.maximum:
            raise ValueError("Preferred duration must be within the clip duration bounds")
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from exc
    with database() as db:
        db.execute("INSERT INTO projects VALUES(?,?,?,?,?,NULL,NULL,?)",
                   (key,body.title.strip() or ("Local podcast" if identifier.startswith("local-") else "YouTube project"),
                    identifier,body.duration,json.dumps(config),time.time()))
        return summary(db,required(db,"projects",key))


class LanguageInput(BaseModel):
    choice: Literal["auto","en","ml","hi","mixed"]


@app.put("/api/projects/{key}/language")
def change_language(key: str, body: LanguageInput):
    """Correct the spoken language without downloading the source again.

    Transcripts, YouTube caption lookups and analysis results are keyed by language, so results made under the old
    language are no longer used: they are kept on disk, not deleted, and a new transcript or analysis is needed.
    Clips and the owner's caption edits are kept. Exports made under the old language are marked for re-export.
    """
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        row = required(db,"projects",key)
        if db.execute("SELECT 1 FROM jobs WHERE project=? AND state IN ('queued','running','cancelling')",(key,)).fetchone():
            raise HTTPException(409,"Wait for this project's active jobs to finish, or cancel them, before changing the language")
        config = json.loads(row["config"])
        updated = configured_language(dict(config,language_choice=body.choice),language_evidence(db,row))
        try:
            language_tag(updated["language"])
            durations.project(row["duration"],updated["language"])
        except ValueError as exc:
            raise HTTPException(422,str(exc)) from exc
        changed = updated["language"]!=config["language"]
        db.execute("UPDATE projects SET config=? WHERE id=?",(json.dumps(updated),key))
        state = language_state(db,required(db,"projects",key))
    return dict(language=state,changed=changed,
                invalidated=["transcript","analysis cache","exported captions"] if changed else [])


@app.get("/api/projects/{key}")
def project(key: str):
    with database() as db:
        row = required(db,"projects",key)
        info = summary(db,row)
        source_metadata = db.execute("SELECT metadata FROM asset_metadata WHERE project=? AND name=?",
                                     (key,row["source"])).fetchone()
        info["sourceMetadata"] = json.loads(source_metadata["metadata"]) if source_metadata else None
        info["captions"] = caption_source(row)
        info["language"] = language_state(db,row)
        info["selectionSummary"] = None
        latest = db.execute("SELECT id,payload FROM jobs WHERE project=? AND kind='analysis' AND state='completed' "
                            "ORDER BY created DESC LIMIT 1",(key,)).fetchone()
        if latest:
            reports = sorted((root()/"jobs"/latest["id"]).glob("analysis-*.json"),key=lambda path: path.stat().st_mtime)
            if reports:
                try:
                    info["selectionSummary"] = selection_summary(json.loads(reports[-1].read_text(encoding="utf-8")),
                                                                 int(json.loads(latest["payload"])["config"].get("count",5)))
                except (ValueError,KeyError):
                    pass
        info["clips"] = []
        reference = reference_for(row)
        feedback = {item["clip"]:dict(reasons=json.loads(item["reasons"]),note=item["note"] or "",at=item["at"]) for item in db.execute(
            "SELECT clip_feedback.* FROM clip_feedback JOIN clips ON clips.id=clip_feedback.clip WHERE clips.project=?",(key,))}
        template = info["config"].get("caption","karaoke")
        for clip in db.execute("SELECT * FROM clips WHERE project=? ORDER BY rowid",(key,)):
            cues = []
            segment_cues = {}
            if clip["media"]:
                rendered = (root()/"jobs"/clip["media"]).with_name("timeline.json")
                if rendered.is_file():
                    timeline = json.loads(rendered.read_text(encoding="utf-8"))["clips"][0]
                    cues = timeline.get("captions",[])
                    segment_cues = {s["id"]:s["captions"] for s in timeline.get("segments",[]) if s.get("captions")}
            candidate, edit_plan = json.loads(clip["candidate"]), json.loads(clip["edit"])
            saved_review = candidate.get("editorialCompleteness",{})
            records = evidence_windows(saved_review.get("evidence",[]),row["video"],row["duration"])
            category = candidate.get("category") or saved_review.get("category") or info["config"].get("content_category")
            reviewed_edit = {**candidate,**edit_plan}
            quality = assess(reviewed_edit,category,records)
            refinement = refine(reviewed_edit,category,records,video_id=row["video"],duration=row["duration"],
                                minimum=info["config"]["minimum"],maximum=info["config"]["maximum"]) if records else None
            exported_language = None
            if clip["media"]:
                job = db.execute("SELECT payload FROM jobs WHERE id=?",(clip["media"].split("/")[0],)).fetchone()
                exported_language = (json.loads(job["payload"]).get("config") or {}).get("language") if job else None
            info["clips"].append(dict(id=clip["id"],candidate=candidate,timeline=edit_plan,
                                      exportLanguage=exported_language,
                                      descriptionGrounding=description_grounding(candidate)
                                      if candidate.get("generationOrigin")!="manual" else None,
                                      exportLanguageStale=bool(exported_language and exported_language!=info["config"]["language"]),
                                      exportLayoutStale=layout_batch.outdated(db,clip),
                                      exportEngine=export_engine(db,clip),
                                      decision=clip["decision"],revision=clip["revision"],hasMedia=bool(clip["media"]),
                                      # Changes with every export so browsers never replay an earlier render.
                                      mediaVersion=clip["media"].split("/")[0] if clip["media"] else None,
                                      generatedCaptions=cues,generatedSegmentCaptions=segment_cues,
                                      editorialCompleteness=quality,editorialRefinement=refinement,
                                      captionFidelity=caption_fidelity(edit_plan,reference),
                                      captionLayout=caption_layout(edit_plan,candidate,template),
                                      feedback=feedback.get(clip["id"])))
        info["jobs"] = [dict(j) for j in db.execute(
            """SELECT jobs.id,kind,state,stage,detail,attempt,due AS retryAt,
                      json_extract(payload,'$.localOnly') AS localOnly,json_extract(payload,'$.selector') AS selector,
                      json_extract(payload,'$.height') AS height,json_extract(payload,'$.replaces') IS NOT NULL AS replaces FROM jobs
               LEFT JOIN job_schedule ON job_schedule.job=jobs.id
               WHERE project=? ORDER BY created DESC LIMIT 20""",(key,))]
        for job in info["jobs"]:
            job["progress"] = job_progress(db.execute("SELECT stage,at,detail FROM events WHERE job=? ORDER BY id",
                                                      (job["id"],)).fetchall(),job["state"])
        source_path = root()/"assets"/key/row["source"] if row["source"] else None
        info["sourceFile"] = dict(name=row["source"],bytes=source_path.stat().st_size) \
            if source_path and source_path.is_file() else None
        info["partialDownload"] = download_state(key)
        info["hasTranscript"] = transcript_file(db,row) is not None
        info["externalAnalysisAllowed"] = row["video"]!=LOCAL_ONLY_VIDEO
        return info


@app.delete("/api/projects/{key}")
def delete_project(key: str):
    """Remove one project with its uploads, job folders and exports from local storage."""
    import shutil
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        required(db,"projects",key)
        if db.execute("SELECT 1 FROM jobs WHERE project=? AND state IN ('queued','running','cancelling')",(key,)).fetchone():
            raise HTTPException(409,"Cancel this project's active jobs before deleting it")
        jobs = [row["id"] for row in db.execute("SELECT id FROM jobs WHERE project=?",(key,))]
        for job in jobs:
            for table in ("events","analysis_runs","job_schedule"):
                db.execute(f"DELETE FROM {table} WHERE job=?",(job,))
        db.execute("DELETE FROM clip_feedback WHERE clip IN (SELECT id FROM clips WHERE project=?)",(key,))
        db.execute("DELETE FROM export_outdated WHERE clip IN (SELECT id FROM clips WHERE project=?)",(key,))
        db.execute("DELETE FROM export_identity WHERE clip IN (SELECT id FROM clips WHERE project=?)",(key,))
        db.execute("DELETE FROM project_links WHERE project=?",(key,))
        publishing_folders = publishing.forget(db,key)
        for table in ("jobs","clips","asset_metadata","layout_plans"):
            db.execute(f"DELETE FROM {table} WHERE project=?",(key,))
        db.execute("DELETE FROM projects WHERE id=?",(key,))
    from .store import download_staging
    folders = [root()/"assets"/key,download_staging(key),*(root()/"jobs"/job for job in jobs),*publishing_folders]
    freed = sum(path.stat().st_size for folder in folders if folder.is_dir() for path in folder.rglob("*") if path.is_file())
    for folder in folders:
        shutil.rmtree(folder,ignore_errors=True)
    return {"deleted":True,"freedBytes":freed}


def poster_response(target, headers=None):
    # Posters are small; reading them here turns a project deleted mid-request into a 404, not a 500 (TST-011).
    try:
        data = target.read_bytes()
    except OSError as exc:
        raise HTTPException(404,"Poster unavailable") from exc
    return Response(data,media_type="image/jpeg",headers=headers)


@app.get("/api/projects/{key}/poster")
def poster(key: str):
    with database() as db:
        row = required(db,"projects",key)
        if not row["source"]:
            raise HTTPException(404,"No local source poster")
        source = root()/"assets"/key/row["source"]
        offset = min(row["duration"]*0.05,60)
    target = source.with_suffix(".jpg")
    if not target.is_file():
        temporary = source.parent/(uuid4().hex+".jpg")
        try:
            run(["ffmpeg","-nostdin","-v","error","-ss",str(offset),*INPUT,"-i",str(source),
                 "-map","0:v:0","-frames:v","1","-vf","scale=480:-2","-q:v","4",str(temporary)])
            temporary.replace(target)
        except (OSError,ValueError) as exc:
            raise HTTPException(404,"Poster unavailable") from exc
        finally:
            temporary.unlink(missing_ok=True)
    return poster_response(target)


@app.get("/api/clips/{key}/poster")
def clip_poster(key: str):
    """A frame from the clip's first cut, so un-exported cards differ (UIX-020). Cached per clip and start time
    beside the project poster; the source file itself is only read."""
    with database() as db:
        clip = required(db,"clips",key)
        row = required(db,"projects",clip["project"])
        if not row["source"]:
            raise HTTPException(404,"No local source poster")
        timeline = json.loads(clip["edit"])
        cut = (timeline.get("segments") or [timeline])[0]
        try:
            start,end = float(cut["startSeconds"]),float(cut["endSeconds"])
        except (KeyError,TypeError,ValueError) as exc:
            raise HTTPException(404,"Poster unavailable") from exc
        source = root()/"assets"/clip["project"]/row["source"]
    offset = max(0.0,min(start+1.0,(start+end)/2))
    folder = source.parent/"posters"
    target = folder/f"{key}-{round(offset*1000)}.jpg"
    if not target.is_file():
        temporary = folder/(uuid4().hex+".jpg")
        try:
            folder.mkdir(exist_ok=True)
            run(["ffmpeg","-nostdin","-v","error","-ss",f"{offset:.3f}",*INPUT,"-i",str(source),
                 "-map","0:v:0","-frames:v","1","-vf","scale=320:-2","-q:v","5",str(temporary)])
            temporary.replace(target)
        except (OSError,ValueError) as exc:
            raise HTTPException(404,"Poster unavailable") from exc
        finally:
            temporary.unlink(missing_ok=True)
    return poster_response(target,{"Cache-Control":"max-age=3600"})


@app.get("/api/projects/{key}/source")
def source_video(key: str):
    with database() as db:
        row = required(db,"projects",key)
        if not row["source"]:
            raise HTTPException(404,"Attach the matching local video")
        path = root()/"assets"/key/row["source"]
    return FileResponse(path,media_type="video/mp4",headers={"Cache-Control":"no-store"})


@app.post("/api/projects/{key}/source/reveal")
def reveal_source(key: str):
    """Show the downloaded or attached source in the computer's file manager. Studio runs locally for its owner."""
    import subprocess
    import sys
    with database() as db:
        row = required(db,"projects",key)
        if not row["source"]:
            raise HTTPException(404,"Attach the matching local video")
        path = (root()/"assets"/key/row["source"]).resolve()
    if not path.is_file():
        raise HTTPException(404,"The source file is missing")
    return reveal_path(path)


def reveal_path(path):
    """Select one local file in the computer's file manager (arguments as a list, never through a shell)."""
    import subprocess
    import sys
    if sys.platform=="win32":
        command = ["explorer","/select,",str(path)]
    elif sys.platform=="darwin":
        command = ["open","-R",str(path)]
    else:
        command = ["xdg-open",str(path.parent)]
    try:
        subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    except OSError as exc:
        raise HTTPException(501,"No file manager is available on this computer") from exc
    return {"revealed":True,"path":str(path)}


@app.post("/api/projects/{key}/assets")
def asset(key: str, file: UploadFile = File(...), kind: Literal["source","subtitles"] = Form(...),
          rights: bool = Form(...)):
    if not rights:
        raise HTTPException(422,"Confirm authorisation for the attached asset")
    suffix = Path(file.filename or "").suffix.lower()
    allowed = {".mp4",".mov"} if kind=="source" else {".srt",".vtt"}
    if suffix not in allowed:
        raise HTTPException(422,"Unsupported file extension")
    with database() as db:
        duration = required(db,"projects",key)["duration"]
    directory = root()/"assets"/key
    directory.mkdir(parents=True,exist_ok=True)
    name = uuid4().hex+suffix
    path = directory/name
    try:
        limit = int(os.getenv("CLIPR_MAX_BYTES",str(2**31))) if kind=="source" else 8_000_000
        if file.size is not None and file.size>limit:
            raise ValueError("Asset exceeds size limit")
        # Source uploads persist after the request, so use the free-space reserve without the per-step temp cap.
        import shutil
        from engine.workspace import limits
        if shutil.disk_usage(directory).free-(file.size or limit)<limits()["minFreeBytes"]:
            raise ValueError("Not enough free disk space for this upload")
        with path.open("xb") as out:
            size = 0
            while chunk := file.file.read(1024*1024):
                size += len(chunk)
                if size>limit:
                    raise ValueError("Asset exceeds size limit")
                out.write(chunk)
        if kind=="source":
            metadata = probe(path)
            if abs(metadata["duration"]-duration)>2:
                raise ValueError("Media duration differs from the YouTube project")
        elif not parse(path.read_text(encoding="utf-8-sig")):
            raise ValueError("No subtitle cues found")
        with database() as db:
            db.execute(f"UPDATE projects SET {kind}=? WHERE id=?",(name,key))
            if kind=="source":
                db.execute("INSERT INTO asset_metadata VALUES(?,?,?)",(name,key,json.dumps(metadata)))
    except (OSError,ValueError) as exc:
        path.unlink(missing_ok=True)
        raise HTTPException(422,str(exc)) from exc
    return {"attached":kind}


@app.post("/api/projects/{key}/candidates")
def import_candidates(key: str, report: dict):
    with database() as db:
        required(db,"projects",key)
        try:
            record_candidates(db,key,report)
        except ValueError as exc:
            raise HTTPException(422,str(exc)) from exc
    return {"imported":True}


def transcript_file(db, row):
    current = json.loads(row["config"])["language"]
    jobs = db.execute("SELECT id,payload FROM jobs WHERE project=? AND kind='transcript-highlights' "
                      "AND state='completed' ORDER BY created DESC LIMIT 20",(row["id"],))
    for job in jobs:
        payload = json.loads(job["payload"])
        if (payload.get("source"),payload.get("subtitles")) != (row["source"],row["subtitles"]):
            continue
        # A transcript recognised under another language is not this project's transcript any more (LNG-001).
        if (payload.get("config") or {}).get("language",current)!=current:
            continue
        file = root()/"jobs"/job["id"]/"transcript.json"
        if file.is_file():
            return file
    return None


def transcript_snapshot(db, row):
    if file := transcript_file(db,row):
        return json.loads(file.read_text(encoding="utf-8"))
    raise HTTPException(409,"Build a transcript for the current source first")


@app.get("/api/projects/{key}/transcript")
def download_transcript(key: str):
    with database() as db:
        document = transcript_snapshot(db,required(db,"projects",key))
    return JSONResponse(document,headers={"Content-Disposition":'attachment; filename="transcript.json"'})


@app.get("/api/projects/{key}/narrative-rows")
def narrative_rows(key: str):
    with database() as db:
        document = transcript_snapshot(db,required(db,"projects",key))
    rows = highlights.rows(document)
    return dict(transcriptFingerprint=highlights.fingerprint(rows),rows=rows)


class SavedRoles(BaseModel):
    transcriptFingerprint: str = Field(min_length=24,max_length=24)
    title: str = Field("Transcript story",min_length=1,max_length=150)
    response: dict


@app.post("/api/projects/{key}/narrative")
def import_narrative(key: str, body: SavedRoles):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        row = required(db,"projects",key)
        document = transcript_snapshot(db,row)
        rows = highlights.rows(document)
        if highlights.fingerprint(rows)!=body.transcriptFingerprint:
            raise HTTPException(409,"The saved roles belong to a different transcript revision")
        config = json.loads(row["config"])
        try:
            supplied = body.response.get("rows")
            if not isinstance(supplied,list) or not 1<=len(supplied)<=250:
                raise ValueError("Provide roles for one moment of up to 250 rows")
            start,end = (narrative.index_of(item["id"]) for item in (supplied[0],supplied[-1]))
            if not 0<=start<=end<len(rows) or narrative.whole_sentences(rows,start,end)!=(start,end):
                raise ValueError("Story role rows must begin and end on whole sentences")
            if highlights.crosses(rows[start]["start"],rows[end]["end"],document["coverage"]["unread"]):
                raise ValueError("The story crosses unrecognised source audio")
            verified = narrative.verified_assignment(body.response,rows[start:end+1])
            if not verified:
                raise ValueError("The moment does not contain an essential hook, context, insight and payoff")
            budget = config.get("story_budget",60)
            result = narrative.assemble(rows,dict(verified,title=body.title),budget,row["video"])
            if not result["fits"]:
                raise ValueError(result["reason"])
            for check in result["checks"]:
                if check["result"]=="review":
                    raise ValueError("Story needs context for "+check["detail"])
            clip = result["clip"]
            track = caption_track(document,config["language"])
            for segment, cut in zip(clip["segments"],result["cuts"]):
                a,b = segment["startSeconds"],segment["endSeconds"]
                if highlights.crosses(a,b,document["coverage"]["unread"]):
                    raise ValueError("Story cut crosses unrecognised source audio")
                segment["captions"] = source_annotations(project_captions(track,a,b),a)
                segment["transcriptGrounding"] = dict(startRow=cut["startRow"],endRow=cut["endRow"])
            record_candidates(db,key,dict(videoId=row["video"],clips=[],stories=[clip]))
        except (ValueError,TypeError,KeyError,IndexError) as exc:
            raise HTTPException(422,str(exc) or "Invalid saved sentence roles") from exc
    return dict(imported=True,seconds=result["seconds"],cuts=len(result["cuts"]))


@app.patch("/api/clips/{key}")
def edit(key: str, body: Edit):
    with database() as db:
        clip = required(db,"clips",key)
        project_row = required(db,"projects",clip["project"])
        try:
            version = 3 if "segments" in body.timeline else 2
            old = json.loads(clip["edit"])
            if version==2 and "segments" not in old and old.get("captions") and old["captions"]==body.timeline.get("captions"):
                start,end = body.timeline["startSeconds"],body.timeline["endSeconds"]
                if (start,end)!=(old["startSeconds"],old["endSeconds"]):
                    projected = []
                    for cue in source_annotations(old["captions"],old["startSeconds"]):
                        if kept := trim_cue(cue,start,end):
                            projected.append(source_annotations([kept],-start)[0])
                    body.timeline["captions"] = projected
            validate({"version":version,"youtubeId":project_row["video"],"clips":[body.timeline]},
                     project_row["duration"],1,180)
            if version==3:
                body.timeline["mapping"] = story_mapping(body.timeline,project_row["duration"],project_row["video"]).describe()
        except (KeyError,TypeError,ValueError) as exc:
            raise HTTPException(422,str(exc)) from exc
        unchanged = body.timeline==json.loads(clip["edit"])
        written = db.execute("UPDATE clips SET edit=?,decision=?,revision=revision+1,media=? WHERE id=? AND revision=?",
                             (json.dumps(body.timeline),body.decision,clip["media"] if unchanged else None,key,body.revision))
        if not written.rowcount:
            raise HTTPException(409,"Clip changed. Reload it before saving.")
        if body.decision!="rejected":
            db.execute("DELETE FROM clip_feedback WHERE clip=?",(key,))    # reasons belong to a rejection
    return {"saved":True,"captionFidelity":caption_fidelity(body.timeline,reference_for(project_row))}


class RegenerateCaptions(BaseModel):
    replaceEdited: StrictBool = False


@app.post("/api/clips/{key}/captions")
def regenerate_captions(key: str, body: RegenerateCaptions):
    """Rebuild a clip's captions from the project's stored transcript, as two-line screens (CAP-016).

    No highlight analysis and no recognition run: the cached transcript is reused. Captions that differ from the ones
    the clip was created with count as the user's edits and are kept unless `replaceEdited` is true. Cuts with
    captions turned off are left alone. The clip needs a new export afterwards."""
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        clip = required(db,"clips",key)
        row = required(db,"projects",clip["project"])
        track = stored_caption_track(db,row)
        timeline, candidate = json.loads(clip["edit"]), json.loads(clip["candidate"])
        if caption_baseline(timeline)!=caption_baseline(candidate) and not body.replaceEdited:
            raise HTTPException(409,"These captions were edited. Confirm to replace your edits with regenerated captions.")
        changed = rebuild_clip_captions(db,clip,row,track)
        timeline = json.loads(db.execute("SELECT edit FROM clips WHERE id=?",(key,)).fetchone()["edit"])
        screens = [cue for cut in timeline.get("segments",[timeline]) for cue in cut.get("captions",[])]
    return {"regenerated":changed,"screens":len(screens),
            "timing":sorted({cue.get("timing","estimated") for cue in screens}),
            "captionFidelity":caption_fidelity(timeline,reference_for(row))}


def stored_caption_track(db, row):
    file = transcript_file(db,row)
    if file is None:
        raise HTTPException(409,"This project has no stored transcript for its current source and language. Build the local transcript first.")
    return caption_track(json.loads(file.read_text(encoding="utf-8")),json.loads(row["config"])["language"])


def rebuild_clip_captions(db, clip, row, track):
    """Write two-line screens from the stored transcript into one clip, and make them its unedited baseline. Clears the
    clip's export link (the old export no longer matches); the exported file itself is not touched."""
    config = json.loads(row["config"])
    timeline, candidate = json.loads(clip["edit"]), json.loads(clip["candidate"])
    template = config.get("caption","karaoke")
    changed = 0
    if "segments" in timeline:
        for segment in timeline["segments"]:
            if segment.get("captionsEnabled",True) is False:
                continue
            style = {"template":template,**(segment.get("captionAppearance") or {})}
            segment["captions"] = source_annotations(caption_screens_for(
                project_captions(track,segment["startSeconds"],segment["endSeconds"]),style),segment["startSeconds"])
            changed += 1
        version = 3
    else:
        style = {"template":template,**(timeline.get("captionAppearance") or {})}
        timeline["captions"] = caption_screens_for(project_captions(track,timeline["startSeconds"],timeline["endSeconds"]),style)
        changed, version = 1, 2
    try:
        validate({"version":version,"youtubeId":row["video"],"clips":[timeline]},row["duration"],1,180)
        if version==3:
            timeline["mapping"] = story_mapping(timeline,row["duration"],row["video"]).describe()
    except (KeyError,TypeError,ValueError) as exc:
        raise HTTPException(422,str(exc)) from exc
    # The regenerated captions become the clip's unedited baseline, so a later edit is still recognised as one.
    if "segments" in candidate and "segments" in timeline:
        by_id = {segment["id"]:segment for segment in timeline["segments"]}
        for segment in candidate["segments"]:
            if segment.get("id") in by_id and "captions" in by_id[segment["id"]]:
                segment["captions"] = by_id[segment["id"]]["captions"]
    elif "segments" not in timeline:
        candidate["captions"] = timeline["captions"]
    db.execute("UPDATE clips SET edit=?,candidate=?,revision=revision+1,media=NULL WHERE id=?",
               (json.dumps(timeline),json.dumps(candidate),clip["id"]))
    return changed


@app.post("/api/projects/{key}/captions/rebuild-old")
def rebuild_old_captions(key: str):
    """Rebuild, as two-line screens, the captions of every clip whose saved captions need more than two lines on screen.

    Only captions nobody edited are rebuilt. A clip with edited captions, or with an export, is skipped and named, so
    an approved export is never detached: those are rebuilt one at a time in the editor. Decisions are kept."""
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        row = required(db,"projects",key)
        template = json.loads(row["config"]).get("caption","karaoke")
        track = None
        rebuilt, skipped = [], []
        for clip in db.execute("SELECT * FROM clips WHERE project=? ORDER BY rowid",(key,)).fetchall():
            timeline, candidate = json.loads(clip["edit"]), json.loads(clip["candidate"])
            layout = caption_layout(timeline,candidate,template)
            if not layout["overTwoLines"]:
                continue
            title = timeline.get("title") or clip["id"][:8]
            if layout["edited"]:
                skipped.append(dict(id=clip["id"],title=title,reason="captions were edited"))
                continue
            if clip["media"]:
                skipped.append(dict(id=clip["id"],title=title,reason="has an export"))
                continue
            if db.execute("""SELECT 1 FROM jobs WHERE kind='render' AND state IN ('queued','running','cancelling')
                             AND json_extract(payload,'$.clip')=?""",(clip["id"],)).fetchone():
                skipped.append(dict(id=clip["id"],title=title,reason="is being exported"))
                continue
            track = track or stored_caption_track(db,row)
            rebuild_clip_captions(db,clip,row,track)
            rebuilt.append(dict(id=clip["id"],title=title))
    return {"rebuilt":rebuilt,"skipped":skipped}


class Feedback(BaseModel):
    reasons: list[Literal[REJECTION_REASONS]] = Field(default_factory=list,max_length=len(REJECTION_REASONS))
    note: str = Field("",max_length=300)


@app.put("/api/clips/{key}/feedback")
def clip_feedback(key: str, body: Feedback):
    """The owner's optional reasons for rejecting a clip. Stored apart from the clip: its edit, revision, decision and
    export are unchanged. An empty body clears them."""
    with database() as db:
        clip = required(db,"clips",key)
        if clip["decision"]!="rejected":
            raise HTTPException(409,"Reasons are recorded for rejected clips only.")
        reasons = sorted(set(body.reasons),key=REJECTION_REASONS.index)
        if not reasons and not body.note.strip():
            db.execute("DELETE FROM clip_feedback WHERE clip=?",(key,))
            return {"reasons":[],"note":""}
        db.execute("INSERT OR REPLACE INTO clip_feedback VALUES(?,?,?,?)",(key,json.dumps(reasons),body.note.strip(),time.time()))
    return {"reasons":reasons,"note":body.note.strip()}


@app.post("/api/projects/{key}/story-map")
def preview_story(key: str, timeline: dict):
    with database() as db:
        row = required(db,"projects",key)
        try:
            if "segments" not in timeline:
                validate({"version":2,"clips":[timeline]},row["duration"],1,180)
                timeline = migrate_highlight(timeline,row["video"])
            timeline["mapping"] = story_mapping(timeline,row["duration"],row["video"]).describe()
            return timeline
        except (KeyError,TypeError,ValueError) as exc:
            raise HTTPException(422,str(exc)) from exc


@app.post("/api/projects/{key}/shot-framing")
def shot_frame(key: str, timeline: dict):
    from engine.shot_framing import storyboard
    with database() as db:
        row = required(db,"projects",key)
    if not row["source"]:
        raise HTTPException(409,"Attach the matching local video first")
    try:
        validate(dict(version=2,clips=[timeline]),row["duration"],1,120)
        return storyboard(root()/"assets"/key/row["source"],timeline,row["video"])
    except (KeyError,TypeError,ValueError,OSError) as exc:
        raise HTTPException(422,str(exc) or "Shot framing could not be planned") from exc


@lru_cache(maxsize=32)
def planned_layout(path, modified, cuts):
    """What Automatic resolves to for each cut, decided as the export decides it (UIX-029). Read-only and cached per
    source file and cut times."""
    from engine.project import automatic_framing
    source = Path(path)
    meta = probe(source)
    plans = {}
    for key,start,end,story in json.loads(cuts):
        framing,warning,_ = automatic_framing(source,meta,{"startSeconds":start,"endSeconds":end},"auto","fit")
        framing = dict(framing)
        if story:
            # Story previews run on source time; the export's keyframes and whole-picture ranges are cut-relative.
            if framing.get("keyframes"):
                framing["keyframes"] = [[round(start+at,3),centre] for at,centre in framing["keyframes"]]
            if framing.get("fitRanges"):
                framing["fitRanges"] = [[round(start+a,3),round(start+b,3)] for a,b in framing["fitRanges"]]
        plans[key] = dict(framing=framing,startSeconds=start,endSeconds=end,note=warning)
    return plans


LAYOUT_PLAN_VERSION = 1


@lru_cache(maxsize=1)
def layout_revision():
    """The engine revision a saved Automatic plan was made with (RFM-010). Any change to the code that decides the layout
    gives a new revision, so plans saved before it are ignored rather than shown."""
    import hashlib
    engine = Path(__file__).resolve().parents[1]/"engine"
    digest = hashlib.sha256()
    for name in ("project.py","reframe.py","group_framing.py"):
        digest.update((engine/name).read_bytes())
    return f"{LAYOUT_PLAN_VERSION}:{digest.hexdigest()[:16]}"


def layout_source(path):
    """The source file a plan was made from: its name, size and modification time."""
    found = path.stat()
    return f"{path.name}:{found.st_size}:{found.st_mtime_ns}"


def layout_cuts(row, timeline):
    """[key, start, end, story] for each cut Automatic must plan, after the same validation the export applies."""
    story = "segments" in timeline
    validate({"version":3 if story else 2,"youtubeId":row["video"],"clips":[timeline]},row["duration"],1,180)
    return [[segment["id"],float(segment["startSeconds"]),float(segment["endSeconds"]),True] for segment in timeline["segments"]
            if (segment.get("framing") or {}).get("mode")=="auto"] if story else \
           [["highlight",float(timeline["startSeconds"]),float(timeline["endSeconds"]),False]]


@app.post("/api/projects/{key}/layout-plan")
def layout_plan(key: str, timeline: dict, refresh: bool = False):
    """The layout Automatic will use for each cut of this draft, so the editor can preview it. Clips and timelines are not
    changed; each plan is saved with its cut times, source file and engine revision so the quick preview can show it
    later without tracking again (RFM-010). The export still plans again from the saved timeline."""
    with database() as db:
        row = required(db,"projects",key)
    return plan_and_save(key,row,timeline,refresh)


def plan_and_save(key, row, timeline, refresh=False):
    if not row["source"]:
        raise HTTPException(404,"Attach the matching local video")
    path = root()/"assets"/key/row["source"]
    try:
        cuts = layout_cuts(row,timeline)
        started = time.monotonic()
        # `refresh` (RFM-012, "Recalculate"): read the faces again instead of the in-memory result. Only the layout is
        # recalculated; no transcript, analysis or provider request is involved, and the timeline is not changed.
        plan = planned_layout.__wrapped__ if refresh else planned_layout
        plans = plan(str(path),path.stat().st_mtime_ns,json.dumps(cuts))
        source = layout_source(path)
    except (KeyError,TypeError,ValueError,OSError) as exc:
        raise HTTPException(422,str(exc) or "The automatic layout could not be planned") from exc
    elapsed = round(time.monotonic()-started,2)
    with database() as db:
        db.executemany("INSERT OR REPLACE INTO layout_plans VALUES(?,?,?,?,?,?,?,?)",
                       [(key,source,layout_revision(),int(story),start,end,json.dumps(plans[cut]),time.time())
                        for cut,start,end,story in cuts if cut in plans])
    return {"plans":plans,"elapsedSeconds":elapsed}


class LayoutBatch(BaseModel):
    layout: Literal["auto","fit","center","split","track","full-frame"]
    clip: str | None = None
    replaceManual: StrictBool = False
    dryRun: StrictBool = True


@app.post("/api/projects/{key}/layout/apply")
def apply_layout(key: str, body: LayoutBatch):
    """RFM-013: one layout for every cut of one clip (`clip`) or of every clip in the project. `dryRun` (the default)
    only counts. Manual layouts are kept unless `replaceManual`. Cut times, captions and decisions are kept; an existing
    export stays linked and is marked outdated. Automatic cuts are planned per clip and shot, never copied."""
    with database() as db:
        required(db,"projects",key)
        if body.clip and required(db,"clips",body.clip)["project"]!=key:
            raise HTTPException(404,"Clip not found in this project")
        db.execute("BEGIN IMMEDIATE")
        return layout_batch.apply(db,key,body.layout,clip=body.clip,replace_manual=body.replaceManual,dry_run=body.dryRun)


@app.post("/api/projects/{key}/layout/recalculate")
def recalculate_layout(key: str):
    """RFM-013: recalculate Automatic framing for every clip of the project, each clip and cut on its own. Only the
    saved layout plans change; no transcript, analysis or provider request; timelines are not changed."""
    with database() as db:
        row = required(db,"projects",key)
        clips = [(clip["id"],json.loads(clip["edit"])) for clip in db.execute("SELECT id,edit FROM clips WHERE project=?",(key,))]
    started, planned, skipped, failed = time.monotonic(), 0, 0, []
    for clip,timeline in clips:
        automatic = [segment for segment in timeline.get("segments",[]) if (segment.get("framing") or {}).get("mode")=="auto"] \
            if "segments" in timeline else ([timeline] if (timeline.get("framing") or {}).get("mode")=="auto" else [])
        if not automatic:
            skipped += 1
            continue
        try:
            planned += len(plan_and_save(key,row,timeline,refresh=True)["plans"])
        except HTTPException as exc:
            # One clip that cannot be planned (e.g. no local video) does not stop the others.
            failed.append({"clip":clip,"error":str(exc.detail)})
    return {"clips":len(clips)-skipped-len(failed),"cuts":planned,"skipped":skipped,"failed":failed,
            "elapsedSeconds":round(time.monotonic()-started,2)}


class DefaultLayout(BaseModel):
    layout: Literal["auto","fit","center","split","track","full-frame"]


def export_engine(db, clip):
    """INF-020: the environment, release and code that made the clip's current export, when recorded."""
    if not clip["media"]:
        return None
    row = db.execute("SELECT * FROM export_identity WHERE clip=? AND media=?",(clip["id"],clip["media"])).fetchone()
    return None if row is None else dict(environment=row["environment"],release=row["release"],revision=row["revision"],
                                         code=row["code"][:12],at=row["at"])


class OriginalUrl(BaseModel):
    url: str = Field("",max_length=400)


@app.put("/api/projects/{key}/original-url")
def set_original_url(key: str, body: OriginalUrl):
    """UIX-057: record (or, with an empty value, remove) the original YouTube address of a project made from a local
    file. Only the link is stored: the project stays local, so its analysis routes, source and clips are unchanged, and
    nothing is fetched from YouTube."""
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        row = required(db,"projects",key)
        if not (row["video"] or "").startswith("local-"):
            raise HTTPException(409,"This project's YouTube link comes from its source and cannot be changed here")
        text = body.url.strip()
        if not text:
            db.execute("DELETE FROM project_links WHERE project=?",(key,))
            return {"originalUrl":None,"originalUrlFrom":None}
        try:
            url = youtube_url(video_id(text))
        except ValueError as exc:
            raise HTTPException(422,"Enter a public YouTube address, such as https://youtu.be/… or https://www.youtube.com/watch?v=…") from exc
        db.execute("INSERT OR REPLACE INTO project_links VALUES(?,?,?)",(key,url,time.time()))
    return {"originalUrl":url,"originalUrlFrom":"owner"}


@app.get("/api/runtime")
def runtime_identity():
    """INF-020: which environment, release and code this Studio runs, and whether its files are still those it started
    with. Paths and the configuration file name are shown; no setting value is."""
    return runtime.summary()


@app.get("/api/settings/caption-fonts")
def caption_fonts():
    """The Malayalam caption fonts on offer and which are installed on this computer (CAP-023)."""
    from engine import caption_metrics
    return {"installed":caption_metrics.available(),"default":caption_metrics.default_font(),
            "fonts":[dict(id=key,label=font["label"]) for key,font in caption_metrics.FONTS.items()]}


@app.get("/api/settings/layout")
def get_default_layout():
    return {"defaultLayout":layout_batch.default_layout()}


@app.put("/api/settings/layout")
def put_default_layout(body: DefaultLayout):
    """The layout new clips start on (RFM-013). Existing clips are not changed."""
    layout_batch.save_default_layout(body.layout)
    return {"defaultLayout":layout_batch.default_layout()}


@app.post("/api/projects/{key}/layout-plan/saved")
def saved_layout_plan(key: str, timeline: dict):
    """Read-only: the saved Automatic plans that still match this timeline's cut times, source file and engine revision
    (RFM-010). Never tracks faces; a cut without a matching saved plan is simply absent."""
    with database() as db:
        row = required(db,"projects",key)
        if not row["source"]:
            return {"plans":{}}
        path = root()/"assets"/key/row["source"]
        try:
            cuts = layout_cuts(row,timeline)
            source = layout_source(path)
        except (KeyError,TypeError,ValueError,OSError):
            return {"plans":{}}
        plans = {}
        for cut,start,end,story in cuts:
            found = db.execute("SELECT plan FROM layout_plans WHERE project=? AND source=? AND revision=? AND story=? "
                               "AND start_seconds=? AND end_seconds=?",(key,source,layout_revision(),int(story),start,end)).fetchone()
            if found:
                plans[cut] = json.loads(found["plan"])
    return {"plans":plans}


@lru_cache(maxsize=32)
def placed_captions(path, modified, video, timeline):
    """Automatic caption positions for a draft, measured exactly as the export measures them."""
    source = Path(path)
    return place_captions(source,probe(source),json.loads(timeline),video)


@app.post("/api/projects/{key}/caption-placement")
def caption_placement(key: str, timeline: dict):
    """Read-only: where automatic placement will put each cue of this draft. Nothing is saved."""
    with database() as db:
        row = required(db,"projects",key)
    if not row["source"]:
        raise HTTPException(404,"Attach the matching local video")
    path = root()/"assets"/key/row["source"]
    try:
        validate({"version":3 if "segments" in timeline else 2,"youtubeId":row["video"],"clips":[timeline]},
                 row["duration"],1,180)
        result = placed_captions(str(path),path.stat().st_mtime_ns,row["video"],json.dumps(timeline,sort_keys=True))
    except (KeyError,TypeError,ValueError,OSError) as exc:
        raise HTTPException(422,str(exc)) from exc
    def brief(found):
        return found and {name:found.get(name) for name in ("status","reason","base","changes","lowConfidence","faceDetector","elapsedSeconds")}
    details = result["placement"]
    if "segments" in result:
        return dict(segments=result["segments"],approximate=result["approximate"],
                    details={name:brief(found) for name,found in details.items()})
    return dict(cues=result["cues"],approximate=result["approximate"],details=brief(details))


def require_provider(route="native"):
    """Admission reads local state only; it never probes or refreshes a model."""
    from .__main__ import gemini_status
    ready, detail = gemini_status()
    if not ready:
        raise HTTPException(409,"Gemini configuration: "+detail)
    from engine.provider_health import snapshot
    state = snapshot(route)
    if not state["ready"]:
        raise HTTPException(503 if state["state"]=="cooldown" else 409,state["detail"])


class ManualClip(BaseModel):
    title: str = Field(min_length=1,max_length=200)
    startSeconds: float = Field(ge=0,allow_inf_nan=False)
    endSeconds: float = Field(gt=0,allow_inf_nan=False)


@app.post("/api/projects/{key}/manual-clips",status_code=201)
def manual_clip(key: str, body: ManualClip):
    """Human-selected range through the same validation/editor/export path, with no AI score."""
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        row = required(db,"projects",key)
        if not body.title.strip():
            raise HTTPException(422,"Enter a clip title")
        try:
            record_candidates(db,key,dict(videoId=row["video"],clips=[dict(body.model_dump(),
                title=body.title.strip(),generationOrigin="manual",rationale="Range selected by the user.")]))
        except ValueError as exc:
            raise HTTPException(422,str(exc)) from exc
    return {"created":True}


@app.post("/api/projects/{key}/visual-clips",status_code=201)
def visual_clip(key: str, body: ManualClip):
    """A visual moment marked by the user, with or without speech. Captions start off; the source audio is kept.
    This is manual nomination: it is never reported as automatic visual discovery."""
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        row = required(db,"projects",key)
        if not body.title.strip():
            raise HTTPException(422,"Enter a clip title")
        try:
            record_candidates(db,key,dict(videoId=row["video"],clips=[dict(body.model_dump(),
                title=body.title.strip(),generationOrigin="manual-visual",selectionSource="owner",transcriptRows=None,
                rationale="Visual moment marked by the user. Captions are off unless turned on in the editor.")]))
        except ValueError as exc:
            raise HTTPException(422,str(exc)) from exc
    return {"created":True}


@app.post("/api/projects/{key}/analysis",status_code=202)
def analysis(key: str, body: Consent):
    refuse_in_local_files_mode()
    with database() as db:
        row = required(db,"projects",key)
        if row["video"]==LOCAL_ONLY_VIDEO:
            raise HTTPException(403,LOCAL_ONLY_REASON)
        if row["video"].startswith("local-") or row["duration"]>durations.NATIVE_SECONDS:
            raise HTTPException(422,"Native video analysis needs a YouTube source up to 60 minutes. Use Highlights from transcript.")
        require_language(json.loads(row["config"]),"analysing the source")
        require_provider(json.loads(row["config"])["mode"])
        try:
            return {"job":enqueue(db,key,"analysis",dict(video=row["video"],duration=row["duration"],
                                      source_title=source_title(db,row["video"]),
                                      subtitles=row["subtitles"],config=json.loads(row["config"])))}
        except sqlite3.IntegrityError as exc:
            raise HTTPException(409,"Analysis is already active") from exc


@app.post("/api/projects/{key}/transcript-highlights",status_code=202)
def transcript_highlights(key: str, body: TranscriptRequest):
    """Build a local transcript, optionally followed by an approved highlights run."""
    with database() as db:
        row = required(db,"projects",key)
        config = json.loads(row["config"])
        try:
            durations.project(row["duration"],config["language"])
        except ValueError as exc:
            raise HTTPException(422,str(exc)) from exc
        require_language(config,"building a transcript")
        if not row["source"] and not row["subtitles"]:
            raise HTTPException(409,"Attach the matching local video or a subtitle file first")
        if body.selector=="local" and not body.localOnly:
            local = local_selector_status()
            if not local["ready"]:
                raise HTTPException(409,"The local highlight model is not available: "+local["detail"])
            refusal = local_language_refusal(config)
            if refusal:
                raise HTTPException(409,refusal)
        if body.selector=="smart" and not body.localOnly and not smart_language_ok(config.get("language")):
            raise HTTPException(409,smart_language_reason(config.get("language")))
        if not body.localOnly and body.selector=="gemini" and not os.getenv("CLIPR_STUDIO_HIGHLIGHT_ANSWERS"):
            if row["video"]==LOCAL_ONLY_VIDEO:
                raise HTTPException(403,LOCAL_ONLY_REASON)
            if not body.externalProcessing:
                raise HTTPException(403,"Confirm permission to send the transcript to Gemini, or build it locally")
            require_provider("highlights")
        try:
            return {"job":enqueue(db,key,"transcript-highlights",dict(video=row["video"],duration=row["duration"],
                                      source=row["source"],subtitles=row["subtitles"],config=config,
                                      localOnly=body.localOnly,externalProcessing=body.externalProcessing,
                                      selector=body.selector,buildClips=body.buildClips))}
        except sqlite3.IntegrityError as exc:
            raise HTTPException(409,"Transcript highlights are already being prepared") from exc


@app.post("/api/clips/{key}/render",status_code=202)
def render(key: str, body: Consent):
    with database() as db:
        clip = required(db,"clips",key)
        row = required(db,"projects",clip["project"])
        if not row["source"] or clip["decision"]!="approved":
            raise HTTPException(409,"Approve the clip and attach the matching local video")
        try:
            return {"job":enqueue(db,row["id"],"render",dict(clip=key,source=row["source"],subtitles=row["subtitles"],
                                       config=json.loads(row["config"]),revision=clip["revision"],video=row["video"],
                                       duration=row["duration"],timeline=json.loads(clip["edit"])))}
        except sqlite3.IntegrityError as exc:
            raise HTTPException(409,"Project already has an active render") from exc


@app.post("/api/jobs/{key}/cancel")
def cancel(key: str):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        row = required(db,"jobs",key)
        if row["state"] in ("queued","running"):
            state = "cancelled" if row["state"]=="queued" else "cancelling"
            if state=="cancelled":
                db.execute("DELETE FROM job_schedule WHERE job=?",(key,))
            transition(db,key,state,state)
    return {"received":True}


@app.post("/api/jobs/{key}/retry",status_code=202)
def retry(key: str, body: RetryInput | None = None):
    with database() as db:
        row = required(db,"jobs",key)
        unread = False
        if row["kind"]=="transcript-highlights" and row["state"]=="completed":
            # Finished with some parts unread: the owner may ask for those parts again.
            local_only = json.loads(row["payload"]).get("localOnly")
            result = root()/"jobs"/key/("transcript.json" if local_only else "highlights.json")
            if result.is_file():
                data = json.loads(result.read_text(encoding="utf-8"))
                unread = bool(data["coverage"]["unread"]) if local_only else data.get("complete") is False
        if row["state"] not in ("failed","cancelled") and not unread:
            raise HTTPException(409,"Only failed or cancelled jobs, or highlights with unread parts, can be retried")
        payload = json.loads(row["payload"])
        if row["kind"] in ("analysis","transcript-highlights","render"):
            current = json.loads(required(db,"projects",row["project"])["config"])["language"]
            if (payload.get("config") or {}).get("language",current)!=current:
                raise HTTPException(409,"The project's language changed after this job was queued. Start a new run instead of retrying.")
        if row["kind"] in ("analysis","source-download"):
            refuse_in_local_files_mode()
        if row["kind"]=="analysis":
            require_provider(payload["config"]["mode"])
        if row["kind"]=="source-download":
            # A retry continues the kept bytes; it never repeats a "start over" (SRC-006).
            payload = download_payload(required(db,"projects",row["project"]),payload["height"],payload.get("rights"),
                                       replace=bool(payload.get("replaces")))
        if row["kind"]=="transcript-highlights":
            if payload.get("selector")=="local" and not payload.get("localOnly"):
                if not local_selector_status()["ready"]:
                    raise HTTPException(409,"The local highlight model is not available: "+local_selector_status()["detail"])
                refusal = local_language_refusal(json.loads(required(db,"projects",row["project"])["config"]))
                if refusal:
                    raise HTTPException(409,refusal)
            if (not payload.get("localOnly") and payload.get("selector","gemini")=="gemini"
                    and not os.getenv("CLIPR_STUDIO_HIGHLIGHT_ANSWERS")):
                project = required(db,"projects",row["project"])
                if project["video"]==LOCAL_ONLY_VIDEO:
                    raise HTTPException(403,LOCAL_ONLY_REASON)
                if (payload.get("externalProcessing") is not True or
                    (payload.get("source"),payload.get("subtitles"))!=(project["source"],project["subtitles"])):
                    raise HTTPException(409,"Start a new highlights run to confirm permission for the current assets")
                require_provider("highlights")
            # Asking for a retry is the owner's decision to try failed parts again. It holds for this one job and is
            # used once: a continuation after a deferral or a worker restart does not repeat it.
            payload["failedParts"] = (body.failedParts if body else None) or "retry"
        if row["kind"]=="render":
            clip = required(db,"clips",payload["clip"])
            if clip["revision"]!=payload["revision"] or clip["decision"]!="approved":
                raise HTTPException(409,"Approve the current revision and start a new render")
        try:
            return {"job":enqueue(db,row["project"],row["kind"],payload,row["attempt"]+1)}
        except sqlite3.IntegrityError as exc:
            raise HTTPException(409,"A job of that kind is already active") from exc


@app.get("/api/jobs/{key}/events")
def events(key: str, request: Request):
    import time
    with database() as db:
        required(db,"jobs",key)
    try:
        cursor = int(request.headers.get("last-event-id","0"))
    except ValueError:
        cursor = 0

    def stream():
        nonlocal cursor
        while True:
            with database() as db:
                rows = list(db.execute("SELECT * FROM events WHERE job=? AND id>? ORDER BY id",(key,cursor)))
                state = required(db,"jobs",key)["state"]
            for row in rows:
                cursor = row["id"]
                yield f"id: {cursor}\ndata: {json.dumps(dict(row))}\n\n"
            if state in ("completed","failed","cancelled"):
                return
            yield ": waiting\n\n"
            time.sleep(1)
    return StreamingResponse(stream(),media_type="text/event-stream")


@app.post("/api/clips/{key}/media/reveal")
def reveal_media(key: str):
    """Show a finished export in the file manager. Only the clip's own published MP4 under the jobs folder is shown."""
    with database() as db:
        row = required(db,"clips",key)
        if not row["media"]:
            raise HTTPException(404,"No export available")
        path = (root()/"jobs"/row["media"]).resolve()
    if not path.is_file() or not path.is_relative_to((root()/"jobs").resolve()):
        raise HTTPException(404,"Export unavailable")
    return reveal_path(path)


@app.get("/api/clips/{key}/media")
def media(key: str, download: bool = False):
    with database() as db:
        row = required(db,"clips",key)
        if not row["media"]:
            raise HTTPException(404,"No export available")
        path = root()/"jobs"/row["media"]
        if not path.is_file():
            raise HTTPException(404,"Export unavailable")
    headers = {"Cache-Control":"no-store"}
    if download:
        # A saved file is named after the clip, not "media.mp4" (PUB-006). The stored path and the bytes are the same.
        headers.update(publishing.download_headers(key))
    return FileResponse(path,media_type="video/mp4",headers=headers)


@app.get("/api/projects/{key}/cache")
def cache_status(key: str):
    from contextlib import closing
    with database() as db:
        video = required(db,"projects",key)["video"]
    router = Router()
    with closing(router.db):
        layers = dict(router.db.execute(
            """SELECT coalesce(json_extract(value,'$.cacheIdentity.layer'),'legacy'),count(*) FROM results
               WHERE json_extract(value,'$.videoId')=? GROUP BY 1""",(video,)
        ))
        return {"entries":sum(layers.values()),"layers":layers}


@app.post("/api/projects/{key}/cache/invalidate")
def invalidate(key: str, body: Consent):
    from contextlib import closing
    from engine.routing import slot
    with database() as db:
        video = required(db,"projects",key)["video"]
    router = Router()
    with closing(router.db), slot("analysis"), router.db:
        result = router.db.execute(
            "DELETE FROM results WHERE json_extract(value,'$.videoId')=?",(video,)
        )
        return {"invalidated":result.rowcount,"reason":"explicit-source-invalidation","videoId":video}


@app.get("/api/usage")
def usage():
    from contextlib import closing
    from datetime import datetime
    from zoneinfo import ZoneInfo
    import math
    router = Router()
    with closing(router.db):
        now = datetime.now(ZoneInfo("America/Los_Angeles"))
        midnight = now.replace(hour=0,minute=0,second=0,microsecond=0).timestamp()
        calls = [dict(row) for row in router.db.execute(
            "SELECT id,status,count(*) requests,sum(input) input,sum(total) total FROM calls WHERE at>=? GROUP BY id,status",(midnight,))]
        video = router.db.execute("SELECT coalesce(sum(seconds),0) FROM youtube_usage WHERE at>=?",(midnight,)).fetchone()[0]
        limit = math.floor(min(28800,router.policy.get("youtube_daily_seconds",28800))*router.policy["margin"])
    with database() as db:
        cache_hits,retries = db.execute("""SELECT coalesce(sum(cache_hits),0),coalesce(sum(provider_retries),0)
            FROM analysis_runs WHERE at>=?""",(midnight,)).fetchone()
        job_retries = db.execute("SELECT count(*) FROM jobs WHERE attempt>1 AND created>=?",(midnight,)).fetchone()[0]
    return dict(calls=calls,youtubeSecondsReserved=video,youtubeSecondsLimit=limit,
                cacheHits=cache_hits,providerRetries=retries,jobRetries=job_retries)


# YouTube Discover (DSC-001 to DSC-006). Search and metadata only: no route here downloads media, creates a project or
# starts analysis (YouTube API Services Developer Policies III.E.1). See studio/discover.py.
class DiscoverSearch(BaseModel):
    q: str = ""
    channelId: str = ""
    publishedAfter: str = ""
    publishedBefore: str = ""
    recentDays: int | None = None
    minMinutes: float | None = None
    maxMinutes: float | None = None
    language: str = ""
    region: str = ""
    category: str = ""
    creativeCommons: StrictBool = False
    order: str = "relevance"
    pageToken: str = ""
    pageSize: int = 24


class DiscoverConfirm(BaseModel):
    confirm: StrictBool = False


class DiscoverBudget(BaseModel):
    searchBudget: int | None = None
    unitBudget: int | None = None


class DiscoverItem(BaseModel):
    note: str | None = None
    reviewed: StrictBool | None = None


class DiscoverChannel(BaseModel):
    query: str
    confirm: StrictBool = False


class DiscoverPreset(BaseModel):
    name: str
    params: dict


def _discover(call, *args, **kwargs):
    from .discover import DiscoverError
    try:
        return call(*args, **kwargs)
    except DiscoverError as error:
        raise HTTPException(error.status, str(error)) from None


def _youtube_projects():
    """YouTube IDs already used by Clipr projects (read-only), for duplicate detection."""
    with database() as db:
        return {row["video"]: dict(id=row["id"], title=row["title"]) for row in
                db.execute("SELECT id, title, video FROM projects WHERE video IS NOT NULL")}


@app.get("/api/discover/status")
def discover_status():
    from . import discover
    return discover.status()


@app.post("/api/discover/settings")
def discover_settings(body: DiscoverBudget):
    from . import discover
    return _discover(discover.save_settings, body.searchBudget, body.unitBudget)


@app.post("/api/discover/test")
def discover_test(body: DiscoverConfirm):
    from . import discover
    return _discover(discover.test_connection, body.confirm)


@app.post("/api/discover/search")
def discover_search(body: DiscoverSearch):
    from . import discover
    return _discover(discover.search, body.model_dump(), _youtube_projects())


@app.get("/api/discover/watchlist")
def discover_watchlist():
    from . import discover
    return discover.watchlist(_youtube_projects())


@app.post("/api/discover/watchlist/refresh")
def discover_watchlist_refresh(body: DiscoverConfirm):
    from . import discover
    return _discover(discover.refresh_watchlist, body.confirm)


@app.post("/api/discover/watchlist/{video}")
def discover_watch_save(video: str, body: DiscoverItem | None = None):
    from . import discover
    if body is None or (body.note is None and body.reviewed is None):
        return _discover(discover.save_video, video)
    return _discover(discover.update_video, video, body.note, body.reviewed)


@app.delete("/api/discover/watchlist/{video}")
def discover_watch_remove(video: str):
    from . import discover
    return discover.remove_video(video)


@app.get("/api/discover/channels")
def discover_channels():
    from . import discover
    return discover.channels()


@app.post("/api/discover/channels")
def discover_channel_save(body: DiscoverChannel):
    from . import discover
    return _discover(discover.save_channel, body.query, body.confirm)


@app.post("/api/discover/channels/{channel}")
def discover_channel_note(channel: str, body: DiscoverItem):
    from . import discover
    return _discover(discover.update_channel, channel, body.note)


@app.delete("/api/discover/channels/{channel}")
def discover_channel_remove(channel: str):
    from . import discover
    return discover.remove_channel(channel)


@app.get("/api/discover/presets")
def discover_presets():
    from . import discover
    return discover.presets()


@app.post("/api/discover/presets")
def discover_preset_save(body: DiscoverPreset):
    from . import discover
    return _discover(discover.save_preset, body.name, body.params)


@app.delete("/api/discover/presets/{preset}")
def discover_preset_remove(preset: str):
    from . import discover
    return discover.remove_preset(preset)


class DiscoverAccept(BaseModel):
    version: str


@app.post("/api/discover/accept")
def discover_accept(body: DiscoverAccept):
    from . import discover
    return _discover(discover.accept, body.version)


@app.get("/api/discover/notes")
def discover_notes():
    from . import discover
    return discover.notes()


@app.delete("/api/discover/notes/{note}")
def discover_note_remove(note: str):
    from . import discover
    return discover.remove_note(note)


@app.post("/api/discover/delete-all")
def discover_delete_all(body: DiscoverConfirm):
    from . import discover
    return _discover(discover.delete_all, body.confirm)
