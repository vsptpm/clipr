"""Caption-first project processing, from source transcripts to editable exports."""
import json
import os
import time
from contextlib import closing
from pathlib import Path
from uuid import uuid4

from . import caption_screens, group_framing
from .caption_styles import settings as caption_settings
from .captions import CaptionProvider, choose, language_tag, project
from .media import probe, render, rendered_streams
from .reframe import track_faces
from .metrics import evaluate, peak_memory, ResourceSampler
from .providers import Cache, SherpaCaptionProvider, SubtitleFileProvider, WhisperCaptionProvider, WordAlignmentProvider, YouTubeCaptionProvider
from .selection import analysis_input, select
from .timeline import END_SLACK, seconds, validate
from .story import source_annotations, timecode
from .youtube import VIDEO_ID
from .routing import Deferred, Router, digest
from .workspace import workspace
from .providers import file_id


def automatic_framing(source, meta, clip, framing="auto", fallback="fit"):
    """The layout Automatic (or Follow one face) resolves to for one clip or story segment, decided exactly as the
    export decides it: a face-following crop, a two-subject split, a per-shot group crop (RFM-006/008), or the whole
    picture when nothing can be cropped safely. Returns (framing, warning or None, group-framing report or None).
    Used by the export and, read-only, by the editor's layout preview (UIX-029)."""
    split = {} if framing=="auto" else None
    # Follow one face keeps the face wherever there is one and shows the whole picture elsewhere (RFM-016). Automatic
    # still needs the face throughout, because it has the split and per-shot group layouts to try first.
    gaps = [] if framing=="track" else None
    points,warning = track_faces(source,meta,clip,two_subjects=split,gaps=gaps)
    if points:
        planned = dict(mode="track",keyframes=points)
        if gaps:
            planned["fitRanges"] = gaps
        return planned,warning,None
    if split:
        return split,None,None
    report = None
    if framing=="auto":
        grouped,report = group_framing.frame(source,meta,clip)
        if grouped:
            return grouped,None,report
    # Automatic layout uses the blurred surround rather than black bars (RFM-008).
    return dict(mode=fallback),warning,report


def arguments(cmd):
    cmd.add_argument("--input", required=True, type=Path)
    cmd.add_argument("--timeline",type=Path,required=True,help="Reviewed clip timeline. Explicit caption lists preserve manual edits.")
    cmd.add_argument("--confirm-rights",action="store_true",required=True)
    cmd.add_argument("--language",type=language_tag,required=True)
    for option in ("--subtitles","--auto-subtitles"):
        cmd.add_argument(option,nargs=2,metavar=("LANG","FILE"),action="append",default=[])
    cmd.add_argument("--youtube-id")
    cmd.add_argument("--whisper-model",type=Path)
    cmd.add_argument("--speech-backend",choices=("faster-whisper","sherpa-int8"),default="faster-whisper",
                     help="sherpa-int8 is the opt-in experimental Malayalam backend; --whisper-model then names its folder")
    cmd.add_argument("--align-model",type=Path)
    cmd.add_argument("--framing",choices=("center","fit","track","split","auto","full-frame"),default=None)
    cmd.add_argument("--tracking-fallback",choices=("center","fit"),default="center")
    cmd.add_argument("--normalise-audio",action="store_true")
    cmd.add_argument("--reference",type=Path)
    cmd.add_argument("--min-coverage",type=float,default=0.6)
    cmd.add_argument("--min-duration",type=float,default=1)
    cmd.add_argument("--max-duration",type=float,default=60)
    cmd.add_argument("--output",type=Path,default=Path("exports"))
    cmd.add_argument("--cache",type=Path,default=Path("storage/transcripts/cache.sqlite3"))


def process(args):
    with ResourceSampler() as resources:
        _process(args,resources)


