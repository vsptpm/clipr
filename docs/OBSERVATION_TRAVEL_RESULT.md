# V2 Travel verification

December 4, 2026 · 16:17–16:18 IST · Analysis implementation `0b0e707`

**Result.** The V2 contract produced two structurally valid, source-bounded observations out of three. The previous Travel trial retained zero of four, so this response improved structural usability on the same video. The late rock arch remained unlocated. One successful response does not establish general compatibility or an improvement in autonomous payoff discovery.

## Request and accounting

Studio and its worker were active, the discovered Flash Lite model was available and no relevant cooldown or request in the preceding minute was recorded. The free-tier ledger showed 1,150.630 of 23,040 YouTube seconds reserved before admission. The approved request used `GvVR1SV95UU`, its verified 115.897-second duration and official title, `models/gemini-3.1-flash-lite`, the full V2 response schema, low resolution and static 0.25 fps with no offsets. The native media fingerprint matched the prior comparison. The request contained no reviewed event timestamps, previous recommendations or annotations.

| Metric | Result |
| --- | ---: |
| New requests | 1 |
| Input / output / total tokens | 5,637 / 791 / 6,428 |
| Thinking / tool-use tokens | 0 / 0 |
| Provider latency | 10.405 s |
| YouTube seconds reserved | 115.897 |
| Daily reservations before → after | 1,150.630 → 1,266.527 s |
| Daily provider calls before → after | 12 → 13 |

The provider accepted the 4,739-byte schema. The local ledger moved from 75 to 76 total calls. The run made one attempt. The exact repeat hit the local cache with both provider transport and quota admission blocked, and added zero requests and zero reservations. Studio stayed active with 19 completed and three failed jobs in its existing history.

## Returned rows and source review

All three rows used the required field names and types. The local validator kept two and rejected one for both endpoints exceeding the source duration. No normalisation was needed or performed.

| Row | Returned evidence | Local validation and footage check |
| --- | --- | --- |
| 1 | 0–15 s, picture, opening hook, approximate timing. A hiker stands on a metal platform over a forest landscape. | Accepted. Decoded frames at 6, 12 and 14.9 s corroborate the platform and hiker. The samples at 0, 1 and 2 s are black, so 0 s is an early boundary for the reported action. |
| 2 | 20–45 s, picture, action, approximate timing. A hiker walks along the forest path and ascends stone steps. | Accepted. Frames at 20, 24 and 28 s corroborate the walk. By 36 s the picture shows a stream, and at 44.9 s it shows camera handling. The sampled frames do not substantiate the specific stone-step claim. |
| 3 | 144–155 s, picture, reveal, approximate timing. Description retained as a redacted hash in the replay envelope. | Rejected as `3:outside-source:startSeconds` with 144 and `3:outside-source:endSeconds` with 155. The endpoints exceed the source by 28.103 s and 39.103 s. The redacted text cannot independently identify what this row described. |

The local media container lasts 115.897 s, and the picture stream lasts 115.833 s. This small difference cannot explain row 3. At 102 s the decoded source still shows the forest. The arch is visible at 103, 104, 107 and 114 s, consistent with the separate reviewed 104–114 s window. The new response supplied no valid observation covering it. Exact boundary error remains unevaluated because the references were sampled and the returned reveal was invalid.

The only proposed and selected recommendation was 0–60 s. Its original rationale promised the final rock formation. The grounding guard flagged the missing reveal, scoped the result to **Source excerpt**, and removed the original 89.8 editorial score from ranking. Both accepted observations were in the selected range. The arch was outside it. Actual provider frame positions are still unknown.

## Replay and next checkpoint

Offline replay of the redacted live report matched the two kept rows, one rejected row, both field-level diagnostics and zero normalisations. The local evidence bundle at `storage/validation/observation-contract/travel-v2-review.zip` contains request reports, the replay, the cache-only result, the execution ledger and decoded source contact sheets with their sample timestamps. No human ratings were added.

V2 met the structural verification criterion for this request and caught the bad reveal timestamp. It did not establish precise timing or autonomous late-event discovery. Sampling changes are outside this checkpoint, and frame access cannot be inferred from these results. Temporal evidence stays opt-in and full stays the default. Review the evidence before authorising any further work.
