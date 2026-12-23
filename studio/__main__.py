"""Start Clipr Studio locally with one command: `python -m studio`.

Checks the local requirements, starts the loopback API, the processing worker and the
web interface, waits until they answer, and stops all three together.
"""
import argparse
import importlib.util
import os
import shutil
import socket
import subprocess
import sys
import time
import webbrowser
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT/"apps"/"web"
API_PORT, WEB_PORT = 8010, 3011


def tool_output(command):
    try:
        result = subprocess.run(command,capture_output=True,timeout=20,stdin=subprocess.DEVNULL)
    except (OSError,subprocess.TimeoutExpired):
        return None
    return (result.stdout+result.stderr).decode(errors="replace") if result.returncode==0 else None


def port_free(port):
    with socket.socket() as probe:
        if os.name!="nt":
            probe.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
        try:
            probe.bind(("127.0.0.1",port))
        except OSError:
            return False
    return True


def build_is_stale():
    marker = WEB/".next"/"BUILD_ID"
    if not marker.is_file():
        return True
    built = marker.stat().st_mtime
    sources = [*WEB.glob("app/**/*"),WEB/"next.config.ts",WEB/"package.json"]
    return any(path.is_file() and path.stat().st_mtime>built for path in sources)


def gemini_status():
    """Describe the local configuration only. No provider request is made."""
    from engine.routing import load_settings
    load_settings()
    try:
        installed = importlib.util.find_spec("google.genai") is not None
    except ModuleNotFoundError:   # BUG-004: no `google` package at all, so the parent cannot be imported
        installed = False
    if not installed:
        return False,"google-genai is missing. Run: python -m pip install -r requirements-app.txt"
    if not os.getenv("GEMINI_API_KEY"):
        return False,"GEMINI_API_KEY is not set in .env. Gemini analysis is unavailable; local transcription, manual clips, editing and export still work."
    if os.getenv("CLIPR_GEMINI_FREE_PROJECT")!="1":
        return False,"Set CLIPR_GEMINI_FREE_PROJECT=1 in .env after confirming the project has billing disabled."
    return True,"API key present and free-tier project confirmed"


MINIMUM_PYTHON = (3,12)


def checks(build=True):
    """Return (errors, warnings, notes). Errors prevent startup."""
    errors, warnings, notes = [], [], []
    # PLT-013: the pinned packages set the floor (google-genai 3.7.0 and yt-dlp need 3.11, numpy 2.5.5 needs 3.12).
    if sys.version_info<MINIMUM_PYTHON:
        errors.append(f"Python {MINIMUM_PYTHON[0]}.{MINIMUM_PYTHON[1]} or newer is required (found {sys.version.split()[0]})")
    missing = [name for name, module in (("fastapi","fastapi"),("uvicorn","uvicorn"),("python-multipart","multipart"),
                                         ("psutil","psutil")) if importlib.util.find_spec(module) is None]
    if missing:
        errors.append(f"Missing Python packages: {', '.join(missing)}. Run: python -m pip install -r requirements-app.txt")
    for tool in ("ffmpeg","ffprobe"):
        if not shutil.which(tool):
            errors.append(f"{tool} was not found on PATH. Install FFmpeg with libx264 and libass.")
    if shutil.which("ffmpeg"):
        encoders, filters = tool_output(["ffmpeg","-hide_banner","-encoders"]), tool_output(["ffmpeg","-hide_banner","-filters"])
        if encoders is None or filters is None:
            errors.append("ffmpeg did not run. Check the FFmpeg installation.")
        else:
            if "libx264" not in encoders:
                errors.append("This FFmpeg build has no libx264 encoder, which exports need.")
            if not any(line.split()[1:2]==["ass"] for line in filters.splitlines()):
                errors.append("This FFmpeg build has no libass subtitle filter, which captions need.")
            version = (tool_output(["ffmpeg","-version"]) or "").splitlines()
            notes.append("FFmpeg: "+(version[0].split(" Copyright")[0] if version else "available"))
    node = shutil.which("node")
    if not node:
        errors.append("Node.js was not found on PATH. Install Node.js 20 or newer.")
    else:
        version = (tool_output([node,"--version"]) or "").strip()
        notes.append(f"Node.js: {version}")
        if version[1:].split(".")[0].isdigit() and int(version[1:].split(".")[0])<20:
            errors.append(f"Node.js 20 or newer is required (found {version})")
        if not (WEB/"node_modules"/"next"/"dist"/"bin"/"next").is_file():
            errors.append(f"Web dependencies are missing. Run `npm ci` in {WEB}")
        elif build_is_stale():
            if build:
                notes.append("Web interface: build required")
            else:
                errors.append(f"The web interface is not built. Run `npm run build` in {WEB}")
    if not errors:
        ready, detail = gemini_status()
        (notes if ready else warnings).append("Gemini: "+detail)
        from studio.store import root
        store = root()
        free = shutil.disk_usage(store).free
        notes.append(f"Project storage: {store} ({free/2**30:.1f} GiB free)")
        from engine.workspace import limits
        floor = max(2*2**30, limits()["minFreeBytes"])
        if free<floor:
            warnings.append(f"Less than {floor/2**30:g} GiB of free disk space remains for local processing.")
    return errors, warnings, notes


