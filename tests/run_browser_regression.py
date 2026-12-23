"""Run the browser regression suites against an isolated local Studio.

    python tests/run_browser_regression.py                 every suite
    python tests/run_browser_regression.py timeline export named suites
    python tests/run_browser_regression.py --serve         keep the sandbox running for development

The sandbox has its own ports, storage, quota state and web build. It never talks to the Studio on
8010/3011, makes no provider request (the Gemini key is blanked for its processes) and uses generated
footage only. Everything it writes lives under storage/regression, which Git ignores.
"""
import argparse
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import urlopen
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT/"apps"/"web"
DIST = ".next-regression"
API_PORT = int(os.getenv("CLIPR_TEST_API_PORT","8011"))
WEB_PORT = int(os.getenv("CLIPR_TEST_WEB_PORT","3012"))
CHROME_PORT = int(os.getenv("CLIPR_TEST_BROWSER_PORT","9372"))
FIXTURE_SECONDS = 60
SUITES = {
    "provider":"browser/provider.mjs",
    "download":"browser/download.mjs",
    "language":"browser/language.mjs",
    "smoke":"browser_story_smoke.mjs",
    "timeline":"browser/timeline.mjs",
    "history":"browser/history.mjs",
    "shortcuts":"browser/shortcuts.mjs",
    "captions":"browser/captions.mjs",
    "workspace":"browser/workspace.mjs",
    "export":"browser/export.mjs",
    "transcript":"browser/transcript.mjs",
    "visual":"browser/visual.mjs",
    "polish":"browser/polish.mjs",
    "decisions":"browser/decisions.mjs",
    "discover":"browser/discover.mjs",
    "layout":"browser/layout.mjs",
    "captionfit":"browser/captionfit.mjs",
    "originalurl":"browser/originalurl.mjs",
    "publishing":"browser/publishing.mjs",
    "manualcrop":"browser/manualcrop.mjs",
    "a11y":"browser/a11y.mjs",
}
# TST-010: seconds one suite may run before its process tree is stopped and it is marked failed.
SUITE_TIMEOUT = int(os.getenv("CLIPR_BROWSER_SUITE_TIMEOUT","900"))


