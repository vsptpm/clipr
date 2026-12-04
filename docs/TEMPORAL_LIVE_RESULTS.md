# Controlled temporal evidence experiment

The subsequent offline audit confirmed that the eight original rows cannot be recovered. V2 now captures safe, field-level diagnostics for future responses. This historical report still describes the observed v1 run. [Observation contract and audit](OBSERVATION_CONTRACT.md)

December 4, 2026, 15:58–15:59 IST · Windows · analysis code `c762385`

**Outcome.** The trial produced eight independent observation rows across two sources. All eight failed local validation. Neither arm selected the finished dish or the rock arch. The trial named the arch but put it beyond the source duration. Autonomous discovery of a usable timestamp did not improve in this run.

## Run controls and usage

Studio and its worker were active before and after. The existing free-tier project reported no project or model cooldown and zero requests in the minute before the initial check. Daily YouTube reservations were 562.898 of 23,040 seconds. The four arms ran sequentially under the shared guard, with one provider request each. Each pair used the same source URL, model `models/gemini-3.1-flash-lite`, low resolution, static 0.25 fps, source title, Auto Director, 15–60 s bounds and full schema. No reviewed timings or annotations were included. The within-source video fingerprints matched. The control schema was 4,402 bytes and the trial schema 4,657 bytes. No provider failure, schema rejection, retry, additional planning or sampling request occurred.

| Source | Arm | Input | Output | Total | Provider latency | YouTube seconds reserved |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Food | Control | 8,001 | 856 | 8,857 | 10.588 s | 177.969 |
| Food | Trial | 8,139 | 734 | 8,873 | 8.866 s | 177.969 |
| Travel | Control | 5,464 | 1,004 | 6,468 | 12.594 s | 115.897 |
| Travel | Trial | 5,602 | 991 | 6,593 | 12.586 s | 115.897 |
| **Total** | | **27,206** | **3,585** | **30,791** | **44.634 s** | **587.732** |

Thinking and tool-use tokens were zero in all responses. The ledger rose from 71 to 75 calls, 330,340 to 357,546 input tokens and 15,921 to 19,506 output tokens. Daily reservations rose to 1,150.630 seconds, leaving 21,889.370 seconds in the local guard at the post-run snapshot. Four identical repeats hit the local cache with both transport and quota admission disabled. Repeats added zero requests and zero reservations. Studio's own cache-hit counter stayed at two because the comparison ran through the CLI.

## Evidence and cuts

| Source and arm | Returned observations and validation | Planner pool reconstructed offline | Selected timeline and visual check |
| --- | --- | --- | --- |
| Food control | Neither proposed clip supplied modality observations. One candidate at 51–139 s was rejected because its 88-second length exceeded the 60-second maximum. | One interval at 4.5–47.5 s without saved modality evidence. | One 43-second preparation highlight. It shows tofu and ingredient preparation. No plating or finished dish. |
| Food trial | Four independent rows returned and four failed local validation. The retained candidate separately reports picture, sound and speech. These observations are attached to the broad clip interval. | One interval at 4–53 s with candidate-level modality claims. Zero independent timed observations. | One 49-second highlight. It shows ingredient preparation and reaches early wok footage. The rationale says it shows the entire step-by-step cooking process. The cut ends before the plating and finished dish, and the experimental guard did not catch this wording. |
| Travel control | Three accepted candidates, each with a picture description. The 0–28 s candidate places the rock arch in its range. | Three intervals at 0–28 s, 30–54 s and 55–80 s, each with candidate-level picture claims. | Three standalone cuts. The first shows a platform with a distant landscape view, then returns to the forest. The later cuts show forest, camera handling and stream crossings. The camera close-ups claimed for 55–80 s were seen in the earlier 30–54 s cut, with no close-up confirmed in the sampled third cut. No arch payoff. |
| Travel trial | Four independent rows returned and four failed local validation. The trial named a “natural stone arch reveal” at 140–155.897 s. The source ends at 115.897 s, so local candidate validation rejected it. | One interval at 20–37 s without modality evidence. Zero independent timed observations. | A 17-second forest and stream highlight with no asserted rock-arch payoff. The arch candidate was removed. The retained clip does not include the reveal. |

There were no stories in either arm. The baseline used candidate-level evidence, so there is no independent-row validity rate for it. Trial validity was 0 of 4 in each video. The saved response diagnostics record the broad invalid category and count. They do not retain the rejected rows or field-level reasons. The report cannot determine which fields made the eight rows invalid or whether any rejected row named the food payoff. The wider schema was accepted by Gemini, while the resulting structured rows were unusable locally.

The local references were food plating at about 154–160 s, the finished-dish close-up at about 166 s and the late travel arch at about 104–114 s. Both arms retained usable timestamps for zero of those three reference events and included zero in their selected cuts. Neither travel arch claim matched the reviewed window, so the out-of-range and early claims were counted as misses. Start/end timing errors for these events remain unevaluated. Provider frame timestamps were not exposed. The saved evidence pools were reconstructed locally. No second Director call was made.

## Local comparison and next decision

Six selected highlights were exported using matching authorised source media. The comparison uses the same blurred-fit framing across all six and preserves the recommended source intervals. The local bundle at `storage/validation/temporal-live/temporal-live-review.zip` includes playable control and trial clips, comparative frames, separate source contact sheets, saved reports and cache checks. Footage inspection confirms payoff inclusion and omission. It does not provide independent publishability scores.

**Hold further sampling experiments.** This study failed at observation validation and, in travel, timestamp grounding. It does not show that 0.25 fps caused the miss. The data also show a gap in the local claim detector for food's “entire step-by-step cooking process” phrasing. Review these results before proposing implementation or additional calls. If another experiment is approved later, first capture bounded rejection reasons and verify the observation contract at the same sampling rate. A separate sampling comparison would be justified if usable observations still miss short or late reference events. Two sources and one response per arm are insufficient to establish general quality or reliability. Temporal evidence remains opt-in and the full schema remains default.
