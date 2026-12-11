"""Local MP4 probing and rendering. All subprocess arguments are separate."""
import json
import math
import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from .routing import slot
from .caption_styles import PLACEMENTS, settings, header, bgr
from .caption_screens import LINE_BREAK, display_screens, with_break
from .captions import WORD_TIMINGS, trim_cue
from .duration import media_limit
from .timeline import story_mapping
from .malayalam_text import display as malayalam_display, is_malayalam
from . import caption_metrics

INPUT = ["-protocol_whitelist", "file", "-f", "mov"]


def progress_arguments(expected_seconds):
    """FFmpeg's machine-readable progress for the export encode, when Studio asks for it (UIX-026). The planned
    output length goes beside it, so a percentage is output time encoded against output time planned."""
    path = os.getenv("CLIPR_RENDER_PROGRESS")
    if not path:
        return []
    Path(path+".json").write_text(json.dumps(dict(expectedSeconds=round(float(expected_seconds),3))),encoding="utf-8")
    Path(path).unlink(missing_ok=True)
    return ["-progress",path]   # FFmpeg reports every 0.5 s by default


def run(args, cwd=None):
    result = subprocess.run(args, cwd=cwd, capture_output=True, timeout=int(os.getenv("CLIPR_TIMEOUT_SECONDS", "900")))
    if result.returncode:
        raise ValueError(result.stderr.decode(errors="replace")[-1500:] or "Media process failed")
    return result.stdout


# Loudness normalisation (AUD-003, AUD-004). The release gate is -16 LUFS within 1 LU and a true peak of at most
# -1.5 dBTP, measured on the exported file. The filter aims half a decibel under the peak gate because the AAC encoder
# was measured to raise the true peak by about 0.2 dB.
LOUDNESS, LOUDNESS_TOLERANCE, PEAK_GATE, PEAK_AIM = -16.0, 1.0, -1.5, -2.0
SILENT_BELOW = -50.0      # integrated LUFS under which a span is treated as silence and left alone


def loudness_pass(source, start, duration, tempo=""):
    """First pass: what the loudness filter measures on a span of the source, or None where there is nothing to level.

    One pass of the filter guesses the level as it goes and missed the target by 1.2 LU on a quiet 20 s clip. The
    figures measured here let the second pass know the whole span before it starts.
    """
    result = subprocess.run(["ffmpeg","-nostdin","-hide_banner","-nostats","-ss",str(start),"-t",str(duration),*INPUT,"-i",str(source),
                             "-map","0:a:0","-vn","-af",f"aresample=48000{tempo},loudnorm=I={LOUDNESS}:TP={PEAK_AIM}:LRA=11:print_format=json",
                             "-f","null","-"],capture_output=True,timeout=int(os.getenv("CLIPR_TIMEOUT_SECONDS","900")))
    text = result.stderr.decode(errors="replace")
    found = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}",text)
    if result.returncode or not found:
        raise ValueError(text[-800:] or "Loudness could not be measured")
    measured = json.loads(found.group(0))
    try:
        values = {key: float(measured[key]) for key in ("input_i","input_tp","input_lra","input_thresh","target_offset")}
    except ValueError:
        return None
    if not all(math.isfinite(value) for value in values.values()) or values["input_i"]<SILENT_BELOW:
        return None
    return values


def loudness_filter(measured):
    """Second pass: the filter told what the first pass measured. Linear gain where the peak allows, otherwise the
    filter's dynamic mode with the true figures. Empty for a silent span: silence is not amplified."""
    if measured is None:
        return ""
    spread = min(20.0,max(11.0,math.ceil(measured["input_lra"])))
    return (f"loudnorm=I={LOUDNESS}:TP={PEAK_AIM}:LRA={spread:g}:measured_I={measured['input_i']}:measured_TP={measured['input_tp']}:"
            f"measured_LRA={measured['input_lra']}:measured_thresh={measured['input_thresh']}:offset={measured['target_offset']}:linear=true,"
            # The loudness filter does not hold the peak on a span of a few seconds: a 3 s story segment came out at
            # -0.1 dBFS. A limiter after it does, with its delay compensated so the sound stays in step with the picture.
            # It holds sample peaks; the true peak between samples and after AAC coding measured up to 0.8 dB higher on noise, so it sits 1 dB under the aim.
            f"alimiter=limit={10**((PEAK_AIM-1)/20):.4f}:level=false:attack=5:release=50:latency=true")


