"""Publishing Package (PUB-001…PUB-006): what a finished clip needs before it is uploaded by hand.

Text (titles, description, hashtags, tags, pinned comment, thumbnail headlines) is written by one Gemini request from
the clip's own words (`engine.publishing`), kept per clip, and never overwrites the owner's edits unless asked. A
thumbnail is a frame of the exported video with a headline (`studio.thumbnail`). The package is the exported MP4 as
it is, the thumbnail, captions as SRT, and the text as JSON and TXT, under one filename stem (`studio.package`).
Nothing here renders video or changes a clip, its revision or its stored media path."""
import json
import os
import shutil
import time
from pathlib import Path
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException, UploadFile, File
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from engine import publishing as metadata
from . import package, thumbnail
from .store import database, enqueue, root, transition

router = APIRouter(prefix="/api")
KIND = "publishing-metadata"
TEXT_FIELDS = tuple(field for field in metadata.FIELDS if field!="attribution")
COLOUR = r"^#[0-9A-Fa-f]{6}$"
LOGO_BYTES = 2*2**20
SEED = dict(id="second-cut-studio",name="Second Cut Studio",channelName="Second Cut Studio",defaultLanguage="ml",
            defaultHashtags=["#shorts"],descriptionFooter="",attributionFormat="Source: {title} · {channel} · {url}",
            thumbnail=dict(font="",textColour="#FFFFFF",accentColour="#FFD400",outlineColour="#000000",position="top",
                           size="medium",band=True,uppercase=False,logoPosition="top-left"))


class ThumbnailStyle(BaseModel):
    font: str = Field("",max_length=80)
    textColour: str = Field("#FFFFFF",pattern=COLOUR)
    accentColour: str = Field("#FFD400",pattern=COLOUR)
    outlineColour: str = Field("#000000",pattern=COLOUR)
    position: Literal["top","middle","bottom"] = "top"       # YouTube's own controls cover the bottom of a Short
    accent: Literal["last","first","none"] = "last"
    size: Literal["small","medium","large"] = "medium"
    band: bool = True
    uppercase: bool = False
    logoPosition: Literal["top-left","top-right","bottom-left","bottom-right"] = "top-left"


class Brand(BaseModel):
    name: str = Field(min_length=1,max_length=80)
    channelName: str = Field("",max_length=120)
    defaultLanguage: Literal["ml","en","mixed"] = "ml"
    defaultHashtags: list[str] = Field(default_factory=list,max_length=15)
    descriptionFooter: str = Field("",max_length=1500)
    attributionFormat: str = Field("",max_length=300)
    thumbnail: ThumbnailStyle = Field(default_factory=ThumbnailStyle)
    isDefault: bool = False


class Fields(BaseModel):
    titles: list[str] | None = Field(None,min_length=3,max_length=3)
    description: str | None = Field(None,max_length=6000)
    hashtags: list[str] | None = Field(None,max_length=60)
    tags: list[str] | None = Field(None,max_length=100)
    keywords: list[str] | None = Field(None,max_length=50)
    pinnedComment: str | None = Field(None,max_length=2000)
    thumbnailHeadlines: list[str] | None = Field(None,max_length=10)
    attribution: str | None = Field(None,max_length=500)


class Save(BaseModel):
    platform: Literal["youtube-shorts"] | None = None
    language: Literal["ml","en","mixed"] | None = None
    brand: str | None = Field(None,max_length=80)
    fields: Fields | None = None
    selectedTitle: int | None = Field(None,ge=0,le=2)
    sourceChannel: str | None = Field(None,max_length=120)
    filename: str | None = Field(None,max_length=200)


class Generate(BaseModel):
    consent: bool = False
    replaceEdited: bool = False
    fresh: bool = False                      # ask again even when text for this exact edit is already saved
    language: Literal["ml","en","mixed"] | None = None
    platform: Literal["youtube-shorts"] | None = None
    brand: str | None = Field(None,max_length=80)


class Thumbnail(BaseModel):
    frameSeconds: float = Field(ge=0,allow_inf_nan=False)
    headline: str = Field("",max_length=120)
    style: ThumbnailStyle | None = None


class Package(BaseModel):
    format: Literal["zip","folder"] = "zip"


# ---------------------------------------------------------------------------------------------------------- brands

