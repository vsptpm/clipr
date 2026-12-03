# Delivery plan

## Phase 3 audit

The Phase 2 YouTube modes, SQLite Gemini quota guard, local CLI, subtitle providers, crop tracking and editorial rubric remain in use. The Studio now adds persistent projects, candidate decisions, editable timelines, a separate worker and initial dashboard, configuration, processing, preview and editing screens.

Caption design, render settings and two-person layout are implemented. Complex-script rendering has a synthetic shaping check. Speech accuracy, active-speaker identification and cross-platform performance still need representative tests. Studio provides a single-user loopback workflow. Authentication for shared hosting, detailed stage telemetry from within inference, and comprehensive storage cleanup remain deployment work.

| Milestone | Work and exit check |
| --- | --- |
| 1a · Local renderer | Completed. Inspect footage, validate an editable plan, render a vertical MP4 and decode the result in a repeatable test. |
| 1b · Intelligent selection | Transcript and Files API selection verified with Flash Lite. Router, quota ledger and deferred queue implemented. Review editorial quality on authorised footage and validate advanced candidates. |
| 1c · Speech and quality | Caption reuse, selected-clip ASR and optional forced alignment implemented. Benchmark with independent multilingual annotations and compare recognisers on target hardware. |
| 2 · Intelligent edits | Evaluate detection, track smoothing and scene transitions. Persist crop keyframes, add caption styles and compare preview and export. |
| 3 · Private API | Add project storage, bounded ingestion, persistent jobs, cancellation, retry, cleanup and progress events. Test crash recovery. |
| 4 · Editor | Build project creation, processing, gallery, timeline controls, settings and batch export against real job data. |
| 5 · Deployment readiness | Benchmark the target host, enforce resource ceilings, verify isolation and request deployment approval. |

Phase 1 completes when meaningful clips from authorised speech footage have valid refined times, readable automatic captions, synchronised sound and reproducible local exports within the free budget.