def rendered_loudness(output):
    """Integrated loudness and true peak of an exported file, measured with the EBU R128 meter. The gate is judged on this."""
    result = subprocess.run(["ffmpeg","-nostdin","-hide_banner","-nostats","-i",str(output),"-map","0:a:0","-af","ebur128=peak=true","-f","null","-"],
                            capture_output=True,timeout=int(os.getenv("CLIPR_TIMEOUT_SECONDS","900")))
    text = result.stderr.decode(errors="replace")
    tail = text[text.rfind("Summary:"):] if "Summary:" in text else ""
    level, peak = re.search(r"I:\s+(-?[\d.]+|-inf) LUFS",tail), re.search(r"Peak:\s+(-?[\d.]+|-inf) dBFS",tail)
    if result.returncode or not level or not peak:
        raise ValueError(text[-800:] or "Loudness could not be measured")
    lufs, true_peak = float(level.group(1)), float(peak.group(1))
    return dict(integratedLufs=lufs,truePeakDbfs=true_peak,
                withinGate=abs(lufs-LOUDNESS)<=LOUDNESS_TOLERANCE and true_peak<=PEAK_GATE)


def verify_audio_gate(output, fps, allow_correction=True):
    """Try one bounded audio remux. Keep the first encode unless the attempt passes both gates."""
    initial = rendered_loudness(output)
    if initial["withinGate"]:
        return initial
    if not allow_correction:
        return dict(initial, correction={"status": "skipped", "reason": "story includes original-level audio"})
    loudness, peak = initial["integratedLufs"], initial["truePeakDbfs"]
    if not all(map(math.isfinite, (loudness, peak))) or loudness < SILENT_BELOW:
        return initial
    safe_gain = PEAK_GATE-0.25-peak
    gain = round(max(-3.0, min(3.0, LOUDNESS-loudness, safe_gain)), 2)
    # Uniform gain cannot fix a high crest factor if it would also push speech below the loudness gate.
    limiting = loudness+gain < LOUDNESS-LOUDNESS_TOLERANCE and peak > PEAK_GATE
    if limiting:
        gain = round(max(-3.0,min(3.0,LOUDNESS-loudness)),2)
        if peak+gain > PEAK_GATE+4:
            return dict(initial, correction={"status":"skipped","reason":"required peak reduction exceeds 4 dB"})
    if not gain and not limiting:
        return initial
    trial = output.with_name(f"{output.stem}.audio-correction{output.suffix}")
    details = dict(gainDb=gain, peakLimiter=limiting, status="rejected", initial=initial)
    try:
        before = rendered_streams(output)
        filters = f"volume={gain}dB"
        if limiting:
            limit = 10**((PEAK_GATE-.7)/20)
            filters += (f",aresample=192000,alimiter=limit={limit:.5f}:level=false:attack=3:release=30:latency=true"
                        ",aresample=48000")
        run(["ffmpeg", "-nostdin", "-v", "error", "-n", "-i", str(output), "-map", "0:v:0", "-map", "0:a:0",
             "-c:v", "copy", "-af", filters, "-c:a", "aac", "-b:a", "160k",
             "-movflags", "+faststart", str(trial)])
        final = rendered_loudness(trial)
        after = rendered_streams(trial)
        details["trial"] = final
        tolerance = 1/fps + 1e-6
        sync = all(after[key] is not None and after[key] <= max(tolerance, before[key]+1e-6)
                   for key in ("avStartOffsetSeconds", "avDurationDifferenceSeconds"))
        same_picture = all(after[key] == before[key] for key in ("frameCount", "videoDurationSeconds"))
        if final["withinGate"] and sync and same_picture:
            trial.replace(output)
            return dict(final, correction=dict(details, status="accepted"))
        details["reason"] = "corrected audio or stream timing failed verification"
    except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
        details["reason"] = str(exc)
    finally:
        trial.unlink(missing_ok=True)
    return dict(initial, correction=details)


def probe(source):
    if not source.is_file() or source.stat().st_size > int(os.getenv("CLIPR_MAX_BYTES", str(2**31))):
        raise ValueError("Expected a local media file within the size limit")
    data = json.loads(run(["ffprobe", "-v", "error", *INPUT, "-show_streams", "-show_format", "-of", "json", str(source)]))
    videos = [s for s in data["streams"] if s["codec_type"] == "video" and not s["disposition"]["attached_pic"]]
    if not videos:
        raise ValueError("No video stream")
    video = videos[0]
    duration = float(video.get("duration", data["format"]["duration"]))
    if not math.isfinite(duration) or not 0 < duration <= media_limit():
        raise ValueError("Unsupported video duration")
    return dict(duration=duration, width=video["width"], height=video["height"], videoStream=video["index"],
                hasAudio=any(s["codec_type"] == "audio" for s in data["streams"]))


