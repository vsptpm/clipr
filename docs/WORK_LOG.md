# Clipr development handoff

## Resume here

- **Current milestone:** Version 3 stories render locally. The two-cut and reordered exports passed decoded media checks. Resume with live story evidence validation when the free-tier allowance and provider are available. [Story timeline workflow](STORY_TIMELINE.md) · [Phase 4 plan](PHASE_4_PLAN.md)
- **Product direction:** General-purpose YouTube-to-Shorts/Reels editing. Speech is one useful signal. Silent visual moments, screen content, demonstrations and sound-driven events deserve their own evidence.
- **Code baseline:** `b2a1b33` on `main`. The agreed Phase 4 requirements are in the [source brief](PHASE_4_BRIEF.md).
- **Last verification:** On December 3, 2026, all 31 Windows tests passed with `.venv/Scripts/python.exe -m unittest discover -s tests -q` and an isolated `CLIPR_STATE_DIR`. `npm.cmd run build` passed in `apps/web`. The authorised EduWiki exports and intermediate comparison are under ignored `storage/story-bench`. [Benchmark measurements](BENCHMARKS.md)
- **Local setup:** [STUDIO.md](STUDIO.md) lists the API, worker and frontend commands. Local uploads, model files, secrets, databases and exports are ignored by Git. Establish the required environment separately on a new machine. Existing verified outputs and quota observations are described in [BENCHMARKS.md](BENCHMARKS.md).
- **Known constraints:** Independent editorial ratings, multilingual ASR and alignment accuracy, and cross-platform performance remain pending. Agentic and batched visual paths remain experimental. Keep the free-tier and local CPU defaults.

## Checkpoints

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