# Saved publishing answers (PUB-003), keyed by output language, in the shape of engine.publishing.SCHEMA. Every
# "support" is copied word for word from the captions tests/browser/publishing.mjs seeds its clips with:
#   "We walked to the old market before sunrise" and "രാവിലെ ചന്തയിൽ നല്ല തിരക്കായിരുന്നു".
PUBLISHING_ANSWERS = {
    "en":dict(
        titles=[dict(text="A walk to the old market before sunrise",support="walked to the old market"),
                dict(text="Why the old market is worth an early walk",support="old market before sunrise"),
                dict(text="Before sunrise at the old market",support="before sunrise")],
        description="A short walk to the old market before sunrise. The market is already busy in the morning.",
        hashtags=["#market","#morningwalk","#sunrise"],
        tags=["old market","morning walk","sunrise"],
        keywords=["old market morning","walk before sunrise","busy market"],
        pinnedComment="When did you last walk to a market before sunrise?",
        thumbnailHeadlines=[dict(text="Market before sunrise",support="market before sunrise"),
                            dict(text="The old market walk",support="the old market"),
                            dict(text="Busy before sunrise",support="before sunrise")]),
    "ml":dict(
        titles=[dict(text="രാവിലെ ചന്തയിലെ തിരക്ക്",support="രാവിലെ ചന്തയിൽ"),
                dict(text="സൂര്യോദയത്തിന് മുമ്പ് ചന്തയിലേക്ക്",support="ചന്തയിൽ നല്ല തിരക്കായിരുന്നു"),
                dict(text="ചന്തയിൽ നല്ല തിരക്കായിരുന്നു",support="നല്ല തിരക്കായിരുന്നു")],
        description="രാവിലെ ചന്തയിലേക്ക് നടന്നു. ചന്തയിൽ നല്ല തിരക്കായിരുന്നു.",
        hashtags=["#ചന്ത","#രാവിലെ","#നടത്തം"],
        tags=["ചന്ത","രാവിലെ","നടത്തം"],
        keywords=["രാവിലെ ചന്ത","ചന്തയിലെ തിരക്ക്","രാവിലെ നടത്തം"],
        pinnedComment="നിങ്ങൾ അവസാനമായി രാവിലെ ചന്തയിൽ പോയത് എപ്പോഴാണ്?",
        thumbnailHeadlines=[dict(text="ചന്തയിലെ തിരക്ക്",support="ചന്തയിൽ നല്ല തിരക്കായിരുന്നു"),
                            dict(text="രാവിലെ ചന്തയിൽ",support="രാവിലെ ചന്തയിൽ"),
                            dict(text="നല്ല തിരക്ക്",support="നല്ല തിരക്കായിരുന്നു")]),
    "mixed":dict(
        titles=[dict(text="രാവിലെ old market-ലെ തിരക്ക്",support="the old market"),
                dict(text="Sunrise-ന് മുമ്പ് ചന്തയിലേക്ക് ഒരു walk",support="before sunrise"),
                dict(text="Market-ൽ നല്ല തിരക്കായിരുന്നു",support="നല്ല തിരക്കായിരുന്നു")],
        description="Sunrise-ന് മുമ്പ് old market-ലേക്ക് നടന്നു. രാവിലെ ചന്തയിൽ നല്ല തിരക്കായിരുന്നു.",
        hashtags=["#market","#ചന്ത","#morningwalk"],
        tags=["old market","ചന്ത","morning walk"],
        keywords=["old market രാവിലെ","ചന്തയിലെ തിരക്ക്","walk before sunrise"],
        pinnedComment="നിങ്ങൾ sunrise-ന് മുമ്പ് market-ൽ പോയിട്ടുണ്ടോ?",
        thumbnailHeadlines=[dict(text="Market-ലെ തിരക്ക്",support="രാവിലെ ചന്തയിൽ നല്ല തിരക്കായിരുന്നു"),
                            dict(text="Sunrise-ന് മുമ്പ്",support="before sunrise"),
                            dict(text="രാവിലെ old market",support="the old market")]),
}


def fixture(path):
    """One minute of generated footage whose picture and sound both encode the source second.

    Every frame is a flat grey of luma 40+3*second. The tone is 300+20*second Hz. A test can
    therefore read which source second an exported frame or stretch of audio came from.
    """
    subprocess.run(["ffmpeg","-nostdin","-v","error","-y",
        "-f","lavfi","-i",f"nullsrc=s=320x180:r=30:d={FIXTURE_SECONDS},geq=lum='40+3*floor(T)':cb=128:cr=128,format=yuv420p",
        "-f","lavfi","-i",f"aevalsrc='0.4*sin(2*PI*(300+20*floor(t))*t)':s=48000:d={FIXTURE_SECONDS}",
        "-c:v","libx264","-preset","veryfast","-crf","12","-g","15","-c:a","aac","-b:a","160k",
        "-movflags","+faststart",str(path)],check=True)


def newest_source():
    files = [*WEB.glob("app/**/*"),WEB/"next.config.ts",WEB/"package.json"]
    return max(item.stat().st_mtime for item in files if item.is_file())


def build(environment, log):
    """Build the web interface for the sandbox API port when its sources changed."""
    marker = WEB/DIST/"BUILD_ID"
    stamp = WEB/DIST/"regression-api-port"
    if marker.is_file() and marker.stat().st_mtime>=newest_source() and stamp.is_file() and stamp.read_text()==str(API_PORT):
        return
    print("Building the sandbox web interface...",flush=True)
    # A build with another output folder rewrites these two tracked files. Put them back afterwards.
    tracked = {path:path.read_bytes() for path in (WEB/"tsconfig.json",WEB/"next-env.d.ts") if path.is_file()}
    try:
        with log.open("wb") as out:
            done = subprocess.run([shutil.which("node"),"node_modules/next/dist/bin/next","build"],cwd=WEB,
                                  env=environment,stdout=out,stderr=out)
    finally:
        for path,content in tracked.items():
            if path.read_bytes()!=content:
                path.write_bytes(content)
    if done.returncode:
        print(log.read_text(encoding="utf-8",errors="replace")[-3000:])
        raise SystemExit("The sandbox web interface failed to build")
    stamp.write_text(str(API_PORT))