def logo_path(brand):
    return root()/"brands"/f"{brand}.png"


def brands(db):
    """Every brand profile. The first read of an empty table writes the starting profile, which the owner can edit,
    replace or delete like any other; it is configuration, not something the code depends on."""
    rows = db.execute("SELECT id,data FROM brand_profiles ORDER BY rowid").fetchall()
    if not rows and not db.execute("SELECT 1 FROM publishing_state WHERE key='brands-seeded'").fetchone():
        seed = dict(SEED,isDefault=True)
        db.execute("INSERT INTO brand_profiles VALUES(?,?,?)",(seed["id"],json.dumps(seed),time.time()))
        db.execute("INSERT INTO publishing_state VALUES('brands-seeded','1')")
        rows = db.execute("SELECT id,data FROM brand_profiles ORDER BY rowid").fetchall()
    found = [dict(json.loads(row["data"]),id=row["id"],hasLogo=logo_path(row["id"]).is_file()) for row in rows]
    if found and not any(item.get("isDefault") for item in found):
        found[0]["isDefault"] = True
    return found


def brand(db, identifier=None):
    """The named profile, else the default, else a blank one (every profile was deleted)."""
    found = brands(db)
    for item in found:
        if item["id"]==identifier:
            return item
    for item in found:
        if item.get("isDefault"):
            return item
    return dict(Brand(name="No brand").model_dump(),id="",hasLogo=False)


def save_brand(db, identifier, body):
    value = body.model_dump()
    value["defaultHashtags"] = [tag for tag in (item.strip() for item in value["defaultHashtags"]) if tag]
    if value["isDefault"]:
        for row in db.execute("SELECT id,data FROM brand_profiles WHERE id!=?",(identifier,)).fetchall():
            db.execute("UPDATE brand_profiles SET data=? WHERE id=?",(json.dumps(dict(json.loads(row["data"]),isDefault=False)),row["id"]))
    db.execute("INSERT INTO brand_profiles VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET data=excluded.data,updated=excluded.updated",
               (identifier,json.dumps(dict(value,id=identifier)),time.time()))
    return brand(db,identifier)


# ------------------------------------------------------------------------------------------------- clip and context

def clip_and_project(db, key):
    clip = db.execute("SELECT * FROM clips WHERE id=?",(key,)).fetchone()
    if clip is None:
        raise HTTPException(404,"Record not found")
    return clip, db.execute("SELECT * FROM projects WHERE id=?",(clip["project"],)).fetchone()


def media_file(clip):
    """The exported MP4 of this clip, or None. Read only; the stored path is never changed here."""
    if not clip["media"]:
        return None
    path = root()/"jobs"/clip["media"]
    return path if path.is_file() else None


def rendered_plan(clip):
    """The plan as it was exported (with the captions that were drawn), or None."""
    path = media_file(clip)
    plan = path.with_name("timeline.json") if path else None
    if not plan or not plan.is_file():
        return None
    try:
        return json.loads(plan.read_text(encoding="utf-8"))["clips"][0]
    except (ValueError,KeyError,IndexError,TypeError):
        return None


def kept_segments(db, clip, project):
    """The parts of the source this clip keeps, in output order, each with the words spoken in it. The words are the
    clip's own captions (the owner may have corrected them); where a part has none, the stored transcript is read."""
    timeline = json.loads(clip["edit"])
    track = None

    def transcript_text(start, end):
        nonlocal track
        if track is None:
            from .api import stored_caption_track
            try:
                track = stored_caption_track(db,project)
            except HTTPException:
                track = False
        if not track:
            return ""
        from engine.captions import project as project_captions
        return " ".join(cue["text"].strip() for cue in project_captions(track,start,end) if cue.get("text","").strip())

    parts = timeline["segments"] if "segments" in timeline else [timeline]
    segments = []
    for part in parts:
        start, end = float(part["startSeconds"]), float(part["endSeconds"])
        text = " ".join(str(cue.get("text","")).strip() for cue in part.get("captions") or [] if str(cue.get("text","")).strip())
        segments.append(dict(startSeconds=start,endSeconds=end,text=text or transcript_text(start,end),
                             speed=float(part.get("playbackSpeed") or 1)))
    return timeline, segments


