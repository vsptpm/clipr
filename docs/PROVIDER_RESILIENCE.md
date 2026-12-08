# Provider resilience and local work

December 8, 2026 · PRV-010 · Offline regression and local-state audit. No new Gemini request, model metadata refresh or model download was performed. The initial implementation left Studio running; the later separately approved Mac restart is recorded below. Current remote recovery is unknown.

## Two distinct failures

`No configured IDs discovered` was a local setup failure. The fresh Mac had an empty `models` table. The existing key did not initialise discovery automatically. `models_for` resolves configured route labels against available cached IDs; no match meant failure before a generation reservation. PLT-009 subsequently listed model metadata, finding 28 IDs. Listing is neither a generation capability test nor proof that a model will serve this account.

HTTP 503 is a remote generation failure after admission. Historical native video attempts reached the configured Interactions endpoint and failed. Five separately approved text controls also failed: 3.1 Flash Lite through both API paths, 3.8 Flash and 4 Hydrogen returned 503; 2.5 Flash Lite returned 404. This establishes failure for those requests, including trivial text, not a global outage. A 404 is a model-ID/access/availability problem, distinct from transient capacity. A 401/403 concerns authentication or authorisation; 429 can mean rate or quota limits and does not prove the daily free allowance is exhausted. [Exact earlier controls](GEMINI_RELIABILITY.md#mac-analysis-failure-investigation--december-8-2026).

Read-only audit at this checkpoint:

| Item | Observation |
| --- | --- |
| Catalogue | 28 available metadata IDs; configured primary and advanced labels resolve. No ID or route changed. |
| Native route | Default low/auto route resolves the first configured transcript label, 3.1 Flash Lite; special YouTube route overrides remain supported. It does not require successful probe evidence. |
| Transcript editorial route | Uses capability-qualified `json` evidence. Current live cache has one failed `youtube-low` evidence row and **no passed JSON probe**. Refreshing discovery alone will not enable it. |
| Cooldowns | Three saved model cooldowns, all expired at audit. Expiry permits admission; it does not certify provider recovery. No cooldown was cleared. |
| Generation ledger | 13 requests; input/output usage unreported. 7,664 YouTube seconds reserved. No reservations added by this task. |
| Projects and sources | Existing database and both attached source files snapshotted read-only, including the 386,759,832-byte downloaded video. No project, failed job or source was edited or retried. |

The catalogue has no refresh timestamp schema today; it cannot establish freshness. No online refresh or probe was used to compensate. Readiness now explicitly means locally configured, with remote availability unverified. Native and transcript readiness are separate. Missing/corrupt storage, absent IDs/profiles, missing capability evidence, and active cooldowns have distinct local explanations. Status reads use read-only SQLite connections and do not initialise or migrate the live state.

## Bound repeated failures before reserving again

- Native YouTube analysis pauses on the first availability, transport or quota failure, even with the legacy `--retry-transient` flag. No automatic second full-source request or outage fallback is sent. Hybrid processing respects that pause rather than starting another route or visual window.
- Shared router state persists consecutive remote failures. Model-scoped transient cooldowns grow from 60 to 120, 240, 480 and at most 900 seconds; 429 applies the project scope. A successful request clears that model's failure streak; a day without a failure resets escalation. Existing longer cooldowns are preserved. This is admission backoff, not an estimate of provider recovery.
- HTTP 404 records a local model rejection. Another reservation for that ID is refused until a deliberate metadata refresh. Discovery may still list an uncallable model; a refresh is permission to try again, not proof of success. No automatic discovery refresh is introduced.
- SDK/key/free-project checks happen before native, transcript and diagnostic quota reservation; local setup failures cannot consume a generation or video allowance. New Studio provider jobs and retries consult local readiness before enqueueing. During a known cooldown they cannot create repeated failed analysis jobs. The engine checks admission again, so a queued job racing with another process's failure also sends nothing during the pause.
- A transcript provider outage stops the remaining unread windows. Completed answers and the built transcript remain. Successful partial recommendations can still be imported; failures and unread coverage remain visible. Provider cooldowns do not schedule a future generation automatically; explicit user retry is required. Ordinary local quota admission waits may still schedule an unsent request, preserving prior quota scheduling.
- Successful compatible analysis/stage caches keep their existing identities and validation. The engine checks cached native results before generation admission. Source media and edits are never replaced by a failed analysis.

A request already sent may count at the provider even if it fails or is cancelled. Missing token meters are unknown consumption, not zero. Clipr therefore retains the request and full-video reservation rather than refunding an unmeasured cost. PRV-006 remains open for more precise provider-backed accounting; PRV-010 reduces avoidable repeats rather than inventing a refund. Model routing, planning schemas, recognition settings and encoding defaults are unchanged. The outage retry safety policy is deliberately tightened by this task.

## Continue locally

In **Source assets**, use **Build local transcript** for attached SRT/VTT or a provisioned approved local recogniser. It does not call Gemini; local-only transcript jobs omit the YouTube caption-fetch option. On this Mac approved recognition artifacts are still absent, so attached subtitles work now, while speech recognition needs the approved Windows artifacts transferred first. Missing artifacts must not trigger a download. [Transfer inventory](MACOS_SETUP.md#files-needed-from-windows).

Use **Create manual clip** to enter a title and a 1–180 second source range. The normal timeline validator rejects reversed, non-finite, overlong and out-of-source bounds. The result is labelled `generationOrigin: manual`, with no AI score, and opens in the existing editor. Duplicate ranges preserve existing edits. Source preview, captions, approval and MP4 export use the normal local path; no Gemini readiness gate applies. Previously saved candidates, sentence-role assembly and reports remain usable.

Local transcription and editing are existing capabilities; the new manual-range form makes a provider-free starting point explicit. Autonomous offline editorial discovery is **not implemented** by this change. [Feasibility and proposed EDT-013 gates](../reports/Offline%20Clipr%20feasibility.md).

## Verification and activation

Tests use temporary state, generated footage, supplied subtitles and mocked provider failures. They exercise missing discovery reports, durable backoff across Router instances, 404 reservation suppression, no second native request/video reservation, transcript window stopping, worker failure without automatic scheduling, API admission/retry refusal, and local manual/transcript/edit/export behavior. Browser checks use separate ports, blank provider credentials and saved-answer fixtures.

The owner subsequently approved an idle Mac-only restart onto `cfd2627`. API 8010, frontend 3011, worker heartbeat, served manual-clip JavaScript and no-write route validation pass. Original table/source hashes, SQLite integrity/foreign keys and quota ledger remain unchanged across restart: 14 calls and 8,622 reserved YouTube seconds, tokens unreported. The larger baseline versus the earlier audit predates this activation. No analysis was queued or retried and no provider was contacted. Existing failed jobs remain historical; their old messages are not rewritten. Refresh the browser to load the activated controls. This verifies local activation, not Gemini recovery. See [current status and exact regression totals](PROJECT_STATUS.md).
