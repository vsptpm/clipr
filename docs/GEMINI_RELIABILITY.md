# Gemini reliability and the compact planning experiment

## Resilience follow-up · December 8, 2026

The subsequent owner-requested PRV-010 audit makes no provider requests. It separates configuration and outage messages, adds persistent backoff and suppresses automatic outage retries while preserving local work. The model/recognition/render defaults stay unchanged; the outage retry policy is deliberately tightened. [Audit and behavior](PROVIDER_RESILIENCE.md) · [Offline highlight feasibility](../reports/Offline%20Clipr%20feasibility.md). The investigation below is the earlier live evidence, not a fresh availability claim.

## Mac analysis failure investigation · December 8, 2026

PRV-003 diagnostic, with a separate PRV-009 logging correction. The owner-initiated download completed, but three normal Studio analysis jobs each exhausted two Flash Lite attempts with JSON HTTP 503 responses. Their six requests reserved 5,748 YouTube seconds in total; token usage was unreported. Saved route diagnostics show `low` / `visual-first` because no qualifying caption track exists. This route sends the canonical YouTube URL to Gemini; downloading a local copy does not change that input. Source media was not reprocessed during investigation.

The owner approved exactly two text-only controls on the existing `models/gemini-3.1-flash-lite`: one Interactions request and one generateContent request. Both asked only `Reply exactly OK.` Each reserved 512 input tokens and capped output at 128, with no retries, source media or YouTube seconds. The existing model cooldown was respected between calls.

| Approved control | Result | Wall time | Token usage | YouTube seconds |
| --- | --- | ---: | --- | ---: |
| Flash Lite 3.1, Interactions | HTTP 503, `InternalServerError` | 0.654 s | Unreported | 0 |
| Flash Lite 3.1, generateContent | HTTP 503, `UNAVAILABLE`; provider high-demand message | 0.646 s | Unreported | 0 |
| Flash Lite 2.5, generateContent (separately approved one-request fallback check) | HTTP 404, `NOT_FOUND` | 0.344 s | Unreported | 0 |
| Flash 3.8, generateContent (separately approved pair) | HTTP 503, `UNAVAILABLE`; provider high-demand message | 1.517 s | Unreported | 0 |
| Hydrogen 4, generateContent (same approved pair) | HTTP 503, `UNAVAILABLE`; provider high-demand message | 0.728 s | Unreported | 0 |

These results rule out the particular source and the Interactions API alone as sufficient explanations for the 503: a minimal text request also fails through generateContent on the same model. They establish provider failure for these requests, not a global outage or the availability of other models. The older fallback is listed locally but was not callable in its approved generation check. No production model or transport default was changed, no video analysis retried, and no service restarted.

The three diagnostic requests add 1,536 reserved input tokens and a combined output cap of 384, but returned no token meters; do not report actual token consumption as zero. The generation ledger increased from 6 to 9 requests, with YouTube reservation unchanged at 5,748 seconds. The owner subsequently approved the pair of text-only checks on configured 3.8 Flash and 4 Hydrogen (1,024 reserved input / 256 output caps, 0 YouTube seconds). Both returned 503 with the high-demand message; neither is a verified replacement. Before this pair, the ledger already contained two additional failed user Studio attempts: 11 requests and 7,664 reserved YouTube seconds. The diagnostic pair moved it 11→13, with video reservations unchanged at 7,664 seconds and actual token usage still unreported. Across all five approved diagnostic controls: 2,560 input tokens reserved, 640 combined output cap, no media or retries. All approved budgets are used. Pause video retries and await provider recovery; any further live diagnostic needs a new approval.

The installed SDK's Interactions exception stores its structured envelope in `body`, while the earlier helper inspected `details` only. PRV-009 now accepts both shapes and retains only allowlisted status/reasons, known message class and message byte count. A regression checks that echoed private text and keys are absent. All 310 backend tests passed in 48.796 s. This improves diagnostics; it cannot fix remote capacity. The configured API hostname is `generativelanguage.googleapis.com`; no key value was printed.

