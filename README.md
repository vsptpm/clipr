# Clipr

Clipr is a general-purpose YouTube-to-Shorts/Reels editor. Phase 4 expands highlight selection beyond speech to use visual action, sound and story evidence across varied content. [Roadmap](docs/ROADMAP.md) · [Resume development](docs/WORK_LOG.md) · [Phase 4 plan](docs/PHASE_4_PLAN.md)

## Personal MVP: v0.1.0-mvp (December 2026)

The first release is for the owner's personal use on this Mac. It covers English podcasts and Malayalam vlogs, end to end and offline: YouTube URL, authorised 480p download, local transcript, opt-in **Smart offline highlights** (English, Malayalam and mixed), review and editing, and a 1080 × 1920 export. No paid service, and no model beyond those already installed.

- **Start:** `./start.sh`, then open <http://127.0.0.1:3011>. Stop with Ctrl+C.
- **How to use it day to day, recommended settings, known limitations, backup, recovery and rollback:** [MVP guide](docs/MVP_GUIDE.md).
- **What was accepted, what is still open, and the release backup:** [release report](docs/RELEASE_v0.1.0-mvp.md).
- **Limits:**
  - English Smart offline has no owner acceptance evidence yet (EVL-022), and the Malayalam evidence is 2 of 2 clips on one vlog.
  - Clips are judged on structure, not on predicted views.

## Studio and engine

Clipr Studio provides project setup, candidate review, a short-form editor and a persistent local rendering queue. Run `start.cmd` (or `python -m studio`) from this directory to check requirements and start it. [Studio guide](docs/STUDIO.md) · [Real-world validation](docs/REAL_WORLD_VALIDATION.md)

Start with a public YouTube URL through `python -m engine youtube`. The command returns structured recommendations, measured usage and an optional embedded review sheet. [YouTube analysis and preview](docs/YOUTUBE_ANALYSIS.md)

Use `python -m engine process` to render a reviewed timeline. It can reuse creator or automatic subtitle tracks and supports optional local transcription and audio alignment. See the [caption workflow and benchmark format](docs/CAPTION_PIPELINE.md).

The offline Python CLI can inspect authorised MP4/MOV media and render a hand-edited timeline. It needs Python 3.10+ and FFmpeg/FFprobe with libx264, libass and the scale filter's reset_sar option. Tested with Python 3.14.3 and FFmpeg 8.1.2. The offline quickstart needs only those tools.

## Try the renderer

Run from this directory. The first command creates three seconds of original test footage. Use a fresh filename or skip it if the file already exists.

```sh
ffmpeg -n -f lavfi -i testsrc2=size=640x360:rate=30 -f lavfi -i sine=frequency=440 -t 3 -c:v libx264 -c:a aac demo.mp4
python -m engine inspect --input demo.mp4
python -m engine render --input demo.mp4 --timeline examples/timeline.json --confirm-rights
python -m unittest discover -s tests -v
```

The renderer prints the new export folder. Open `clip-01.mp4` there. Use `--confirm-rights` for material you own or have permission to edit. Use a local source at least two seconds long for the example. Adjust source-relative clip boundaries and clip-relative caption cues in the JSON file to edit your own footage. Every run preserves its timeline and a measured render report. Change limits through shell environment variables listed in [.env.example](.env.example).

[Structure and scope](docs/PROJECT_STRUCTURE_AND_SCOPE.md) · [Implementation plan](docs/IMPLEMENTATION_PLAN.md) · [Project status](docs/PROJECT_STATUS.md) · [Original brief](docs/PROJECT_BRIEF.md)

## Native macOS development

Follow [macOS setup](docs/MACOS_SETUP.md), then run `./start.sh` for Studio at <http://127.0.0.1:3011>. [Apple Silicon measurements and remaining blockers](docs/M4_BENCHMARKS.md). Windows `start.cmd` remains supported.
