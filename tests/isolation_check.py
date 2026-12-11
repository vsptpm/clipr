"""INF-020 isolation check: render the same test clip in an environment and fingerprint the result.

    python tests/isolation_check.py render <environment>      one test render; prints its fingerprint as JSON
    python tests/isolation_check.py identity <environment>    the running Studio's identity and its processes

The test project uses generated footage only (a test pattern and a tone, made here with FFmpeg), with English and
Malayalam captions in a Malayalam project, so both story cuts use the default Malayalam font for new clips (Noto Sans
Malayalam when installed; the second cut also names it). Nothing is sent to any
provider. The fingerprint is the SHA-256 of the decoded video frames and audio samples (FFmpeg framemd5), so two
renders by identical code match, and the engine identity the export recorded.
"""
import hashlib
import json
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

HOME = Path.home()/"Clipr"
VIDEO = "iZtwPJCZzws"          # the identifier the browser suites use for generated footage
FIXTURE = Path(tempfile.gettempdir())/"clipr-isolation-fixture.mp4"


def config(name):
    values = {}
    for line in (HOME/"environments"/name/"config.env").read_text().splitlines():
        key, sep, value = line.partition("=")
        if sep and not key.startswith("#"):
            values[key] = value
    return values


def ports(name):
    record = json.loads((HOME/"environments"/name/"environment.json").read_text())
    return record["apiPort"], record["webPort"]


def call(base, path, method="GET", body=None):
    request = urllib.request.Request(base+"/api/"+path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                     headers={"content-type": "application/json"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read())


def fixture():
    if not FIXTURE.exists():
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=640x360:r=30:d=14",
                        "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:d=14", "-c:v", "libx264", "-preset", "veryfast",
                        "-crf", "18", "-g", "30", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(FIXTURE)],
                       check=True, cwd=FIXTURE.parent)
    return FIXTURE


def fingerprint(path):
    out = {}
    for stream in ("v", "a"):
        lines = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-map", f"0:{stream}:0", "-f", "framemd5", "-"],
                               capture_output=True, text=True, check=True, cwd=Path(path).parent).stdout.splitlines()
        frames = [line for line in lines if line and not line.startswith("#")]
        out[stream] = dict(frames=len(frames), sha256=hashlib.sha256("\n".join(frames).encode()).hexdigest())
    out["file"] = hashlib.sha256(Path(path).read_bytes()).hexdigest()
    return out


def render(name):
    api, _ = ports(name)
    base = f"http://127.0.0.1:{api}"
    stamp = time.strftime("%H%M%S")
    project = call(base, "projects", "POST", dict(url="https://youtu.be/"+VIDEO, duration=14, title=f"Isolation check {stamp}",
                                                  config={"audio": "original", "language": "ml", "caption": "minimal"}))
    subprocess.run(["curl", "-sSf", "-o", "/dev/null", "--form-string", "kind=source", "--form-string", "rights=true",
                    "-F", f"file=@{fixture()};type=video/mp4", f"{base}/api/projects/{project['id']}/assets"], check=True, cwd=FIXTURE.parent)
    cues = [[dict(start=1.0, end=4.0, text="മന്നാൻ സമുദായത്തിന്റെ ആചാരനുഷ്ഠാന Mannan tribe 2024"),
             dict(start=4.0, end=6.0, text="സമൂഹമാണ്ത്തശ്മാണ്ടായിരുന്നില്ലോ")],
            [dict(start=8.0, end=12.0, text="Kerala യിലെ tribal സമൂഹം ഇവിടെ താമസിക്കുന്നു, about 400 families")]]
    story = dict(title="Isolation story", segments=[
        dict(id="a", sourceVideoId=VIDEO, startSeconds=1, endSeconds=6, framing={"mode": "fit"},
             captionAppearance={"template": "minimal"}, captions=cues[0]),
        dict(id="b", sourceVideoId=VIDEO, startSeconds=8, endSeconds=12, framing={"mode": "center"},
             captionAppearance={"template": "minimal", "malayalamFont": "noto"}, captions=cues[1])])
    call(base, f"projects/{project['id']}/candidates", "POST", dict(videoId=VIDEO, clips=[], stories=[story]))
    clip = call(base, f"projects/{project['id']}")["clips"][0]
    call(base, f"clips/{clip['id']}", "PATCH", dict(decision="approved", revision=clip["revision"], timeline=clip["timeline"]))
    job = call(base, f"clips/{clip['id']}/render", "POST", dict(consent=True))["job"]
    deadline = time.monotonic()+300
    while time.monotonic() < deadline:
        detail = call(base, f"projects/{project['id']}")
        state = next(j for j in detail["jobs"] if j["id"] == job)
        if state["state"] in ("completed", "failed", "cancelled"):
            break
        time.sleep(1)
    clip = call(base, f"projects/{project['id']}")["clips"][0]
    result = dict(environment=name, project=project["id"], job=job, state=state["state"], detail=state["detail"],
                  exportEngine=clip.get("exportEngine"))
    if state["state"] == "completed":
        folder = Path(config(name)["CLIPR_STUDIO_DIR"])/"jobs"/job
        media = next(folder.glob("run-*/clip-01.mp4"))
        log = next(folder.glob("worker-*.log")).read_text(errors="replace")
        result.update(media=str(media), fingerprint=fingerprint(media),
                      engineLine=next((line for line in log.splitlines() if line.startswith("CLIPR engine ")), None))
    return result


def identity(name):
    api, web = ports(name)
    summary = call(f"http://127.0.0.1:{api}", "runtime")
    pids = json.loads((HOME/"environments"/name/"run"/"pids.json").read_text())["services"]
    import psutil
    processes = []
    for entry in pids:
        process = psutil.Process(entry["pid"])
        names = sorted(process.environ())
        processes.append(dict(service=entry["service"], pid=entry["pid"], cwd=process.cwd(), exe=process.exe(),
                              children=[dict(pid=c.pid, cwd=c.cwd(), cmd=c.cmdline()[:4]) for c in process.children(recursive=True)],
                              variables=[n for n in names if n.startswith(("CLIPR_", "GEMINI", "PYTHON", "NEXT_"))]))
    return dict(environment=name, runtime=summary, processes=processes)


if __name__ == "__main__":
    command, name = sys.argv[1], sys.argv[2]
    print(json.dumps(render(name) if command == "render" else identity(name), indent=1))
