# Architecture

## Studio foundation

The Next.js interface creates and edits projects through a loopback FastAPI service. SQLite in WAL mode stores versioned clip edits, source and subtitle references, jobs, stage events and the published media location. The worker snapshots approvals and render settings, calls existing CLI entry points in a subprocess, then records completed candidates or media. A dedicated worker lock serialises jobs and an engine render lock still applies to FFmpeg. Uploaded source files have generated immutable storage names. Edits and queue events leave the originals intact. Gemini and rendering remain separate jobs. [Local Studio workflow](STUDIO.md)

## YouTube-native intake

New analysis starts from a public YouTube URL. The standalone command sends permitted source-time captions or passes the canonical URL directly to Gemini. Clipr reserves model and project quotas and validates the structured results against the source or segment duration. Analysis requires no media transfer or decoding on the Clipr host.

Reviewers use the official embed to preview and approve clips. Rendering consumes the approved timeline and a matching authorised local original. See [YouTube analysis](YOUTUBE_ANALYSIS.md).

The current CLI loads a versioned JSON edit plan, probes a local file, validates every interval, then renders one clip at a time. A temporary directory on the destination filesystem isolates each batch. The completed folder is renamed into place only after the renders and report succeed.

After approval, each clip independently resolves its best available caption track, local ASR fallback and optional audio alignment. The renderer consumes editable decisions and highlights verified text matches at measured word boundaries. See the [caption pipeline](CAPTION_PIPELINE.md).

The Gemini router combines exact IDs returned by the official SDK, successful capability probes and ordered model profiles. The SQLite state under `storage/ai/` persists the catalogue, probe history, quota reservations and actual token usage, selection results and deferred projects. Analysis and rendering use separate cross-process SQLite locks. Completed analysis is cached before rendering. Deferred projects can resume through `python -m engine resume` with the original source and settings. See [account evidence and operating limits](COST_ANALYSIS.md).

## Phase 4 extension points

The local classifier uses supplied metadata and permitted captions before automatic routing. The router records which evidence selected the strategy. The existing Gemini request and quota path carry the versioned evidence, editorial direction and optional story proposals. Picture and audio observations remain separate from local content hints. Studio maps supported layout recommendations into editable timeline data, and FFmpeg can preserve the complete source frame. [Phase 4 implementation plan](PHASE_4_PLAN.md)

Version 3 adds ordered cuts to the highlight timeline. Source annotations stay anchored to the immutable source. The shared frame mapping produces output bounds for Studio and FFmpeg and identifies repeated footage by segment ID. The worker snapshots the approved revision as before. It assembles independently framed cuts and sample-trimmed audio in one encode, then publishes only after validation. Version 1 and 2 exports remain supported. [Story timeline schema and workflow](STORY_TIMELINE.md)

See [scope and directory ownership](PROJECT_STRUCTURE_AND_SCOPE.md) and [processing constraints](VIDEO_PROCESSING.md).
