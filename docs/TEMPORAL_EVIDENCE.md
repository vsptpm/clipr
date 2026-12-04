# Visual evidence extraction and temporal grounding

The observation contract has since been updated to v2. See the [current contract, offline replay and one-request verification proposal](OBSERVATION_CONTRACT.md). The procedures and figures below describe the preceding v1 comparison.

## Audit

| Stage | Confirmed behaviour and limitation |
| --- | --- |
| Source input | Low mode requests the full public YouTube URL at low resolution and static 0.25 fps. Segment mode adds offsets. The audio-visual route still uses native low mode. Static mode leaves sampling to the provider. The response does not expose positions of frames sampled in the benchmark. |
| Request and response | The full schema has fields for candidate observations, story-segment observations and global signals. Historically those fields seldom held an independently located event. A clip could describe an outcome in its prose while leaving its modality fields empty. |
| Parsing and filtering | Candidate validation applies source bounds, clip limits, metadata checks, ranking and overlap rejection. Story validation checks each range and the assembled duration. Observational text attached to a rejected clip was available at best in diagnostic coverage. It never entered the saved planning pool as an independent interval. |
| Evidence persistence | Saved-evidence loading previously retained candidate intervals and supported segments from accepted stories. Useful intervals outside both pools had no structured route forward. Travel's only retained candidate ended at 53 s. Food's two retained candidates contained no timed plating or finished-dish observation. The rejected 196–230 s candidate was outside the actual food source. |
| Director and timeline | Both planners constrain edits to the evidence they receive. The timeline already accepts non-contiguous source ranges. A larger planner response could not restore omitted evidence. |
| Editorial scoring | A high model score and numerical validity did not certify a promised ending. Existing payoff review can use reviewed source intervals, but candidate prose and review warnings did not constrain automatic selection. |

The evidence loss between provider response and the planner is a confirmed local limitation. For the historical missing events, it is unknown whether the provider failed to sample, recognise, localise or report the content. Travel and food reveal windows in the reference data come from local source review. [Editorial evaluation](EDITORIAL_EVALUATION.md)

## Offline implementation

`--temporal-evidence` opts native visual CLI requests into a top-level `timedObservations` response list independent of clips and stories. It asks for concrete observations across the inspected beginning, middle and end. The schema accepts an event kind, picture/speech/sound modality, description, absolute start/end and approximate/uncertain timing. Local validation rejects missing or unknown values, non-finite and out-of-range times, duplicates and items beyond the bounded input limit. Segment requests retain observations inside their inspected offset only. Provider observations always carry model provenance. A valid observation survives candidate rejection and is reported even when no candidate survives. Observation-only results stay available for explicit reuse via their reports.

Saved-evidence planning adds the observation intervals to its existing interval pool. Source ID and revision still have to match. A plan can use a later observation even when no initial candidate reached it. Both schemas preserve the evidence passed and the final cut records trace the IDs of fully contained observations. The compact experimental path allows reveal-first order when cuts stay within the evidence and do not overlap. Standard compact plans keep their existing chronology rule. The timeline and renderer are unchanged.

Grounding distinguishes a scoped highlight from an edit that asserts a result. For recognised reveal, completion, result or conclusion claims, qualifying evidence must sit within a selected interval. Uncertain timing is kept for inspection and cannot corroborate a claim. Missing observations remove the unsupported active copy and remove score priority. Unsupported story proposals are withheld. A model-only outcome claim remains qualified in the report and active copy is neutral. These checks use event categories and a bounded English claim detector. They do not determine semantic equivalence, prove that a reported event happened or guarantee narrative quality. Planning can still return fewer suggestions when the evidence is too narrow for the requested duration.

The experimental request adds a contract version, request and schema fingerprints. The baseline visual request, full schema default, normal transcript-first ranking and existing hybrid stage behaviour are preserved. There is no new automatic multimodal follow-up. Selective hybrid verification still examines candidate windows only. The trial applies to direct native visual requests and saved-evidence planning. It is intentionally opt-in while the expanded response schema and provider behaviour are unmeasured.

## Before and after offline

