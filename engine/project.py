"""Caption-first project processing, from source transcripts to editable exports."""
import json
import tempfile
import time
from contextlib import closing
from pathlib import Path
from uuid import uuid4

from .captions import CaptionProvider, choose, language_tag, project
from .media import probe, render, rendered_streams
from .reframe import track_faces
from .metrics import evaluate, peak_memory, ResourceSampler
from .providers import Cache, SubtitleFileProvider, WhisperCaptionProvider, WordAlignmentProvider, YouTubeCaptionProvider
from .selection import analysis_input, select
from .timeline import seconds, validate
from .youtube import VIDEO_ID
from .routing import Deferred, Router, digest
from .providers import file_id


def arguments(cmd):
    cmd.add_argument("--input", required=True, type=Path)
    cmd.add_argument("--timeline",type=Path,required=True,help="Reviewed clip timeline. Explicit caption lists preserve manual edits.")
    cmd.add_argument("--confirm-rights",action="store_true",required=True)
    cmd.add_argument("--language",type=language_tag,required=True)
    for option in ("--subtitles","--auto-subtitles"):
        cmd.add_argument(option,nargs=2,metavar=("LANG","FILE"),action="append",default=[])
    cmd.add_argument("--youtube-id")
    cmd.add_argument("--whisper-model",type=Path)
    cmd.add_argument("--align-model",type=Path)
    cmd.add_argument("--framing",choices=("center","fit","track","split","auto"),default=None)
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
    cache = Cache(args.cache)
    root = args.output.resolve()
    root.mkdir(parents=True,exist_ok=True)
    job_key = getattr(args,"job_key",None)
    destination = root/f"run-{job_key or uuid4().hex}"
    if destination.is_dir():
        print(destination)
        return
    plan = json.loads(args.timeline.read_text(encoding="utf-8-sig")) if args.timeline else None
    if isinstance(plan,dict) and "youtubeId" in plan:
        identifier = plan["youtubeId"]
        if not isinstance(identifier,str) or not VIDEO_ID.fullmatch(identifier):
            raise ValueError("Invalid reviewed YouTube video identifier")
        if args.youtube_id and args.youtube_id!=identifier:
            raise ValueError("YouTube caption source differs from the approved timeline")
        if "sourceDurationSeconds" in plan and abs(seconds(plan["sourceDurationSeconds"])-duration)>2:
            raise ValueError("Local source duration differs from the reviewed YouTube video")
    stats = dict(localTranscribedSeconds=0.0, transcriptionWallSeconds=0.0,
                 geminiTokens=dict(input=0,output=0,total=0), warnings=[],renders=[])
    with closing(cache.db), tempfile.TemporaryDirectory(dir=root) as tmp:
        work = Path(tmp)
        batch = work / "batch"
        batch.mkdir()
        providers: list[CaptionProvider] = []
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
        clips = validate(plan,duration,args.min_duration,args.max_duration)
        whisper = WhisperCaptionProvider(source,args.whisper_model,args.language,work,cache,stats)
        aligner = WordAlignmentProvider(source,args.align_model,work,cache)
        reused = eligible = 0
        for i,c in enumerate(clips,1):
            a,b = c["startSeconds"],c["endSeconds"]
            if "captions" not in c:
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
                    stats["warnings"].append(f"Clip {i} needs caption review")
                c["captions"] = project(track,a,b) if track else []
            for cap in c["captions"]:
                if args.align_model and meta["hasAudio"]:
                    cap["words"] = aligner.align(cap,a,args.language)
                    if not cap["words"]:
                        stats["warnings"].append(f"Clip {i} has an unaligned cue")
            validate(plan,duration,args.min_duration,args.max_duration)
            if getattr(args,"normalise_audio",False):
                c["normaliseAudio"] = True
            framing = getattr(args,"framing",None)
            tracking_started = time.monotonic()
            if framing in ("track","auto"):
                split = {} if framing=="auto" else None
                points,warning = track_faces(source,meta,c,two_subjects=split)
                if points:
                    c["framing"] = dict(mode="track",keyframes=points)
                elif split:
                    c["framing"] = split
                else:
                    c["framing"] = dict(mode=args.tracking_fallback)
                    stats["warnings"].append(f"Clip {i}: {warning}")
            elif framing:
                c["framing"] = dict(mode=framing)
            tracking_seconds = time.monotonic()-tracking_started if framing in ("track","auto") else 0
            output = batch/f"clip-{i:02}.mp4"
            render_started = time.monotonic()
            render(source,meta,c,output,work)
            render_seconds = time.monotonic()-render_started
            item = rendered_streams(output)
            points = (c.get("framing") or {}).get("keyframes",[])
            speed = [abs(y-x)/(b-a) for (a,x),(b,y) in zip(points,points[1:])]
            stats["renders"].append(dict(item,framing=(c.get("framing") or {}).get("mode","center"),
                                         renderSeconds=render_seconds,trackingSeconds=tracking_seconds,
                                         maxNormalisedCropSpeed=max(speed,default=None)))
        stats.update(reusedClips=reused,eligibleClips=eligible,captionReuseRate=reused/eligible if eligible else None,
                     quality=evaluate(clips,json.loads(args.reference.read_text(encoding="utf-8-sig"))) if args.reference else None,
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
