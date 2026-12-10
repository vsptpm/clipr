"""EDT-014 live check: one local-selector highlight job in the running Studio, with a cancel part-way and a retry.

    python tests/studio_local_run.py --output storage/validation/sprint11/studio-local/run.json [--cancel-after 3]

Creates (or reuses) the internal evaluation project "[Internal evaluation] NASA HWHAP 418" from the public-domain transcript
fixture as a subtitle file, asks Studio for local highlights, and records the job's progress lines, memory (resident and
physical footprint of the worker and everything under it, which includes the model server), the model server's own
report of model and GPU-resident size, the cancel time and the retry. It talks only to the local Studio API.
"""
import argparse
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

import psutil

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from resource_probe import Sampler  # noqa: E402

API = "http://127.0.0.1:8010/api/"
TITLE = "[Internal evaluation] NASA HWHAP 418 (public-domain transcript, not an owner project)"
FIXTURE = Path(__file__).parent/"narrative_examples"/"nasa-hwhap-418.json"
DURATION = 3936.0
PARTS = re.compile(r"Highlights: (\d+) of (\d+) parts done")


def call(path, method="GET", body=None, form=None):
    data, headers = None, {}
    if body is not None:
        data, headers = json.dumps(body).encode(), {"content-type": "application/json"}
    if form is not None:
        boundary = "cliprboundary7"
        parts = []
        for name, value in form.items():
            if isinstance(value, tuple):
                parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"; filename="{value[0]}"\r\n'
                             f"Content-Type: application/octet-stream\r\n\r\n{value[1]}\r\n")
            else:
                parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n')
        data = ("".join(parts)+f"--{boundary}--\r\n").encode()
        headers = {"content-type": f"multipart/form-data; boundary={boundary}"}
    request = urllib.request.Request(API+path, data=data, method=method, headers=headers)
    with urllib.request.urlopen(request, timeout=60) as reply:
        return json.loads(reply.read() or b"null")


def srt():
    stamp = lambda t: f"{int(t//3600):02d}:{int(t%3600//60):02d}:{int(t%60):02d},{int(round(t%1*1000)) % 1000:03d}"
    rows = json.loads(FIXTURE.read_text(encoding="utf-8"))["rows"]
    return "".join(f"{n+1}\n{stamp(start)} --> {stamp(max(end, start+0.05))}\n{text}\n\n" for n, (start, end, text) in enumerate(rows))


def project():
    for item in call("projects"):
        if item["title"] == TITLE:
            return item["id"], False
    made = call("projects", "POST", dict(url="", title=TITLE, duration=DURATION,
                                         config=dict(count=5, minimum=15, maximum=60, language_choice="en")))
    call(f"projects/{made['id']}/assets", "POST", form=dict(kind="subtitles", rights="true", file=("nasa-hwhap-418.srt", srt())))
    return made["id"], True


def worker_pid():
    for process in psutil.process_iter(["cmdline"]):
        if process.info["cmdline"] and process.info["cmdline"][-2:] == ["-m", "studio.worker"]:
            return process.pid
    raise SystemExit("The Studio worker is not running")


def model_server(root):
    """The private Ollama child's loopback port, if it is running under the worker."""
    for process in psutil.Process(root).children(recursive=True):
        try:
            if process.name() == "ollama" and "serve" in process.cmdline():
                for connection in process.net_connections(kind="inet"):
                    if connection.status == psutil.CONN_LISTEN:
                        return connection.laddr.port
        except psutil.Error:
            pass
    return None


def server_names(root):
    found = set()
    for process in psutil.Process(root).children(recursive=True):
        try:
            found.add(process.name())
        except psutil.Error:
            pass
    return found


def job_of(key, job):
    return next(item for item in call(f"projects/{key}")["jobs"] if item["id"] == job)


def follow(key, job, root, log, sizes, until):
    """Poll the job every second; record each change of state or detail and the model server's sizes."""
    last, next_ps = None, 0
    while True:
        item = job_of(key, job)
        seen = (item["state"], item["stage"], item["detail"])
        if seen != last:
            log.append(dict(t=time.time(), state=item["state"], stage=item["stage"], detail=item["detail"]))
            print(time.strftime("%H:%M:%S"), *seen, flush=True)
            last = seen
        if time.time() >= next_ps:
            port = model_server(root)
            if port:
                try:
                    with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/ps", timeout=5) as reply:
                        for model in json.loads(reply.read()).get("models", []):
                            sizes.append(dict(t=time.time(), size=model.get("size"), sizeVram=model.get("size_vram"),
                                              context=model.get("context_length")))
                except OSError:
                    pass
            next_ps = time.time()+5
        if until(item):
            return item
        time.sleep(1)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--cancel-after", type=int, default=3, help="Cancel once this many parts are done (0: no cancel)")
    options = parser.parse_args()
    key, created = project()
    root = worker_pid()
    report = dict(project=key, created=created, title=TITLE, phases=[], log=[], serverSizes=[])
    job = call(f"projects/{key}/transcript-highlights", "POST", dict(consent=True, selector="local"))["job"]
    job = job["id"] if isinstance(job, dict) else job
    report["job"] = job
    with Sampler(roots=[root], interval=1.0, footprint_every=4) as sampler:
        started = time.time()
        if options.cancel_after:
            def enough(item):
                found = PARTS.search(item["detail"] or "")
                return item["state"] in ("completed", "failed", "cancelled") or (found and int(found.group(1)) >= options.cancel_after)
            item = follow(key, job, root, report["log"], report["serverSizes"], enough)
            if item["state"] == "running":
                at_cancel = item["detail"]
                asked = time.time()
                call(f"jobs/{job}/cancel", "POST")
                item = follow(key, job, root, report["log"], report["serverSizes"], lambda i: i["state"] in ("cancelled", "failed", "completed"))
                stopped = time.time()
                while {"ollama", "llama-server"} & server_names(root) and time.time()-stopped < 60:
                    time.sleep(0.2)
                report["cancel"] = dict(detailAtCancel=at_cancel,
                                        secondsToCancelled=round(stopped-asked, 2), secondsToModelServerGone=round(time.time()-asked, 2),
                                        state=item["state"], serverLeft=sorted({"ollama", "llama-server"} & server_names(root)))
                report["phases"].append(dict(phase="first run", seconds=round(stopped-started, 1)))
                time.sleep(2)
                resumed = time.time()
                call(f"jobs/{job}/retry", "POST")
                item = follow(key, job, root, report["log"], report["serverSizes"], lambda i: i["state"] in ("completed", "failed", "cancelled")
                              and time.time()-resumed > 3)
                report["phases"].append(dict(phase="retry", seconds=round(time.time()-resumed, 1)))
        else:
            item = follow(key, job, root, report["log"], report["serverSizes"], lambda i: i["state"] in ("completed", "failed", "cancelled"))
            report["phases"].append(dict(phase="single run", seconds=round(time.time()-started, 1)))
    report["final"] = item
    report["memory"] = sampler.report()
    report["memory"]["series"] = [dict(t=round(entry["t"]-started, 1), rss=entry.get("rss"), footprint=entry.get("footprint"),
                                       available=entry.get("available")) for entry in sampler.samples if "error" not in entry]
    options.output.parent.mkdir(parents=True, exist_ok=True)
    options.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("project", "job", "final", "phases") if k in report} | {"cancel": report.get("cancel")}, indent=2))


if __name__ == "__main__":
    main()