def letterbox(source, meta, start, end):
    """Find black bars baked into the picture above and below it, e.g. 2.35:1 footage in a 16:9 file.

    Returns a crop (width, height, x, y) or None. Bars would otherwise survive every vertical layout.
    Three sampled moments are combined so one dark shot cannot shrink the picture.
    """
    if os.getenv("CLIPR_DETECT_BARS","1")!="1" or "width" not in meta:
        return None
    top, bottom, samples = meta["height"], 0, 0
    for fraction in (0.15,0.5,0.85):
        result = subprocess.run(
            ["ffmpeg","-nostdin","-hide_banner","-ss",str(start+(end-start)*fraction),*INPUT,"-i",str(source),
             "-map",f"0:{meta['videoStream']}","-frames:v","4","-vf","cropdetect=limit=24:round=2:reset=0","-f","null","-"],
            capture_output=True,timeout=60)
        found = re.findall(r"crop=(\d+):(\d+):(\d+):(\d+)",result.stderr.decode(errors="replace"))
        if result.returncode or not found:
            continue
        _, height, _, y = map(int,found[-1])
        top, bottom, samples = min(top,y), max(bottom,y+height), samples+1
    height = bottom-top
    # Require agreement from at least two samples, a meaningful bar and a picture that still fills most of the frame.
    if samples<2 or height<meta["height"]*0.5 or meta["height"]-height<meta["height"]*0.04:
        return None
    return meta["width"], height-height%2, 0, top


def ass_time(seconds):
    minutes, ticks = divmod(round(seconds * 100), 6000)
    hours, minutes = divmod(minutes, 60)
    return f"{hours}:{minutes:02}:{ticks // 100:02}.{ticks % 100:02}"


