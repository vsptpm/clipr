"""Run the browser story smoke test with an isolated local Studio and generated footage."""
import argparse
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import urlopen
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--director-report",type=Path)
    parser.add_argument("--source",type=Path,help="Matching authorised local media for the report")
    options = parser.parse_args()
    if bool(options.director_report)!=bool(options.source):
        parser.error("A director report and its matching source are required together")
    for port in (8010,3011,int(os.getenv("CLIPR_TEST_BROWSER_PORT","9372"))):
        with socket.socket() as check:
            check.bind(("127.0.0.1",port))
    out = ROOT/"storage"/"director-diagnostics"/f"smoke-{uuid4().hex[:8]}"
    out.mkdir(parents=True)
    os.environ.update(CLIPR_STUDIO_DIR=str(out/"studio"),CLIPR_STATE_DIR=str(out/"state"))
    from fastapi.testclient import TestClient
    from studio.api import app
    from test_story import fixture

    if options.director_report:
        source = options.source
        report = json.loads(options.director_report.read_text(encoding="utf-8-sig"))
        timeline = report["directorTimeline"]
        if timeline["version"]!=3 or report.get("generationOrigin")!="gemini":
            parser.error("Use a live Gemini report containing a validated story timeline")
        identifier, duration = report["videoId"],report["sourceDurationSeconds"]
        expectations = timeline["clips"][0]["segments"]
    else:
        source = out/"source.mp4"
        fixture(source)
        identifier, duration = "iZtwPJCZzws",4.5
        report = dict(videoId=identifier,clips=[dict(title="Browser cut",startSeconds=.25,endSeconds=1.25)])
        expectations = []
    with TestClient(app) as api, source.open("rb") as media:
        project = api.post("/api/projects",json=dict(
            url=f"https://youtu.be/{identifier}",duration=duration,title="Browser verification"))
        project.raise_for_status()
        route = "/api/projects/"+project.json()["id"]
        api.post(route+"/assets",data={"kind":"source","rights":"true"},
                 files={"file":("source.mp4",media)}).raise_for_status()
        api.post(route+"/candidates",json=report).raise_for_status()
    commands = [
        ([sys.executable,"-m","uvicorn","studio.api:app","--host","127.0.0.1","--port","8010"],ROOT),
        (["node","node_modules/next/dist/bin/next","start","--hostname","127.0.0.1","--port","3011"],ROOT/"apps/web"),
        ([sys.executable,"-m","studio.worker"],ROOT),
    ]
    print(f"Browser fixture and logs: {out}",flush=True)
    children = []
    with (out/"services.log").open("wb") as log:
        try:
            for command, folder in commands:
                children.append(subprocess.Popen(command,cwd=folder,stdout=log,stderr=log,
                    creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0)))
            for _ in range(30):
                try:
                    with urlopen("http://127.0.0.1:3011/api/projects",timeout=.75) as response:
                        response.read()
                    break
                except OSError:
                    time.sleep(.2)
            else:
                raise RuntimeError("Studio did not become ready")
            subprocess.run(["node",str(ROOT/"tests"/"browser_story_smoke.mjs"),str(out/"chrome"),
                            json.dumps(expectations)],check=True,timeout=60)
            if expectations:
                reports = sorted((out/"studio"/"jobs").glob("*/run-*/report.json"))
                if len(reports)!=2:
                    raise ValueError("Expected an original and an edited export")
                renders = [json.loads(path.read_text(encoding="utf-8")) for path in reports]
                starts = {item["renders"][0]["mapping"]["segments"][0]["sourceStartSeconds"] for item in renders}
                if starts!={expectations[0]["startSeconds"],expectations[1]["startSeconds"]}:
                    raise ValueError("Exported order did not reflect the browser edit")
                if any(item["geminiTokens"]["total"] or item["localTranscribedSeconds"] for item in renders):
                    raise ValueError("Editing or export incurred unexpected AI usage")
                print("Both live-story renders verified without additional Gemini or transcription usage.")
        finally:
            for process in children:
                process.terminate()
            for process in children:
                process.wait(timeout=5)


if __name__=="__main__":
    sys.path.insert(0,str(ROOT))
    main()
