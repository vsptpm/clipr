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
from .caption_styles import settings, header, bgr
from .timeline import story_mapping

INPUT = ["-protocol_whitelist", "file", "-f", "mov"]


def run(args, cwd=None):
    result = subprocess.run(args, cwd=cwd, capture_output=True, timeout=int(os.getenv("CLIPR_TIMEOUT_SECONDS", "900")))
    if result.returncode:
        raise ValueError(result.stderr.decode(errors="replace")[-1500:] or "Media process failed")
    return result.stdout


def probe(source):
    if not source.is_file() or source.stat().st_size > int(os.getenv("CLIPR_MAX_BYTES", str(2**31))):
        raise ValueError("Expected a local media file within the size limit")
    data = json.loads(run(["ffprobe", "-v", "error", *INPUT, "-show_streams", "-show_format", "-of", "json", str(source)]))
    videos = [s for s in data["streams"] if s["codec_type"] == "video" and not s["disposition"]["attached_pic"]]
    if not videos:
        raise ValueError("No video stream")
    video = videos[0]
    duration = float(video.get("duration", data["format"]["duration"]))
    if not math.isfinite(duration) or not 0 < duration <= int(os.getenv("CLIPR_MAX_SECONDS", "3600")):
        raise ValueError("Unsupported video duration")
    return dict(duration=duration, width=video["width"], height=video["height"], videoStream=video["index"],
                hasAudio=any(s["codec_type"] == "audio" for s in data["streams"]))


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
    elif framing.get("mode")=="split":
        left,right = framing.get("left",0.25),framing.get("right",0.75)
        def panel(centre):
            return ("scale=1080:960:force_original_aspect_ratio=increase:reset_sar=1,"
                    f"crop=1080:960:x='clip(iw*{centre}-ow/2,0,iw-ow)':y='(ih-oh)*{framing.get('headroom',0.40)}'")
        filters = f"split[a][b];[a]{panel(left)}[top];[b]{panel(right)}[bottom];[top][bottom]vstack,setsar=1,fps=30"
    elif "centre" in framing:
        filters = filters.replace("crop=1080:1920",f"crop=1080:1920:x='clip(iw*{framing['centre']}-ow/2,0,iw-ow)'")
    filters = filters.replace("fps=30",f"fps={output_settings.get('fps',30)}")
    if prefix:
        filters = re.sub(r"\[([a-z]+)\]",lambda match:f"[{prefix}{match[1]}]",filters)
    if clip.get("captions"):
        style = settings(clip.get("captionAppearance"))
        lines = [line for caption in clip["captions"] for line in caption_lines(caption,style)]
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
    filters = video_filters(clip,work)
    run(["ffmpeg", "-nostdin", "-v", "error", "-n", "-threads", threads, "-ss", str(clip["startSeconds"]),
         *INPUT, "-i", str(source), "-t", str(clip["endSeconds"] - clip["startSeconds"]),
         "-map", f"0:{meta['videoStream']}", "-map", "0:a:0?", "-map_metadata", "-1", "-filter_threads", threads,
         "-vf", filters, *encoder(threads,clip.get("output",{})),
         *(["-af","loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000"] if clip.get("normaliseAudio") and meta["hasAudio"] else []),
         str(output)], cwd=work)


def render_story(source, meta, clip, output, work, threads):
    mapping = story_mapping(clip,meta["duration"])
    options = clip.get("output",{})
    inputs, graph, video, audio = [], [], [], []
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
                      captions=captions)
        filters = video_filters(framed,work,prefix)
        video.append(f"[v{index}]")
        graph.append(f"[{index}:{meta['videoStream']}]setpts=(PTS-STARTPTS)/{speed:.12f},{filters},"
                     f"tpad=stop_mode=clone:stop={cut.frames},trim=end_frame={cut.frames},"
                     f"setpts=PTS-STARTPTS{video[-1]}")
        if meta["hasAudio"]:
            samples = cut.frames * (48000//mapping.fps)
            loudness = ",loudnorm=I=-16:TP=-1.5:LRA=11" if segment.get("normaliseAudio") else ""
            tempo = f",atempo={speed:.12f}" if cut.speed!=1 else ""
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
    run(["ffmpeg","-nostdin","-v","error","-n",*inputs,"-filter_complex_threads",threads,
         "-filter_complex",";".join(graph),"-map","[picture]",*(["-map","[sound]"] if audio else []),
         "-map_metadata","-1","-r",str(mapping.fps),*encoder(threads,options),str(output)],cwd=work)
    verify_started = time.monotonic()
    info = rendered_streams(output)
    tolerance = 1/mapping.fps
    if (info["frameCount"]!=mapping.frames or abs(info["videoDurationSeconds"]-float(mapping.duration))>tolerance or
            audio and (info["audioDurationSeconds"] is None or info["avDurationDifferenceSeconds"]>tolerance
                       or info["avStartOffsetSeconds"]>tolerance)):
        raise ValueError("Story export does not match the planned frame count or audio/video timing")
    return dict(mapping=mapping.describe(),streamStats=info,filterGraphSeconds=verify_started-encode_started,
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


def caption_lines(caption, style=None):
    """Highlight only intervals backed by audio alignment matching the current text."""
    style = style or settings(None)
    def line(start, end, text):
        return f"Dialogue: 0,{ass_time(start)},{ass_time(end)},Clipr,,0,0,0,,{text}"

    text = caption["text"]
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
        if (not token or index < 0 or text[cursor:index].strip() or word.get("timing") != "audio-aligned"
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
