# Editorial quality baseline

December 4, 2026 · 11 existing exports across four sources. Human ratings are pending. The observations below come from saved reports, plans, local source samples, decoded MP4 frames and earlier audio measurements.

## Review pack inventory

`storage/validation/review-final-2026-12-04.zip` passes ZIP integrity checks. It holds 11 MP4s, 11 edit plans, 11 blank per-export JSON sheets, a blank aggregate CSV, source attribution, measurements, seven model score records, eight saved schema reports and a blank schema preference CSV. FFprobe confirmed 1080 × 1920 picture and audio for every file. Durations below are container durations. Ranges are ordered source seconds. The pack does not contain the raw initial analysis reports, and the plans generally lack editorial rationale. This inventory joins them to saved reports by source and interval.

| Genre | Source and analysis |
| --- | --- |
| Travel | Danny Rest, *Czech Switzerland // 4K Travel Video* (115.897 s). Native low-resolution visual-first analysis. |
| Education | NIBIB, *How Does an MRI Scan Work?* (80.852 s). Hybrid completed in the transcript stage with the supplied English TimedText. |
| Gaming | Wildfire Games, *0 A.D. Alpha 21 Ulysses Trailer* (103.480 s). Native low-resolution visual-first initially. The later retitled project used the audio-visual route with the same low-resolution video mode. |
| Food | Chef Wang Gang, mapo tofu recipe (177.969 s). Native low-resolution visual-first for both runs. Mandarin narration and source-baked Chinese subtitles. |

[Source URLs, attribution and licences](../examples/validation-sources.json)

| Archived export | Origin and source intervals | Duration | Framing and captions | Saved rationale, AI score and observed limitations |
| --- | --- | ---: | --- | --- |
| Travel 1 | Autonomous highlight, 19.5–53 | 33.50 s | Full frame over black. No added cues. | AI 85. Claims forest-to-overlook progression. The cut shows hiking and camera shots and ends in the forest. |
| Travel 2 | Assisted highlight, 21–53 | 32.00 s | Centre crop. No added cues. | Manual trim and reframing of Travel 1. It fills portrait but still ends before the reveal. No score for this revision. |
| Travel 3 | Assisted story, 21–53 → 104–114 | 42.00 s | Centre crop on both segments. No added cues. | Manual story adds the arch to the end. Decoded frames show the destination, with some loss of side context. Join and pacing await ratings. No score for this revision. |
| Travel 4 | Assisted reorder, 104–114 → 21–53 | 42.00 s | Centre crop on both segments. No added cues. | Manual reorder puts the reveal first and ends back in the forest. Hook and ending should be rated separately. No score for this revision. |
| Education 1 | Autonomous highlight, 19.32–69.92 | 50.60 s | Full frame; nine published English cues using Minimal. | AI 90. Explains protons, alignment, excitation and the signal used to distinguish tissues. The scope is the physics passage. Some captions split clauses and the landscape diagram is small on the portrait canvas. |
| Education 2 | Assisted caption revision, 19.32–69.92 | 50.60 s | Full frame; nine manually revised English cues using Bold. | Same audio and cut as Education 1. First cue substitutes words and drops six spoken words. Sampled text covers diagram detail. No score for this revision. |
| Gaming 1 | Autonomous highlight, 54–103 | 49.00 s | Full frame over black. No added cues. | AI 90. Rationale describes variety of environments. Map flythroughs and the end card support a showcase; no gameplay outcome or standard HUD observed. |
| Gaming 2 | Autonomous rerun highlight, 53.5–103.44 as rendered | 49.94 s | Blurred fit. No added cues. | AI 85 belongs to candidate 53.5–103.48. Map labels and end card survive in a roughly one-third-height picture band. The export is still a showcase. |
| Food 1 | Autonomous highlight, 103–136 | 33.00 s | Full frame over black. Source-baked Chinese text; zero Clipr cues. | AI 87.5. Builds the stir-fry base. Starts mid-recipe and ends during the wok stage. |
| Food 2 | Autonomous highlight, 4.5–26.5 | 22.00 s | Full frame over black. Source-baked Chinese text; zero Clipr cues. | AI 86.2. Presents a tofu preparation technique. Cutting and soaking give it a narrow step-level result, with no completed dish. Picture stream lasts 21.967 s. |
| Food 3 | Autonomous rerun highlight, 0–60 | 60.00 s | Blurred fit. Source-baked Chinese text; zero Clipr cues. | AI 90.5. Claims a comprehensive demonstration. Introduces the dish and shows ingredient prep, ending around the start of wok work. |

Scores are Gemini candidate scores. They do not transfer to manual revisions. The original pack excludes the later restored education wording and the separate blurred-fit travel repair. Those exports remain in the earlier editorial-intelligence archive. Source details, plans and scores identify the original exports and belong outside the first viewing pass.

