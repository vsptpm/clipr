# Clipr development handoff

## Resume here

- **Current milestone:** Live full and compact Gemini stories succeeded from saved evidence. The compact story was played, exported, reordered and re-exported in Chrome. Resume with independent review and a broader rights-cleared sample. The feature freeze remains active. [Gemini reliability](GEMINI_RELIABILITY.md) · [Benchmarks](BENCHMARKS.md)
- **Product direction:** General-purpose YouTube-to-Shorts/Reels editing. Speech is one useful signal. Silent visual moments, screen content, demonstrations and sound-driven events deserve their own evidence.
- **Code baseline:** `dc5ead0` on `main` delivered multi-segment editing. The Editing Director extends that implementation.
- **Last verification:** On December 3, 2026, 38 Windows tests passed and `npm.cmd run build` succeeded in `apps/web`. The live compact report and exports were verified in the isolated Chrome workflow. Request logs and independent review materials are under ignored `storage/stabilisation`. [Benchmark measurements](BENCHMARKS.md)
- **Local setup:** [STUDIO.md](STUDIO.md) lists the API, worker and frontend commands. Local uploads, model files, secrets, databases and exports are ignored by Git. Establish the required environment separately on a new machine. Existing verified outputs and quota observations are described in [BENCHMARKS.md](BENCHMARKS.md).
- **Known constraints:** Independent editorial ratings, multilingual ASR and alignment accuracy, and cross-platform performance remain pending. Agentic and batched visual paths remain experimental. Keep the free-tier and local CPU defaults.

## Checkpoints

### December 3, 2026 · Stabilisation and live story acceptance

- Added quota-accounted connectivity probes, request metadata, compact evidence-ID compilation, cached evidence provenance and a labelled deterministic fallback. The full schema remains the default after the small comparison.
- A minimal JSON timeout and an early compact HTTP 503 established two different failure modes. Both full and compact story requests later succeeded. The compact plan used 879 measured tokens, compared with 1,694 for full, and both used zero YouTube video seconds.
- The compact live plan passed browser playback, approval, 450-frame export, reordering and re-export with zero additional Gemini calls. Decoded picture samples matched the original source ranges. Authorised education and Malayalam speech exports and a captioned Blender check supplement the silent scenic story.
- Blank independent review sheets and attributed MP4s are packaged in `storage/stabilisation/review/clipr-independent-review.zip`. Leave human scores blank until reviewers compare the exports with their sources.
- Prepared a dedicated Oracle runtime and systemd templates. No deploy or host changes were made. Capture read-only host inventory before selecting resource ceilings. [Oracle deployment readiness](ORACLE_READINESS.md)

### December 3, 2026 · Editing Director and browser workflow

- Studio supports Auto, Continuous highlight and Story with optional pacing and preferred duration. The Director applies flexible category guidance and compiles reviewed fields into existing timelines.
- CLI saved-evidence mode can plan against matching analysis and permitted captions without consuming YouTube input duration. Tested cache replay and approval, rendering and reordered re-export using a mocked provider response. The two renders made no additional Gemini calls.
- Found that an injected endpoint-security script blocked browser parsing. The local test runner filters that request in its isolated Chrome session. Dashboard, edit, source preview and MP4 playback were exercised through the production Next.js build, FastAPI and a separate worker.
- The EduWiki live video attempt was deferred before contacting Gemini. A single saved-evidence request returned HTTP 503 with no token meter. The tests establish the application workflow. Live AI output quality and independent editorial scores remain pending.
- Resume with the evidence comparison in [BENCHMARKS.md](BENCHMARKS.md) after quota resets. Collect separate human ratings for continuity, pacing and source meaning using `engine.editorial_review`.

### December 3, 2026 · Ordered story editing and export

- Added version 3 timelines, the shared source/output map, and a version 2 highlight migration. Segment IDs preserve the identity of repeats and edits. The existing approved-job and immutable source paths handle story export.
- Studio can convert a highlight, edit cuts and captions, preview the source sequence, and reorder using buttons. The local browser source preview omits the export composition. Use the final MP4 to review exact framing and caption appearance.
- The API and worker round trip passed. Headless Chrome did not load the dashboard in the browser check, so cross-cut playback still needs browser verification.
- Decoded two-cut regression exports confirmed order, tones, captions, correct frames and preserved source bounds in both directions. A separate EduWiki run compared one filtergraph against intermediate MP4 concatenation.
- Optional Gemini stories reuse the existing analysis request. A live video request was deferred by the shared duration allowance. Transcript attempts returned HTTP 503, so the updated response format remains verified with mocked responses only.
- Next run the approved provider comparison from [BENCHMARKS.md](BENCHMARKS.md) when the shared allowance resets. Check each AI story for evidence and continuity against the actual source. Continue subject-aware framing and cross-platform performance checks after that review.

### December 3, 2026 · First Phase 4 implementation

- Added local category hints and explainable routing using supplied metadata and permitted captions. The Studio worker sends the project title and optional category override to the existing YouTube engine.
- Extended the editorial response in the same request. Analysis reports preserve local hints separately from model observations. Transcript-only results exclude visual and audio claims. Category weights and the original model score are saved for review. Hybrid retains selective visual checks and preserves transcript evidence when a candidate is refined.
- Added full-frame framing with an editable Studio default for protected content. The layout preserves source edges and fits the original composition inside the vertical canvas. Caption and audio recommendations remain advisory.
- Tests cover captioned travel routing, mixed category hints, audio and visual evidence isolation, Studio candidate defaults and pixel-level edge preservation. The updated response schema has local coverage. Live provider validation and independent editorial ratings are pending.
- Next implement an ordered source-segment timeline with explicit cut order and clip-relative captions. Begin with a two-segment test that verifies reorder, original audio, boundary timing and re-export. Keep the Phase 3 single-interval path supported.

### December 3, 2026 · Phase 4 scope and audit

Preserved the Phase 4 brief and checked the actual YouTube routing, Studio configuration, timeline validators, render path and tests. Recorded the current gaps and ordered implementation steps. This checkpoint changed documentation. The first coding task is a local classifier with evidence and unknowns, followed by routing integration.

### Phase 3 baseline · `b2a1b33`

Studio, durable jobs, editing, caption templates and export were delivered. Chrome played an approved export. A subtitle correction saved in Studio was rendered from local media. The baseline passed 21 tests and the production frontend build. The [Phase 3 benchmark record](BENCHMARKS.md) includes the authorised sample, measurements and remaining quality work.

## Update this log when stopping work

Add a dated checkpoint after a meaningful implementation, benchmark, decision, or blocker. Keep the resume section current. Record the change and related paths, the commit or branch when available, the exact verification command and result, and the next action. Put product status in [PROJECT_STATUS.md](PROJECT_STATUS.md), measurements in [BENCHMARKS.md](BENCHMARKS.md), and lasting design choices in [DECISIONS.md](DECISIONS.md). Keep unsuccessful and deferred results distinguishable from measured successes.

```markdown
### YYYY-MM-DD · Step and status
- Changed
- Verified (command, fixture, result)
- Decisions or blockers
- Next concrete action
```
