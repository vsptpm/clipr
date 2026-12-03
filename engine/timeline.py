"""Validate version-one edit plans before creating any output."""
import math
from .caption_styles import settings


def seconds(value):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError("Timestamps must be finite numbers in seconds")
    return value


def validate(plan, duration, minimum, maximum):
    if not isinstance(plan, dict) or plan.get("version") not in (1,2):
        raise ValueError("Expected a version 1 or 2 timeline")
    clips = plan.get("clips")
    if not isinstance(clips, list) or not 1 <= len(clips) <= 10:
        raise ValueError("Provide 1 to 10 clips")
    if not 0 < minimum <= maximum:
        raise ValueError("Invalid duration limits")
    intervals = []
    for clip in clips:
        if not isinstance(clip, dict) or not isinstance(clip.get("title"), str) or not clip["title"].strip():
            raise ValueError("Each clip needs a title")
        start, end = seconds(clip.get("startSeconds")), seconds(clip.get("endSeconds"))
        if not (0 <= start < end <= duration and minimum <= end - start <= maximum):
            raise ValueError("Clip exceeds source or requested duration bounds")
        for a, b in intervals:
            if min(b, end) - max(a, start) > 0.5 * min(b-a, end-start):
                raise ValueError("Clips overlap by more than half the shorter clip")
        intervals.append((start, end))
        options(clip)
        previous = 0
        captions = clip.get("captions", [])
        if not isinstance(captions, list):
            raise ValueError("Captions must be a list")
        for cue in captions:
            if not isinstance(cue, dict):
                raise ValueError("Invalid caption")
            a, b = seconds(cue.get("start")), seconds(cue.get("end"))
            if not previous <= a < b <= end-start:
                raise ValueError("Caption timestamps must be ordered and clip-relative")
            text = cue.get("text")
            if not isinstance(text, str) or not text.strip() or any(c in text for c in "{}\\\r\n\x00"):
                raise ValueError("Use plain single-line caption text")
            previous = b
    return clips


def options(clip):
    settings(clip.get("captionAppearance"))
    output = clip.get("output",{})
    if not isinstance(output,dict) or (output.get("width",1080),output.get("height",1920)) not in ((1080,1920),(720,1280)):
        raise ValueError("Choose 1080 × 1920 or 720 × 1280")
    if output.get("fps",30) not in (24,25,30,50,60) or type(output.get("crf",21)) is not int or not 16<=output.get("crf",21)<=30:
        raise ValueError("Unsupported frame rate or render quality")
    framing = clip.get("framing",{})
    if not isinstance(framing,dict) or framing.get("mode","center") not in ("center","track","fit","split","auto"):
        raise ValueError("Unsupported framing mode")
    for value in [framing.get("centre",0.5),framing.get("left",0.25),framing.get("right",0.75),framing.get("headroom",0.45)]:
        if not 0<=seconds(value)<=1:
            raise ValueError("Crop centres must be between zero and one")
    points = framing.get("keyframes",[])
    if not isinstance(points,list) or len(points)>240:
        raise ValueError("Invalid crop keyframes")
    previous = -1
    for point in points:
        if not isinstance(point,(list,tuple)) or len(point)!=2:
            raise ValueError("Invalid crop keyframe")
        at,centre = map(seconds,point)
        if not 0<=at<=clip["endSeconds"]-clip["startSeconds"] or at<=previous or not 0<=centre<=1:
            raise ValueError("Crop keyframes must be ordered and clip-relative")
        previous = at