## Human review

Extract the separate blind ZIP under `storage/validation/editorial-quality-evaluation` and open `watch.html`. Watch the 11 anonymised clips in order with sound on and complete `ratings.csv`. Keep a separate copy per reviewer. Keep this report and the ID key closed until handing in the sheet. The clip genre and visible source branding remain recognisable. Filename, editorial provenance, paired-schema labels and AI scores are hidden. Preserve the supplied credits beside the footage when sharing the bundle.

Give each criterion 1–5. Use 1 for a major issue, 2 for weak, 3 for adequate with room to improve, 4 for good and 5 for strong. Use N/A only if the criterion cannot apply, such as caption quality during a speechless, uncaptioned montage. Missing captions on a speech-led clip can affect watchability and should be noted. Leave any clip you did not review blank. Review Mandarin captions with a fluent listener if exact wording matters.

| Criterion | What to rate |
| --- | --- |
| Opening hook | The first few seconds give a reason to keep watching. |
| Standalone comprehensibility | A new viewer can identify the subject and follow the point. |
| Pacing | The clip spends its time on the important beats and leaves room to understand them. |
| Narrative completeness | The setup and supporting steps make the final beat understandable. |
| Ending/payoff | The clip delivers the result or conclusion it leads you to expect. |
| Visual framing | The important subject, diagrams and on-screen information are easy to see on a phone. |
| Caption quality | Captions are legible, timed, faithful and placed away from important content. |
| Overall watchability | The clip works as a short-form video from start to finish. |

Answer **Would you publish this clip as a Short or Reel without further editing?** with Yes or No. Add specific observations using clip playback times where possible. In Suggested cuts, say what to start earlier, end later, move or remove. Add source-time references only if you already know them. For the optional comparison sheet, rate the two food cuts first, then choose an anonymous clip or No preference. The other three schema pairs selected identical source ranges. That does not establish editorial equivalence, and alternate schema-specific edits were not rendered.

## Evidence-based findings

**Food.** Decoded local source frames show a plate ready at 154 s, active plating at 157 s and a close-up of the finished dish at 166 s. The initial revised-prompt run returned candidates at 4.5–26.5, 103–136 and 196–230 s. Every candidate's multimodal observation object was empty. The third candidate claimed thickening and begins beyond the 177.969 s source. Local validation rejected it correctly. Neither the first run nor the rerun returned a timed dish reveal or a multi-cut proposal. The original full and compact planners received only the two accepted ranges. Both miss the result even though they favour different steps. Starting at 103 s and reaching the sampled 166 s close-up would need at least 63 s continuously. A shorter later continuous excerpt, or separate prep, cooking and plating intervals, could fit within 60 s. The first demonstrable loss is missing or mistimed evidence at generation. It is impossible to distinguish sparse provider sampling from recognition or reporting failure. The candidate selector and planner also failed to flag the mismatch between a comprehensive recipe claim and available proof. The opening-prep cut can still be assessed as a single technique.

**Travel.** The saved initial candidate's only reveal evidence is prose describing a scenic overlook within 19.5–53 s. The decoded cut ends in the forest. The raw response is unavailable. The only saved rejection starts outside the 115.897 s source. Both saved planners were confined to the same surviving range. Human review located the rock arch at 104–114 s. The third export puts it at the end and the fourth uses it as the opening. A continuous cut from 19.5 s through 114 s requires 94.5 s. Two separate ranges fit. The observed gap starts before replanning; the assisted repair proves the editor can represent the needed cuts, while revised-prompt autonomy remains unmeasured.

**Education.** The first cut starts with a complete sentence about protons and ends after the closure about the pulse turning off. The supplied reference track exists only over the cut. A prior offline recognition check recovered the opening and closing sentences and flagged minor wording differences. That check did not cover preceding or following narration. The cut conveys a coherent mechanism from protons to tissue-dependent energy release. Whether the larger MRI context is essential for a first-time viewer remains a human judgement. Both archived renders have identical decoded audio and a 33.008 ms picture start offset. Earlier export-to-source checks across three points showed no accumulating drift on the same narration. Education 1 matches the supplied cue wording; Education 2 changes the first cue without moving it and introduces the dangling caption “magnetic charge” without its lead-in. The larger Bold text overlaps important diagram regions in sampled frames.

**Gaming.** Sampled exports show map flythroughs, location or feature labels and the game end card. That supports a visual tour. It does not show a player decision, battle outcome or standard HUD in the sampled footage. Both layouts retain the visible overlays. The blurred-fill rerun still uses only a central band for gameplay detail. A HUD-bearing source with a known game action is required to measure preservation and outcome selection. Separately, the same source under the title *0 A.D. Alpha 21 Ulysses Trailer* was locally unknown and routed visual-first without captions. *Rerun gaming 0 A.D.* matched the local gaming keyword and routed audio-visual, although both used native low-resolution mode. Gemini independently classed both as gaming. The runs chose slightly different ranges, but are insufficient to attribute any quality difference to title or routing.