| Fixture | Before | Offline result |
| --- | --- | --- |
| Food, archived | Two retained step candidates. No dish result. Full used wok and compact used tofu preparation. | Both ranges remain available as individual steps. A comprehensive-recipe or finished-dish claim without a result is scoped down. No dish timestamp is invented. |
| Food, reviewed source annotations | Candidate-only pool lacked plating and the finished dish. | Four source-review windows reach both planners and compile to a 42-second sequence. These annotations cover tofu preparation, wok action, plating and the finished dish. |
| Travel, archived | Same 19.5–53 s forest cut for both planners, with an unsupported scenic payoff. | The forest range remains reviewable as a scoped excerpt. The unsupported reveal wording loses score priority. |
| Travel, reviewed source annotations | The initial candidate pool excluded the late arch. | Both planners accept the two reviewed ranges in reveal-first and reveal-last order. Each assembled edit is 33 seconds. |
| Gaming and education | Map showcase and MRI passage preserved as saved. | A map showcase does not imply a match result or HUD. A mocked unsupported gameplay result loses its claim. Transcript analysis is unchanged. |
| Other genres | No trustworthy quality labels from those genres. | Synthetic lifestyle, tech, beauty and comedy claims exercise the same missing-outcome mechanism. |

Provider-mocked tests retained a late 104–114 s observation even when a candidate lay outside the source and another ended at 53 s. A response with only valid timed observations remains usable offline. Both source-review examples exercise downstream feasibility. They do not establish autonomous visual discovery or human publishability. [Reviewed fixture](../examples/temporal-evidence-reviewed.json)

## Live comparison protocol

The four-request comparison was approved and ran on December 4. Its results and limitations are recorded separately. [Controlled experiment results](TEMPORAL_LIVE_RESULTS.md)

Start with four provider requests, one per source and arm, using the same discovered `models/gemini-3.1-flash-lite` model, native YouTube media, resolution, static 0.25 fps, official source title, 15–60 s cut bounds, language, Auto Director and full planner settings. Use the existing `--compare-visual-prompt revised` arm in each case to give the control its own comparison namespace. Add `--temporal-evidence` only for the second arm. The experiment tests the new observation contract as a unit. It cannot isolate the contribution of prompt wording from the response-schema field. Do not send source annotations, suggested ranges or prior candidate reports in either arm. Save the actual request fingerprints and confirm identical video fingerprints before comparing.

| Source | Requests | Input reservations from an offline dry run, control / trial | Combined YouTube seconds reserved |
| --- | ---: | ---: | ---: |
| Travel · 115.897 s | 2 | 15,225 / 16,265 | 231.794 |
| Food · 177.969 s | 2 | 18,493 / 19,533 | 355.938 |
| Total | 4 | 69,516 | 587.732 |

Input reservations are local admission estimates. Prior successful control-like runs consumed 5,397 travel and 8,001 food input tokens, suggesting about 27,000 input tokens for two pairs before any contract overhead. Actual trial usage is unknown. The output limit is 4,096 per request, or 16,384 across four. No separate live replan, retry, dense sampling or offset pass is proposed. A subsequent sampling test would change one sampling setting with the contract held fixed and requires a separate budget.

At the checkpoint Studio reported 562.898 of its configured 23,040 YouTube seconds reserved today, leaving 22,477.102, and eight provider requests. The configured project limit after the safety margin is four requests per minute, 200,000 input tokens per minute and 400 requests per day. This experiment would bring daily reservations to 1,150.630 seconds if usage stayed unchanged. Recheck the live ledger, provider availability and cooldown immediately before an approved run. Submit sequentially under the existing guard and stop on deferral, quota or schema rejection. The larger schema has not been accepted live; the previous full schema had a provider complexity failure before local limits were moved out of it.

Measure against separate reviewer-only event references. For each event and source third, record discovery, source-valid observation rate, retained observations, IDs available to the planner, IDs included in selected cuts, and unsupported claims in the proposed and final descriptions. Measure matched start/end errors against independently marked event boundaries, and leave errors blank for missing events or approximate-only references. Run a second identical command for an accepted arm only to verify the local cache returns zero provider calls. Record actual input/output, any reported thinking/tool tokens, quota reservations, latency, rejected responses and cache status. Read-only dry runs confirmed matching native video fingerprints and schema sizes of 4,402 bytes for the control and 4,657 for the trial on these sources. Nominal sample times describe the request, and actual provider frame positions remain unknown.

## Usage verification

Read-only live counters held steady at 71 recorded requests, 330,340 input tokens and 15,921 output tokens. The quota day stayed at eight requests and 562.898 reserved YouTube seconds. Studio and the worker stayed active, and job counts remained at 19 completed and three failed. The isolated browser suite recorded zero provider usage.