def source_details(db, project, channel=""):
    from .api import original_url
    title = db.execute("SELECT title FROM analysis_sources WHERE video=?",(project["video"],)).fetchone()
    return dict(title=(title["title"] if title and title["title"] else None),channel=channel.strip() or None,
                url=original_url(db,project) or None)


def context(db, clip, project, profile, channel=""):
    timeline, segments = kept_segments(db,clip,project)
    return dict(clipTitle=timeline.get("title") or json.loads(clip["candidate"]).get("title") or "",
                projectTitle=project["title"] or "",revision=clip["revision"],kind="story" if "segments" in timeline else "highlight",
                durationSeconds=round(sum((item["endSeconds"]-item["startSeconds"])/item["speed"] for item in segments),3),
                segments=[dict(startSeconds=item["startSeconds"],endSeconds=item["endSeconds"],text=item["text"]) for item in segments],
                transcriptLanguage=json.loads(project["config"]).get("language"),source=source_details(db,project,channel),visual=[],
                brand={name:profile.get(name) for name in ("id","channelName","defaultHashtags","descriptionFooter","attributionFormat")})


# ------------------------------------------------------------------------------------------------------- stored data

def stored(db, clip, profile=None):
    row = db.execute("SELECT data FROM publishing WHERE clip=?",(clip["id"],)).fetchone()
    if row:
        return json.loads(row["data"])
    profile = profile or brand(db)
    return dict(platform="youtube-shorts",language=profile.get("defaultLanguage","ml"),brand=profile.get("id",""),
                fields=metadata.empty_fields(),selectedTitle=0,edited=[],sourceChannel="",filename="",thumbnail=None,generated=None)


def keep(db, clip, data):
    db.execute("INSERT INTO publishing VALUES(?,?,?) ON CONFLICT(clip) DO UPDATE SET data=excluded.data,updated=excluded.updated",
               (clip["id"],json.dumps(data,ensure_ascii=False),time.time()))


def apply_generated(data, result, replace_edited):
    """Put generated text into the package. A field the owner edited keeps their text unless they asked to replace
    it; the fields that were kept are returned so the interface can say so."""
    kept = []
    for name in metadata.FIELDS:
        if name in data["edited"] and not replace_edited:
            kept.append(name)
            continue
        data["fields"][name] = result["fields"][name]
        if name in data["edited"]:
            data["edited"].remove(name)
    data["generated"] = dict(at=time.time(),revision=result.get("revision"),contentKey=result["contentKey"],model=result.get("model"),
                             promptVersion=result["promptVersion"],cacheHit=bool(result.get("cacheHit")),usage=result.get("usage"),
                             seconds=round(float(result.get("seconds") or 0),3),warnings=list(result.get("warnings") or []),
                             language=result.get("language"),platform=result.get("platform"),brand=result.get("brand"),kept=kept)
    return kept


# --------------------------------------------------------------------------------------------------------- filenames

def title_for(data, timeline, project):
    titles = (data or {}).get("fields",{}).get("titles") or []
    chosen = (data or {}).get("selectedTitle",0)
    selected = titles[chosen].strip() if chosen<len(titles) and isinstance(titles[chosen],str) else ""
    return selected or (timeline.get("title") or "").strip() or (project["title"] or "").strip()


def default_stems(db, project):
    """One default filename stem per clip of the project. Clips whose titles collapse to the same name get -v2, -v3
    in clip order, so two downloads never share a name by accident."""
    taken, stems = [], {}
    saved = {row["clip"]:json.loads(row["data"]) for row in db.execute(
        "SELECT publishing.clip,publishing.data FROM publishing JOIN clips ON clips.id=publishing.clip WHERE clips.project=?",(project["id"],))}
    for row in db.execute("SELECT id,edit FROM clips WHERE project=? ORDER BY rowid",(project["id"],)):
        data = saved.get(row["id"])
        stem = package.unique_stem(package.safe_stem(title_for(data,json.loads(row["edit"]),project)),taken)
        taken.append(stem)
        stems[row["id"]] = stem
    return stems


def stem_for(db, clip, project, data=None):
    """The stem every file of this clip's package carries: the owner's own name when set, else the default."""
    data = data if data is not None else stored(db,clip)
    custom = package.safe_stem(data.get("filename") or "",fallback="") if data.get("filename") else ""
    return custom or default_stems(db,project)[clip["id"]]