## Failure matrix and proposed sequence

| Priority and type | Affected exports and evidence | Suspected stage and confidence | Saved-evidence test and eventual live need |
| --- | --- | --- | --- |
| 1 · Missing outcome or unsupported claim | Food 1–3. No supported plating range, empty observations and one late out-of-range candidate. Travel 1–2. Overlook prose with no timed observation. | Missing evidence at selection input is high confidence. Exact provider sampling or recognition cause remains unknown. | Replay source reports and test that unsupported claims stay unverified. A future controlled live run is required to prove autonomous discovery. |
| 2 · Narrative assembly | Travel 1–4. Assisted late cut fits; reveal-first and reveal-last have different endings. Food 1–3. A step-only clip cannot deliver a recipe result. | Planning and output claims. High confidence about absent intervals; preferred ordering depends on human review. | Use tagged source intervals to test setup/payoff joins and incomplete-evidence handling locally. Later live validation requires independently acquired evidence. |
| 3 · Caption fidelity and occlusion | Education 2. Missing opening phrase with otherwise identical timing and audio, and bold text over diagrams. Food 1–3. Visible source text and no separately editable captions. | Caption editing and layout. High confidence on the observed changes. Mandarin language fidelity and suitability need a fluent reviewer. | Reuse plans, timed text and decoded frames. No Gemini needed for preserved cues, diagram tests or on-screen text checks. |
| 4 · Inconsistent routing from titles | Gaming 1–2. Same YouTube ID, local category and route changed with the title. | Input classification. High confidence route changed. Low confidence it affected quality. | Replay title variants locally and assert stable routing with the same source signals, while preserving explicit overrides. Future live validation measures quality only after an offline fix. |
| 5 · Portrait legibility and source coverage | Gaming 1–2 and Food 1–3. Small horizontal image with retained labels or subtitles. Gaming lacks a demonstrated HUD target. | Layout and fixture selection. High confidence on composition; HUD performance unknown. | Use fixed saved cuts and labelled visual regions, plus a rights-cleared HUD fixture. Rendering tests need no Gemini. |

After collecting ratings, address supported claims and missing outcomes first, then narrative assembly, then caption and framing regressions. Fix title-only route sensitivity with offline fixtures independently of the planning work. Compare full and compact only with identical evidence. Keep full as default until multiple sources contain genuine choices and reviewers assess the result.

### Suggested acceptance criteria

- On a held-out, rights-cleared set across all four genres, collect at least two independent reviews per clip. Report the numerator and denominator for unaided publishability and every N/A. Report assisted repairs separately. Set a publishability target after measuring the current human baseline.
- For fixtures with a known key event, return a source-valid timed observation that overlaps the annotated event and includes the visually confirmed result in the final cut. Report discovery rate and median absolute start and end error separately. Annotate which required events were omitted and where they were lost. Leave unknown outcomes unverified and avoid claims that they are present.
- With setup and payoff evidence available, cover the expected beats within the configured duration budget. If required evidence is absent, state what is missing or describe the edit as a step-level highlight. Validate these cases on saved evidence before asking for a new provider run.
- Preserve the education cue wording and timestamps across edits that do not request caption changes. Use decoded output checks for spoken boundaries and diagram overlap. Preserve visible required labels or HUD regions on a gameplay fixture that actually contains a HUD.
- Run the same controlled model, media and sampling settings when measuring a prompt change. Record returned evidence, retained evidence, planner input, selected ranges and actual metered cost. Report observed provider frame positions only when exposed.

## Read-only verification

| Gemini usage metric | Before · 15:21 IST | After · 15:25 IST | Change |
| --- | ---: | ---: | ---: |
| Recorded calls in the local ledger | 71 | 71 | 0 |
| Metered input / output tokens in the ledger | 330,340 / 15,921 | 330,340 / 15,921 | 0 / 0 |
| Requests reported in Studio usage for the current quota day | 8 | 8 | 0 |
| Input / total tokens reported for the quota day | 28,520 / 32,908 | 28,520 / 32,908 | 0 / 0 |
| Reserved YouTube seconds for the quota day | 562.898 | 562.898 | 0 |

Read-only checks found Studio responding and its worker active at both snapshots. The previously deferred gaming and food jobs had already completed at attempt 1 before the audit. They remained completed. No services were restarted, and no jobs were queued, retried or edited. The full schema remains the default. The next implementation sprint is gated on completed human ratings.
