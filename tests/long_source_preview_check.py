"""Seek and play a long source in headless Chrome the way the editors preview it: one <video> element fed by a
FileResponse, as Studio's /api/projects/{key}/source route does, moved with currentTime.

    python tests/long_source_preview_check.py SOURCE.mp4 [--at 300 3873 7505]

This is not a Studio test. Studio refuses a project longer than its duration limit, so the editor pages cannot be opened
on such a source; this checks only the mechanics they rely on: byte-range serving, seeking far into the file and
playing from there. It runs its own server on a spare port and never touches a Studio port.
"""
import argparse
import json
import os
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.responses import FileResponse, HTMLResponse

ROOT = Path(__file__).resolve().parents[1]
PAGE = "<!doctype html><title>long source preview</title><video id=v src=/source preload=metadata muted playsinline></video>"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("--at", type=float, nargs="*", default=[300.0, 3873.0, 7505.0])
    parser.add_argument("--artifacts", type=Path, default=None)
    args = parser.parse_args()
    app = FastAPI()
    app.get("/")(lambda: HTMLResponse(PAGE))
    app.get("/source")(lambda: FileResponse(args.source, media_type="video/mp4", headers={"Cache-Control": "no-store"}))
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    if port in (8010, 3011):
        raise SystemExit("Refusing a Studio port")
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    threading.Thread(target=server.run, daemon=True).start()
    while not server.started:
        time.sleep(0.05)
    artifacts = args.artifacts or args.source.parent/(args.source.stem+"-preview")
    artifacts.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, CLIPR_TEST_FIXTURE="none", CLIPR_TEST_ARTIFACTS=str(artifacts), CLIPR_PREVIEW_URL=f"http://127.0.0.1:{port}/",
               CLIPR_PREVIEW_AT=json.dumps(args.at))
    done = subprocess.run(["node", str(ROOT/"tests"/"long_source_preview_check.mjs")], cwd=ROOT, env=env)
    server.should_exit = True
    sys.exit(done.returncode)


if __name__ == "__main__":
    main()