def _process(args,resources):
    wall, cpu = time.monotonic(), time.process_time()
    source = args.input.resolve()
    meta = probe(source)
    duration = meta["duration"]
    if not 0 < args.min_coverage <= 1:
        raise ValueError("Coverage must be in (0, 1]")
    root = args.output.resolve()
    root.mkdir(parents=True,exist_ok=True)
    job_key = getattr(args,"job_key",None)
    destination = root/f"run-{job_key or uuid4().hex}"
    if destination.is_dir():
        print(destination)
        return
    plan = json.loads(args.timeline.read_text(encoding="utf-8-sig")) if args.timeline else None
    if isinstance(plan,dict) and "sourceDurationSeconds" in plan and abs(seconds(plan["sourceDurationSeconds"])-duration)>2:
        raise ValueError("Local source duration differs from the reviewed video")
    if isinstance(plan,dict) and "youtubeId" in plan:
        identifier = plan["youtubeId"]
        if not isinstance(identifier,str) or not VIDEO_ID.fullmatch(identifier):
            raise ValueError("Invalid reviewed YouTube video identifier")
        if args.youtube_id and args.youtube_id!=identifier:
            raise ValueError("YouTube caption source differs from the approved timeline")
    stats = dict(localTranscribedSeconds=0.0, transcriptionWallSeconds=0.0,
                 geminiTokens=dict(input=0,output=0,total=0), warnings=[],renders=[])
    planned = validate(plan,duration,args.min_duration,args.max_duration,END_SLACK) if plan is not None else None
    needs_captions = planned is None or any(
        "captions" not in segment and segment.get("captionsEnabled",True)
        for clip in planned for segment in clip.get("segments",[clip])
    )
    cache = Cache(args.cache)
    with closing(cache.db), workspace("export", root=root) as tmp:
        work = Path(tmp)
        batch = work / "batch"
        batch.mkdir()
        providers: list[CaptionProvider] = []
        if needs_captions:
            for automatic, files in [(False,args.subtitles),(True,args.auto_subtitles)]:
                for lang,path in files:
                    providers.append(SubtitleFileProvider(Path(path),lang,automatic,cache))
            if args.youtube_id:
                providers.append(YouTubeCaptionProvider(args.youtube_id,args.language,cache,stats["warnings"]))
        tracks = []
        for provider in providers:
            try:
                tracks.extend(provider.tracks(0,duration))
            except (ValueError,OSError) as exc:
                stats["warnings"].append(str(exc))
        if args.timeline:
            stats["analysisInput"] = "supplied-timeline"
        else:
            best = choose(tracks,args.language,0,duration,args.min_coverage)
            mode, transcript = analysis_input(best,duration,args.visual_context)
            stats["analysisInput"] = mode
            try:
                plan = select(source,duration,mode,transcript,args.min_duration,args.max_duration,cache,stats,args.clips)
            except Deferred as exc:
                payload = {name:value for name,value in vars(args).items() if name!="job_key"}
                for name,value in payload.items():
                    if isinstance(value,Path):
                        payload[name] = str(value.resolve())
                for name in ("subtitles","auto_subtitles"):
                    payload[name] = [[lang,str(Path(path).resolve())] for lang,path in payload[name]]
                payload["fingerprints"] = [file_id(source)] + [file_id(Path(path)) for name in ("subtitles","auto_subtitles")
                                                               for _,path in payload[name] if Path(path).is_file()]
                key = job_key or digest(payload)
                router = Router()
                with closing(router.db):
                    router.enqueue(key,payload,exc)
                raise Deferred(f"Project queued ({key[:12]}): {exc}",exc.until) from None
        clips = planned if planned is not None else validate(plan,duration,args.min_duration,args.max_duration,END_SLACK)
        if getattr(args,"speech_backend","faster-whisper")=="sherpa-int8" and args.whisper_model:
            whisper = SherpaCaptionProvider(source,args.whisper_model,work,cache,stats)
            stats["speechBackend"] = "sherpa-int8 (experimental, segment timing, no word times)"
        else:
            whisper = WhisperCaptionProvider(source,args.whisper_model,args.language,work,cache,stats)
        aligner = WordAlignmentProvider(source,args.align_model,work,cache)
        reused = eligible = 0

        def caption_clip(c, label):
            nonlocal reused, eligible
            a,b = c["startSeconds"],c["endSeconds"]
            generated = "captions" not in c
            if generated:
                eligible += 1
                track = choose(tracks,args.language,a,b,args.min_coverage)
                if track:
                    reused += 1
                elif args.whisper_model and meta["hasAudio"]:
                    track = next(iter(whisper.tracks(a,b)),None)
                    if track and not project(track,a,b):
                        track = None
                if track is None:
                    # Partial captions still have editorial value.
                    track = choose(tracks,args.language,a,b,0)
                    stats["warnings"].append(f"{label} needs caption review")
                c["captions"] = project(track,a,b) if track else []
            for cap in c["captions"]:
                if args.align_model and meta["hasAudio"] and cap.get("textMode","verbatim")=="verbatim":
                    cap["words"] = aligner.align(cap,a,args.language)
                    if not cap["words"]:
                        stats["warnings"].append(f"{label} has an unaligned cue")
            if generated and os.getenv("CLIPR_CAPTION_SCREENS","1")!="0":
                # Captions the user wrote or corrected are left exactly as saved. Generated cues are cut to two-line screens.
                c["captions"] = caption_screens.hold(caption_screens.shape(caption_screens.join(c["captions"]),caption_settings(c.get("captionAppearance"))["size"]))

        def frame_clip(c, label, story=False):
            if getattr(args,"normalise_audio",False):
                c["normaliseAudio"] = True
            framing = getattr(args,"framing",None)
            if "sourceVideoId" in c and not framing:
                selected = c.get("framing",{})
                if selected.get("mode") in ("track","auto") and not selected.get("keyframes"):
                    framing = selected["mode"]
            tracking_started = time.monotonic()
            if framing in ("track","auto"):
                planned,warning,report = automatic_framing(source,meta,c,framing,
                                                           "fit" if "sourceVideoId" in c else args.tracking_fallback)
                if report is not None:
                    stats.setdefault("groupFraming",[]).append(dict(report,clip=label,applied=planned.get("mode")=="track"))
                c["framing"] = planned
                if warning:
                    stats["warnings"].append(f"{label}: {warning}")
            elif framing:
                c["framing"] = dict(mode=framing)
            return time.monotonic()-tracking_started if framing in ("track","auto") else 0

        for i,c in enumerate(clips,1):
            story = "segments" in c
            tracking_seconds = 0
            preparation_started = time.monotonic()
            for segment in c["segments"] if story else [c]:
                if story:
                    label = f"Clip {i} segment {segment['id']}"
                    if "captions" not in segment and segment.get("captionsEnabled",True):
                        temporary = {key:segment[key] for key in ("startSeconds","endSeconds")}
                        caption_clip(temporary,label)
                        segment["captions"] = source_annotations(temporary["captions"],segment["startSeconds"])
                    original_keys = segment.get("framing",{}).get("keyframes")
                    tracking_seconds += frame_clip(segment,label,story=True)
                    if not original_keys and (points := segment.get("framing",{}).get("keyframes")):
                        segment["framing"]["keyframes"] = [
                            [float(timecode(segment["startSeconds"])+timecode(at)),centre] for at,centre in points
                        ]
                else:
                    caption_clip(c,f"Clip {i}")
                    tracking_seconds = frame_clip(c,f"Clip {i}")
            validate(plan,duration,args.min_duration,args.max_duration,END_SLACK)
            preparation_seconds = time.monotonic()-preparation_started
            output = batch/f"clip-{i:02}.mp4"
            render_work = work/f"render-{i:02}"
            render_work.mkdir()
            render_started = time.monotonic()
            details = render(source,meta,c,output,render_work) or {}
            if not story:
                details["temporaryBytes"] = sum(path.stat().st_size for path in render_work.rglob("*") if path.is_file())
            render_seconds = time.monotonic()-render_started
            item = details.pop("streamStats") if story else rendered_streams(output)
            level = details.get("loudness")
            if level and level.get("withinGate") is False:
                stats["warnings"].append(f"Clip {i}: normalised audio measures {level['integratedLufs']:.1f} LUFS with a true peak of "
                                         f"{level['truePeakDbfs']:.1f} dBFS, outside -16 LUFS within 1 LU and -1.5 dBTP")
            elif level and "withinGate" not in level:
                stats["warnings"].append(f"Clip {i}: the audio is silent and was not normalised")
            if story:
                c["mapping"] = details["mapping"]
            points = (c.get("framing") or {}).get("keyframes",[])
            # Steps under 0.05 s are deliberate jumps at picture cuts (group framing), not camera movement.
            speed = [abs(y-x)/(b-a) for (a,x),(b,y) in zip(points,points[1:]) if b-a>=0.05]
            stats["renders"].append(dict(item,**details,framing="per-segment" if story else (c.get("framing") or {}).get("mode","center"),
                                         renderSeconds=render_seconds,trackingSeconds=tracking_seconds,
                                         preparationSeconds=preparation_seconds,
                                         maxNormalisedCropSpeed=max(speed,default=None)))
        stats.update(reusedClips=reused,eligibleClips=eligible,captionReuseRate=reused/eligible if eligible else None,
                     quality=evaluate(clips,json.loads(args.reference.read_text(encoding="utf-8-sig")))
                     if args.reference and all("segments" not in clip for clip in clips) else None,
                     elapsedSeconds=time.monotonic()-wall,pythonCpuSeconds=time.process_time()-cpu,
                     pythonPeakRssBytes=peak_memory())
        stats["sampledTreeCpuSeconds"] = sum(resources.cpu.values()) if resources.peak else None
        stats["sampledMeanCpuPercentOfOneCore"] = (
            100*stats["sampledTreeCpuSeconds"]/stats["elapsedSeconds"] if resources.peak else None)
        stats["sampledTreePeakRssBytes"] = resources.peak or None
        (batch/"timeline.json").write_text(json.dumps(plan,ensure_ascii=False,indent=2),encoding="utf-8")
        (batch/"report.json").write_text(json.dumps(stats,indent=2),encoding="utf-8")
        batch.rename(destination)
    print(destination)