def kill_with_parent():
    """On Windows, tie child lifetimes to this launcher so a closed console leaves nothing behind."""
    if os.name!="nt":
        return None
    import ctypes
    from ctypes import wintypes

    class Basic(ctypes.Structure):
        _fields_ = [("PerProcessUserTimeLimit",ctypes.c_int64),("PerJobUserTimeLimit",ctypes.c_int64),
                    ("LimitFlags",wintypes.DWORD),("MinimumWorkingSetSize",ctypes.c_size_t),
                    ("MaximumWorkingSetSize",ctypes.c_size_t),("ActiveProcessLimit",wintypes.DWORD),
                    ("Affinity",ctypes.c_size_t),("PriorityClass",wintypes.DWORD),("SchedulingClass",wintypes.DWORD)]

    class Extended(ctypes.Structure):
        _fields_ = [("BasicLimitInformation",Basic),("IoInfo",ctypes.c_uint64*6),("ProcessMemoryLimit",ctypes.c_size_t),
                    ("JobMemoryLimit",ctypes.c_size_t),("PeakProcessMemoryUsed",ctypes.c_size_t),
                    ("PeakJobMemoryUsed",ctypes.c_size_t)]

    kernel = ctypes.WinDLL("kernel32",use_last_error=True)
    kernel.CreateJobObjectW.restype = wintypes.HANDLE
    kernel.CreateJobObjectW.argtypes = [ctypes.c_void_p,wintypes.LPCWSTR]
    kernel.SetInformationJobObject.argtypes = [wintypes.HANDLE,ctypes.c_int,ctypes.c_void_p,wintypes.DWORD]
    kernel.AssignProcessToJobObject.argtypes = [wintypes.HANDLE,wintypes.HANDLE]
    job = kernel.CreateJobObjectW(None,None)
    if not job:
        return None
    limits = Extended()
    limits.BasicLimitInformation.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    if not kernel.SetInformationJobObject(job,9,ctypes.byref(limits),ctypes.sizeof(limits)):
        return None
    return lambda child: kernel.AssignProcessToJobObject(job,wintypes.HANDLE(int(child._handle)))


def interrupt(*_):
    raise KeyboardInterrupt


def stop(children):
    import psutil
    processes = []
    for _, child, _ in children:
        try:
            parent = psutil.Process(child.pid)
            processes.extend([*parent.children(recursive=True),parent])
        except psutil.NoSuchProcess:
            pass
    for process in processes:
        try:
            process.terminate()
        except psutil.NoSuchProcess:
            pass
    _, alive = psutil.wait_procs(processes,timeout=5)
    for process in alive:
        try:
            process.kill()
        except psutil.NoSuchProcess:
            pass


def tail(path, lines=12):
    try:
        return "\n".join(path.read_text(encoding="utf-8",errors="replace").splitlines()[-lines:])
    except OSError:
        return ""


def answers(url):
    try:
        with urlopen(url,timeout=1.5) as response:
            response.read()
        return True
    except OSError:
        return False


