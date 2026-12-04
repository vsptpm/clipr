# Observation contract and timestamp reliability

## Audit and historical limits

The v1 request described six required fields in prose. Its schema declared those fields as optional properties and its validator collapsed missing fields, wrong types, unknown values and bad timing into broad counters. This is a confirmed mismatch. The historical food and travel reports, comparison ZIP, result rows and provider probe records retain counts and candidate-level text. None preserves the eight rejected independent rows. The provider request used `store=false`. The cause of those individual rejections remains unknown.

The saved travel candidate audit places the arch at 140–155.897 s in the provider response. That response was for the full 115.897 s source without offsets. The historical rounding rule could only fix an end at the immediately following whole second. This proposal starts 24.103 s past the verified duration and ends 40.000 s past it. Neither the rounding rule nor a segment offset explains the recorded values. Why Gemini returned them is unresolved. Frame positions remain unavailable. [Historical comparison](TEMPORAL_LIVE_RESULTS.md)

## V2 contract

The opt-in visual response schema now requires both timestamp fields, event kind, modality, description and timing on each emitted row. It keeps the list optional and adds no enum-branch constraints to the provider schema. The prompt lists canonical values and calls for absolute source seconds as JSON numbers. The validator enforces exact field names and canonical kinds, modalities and timing after trimming whitespace and folding case. Plain decimal strings in fields explicitly labelled as seconds are normalised to numbers, with the original representation recorded. There are no field aliases. Null, booleans, nested field types and ambiguous timestamp strings fail validation. Missing and null observation lists have different diagnostics. An empty list is supported.

Observations use the verified duration of the submitted YouTube source. Segments use the same absolute timebase and must remain within the inspected window. The parser never shifts segment-relative values, scales millisecond-like values, rounds fractional values or clamps a range. A small segment-relative value is rejected when it falls outside the absolute segment window. For full-source requests, a plausible but incorrect value within the duration cannot be detected without source review. The v2 opt-in also skips legacy candidate timestamp snapping. Existing control and rendering compatibility behaviours remain in place. Imported observations must match the saved video and source revision. Uncertain observations remain inspectable and cannot corroborate a payoff.

Per-attempt diagnostics include row and stable diagnostic IDs, affected fields, redacted received values, normalisation records and counts. A row can contribute more than one field failure. Only valid rows enter the planning pool.

| Example | Diagnostic |
| --- | --- |
| Row 3 gives `startMs` and omits `startSeconds` | `3:unexpected-field:startMs` and `3:missing-field:startSeconds` |
| Row 2 ends at 155.897 s on a 115.897 s source | `2:outside-source:endSeconds`, received `155.897` |
| A field contains `NaN` or Infinity | `non-finite-timestamp`, with a safe numeric marker |
| An absolute segment observation begins before the inspected window | `outside-segment`, with the reported endpoints |
| A duplicate, reversed range or unsupported timing | `duplicate`, `invalid-interval` or `unsupported-uncertainty` |

The local replay envelope preserves a redacted projection of observation rows before normalisation, plus schema, prompt and video request fingerprints and a digest of the response. Free text is replaced by bounded structural representations and hashes. Malformed JSON retains its parse status and location rather than the payload. Replay reproduces supported structural and validation checks. It cannot reproduce exact provider wording, recover discarded rows or certify timing accuracy. Reports retain up to 96 rows, 24 keys per row, 192 diagnostic entries and 192 normalisations. Excess counts still appear in aggregates. Replay accepts local reports up to 8 MB. Generated reports remain under ignored local storage.

```powershell
.\.venv\Scripts\python.exe -m engine.observation_replay storage/validation/observation-contract/synthetic-replay.json
```

The v2 prompt, schema and validation contract change the cache fingerprints. Compatible legacy control requests still use their existing identity. Historical analysis files are available for explicit inspection. No new provider stage runs automatically. The full schema remains default, temporal extraction remains opt-in and Studio edits remain independent.

The grounding guard now covers broader completeness and outcome wording, including an entire step-by-step cooking process, finished product, full transformation and final reveal. When the necessary event is missing, the cut stays available as a scoped excerpt or incomplete sequence. Unsupported descriptions are replaced with a reason and AI score priority is removed. Candidate titles, hooks, summaries, rationale and segment claims are scoped together. A model category and timestamp remain provider claims. The English claim detector cannot establish semantic equivalence or prove that a story is complete.

## One-request live verification protocol

The approved protocol ran once on December 4, 2026. See the [measured request, replay and source review](OBSERVATION_TRAVEL_RESULT.md). The preflight figures below are historical estimates.

Use travel `GvVR1SV95UU` (115.897 s). It directly tests the earlier out-of-bounds result and lets a reviewer examine both structural validity and source time without sending reference intervals. Use the verified source title `CZECH SWITZERLAND 🇨🇿 // 4K TRAVEL VIDEO`, `--mode auto`, `--output-mode auto`, `--pacing auto`, `--language en`, five clip slots, 15–60 s limits, full schema, `--compare-visual-prompt revised`, `--temporal-evidence`, explicit `models/gemini-3.1-flash-lite` and `--no-retry-transient`. Keep low resolution, static 0.25 fps, native public URL, 90 s interaction timeout and `store=false`. Use no captions, manual annotations, event times or previous plan input.

An offline admission check produced a 4,739-byte schema, 16,523 estimated input tokens reserved and a 4,096 output-token cap. The previous trial metered 5,602 input tokens. The single attempt was budgeted for 115.897 YouTube seconds. The preflight guard reported 1,150.630 of 23,040 seconds used, leaving 21,889.370 seconds. Admission required checking activity, model cooldown and quota after approval.

Success requires at least one source-valid independent row, actionable diagnostics for any rejected rows and a repeatable local replay. Record the returned and valid counts, phase and actual usage. A provider failure, schema rejection, quota deferral, zero valid rows, or unusable replay ends the attempt. The plan contains no retry, replanning request, extra source or denser sampling. One structurally useful response would demonstrate compatibility for that case. Autonomous discovery and reliability remain unmeasured.

## Offline implementation verification

All 68 backend tests and 129 isolated browser checks passed. TypeScript and the isolated production build passed. The synthetic replay kept one of three rows and reproduced all five field and interval issues across the two rejected rows. Historical reports without a replay envelope return an explicit message. Live counts stayed at 75 recorded calls, 357,546 input and 19,506 output tokens. Daily reservations stayed at 1,150.630 seconds. The worker stayed active and job counts remained at 19 completed and three failed.