def video_filters(clip, work, prefix=""):
    filters = "scale=1080:1920:force_original_aspect_ratio=increase:reset_sar=1,crop=1080:1920,setsar=1,fps=30"
    framing = clip.get("framing") or {}
    output_settings = clip.get("output",{})
    if framing.get("mode")=="fit":
        filters = ("split[bg][fg];[bg]scale=270:480:force_original_aspect_ratio=increase:reset_sar=1,"
                   "crop=270:480,boxblur=12:2,scale=1080:1920[back];"
                   "[fg]scale=1080:1920:force_original_aspect_ratio=decrease:force_divisible_by=2:reset_sar=1[front];"
                   "[back][front]overlay=(W-w)/2:(H-h)/2,setsar=1,fps=30")
    elif framing.get("mode")=="full-frame":
        filters = ("scale=1080:1920:force_original_aspect_ratio=decrease:force_divisible_by=2:reset_sar=1,"
                   "pad=1080:1920:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30")
    elif framing.get("mode")=="track" and framing.get("keyframes"):
        from .reframe import crop_expression
        offset = crop_expression(framing["keyframes"])
        filters = filters.replace("crop=1080:1920",f"crop=1080:1920:x='{offset}'")
        if ranges := framing.get("fitRanges"):
            # Per-shot group framing (RFM-006): shots that cannot be cropped show the whole picture over a blurred
            # surround. Both layouts come from the same frames; the overlay switches at the planned shot boundaries.
            shown = "+".join(f"between(t,{a:.3f},{b-0.001:.3f})" for a,b in ranges)
            filters = (f"split[cropin][fitin];[cropin]{filters.replace(',fps=30','')}[crop];"
                       "[fitin]split[bg][fg];[bg]scale=270:480:force_original_aspect_ratio=increase:reset_sar=1,"
                       "crop=270:480,boxblur=12:2,scale=1080:1920[back];"
                       "[fg]scale=1080:1920:force_original_aspect_ratio=decrease:force_divisible_by=2:reset_sar=1[front];"
                       f"[back][front]overlay=(W-w)/2:(H-h)/2,setsar=1[whole];[crop][whole]overlay=0:0:enable='{shown}',"
                       "setsar=1,fps=30")
    elif framing.get("mode")=="split":
        left,right = framing.get("left",0.25),framing.get("right",0.75)
        def panel(centre):
            return ("scale=1080:960:force_original_aspect_ratio=increase:reset_sar=1,"
                    f"crop=1080:960:x='clip(iw*{centre}-ow/2,0,iw-ow)':y='(ih-oh)*{framing.get('headroom',0.40)}'")
        filters = f"split[a][b];[a]{panel(left)}[top];[b]{panel(right)}[bottom];[top][bottom]vstack,setsar=1,fps=30"
    elif "centre" in framing:
        filters = filters.replace("crop=1080:1920",f"crop=1080:1920:x='clip(iw*{framing['centre']}-ow/2,0,iw-ow)'")
    filters = filters.replace("fps=30",f"fps={output_settings.get('fps',30)}")
    if clip.get("sourceCrop") and framing.get("mode") in (None,"center","fit","full-frame"):
        filters = "crop={}:{}:{}:{},".format(*clip["sourceCrop"]) + filters
    if prefix:
        filters = re.sub(r"\[([a-z]+)\]",lambda match:f"[{prefix}{match[1]}]",filters)
    if clip.get("captions"):
        style = settings(clip.get("captionAppearance"))
        placed = clip.get("captionPositions") or []
        # A split stacks two faces; the style's lower position lands on the lower subject's chin. Unless the owner
        # chose a position, captions sit on the seam between the panels (RFM-008 follow-up).
        chosen = "position" in (clip.get("captionAppearance") or {})
        default = "seam" if framing.get("mode")=="split" and not chosen else None
        lines = [line for index,caption in enumerate(clip["captions"])
                 for line in caption_lines(caption,style,(placed[index] if index<len(placed) else None) or default)]
        filename = f"{prefix}captions.ass"
        (work / filename).write_text(header(style) + "\n".join(lines), encoding="utf-8")
        fonts = os.getenv("CLIPR_FONT_DIR")
        if fonts:
            local_fonts = work/"fonts"
            local_fonts.mkdir(exist_ok=True)
            for font in Path(fonts).iterdir():
                if font.is_file() and font.suffix.lower() in (".ttf",".otf",".ttc"):
                    shutil.copyfile(font,local_fonts/font.name)
            filters += f",ass=filename={filename}:shaping=complex:fontsdir=fonts"
        else:
            filters += f",ass=filename={filename}:shaping=complex"
    if output_settings.get("width")==720:
        filters += ",scale=720:1280"
    return filters


def encoder(threads, output_settings):
    return ["-c:v","libx264","-threads",threads,"-preset","veryfast","-crf",str(output_settings.get("crf",21)),
            "-pix_fmt","yuv420p","-c:a","aac","-movflags","+faststart"]


