# Project structure and scope

Clipr is a private, zero-additional-cost editor for podcasts, interviews, tutorials and other speech-led footage. Its MVP takes an authorised upload or public YouTube analysis URL through highlight selection, vertical reframing, caption review and downloadable MP4 exports. The complete requirements are preserved in [the project brief](PROJECT_BRIEF.md).

## Current layout

| Path | Responsibility |
| --- | --- |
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

Add `apps/web/` for the Next.js workspace, `services/api/` for FastAPI and the SQLite job worker, and `packages/contracts/` for shared schemas as those milestones start. Split transcription, intelligence, tracking and rendering into engine modules when implemented. Storage will isolate sources, scratch files, proxies, audio, transcripts, analysis, tracking data, previews and exports. Add `benchmarks/` for rights-cleared evaluation manifests and `infrastructure/` for deployment configuration after host verification.

## Product boundaries

- **Selection.** Request 3–10 self-contained highlights when the source supports them. Keep titles, timestamps, editorial scores and selection rationale. Allow fewer good clips.
- **Editing.** Benchmark English, Hindi, Malayalam and mixed speech. Support four caption styles, single-speaker tracking, manual crop, trim and caption correction.
- **Delivery.** Provide project creation, progress, retry/cancel, previews, individual and batch downloads and watermark-free 1080 × 1920 MP4.
- **Operations.** Use local transcription and rendering, durable jobs, one worker initially, configurable limits and a strict zero-paid-API budget.
- **Deferred.** Public multi-tenancy, billing, auto-posting, dubbing, voice cloning, generative footage, professional timeline editing and distributed processing are outside the MVP.
