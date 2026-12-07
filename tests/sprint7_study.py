"""Local Sprint 7 Studio gate. Simulated editorial answers, actual ingest, worker and exports."""
import argparse
import json
import os
from pathlib import Path
import threading
import time

import psutil
from fastapi import UploadFile
from fastapi.testclient import TestClient

from engine import highlights, media, narrative, transcript
from studio import api, worker
from studio.store import root


def measure(call, temporary):
    process = psutil.Process()
    highest = dict(peakRssBytes=0,peakTempBytes=0)
    done = threading.Event()

    def sample():
        while not done.is_set():
            used = 0
            for child in [process,*process.children(recursive=True)]:
                try:
                    used += child.memory_info().rss
                except psutil.Error:
                    continue
            temporary_bytes = 0
            for path in temporary.rglob("*"):
                try:
                    if path.is_file():
                        temporary_bytes += path.stat().st_size
                except FileNotFoundError:
                    pass
            highest["peakRssBytes"] = max(highest["peakRssBytes"],used)
            highest["peakTempBytes"] = max(highest["peakTempBytes"],temporary_bytes)
            done.wait(.2)

    clock = time.monotonic()
    sampler = threading.Thread(target=sample,daemon=True)
    sampler.start()
    try:
        value = call()
    finally:
        done.set()
        sampler.join()
    return value,dict(highest,elapsedSeconds=round(time.monotonic()-clock,3))


def require(response):
    if response.is_error:
        raise ValueError(response.text)
    return response.json()


