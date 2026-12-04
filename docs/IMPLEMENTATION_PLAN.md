# Delivery plan

This file holds the delivery strategy by milestone. Individual tasks, their priorities and their acceptance criteria are in [the roadmap](ROADMAP.md).

## Active milestone

Feature-freeze stabilisation covers live Director validation, independent editorial review and release readiness. The single-request V2 Travel verification confirmed structural compatibility for this response. The late arch payoff remains missing from the selected clip. Review the findings before further experiments. Independent editorial ratings remain pending. [Travel results](OBSERVATION_TRAVEL_RESULT.md) · [Latest checkpoint](WORK_LOG.md)

## Phase 3 audit

The Phase 2 YouTube modes, SQLite Gemini quota guard, local CLI, subtitle providers, crop tracking and editorial rubric remain in use. The Studio now adds persistent projects, candidate decisions, editable timelines, a separate worker and initial dashboard, configuration, processing, preview and editing screens.

Caption design, render settings and two-person layout are implemented. Complex-script rendering has a synthetic shaping check. Speech accuracy, active-speaker identification and cross-platform performance still need representative tests. Studio provides a single-user loopback workflow. Authentication for shared hosting, detailed stage telemetry from within inference, and comprehensive storage cleanup remain deployment work.

| Milestone | Work and exit check |
| --- | --- |
| 1a · Local renderer | Completed. Inspect footage, validate an editable plan, render a vertical MP4 and decode the result in a repeatable test. |
| 1b · Intelligent selection | Transcript and Files API selection verified with Flash Lite. Router, quota ledger and deferred queue implemented. Review editorial quality on authorised footage and validate advanced candidates. |
| 1c · Speech and quality | Caption reuse, selected-clip ASR and optional forced alignment implemented. Benchmark with independent multilingual annotations and compare recognisers on target hardware. |
| 2 · Intelligent edits | Initial YuNet tracking, smoothed crop keyframes and hybrid verification delivered. Broader subject preservation and independent quality review remain open. |
| 3 · Studio foundation | Local API, queue, editor, four caption templates and verified export delivered. Shared-host authentication, broader storage cleanup and deployment checks remain open. |
| 4 · General-purpose intelligence | Planned. Follow the classification-to-benchmark sequence in the active Phase 4 plan. |
| Later · Deployment readiness | Benchmark the target host, enforce resource ceilings, verify isolation and request deployment approval. |

Independent review remains part of the exit criteria for each new analysis and editing capability.