def download_headers(key):
    """Content-Disposition for a standalone MP4 download, named like the publishing package (PUB-006)."""
    with database() as db:
        clip, project = clip_and_project(db,key)
        return {"Content-Disposition":package.content_disposition(stem_for(db,clip,project)+".mp4")}


# ------------------------------------------------------------------------------------------------------------- state

def provider_state():
    """Whether text can be generated now, read from local state only (no probe, no request)."""
    if os.getenv("CLIPR_STUDIO_PUBLISHING_ANSWERS"):
        return dict(ready=True,detail="Saved answers (test)")
    from .__main__ import gemini_status
    ready, detail = gemini_status()
    if not ready:
        return dict(ready=False,detail=detail)
    from engine.provider_health import snapshot
    state = snapshot("highlights")
    return dict(ready=bool(state["ready"]),detail="" if state["ready"] else state["detail"])


def work_folder(clip):
    return root()/"publishing"/clip["id"]


def media_version(clip):
    return clip["media"].split("/")[0] if clip["media"] else None


def state(db, key):
    clip, project = clip_and_project(db,key)
    # The job is read before the package (PUB-009). The two reads are separate snapshots with a probe of the export
    # between them, and the worker writes the text and "completed" together. Read in this order, a reply can show a
    # job still running beside its finished text (the page asks once more), never a completed job without its text.
    job = db.execute("SELECT id,state,stage,detail,payload,created FROM jobs WHERE project=? AND kind=? ORDER BY created DESC LIMIT 5",(project["id"],KIND)).fetchall()
    job = next((item for item in job if json.loads(item["payload"]).get("clip")==key),None)
    data = stored(db,clip)
    profile = brand(db,data.get("brand"))
    details = context(db,clip,project,profile,data.get("sourceChannel") or "")
    timeline = json.loads(clip["edit"])
    path = media_file(clip)
    export = None
    if path:
        from engine.media import probe
        try:
            facts = probe(path)
            export = dict(width=facts.get("width"),height=facts.get("height"),durationSeconds=facts.get("duration"),bytes=path.stat().st_size)
        except (ValueError,OSError):
            export = dict(bytes=path.stat().st_size)
    generated = data.get("generated")
    has_text = any(item["text"] for item in details["segments"])
    stale = bool(generated and generated.get("contentKey")!=metadata.content_key(details))
    picture = data.get("thumbnail")
    default = default_stems(db,project)[key]
    local_only = _local_only(project)
    return dict(clip=key,project=project["id"],title=timeline.get("title") or "",revision=clip["revision"],kind=details["kind"],
                durationSeconds=details["durationSeconds"],hasMedia=bool(path),mediaVersion=media_version(clip),export=export,
                package=data,brandProfile=profile,
                stale=dict(metadata=stale,reason="The clip's kept parts or its words changed after this text was written. "
                                               "Your text is kept; generate again when you want it to match." if stale else "",
                           thumbnail=bool(picture and picture.get("media")!=media_version(clip))),
                job=dict(id=job["id"],state=job["state"],stage=job["stage"],detail=job["detail"],created=job["created"]) if job else None,
                provider=provider_state(),hasText=has_text,
                canGenerate=dict(ok=has_text and not local_only,
                                 reason="" if has_text and not local_only else LOCAL_REASON if local_only else
                                 "This clip has no captions and the project has no transcript, so there is nothing to write from."),
                filename=dict(stem=stem_for(db,clip,project,data),default=default,custom=data.get("filename") or ""),
                source=details["source"],hasThumbnail=bool(picture and (work_folder(clip)/"thumbnail.jpg").is_file()),
                hasCaptions=bool(package.srt(rendered_plan(clip) or {})) if path else False)


LOCAL_REASON = "This project is marked local only, so its words are not sent to Google. Write the text yourself."


def _local_only(project):
    from .external_processing import LOCAL_ONLY_VIDEO
    return project["video"]==LOCAL_ONLY_VIDEO


# ------------------------------------------------------------------------------------------------------------ routes

@router.get("/publishing/options")
def options():
    return dict(platforms=[dict(id=key,**value) for key,value in metadata.PLATFORMS.items()],
                languages=[dict(id=key,label=value) for key,value in metadata.LANGUAGES.items()],fonts=thumbnail.fonts())