def saved_answers(document, ceiling):
    rows = highlights.rows(document)
    answers = {}
    selected = []
    for index,window in enumerate(highlights.windows(rows)):
        allowed = highlights.candidates(rows,window,15,60)
        starts = [start for start,ends in allowed.items() if rows[start]["start"]>=15 and rows[ends[0]]["end"]<=ceiling]
        if starts:
            start = starts[len(starts)*2//3]
            end = allowed[start][0]
            selected.append((rows[start]["start"],rows[end]["end"]))
            items = [dict(startRow=rows[start]["id"],endRow=rows[end]["id"],title=f"Saved fixture moment {index+1}",
                          reason="Deterministic saved response for local verification",topic=f"fixture {index+1}",
                          score=min(95,75+index))]
        else:
            items = []
        answers[index] = {"highlights":items}
    return answers,rows,selected


def saved_story(rows, ceiling, late, video):
    """Find a structurally valid fixture response. The assigned roles are synthetic."""
    units = narrative.units(rows,0,len(rows)-1)
    for index in range(len(units)-5,-1,-1):
        window = units[index:index+5]
        first,last = window[0][0],window[-1][-1]
        if rows[last]["end"]>ceiling or rows[first]["start"]<late:
            continue
        response = dict(complete=True,rows=[dict(id=rows[position]["id"],role=role,essential=role!="aside",needs=[])
            for unit,role in zip(window,("hook","context","aside","insight","payoff")) for position in unit])
        roles = narrative.verified_assignment(response,rows[first:last+1])
        story = narrative.assemble(rows,roles,90,video)
        if (story["fits"] and len(story["cuts"])>1 and story["cuts"][-1]["endSeconds"]<=ceiling
                and all(item["result"]!="review" for item in story["checks"])):
            return response
    raise ValueError("No structurally valid multi-cut fixture was found in the permitted late region")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source",type=Path)
    parser.add_argument("out",type=Path)
    parser.add_argument("--reference",type=Path,help="Saved whole-source transcript for deterministic nominations")
    parser.add_argument("--subtitles",type=Path,help="Use authorised supplied subtitles instead of recognising again")
    parser.add_argument("--reuse-state",type=Path,help="Isolated stage store previously used for this exact source")
    parser.add_argument("--exclude-after",type=float)
    parser.add_argument("--face-model",type=Path)
    args = parser.parse_args()
    output = args.out.resolve()
    output.mkdir(parents=True,exist_ok=False)
    tmp = output/"tmp"
    tmp.mkdir()
    answers_file = output/"saved-answers.json"
    os.environ.update(CLIPR_STUDIO_DIR=str(output/"studio"),CLIPR_STATE_DIR=str((args.reuse_state or output/"state").resolve()),
                      CLIPR_LONG_FORM="1",CLIPR_TEMP_DIR=str(tmp),CLIPR_STUDIO_HIGHLIGHT_ANSWERS=str(answers_file),
                      GEMINI_API_KEY="",CLIPR_GEMINI_FREE_PROJECT="",CLIPR_YOUTUBE_TOKEN="",
                      CLIPR_STUDIO_WHISPER_MODEL=str(Path("storage/models/faster-whisper-small").resolve()))

    def upload(project, path, kind):
        with path.open("rb") as handle:
            return api.asset(project,UploadFile(handle,filename=path.name,size=path.stat().st_size),kind,True)

    def run_job(client, route):
        job = require(client.post(route,json={"consent":True}))["job"]
        _,runtime = measure(lambda:worker.work(once=True),tmp)
        return root()/"jobs"/job,runtime

    source = args.source.resolve()
    seconds = media.probe(source)["duration"]
    if args.subtitles:
        document = {"segments":transcript.subtitle_route(args.subtitles,"en",False)[0]}
    else:
        document = json.loads(args.reference.read_text(encoding="utf-8"))
    answers,rows,nominations = saved_answers(document,args.exclude_after or seconds)
    answers_file.write_text(json.dumps(answers),encoding="utf-8")
    with TestClient(api.app) as client:
        project = require(client.post("/api/projects",json=dict(title=source.stem,duration=seconds,
                                                                 config=dict(count=10,story_budget=90))))["id"]
        route = f"/api/projects/{project}"
        _,ingest = measure(lambda:upload(project,source,"source"),tmp)
        if args.subtitles:
            upload(project,args.subtitles,"subtitles")
        first,processing = run_job(client,route+"/transcript-highlights")
        summary = require(client.get(route))
        if summary["jobs"][0]["state"]!="completed":
            raise ValueError(summary["jobs"][0]["detail"])
        written = json.loads((first/"transcript.json").read_text(encoding="utf-8"))
        report = json.loads((first/"highlights.json").read_text(encoding="utf-8"))
        second,repeated = run_job(client,route+"/transcript-highlights")
        second_report = json.loads((second/"highlights.json").read_text(encoding="utf-8"))
        second_doc = json.loads((second/"transcript.json").read_text(encoding="utf-8"))
        assert second_doc["cache"]["status"]=="hit" and second_report["requests"]["made"]==0
        stored = require(client.get(route+"/narrative-rows"))
        assert stored["transcriptFingerprint"]==highlights.fingerprint(rows)
        late = max(summary["clips"],key=lambda entry:entry["timeline"]["startSeconds"])
        assert late["timeline"]["startSeconds"]>=2*seconds/3
        exports = {}

        def export(entry, label):
            clip_route = "/api/clips/"+entry["id"]
            require(client.patch(clip_route,json=dict(decision="approved",revision=entry["revision"],timeline=entry["timeline"])))
            folder,cost = run_job(client,clip_route+"/render")
            media_file = next(folder.glob("run-*/*.mp4"))
            renders = json.loads((media_file.parent/"report.json").read_text(encoding="utf-8"))
            streams = media.rendered_streams(media_file)
            loudness = media.rendered_loudness(media_file)
            assert streams["avDurationDifferenceSeconds"]<=1/30 and streams["avStartOffsetSeconds"]<=.045,streams
            assert loudness["integratedLufs"]<media.SILENT_BELOW or loudness["withinGate"],loudness
            exports[label] = dict(cost=cost,streams=streams,loudness=loudness,report=renders.get("renders"))

        export(late,"highlight")
        if args.face_model:
            os.environ["CLIPR_FACE_MODEL"] = str(args.face_model.resolve())
            framed,framing_cost = measure(lambda:require(client.post(route+"/shot-framing",json=late["timeline"])),tmp)
            edited = require(client.get(route))
            clip = next(entry for entry in edited["clips"] if entry["id"]==late["id"])
            export(dict(clip,timeline=framed),"shot-framed")
            exports["shot-framed"]["planning"] = framing_cost
        saved = saved_story(rows,args.exclude_after or seconds,2*seconds/3,summary["video"])
        require(client.post(route+"/narrative",json=dict(transcriptFingerprint=stored["transcriptFingerprint"],response=saved)))
        story = next(item for item in require(client.get(route))["clips"] if "segments" in item["timeline"] and item["timeline"]["title"]=="Transcript story")
        export(story,"narrative")
        result = dict(durationSeconds=seconds,sourceBytes=source.stat().st_size,nominations=nominations,
                      ingest=ingest, firstAnalysis=processing,repeatedAnalysis=repeated,
                      transcript=dict(cache=written["cache"],coverage=written["coverage"],segments=len(written["segments"])),
                      finalSourceRow=rows[-1]["end"], windows=len(report["windows"]), repeatedRequests=second_report["requests"],
                      exports=exports,scenario="saved deterministic nominations, no live provider")
        (output/"report.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
        print(json.dumps(result,ensure_ascii=True),flush=True)


if __name__=="__main__":
    main()
