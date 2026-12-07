"""Bounded per-shot framing for authorised excerpts, with explicit opt-in by the caller."""
import os
from pathlib import Path
from statistics import median
from subprocess import SubprocessError

from . import active_speaker, media, reframe, shot_index
from .routing import slot
from .timeline import migrate_highlight, story_mapping
from .workspace import check_disk, run, workspace


def plan(source, meta, index, start, end, model=None):
    if not 0 <= start < end <= meta["duration"] or end-start > 120:
        raise ValueError("Shot framing needs an excerpt up to 120 seconds")
    if not index.get("summary", {}).get("complete"):
        raise ValueError("Shot framing needs a complete shot index")
    shots = [shot for shot in index["shots"] if shot["startSeconds"] < end and shot["endSeconds"] > start]
    frame = index["summary"]["frameSeconds"]+.001
    if not shots or len(shots) > 32 or shots[0]["startSeconds"] > start+frame or shots[-1]["endSeconds"] < end-frame:
        raise ValueError("Shot framing needs bounded, contiguous coverage of the selection")
    model = Path(model or os.getenv("CLIPR_FACE_MODEL","models/face_detection_yunet_2026may.onnx"))
    rows = []
    for i, shot in enumerate(shots):
        a = start if i == 0 else shot["startSeconds"]
        b = end if i+1 == len(shots) else shots[i+1]["startSeconds"]
        span = dict(startSeconds=a, endSeconds=b)
        row = dict(span, framing={"mode":"fit"}, attribution="unknown")
        rows.append(row)
        if shot.get("black") or b-a < .75:
            row["reason"] = "black or short shot"
            continue
        split, samples = {}, []
        points, reason = reframe.track_faces(source, meta, span, two_subjects=split, model=model,
                                             allow_speaker=False, samples=samples)
        row["samples"] = samples
        if points and samples and median(box[3] for _, box in samples) >= .12:
            # Hold a stable crop if the face only moves across a small part of the available crop width.
            centres = [x for _, x in points]
            still_width = .2*min(1, (9/16)/(meta["width"]/meta["height"]))
            row["framing"] = (dict(mode="center", centre=median(centres)) if max(centres)-min(centres) <= still_width
                              else dict(mode="track", keyframes=points))
            continue
        row["reason"] = reason or "faces too small for a portrait crop"
        if split:
            row["framing"] = split
            if meta.get("hasAudio") and b-a >= 1.5:
                try:
                    held = active_speaker.crop_points(active_speaker.inspect(source, meta, span, model), a)
                except (ValueError, OSError, SubprocessError):
                    held = []
                if held:
                    row["framing"] = dict(mode="track", keyframes=held)
                    row["attribution"] = "experimental"
    return rows


@slot("render")
def storyboard(source, clip, source_id):
    """Apply shot layouts to a continuous highlight as editable Story segments."""
    source_info = media.probe(source)
    start,end = clip["startSeconds"],clip["endSeconds"]
    if not 0<=start<end<=source_info["duration"] or end-start>120:
        raise ValueError("Shot framing needs a selected highlight up to two minutes")
    model = Path(os.getenv("CLIPR_FACE_MODEL","models/face_detection_yunet_2026may.onnx"))
    if not model.is_file():
        raise ValueError("Shot framing requires the locally configured YuNet face model")
    output = migrate_highlight(clip,source_id)
    template, = output["segments"]
    with workspace("shot-framing") as work:
        check_disk(work,128 << 20)
        staged = work/"selection.mp4"
        code,_,error = run(["ffmpeg","-nostdin","-v","error","-ss",str(start),*media.INPUT,"-i",str(source),"-t",str(end-start),
                           "-map",f"0:{source_info['videoStream']}","-map","0:a:0?","-vf","scale=640:-2",
                           "-filter_threads","1","-threads","2","-preset","ultrafast","-c:v","libx264",
                           "-crf","23","-c:a","aac",str(staged)],timeout=120)
        if code:
            raise ValueError("Could not stage the selected shot range: "+error.decode(errors="replace")[-240:])
        meta = media.probe(staged)
        rows = plan(staged,meta,shot_index.build(staged),0,meta["duration"],model)
    if len(rows)>8:
        raise ValueError("This range has more than eight shots. Shorten it to fit the Story editor.")
    output["segments"] = []
    for index,row in enumerate(rows):
        framing = row["framing"]
        # This Studio preview can show one crop or the whole image. Unattributed pairs keep the full picture.
        if framing["mode"]=="split":
            framing = {"mode":"fit"}
        if points := framing.get("keyframes"):
            framing = dict(framing,keyframes=[[start+row["startSeconds"]+at,centre] for at,centre in points])
        output["segments"].append(dict(template,id=f"shot-{index+1}",framing=framing,
             startSeconds=start+row["startSeconds"],endSeconds=end if index+1==len(rows) else min(end,start+row["endSeconds"])))
    output["mapping"] = story_mapping(output,source_info["duration"],source_id).describe()
    return output
