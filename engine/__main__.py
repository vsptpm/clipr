import argparse
import json
import sys
import subprocess
import time
from pathlib import Path
from uuid import uuid4

from .media import probe, render
from .timeline import END_SLACK, validate
from . import project, youtube
from .routing import load_settings


def main():
    load_settings()
    from .runtime import check_engine
    check_engine()          # INF-020: the worker's code, or nothing
    parser = argparse.ArgumentParser(description="Inspect local MP4/MOV footage or render an edit plan")
    commands = parser.add_subparsers(dest="command", required=True)
    from . import download
    download.arguments(commands.add_parser("download",help="Download one rights-confirmed YouTube source locally"))
    youtube.arguments(commands.add_parser("youtube",help="Analyse a public YouTube URL without downloading media"))
    commands.add_parser("resume",help="Process due Gemini projects from the durable queue")
    project.arguments(commands.add_parser("process", help="Reuse captions and render a reviewed timeline"))
    for name in ("inspect", "render"):
        cmd = commands.add_parser(name)
        cmd.add_argument("--input", required=True, type=Path)
        if name == "render":
            cmd.add_argument("--timeline", required=True, type=Path)
            cmd.add_argument("--confirm-rights", required=True, action="store_true")
            cmd.add_argument("--output", type=Path, default=Path("exports"))
            cmd.add_argument("--min-duration", type=float, default=1)
            cmd.add_argument("--max-duration", type=float, default=60)
    from . import transcript
    transcript.arguments(commands.add_parser("transcript", help="Build or resume a whole-source timed transcript (opt-in)"))
    from . import highlights
    highlights.arguments(commands.add_parser("highlights", help="Recommend highlights from a whole-source transcript (opt-in)"))
    args = parser.parse_args()
    if args.command=="download":
        download.execute(args)
        return
    if args.command=="highlights":
        raise SystemExit(highlights.execute(args))
    if args.command=="transcript":
        raise SystemExit(transcript.execute(args))
    if args.command=="youtube":
        raise SystemExit(youtube.execute(args))
    if args.command=="resume":
        from .worker import resume
        resume()
        return
    if args.command == "process":
        project.process(args)
        return
    started = time.monotonic()
    source = args.input.resolve()
    meta = probe(source)
    if args.command == "inspect":
        print(json.dumps(meta, indent=2))
        return
    plan = json.loads(args.timeline.read_text(encoding="utf-8-sig"))
    clips = validate(plan, meta["duration"], args.min_duration, args.max_duration, END_SLACK)
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=True)
    destination = root / f"run-{uuid4().hex}"
    from .workspace import workspace
    # LFA-012: an owned, marked folder, so a render that is stopped leaves nothing after the next sweep of this folder.
    with workspace("export", root=root) as work:
        batch = work / "batch"
        batch.mkdir()
        for i, clip in enumerate(clips, 1):
            details = render(source, meta, clip, batch / f"clip-{i:02}.mp4", work)
            if details and "mapping" in details:
                clip["mapping"] = details["mapping"]
        report = dict(source=source.name, metadata=meta, elapsedSeconds=round(time.monotonic()-started, 3),
                      outputBytes=sum(p.stat().st_size for p in batch.glob("*.mp4")))
        (batch / "timeline.json").write_text(json.dumps(plan, indent=2, ensure_ascii=False), encoding="utf-8")
        (batch / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        batch.rename(destination)
    print(destination)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired) as exc:
        sys.exit(f"clipr: {exc}")
