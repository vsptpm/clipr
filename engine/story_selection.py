"""Optional story proposals returned alongside continuous highlight candidates."""
import json

from .content import CATEGORIES
from .director import compile_segment
from .editorial import clean_fields
from .story import TimelineMap
from .timeline import seconds, validate

VERSION = "story-proposals-v1"
TEXT = ("title","summary","hook","rationale","narrativeStructure")
EVIDENCE = ("speech","visual","audioEvent")
LAYOUTS = ("full-frame","center","fit","track","split")


def configure(schema, budget):
    fields = {key:{"type":"string"} for key in TEXT}
    fields["category"] = {"type":"string","enum":[*CATEGORIES,"unknown"]}
    fields["intendedDurationSeconds"] = {"type":"number"}
    segment = {key:{"type":"string"} for key in ("purpose","rationale",*EVIDENCE)}
    segment.update(startSeconds={"type":"number"},endSeconds={"type":"number"},
                   layout={"type":"string","enum":list(LAYOUTS)},
                   captionNeed={"type":"string","enum":["useful","optional","off","unknown"]})
    # Array length limits are enforced in proposals(). Declaring them here made the combined
    # Director and multimodal schema exceed Gemini's constraint size (HTTP 400, "too many states").
    fields["segments"] = {"type":"array","items":{
        "type":"object","properties":segment,"required":["startSeconds","endSeconds","purpose","rationale","layout","captionNeed"]}}
    schema["properties"]["stories"] = {"type":"array","items":{
        "type":"object","properties":fields,"required":list(fields)}}


def proposals(text, args, bounds, source, mode, *, director=None, track=None, cached=(), reasons=None, strict_timestamps=False):
    data = json.loads(text).get("stories",[])
    if not isinstance(data,list):
        return [],1
    accepted = []
    signatures = set()
    for item in data:
        try:
            story = clean_fields(item,TEXT)
            if len(story)!=len(TEXT) or item.get("category") not in (*CATEGORIES,"unknown"):
                raise ValueError("Incomplete story")
            segments = item.get("segments")
            if not isinstance(segments,list) or not 2<=len(segments)<=5:
                raise ValueError("A proposed story needs two to five cuts")
            story["category"] = item["category"]
            if director:
                story.update(clean_fields(item,("objective",)))
                story["pacing"] = director.resolve_pacing(item.get("pacing"))
            story["segments"] = []
            signature = []
            for index, segment in enumerate(segments,1):
                for key, limit, direction in (("startSeconds",bounds[0],-1),("endSeconds",bounds[1],1)):
                    value = segment.get(key)
                    # Same rounding allowance as continuous clips.
                    if not strict_timestamps and type(value) in (int,float) and 0<(value-limit)*direction<=2:
                        segment[key] = limit
                start, end = seconds(segment.get("startSeconds")), seconds(segment.get("endSeconds"))
                if not bounds[0]<=start<end<=bounds[1] or any(max(start,a)<min(end,b) for a,b in signature):
                    raise ValueError("Proposed cuts overlap or exceed the inspected source")
                annotations = clean_fields(segment,("purpose","rationale"))
                if len(annotations)!=2:
                    raise ValueError("Each cut needs an editorial purpose and rationale")
                layout = segment.get("layout")
                evidence = clean_fields(segment,("speech",) if mode=="transcript" else EVIDENCE)
                if mode=="evidence":
                    inspected = next((clip for clip in cached if clip["startSeconds"]<=start<end<=clip["endSeconds"]),None)
                    if inspected is None:
                        raise ValueError("Proposal exceeds cached evidence")
                    evidence = inspected["evidence"]
                captions = segment.get("captionNeed")
                if captions not in ("useful","optional","off","unknown"):
                    captions = "unknown"
                signature.append((start,end))
                compiled = dict(
                    annotations,id=f"cut-{index}",sourceVideoId=source,startSeconds=start,endSeconds=end,
                    framing={"mode":layout if layout in LAYOUTS and layout!="full-frame" else "fit"},
                    captionRecommendation=captions,evidence=evidence)
                if director:
                    has_cues = track and any(c.start<end and c.end>start for c in track.cues)
                    compiled.update(compile_segment(segment,evidence,has_cues))
                story["segments"].append(compiled)
            key = tuple(signature)
            validate({"version":3,"youtubeId":source,"clips":[story]},args.duration,args.min_duration,args.max_duration)
            if key in signatures:
                continue
            signatures.add(key)
            story["intendedDurationSeconds"] = float(TimelineMap(story["segments"],30).duration)
            accepted.append(story)
        except (AttributeError,KeyError,TypeError,ValueError) as exc:
            if reasons is not None:
                cuts = item.get("segments") if isinstance(item,dict) else None
                count = len(cuts) if isinstance(cuts,list) else 0
                reasons.append(f"Story with {count} cuts: {exc if isinstance(exc,ValueError) else type(exc).__name__}")
            continue
        if len(accepted)==min(2,args.clips):
            break
    return accepted,len(data)-len(accepted)