def stop(children):
    for child in children:
        if child.poll() is None:
            if os.name=="nt":
                subprocess.run(["taskkill","/PID",str(child.pid),"/T","/F"],capture_output=True)
            else:
                child.terminate()
    for child in children:
        try:
            child.wait(timeout=10)
        except subprocess.TimeoutExpired:
            child.kill()


def kill_tree(child):
    """Stop a process and everything it started (a suite's node process starts the browser)."""
    if child.poll() is None:
        if os.name=="nt":
            subprocess.run(["taskkill","/PID",str(child.pid),"/T","/F"],capture_output=True)
        else:
            try:
                os.killpg(child.pid,signal.SIGKILL)   # the suite runs in its own session, so its group is its tree
            except OSError:
                child.kill()
    try:
        child.wait(timeout=10)
    except subprocess.TimeoutExpired:
        child.kill()


def run_suite(command, folder, environment, timeout):
    """Run one suite. Returns its exit code, or "timeout" after stopping its process tree (TST-010)."""
    child = subprocess.Popen(command,cwd=folder,env=environment,start_new_session=os.name!="nt")
    try:
        return child.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        kill_tree(child)
        return "timeout"
    except BaseException:
        kill_tree(child)   # Ctrl+C: do not leave the suite and its browser running
        raise


def fetch(url):
    with urlopen(url,timeout=5) as response:
        return json.loads(response.read())


SANDBOX_NAME = re.compile(r"run-(\d{8}-\d{6})-[0-9a-f]{6}")    # the name `main` gives a sandbox folder
SANDBOX_KEEP = 5                    # or CLIPR_REGRESSION_KEEP
SANDBOX_MIN_AGE_SECONDS = 86400     # a sandbox made in the last day is never removed: it may still be running


def prune_sandboxes(base, current=None, keep=None, now=None):
    """Remove old sandbox folders a failed or kept run left under storage/regression (INF-016). Returns the removed paths.

    The newest `keep` folders (default 5, or CLIPR_REGRESSION_KEEP) are kept, not counting `current`, the folder of the
    run that is starting, which is never touched. A folder is removed only when it is a real folder (not a link or a
    junction) directly inside `base`, its name is exactly the runner's own `run-YYYYMMDD-HHMMSS-xxxxxx`, and that time
    is more than a day ago. Links inside a removed folder are unlinked, never followed. An unreadable setting or
    anything unexpected removes nothing."""
    try:
        keep = int(os.getenv("CLIPR_REGRESSION_KEEP",SANDBOX_KEEP)) if keep is None else int(keep)
        home = Path(base).resolve(strict=True)
        entries = list(os.scandir(home))
    except (OSError,ValueError):
        return []
    if keep<0:
        return []
    now = time.time() if now is None else now
    mine = Path(current).resolve() if current is not None else None
    found = []
    for entry in entries:
        match = SANDBOX_NAME.fullmatch(entry.name)
        path = home/entry.name
        try:
            if (not match or entry.is_symlink() or getattr(os.path,"isjunction",lambda _:False)(entry.path)
                    or not entry.is_dir(follow_symlinks=False) or path.resolve(strict=True)!=path or path==mine):
                continue
            made = time.mktime(time.strptime(match[1],"%Y%m%d-%H%M%S"))
        except (OSError,ValueError,OverflowError):
            continue
        found.append((entry.name,made,path))
    removed = []
    for _,made,path in sorted(found,reverse=True)[keep:]:
        if now-made>SANDBOX_MIN_AGE_SECONDS:
            shutil.rmtree(path,ignore_errors=True)
            if not path.exists():
                removed.append(path)
    return removed


