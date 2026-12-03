# Project structure and scope

Clipr is a private, zero-additional-cost, general-purpose YouTube-to-Shorts/Reels editor. The current workflow analyses a public YouTube URL and renders approved cuts from matching authorised local media. Phase 4 extends the workflow to varied content, including speech-light and silent highlights. See the [original project brief](PROJECT_BRIEF.md) and [Phase 4 brief](PHASE_4_BRIEF.md).

## Current layout

| Path | Responsibility |
| --- | --- |
| apps/web/ | Next.js Studio for projects, candidate review and editing |
| studio/ | Loopback FastAPI service, SQLite state and separate worker |
| engine/youtube.py and engine/hybrid.py | Native YouTube analysis and selective visual verification |
| engine/project.py | Caption-first processing entry point and project reporting |
| engine/captions.py and engine/providers.py | Common cue schema, quality checks, cache, authorised retrieval, ASR and alignment |
| engine/selection.py and engine/metrics.py | Transcript-first Gemini selection and project benchmarks |
| engine/__main__.py | CLI, batch lifecycle and measured export report |
| engine/media.py | Probe source streams, burn timed captions and encode the selected intervals |
| engine/timeline.py | Validate clip and caption timing and excessive overlap |
| examples/timeline.json | Editable one-clip example |
| tests/test_engine.py | Timeline unit tests and a real encode/decode smoke test |
| docs/ | Requirements, decisions, research, benchmarks and delivery status |
| storage/ and exports/ | Generated local media and successful batches, excluded from Git |

## Planned layout

Extend the existing engine and Studio directories as Phase 4 adds classification, recommendations, new layouts and multi-segment timelines. The existing `examples/` directory holds evaluation manifests. Deployment configuration remains a later milestone after host verification.

## Product boundaries

- **Selection.** Request 3–10 self-contained highlights when the source supports them. Keep titles, timestamps, editorial scores and selection rationale. Allow fewer good clips.
- **Editing.** Benchmark English, Hindi, Malayalam and mixed speech. Support four caption styles, single-speaker tracking, manual crop, trim and caption correction.
- **Delivery.** Provide project creation, progress, retry/cancel, previews, individual and batch downloads and watermark-free 1080 × 1920 MP4.
- **Operations.** Use local transcription and rendering, durable jobs, one worker initially, configurable limits and a strict zero-paid-API budget.
- **Deferred.** Public multi-tenancy, billing, auto-posting, dubbing, voice cloning, generative footage, professional timeline editing and distributed processing are outside the MVP.