Local redacted evidence and dry-run/live control scripts: `storage/validation/provider-failures/`, outside Git. No additional request is authorised beyond each approved budget. Google recommends backoff for retryable 503 errors; that earlier investigation did not change retry defaults (the subsequent PRV-010 safety change is described above). [Google troubleshooting](https://aistudio.google.com/docs/troubleshooting) · [Interactions and supported legacy API](https://aistudio.google.com/docs/interactions-overview).


## Real-world schema pairs · December 4, 2026

The saved-evidence pairs used the same source candidate evidence per video and reserved zero YouTube seconds. Each row made one successful request and returned zero rejected cuts or stories.

| Source | Schema | Input | Output | Total | Provider latency | Selected source range |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| Travel | Full | 804 | 525 | 1,329 | 3.40 s | 19.5–53.0 s |
| Travel | Compact | 310 | 171 | 481 | 2.46 s | 19.5–53.0 s |
| Education | Full | 1,092 | 502 | 1,594 | 3.46 s | 19.32–69.92 s |
| Education | Compact | 617 | 162 | 779 | 6.57 s | 19.32–69.92 s |

Compact saved 63.8% of total tokens for travel and 51.1% for education. It ran faster on travel and slower on education. Both pairs compiled to complete one-cut timelines. The full responses supplied richer caption and editing notes. The compact plans supplied the required cut, layout and rationale. Travel's matching timestamps did not validate the model's promised overlook reveal. Education used different titles and caption guidance despite matching cut bounds. Independent editorial equivalence is still unverified.

The local evidence check later located the promised travel payoff at 104–114 s. Both schema variants stopped at 53 s. The corrected story used the reviewed source range without another provider call. Keep full as the default until the remaining categories and independent preference are measured. [Editorial validation](BENCHMARKS.md)

Gaming and food pairs ran after the December 4 reset, on the evidence saved by each first live analysis. All four requests were text-only, succeeded first time, reserved zero YouTube seconds and returned no rejected cuts.

| Source | Schema | Input | Output | Total | Provider latency | Selected source range |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| Gaming | Full | 762 | 431 | 1,193 | 3.60 s | 54.0-103.0 s |
| Gaming | Compact | 294 | 144 | 438 | 2.58 s | 54.0-103.0 s |
| Food | Full | 1,031 | 593 | 1,624 | 5.33 s | 103.0-136.0 s |
| Food | Compact | 561 | 173 | 734 | 3.31 s | 4.5-26.5 s |

Compact saved 63.3% of total tokens for gaming and 54.8% for food. Food is the first pair where the evidence held two candidates, and the two schemas chose different ones. Full took the wok stage, which the first analysis scored higher (87.5 against 86.2). Compact took the tofu preparation. The three single-candidate pairs could not show a difference. Across four sources compact saved 51-64% of planning tokens with no failures or validation errors on either side, but one of one real choices diverged. Which cut is better is a human judgement and the preference sheet is blank. Full stays the default.

The editorial intelligence audit rechecked both original queue entries and reused only existing analysis reports. No new requests or quota adjustments were made. The full travel analysis plus a full evidence plan consumed 6,107 and 1,329 total tokens respectively, or 7,436 together. With the compact planner it consumed 6,588. Education consumed 1,234 for initial analysis and 1,594 or 779 for the respective plans, or 2,828 and 2,013 together. These totals isolate the successful baseline requests and exclude earlier unsuccessful development attempts. Token savings on the planning request do not establish equivalent stories. Both travel plans were missing timed evidence for the later reveal, and both reproduced the same editorial mistake. [Root cause and provenance](BENCHMARKS.md)

The existing billing-disabled project and shared quota ledger were used. All diagnostic and planning requests used the official Python SDK Interactions method and the discovered model `models/gemini-3.1-flash-lite`. The live requests in this checkpoint were text-only, with `store=false` and no automatic retry. They used no YouTube video seconds. [Gemini troubleshooting](https://ai.google.dev/gemini-api/docs/troubleshooting)

## Historical observations

| Request | Known settings | Outcome |
| --- | --- | --- |
| EduWiki YouTube segment | Bounds 90–270 seconds, model selected from the existing segment route | Local duration admission deferred the request. No provider response or tokens. |
| Tears of Steel transcript story | Timestamped permitted captions, full story JSON response, 4,096 output-token ceiling | Two HTTP 503 responses in 3.50 and 2.98 seconds, including one bounded retry. Provider token usage was absent. |
| Tears of Steel saved-evidence story | Text evidence, full Director response, 4,096 output-token ceiling | One HTTP 503 in 3.10 seconds. No retry, YouTube seconds or reported tokens. |

Older reports did not record serialized input or schema sizes. The new diagnostics record the method, modality, UTF-8 sizes, schema digest, timeout, output ceiling, reserved input allowance, attempt and latency. Provider HTTP codes, error type and available structured status are saved separately from local validation. Raw error bodies can echo input and are excluded from review logs.

## Controlled live results

| Case | Input / schema bytes | HTTP or application outcome | Measured tokens in / out | Latency |
| --- | ---: | --- | ---: | ---: |
| Minimal text | 17 / 0 | Metered provider response. The original probe's exact-answer assertion failed locally. | 5 / 2 | 12.52 s |
| Minimal JSON | 43 / 81 | SDK `APITimeoutError` with a 30-second timeout and no provider HTTP code | Unreported | 31.15 s |
| Manhattan compact, first request | 1,791 / 620 | HTTP 503, SDK `InternalServerError`, provider message length 199 B and no structured status | Unreported | 1.99 s |
| Manhattan full, immediate comparison | No remote request | Local provider cooldown | 0 / 0 | Local only |
| Manhattan full, after cooldown | 4,264 / 4,441 | Valid three-cut story | 1,043 / 651 | 18.87 s |
| Manhattan compact, follow-up | 1,866 / 620 | Valid three-cut story using evidence IDs | 570 / 309 | 15.72 s |

The successful comparison used the same video, reviewed source ranges and format settings. Both compiled to a 15-second timeline. The compact response used 879 total tokens compared with 1,694, a 48% decrease in this pair. The early compact failure and subsequent full success show that request size alone cannot explain the failures. These few attempts do not establish an availability, latency or editorial-quality difference between schemas. The full schema remains the default.

The retry path distinguishes temporary HTTP errors and SDK timeouts from local schema validation. A working capability remains available as historical evidence when a subsequent transient failure occurs. The project and model cooldowns still apply. Failed requests count in the ledger even if the provider omitted token usage.

## Reproduction and evidence reuse

```powershell
python -m engine.gemini_diagnostics --model models/gemini-3.1-flash-lite --probe connectivity --confirm-analysis --output storage/stabilisation/live/connectivity.json
python -m engine.gemini_diagnostics --model models/gemini-3.1-flash-lite --probe json --confirm-analysis --output storage/stabilisation/live/json.json
python -m engine youtube https://youtu.be/rYsuUmx6sQ0 --duration 322.28 --version commons-1254797415 --reuse-analysis examples/stabilisation-manhattan-evidence.json --output-mode story --content-category travel --pacing cinematic --target-duration 15 --min-duration 10 --max-duration 20 --clips 1 --plan-schema compact --no-retry-transient --confirm-analysis --output storage/stabilisation/live/manhattan-compact.json
```

Run a small comparison only when admission permits. Stable evidence IDs are derived from the video, source revision and interval. Changing pacing or duration changes the plan cache identity and can reuse the same evidence. Compact responses select IDs and optional narrower source bounds. Clipr resolves the IDs, validates the order and duration, and supplies render settings locally. Independent evaluation is still required for pacing, context and editorial quality.

`--local-fallback` evaluates the same saved evidence when the remote route is deferred or temporarily unavailable. `--local-only` evaluates the local path with zero requests. Local stories require reviewed group and role labels on source ranges, and the requested duration must fit the available ranges. The result is labelled `deterministic-fallback`. When evidence is insufficient Clipr leaves the remote failure or deferral visible and reports the local limitation. The local planner never adds evidence or dialogue.

The same evidence report also produced a 5-second minimal highlight and a 10-second two-cut variation with a fast-paced preference in local-only mode. Both kept the original source ranges and attributed evidence. Each run made zero remote calls.