def main():
    parser = argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("suites",nargs="*",help="Suites to run: "+", ".join(SUITES)+". Default: all")
    parser.add_argument("--serve",action="store_true",help="Start the sandbox and leave it running until Ctrl+C")
    parser.add_argument("--keep",action="store_true",help="Keep the sandbox folder after a passing run")
    parser.add_argument("--timeout",type=int,default=SUITE_TIMEOUT,
                        help="Seconds allowed per suite (default 900, or CLIPR_BROWSER_SUITE_TIMEOUT)")
    options = parser.parse_args()
    unknown = [name for name in options.suites if name not in SUITES]
    if unknown:
        parser.error("Unknown suite: "+", ".join(unknown))
    if options.timeout<=0:
        parser.error("--timeout must be a positive number of seconds")
    for port in (API_PORT,WEB_PORT,CHROME_PORT):
        with socket.socket() as check:
            if os.name!="nt":
                check.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
            try:
                check.bind(("127.0.0.1",port))
            except OSError:
                raise SystemExit(f"Port {port} is in use. Stop the earlier sandbox or set CLIPR_TEST_*_PORT.")
    for tool in ("node","ffmpeg","ffprobe"):
        if not shutil.which(tool):
            raise SystemExit(f"{tool} is required")

    out = ROOT/"storage"/"regression"/f"run-{time.strftime('%Y%m%d-%H%M%S')}-{uuid4().hex[:6]}"
    (out/"artifacts").mkdir(parents=True)
    # Off unless the owner sets a keep count: old sandboxes are only removed under an owner-approved rule (INF-016).
    pruned = prune_sandboxes(out.parent,out) if os.getenv("CLIPR_REGRESSION_KEEP") else []
    if pruned:
        print(f"Removed {len(pruned)} sandbox folder(s) of earlier runs; the newest are kept (CLIPR_REGRESSION_KEEP)",flush=True)
    environment = dict(os.environ,
        CLIPR_STUDIO_DIR=str(out/"studio"),CLIPR_STATE_DIR=str(out/"state"),
        CLIPR_STUDIO_ORIGIN_REGEX=rf"http://(127\.0\.0\.1|localhost):{WEB_PORT}",
        NEXT_PUBLIC_CLIPR_API_PORT=str(API_PORT),CLIPR_WEB_DIST_DIR=DIST,
        GEMINI_API_KEY="",CLIPR_GEMINI_FREE_PROJECT="",
        CLIPR_LONG_FORM="1",
        CLIPR_LANGUAGE_LOOKUP="0",              # UIX-042: no YouTube metadata request from the sandbox
        CLIPR_YOUTUBE_API_KEY="",CLIPR_YOUTUBE_MOCK="1",   # DSC-001: Discover serves labelled samples; never YouTube
        CLIPR_TEST_API=f"http://127.0.0.1:{API_PORT}",CLIPR_TEST_WEB=f"http://127.0.0.1:{WEB_PORT}",
        CLIPR_TEST_BROWSER_PORT=str(CHROME_PORT),CLIPR_TEST_FIXTURE=str(out/"fixture.mp4"),
        CLIPR_TEST_FIXTURE_SECONDS=str(FIXTURE_SECONDS),CLIPR_TEST_ARTIFACTS=str(out/"artifacts"),
        CLIPR_TEST_PYTHON=sys.executable,
        CLIPR_TEST_SANDBOX=str(out),
        CLIPR_STUDIO_WHISPER_MODEL=str(out/"recognition-fixture"),
        CLIPR_TRANSCRIPT_CHUNK_SECONDS="30",CLIPR_TRANSCRIPT_OVERLAP_SECONDS="0",
        # Saved answers stand in for the model on the transcript highlight route. Rows r00000 to r00011 of the suite's subtitles.
        CLIPR_STUDIO_HIGHLIGHT_ANSWERS=str(out/"highlight-answers.json"),
        # PUB-003: saved answers stand in for the model on the publishing text route, one per output language. "Save to
        # a folder" writes inside the sandbox, whatever the owner's own CLIPR_EXPORT_DIR is.
        CLIPR_STUDIO_PUBLISHING_ANSWERS=str(out/"publishing-answers.json"),CLIPR_EXPORT_DIR=str(out/"exports"))
    (out/"publishing-answers.json").write_text(json.dumps(PUBLISHING_ANSWERS,ensure_ascii=False),encoding="utf-8")
    (out/"highlight-answers.json").write_text(json.dumps({"0":{"highlights":[
        dict(startRow="r00001",endRow="r00004",title="Rows one to four",reason="Saved answer",topic="first",score=80),
        dict(startRow="r00007",endRow="r00010",title="Rows seven to ten",reason="Saved answer",topic="second",score=70)]}}),encoding="utf-8")
    build(environment,out/"build.log")
    fixture(out/"fixture.mp4")
    print(f"Sandbox: {out}",flush=True)
    commands = [
        ([sys.executable,"-m","uvicorn","studio.api:app","--host","127.0.0.1","--port",str(API_PORT)],ROOT),
        ([sys.executable,"-m","studio.worker"],ROOT),
        ([shutil.which("node"),"node_modules/next/dist/bin/next","start","--hostname","127.0.0.1","--port",str(WEB_PORT)],WEB),
    ]
    children, failed, results = [], False, []
    log = (out/"services.log").open("wb")
    try:
        for command,folder in commands:
            children.append(subprocess.Popen(command,cwd=folder,env=environment,stdout=log,stderr=log,
                creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0)))
        deadline = time.time()+60
        while True:
            try:
                fetch(f"http://127.0.0.1:{WEB_PORT}/api/projects")
                break
            except OSError:
                if time.time()>deadline or any(child.poll() is not None for child in children):
                    raise SystemExit(f"The sandbox Studio did not start. See {out/'services.log'}")
                time.sleep(.25)
        if options.serve:
            print(f"Sandbox Studio: http://127.0.0.1:{WEB_PORT} (API {API_PORT}). Ctrl+C to stop.",flush=True)
            print("Suite environment:",flush=True)
            for name in sorted(environment):
                if name.startswith("CLIPR_TEST_"):
                    print(f"  {name}={environment[name]}",flush=True)
            while all(child.poll() is None for child in children):
                time.sleep(1)
            raise SystemExit("A sandbox service stopped")
        for name in options.suites or list(SUITES):
            started = time.time()
            code = run_suite([shutil.which("node"),str(ROOT/"tests"/SUITES[name])],ROOT,environment,options.timeout)
            if code=="timeout":
                print(f"FAIL  {name}: timed out after {options.timeout} s; its processes were stopped",flush=True)
            results.append((name,code,time.time()-started))
        usage = fetch(f"http://127.0.0.1:{API_PORT}/api/usage")
        spent = bool(usage["calls"]) or usage["youtubeSecondsReserved"]>0
        print("\nSuite results")
        for name,code,seconds in results:
            print(f"  {'PASS' if code==0 else 'FAIL'}  {name:<10} {seconds:6.1f} s" + ("" if code==0 else f"  (timed out after {options.timeout} s)" if code=="timeout" else f"  (exit {code})"))
        print(f"  Sandbox provider usage: {json.dumps(usage['calls'])}, {usage['youtubeSecondsReserved']} YouTube seconds")
        failed = spent or any(code!=0 for _,code,_ in results)
        if spent:
            print("  FAIL  the sandbox recorded provider usage")
    except KeyboardInterrupt:
        pass
    finally:
        stop(children)
        log.close()
    if failed:
        print(f"Kept for diagnosis: {out}")
        raise SystemExit(1)
    if not options.keep and not options.serve:
        shutil.rmtree(out,ignore_errors=True)


if __name__=="__main__":
    main()