@slot("render")
def render(source: Path, meta, clip, output, work):
    threads = str(max(1, min(8, int(os.getenv("CLIPR_THREADS", "2")))))
    if "segments" in clip:
        return render_story(source,meta,clip,output,work,threads)
    span = clip["endSeconds"]-clip["startSeconds"]
    if clip.get("captions"):
        clip = dict(clip,captions=[kept for cue in clip["captions"] if (kept := trim_cue(cue,0,span))])
    crop = letterbox(source,meta,clip["startSeconds"],clip["endSeconds"])
    from .caption_placement import for_clip
    placement = for_clip(source,meta,dict(clip,sourceCrop=crop),clip["startSeconds"],clip["endSeconds"])
    filters = video_filters(dict(clip,sourceCrop=crop,captionPositions=placement and placement["positions"]),work)
    fps = clip.get("output",{}).get("fps",30)
    frames = max(1,math.floor(span*fps+.5))
    # A seek can start the first decoded video frame after the audio start. Use the same output clock and
    # end-frame rounding as an individual Story segment.
    filters = f"setpts=PTS-STARTPTS,{filters},tpad=stop_mode=clone:stop={frames},trim=end_frame={frames}"
    level, loudness = None, None
    if clip.get("normaliseAudio") and meta["hasAudio"]:
        measure_started = time.monotonic()
        measured = loudness_pass(source,clip["startSeconds"],clip["endSeconds"]-clip["startSeconds"])
        level = loudness_filter(measured)
        loudness = dict(mode="two-pass" if level else "left alone: silent",measureSeconds=time.monotonic()-measure_started,
                        sourceLufs=measured and measured["input_i"],sourceTruePeakDbfs=measured and measured["input_tp"])
    audio_filters = []
    if meta["hasAudio"]:
        samples = frames*(48000//fps)
        filters_for_audio = "aresample=48000,asetpts=PTS-STARTPTS"
        if level:
            filters_for_audio += f",{level},aresample=48000"
        filters_for_audio += f",apad,atrim=end_sample={samples},asetpts=N/SR/TB"
        audio_filters = ["-af",filters_for_audio]
    run(["ffmpeg", "-nostdin", "-v", "error", "-n", *progress_arguments(frames/fps), "-threads", threads, "-ss", str(clip["startSeconds"]),
         "-t", str(span), *INPUT, "-i", str(source),
         "-map", f"0:{meta['videoStream']}", "-map", "0:a:0?", "-map_metadata", "-1", "-filter_threads", threads,
         "-vf", filters, *encoder(threads,clip.get("output",{})),
         *audio_filters,
         str(output)], cwd=work)
    if level:
        verify_started = time.monotonic()
        loudness.update(verify_audio_gate(output,fps),verifySeconds=time.monotonic()-verify_started)
    return dict({"sourceCrop":list(crop)} if crop else {},**({"captionPlacement":placement} if placement else {}),
                **({"loudness":loudness} if loudness else {}))


def render_story(source, meta, clip, output, work, threads):
    mapping = story_mapping(clip,meta["duration"])
    options = clip.get("output",{})
    inputs, graph, video, audio = [], [], [], []
    levelled, measure_seconds = [], 0.0
    from .caption_placement import for_clip
    placements = {}
    segments = clip["segments"]
    for index, segment in enumerate(segments):
        cut = mapping.cuts[segment["id"]]
        duration = float(cut.source_end-cut.source_start)
        speed = float(cut.speed)
        inputs.extend(["-threads",threads,"-ss",str(float(cut.source_start)),"-t",str(duration),
                       *INPUT,"-i",str(source)])
        prefix = f"s{index}"
        captions = list(cut.captions(segment.get("captions",[]))) if segment.get("captionsEnabled",True) else []
        framed = dict(segment,output=options,framing=cut.framing(segment.get("framing",{"mode":"full-frame"})),
                      captions=captions,sourceCrop=letterbox(source,meta,float(cut.source_start),float(cut.source_end)))
        placement = for_clip(source,meta,framed,float(cut.source_start),float(cut.source_end),speed)
        if placement:
            placements[segment["id"]] = placement
            framed["captionPositions"] = placement["positions"]
        filters = video_filters(framed,work,prefix)
        video.append(f"[v{index}]")
        graph.append(f"[{index}:{meta['videoStream']}]setpts=(PTS-STARTPTS)/{speed:.12f},{filters},"
                     f"tpad=stop_mode=clone:stop={cut.frames},trim=end_frame={cut.frames},"
                     f"setpts=PTS-STARTPTS{video[-1]}")
        if meta["hasAudio"]:
            samples = cut.frames * (48000//mapping.fps)
            tempo = f",atempo={speed:.12f}" if cut.speed!=1 else ""
            loudness = ""
            if segment.get("normaliseAudio"):
                # Each normalised segment is measured on its own and brought to the target, so speakers recorded at
                # different levels come out even. The whole story is measured after the render.
                measure_started = time.monotonic()
                level = loudness_filter(loudness_pass(source,float(cut.source_start),duration,tempo))
                levelled.append(dict(segment=segment["id"],mode="two-pass" if level else "left alone: silent"))
                measure_seconds += time.monotonic()-measure_started
                loudness = ","+level if level else ""
            fade_samples = min(samples//4,segment.get("audioFadeMs",0)*48)
            fades = ""
            if fade_samples and index and segments[index-1]["endSeconds"]!=segment["startSeconds"]:
                fades += f",afade=t=in:ss=0:ns={fade_samples}"
            if fade_samples and index+1<len(segments) and segment["endSeconds"]!=segments[index+1]["startSeconds"]:
                fades += f",afade=t=out:ss={samples-fade_samples}:ns={fade_samples}"
            audio.append(f"[a{index}]")
            graph.append(f"[{index}:a:0]aresample=48000,asetpts=PTS-STARTPTS{tempo}{loudness},"
                         f"aformat=sample_rates=48000,apad,atrim=end_sample={samples},asetpts=N/SR/TB{fades}{audio[-1]}")
    count = len(video)
    graph.append(f"{''.join(video)}concat=n={count}:v=1:a=0,setpts=N/({mapping.fps}*TB)[picture]")
    if audio:
        graph.append(f"{''.join(audio)}concat=n={count}:v=0:a=1,asetpts=N/SR/TB[sound]")
    encode_started = time.monotonic()
    run(["ffmpeg","-nostdin","-v","error","-n",*progress_arguments(float(mapping.duration)),*inputs,"-filter_complex_threads",threads,
         "-filter_complex",";".join(graph),"-map","[picture]",*(["-map","[sound]"] if audio else []),
         "-map_metadata","-1","-r",str(mapping.fps),*encoder(threads,options),str(output)],cwd=work)
    verify_started = time.monotonic()
    info = rendered_streams(output)
    tolerance = 1/mapping.fps
    if (info["frameCount"]!=mapping.frames or abs(info["videoDurationSeconds"]-float(mapping.duration))>tolerance or
            audio and (info["audioDurationSeconds"] is None or info["avDurationDifferenceSeconds"]>tolerance
                       or info["avStartOffsetSeconds"]>tolerance)):
        raise ValueError("Story export does not match the planned frame count or audio/video timing")
    loudness = {}
    if any(item["mode"]=="two-pass" for item in levelled):
        loudness_started = time.monotonic()
        verified = verify_audio_gate(output,mapping.fps,allow_correction=len(levelled)==len(segments))
        info = rendered_streams(output)
        loudness = dict(loudness=dict(mode="two-pass per segment",segments=levelled,measureSeconds=measure_seconds,**verified,
                                      verifySeconds=time.monotonic()-loudness_started))
    elif levelled:
        loudness = dict(loudness=dict(mode="left alone: silent",segments=levelled,measureSeconds=measure_seconds))
    return dict(**({"captionPlacement":placements} if placements else {}),**loudness,mapping=mapping.describe(),streamStats=info,filterGraphSeconds=verify_started-encode_started,
                verificationSeconds=time.monotonic()-verify_started,temporaryBytes=sum(
        p.stat().st_size for p in work.rglob("*") if p.is_file() and output.parent not in p.parents))


def rendered_streams(output):
    data = json.loads(run(["ffprobe","-v","error","-show_streams","-of","json",str(output)]))
    streams = {s["codec_type"]:s for s in data["streams"] if s["codec_type"] in ("video","audio")}
    video = streams["video"]
    audio = streams.get("audio")
    video_duration = float(video["duration"])
    audio_duration = float(audio["duration"]) if audio and "duration" in audio else None
    return dict(width=video["width"],height=video["height"],frameCount=int(video["nb_frames"]) if video.get("nb_frames","").isdigit() else None,
                videoDurationSeconds=video_duration,audioDurationSeconds=audio_duration,
                avDurationDifferenceSeconds=abs(video_duration-audio_duration) if audio_duration is not None else None,
                avStartOffsetSeconds=abs(float(video["start_time"])-float(audio["start_time"])) if audio else None,
                sizeBytes=output.stat().st_size)


def caption_lines(caption, style=None, position=None):
    """Highlight only intervals backed by audio alignment matching the current text.

    `position` places this cue at a named position instead of the style's own. A verbatim or condensed cue too long
    for two lines is drawn as consecutive two-line screens (caption_screens.display_screens); the saved cue is unchanged.
    """
    style = style or settings(None)
    caption = drawn(caption)
    for screen in display_screens(caption,style["size"],fit=caption_metrics.fit(style)):
        yield from screen_lines(screen,style,position)


# CAP-020: Malayalam is drawn in one named font with HarfBuzz shaping, in preview and export alike, instead of whatever
# libass falls back to for the Latin caption font. Malayalam Sangam MN is installed with macOS; the browser preview's
# "Clipr Caption" face lists the same font first (studio.css). Bold, because the regular weight thins out under the
# outline at phone size. Override with CLIPR_MALAYALAM_CAPTION_FONT (for example "Noto Sans Malayalam" once installed).
MALAYALAM_FONT = os.getenv("CLIPR_MALAYALAM_CAPTION_FONT","Malayalam Sangam MN")
_RUN = re.compile(r"[\u0d00-\u0d7f\u200c\u200d]+(?:[ ]+[\u0d00-\u0d7f\u200c\u200d]+)*")


def drawn(caption):
    """The cue as it is drawn: Malayalam text repaired for shaping (engine.malayalam_text). The saved cue is unchanged."""
    text = caption.get("text")
    fixed = malayalam_display(text)
    if fixed==text:
        return caption
    words = [dict(word,text=malayalam_display(word["text"])) if isinstance(word,dict) and isinstance(word.get("text"),str) else word
             for word in caption.get("words") or []]
    return dict(caption,text=fixed,**({"words":words} if caption.get("words") else {}))


def script_runs(text, style):
    """Put each Malayalam run of an ASS line in the Malayalam font, outside any override block, then return to the style."""
    if not any(is_malayalam(ch) for ch in text):
        return text
    base = "\\fn%s\\b%d" % (style["font"],1 if style["template"] in ("bold","dynamic") else 0)
    # The style's Malayalam font when it names one (CAP-023). Otherwise, as before: a caption font the owner chose
    # that is itself a Malayalam font is kept, else the default Malayalam font.
    chosen = caption_metrics.resolve(style)
    font = caption_metrics.FONTS[chosen]["family"] if chosen else (
        style["font"] if "malayalam" in str(style["font"]).lower() else MALAYALAM_FONT)
    pieces = re.split(r"(\{[^}]*\})",text)
    return "".join(piece if piece.startswith("{") else
                   _RUN.sub(lambda run: "{\\fn%s\\b1}%s{%s}" % (font,run[0],base),piece) for piece in pieces)


def screen_lines(caption, style, position=None):
    """The Dialogue lines of one screen."""
    align,margin = PLACEMENTS[position] if position else (None,0)
    place = "{\\an%d}" % align if position else ""
    def line(start, end, text):
        if LINE_BREAK in text:              # the screen's own two lines, unwrapped by the renderer
            text = "{\\q2}"+text.replace(LINE_BREAK,"\\N")
        # One word wider than the safe area cannot be broken: only that screen is drawn smaller (CAP-023).
        scale = caption_metrics.scale(re.sub(r"\{[^}]*\}","",text),style)
        if scale<1:
            size = "\\fs%d" % int(style["size"]*scale)
            text = "{%s}" % size + text.replace("{\\r}","{\\r%s}" % size)
        return f"Dialogue: 0,{ass_time(start)},{ass_time(end)},Clipr,,0,0,{margin},,{place}{script_runs(text,style)}"

    text = caption["text"]
    mode = caption.get("textMode","verbatim")
    if mode!="overlay" and "\n" not in text and "\\N" not in text:
        text = with_break(text,style["size"],fit=caption_metrics.fit(style))
    if mode=="overlay":
        yield f"Dialogue: 1,{ass_time(caption['start'])},{ass_time(caption['end'])},Clipr,,0,0,0,,{{\\an8}}{script_runs(text,style)}"
        return
    if mode=="condensed":
        yield line(caption["start"],caption["end"],text)
        return
    if style["template"] in ("minimal","bold"):
        yield line(caption["start"],caption["end"],text)
        return
    words = caption.get("words") or []
    spans = []
    cursor, previous = 0, caption["start"]
    for word in words:
        if not isinstance(word,dict) or not isinstance(word.get("text"),str):
            break
        token = word.get("text", "")
        index = text.find(token, cursor)
        if (not token or index < 0 or text[cursor:index].strip() or word.get("timing") not in WORD_TIMINGS
                or type(word.get("start")) not in (int,float) or type(word.get("end")) not in (int,float)
                or not previous <= word["start"] < word["end"] <= caption["end"]):
            break
        spans.append((index, index+len(token), word["start"], word["end"]))
        cursor, previous = index+len(token), word["end"]
    if not spans or len(spans) != len(words) or text[cursor:].strip():
        if style["template"]=="dynamic":
            fade = min(120,int((caption["end"]-caption["start"])*200))
            text = r"{\fad(" + str(fade) + "," + str(fade) + ")}" + text
        yield line(caption["start"], caption["end"], text)
        return
    previous = caption["start"]
    for left,right,start,end in spans:
        if previous < start:
            yield line(previous,start,text)
        effect = r"\b1\bord6" if style["template"]=="dynamic" else ""
        highlighted = text[:left] + r"{\1c&H" + bgr(style["activeColor"]) + "&" + effect + "}" + text[left:right] + r"{\r}" + text[right:]
        yield line(start,end,highlighted)
        previous = end
    if previous < caption["end"]:
        yield line(previous,caption["end"],text)