def main():
    parser = argparse.ArgumentParser(prog="python -m studio",description=__doc__.splitlines()[0])
    parser.add_argument("--check",action="store_true",help="Check requirements and exit without starting services")
    parser.add_argument("--no-open",action="store_true",help="Do not open the browser")
    parser.add_argument("--no-build",action="store_true",help="Fail when the web interface needs building")
    options = parser.parse_args()
    os.chdir(ROOT)
    sys.path.insert(0,str(ROOT))
    from engine.routing import load_settings
    load_settings()
    if sys.platform=="darwin":
        # Preserve headroom on the 256 GB development machine. Explicit settings win.
        os.environ.setdefault("CLIPR_LOCAL_MIN_FREE_BYTES",str(40*2**30))
    print("Clipr Studio: checking this computer")
    errors, warnings, notes = checks(build=not options.no_build)
    for note in notes:
        print("  ok       "+note)
    for warning in warnings:
        print("  warning  "+warning)
    for error in errors:
        print("  error    "+error)
    if errors:
        raise SystemExit("Clipr cannot start until the errors above are fixed.")
    busy = [port for port in (API_PORT,WEB_PORT) if not port_free(port)]
    if busy:
        raise SystemExit(f"Local port {' and '.join(map(str,busy))} already in use on 127.0.0.1. "
                         "Clipr may already be running; otherwise close the program using it.")
    if options.check:
        print("All required checks passed.")
        return
    from studio.store import root
    logs = root()/"logs"
    logs.mkdir(exist_ok=True)
    if build_is_stale():
        print("Building the web interface (first start or after an update; about a minute)...",flush=True)
        with (logs/"build.log").open("wb") as log:
            built = subprocess.run([shutil.which("node"),"node_modules/next/dist/bin/next","build"],cwd=WEB,
                                   stdout=log,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL)
        if built.returncode:
            print(tail(logs/"build.log",25))
            raise SystemExit(f"The web interface failed to build. Full log: {logs/'build.log'}")
    environment = dict(os.environ,PYTHONUNBUFFERED="1",PYTHONIOENCODING="utf-8")
    services = [
        ("API",[sys.executable,"-m","uvicorn","studio.api:app","--host","127.0.0.1","--port",str(API_PORT)],ROOT),
        ("Worker",[sys.executable,"-m","studio.worker"],ROOT),
        ("Web",[shutil.which("node"),"node_modules/next/dist/bin/next","start","--hostname","127.0.0.1",
                "--port",str(WEB_PORT)],WEB),
    ]
    children = []
    status = 0
    adopt = kill_with_parent()
    import signal
    for name in ("SIGTERM","SIGBREAK"):
        if hasattr(signal,name):
            signal.signal(getattr(signal,name),interrupt)
    try:
        for name, command, folder in services:
            path = logs/f"{name.lower()}.log"
            with path.open("ab") as log:
                log.write(f"\n--- started {time.strftime('%Y-%m-%d %H:%M:%S')} ---\n".encode())
                log.flush()
                child = subprocess.Popen(command,cwd=folder,env=environment,stdout=log,
                                         stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,
                                         start_new_session=os.name!="nt")
                if adopt:
                    adopt(child)
                children.append((name,child,path))
        address = f"http://127.0.0.1:{WEB_PORT}"
        pending = {"API":f"http://127.0.0.1:{API_PORT}/api/projects","Web":address+"/api/projects"}
        deadline = time.monotonic()+90
        while pending:
            for name, child, path in children:
                if child.poll() is not None:
                    print(tail(path))
                    raise RuntimeError(f"{name} stopped during startup (exit code {child.returncode}). Log: {path}")
            pending = {name:url for name,url in pending.items() if not answers(url)}
            if pending and time.monotonic()>deadline:
                raise RuntimeError(f"{' and '.join(pending)} did not become ready within 90 seconds. Logs: {logs}")
            if pending:
                time.sleep(0.4)
        print(f"\nClipr Studio is ready: {address}\nLogs: {logs}\nPress Ctrl+C to stop.",flush=True)
        if not options.no_open:
            webbrowser.open(address)
        while True:
            time.sleep(1)
            for name, child, path in children:
                if child.poll() is not None:
                    print(tail(path))
                    raise RuntimeError(f"{name} stopped unexpectedly (exit code {child.returncode}). Log: {path}")
    except KeyboardInterrupt:
        print("\nStopping Clipr Studio...",flush=True)
    except RuntimeError as failure:
        print(f"error    {failure}",flush=True)
        status = 1
    finally:
        # A second Ctrl+C during shutdown must not leave services behind.
        try:
            stop(children)
        except KeyboardInterrupt:
            stop(children)
    print("Clipr Studio stopped. Projects and exports remain in local storage.")
    raise SystemExit(status)


if __name__=="__main__":
    main()
