# Analysis routing and cache compatibility

## Source classification

Studio previously passed the editable project title as the source title. The saved `-0EJRimOuVE` gaming fixture selected visual-first with “0 A.D. Alpha 21 Ulysses Trailer” and audio-visual with “Rerun gaming 0 A.D.” Both routes used low-resolution video. The renamed title introduced the gaming keyword, changed the classification context and changed the analysis request.

Studio now records the verified YouTube title from its existing metadata endpoint once per video ID. Analysis jobs snapshot that title. The first analysis without verified metadata freezes an empty title and uses the available caption evidence or deterministic fallback. Studio does not fetch metadata when admitting a job. Previously queued jobs ignore their stored project title and use the source-level record. Projects that lack verified source metadata may therefore classify differently on their first run after upgrading. The source snapshot is intentionally stable for that local database. The CLI's explicit `--source-title` and `--source-description` remain available for known source metadata.

Explicit analysis mode takes precedence over automatic routing. An explicit genre determines the classification profile and still informs the automatic route when mode is Auto. The permitted caption input can change classification, routing and request compatibility. The project name and caption appearance do not participate.

## Reuse and invalidation

- The cache identifies the YouTube video ID, source duration and source revision when supplied. Studio currently does not obtain source revisions from YouTube. A source replaced behind the same ID and duration requires explicit invalidation when no revision is available.
- Compatibility also covers the actual model, resolved stage mode, prompt version, request prompt, source inputs, response schema and output budget, and local validation and compilation settings. The source input hash covers transcript text and timing, native video configuration including sampling and offsets, or the evidence passed to replanning. File names do not distinguish identical transcript inputs.
- Evidence stages cache the results of their existing requests, including candidate selection, transcript ranking and visual verification. Those requests can also produce editorial recommendations. A change to instructions can therefore require a fresh evidence-stage request when the instructions are part of it. Saved-evidence Director requests have a separate planning identity. Changing the planning schema does not discard the underlying evidence. Full remains the default.
- Cache results contain provider output and its validated recommendations. Independent Studio edits, approvals, project IDs, caption corrections and renders stay in the project database. Importing compatible candidates preserves timelines that already exist in that project.
- Reports record per-model `cacheChecks` with the layer and reasons such as `compatible-request`, `request-changed`, `no-result` and `legacy-request-unverified`. A changed request lists the fields that differ from the closest compatible-format result. Hybrid reports keep each stage's diagnostics. Studio completion detail shows when it reused analysis.
- The existing cache endpoint reports counts by evidence, planning and legacy. Explicit invalidation clears both layers and legacy results for that video across projects under the analysis lock. It preserves captions, quota accounting, existing candidate imports and edits.
- Legacy results lack a fingerprint of the actual prompt, schema and request settings. Their rows and saved reports remain available for inspection or explicit saved-evidence planning. The server does not replay those rows automatically. Recreated compatible requests are cached under the new identity after a successful run.

Cache lookup precedes quota admission. The shared analysis lock serialises lookup through publication for CLI and Studio requests. Studio stages cache entries privately and publishes them only after its job commits the successful import. A cancelled, deferred, failed or empty run cannot publish a reusable Studio result. Standalone CLI requests can retain successful individual stages even if another stage fails. A cache hit makes no provider reservation for the reused request. A real provider attempt can still consume quota even if cancelled or rejected later.

## Offline coverage

The opt-in v2 temporal contract changes its schema, prompt and validation fingerprint. Existing v1 reports remain inspectable. Replaying diagnostics requires a v2 replay envelope. [Observation contract](OBSERVATION_CONTRACT.md)

The regression uses the archived gaming titles, a fake Gemini responder and temporary SQLite databases. It checks renamed and parallel projects, independent edits, explicit overrides, source isolation, model and prompt versions, schema and sampling changes, transcript contents, invalidation, and failure and cancellation. This covers the local routing, cache and quota logic. Live Gemini cache behaviour was outside this validation.

The backend suite passed 61 tests. The isolated Windows browser run passed 129 checks across all seven suites and recorded zero provider usage. TypeScript and the isolated production build also passed. Read-only live measurements before and after were identical. The ledger held 71 calls, 330,340 input tokens and 15,921 output tokens. Current-day usage stayed at 8 calls and 562.898 reserved YouTube seconds. The active worker and job counts were unchanged.
