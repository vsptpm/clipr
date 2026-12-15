import json
import os
import re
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


def download_staging(project):
    """Where a project's partial YouTube download is kept between runs, so a stopped transfer can continue (SRC-006)."""
    return root()/"downloads"/project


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
        CREATE TABLE IF NOT EXISTS clip_feedback (
          clip TEXT PRIMARY KEY REFERENCES clips(id), reasons TEXT NOT NULL, note TEXT, at REAL NOT NULL
        );
        CREATE TABLE IF NOT EXISTS job_schedule (
          job TEXT PRIMARY KEY REFERENCES jobs(id), due REAL NOT NULL
        );
        CREATE TABLE IF NOT EXISTS layout_plans (
          project TEXT NOT NULL REFERENCES projects(id), source TEXT NOT NULL, revision TEXT NOT NULL,
          story INTEGER NOT NULL, start_seconds REAL NOT NULL, end_seconds REAL NOT NULL, plan TEXT NOT NULL, at REAL NOT NULL,
          PRIMARY KEY (project, source, revision, story, start_seconds, end_seconds)
        );
        CREATE TABLE IF NOT EXISTS export_outdated (
          clip TEXT PRIMARY KEY, media TEXT NOT NULL, reason TEXT NOT NULL, at REAL NOT NULL
        );
        CREATE TABLE IF NOT EXISTS project_links (
          project TEXT PRIMARY KEY, url TEXT NOT NULL, at REAL NOT NULL
        );
        CREATE TABLE IF NOT EXISTS export_identity (
          clip TEXT PRIMARY KEY, media TEXT NOT NULL, environment TEXT, release TEXT, revision TEXT, code TEXT NOT NULL,
          root TEXT NOT NULL, python TEXT NOT NULL, at REAL NOT NULL
        );
        CREATE UNIQUE INDEX IF NOT EXISTS one_live_job
          ON jobs(project,kind) WHERE state IN ('queued','running','cancelling');
        CREATE TABLE IF NOT EXISTS publishing (clip TEXT PRIMARY KEY, data TEXT NOT NULL, updated REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS brand_profiles (id TEXT PRIMARY KEY, data TEXT NOT NULL, updated REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS publishing_state (key TEXT PRIMARY KEY, value TEXT NOT NULL);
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


def speech_backend(config):
    """The local recogniser Studio uses for this project's language, or why there is none (LNG-001, CAP-012).

    English uses Whisper Small as before. Malayalam and Mixed use the experimental Sherpa INT8 backend only when the
    owner has opted in by setting CLIPR_STUDIO_SHERPA_MODEL to the pinned artifacts; it is never a default.
    CLIPR_STUDIO_WHISPER_MODEL, when set, still names one Whisper model for every language, as it always has.
    """
    from engine.language import NAMES, UNDETERMINED, base, legacy_choice
    from engine import sherpa_backend
    language, choice = config.get("language","en"), legacy_choice(config)
    if base(language)==UNDETERMINED:
        return dict(backend=None,model=None,experimental=False,available=False,
                    reason="The spoken language is undetermined. Choose it under Language before recognising speech.")
    whisper = speech_model(language)
    malayalam = base(language)=="ml" or choice=="mixed"
    if malayalam and not os.getenv("CLIPR_STUDIO_WHISPER_MODEL"):
        state = sherpa_backend.status()
        if state["available"]:
            note = ("Experimental Malayalam recognition: captions are timed per speech region, without word highlighting, "
                    "and are not independently validated on conversational speech.")
            if choice=="mixed":
                note += " English words in mixed speech are usually missed or written in Malayalam script."
            return dict(backend="sherpa-int8",model=str(sherpa_backend.configured_model()),experimental=True,
                        available=True,reason=note)
        return dict(backend=None,model=None,experimental=True,available=False,missing=state["missing"],
                    reason="No Malayalam recogniser is available here: "+"; ".join(state["missing"])+". "+state["requirements"])
    if whisper:
        return dict(backend="faster-whisper",model=whisper,experimental=False,available=True,
                    reason=f"Local Whisper recognition for {NAMES.get(base(language),language)}.")
    return dict(backend=None,model=None,experimental=False,available=False,
                reason=f"No local speech model is installed for {NAMES.get(base(language),language)}.")


def speech_arguments(config, backend_flag):
    """Command-line options that hand the chosen recogniser to an engine command."""
    chosen = speech_backend(config)
    if not chosen["available"]:
        return []
    arguments = ["--whisper-model",chosen["model"]]
    if chosen["backend"]=="sherpa-int8":
        arguments += [backend_flag,"sherpa-int8"]
    return arguments


def selection_summary(analysis, requested):
    """Where requested recommendations went: nominated by the provider, rejected by local validation, or shown (EDT-006).

    Built from the saved report's last successful attempt, so it separates a provider that nominated too few from
    local rejection. Nothing is invented: counts the report does not hold are left out.
    """
    if not isinstance(analysis, dict):
        return None
    attempt = next((item for item in reversed(analysis.get("attempts") or []) if item.get("status")=="ok"), None)
    if attempt is None:
        return None
    shown, stories = len(analysis.get("clips") or []), len(analysis.get("stories") or [])
    rejected = int(attempt.get("rejectedClips") or 0)
    rejected_stories = int(attempt.get("rejectedStories") or 0)
    nominated = shown+rejected
    reasons = [str(reason)[:160] for reason in attempt.get("rejectionReasons") or []][:3]
    parts = [f"Provider nominated {nominated} of {requested} clips requested"]
    if rejected:
        parts.append(f"{rejected} rejected by local validation ({'; '.join(reasons) or 'reason not recorded'})")
    if rejected_stories:
        parts.append(f"{rejected_stories} stories rejected")
    parts.append(f"{shown} shown")
    return dict(requested=requested, nominated=nominated, rejected=rejected, shown=shown, stories=stories,
                rejectedStories=rejected_stories, reasons=reasons, shortfall=max(0, requested-shown),
                sentence=" · ".join(parts))


def caption_source(row):
    """Where an export of this project gets its captions when the clip has none of its own, in words a user can act on."""
    config = json.loads(row["config"])
    if row["subtitles"]:
        return dict(source="subtitle-file",note="")
    chosen = speech_backend(config)
    if chosen["available"]:
        note = "Captions will be recognised from the clip's sound on this computer."
        if chosen["experimental"]:
            note += " "+chosen["reason"]
        return dict(source="local-speech",note=note,backend=chosen["backend"],experimental=chosen["experimental"])
    return dict(source="none",note="No subtitle file is attached and no local speech recogniser is available for this "
                                   "language, so the export will have no captions unless you add them in the editor. "
                                   "Attach subtitles under Source assets. "+chosen["reason"])


def event(db, job, stage, detail=""):
    db.execute("INSERT INTO events(job,stage,at,detail) VALUES(?,?,?,?)",(job,stage,time.time(),detail))


TERMINAL_STAGES = ("completed","failed","cancelled")
_UNITS = re.compile(r"^([A-Za-z ]+): (\d+) of (\d+) parts")
# Download bytes against the exact total (UIX-025) and export output time against the planned length (UIX-026).
_MEASURED = re.compile(r"^([A-Za-z ]+): ([\d.]+) of ([\d.]+) (MiB|s)$")
_STAGED = re.compile(r"([\d.]+) MiB staged")
_REUSED = re.compile(r"(\d+) (?:parts? )?reused")


def job_progress(events, state, now=None):
    """What a progress bar may show for one job, measured from its stored events and nothing else (UIX-017).

    Units come only from "N of M parts" details, downloaded bytes against the exact total the downloader reported,
    or encoded output time against the planned output length. A remaining-time estimate needs two measurements of the
    current stage. Stages without a measure stay indeterminate."""
    now = time.time() if now is None else now
    events = [dict(stage=e["stage"],at=e["at"],detail=e["detail"] or "") for e in events]
    started = next((e["at"] for e in events if e["stage"] not in ("queued","waiting-for-quota")),None)
    ended = next((e["at"] for e in reversed(events) if e["stage"] in TERMINAL_STAGES),None) if state in TERMINAL_STAGES else None
    stages = []
    for e in events:
        if e["stage"] in ("queued","cancelling",*TERMINAL_STAGES):
            continue
        if not stages or stages[-1]["stage"]!=e["stage"]:
            if stages:
                stages[-1]["endedAt"] = e["at"]
            stages.append(dict(stage=e["stage"],startedAt=e["at"],endedAt=None))
    if stages and stages[-1]["endedAt"] is None and ended is not None:
        stages[-1]["endedAt"] = ended
    finish = now if ended is None else ended
    value = dict(startedAt=started,endedAt=ended,
                 elapsedSeconds=round(finish-started,1) if started is not None else None,
                 stages=stages,units=None,percent=None,stagedBytes=None,bytesPerSecond=None,
                 remainingSeconds=None,reused=None)
    current = stages[-1] if stages else None
    here = [e for e in events if current and e["stage"]==current["stage"] and e["at"]>=current["startedAt"]]
    last = next((e for e in reversed(here) if _UNITS.match(e["detail"]) or _MEASURED.match(e["detail"])),None)
    if last and (match := _UNITS.match(last["detail"])):
        done,total = int(match[2]),int(match[3])
        if total>0:
            value["units"] = dict(label=match[1].strip(),done=done,total=total,unit="parts")
            value["percent"] = round(100*min(done,total)/total,1)
            stage_seconds = finish-current["startedAt"]
            if state=="running" and 2<=done<total and stage_seconds>0:
                value["remainingSeconds"] = round(stage_seconds/done*(total-done))
    elif last and (match := _MEASURED.match(last["detail"])):
        done,total = float(match[2]),float(match[3])
        if total>0:
            unit = "MiB" if match[4]=="MiB" else "seconds"
            value["units"] = dict(label=match[1].strip(),done=min(done,total),total=total,unit=unit)
            value["percent"] = round(100*min(done,total)/total,1)
            # The rate between the first and the latest measurement of this stage, not the stage's whole time,
            # which includes preparation before the first byte or frame.
            samples = [(e["at"],float(m[2])) for e in here if (m := _MEASURED.match(e["detail"]))]
            (t0,d0),(t1,d1) = samples[0],samples[-1]
            if state=="running" and len(samples)>=2 and t1>t0 and d1>d0 and d1<total:
                value["remainingSeconds"] = round((t1-t0)/(d1-d0)*(total-d1))
    staged = [(e["at"],float(m[1])*2**20) for e in events if (m := _STAGED.search(e["detail"]))]
    staged += [(e["at"],float(m[2])*2**20) for e in events if (m := _MEASURED.match(e["detail"])) and m[4]=="MiB"]
    staged.sort()
    if staged:
        value["stagedBytes"] = round(staged[-1][1])
        if state=="running" and len(staged)>=2 and staged[-1][0]>staged[-2][0]:
            value["bytesPerSecond"] = round((staged[-1][1]-staged[-2][1])/(staged[-1][0]-staged[-2][0]))
    for e in reversed(events):
        if match := _REUSED.search(e["detail"]):
            value["reused"] = int(match[1])
            break
    return value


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



def caption_appearance(config):
    """The caption appearance new clips start with. Malayalam and mixed projects name the Malayalam caption font
    (CAP-023): Noto Sans Malayalam SemiBold when installed, and their lines are fitted by measured widths."""
    from engine import caption_metrics
    look = {"template":config.get("caption","karaoke")}
    if str(config.get("language") or "").split("-")[0]=="ml" or config.get("language_choice")=="mixed":
        look["malayalamFont"] = caption_metrics.default_font()
    return look


def caption_screens_for(cues, template="karaoke"):
    """Recognised cues cut into two-line screens before they are saved with a candidate. Saved captions count as the
    user's and are rendered exactly, so a long recogniser cue (Sherpa rows run to 12 s) would otherwise burn in as a
    wall of text. Every word is kept in order. Each screen says how its time was found: `estimated` when it is shared
    out by length (no word times), `recognised` when it comes from the recogniser's word times. Neither is a verified
    forced alignment."""
    from engine import caption_metrics, caption_screens
    from engine.caption_styles import settings as caption_settings
    # `template` is a template name or a whole caption appearance (its size and Malayalam font decide the fitting).
    try:
        style = caption_settings(dict(template) if isinstance(template,dict) else {"template":template})
    except ValueError:
        style = caption_settings({"template":template.get("template","karaoke") if isinstance(template,dict) else "karaoke"})
    screens = caption_screens.hold(caption_screens.shape(caption_screens.join(cues),style["size"],fit=caption_metrics.fit(style)))
    return [dict(cue,timing=(cue["words"][0].get("timing") or "recognised") if cue.get("words") else "estimated") for cue in screens]


# Optional reasons the owner can give when rejecting a clip (sprint 19). Kept apart from the clip's edit, so giving one
# never changes the clip, its revision or its export. Human feedback only: never written by Clipr.
REJECTION_REASONS = ("poor-opening", "poor-ending", "missing-context", "caption-issue", "framing-issue", "uninteresting", "other")


def caption_layout(timeline, candidate, template="karaoke"):
    """How the saved captions will lay out: screens, and how many need more than two lines at the clip's caption size.

    Captions saved before CAP-016 hold one recogniser row per cue (up to 12 s and 230 characters on the owner's
    Malayalam vlog). They render exactly as saved, so such a cue burns in as a block of five or more lines. `edited`
    says whether the captions differ from the ones the clip was created with: those are the user's and are only
    replaced on explicit confirmation."""
    from engine import caption_metrics, caption_screens
    from engine.caption_styles import settings as caption_settings
    screens = over = 0
    longest = 0.0
    for cut in timeline.get("segments",[timeline]):
        if cut.get("captionsEnabled",True) is False:
            continue
        # As the export does: a cut without a saved appearance is drawn with the karaoke template.
        style = (cut.get("captionAppearance") or {}).get("template","karaoke")
        try:
            look = caption_settings({**(cut.get("captionAppearance") or {}),"template":style})
        except ValueError:
            look = caption_settings({"template":style})
        cues = [cue for cue in cut.get("captions") or [] if cue.get("text") and cue.get("textMode","verbatim")!="overlay"]
        facts = caption_screens.report(cues,look["size"],fit=caption_metrics.fit(look))
        screens += facts["screens"]
        over += facts["overTwoLines"]
        longest = max([longest]+[float(cue["end"])-float(cue["start"]) for cue in cues if "end" in cue and "start" in cue])
    return dict(screens=screens,overTwoLines=over,longestSeconds=round(longest,1),
                edited=caption_baseline(timeline)!=caption_baseline(candidate))


def caption_baseline(timeline):
    """The captions as a comparable value: per cut, the cue text and times. Used to tell edited captions apart."""
    cuts = timeline.get("segments",[timeline])
    return [[(cue.get("text"),round(float(cue.get("start",0)),3),round(float(cue.get("end",0)),3))
             for cue in cut.get("captions",[])] for cut in cuts]

# Visual moments: marked by the user, or found from frames by local evidence. They need no speech.
VISUAL_ORIGINS = frozenset({"manual-visual","local-evidence"})


def visual_moment(clip):
    return isinstance(clip,dict) and (clip.get("generationOrigin") in VISUAL_ORIGINS
                                      or ("transcriptRows" in clip and clip["transcriptRows"] is None))


def silent_story(clip, video):
    """A visual moment as a one-cut story with captions off. Nothing is transcribed or burned in unless the user turns
    captions on in the editor, so silence never gets invented text. The source audio is kept as it is."""
    segment = dict(id="visual-1",sourceVideoId=video,startSeconds=clip["startSeconds"],endSeconds=clip["endSeconds"],
                   captionsEnabled=False)
    return dict({k:v for k,v in clip.items() if k!="captions"},segments=[segment],visualMoment=True)


_REVISION = []


def engine_revision():
    """The code revision new clips are built with, so the clip list can tell them apart from clips made by earlier
    versions (UIX-032). CLIPR_ENGINE_REVISION overrides it. Read from the checkout's Git files, without starting a
    process; outside a Git checkout it is None."""
    if not _REVISION:
        value = os.getenv("CLIPR_ENGINE_REVISION")
        if not value:
            from engine.runtime import release        # a release directory has no Git files: its record says (INF-020)
            value = (release() or {}).get("revision")
        if not value:
            try:
                git = Path(__file__).resolve().parent.parent/".git"
                head = (git/"HEAD").read_text().strip()
                if head.startswith("ref: "):
                    ref = head[5:]
                    loose = git/ref
                    head = loose.read_text().strip() if loose.exists() else next(
                        (line.split()[0] for line in (git/"packed-refs").read_text().splitlines()
                         if line.endswith(" "+ref)),"")
                value = head[:7] if re.fullmatch(r"[0-9a-f]{40}",head) else None
            except OSError:
                value = None
        _REVISION.append(value)
    return _REVISION[0]


def record_candidates(db, project, report):
    row = db.execute("SELECT * FROM projects WHERE id=?",(project,)).fetchone()
    if report.get("videoId")!=row["video"] or not isinstance(report.get("clips"),list):
        raise ValueError("Analysis must contain clips for this YouTube video")
    stories = report.get("stories",[])
    if not isinstance(stories,list) or any(not isinstance(story,dict) or "segments" not in story for story in stories):
        raise ValueError("Invalid story candidates")
    visual = [clip for clip in report["clips"] if visual_moment(clip) and "segments" not in clip]
    if visual:
        if any(not {"startSeconds","endSeconds"}<=set(clip) for clip in visual):
            raise ValueError("A visual moment needs a start and an end")
        report = dict(report,clips=[clip for clip in report["clips"] if clip not in visual],
                      stories=[*stories,*(silent_story(clip,row["video"]) for clip in visual)])
        stories = report["stories"]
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
    look = caption_appearance(json.loads(row["config"]))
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
        # Stamped so the list can separate clips from this engine from those made before it (UIX-032).
        candidate = dict(candidate,recordedAt=time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),engineRevision=engine_revision())
        old[key] = (identifier,candidate)
        # New clips start on Automatic layout (UIX-033). A layout already in the candidate is kept, and the editor's
        # Layout control overrides it per clip or cut. Clips saved before this are never changed.
        if "segments" in candidate:
            edit = dict(title=candidate["title"],output=candidate.get("output",{}),segments=[
                dict(segment,captionAppearance={**look,**segment.get("captionAppearance",{})},
                     framing=segment.get("framing") or {"mode":default_layout()},
                     **({"normaliseAudio":True} if normalised else {}))
                for segment in candidate["segments"]])
            edit["mapping"] = story_mapping(edit,row["duration"],row["video"]).describe()
        else:
            edit = {field:candidate[field] for field in ("title","startSeconds","endSeconds")}
            if candidate.get("transcriptGrounding") and "captions" in candidate:
                edit["captions"] = candidate["captions"]
            edit["captionAppearance"] = dict(look)
            if normalised:
                edit["normaliseAudio"] = True
            # A planner's layout suggestion stays in the candidate for reference; the clip starts on Automatic.
            edit["framing"] = candidate.get("framing") if isinstance(candidate.get("framing"),dict) else {"mode":default_layout()}
        db.execute("INSERT INTO clips VALUES(?,?,?,?,'pending',1,NULL)",
                   (identifier,project,json.dumps(candidate),json.dumps(edit)))


def default_layout():
    """The layout new clips start on: Automatic unless another is chosen in Settings (RFM-013)."""
    from .layout_batch import default_layout as chosen
    return chosen()
