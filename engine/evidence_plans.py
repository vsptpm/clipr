"""Compact editor decisions and conservative local assembly from saved evidence."""
from itertools import combinations

from .director import compile_segment, enum
from .editorial import clean_fields
from .timeline import seconds, story_mapping, validate

VERSION = "compact-evidence-v1"


def restore_provenance(plan, candidates):
    """Attach current evidence metadata to cached full-schema plans without another request."""
    targets = [*plan.get("clips",[]),*(segment for story in plan.get("stories",[]) for segment in story["segments"])]
    for target in targets:
        if "evidenceProvenance" in target:
            continue
        saved = next((row for row in candidates if row["startSeconds"]<=target["startSeconds"]<
                      target["endSeconds"]<=row["endSeconds"]),None)
        if saved:
            target.update(evidenceId=saved["id"],evidenceProvenance=saved["provenance"])
            if "sourceVideoId" in target and saved["provenance"]["sourceHasAudio"] is False and not saved["evidence"].get("speech"):
                target["captionsEnabled"] = False


def response_schema():
    text = {"type":"string"}
    return {"type":"object","properties":{
        "title":text,"objective":text,"rationale":text,"style":text,
        "type":enum(("highlight","story","unavailable")),
        "cuts":{"type":"array","maxItems":5,"items":{"type":"object","properties":{
            "evidenceId":text,"role":text,"start":{"type":"number"},"end":{"type":"number"},
            "layout":enum(("full-frame","fit","center")),"caption":enum(("dialogue","minimal","unknown")),
        },"required":["evidenceId","role"]}},
    },"required":["title","objective","rationale","type","cuts"]}


def compile_plan(payload, args, director, source, candidates, track=None):
    if not isinstance(payload,dict):
        raise ValueError("Expected a compact editorial object")
    kind, choices = payload.get("type"), payload.get("cuts")
    if kind=="unavailable" and choices==[]:
        return {"clips":[],"stories":[]}
    metadata = clean_fields(payload,("title","objective","rationale","style"))
    if not all(metadata.get(key) for key in ("title","objective","rationale")):
        raise ValueError("A compact plan needs a title, objective and rationale")
    if not isinstance(choices,list) or not (kind=="highlight" and len(choices)==1 or kind=="story" and 2<=len(choices)<=5):
        raise ValueError("A highlight uses one evidence cut and a story uses two to five")
    if director.output=="highlight" and kind!="highlight":
        raise ValueError("A highlight was requested")
    pool = {row["id"]:row for row in candidates}
    assigned = []
    reorder = getattr(args,"ground_temporal",False)
    cuts = []
    seen = set()
    for choice in choices:
        if not isinstance(choice,dict) or not isinstance(choice.get("evidenceId"),str):
            raise ValueError("Each cut needs an evidence identifier")
        identifier = choice["evidenceId"]
        candidate = pool.get(identifier)
        if candidate is None or identifier in seen:
            raise ValueError("Unknown or repeated evidence identifier")
        seen.add(identifier)
        start = seconds(choice.get("start",candidate["startSeconds"]))
        end = seconds(choice.get("end",candidate["endSeconds"]))
        if not candidate["startSeconds"]<=start<end<=candidate["endSeconds"]:
            raise ValueError("Cuts must stay inside saved evidence")
        if any(max(start,a)<min(end,b) for a,b in assigned) or (not reorder and assigned and start<assigned[-1][1]):
            raise ValueError("Cuts overlap or violate the required chronological order")
        assigned.append((start,end))
        evidence = candidate["evidence"]
        has_cues = track and any(c.start<end and c.end>start for c in track.cues)
        layout = choice.get("layout")
        # Keep source compositions intact for categories where cropping can hide information.
        if director.category=="travel":
            layout = layout if layout in ("fit","center") else "center"
        elif director.category in ("education","gaming","tech","food","beauty","product-review") or layout not in ("fit","center"):
            layout = "fit"
        options = compile_segment(dict(layout=layout,captionTreatment=choice.get("caption")),evidence,has_cues)
        if candidate["provenance"].get("sourceHasAudio") is False and not has_cues and not evidence.get("speech"):
            options["captionsEnabled"] = False
        role = clean_fields(choice,("role",)).get("role")
        if not role:
            raise ValueError("Each cut needs an editorial role")
        cuts.append(dict(options,id=identifier,evidenceId=identifier,sourceVideoId=source,startSeconds=start,endSeconds=end,
                         purpose=role,evidence=evidence,evidenceProvenance=candidate["provenance"]))
    pace = director.resolve_pacing(metadata.get("style"))
    if kind=="highlight":
        cut = cuts[0]
        clip = dict(metadata,startSeconds=cut["startSeconds"],endSeconds=cut["endSeconds"],
                    evidenceId=cut["evidenceId"],multimodalEvidence=cut["evidence"],
                    evidenceProvenance=cut["evidenceProvenance"],
                    editingRecommendation={"layout":cut["framing"]["mode"]},framing=cut["framing"],pacing=pace)
        if cut.get("captionAppearance"):
            clip["captionAppearance"] = cut["captionAppearance"]
        validate({"version":2,"clips":[clip]},args.duration,args.min_duration,args.max_duration)
        return {"clips":[clip],"stories":[]}
    story = dict(metadata,category=director.category,pacing=pace,segments=cuts,narrativeStructure=" → ".join(
        cut["purpose"] for cut in cuts))
    validate({"version":3,"youtubeId":source,"clips":[story]},args.duration,args.min_duration,args.max_duration)
    story["intendedDurationSeconds"] = float(story_mapping(story,args.duration,source).duration)
    return {"clips":[],"stories":[story]}


def assemble_local(args, director, identifier, candidates, track=None):
    """Use marked story groups only. A group denotes a human-reviewed narrative relationship."""
    eligible = [row for row in candidates if row["evidence"]]
    target = director.target or (args.min_duration+args.max_duration)/2
    proposals = []
    if director.output!="highlight":
        for size in range(2,min(len(eligible),5)+1):
            for rows in combinations(eligible,size):
                group = rows[0].get("storyGroup")
                if group and all(row.get("storyGroup")==group and row.get("storyRole") for row in rows):
                    proposals.append(("story",sorted(rows,key=lambda row:row["startSeconds"])))
    if director.output!="story":
        proposals.extend(("highlight",[row]) for row in eligible if row.get("title"))

    def rank(proposal):
        kind, rows = proposal
        duration = sum(row["endSeconds"]-row["startSeconds"] for row in rows)
        # Auto prefers a continuous interval when one satisfies the bounds.
        return (director.output=="auto" and kind=="story",abs(duration-target),
                -sum(row.get("originalEditorialScore",0) for row in rows)/len(rows))

    for kind, rows in sorted(proposals,key=rank):
        title = rows[0].get("storyGroup") if kind=="story" else rows[0]["title"]
        payload = dict(type=kind,title=title,objective="Preserve previously reviewed source evidence",
                       rationale="Local assembly from saved source ranges without inference.",
                       cuts=[dict(evidenceId=row["id"],role=row.get("storyRole","Complete source interval")) for row in rows])
        try:
            return compile_plan(payload,args,director,identifier,candidates,track)
        except ValueError:
            continue
    return {"clips":[],"stories":[]}