@router.get("/publishing/brands")
def list_brands():
    with database() as db:
        return {"brands":brands(db)}


@router.post("/publishing/brands",status_code=201)
def create_brand(body: Brand):
    with database() as db:
        brands(db)
        return save_brand(db,uuid4().hex[:12],body)


@router.put("/publishing/brands/{identifier}")
def update_brand(identifier: str, body: Brand):
    with database() as db:
        if not any(item["id"]==identifier for item in brands(db)):
            raise HTTPException(404,"Record not found")
        return save_brand(db,identifier,body)


@router.delete("/publishing/brands/{identifier}")
def delete_brand(identifier: str):
    with database() as db:
        if not any(item["id"]==identifier for item in brands(db)):
            raise HTTPException(404,"Record not found")
        db.execute("DELETE FROM brand_profiles WHERE id=?",(identifier,))
    logo_path(identifier).unlink(missing_ok=True)
    return {"deleted":True}


@router.post("/publishing/brands/{identifier}/logo")
async def upload_logo(identifier: str, file: UploadFile = File(...)):
    with database() as db:
        if not any(item["id"]==identifier for item in brands(db)):
            raise HTTPException(404,"Record not found")
    content = await file.read(LOGO_BYTES+1)
    if len(content)>LOGO_BYTES or not content.startswith(b"\x89PNG\r\n\x1a\n"):
        raise HTTPException(422,"The logo must be a PNG file of 2 MB or less")
    path = logo_path(identifier)
    path.parent.mkdir(parents=True,exist_ok=True)
    staged = path.with_suffix(".tmp")
    staged.write_bytes(content)
    staged.replace(path)
    return {"hasLogo":True}


@router.get("/publishing/brands/{identifier}/logo")
def read_logo(identifier: str):
    path = logo_path(package.safe_stem(identifier))
    if not path.is_file():
        raise HTTPException(404,"No logo")
    return FileResponse(path,media_type="image/png",headers={"Cache-Control":"no-store"})


@router.delete("/publishing/brands/{identifier}/logo")
def delete_logo(identifier: str):
    logo_path(package.safe_stem(identifier)).unlink(missing_ok=True)
    return {"hasLogo":False}


@router.get("/clips/{key}/publishing")
def read(key: str):
    with database() as db:
        return state(db,key)


@router.put("/clips/{key}/publishing")
def save(key: str, body: Save):
    """Save the owner's choices and text. A text field that differs from what is stored is marked as edited by the
    owner, which protects it from a later generation. Nothing here touches the clip, its revision or its export."""
    with database() as db:
        clip, project = clip_and_project(db,key)
        data = stored(db,clip)
        for name in ("platform","language","selectedTitle","sourceChannel"):
            if getattr(body,name) is not None:
                data[name] = getattr(body,name)
        if body.brand is not None:
            data["brand"] = brand(db,body.brand)["id"]
        if body.filename is not None:
            data["filename"] = package.safe_stem(body.filename,fallback="") if body.filename.strip() else ""
        if body.fields is not None:
            limits = metadata.PLATFORMS[data["platform"]]
            for name,value in body.fields.model_dump(exclude_none=True).items():
                if name=="titles" and any(len(title)>limits["titleMax"] for title in value):
                    raise HTTPException(422,f"A {limits['label']} title can be {limits['titleMax']} characters at most")
                if name=="tags" and len(",".join(value))>limits["tagsMaxChars"]:
                    raise HTTPException(422,f"Tags can be {limits['tagsMaxChars']} characters in total, commas included")
                if name=="description" and len(value)>limits["descriptionMax"]:
                    raise HTTPException(422,f"The description can be {limits['descriptionMax']} characters at most")
                if name=="pinnedComment" and len(value)>limits["pinnedCommentMax"]:
                    raise HTTPException(422,f"The pinned comment can be {limits['pinnedCommentMax']} characters at most")
                if name=="hashtags" and len(value)>limits["hashtagsMax"]:
                    raise HTTPException(422,f"Use {limits['hashtagsMax']} hashtags at most")
                if name=="thumbnailHeadlines" and any(len(item)>limits["headlineMax"] for item in value):
                    raise HTTPException(422,f"A thumbnail headline can be {limits['headlineMax']} characters at most")
                if value!=data["fields"].get(name):
                    data["fields"][name] = value
                    if name not in data["edited"]:
                        data["edited"].append(name)
        if (body.sourceChannel is not None or body.brand is not None) and "attribution" not in data["edited"]:
            # The credit line is written by code from the source details, so it follows them without a new request.
            profile = brand(db,data.get("brand"))
            data["fields"]["attribution"] = metadata.attribution(context(db,clip,project,profile,data.get("sourceChannel") or ""))[0]
        keep(db,clip,data)
        return state(db,key)


