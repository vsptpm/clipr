"""Validate edit plans before preview or rendering."""
import math
from uuid import uuid4

from .caption_styles import settings
from .story import TimelineMap, source_annotations, timecode


END_SLACK = 0.5


def seconds(value):
    if type(value) not in (int, float) or (type(value) is float and not math.isfinite(value)):
        raise ValueError("Timestamps must be finite numbers in seconds")
    return value


def validate(plan, duration, minimum, maximum, end_slack=0):
    if not isinstance(plan, dict) or plan.get("version") not in (1,2,3):
        raise ValueError("Expected a version 1, 2 or 3 timeline")
    clips = plan.get("clips")
    if not isinstance(clips, list) or not 1 <= len(clips) <= 10:
        raise ValueError("Provide 1 to 10 clips")
    if not 0 < minimum <= maximum:
        raise ValueError("Invalid duration limits")
    intervals = []
    for clip in clips:
        if not isinstance(clip, dict) or not isinstance(clip.get("title"), str) or not clip["title"].strip():
            raise ValueError("Each clip needs a title")
        if "segments" in clip:
            if plan["version"] != 3:
                raise ValueError("Stories require timeline version 3")
            mapping = story_mapping(clip,duration,plan.get("youtubeId"))
            if not timecode(minimum) <= mapping.duration <= timecode(maximum):
                raise ValueError("Story exceeds requested duration bounds")
            continue
        start, end = seconds(clip.get("startSeconds")), seconds(clip.get("endSeconds"))
        # Render paths pass END_SLACK: a file's audio can outlast its picture by a few frames, so a cut that
        # runs to the published end overshoots the measured picture slightly. Model output gets no slack.
        if duration < end <= duration + end_slack:
            end = clip["endSeconds"] = duration
        if not (0 <= start < end <= duration and minimum <= end - start <= maximum):
            raise ValueError("Clip exceeds source or requested duration bounds")
        for a, b in intervals:
            if min(b, end) - max(a, start) > 0.5 * min(b-a, end-start):
                raise ValueError("Clips overlap by more than half the shorter clip")
        intervals.append((start, end))
        options(clip)
        validate_captions(clip.get("captions", []),end-start)
    return clips


def validate_captions(captions, duration):
    previous = {"dialogue":0,"overlay":0}
    if not isinstance(captions, list):
        raise ValueError("Captions must be a list")
    for cue in captions:
        if not isinstance(cue, dict):
            raise ValueError("Invalid caption")
        mode = cue.get("textMode","verbatim")
        if mode not in ("verbatim","condensed","overlay"):
            raise ValueError("Invalid caption text mode")
        lane = "overlay" if mode=="overlay" else "dialogue"
        a, b = seconds(cue.get("start")), seconds(cue.get("end"))
        if not (previous[lane]<=a<b and b<=duration+1e-9):
            raise ValueError("Caption timestamps must be ordered and inside the reference timeline")
        text = cue.get("text")
        if not isinstance(text,str) or not text.strip() or any(c in text for c in "{}\\\r\n\x00"):
            raise ValueError("Use plain single-line caption text")
        previous[lane] = b


def story_mapping(clip, duration, source_id=None):
    segments = clip.get("segments")
    if not isinstance(segments,list) or not 1 <= len(segments) <= 8:
        raise ValueError("Provide one to eight ordered segments")
    output = clip.get("output",{})
    options({"output":output})
    ids = set()
    for segment in segments:
        if not isinstance(segment,dict):
            raise ValueError("Invalid story segment")
        key, video = segment.get("id"), segment.get("sourceVideoId")
        if not isinstance(key,str) or not key.strip() or len(key)>80 or key in ids:
            raise ValueError("Story segments require unique identifiers")
        ids.add(key)
        if not isinstance(video,str) or not video.strip() or len(video)>80:
            raise ValueError("Each segment needs a source video identifier")
        if source_id is None:
            source_id = video
        if source_id!=video:
            raise ValueError("All segments must reference the approved source")
        start, end = seconds(segment.get("startSeconds")), seconds(segment.get("endSeconds"))
        if not 0 <= start < end <= duration:
            raise ValueError("Segment exceeds source bounds")
        if not 0.5 <= seconds(segment.get("playbackSpeed",1)) <= 2:
            raise ValueError("Playback speed must be between 0.5 and 2")
        if not isinstance(segment.get("normaliseAudio",False),bool):
            raise ValueError("Audio normalisation must be a boolean")
        fade = segment.get("audioFadeMs",0)
        if type(fade) is not int or not 0<=fade<=30:
            raise ValueError("Audio fade must be between 0 and 30 milliseconds")
        if not isinstance(segment.get("captionsEnabled",True),bool):
            raise ValueError("Caption visibility must be a boolean")
        if segment.get("transition") not in (None,"cut"):
            raise ValueError("Stories currently support straight cuts")
        options(dict(segment,startSeconds=0,endSeconds=duration,output=output))
        validate_captions(segment.get("captions",[]),duration)
    return TimelineMap(segments,output.get("fps",30))


def migrate_highlight(clip, source_id):
    if "segments" in clip:
        return clip
    segment = dict(id=uuid4().hex,sourceVideoId=source_id,
                   startSeconds=clip["startSeconds"],endSeconds=clip["endSeconds"],framing={"mode":"center"})
    for key in ("framing","captionAppearance","normaliseAudio"):
        if key in clip:
            segment[key] = clip[key]
    if points := segment.get("framing",{}).get("keyframes"):
        segment["framing"] = dict(segment["framing"],keyframes=[
            [float(timecode(segment["startSeconds"])+timecode(at)),centre] for at,centre in points])
    if "captions" in clip:
        segment["captions"] = source_annotations(clip["captions"],segment["startSeconds"])
    return {"title":clip["title"],"output":clip.get("output",{}),"segments":[segment]}


def options(clip):
    settings(clip.get("captionAppearance"))
    output = clip.get("output",{})
    if not isinstance(output,dict) or (output.get("width",1080),output.get("height",1920)) not in ((1080,1920),(720,1280)):
        raise ValueError("Choose 1080 × 1920 or 720 × 1280")
    if output.get("fps",30) not in (24,25,30,50,60) or type(output.get("crf",21)) is not int or not 16<=output.get("crf",21)<=30:
        raise ValueError("Unsupported frame rate or render quality")
    framing = clip.get("framing",{})
    if not isinstance(framing,dict) or framing.get("mode","center") not in ("center","track","fit","split","auto","full-frame"):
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
    ranges = framing.get("fitRanges",[])
    if not isinstance(ranges,list) or len(ranges)>120 or ranges and not points:
        raise ValueError("Invalid whole-picture ranges")
    previous = -1
    for item in ranges:
        if not isinstance(item,(list,tuple)) or len(item)!=2:
            raise ValueError("Invalid whole-picture range")
        a,b = map(seconds,item)
        if not previous<=a<b<=clip["endSeconds"]-clip["startSeconds"]:
            raise ValueError("Whole-picture ranges must be ordered and clip-relative")
        previous = b
