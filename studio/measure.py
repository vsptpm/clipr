"""Collect measured workflow figures for every Studio project from local job records.

Reads the Studio database and the reports each job wrote. Nothing is estimated: a figure the
jobs did not record is reported as null. Run `python -m studio.measure --output measurements.json`.
"""
import argparse
import json
from pathlib import Path

from .store import database, root


def read(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError,ValueError):
        return None


def analysis_record(folder, job, stages):
    reports = [report for path in sorted(folder.glob("analysis-*.json"),key=lambda item:item.stat().st_mtime)
               if (report := read(path)) is not None]
    report = reports[-1] if reports else {}
    attempts = [attempt for item in reports for attempt in item.get("attempts",[])]
    usage = report.get("projectUsage",{})
    def measured_tokens(key):
        samples = [attempt.get("tokens",{}).get(key) for attempt in attempts]
        known = [count for count in samples if count is not None]
        return sum(known) if known else (0 if reports and not attempts else None)

    route = report.get("analysisRoute",{})
    profile = report.get("contentIntelligence",{})
    return dict(
        job=job["id"],state=job["state"],attempt=job["attempt"],detail=job["detail"],
        strategy=route.get("strategy"),mode=route.get("mode"),reason=route.get("reason"),
        localCategory=profile.get("primaryCategory"),localCategoryConfidence=profile.get("confidence"),
        observedCategory=report.get("observedClassification",{}).get("primary"),
        selectedOutput=report.get("director",{}).get("selectedOutput"),
        candidates=len(report.get("clips",[])),stories=len(report.get("stories",[])),
        apiCalls=len(attempts),failedRequests=sum(a.get("status")!="ok" for a in attempts),
        requestsWithUnreportedTokens=sum(a.get("tokens",{}).get("total") is None for a in attempts),
        cacheHits=sum(item.get("projectUsage",{}).get("cacheHits",0) for item in reports),
        inputTokens=measured_tokens("input"),outputTokens=measured_tokens("output"),totalTokens=measured_tokens("total"),
        youtubeSecondsReserved=sum(a.get("youtubeSecondsReserved",0) for a in attempts),
        providerLatencySeconds=[a.get("latencySeconds") for a in attempts],
        engineWallSeconds=usage.get("wallSeconds"),jobWallSeconds=stages,
        rejectionReasons=[reason for a in attempts for reason in a.get("rejectionReasons",[])],
        failures=[a["failure"] for a in attempts if a.get("failure")])


def render_record(folder, job, stages, payload):
    report = next((value for path in folder.glob("run-*/report.json") if (value := read(path)) is not None),{})
    render = (report.get("renders") or [{}])[0]
    return dict(
        job=job["id"],state=job["state"],revision=payload.get("revision"),
        outputDurationSeconds=render.get("videoDurationSeconds"),frames=render.get("frameCount"),
        width=render.get("width"),height=render.get("height"),outputBytes=render.get("sizeBytes"),
        framing=render.get("framing"),sourceCrop=render.get("sourceCrop"),
        renderSeconds=render.get("renderSeconds"),trackingSeconds=render.get("trackingSeconds"),
        transcriptionSeconds=report.get("transcriptionWallSeconds"),
        locallyTranscribedSeconds=report.get("localTranscribedSeconds"),
        captionReuseRate=report.get("captionReuseRate"),
        geminiTokens=report.get("geminiTokens",{}).get("total"),
        processWallSeconds=report.get("elapsedSeconds"),cpuSeconds=report.get("sampledTreeCpuSeconds"),
        meanCpuPercentOfOneCore=report.get("sampledMeanCpuPercentOfOneCore"),
        peakMemoryBytes=report.get("sampledTreePeakRssBytes"),temporaryBytes=render.get("temporaryBytes"),
        avDurationDifferenceSeconds=render.get("avDurationDifferenceSeconds"),warnings=report.get("warnings",[]),
        jobWallSeconds=stages)


def collect():
    projects = []
    with database() as db:
        for row in db.execute("SELECT * FROM projects ORDER BY created"):
            item = dict(project=row["id"],title=row["title"],videoId=row["video"],
                        sourceUrl=f"https://www.youtube.com/watch?v={row['video']}",
                        sourceDurationSeconds=row["duration"],hasSubtitles=bool(row["subtitles"]),
                        analyses=[],renders=[])
            metadata = db.execute("SELECT metadata FROM asset_metadata WHERE project=? AND name=?",
                                  (row["id"],row["source"])).fetchone()
            if metadata:
                item["localSource"] = json.loads(metadata["metadata"])
            for job in db.execute("SELECT * FROM jobs WHERE project=? ORDER BY created",(row["id"],)):
                events = list(db.execute("SELECT stage,at FROM events WHERE job=? ORDER BY id",(job["id"],)))
                started = next((event["at"] for event in events if event["stage"] in ("selecting-clips","rendering-media")),None)
                stages = dict(queuedToFinish=round(events[-1]["at"]-events[0]["at"],3) if len(events)>1 else None,
                              running=round(events[-1]["at"]-started,3) if started and events[-1]["at"]>started else None)
                folder = root()/"jobs"/job["id"]
                if job["kind"]=="analysis":
                    item["analyses"].append(analysis_record(folder,job,stages))
                else:
                    item["renders"].append(render_record(folder,job,stages,json.loads(job["payload"])))
            projects.append(item)
    return dict(storage=str(root()),projects=projects)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output",type=Path)
    options = parser.parse_args()
    text = json.dumps(collect(),ensure_ascii=False,indent=2)
    if options.output:
        options.output.parent.mkdir(parents=True,exist_ok=True)
        options.output.write_text(text,encoding="utf-8")
    else:
        print(text)