@router.post("/clips/{key}/publishing/generate",status_code=202)
def generate(key: str, body: Generate):
    """Queue one request that writes the text. The clip's words are read now and travel in the job, so the request
    describes the edit as it was when the owner asked."""
    import sqlite3
    with database() as db:
        clip, project = clip_and_project(db,key)
        if body.consent is not True:
            raise HTTPException(422,"Confirm that this clip's words may be sent to Google to write the text")
        if _local_only(project):
            raise HTTPException(403,LOCAL_REASON)
        data = stored(db,clip)
        for name in ("language","platform"):
            if getattr(body,name) is not None:
                data[name] = getattr(body,name)
        profile = brand(db,body.brand if body.brand is not None else data.get("brand"))
        data["brand"] = profile["id"]
        details = context(db,clip,project,profile,data.get("sourceChannel") or "")
        if not any(item["text"] for item in details["segments"]):
            raise HTTPException(409,"This clip has no captions and the project has no transcript, so there is nothing to write from.")
        status = provider_state()
        if not status["ready"]:
            raise HTTPException(409,"Gemini is not available: "+status["detail"])
        keep(db,clip,data)
        try:
            return {"job":enqueue(db,project["id"],KIND,dict(clip=key,revision=clip["revision"],language=data["language"],platform=data["platform"],
                                                               brand=profile["id"],replaceEdited=body.replaceEdited,fresh=body.fresh,context=details))}
        except sqlite3.IntegrityError:
            raise HTTPException(409,"Text is already being written for a clip of this project. Wait for it to finish.")


def run(job):
    """Worker side of `generate`. One provider request at most; a saved answer for the same edit, language, platform
    and brand is reused without one. Failures are recorded as sentences the owner can act on."""
    from engine import routing
    payload = json.loads(job["payload"])
    key = job["id"]
    with database() as db:
        if db.execute("SELECT state FROM jobs WHERE id=?",(key,)).fetchone()[0]=="cancelling":
            transition(db,key,"cancelled","cancelled")
            return
    try:
        if payload.get("fresh") and job["attempt"]==1 and not os.getenv("CLIPR_STUDIO_PUBLISHING_ANSWERS"):
            router = routing.Router()             # the owner asked for new wording: drop the saved answer for this edit
            try:
                with router.db:
                    router.db.execute("DELETE FROM results WHERE key=?",(metadata.cache_key(payload["context"],payload["language"],payload["platform"]),))
            finally:
                router.db.close()
        result = metadata.generate(payload["context"],language=payload["language"],platform=payload["platform"])
    except routing.Deferred as exc:
        from .store import defer
        with database() as db:
            if getattr(exc,"automatic",True):
                defer(db,key,max(time.time()+1,float(exc.until or time.time()+60)),str(exc) or "Waiting for Gemini quota")
            else:
                transition(db,key,"failed","failed",str(exc) or "Gemini is paused. Try again later.")
        return
    except ValueError as exc:                 # provider failures and unusable answers are ValueErrors with a reason
        reason = exc.args[0] if exc.args else ""
        if isinstance(reason,dict):
            from .worker import explain
            reason = explain(reason)
        with database() as db:
            transition(db,key,"failed","failed",str(reason) or "The text could not be written. Try again.")
        return
    with database() as db:
        clip = db.execute("SELECT * FROM clips WHERE id=?",(payload["clip"],)).fetchone()
        if clip is None:
            transition(db,key,"failed","failed","The clip was deleted before its text was written")
            return
        if db.execute("SELECT state FROM jobs WHERE id=?",(key,)).fetchone()[0]=="cancelling":
            transition(db,key,"cancelled","cancelled")
            return
        data = stored(db,clip)
        kept = apply_generated(data,dict(result,revision=payload["revision"],language=payload["language"],platform=payload["platform"],
                                         brand=payload["brand"]),payload.get("replaceEdited"))
        keep(db,clip,data)
        usage = result.get("usage") or {}
        detail = ("Reused saved text for this edit · no request" if result.get("cacheHit") else
                  f"{usage.get('total',0)} tokens · {result.get('seconds',0):.1f} s")
        if kept:
            detail += f" · kept your edits to {len(kept)} field{'s' if len(kept)!=1 else ''}"
        if result.get("warnings"):
            detail += f" · {len(result['warnings'])} thing{'s' if len(result['warnings'])!=1 else ''} to check"
        transition(db,key,"completed","completed",detail)
    return True


# -------------------------------------------------------------------------------------------------------- thumbnails

def cut_times(clip):
    """Output seconds where the exported video cuts between kept parts; frames next to a cut make poor thumbnails."""
    timeline = json.loads(clip["edit"])
    times, at = [], 0.0
    for part in timeline.get("segments") or []:
        at += (float(part["endSeconds"])-float(part["startSeconds"]))/float(part.get("playbackSpeed") or 1)
        times.append(round(at,3))
    return times[:-1]


def frames_for(clip):
    path = media_file(clip)
    if not path:
        raise HTTPException(409,"Export the clip first. A thumbnail is a frame of the exported video.")
    folder = work_folder(clip)/"frames"/media_version(clip)
    listing = folder/"frames.json"
    if listing.is_file():
        return path, folder, json.loads(listing.read_text(encoding="utf-8"))
    found = thumbnail.candidate_frames(path,avoid=cut_times(clip))
    shutil.rmtree(work_folder(clip)/"frames",ignore_errors=True)       # frames of an older export are of no use
    folder.mkdir(parents=True,exist_ok=True)
    for index,frame in enumerate(found):
        thumbnail.frame_jpeg(path,frame["seconds"],folder/f"{index}.jpg",width=360)
    staged = listing.with_suffix(".tmp")
    staged.write_text(json.dumps(found),encoding="utf-8")
    staged.replace(listing)
    return path, folder, found


@router.get("/clips/{key}/publishing/frames")
def frames(key: str):
    with database() as db:
        clip, _ = clip_and_project(db,key)
    _, _, found = frames_for(clip)
    return {"mediaVersion":media_version(clip),"frames":[dict(frame,index=index) for index,frame in enumerate(found)]}


@router.get("/clips/{key}/publishing/frames/{index}")
def frame(key: str, index: int):
    with database() as db:
        clip, _ = clip_and_project(db,key)
    _, folder, found = frames_for(clip)
    if not 0<=index<len(found):
        raise HTTPException(404,"No such frame")
    return FileResponse(folder/f"{index}.jpg",media_type="image/jpeg",headers={"Cache-Control":"no-store"})


@router.post("/clips/{key}/publishing/thumbnail")
def make_thumbnail(key: str, body: Thumbnail):
    with database() as db:
        clip, _ = clip_and_project(db,key)
        data = stored(db,clip)
        profile = brand(db,data.get("brand"))
    path = media_file(clip)
    if not path:
        raise HTTPException(409,"Export the clip first. A thumbnail is a frame of the exported video.")
    style = (body.style.model_dump() if body.style else dict(profile.get("thumbnail") or {}))
    if not style.get("font"):
        style.pop("font",None)
    logo = logo_path(profile["id"]) if profile.get("id") and logo_path(profile["id"]).is_file() else None
    target = work_folder(clip)/"thumbnail.jpg"
    target.parent.mkdir(parents=True,exist_ok=True)
    try:
        thumbnail.render(path,body.frameSeconds,target,headline=body.headline,style=style,logo=logo)
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from exc
    with database() as db:
        clip, _ = clip_and_project(db,key)
        data = stored(db,clip)
        data["thumbnail"] = dict(frameSeconds=body.frameSeconds,headline=body.headline,style=body.style.model_dump() if body.style else None,
                                 media=media_version(clip),at=time.time())
        keep(db,clip,data)
        return state(db,key)


@router.get("/clips/{key}/publishing/thumbnail")
def read_thumbnail(key: str, download: bool = False):
    with database() as db:
        clip, project = clip_and_project(db,key)
        stem = stem_for(db,clip,project)
    path = work_folder(clip)/"thumbnail.jpg"
    if not path.is_file():
        raise HTTPException(404,"No thumbnail yet")
    headers = {"Cache-Control":"no-store"}
    if download:
        headers["Content-Disposition"] = package.content_disposition(stem+".jpg")
    return FileResponse(path,media_type="image/jpeg",headers=headers)


# ----------------------------------------------------------------------------------------------------------- package

def export_folder():
    """Where "Save to a folder" writes. `CLIPR_EXPORT_DIR` when set, else Studio's own exports folder."""
    return Path(os.getenv("CLIPR_EXPORT_DIR") or root()/"exports")


def document(db, clip, project, data, details):
    limits = metadata.PLATFORMS[data["platform"]]
    generated = data.get("generated")
    return dict(clip=dict(id=clip["id"],title=json.loads(clip["edit"]).get("title") or "",revision=clip["revision"],
                          durationSeconds=details["durationSeconds"],kind=details["kind"]),
                platform=data["platform"],platformLabel=limits["label"],language=data["language"],
                fields=dict(data["fields"],selectedTitle=data.get("selectedTitle",0)),editedByOwner=list(data.get("edited") or []),
                source=details["source"],brand=dict(id=details["brand"].get("id"),channelName=details["brand"].get("channelName")),
                generated=generated,warnings=list((generated or {}).get("warnings") or []),
                stale=bool(generated and generated.get("contentKey")!=metadata.content_key(details)),files={})


@router.post("/clips/{key}/publishing/package")
def build_package(key: str, body: Package):
    """Assemble the package around the MP4 that is already exported. The video is copied as it is; nothing is
    rendered, and a clip whose export is missing is refused rather than exported behind the owner's back."""
    with database() as db:
        clip, project = clip_and_project(db,key)
        data = stored(db,clip)
        profile = brand(db,data.get("brand"))
        details = context(db,clip,project,profile,data.get("sourceChannel") or "")
        stem = stem_for(db,clip,project,data)
        record = document(db,clip,project,data,details)
    video = media_file(clip)
    if not video:
        raise HTTPException(409,"Export the clip first. The package uses the exported MP4 as it is.")
    picture = work_folder(clip)/"thumbnail.jpg"
    captions = package.srt(rendered_plan(clip) or {})
    archive = body.format=="zip"
    if archive:
        destination = work_folder(clip)/"packages"
        shutil.rmtree(destination,ignore_errors=True)       # Studio's own copy for the download; the browser names the saved file
    else:
        destination = export_folder()
    destination.mkdir(parents=True,exist_ok=True)
    try:
        built = package.build(destination,stem,video=video,thumbnail=picture if picture.is_file() else None,captions=captions,
                              document=record,archive=archive)
    except ValueError as exc:
        raise HTTPException(409,str(exc)) from exc
    result = dict(format=body.format,stem=built["stem"],files=built["files"],bytes=built["bytes"])
    if archive:
        result["url"] = f"/api/clips/{key}/publishing/package/download"
        result["name"] = Path(built["path"]).name
    else:
        result["folder"] = built["path"]
    return result


@router.get("/clips/{key}/publishing/package/download")
def download_package(key: str):
    with database() as db:
        clip, _ = clip_and_project(db,key)
    found = sorted((work_folder(clip)/"packages").glob("*.zip"))
    if not found:
        raise HTTPException(404,"Build the package first")
    return FileResponse(found[-1],media_type="application/zip",
                        headers={"Cache-Control":"no-store","Content-Disposition":package.content_disposition(found[-1].name)})


@router.post("/clips/{key}/publishing/package/reveal")
def reveal_package(key: str, body: dict):
    """Show a folder package in the file manager. Only folders inside the export folder are accepted."""
    from .api import reveal_path
    with database() as db:
        clip_and_project(db,key)
    base = export_folder().resolve()
    target = Path(str(body.get("folder") or "")).resolve()
    if base not in target.parents or not target.is_dir():
        raise HTTPException(404,"Package folder not found")
    return reveal_path(target)


def forget(db, project):
    """Rows and files of a project that is being deleted."""
    clips = [row["id"] for row in db.execute("SELECT id FROM clips WHERE project=?",(project,))]
    db.execute("DELETE FROM publishing WHERE clip IN (SELECT id FROM clips WHERE project=?)",(project,))
    return [root()/"publishing"/clip for clip in clips]
