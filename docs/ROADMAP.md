# Clipr roadmap

Updated December 5, 2026. This file is the single list of Clipr's work: what is done, what is next, what is blocked and what counts as finished. Read it before starting any task and update it before stopping. [Working rules](../AGENTS.md) · [Current state](PROJECT_STATUS.md) · [History](WORK_LOG.md)

## Current development checkpoint

- **Committed baseline:** `f7fbbfe` on `main`, plus the evidence coverage map. It holds observation contract v2 with field-level diagnostics and offline replay, the request-fingerprint cache, the editorial baseline and the browser regression suite.
- **Tests:** 191 of 191 backend tests pass (December 5, multilingual transcription benchmark). The browser suite passed 130 of 130 on the isolated sandbox on December 5 with the caption placement changes.
- **Latest live result:** EVD-017 ran on December 5 with two requests. Travel: the reveal row carried 143.6 as its number and 1:43 as its clock time, and the clock reading of 103–115 s lies on the rock arch (102.5–115.8 s). The provider copies clock digits into the numeric field. Food: every number agrees with its clock string, yet the last two rows run to 4:05 on a 2:58 source, so food has a different fault. Disputed rows were rejected, nothing was repaired and no cut reached a late event. [TEMPORAL_LOCALISATION.md](TEMPORAL_LOCALISATION.md#second-attempt--result)
- **Local shot index:** built and measured offline (EVD-018). It found 67 of 72 known boundaries on four fixtures and places a cut at the start of all three reference events. Only the coverage map reads it. [SHOT_INDEX.md](SHOT_INDEX.md)
- **Evidence coverage map:** built and measured offline (EVD-022). It joins the shot index with a saved analysis and ranks uncovered intervals as verification targets. In nine saved reports no shot is covered by credible timed evidence, and the candidates never overlap a reference event. At the default budget of six windows every reference event start is inside a target. Analysis, planning and rendering do not use it. [EVIDENCE_COVERAGE.md](EVIDENCE_COVERAGE.md)
- **Caption placement:** captions can choose their position from local picture measurements, opt-in per clip (CAP-002, in progress). On the education fixture no cue is on the diagram in full frame or blurred fit for any template. In a centre crop every cue still is. [INTELLIGENT_CAPTION_PLACEMENT.md](INTELLIGENT_CAPTION_PLACEMENT.md)
- **Long-form foundation:** a whole-source transcript stage, a persistent stage store and owned temporary folders (LFA-001 and LFA-008 completed, LFA-003 in progress). A real recording of 2 h 9 min now yields one timed transcript in 14 resumable chunks with no repeated or out-of-order text at the joins, and survives a cancellation and a killed process. Opt-in: analysis, Studio and the duration limits are unchanged. [LONG_FORM_ANALYSIS.md](LONG_FORM_ANALYSIS.md#foundation-built)
- **Speech recognition:** Whisper Small multilingual runs locally on the CPU (LFA-010 completed) and was measured against references written by people (CAP-004 in progress). English: 6.5% word error on the two-hour recording, 13.4% on read sentences, 38.6% on a four-person meeting with overlap, and word starts within 250 ms for 83% of words. **Malayalam fails: 99% word and character error, output not in Malayalam script.** The cause is the model, not the pipeline. Hindi is 57.9%. Code-switched speech and podcasts as such are unmeasured: no fixture exists. [MULTILINGUAL_TRANSCRIPTION.md](MULTILINGUAL_TRANSCRIPTION.md)
- **Provider usage:** 79 recorded calls, 377,062 input and 23,148 output tokens, with 1,676.290 of 23,040 YouTube seconds reserved for the quota day. EVD-017 made three requests in all: one failed on December 4 and two succeeded on December 5.
- **Live Studio:** restarted on December 5 with a fresh build that includes the six fixes of `9cec6d0` (UIX-001). Projects, clips and jobs were intact.
- **Main blocker:** Clipr cannot yet find a late payoff unaided. Across five live requests in two experiments no cut reached the finished dish or the rock arch, and the provider placed the travel reveal beyond the end of the source in three responses. The provider reports the late events, but writes the travel time as clock digits and places the food events on a timeline longer than the source. Planner, scoring and story work wait on reliable timed evidence.

## Active sprint

**The roadmap was reorganised around a focused MVP on December 5: podcasts first, then lifestyle vlogs.** Every open task has a milestone in [MVP classification](#mvp-classification), and the scope and release gates are in [MVP_RELEASE_PLAN.md](MVP_RELEASE_PLAN.md). No gate has been measured and MVP readiness is not declared.

**CAP-002, intelligent caption placement, was built and measured on December 5 and stays in progress.** Its criterion is met in full frame and blurred fit and not in a centre crop. The remainder is recorded as CAP-009, CAP-010 and CAP-011. No live experiment is approved.

Decisions that need the owner:

0. The podcast validation sources and their rights (EVL-011), an independent reviewer for the human gates, and whether the proposed gate targets stand.
0a. Whether to run the comparative Malayalam benchmark (CAP-012) and which downloads it may make. The first candidate is a Malayalam fine-tune of Whisper Medium, about 0.8 GB. It also needs a few minutes of mixed Malayalam and English speech with a written reference from the owner. [MULTILINGUAL_TRANSCRIPTION.md](MULTILINGUAL_TRANSCRIPTION.md)#proposed-comparative-benchmark
1. Whether clock strings should replace numeric timestamps in the observation contract (EVD-019). EVD-017 supports it for the travel fault. It is a production contract change and is not approved.
2. Whether to investigate the food timeline overrun offline (EVD-024) before more live work on EVD-009.

**Long sources are now a release requirement.** A preflight on the held-out vlog found it is 3 h 10 min, three times the limit, and stopped before any request ([MALAYALAM_VLOG_BASELINE.md](MALAYALAM_VLOG_BASELINE.md)). The audit, design and offline feasibility are in [LONG_FORM_ANALYSIS.md](LONG_FORM_ANALYSIS.md), and the work is LFA-001 to LFA-008. The limits are unchanged.

**The long-form foundation was built on December 5.** LFA-001 (whole-source transcript) and LFA-003 (stage store) were built and verified offline, and LFA-008 (temporary-folder leak) is completed. What remains is recorded as LFA-009 to LFA-012. LFA-004 and LFA-005 are pending and the limits are unchanged.

**Real speech was measured on December 5.** LFA-010 and LFA-001 are completed against their criteria, on English. CAP-004 and EVL-011 are in progress. Malayalam recognition fails with the approved model, which is recorded as CAP-012 (blocked on approval), and invented words over music as CAP-013. No other model was downloaded and no provider request was made. [MULTILINGUAL_TRANSCRIPTION.md](MULTILINGUAL_TRANSCRIPTION.md)

**Next actionable task:** EDT-006, recommendation diversity, with the podcast validation set (EVL-011). Both are M0 and have no dependency. Then EDT-007, which with EDT-006 unblocks LFA-002, chunked discovery over the new transcript and stage store. English transcripts for long sources now exist, so this path can proceed on English. CAP-012 waits for the owner's approval and decides whether Malayalam podcasts can use local recognition. The LFA-004 measurement and any other provider request need approval. Earlier notes: CAP-006 follows. UIX-002 and CAP-009 are M2. The live Studio shows the new Position choice after its next approved restart. EVD-024 needs no provider request. EVD-020 and EVD-021 can be prepared offline, and their live comparisons need approval.

## Task counts

129 tasks. 91 are open: 2 at P0, 32 at P1, 33 at P2 and 24 at P3. By MVP milestone: 28 in M0, 15 in M1, 31 in M2 and 17 in M3.

| Priority | Completed | In progress | Pending | Blocked | Deferred | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| P0 | 17 | 0 | 1 | 0 | 1 | 19 |
| P1 | 11 | 3 | 27 | 2 | 0 | 43 |
| P2 | 9 | 1 | 27 | 4 | 1 | 42 |
| P3 | 1 | 0 | 12 | 0 | 12 | 25 |
| Total | 38 | 4 | 67 | 6 | 14 | 129 |

## Completion rules

A task is **Completed** only when every acceptance criterion that applies to it is met and the evidence column names the commit, test or document that shows it. The other statuses are **In progress** (work exists but criteria are unmet), **Pending** (not started, nothing in the way but its dependencies), **Blocked** (waiting on an approval, a reviewer or a provider) and **Deferred** (deliberately postponed).

The Verification column records how far the evidence goes. These states are not interchangeable.

| State | Meaning |
| --- | --- |
| Implemented | Code exists. Nothing else is claimed. |
| Offline verified | Passes tests or checks with local media, fixtures or mocked responses. No provider was involved. |
| Live verified | Observed with a real provider response or a real Studio run, with usage recorded. |
| Independently evaluated | Rated by people who did not produce the result. AI scores never count. |
| Production ready | Verified on the target host under its resource limits. Nothing is in this state. |

- An existing first version does not complete a capability. Single-face tracking does not complete subject-aware reframing. Story timelines do not complete autonomous narrative editing.
- A failed or inconclusive experiment is recorded as executed. The capability it tested stays Pending or Blocked.
- AI-generated scores and human ratings are kept in separate files and reported separately. So are autonomous and human-assisted edits.
- Never enter a test result, usage figure or rating that was not measured. Leave it blank and say why.
- New work found during a sprint gets a new ID here. IDs are never reused or renumbered.

## Decisions and constraints

- Clipr is local-first and general-purpose across video genres. Speech is one signal among picture and sound.
- The working architecture stays: the engine, FastAPI Studio, SQLite queue, single worker and Next.js editor. Changes extend it.
- The full planning schema is the default. Compact stays an option until PRV-001 is done.
- Temporal evidence extraction is opt-in and experimental.
- Every additional live Gemini experiment needs explicit approval first, with its estimated tokens and YouTube seconds stated. The free-tier project with billing disabled is the only provider account.
- No paid infrastructure and no new AI model without a decision recorded here.
- Source permissions are respected. Use authorised footage, keep source media immutable and get consent before sending media to a provider.
- The live Studio and its worker are not restarted or interrupted without need. Tests use the isolated sandbox.
- Oracle deployment is deferred. Any change on that host needs explicit approval.
- Held-out source: the Malayalam vlog https://youtu.be/r2nlcsUDopQ is reserved for the acceptance test EVL-006. It must not be analysed, downloaded or used for prompt tuning before then.

## Prioritised backlog

### P0 · Evidence reliability

| ID | Task | Priority | Status | Verification | Depends on | Acceptance criteria | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- |
| EVD-009 | Autonomous payoff discovery: with no reviewed timings in the request, return a source-valid observation that overlaps a reviewed event and include it in the final cut. | P0 | Pending | Two experiments executed, capability unproven | EVD-008, EVD-015, EVD-017 | On fixtures with known events (food plating 154–160 s and dish 166 s, travel arch 104–114 s) report discovery rate and median absolute start and end error. Omitted events are listed with the stage that lost them. Live requests need approval. | Four-request comparison `ea5e076`: 0 of 3 reference events retained. One-request V2 run: the arch was still not located. The provider reported the arch in three responses with unusable times: [TEMPORAL_LOCALISATION.md](TEMPORAL_LOCALISATION.md). EVD-017: the arch's clock times were right, but the row was rejected as disputed, so no cut reached it. |

### P1 · Core editorial intelligence

| ID | Task | Priority | Status | Verification | Depends on | Acceptance criteria | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- |
| EDT-001 | Narrative understanding and story assembly from autonomously acquired evidence. | P1 | Pending | Assembly offline verified on reviewed intervals | EVD-009 | With setup and payoff evidence acquired without human intervals, the plan covers the expected beats inside the duration budget on at least one fixture per validated genre. Saved-evidence replay passes before any live run. | Story timeline `dc5ead0`. Live Manhattan story from reviewed saved evidence `68335bb`. Reviewed-interval assembly `c762385`. |
| EDT-002 | Autonomous multi-segment editing end to end in Studio: analysis proposes a story with no human-supplied interval. | P1 | Pending | Not verified | EDT-001 | A live Studio analysis yields a multi-cut story that validates, exports and contains its promised payoff on two genres. Assisted results are reported separately. | The live temporal run returned no stories in either arm (`ea5e076`). An assisted travel story exists (`63e2599`). |
| EDT-003 | Hook, setup, progression, payoff and reaction detection as timed, validated roles. | P1 | Pending | Kinds defined, detection unverified | EVD-008 | Roles arrive as source-valid observations and are compared with reviewer event marks on the fixtures. Discovery rate is reported per role. | Kinds are listed in `engine/observation_contract.py` (`0b0e707`). |
| EDT-004 | Adaptive genre-aware editorial scoring, validated against human ratings. | P1 | Pending | Implemented; weights are hypotheses | EVL-001 | Rank agreement between AI scores and independent ratings is reported per genre. Weights change only on that evidence. | Profiles in `dc5ead0`. AI scores of 85–90.5 sit on cuts that miss their payoff: [EDITORIAL_EVALUATION.md](EDITORIAL_EVALUATION.md). |
| EDT-005 | Intelligent clip duration and pacing: choose several cuts or a longer bound when one continuous range cannot reach the result, and trim credits and dead time. | P1 | Pending | Not implemented | EVD-009 | On the food fixture the plan reaches the finished dish within the configured limit using separate ranges. The gaming cut no longer runs into credits. | Food needs at least 63 s continuously from 103 s: [EDITORIAL_EVALUATION.md](EDITORIAL_EVALUATION.md). |
| EDT-006 | Semantic deduplication and recommendation diversity, including the candidate shortfall (one or two returned of five requested). | P1 | Pending | Overlap and topic rejection implemented | — | On sources with several distinct moments the candidate list holds distinct topics, measured against reviewer labels. A shortfall is reported with its cause per source. | [REAL_WORLD_VALIDATION.md](REAL_WORLD_VALIDATION.md). |
| RFM-001 | General subject-aware vertical reframing for objects, hands, food, products and scenery. | P1 | Pending | Not implemented | EVL-005 | Per-category fixtures keep the annotated subject inside the crop, against a target set after the first measurement. Each proposed model has its licence and CPU cost documented. A deterministic fallback remains. | Existing layouts only: centre crop, blurred fit, full frame, manual crop, single-face tracking and two-face split. |
| RFM-002 | Multi-person and moving-subject tracking, including active-speaker selection. | P1 | Pending | Not implemented | — | Benchmarked on annotated speaker handoffs against the fixed crop. Face-loss and camera-change behaviour is reported. | YuNet uses picture detections only. TalkNet is unmeasured: [STUDIO.md](STUDIO.md). |
| RFM-003 | Preservation of important objects, diagrams, slides, on-screen text and gameplay HUD. | P1 | Pending | Full-frame preservation only | EVL-005 | Labelled regions on education and HUD fixtures stay visible and legible in decoded output. Captions do not cover them. | Full frame `dc5ead0`. Blurred fit default `30dc823`. |
| RFM-004 | Portrait legibility of landscape sources: blurred fit leaves the picture in about a third of the frame. | P1 | Pending | Not implemented | RFM-001 | A measured increase in picture area on the gaming and food fixtures with no loss of labelled content. | [REAL_WORLD_VALIDATION.md](REAL_WORLD_VALIDATION.md), [BENCHMARKS.md](BENCHMARKS.md). |
| CAP-002 | Caption placement that avoids important picture content automatically. | P1 | In progress | Offline verified in full frame and blurred fit. Not met in a centre crop | — | Decoded frames on the education fixture show no caption box over labelled diagram regions for any template. | Built as an opt-in position measured locally. Education: Bold 9 of 9 cues on the diagram → 0 of 9 in full frame and blurred fit, other templates 0. Centre crop: 9 of 9 for every template, no free area (CAP-009). Manual positions, wording and timing unchanged, preview equals export, 0 position changes in 72 exports. 16 tests and one browser check. [INTELLIGENT_CAPTION_PLACEMENT.md](INTELLIGENT_CAPTION_PLACEMENT.md) |
| CAP-003 | Caption accuracy and segmentation: speech accuracy against an independent reference, and cue splitting (three-line cues that break mid-sentence). | P1 | Pending | Agreement with the supplied track only | CAP-004 | WER and cue offset against annotated references. Cues respect a line and word limit at clause boundaries on the education fixture. | [CAPTION_PIPELINE.md](CAPTION_PIPELINE.md), [EDITORIAL_QUALITY.md](EDITORIAL_QUALITY.md). Measured on real speech: recogniser segments end at a sentence end with precision 0.32 on continuous argument, and 42.8% read faster than 20 characters per second. [MULTILINGUAL_TRANSCRIPTION.md](MULTILINGUAL_TRANSCRIPTION.md)#segmentation-and-readability |
| CAP-012 | Malayalam speech recognition fails with the approved model: 99% word and character error, output not in Malayalam script. Choose a recogniser for Malayalam and mixed speech by a comparative benchmark on identical audio. | P1 | Blocked | Failure measured. Comparison not run: needs approval to download models, and references from the owner | CAP-004 | The candidates are run on the same Malayalam, mixed and control audio with the existing scorer. One meets the agreed rule for character error, script, speed, memory and timings and becomes a named backend, or local recognition is declared English-only and Malayalam captions come from supplied or YouTube captions. | Investigation, alternatives and the proposed benchmark: [MULTILINGUAL_TRANSCRIPTION.md](MULTILINGUAL_TRANSCRIPTION.md)#malayalam-investigation |
| EVD-019 | Clock-digit diagnostic: label accepted numeric times that also read as a clock time inside the source. A label only. No value is changed or rejected by it. | P1 | Pending | Prototype offline verified | EVD-017 | Reports carry the label per field. Tests cover the saved travel and food values. Decide after EVD-017 whether clock strings replace numeric fields in the contract. | `tests/temporal_grounding_prototype.py`, [TEMPORAL_LOCALISATION.md](TEMPORAL_LOCALISATION.md). EVD-017 confirmed digit copying on travel. Replacing numeric fields is a contract change and needs approval. |
| EVD-024 | Timeline overrun: the provider places late food events beyond the end of the source while its numeric and clock forms agree (completion at 3:50–4:05 on a 2:58 source). Find the cause offline. | P1 | Pending | Observed in one response, consistent with two earlier ones | EVD-017 | A written analysis compares every saved food time with decoded footage for scale and drift, checks the sampling configuration and states what is ruled out. No correction is applied. Any live probe is proposed separately with its budget. | [TEMPORAL_LOCALISATION.md](TEMPORAL_LOCALISATION.md#second-attempt--result). Earlier food rows at 196–230 s and 103–136 s fit the same pattern. |
| EVL-001 | Independent human editorial ratings of the 11 archived exports. | P1 | Blocked | Pack ready, sheets blank | — | At least two independent reviewers per clip complete `ratings.csv`. Publishability is reported as numerator and denominator with every N/A. Autonomous and assisted clips are reported separately. AI scores stay in a separate file. | Blocked on reviewers. Pack at `storage/validation/editorial-quality-evaluation`, baseline `11d0b75`. |
| EVL-003 | Set the publishability target from the measured human baseline. | P1 | Pending | — | EVL-001 | A numeric target per genre is written into this roadmap with the baseline it came from. | Criteria in [EDITORIAL_EVALUATION.md](EDITORIAL_EVALUATION.md). |
| EDT-007 | Transcript-grounded podcast highlights: self-contained conversational moments chosen from a timed transcript, with cut points taken from the transcript. | P1 | Pending | Not implemented | CAP-006 | On the podcast validation set every recommended highlight starts and ends on a transcript sentence boundary, and the standalone and relevance gates of the release plan are measured. No reviewed interval is supplied. | Added by the MVP plan: [MVP_RELEASE_PLAN.md](MVP_RELEASE_PLAN.md) |
| EDT-008 | Transcript-grounded multi-cut podcast stories: question, answer and payoff with tangents removed. | P1 | Pending | Not implemented | EDT-007, AUD-002 | Studio proposes a story of two or more cuts on a podcast source with no human-supplied interval. Every join passes the dialogue-boundary and audio-join checks. | Added by the MVP plan: [MVP_RELEASE_PLAN.md](MVP_RELEASE_PLAN.md) |
| EVL-011 | Podcast validation set: rights-cleared single-speaker, two-person, multi-person, Malayalam, English, mixed-language and long-form sources with reference transcripts, sentence boundaries and speaker turns. | P1 | In progress | Partly built. Six classes missing | — | Sources P1 to P6 of the release plan are named with their rights. Each has an independent transcript reference and annotated boundaries and turns. No production code reads the annotations. | `examples/transcription-fixtures.json` names ten fixtures with provenance, licence and reference: English narration, read English, Malayalam and Hindi, a four-person English meeting with word times and laughs, and a twelve-speaker recording of 2 h 9 min. Missing: mixed Malayalam and English, two-person podcasts, conversational Malayalam, Malayalam word timings, long-form Malayalam, and the named sources P1 to P6. [MULTILINGUAL_TRANSCRIPTION.md](MULTILINGUAL_TRANSCRIPTION.md)#missing-fixtures |
| EVL-012 | End-to-end podcast validation against the release gates, with measured and human results kept apart. | P1 | Pending | Not run | EVL-011, EDT-006, EDT-007, EDT-008, RFM-002, CAP-003, CAP-005, CAP-011, AUD-002, AUD-003, EVL-007 | Every gate in the release plan has a measured or independently rated result on P1 to P6, recorded in BENCHMARKS.md with provider usage. Failures are reported as failures. | Added by the MVP plan: [MVP_RELEASE_PLAN.md](MVP_RELEASE_PLAN.md) |
| EVL-013 | Podcast MVP readiness review. | P1 | Pending | Not run | EVL-012 | A written decision from the measured gates: ready, or the list of gates not met. Readiness is not declared without the evidence. | Added by the MVP plan: [MVP_RELEASE_PLAN.md](MVP_RELEASE_PLAN.md) |
| EVL-014 | Lifestyle vlog validation set: rights-cleared family, moving-camera and long-form vlogs with annotated setup, progression and payoff. | P1 | Pending | Not chosen | — | Sources V1 to V3 of the release plan are named with their rights and annotated events. The held-out source of EVL-006 is not part of this set. | Added by the MVP plan: [MVP_RELEASE_PLAN.md](MVP_RELEASE_PLAN.md) |
| EVL-015 | End-to-end lifestyle vlog validation against the release gates. | P1 | Pending | Not run | EVL-014, EDT-002, EVD-009, RFM-002, EVL-012 | Every gate has a measured or independently rated result on V1 to V3. The held-out run (EVL-006) follows only after this passes and is approved. | Added by the MVP plan: [MVP_RELEASE_PLAN.md](MVP_RELEASE_PLAN.md) |
| LFA-002 | Chunked transcript discovery and global ranking for long sources. | P1 | Pending | Planning functions tested offline | LFA-001, LFA-003, EDT-007, EDT-006 | Every chunk nominates candidates with transcript-derived times, duplicates from overlaps are merged, and the final ranking draws on the whole source. On a long annotated podcast the recommendations are not concentrated in the first hour. | `engine/long_form.py`, `tests/test_long_form.py`, [LONG_FORM_ANALYSIS.md](LONG_FORM_ANALYSIS.md) |
| LFA-003 | Resumable analysis: a stage store, budget enforcement and continuation after deferral or partial failure. | P1 | In progress | Offline verified with local stages. No provider stage exists yet and the Studio worker does not use the store (LFA-009) | — | A job interrupted after some stages continues from the first unfinished one and repeats no provider request. Nothing over the run's token, request or YouTube-second budget is sent. A failed stage is reported with the interval it left unread. | Built: `engine/stages.py`, `tests/test_stages.py`. A killed run resumed with 9 of 25 chunks reused and none repeated; a failed stage reports its unread interval; the budget schedule reads stored state. Not met: no provider request has gone through it. [LONG_FORM_ANALYSIS.md](LONG_FORM_ANALYSIS.md#foundation-built) |
| LFA-004 | Reservation accuracy for long sources: the transcript estimate uses bytes, and what the provider charges for a bounded window is unknown. | P1 | Pending | Measured offline for bytes. Provider accounting not measured | PRV-006 | The text estimate comes from a token count. One approved measurement records what a bounded window is charged in tokens and YouTube time, and the ledger reserves accordingly. | A Malayalam transcript stops fitting one request at about 59 minutes on bytes alone: [LONG_FORM_ANALYSIS.md](LONG_FORM_ANALYSIS.md) |
| LFA-005 | Raise the 60-minute limits in Studio, the engine and the local-media probe for the progressive route, and export from a long local file. | P1 | Pending | Limits unchanged | LFA-002, LFA-003, PLT-003 | Sources up to four hours are accepted on the transcript route only after LFA-002 and LFA-003 pass. A clip from the last hour of a long local file exports with correct timing. Whole-video analysis stays limited to what one request can carry. | `studio/api.py`, `engine/youtube.py`, `engine/media.py`, `apps/web/app/studio.tsx`: [LONG_FORM_ANALYSIS.md](LONG_FORM_ANALYSIS.md) |
| LFA-006 | Selective audiovisual verification on long sources within a fixed budget. | P1 | Pending | Not implemented beyond the hybrid checks | LFA-002, LFA-004 | Short windows around the top candidates are verified with times mapped locally from the window offset. The budget is enforced and the cost per source is recorded. | Six checks on a three-hour source reserve 64,800 YouTube seconds today: [LONG_FORM_ANALYSIS.md](LONG_FORM_ANALYSIS.md) |
| LFA-007 | Long vlogs: per-shot local signals, a timestamp-labelled frame survey sampled by shot, and coverage-driven verification with a reserved share for uncovered and late intervals. | P1 | Pending | Not implemented. Shot index measured at four hours on synthetic footage | LFA-003, EVD-021, EVD-022, AUD-001 | On an annotated long vlog a silent visual event in the last third is surveyed and reaches verification. The share of shots with no evidence is reported. | Design only. EVD-009 has not yet found a late payoff: [LONG_FORM_ANALYSIS.md](LONG_FORM_ANALYSIS.md) |
| LFA-009 | Wire the transcript stage and the stage store into the Studio worker and the analysis job, with stage progress in Studio. | P1 | Pending | Not started. Command line and internal interface only | LFA-002 | A Studio job on a long source runs through stored stages, survives a worker restart without repeating a finished stage or a provider request, and shows stage progress. Analysis and export of sources under the limit are unchanged. | `python -m engine transcript` and `engine.stages.Store` are the only entry points today. [LONG_FORM_ANALYSIS.md](LONG_FORM_ANALYSIS.md#foundation-built) |

### P2 · Broader capabilities and product maturity

| ID | Task | Priority | Status | Verification | Depends on | Acceptance criteria | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- |
| CAP-004 | Whisper and forced-alignment benchmark on annotated English, Malayalam, Hindi and mixed speech. | P2 | In progress | English measured. Malayalam and Hindi text only. Mixed speech not measured | — | Independent word lists with timings exist per language. WER, cue offset and word timing error are in BENCHMARKS.md, with the recogniser and hardware named. | `engine/transcript_eval.py`, `tests/transcription_benchmark.py`. Whisper Small on the development laptop: English 6.5% to 38.6% word error by fixture, word starts at a median of 0.05 s on 1,858 hand-timed words, Hindi 57.9%, Malayalam 99%. Not met: no word list with timings for Malayalam or Hindi, no mixed-speech reference, and no forced alignment was tried. [BENCHMARKS.md](BENCHMARKS.md#multilingual-transcription--local), [MULTILINGUAL_TRANSCRIPTION.md](MULTILINGUAL_TRANSCRIPTION.md) |
| CAP-005 | Malayalam, English, Hindi and mixed-language speech support end to end, from recognition to shaped captions. | P2 | Pending | Glyph shaping check only | CAP-004 | An authorised source per language exports with captions a fluent reviewer accepts. Editorial copy follows the requested locale. | A Malayalam request returned English editorial copy: [BENCHMARKS.md](BENCHMARKS.md). Malayalam recognition fails with the installed model (CAP-012): [MULTILINGUAL_TRANSCRIPTION.md](MULTILINGUAL_TRANSCRIPTION.md). |
| CAP-013 | The recogniser invents short words where nobody speaks: 18 one-word segments over two minutes of music and one over digital silence. | P2 | Pending | Measured | CAP-004 | The music, silence and noise fixtures give no words, and the English fixtures lose no more than one point of word error. | [MULTILINGUAL_TRANSCRIPTION.md](MULTILINGUAL_TRANSCRIPTION.md)#no-speech |
| CAP-006 | Verify authorised YouTube caption retrieval. | P2 | Pending | Not verified | — | Retrieval works on a source with permitted captions and is refused, with a reason, where it is not permitted. | [CAPTION_PIPELINE.md](CAPTION_PIPELINE.md). |
| CAP-007 | Mandarin caption and narration review by a fluent listener, and handling of source-baked subtitles. | P2 | Blocked | Not reviewed | — | A fluent reviewer signs off the food exports' text and joins. Baked-in subtitles are either preserved legibly or reported. | Blocked on a reviewer. |
| CAP-008 | Exports have no captions when there is no subtitle file and no local speech model is configured. | P2 | Pending | Known behaviour | CAP-004 | Studio states before export that the clip will have no captions and why, or a configured local model supplies them. | [REAL_WORLD_VALIDATION.md](REAL_WORLD_VALIDATION.md). |
| CAP-009 | Caption placement when the picture fills the canvas and no area is free (centre crop of slides or scenery, close split). | P2 | Pending | Flag only | CAP-002 | When placement reports `obstructed`, the editor says so and offers a layout with free area, or captions are scaled to fit one. Education in a centre crop no longer exports with every cue on the diagram unwarned. | Education and travel centre crop: every cue on the labelled region. [INTELLIGENT_CAPTION_PLACEMENT.md](INTELLIGENT_CAPTION_PLACEMENT.md) |
| CAP-010 | Caption placement does not recognise burnt-in text, titles or HUDs. | P2 | Pending | Measured | CAP-002 | On a gaming source with a HUD or titles, automatic placement is never worse than the template position, measured on labelled regions. | Gaming centre crop, Bold: 0 → 6 cues on the map titles under automatic placement. A still-detail cue was tried and changed nothing. [INTELLIGENT_CAPTION_PLACEMENT.md](INTELLIGENT_CAPTION_PLACEMENT.md) |
| CAP-011 | Face-aware caption placement without manual setup, and in split layouts. | P2 | Pending | One fixture, model optional | CAP-002, INF-009 | A face detector is available by default after its licence check. Captions avoid both faces of a split on an annotated fixture, and several talking-head sources are measured. | No detector is installed by default, so upper and middle positions are withheld on canvas-filling pictures. Split with two close faces has no clear position. [INTELLIGENT_CAPTION_PLACEMENT.md](INTELLIGENT_CAPTION_PLACEMENT.md) |
| AUD-001 | Audio intelligence: laughter, applause, music changes and other sound events as validated evidence. | P2 | Pending | Probe only | EVD-008 | Sound observations pass the contract and are compared with reviewer marks. Loudness alone never selects a highlight. | The inline audio probe passed with no timing reference: [PROJECT_STATUS.md](PROJECT_STATUS.md). |
| AUD-002 | Dialogue preservation: cut boundaries on sentence or silence boundaries. | P2 | Pending | Not implemented | — | On speech fixtures no cut starts or ends inside a word, measured against aligned transcripts. | Planned in the project brief. The engine has no voice-activity step. |
| AUD-003 | Audio join quality and clipping at cuts. | P2 | Pending | Not measured | — | Joins in multi-cut exports are free of clicks by measurement and by listening review. True peak stays below 0 dBFS. | Travel peak 0.0 dBFS: [BENCHMARKS.md](BENCHMARKS.md). |
| EVL-002 | Blind preference between the two saved food cuts (full against compact planner). | P2 | Blocked | Sheet blank | — | At least two reviewers record a preference or none. | Blocked on reviewers. Same pack as EVL-001. |
| EVL-004 | Broader genre and source validation. Four of the fourteen Phase 4 categories have been run. | P2 | Pending | Not run | EVD-009 | Independently reviewed exports for tech review, daily or lifestyle vlog, podcast or interview, and beauty, each rights-cleared, plus one multi-segment story. Live requests need approval. | Acceptance list in [PHASE_4_PLAN.md](PHASE_4_PLAN.md). |
| EVL-005 | A rights-cleared gaming fixture with a HUD and a known game action. | P2 | Pending | Not sourced | — | Source, licence, annotated HUD regions and the action time are in `examples/`. | The 0 A.D. trailer has no HUD: [EDITORIAL_EVALUATION.md](EDITORIAL_EVALUATION.md). |
| EVL-007 | Long-form sources of 30 to 60 minutes. | P2 | Pending | Earlier attempts deferred or failed. Audit and offline feasibility done for longer sources | — | One complete analysis and export per duration band with measured cost, on approved sources. | 41-minute and 59-minute runs were deferred or returned HTTP 503: [BENCHMARKS.md](BENCHMARKS.md). Sources over 60 minutes are refused by design and are now an MVP requirement, tracked as LFA-001 to LFA-007: [LONG_FORM_ANALYSIS.md](LONG_FORM_ANALYSIS.md). |
| EVL-008 | Listening review of the education wording differences and perceived audio-video sync. | P2 | Blocked | Not reviewed | — | A reviewer records a verdict on each flagged word and on sync for the education exports. | Blocked on a reviewer. |
| PRV-001 | Full against compact schema: quality and cost. | P2 | Pending | Cost live verified; quality unevaluated | EVL-002 | Quality is compared on identical evidence over several sources with real choices, using human preference. Full stays default until then. | Compact saved 51–64% of planning tokens on four pairs and chose a different food cut: [GEMINI_RELIABILITY.md](GEMINI_RELIABILITY.md). |
| PRV-002 | Live provider cache verification through Studio under request fingerprints. | P2 | Pending | Offline verified; CLI repeats live verified | — | After an approved Studio analysis, an identical one reports a cache hit with zero provider calls and zero reservation. A changed setting misses and lists the differing fields. | `6f5b1f2` offline. CLI repeats made zero calls in `ea5e076`. |
| PRV-003 | Advanced Gemini modes: agentic analysis, batched windows and other models. | P2 | Blocked | HTTP 503 on every attempt | — | A capability probe passes, then a comparison against low mode on the same source with measured tokens. Needs approval. | Blocked on provider availability and approval. [BENCHMARKS.md](BENCHMARKS.md). |
| PRV-004 | Local classification leaves some sources unknown (the gaming trailer title, the Chinese-titled food video). | P2 | Pending | Known limitation | — | Offline fixtures for both titles classify without a provider call, or the report shows the route as unknown with the fallback used. | [REAL_WORLD_VALIDATION.md](REAL_WORLD_VALIDATION.md). |
| UIX-006 | The draft monitor does not show final reframing, tracking, caption styling or audio treatment. | P2 | Pending | Known limitation | — | Either the preview matches the export for layout and caption style on the smoke fixture, or the monitor states what it omits. | [STUDIO.md](STUDIO.md). |
| UIX-007 | Editor usability and accessibility: a screen-reader pass and a second browser. | P2 | Pending | axe clean in Chrome only | — | A recorded screen-reader walk through both editors, and the suite passing in one more browser. | [STUDIO_UI_SPRINT.md](STUDIO_UI_SPRINT.md). |
| TST-002 | Remaining editor regression coverage: analysis dialogs with a mocked provider, burned-in caption wording, and the fixed waits. | P2 | Pending | — | — | Each gap in the suite's "Not covered" list is either tested or stated as out of scope with a reason. | [STUDIO.md](STUDIO.md#browser-regression-suite). |
| PLT-001 | macOS and Ubuntu compatibility. | P2 | Pending | Windows only | — | Backend suite, production build, browser suite and one export pass on each platform, with versions recorded. | Every measurement so far is Windows with Chrome. |
| PLT-002 | Performance and resource optimisation: repeated measurements, hardware encoding and long sources. | P2 | Pending | Single-run figures | — | Render and recognition time, CPU and memory are measured over repeated runs. Hardware encoding is compared for quality before any default changes. | [BENCHMARKS.md](BENCHMARKS.md). Hardware encoding has a one-frame smoke check only. |
| PLT-003 | Hard memory, disk and concurrency limits for the worker. | P2 | Pending | Not implemented | — | Configured ceilings are enforced and a test shows a job refused or stopped at the limit. | [VIDEO_PROCESSING.md](VIDEO_PROCESSING.md). |
| EVD-020 | Bounded-window evidence acquisition with deterministic mapping to source time, overlap handling and de-duplication. | P2 | Pending | Prototype offline verified | EVD-017 | Windows, mapping and merging run in the engine behind an option. One measured live comparison against the full-video pass, with approval. The quota reservation per window is verified against the provider before any long source is tried. | `tests/temporal_grounding_prototype.py`, [TEMPORAL_LOCALISATION.md](TEMPORAL_LOCALISATION.md). 9 of 13 past `segment` calls failed with HTTP 503. |
| EVD-021 | Timestamp-labelled frame checks for intervals that no accepted observation covers, so that verification is not limited to existing candidates. | P2 | Pending | Labels offline verified | EVD-018, EVD-022 | Token cost per sheet is measured on one approved request. Sending frames needs local authorised media and explicit consent. Results are compared with a short-window check on the same interval. | `tests/temporal_grounding_prototype.py`, [TEMPORAL_LOCALISATION.md](TEMPORAL_LOCALISATION.md). Targets and cost estimates in [EVIDENCE_COVERAGE.md](EVIDENCE_COVERAGE.md). |
| EVD-023 | Shot index accuracy on overlays and weak changes: animated titles read as gradual changes, a periodic flicker and a fade start read as weak cuts, and jump cuts in busy shots and slow dark fades can be missed. | P2 | Pending | Measured on four fixtures | EVD-018 | An independent annotation of at least four further sources. False boundaries fall without losing the dark cuts now found. No threshold is fitted to a single source. | [SHOT_INDEX.md](SHOT_INDEX.md): 14 false and 5 missed boundaries listed by cause. |

P3 work is deployment and deferred features, listed in their own sections below.

## MVP classification

The first release targets podcasts and conversational videos, then lifestyle and family vlogs. [MVP_RELEASE_PLAN.md](MVP_RELEASE_PLAN.md) holds the scope, the release gates and the validation set. This section assigns every open task to a milestone. It is separate from priority: IDs, priorities, statuses, dependencies and evidence are unchanged, and nothing was deleted or completed by the classification. Work is taken from M0 first.

| Milestone | Meaning | Open tasks |
| --- | --- | ---: |
| M0 | Podcast MVP release blockers | 28 |
| M1 | Lifestyle vlog MVP release blockers | 15 |
| M2 | Shared improvements after the MVP | 31 |
| M3 | Other genres and infrastructure | 17 |
| Total | | 91 |

M1 also depends on the shared M0 work on framing, captions, dialogue boundaries, audio and quota. M2 and M3 tasks are deferred until the MVP ships. Their status column still says what state the work is in. Completed tasks are history and are not classified.

### M0 · Podcast MVP release blockers

| ID | Priority | Status | Task | Why this milestone |
| --- | --- | --- | --- | --- |
| EDT-006 | P1 | Pending | Semantic deduplication and recommendation diversity, including the candidate shortfall (one or two… | Shortfall and repeats affect every recommendation |
| EDT-007 | P1 | Pending | Transcript-grounded podcast highlights: self-contained conversational moments chosen from a timed… | Core of the podcast product |
| EDT-008 | P1 | Pending | Transcript-grounded multi-cut podcast stories: question, answer and payoff with tangents removed. | Multi-cut stories are in scope |
| RFM-002 | P1 | Pending | Multi-person and moving-subject tracking, including active-speaker selection. | Multi-person and active-speaker framing |
| CAP-002 | P1 | In progress | Caption placement that avoids important picture content automatically. | Captions must not cover faces. Remaining work is in CAP-011 |
| CAP-003 | P1 | Pending | Caption accuracy and segmentation: speech accuracy against an independent reference, and cue splitting… | Caption accuracy gate |
| CAP-004 | P2 | In progress | Whisper and forced-alignment benchmark on annotated English, Malayalam, Hindi and mixed speech. | Gives the caption baseline |
| CAP-005 | P2 | Pending | Malayalam, English, Hindi and mixed-language speech support end to end, from recognition to shaped captions. | English, Malayalam and mixed captions |
| CAP-012 | P1 | Blocked | Malayalam speech recognition fails with the approved model: 99% word and character error, output not… | Malayalam podcasts have no usable local transcript |
| CAP-013 | P2 | Pending | The recogniser invents short words where nobody speaks: 18 one-word segments over two minutes of… | Invented captions over a podcast's intro music |
| CAP-006 | P2 | Pending | Verify authorised YouTube caption retrieval. | Transcript source for grounding |
| CAP-008 | P2 | Pending | Exports have no captions when there is no subtitle file and no local speech model is configured. | A podcast clip without captions is not releasable |
| CAP-011 | P2 | Pending | Face-aware caption placement without manual setup, and in split layouts. | Faces and split layouts are the podcast picture |
| INF-009 | P3 | Deferred | Licence checks before bundling: YuNet weights and the FFmpeg build. | Needed before a face model is on by default (CAP-011) |
| AUD-002 | P2 | Pending | Dialogue preservation: cut boundaries on sentence or silence boundaries. | Dialogue boundary gate |
| AUD-003 | P2 | Pending | Audio join quality and clipping at cuts. | Audio gate at joins |
| EVL-007 | P2 | Pending | Long-form sources of 30 to 60 minutes. | Podcasts are long |
| EVL-011 | P1 | In progress | Podcast validation set: rights-cleared single-speaker, two-person, multi-person, Malayalam, English,… | Every gate needs reference data |
| EVL-012 | P1 | Pending | End-to-end podcast validation against the release gates, with measured and human results kept apart. | Measures the gates |
| EVL-013 | P1 | Pending | Podcast MVP readiness review. | The release decision |
| LFA-002 | P1 | Pending | Chunked transcript discovery and global ranking for long sources. | Podcasts are long |
| LFA-003 | P1 | In progress | Resumable analysis: a stage store, budget enforcement and continuation after deferral or partial failure. | A long analysis spans several requests and possibly days |
| LFA-004 | P1 | Pending | Reservation accuracy for long sources: the transcript estimate uses bytes, and what the provider charges… | Without it long Malayalam sources split needlessly and checks are unaffordable |
| LFA-005 | P1 | Pending | Raise the 60-minute limits in Studio, the engine and the local-media probe for the progressive route, and… | The source that prompted this is 3 h 10 min |
| LFA-006 | P1 | Pending | Selective audiovisual verification on long sources within a fixed budget. | Confirms who is on screen for podcast clips |
| LFA-009 | P1 | Pending | Wire the transcript stage and the stage store into the Studio worker and the analysis job, with… | Long sources must run from Studio, not a command line |
| PRV-002 | P2 | Pending | Live provider cache verification through Studio under request fingerprints. | Repeat analyses must cost nothing |
| PRV-006 | P3 | Pending | The quota ledger reserves the whole source duration for every native request, including failed ones. | A long source exhausts the daily allowance quickly |

Order of work: LFA-001 and LFA-003 first, since long sources block everything measured on real podcasts, then LFA-004, LFA-002, LFA-005 and LFA-006 as their dependencies allow. Alongside: EDT-006 with EVL-011, then CAP-006 and EDT-007, then AUD-002, AUD-003 and EDT-008, then RFM-002, then CAP-004 followed by CAP-003, CAP-005, CAP-008, INF-009, CAP-011 and the rest of CAP-002, then EVL-007, PRV-006 and PRV-002, then EVL-012 and EVL-013.

### M1 · Lifestyle vlog MVP release blockers

| ID | Priority | Status | Task | Why this milestone |
| --- | --- | --- | --- | --- |
| EVD-009 | P0 | Pending | Autonomous payoff discovery: with no reviewed timings in the request, return a source-valid observation… | Vlog payoff needs unaided discovery |
| EVD-019 | P1 | Pending | Clock-digit diagnostic: label accepted numeric times that also read as a clock time inside the source. A… | General temporal grounding |
| EVD-020 | P2 | Pending | Bounded-window evidence acquisition with deterministic mapping to source time, overlap handling and… | Evidence on long vlogs |
| EVD-021 | P2 | Pending | Timestamp-labelled frame checks for intervals that no accepted observation covers, so that verification is… | Verifies intervals no observation covers |
| EVD-024 | P1 | Pending | Timeline overrun: the provider places late food events beyond the end of the source while its numeric and… | General temporal fault, seen on food |
| BUG-002 | P1 | Pending | An in-range timestamp can point at the wrong footage and pass validation. The Studio food candidate at… | Wrong footage would pass into a vlog story |
| EDT-001 | P1 | Pending | Narrative understanding and story assembly from autonomously acquired evidence. | Vlog storytelling |
| EDT-002 | P1 | Pending | Autonomous multi-segment editing end to end in Studio: analysis proposes a story with no human-supplied… | Autonomous multi-cut vlog stories |
| EDT-003 | P1 | Pending | Hook, setup, progression, payoff and reaction detection as timed, validated roles. | Setup, progression and payoff as timed roles |
| EDT-005 | P1 | Pending | Intelligent clip duration and pacing: choose several cuts or a longer bound when one continuous range… | Several cuts when one range cannot reach the payoff |
| AUD-001 | P2 | Pending | Audio intelligence: laughter, applause, music changes and other sound events as validated evidence. | Reactions and laughter as evidence |
| EVL-006 | P2 | Deferred | Real-world long-form Malayalam vlog acceptance test on the held-out source https://youtu.be/r2nlcsUDopQ. | Final held-out acceptance. Stays deferred until then |
| EVL-014 | P1 | Pending | Lifestyle vlog validation set: rights-cleared family, moving-camera and long-form vlogs with annotated… | Reference data for the vlog gates |
| EVL-015 | P1 | Pending | End-to-end lifestyle vlog validation against the release gates. | Measures the vlog gates |
| LFA-007 | P1 | Pending | Long vlogs: per-shot local signals, a timestamp-labelled frame survey sampled by shot, and coverage-driven… | Late and silent events are the vlog risk |

### M2 · Shared improvements after the MVP

| ID | Priority | Status | Task | Why this milestone |
| --- | --- | --- | --- | --- |
| EDT-004 | P1 | Pending | Adaptive genre-aware editorial scoring, validated against human ratings. | Useful to both targets, not needed to release |
| RFM-001 | P1 | Pending | General subject-aware vertical reframing for objects, hands, food, products and scenery. | Objects, food and products. People tracking is RFM-002 |
| RFM-004 | P1 | Pending | Portrait legibility of landscape sources: blurred fit leaves the picture in about a third of the frame. | Useful to both targets, not needed to release |
| RFM-005 | P3 | Pending | Tracking sampled at 4 fps and at 2 fps has no crop-quality comparison. | Useful to both targets, not needed to release |
| CAP-009 | P2 | Pending | Caption placement when the picture fills the canvas and no area is free (centre crop of slides or scenery,… | Mostly slides and scenery. Close splits are handled under CAP-011 |
| EVL-001 | P1 | Blocked | Independent human editorial ratings of the 11 archived exports. | Rates non-podcast exports. MVP human review is EVL-012 |
| EVL-003 | P1 | Pending | Set the publishability target from the measured human baseline. | The MVP uses the gates of the release plan |
| EVL-009 | P3 | Pending | Five earlier review packs have blank sheets and overlap the current pack. | Useful to both targets, not needed to release |
| PRV-001 | P2 | Pending | Full against compact schema: quality and cost. | Useful to both targets, not needed to release |
| PRV-004 | P2 | Pending | Local classification leaves some sources unknown (the gaming trailer title, the Chinese-titled food video). | Evidence is a gaming and a food title |
| PRV-005 | P3 | Pending | Studio cannot detect a source replaced behind the same YouTube ID and duration. | Useful to both targets, not needed to release |
| UIX-002 | P2 | Pending | End trim handles expose no `aria-valuemax`. | Useful to both targets, not needed to release |
| UIX-003 | P3 | Pending | Arrow keys still seek while a plain button has focus. | Useful to both targets, not needed to release |
| UIX-004 | P3 | Pending | Undoing every edit leaves the editor marked as edited. | Useful to both targets, not needed to release |
| UIX-005 | P3 | Pending | The editor preview has no volume or mute control. | Useful to both targets, not needed to release |
| UIX-006 | P2 | Pending | The draft monitor does not show final reframing, tracking, caption styling or audio treatment. | Useful to both targets, not needed to release |
| UIX-007 | P2 | Pending | Editor usability and accessibility: a screen-reader pass and a second browser. | Useful to both targets, not needed to release |
| UIX-008 | P3 | Pending | No deep links for projects and tabs. | Useful to both targets, not needed to release |
| UIX-009 | P3 | Deferred | Timeline snapping, resizable panels, adjustable timeline height, waveforms, thumbnails and touch input. | Useful to both targets, not needed to release |
| UIX-010 | P3 | Deferred | Batch download, export and caption defaults in Settings, and server-sent progress. | Useful to both targets, not needed to release |
| TST-002 | P2 | Pending | Remaining editor regression coverage: analysis dialogs with a mocked provider, burned-in caption wording,… | Useful to both targets, not needed to release |
| TST-003 | P3 | Pending | An endpoint-security script injected into Chrome stalls hydration. Only the test runner filters it. | Useful to both targets, not needed to release |
| TST-004 | P3 | Deferred | A frontend unit-test runner. | Useful to both targets, not needed to release |
| PLT-002 | P2 | Pending | Performance and resource optimisation: repeated measurements, hardware encoding and long sources. | Useful to both targets, not needed to release |
| PLT-003 | P2 | Pending | Hard memory, disk and concurrency limits for the worker. | Useful to both targets, not needed to release |
| BUG-001 | P2 | Pending | Rendered video starts about 33 ms after audio and is one frame short. The offset is constant and does not… | Constant 33 ms, inside the proposed 45 ms gate. Stays open |
| DOC-002 | P3 | Pending | Stale descriptions in AI_PIPELINE.md, VIDEO_PROCESSING.md, PROJECT_STRUCTURE_AND_SCOPE.md,… | Useful to both targets, not needed to release |
| EVD-010 | P0 | Deferred | Sampling coverage experiment: change one sampling setting with the contract held fixed. | Useful to both targets, not needed to release |
| EVD-023 | P2 | Pending | Shot index accuracy on overlays and weak changes: animated titles read as gradual changes, a periodic… | Useful to both targets, not needed to release |
| LFA-011 | P3 | Pending | The stage store keeps every result. Results for replaced sources, changed settings and abandoned… | Housekeeping |
| LFA-012 | P3 | Pending | Temporary folders outside the owned workspace: the render path and caption measurement still make… | Housekeeping |

### M3 · Other genres and infrastructure

| ID | Priority | Status | Task | Why this milestone |
| --- | --- | --- | --- | --- |
| RFM-003 | P1 | Pending | Preservation of important objects, diagrams, slides, on-screen text and gameplay HUD. | Diagrams, slides and HUD: genre-specific |
| CAP-007 | P2 | Blocked | Mandarin caption and narration review by a fluent listener, and handling of source-baked subtitles. | Mandarin and food |
| CAP-010 | P2 | Pending | Caption placement does not recognise burnt-in text, titles or HUDs. | Burnt-in titles and HUD: genre-specific |
| EVL-002 | P2 | Blocked | Blind preference between the two saved food cuts (full against compact planner). | Food |
| EVL-004 | P2 | Pending | Broader genre and source validation. Four of the fourteen Phase 4 categories have been run. | Other genres |
| EVL-005 | P2 | Pending | A rights-cleared gaming fixture with a HUD and a known game action. | Gaming |
| EVL-008 | P2 | Blocked | Listening review of the education wording differences and perceived audio-video sync. | Education |
| PRV-003 | P2 | Blocked | Advanced Gemini modes: agentic analysis, batched windows and other models. | Deployment and platform work, after the MVP |
| PLT-001 | P2 | Pending | macOS and Ubuntu compatibility. | Deployment and platform work, after the MVP |
| INF-001 | P3 | Deferred | Oracle Cloud readiness: read-only host inspection. | Deployment and platform work, after the MVP |
| INF-002 | P3 | Deferred | Resource isolation: CPU, memory and thread ceilings chosen from measured host headroom. | Deployment and platform work, after the MVP |
| INF-003 | P3 | Deferred | Authentication and ingress for anything beyond loopback. | Deployment and platform work, after the MVP |
| INF-004 | P3 | Deferred | Security hardening: URL fetch restrictions, upload validation, worker permissions, secret redaction and… | Deployment and platform work, after the MVP |
| INF-005 | P3 | Deferred | Storage lifecycle management: retention, orphan cleanup and limits. | Deployment and platform work, after the MVP |
| INF-006 | P3 | Deferred | Operational monitoring, backup and recovery. | Deployment and platform work, after the MVP |
| INF-007 | P3 | Deferred | Production deployment. | Deployment and platform work, after the MVP |
| INF-008 | P3 | Deferred | Additional scalability: more than one worker, object storage. | Deployment and platform work, after the MVP |

## Known bugs and technical debt

| ID | Task | Priority | Status | Verification | Depends on | Acceptance criteria | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- |
| BUG-002 | An in-range timestamp can point at the wrong footage and pass validation. The Studio food candidate at 103–136 s is described as the beef stir-fry, which is on screen at 63–96 s. It was accepted and exported. | P1 | Pending | Observed on one candidate, one reviewer | EVD-017 | Either timestamps arrive in a form that cannot be misread, or such rows are labelled for review before export. No automatic shift of the value. | [TEMPORAL_LOCALISATION.md](TEMPORAL_LOCALISATION.md). EVD-017: clock strings catch the travel case. They do not catch the food case, where both forms agree and are still wrong (EVD-024). |
| BUG-001 | Rendered video starts about 33 ms after audio and is one frame short. The offset is constant and does not accumulate. | P2 | Pending | Measured | — | Video and audio start within one millisecond of each other in the container and the frame count matches the duration. | [BENCHMARKS.md](BENCHMARKS.md). Earlier status text called the offset "fixed", meaning constant. It is not repaired. |
| UIX-002 | End trim handles expose no `aria-valuemax`. | P2 | Pending | — | — | Both handles expose minimum, maximum and current value in source seconds. The workspace suite asserts it. | Found by the workspace suite, `6821bcc`. |
| UIX-003 | Arrow keys still seek while a plain button has focus. | P3 | Pending | — | — | Arrow keys leave the playhead alone while a button, summary or link has focus. The shortcuts suite asserts it. | Shortcuts suite report, `6821bcc`. |
| UIX-004 | Undoing every edit leaves the editor marked as edited. | P3 | Pending | — | — | Returning to the saved state clears the unsaved-changes prompt. The history suite asserts it. | History suite report, `6821bcc`. |
| UIX-005 | The editor preview has no volume or mute control. | P3 | Pending | — | — | A mute button and volume control on the monitor, covered by a browser suite. | Found on December 4 while diagnosing a silent preview. |
| UIX-008 | No deep links for projects and tabs. | P3 | Pending | — | — | A project and its tab reload from the URL. | [STUDIO_UI_SPRINT.md](STUDIO_UI_SPRINT.md). |
| PRV-005 | Studio cannot detect a source replaced behind the same YouTube ID and duration. | P3 | Pending | Known limitation | — | A source revision is recorded when available and a change invalidates the cache. | [ANALYSIS_CACHE.md](ANALYSIS_CACHE.md). |
| PRV-006 | The quota ledger reserves the whole source duration for every native request, including failed ones. | P3 | Pending | Known limitation | — | Reservations for failed requests are released, or the cost is shown before admission. | [REAL_WORLD_VALIDATION.md](REAL_WORLD_VALIDATION.md). |
| TST-003 | An endpoint-security script injected into Chrome stalls hydration. Only the test runner filters it. | P3 | Pending | Worked around | — | A documented workaround for normal use, or the page tolerates the injected script. | [BENCHMARKS.md](BENCHMARKS.md), `CLIPR_TEST_BLOCK_URLS`. |
| RFM-005 | Tracking sampled at 4 fps and at 2 fps has no crop-quality comparison. | P3 | Pending | Timing measured only | — | Crop stability is compared on one fixture at both rates. | [BENCHMARKS.md](BENCHMARKS.md). |
| DOC-002 | Stale descriptions in AI_PIPELINE.md, VIDEO_PROCESSING.md, PROJECT_STRUCTURE_AND_SCOPE.md, STUDIO_UI_SPRINT.md and STORY_TIMELINE.md, which predate the Director, the four caption templates and drag editing. | P3 | Pending | — | — | Each file either describes the current behaviour or carries a dated note pointing to the current document. | Listed under "Documentation responsibilities" below. |
| LFA-011 | The stage store keeps every result. Results for replaced sources, changed settings and abandoned runs are never pruned. | P3 | Pending | Known limitation | — | Old stage results and run records are removed by age or count without touching a live run, and the store's size is bounded. | 655 KB after one four-hour transcript: [LONG_FORM_ANALYSIS.md](LONG_FORM_ANALYSIS.md#foundation-built) |
| LFA-012 | Temporary folders outside the owned workspace: the render path and caption measurement still make unmarked folders, so a stopped export can leave one in its job folder. 54 unmarked `clipr-*` folders from earlier test sessions remain in the system temporary directory. | P3 | Pending | Not changed, to keep export behaviour as it is | — | Render and caption measurement use owned folders, a stopped export leaves nothing after the next sweep, and the old folders are removed once their origin is confirmed. | `engine/project.py`, `engine/__main__.py`, `engine/caption_placement.py`. [LONG_FORM_ANALYSIS.md](LONG_FORM_ANALYSIS.md#foundation-built) |
| EVL-009 | Five earlier review packs have blank sheets and overlap the current pack. | P3 | Pending | — | EVL-001 | Each pack is either rated or marked superseded in BENCHMARKS.md. | `storage/validation/review-*.zip`, `storage/stabilisation/review`. |

Limits that are facts about the provider, not tasks: Gemini does not expose which frames it sampled, a request already sent can count against quota after a cancel, and other traffic on the same account shares the limits.

## Pending experiments and validation

Each of these needs a provider request, a reviewer or both. Nothing here may be run on the strength of this list alone.

| Task | Needs | Gate |
| --- | --- | --- |
| EVD-009 | Provider requests on the food and travel fixtures | Approval |
| CAP-012 | Model downloads, references from the owner, and provider requests only if the Gemini step is chosen | Approval |
| EVL-001, EVL-002 | Two reviewers per clip | Reviewers return `ratings.csv` |
| CAP-007, EVL-008 | A fluent Mandarin listener, a listening review | Reviewer |
| PRV-002 | One approved Studio analysis and an identical repeat | Approval |
| PRV-003 | Capability probes | Provider availability and approval |
| EVL-004, EVL-007 | New rights-cleared sources and provider requests | Approval per source |

| ID | Task | Priority | Status | Verification | Depends on | Acceptance criteria | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- |
| EVD-010 | Sampling coverage experiment: change one sampling setting with the contract held fixed. | P0 | Deferred | Not run | EVD-017 | Run only if EVD-017 shows that correctly written times still miss short or late events. It does not wait for EVD-009 to succeed, because EVD-009 may need its result. Separate budget and approval. One variable changes per comparison. | Hold recorded in [TEMPORAL_LIVE_RESULTS.md](TEMPORAL_LIVE_RESULTS.md) and repeated in the V2 travel result. EVD-017 result: the late events were reported in both sources, so sampling is not shown to be the cause. |

Executed experiments and what they left open:

| Experiment | Result | Still unproven |
| --- | --- | --- |
| Four-request temporal comparison, `ea5e076` | 8 of 8 trial rows rejected locally. No payoff in any cut. | EVD-009 |
| One-request V2 travel verification, `1627123` | 2 of 3 rows source-valid. Reveal placed at 144–155 s, beyond the source. Arch not located. | EVD-009, EVD-017 |
| Dual-format travel request, EVD-017, first attempt | HTTP 503 after 43.9 s. No response, no retry. | — |
| Dual-format travel and food requests, EVD-017, second attempt | Travel: digit copying confirmed on the reveal row, clock time on the arch. Food: forms agree, late events beyond the source. No cut reached a late event. | EVD-009, EVD-024 |
| Original against revised travel prompt, `09723ab` | Both arms deferred by the quota guard. Superseded by the comparison above. | EVD-009 |
| Full against compact planning, four pairs | Same cut on three single-candidate pairs, a different cut on food. Compact used 51–64% fewer planning tokens. | PRV-001 |
| Agentic and batched visual modes | HTTP 503 on every attempt. | PRV-003 |
| Long sources of 41 and 59 minutes | Deferred by quota or HTTP 503. | EVL-007 |
| Automatic full-frame layout | Black padding judged a framing failure. Replaced by blurred fit, which still fills a third of the frame. | RFM-004 |

## Deferred features

| ID | Task | Priority | Status | Verification | Depends on | Acceptance criteria | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- |
| EVL-006 | Real-world long-form Malayalam vlog acceptance test on the held-out source https://youtu.be/r2nlcsUDopQ. | P2 | Deferred | Not run | CAP-005, EDT-002, EVD-009 | Run once, unmodified, after its dependencies are complete and after explicit approval. Until then it is not analysed, not downloaded and never used for prompt tuning. Rights are confirmed before any media is fetched. It also needs long-form support (LFA-005, LFA-007), an authorised local copy and a Malayalam transcript route. | Held out by decision on December 4, 2026. |
| UIX-009 | Timeline snapping, resizable panels, adjustable timeline height, waveforms, thumbnails and touch input. | P3 | Deferred | — | — | Scoped and approved as its own sprint. | Out of scope in the December 4 sprints. |
| UIX-010 | Batch download, export and caption defaults in Settings, and server-sent progress. | P3 | Deferred | — | — | Scoped and approved as its own sprint. | Project brief items that were not built. |
| TST-004 | A frontend unit-test runner. | P3 | Deferred | — | — | Adopted only if the browser suites stop being sufficient. | Decision in `6821bcc`: no framework. |

Outside the product by earlier decision: public multi-tenancy, billing, auto-posting, dubbing, voice cloning and generative footage.

## Deployment readiness

Nothing is production ready. Clipr runs as a single-user loopback service on Windows. The Oracle templates in `deploy/oracle` have never been applied to a host.

| ID | Task | Priority | Status | Verification | Depends on | Acceptance criteria | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- |
| INF-001 | Oracle Cloud readiness: read-only host inspection. | P3 | Deferred | Templates prepared | — | The checks in ORACLE_READINESS.md are run on the host with approval and their output recorded. Nothing on the host changes. | [ORACLE_READINESS.md](ORACLE_READINESS.md), `deploy/oracle`, `68335bb`. |
| INF-002 | Resource isolation: CPU, memory and thread ceilings chosen from measured host headroom. | P3 | Deferred | Templates prepared | INF-001, PLT-003 | Limits are set in the slice and one authorised render stays inside them without affecting other services. | `deploy/oracle/clipr.slice`. |
| INF-003 | Authentication and ingress for anything beyond loopback. | P3 | Deferred | Not implemented | INF-001 | No route is reachable without authentication from outside the host. The decision is recorded before any ingress change. | Studio is single-user on loopback. |
| INF-004 | Security hardening: URL fetch restrictions, upload validation, worker permissions, secret redaction and prompt-injection handling. | P3 | Deferred | Not audited | — | A written review against the brief's security list, with a test per control. | [PROJECT_BRIEF.md](PROJECT_BRIEF.md). |
| INF-005 | Storage lifecycle management: retention, orphan cleanup and limits. | P3 | Deferred | Not implemented | — | A retention policy is documented and a dry-run inventory lists what would be removed. Nothing is deleted automatically without review. | Old exports are kept indefinitely: [STUDIO.md](STUDIO.md). |
| INF-006 | Operational monitoring, backup and recovery. | P3 | Deferred | Procedure drafted | INF-001 | Health checks, an online SQLite backup and a restore are each exercised once on the target. | [ORACLE_READINESS.md](ORACLE_READINESS.md). |
| INF-007 | Production deployment. | P3 | Deferred | Not started | INF-001, INF-002, INF-003, INF-004, INF-005, INF-006, PLT-001 | Explicit approval, then services verified on the host with an authorised export. Existing applications and proxy configuration are untouched. | Oracle changes require explicit approval. |
| INF-008 | Additional scalability: more than one worker, object storage. | P3 | Deferred | Not started | INF-007 | Proposed only after single-worker production data exists. | — |
| INF-009 | Licence checks before bundling: YuNet weights and the FFmpeg build. | P3 | Deferred | Not checked | — | Licences are recorded for every bundled model and binary. | [VIDEO_PROCESSING.md](VIDEO_PROCESSING.md). |

## Completed milestones

Completed means the stated criteria were met at the stated level of verification. Read the Verification column before relying on any of these for a quality claim.

| ID | Task | Priority | Status | Verification | Depends on | Acceptance criteria | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- |
| LFA-010 | Install the speech library and one approved multilingual model, and transcribe a real long recording locally. | P1 | Completed | Measured on real recordings | — | The library and an approved multilingual model are installed outside Git. A real authorised recording over an hour is transcribed through `engine transcript`, with wall time, peak memory and the presence of measured word timings recorded. Accuracy stays with CAP-004. | `faster-whisper` 1.2.1 with `Systran/faster-whisper-small` on CPU INT8, weights in `storage/models` outside Git. A recording of 2 h 9 min was transcribed through `engine transcript`: recognition at 0.34 of real time on four threads, 929 MiB peak, 22,095 words with measured timings. `requirements-speech.txt`. [MULTILINGUAL_TRANSCRIPTION.md](MULTILINGUAL_TRANSCRIPTION.md) |
| LFA-001 | Whole-source timed transcript for long sources: a supplied file, owner-authorised captions, or resumable local speech recognition over an authorised local file. | P1 | Completed | Measured on a real English recording | CAP-004, LFA-010 | A source of two hours or more yields one timed transcript, built in pieces that survive an interruption, with its origin and coverage recorded. Accuracy is reported against the CAP-004 references. | `engine/transcript.py`, `tests/test_transcript.py`, `tests/transcription_benchmark.py`. A 2 h 9 min recording gives one transcript in 14 chunks, 77 duplicates removed at 13 joins and none left, origin and coverage recorded, 6.5% word error against the official transcript. It survived a cancellation and a killed process and resumed with 4 chunks reused. Shown for English only: Malayalam recognition is CAP-012 and Studio use is LFA-009. [MULTILINGUAL_TRANSCRIPTION.md](MULTILINGUAL_TRANSCRIPTION.md)#long-form-validation |
| LFA-008 | A cancelled shot index leaves its temporary folder behind. | P3 | Completed | Offline verified | — | Cancelling a running index leaves no temporary files. A test stops one and checks. | `engine/workspace.py`, `tests/test_workspace.py`. A real four-hour index stopped part-way left 524 KB, removed by the sweep the worker now runs after stopping a job. The folder from the earlier test was confirmed and removed. [LONG_FORM_ANALYSIS.md](LONG_FORM_ANALYSIS.md#foundation-built) |
| FND-001 | Offline renderer and CLI: probe, validated timelines, vertical H.264/AAC export, caption reuse. | P0 | Completed | Offline verified | — | Repeatable encode and decode test. | `b2a1b33`, `tests/test_engine.py`. |
| FND-002 | Gemini router, quota ledger, deferred queue and selection cache. | P0 | Completed | Live verified | — | Probes, reservations and cache hits recorded. | `b2a1b33`, [COST_ANALYSIS.md](COST_ANALYSIS.md). |
| FND-003 | Studio: projects, candidate review, editor, render queue and four caption templates. | P1 | Completed | Offline verified | — | Export through the API and worker, played in Chrome. | `b2a1b33`, [BENCHMARKS.md](BENCHMARKS.md) Phase 3. |
| FND-004 | Category-aware routing, the multimodal response contract and the Editing Director. | P1 | Completed | Implemented; live verified on four sources | — | Routes are explained in reports and plans are editable. | `dc5ead0`, `68335bb`. Editorial quality is tracked under EDT and EVL. |
| FND-005 | Version 3 story timelines: ordered cuts, per-segment layout, speed, captions, export and re-export. | P1 | Completed | Offline verified | — | Both two-cut orders pass decoded checks with zero provider calls. | `dc5ead0`, [STORY_TIMELINE.md](STORY_TIMELINE.md), browser export suite. |
| FND-006 | Real-world validation of four sources from URL to export, with the launcher and a review pack. | P1 | Completed | Live verified; not independently evaluated | — | Four sources analysed and exported, with defects recorded. | `e562b6f`, `ceef75f`, `30dc823`, [REAL_WORLD_VALIDATION.md](REAL_WORLD_VALIDATION.md). |
| FND-007 | Provider reliability handling: transient errors, cooldowns, and the compact planning schema as an option. | P2 | Completed | Live verified | — | Diagnostics separate provider failures from local validation. | `68335bb`, [GEMINI_RELIABILITY.md](GEMINI_RELIABILITY.md). |
| CAP-001 | Caption wording and timing are preserved across edits unless changed explicitly. | P1 | Completed | Offline verified | — | Education cues survive edits and fidelity differences are flagged. | `63e2599`, `fa7c3bd`, `tests/test_editorial_fidelity.py`, captions suite. |
| DOC-001 | Central roadmap, agent workflow and document responsibilities. | P1 | Completed | — | — | Unique IDs, valid dependencies and resolving links. | The commit that added this file. |
| EVD-001 | Observation contract v2. The provider schema requires both timestamps, kind, modality, description and timing on every row. The validator takes exact field names and canonical values, with no aliases, snapping, scaling or clamping. | P0 | Completed | Offline verified; one live response accepted | — | Contract, validator and tests are committed. The backend suite passes. The legacy control request keeps its cache identity. The full schema stays default and the contract stays opt-in. | `0b0e707`, `tests/test_temporal_evidence.py`, [OBSERVATION_CONTRACT.md](OBSERVATION_CONTRACT.md). Provider accepted the 4,739-byte schema: [OBSERVATION_TRAVEL_RESULT.md](OBSERVATION_TRAVEL_RESULT.md), `1627123`. |
| EVD-002 | Field-level rejection diagnostics: row and diagnostic IDs, affected field, redacted received value, normalisation records and counts. | P0 | Completed | Offline verified; seen on one live response | EVD-001 | Every rejected row yields at least one stable diagnostic. Reports carry `timedObservationDiagnostics`, bounded to 192 entries with aggregate counts beyond that. Tests cover each diagnostic named in the contract document. | `0b0e707`, `tests/test_temporal_evidence.py`, [OBSERVATION_CONTRACT.md](OBSERVATION_CONTRACT.md). Live row 3 produced `3:outside-source:startSeconds` and `endSeconds`. |
| EVD-003 | Bounded raw response preservation: a redacted replay envelope with request fingerprints, a response digest and structural projections of each row. No free text is kept. | P0 | Completed | Offline verified | EVD-001 | An envelope is written for every temporal request, including malformed JSON. Limits hold: 96 rows, 24 keys per row, 8 MB report. A test proves no description text survives. | `0b0e707`, `tests/test_temporal_evidence.py`, [OBSERVATION_CONTRACT.md](OBSERVATION_CONTRACT.md). |
| EVD-004 | Offline response replay with `python -m engine.observation_replay <report>`. | P0 | Completed | Offline verified; replayed one live report | EVD-002, EVD-003 | Replaying a saved report reproduces the diagnostics and normalisations with zero provider calls. `test_redacted_replay_preserves_diagnostics_and_normalisation` passes. | 68 of 68 backend tests at `0b0e707`. Replay of the live report matched 2 kept, 1 rejected and 0 normalisations. |
| EVD-005 | Schema and parser compatibility. v2 changes the cache fingerprints. v1 and legacy reports still load for inspection and explicit reuse. | P0 | Completed | Offline verified; one live response accepted | EVD-001 | Cache tests show a v2 request never replays a v1 result and a legacy control request still hits. Provider acceptance of the v2 schema is measured under EVD-008. | `0b0e707`, `tests/test_temporal_evidence.py`, [OBSERVATION_CONTRACT.md](OBSERVATION_CONTRACT.md). Cache identity from `6f5b1f2`. The exact live repeat hit the cache with zero calls. |
| EVD-006 | Timestamp grounding. Observations use absolute source seconds inside the verified duration or the inspected segment. Out-of-range rows are rejected. Uncertain timing cannot corroborate a claim. | P0 | Completed | Offline verified; one live rejection | EVD-001 | Tests cover outside-source, outside-segment, non-finite, reversed and duplicate rows. A replay of the travel shape (140–155.897 s on a 115.897 s source) yields `outside-source`. | `0b0e707`, `tests/test_temporal_evidence.py`, [OBSERVATION_CONTRACT.md](OBSERVATION_CONTRACT.md). Live: a reveal at 144–155 s on a 115.897 s source was rejected, not clamped. |
| EVD-007 | Unsupported editorial claim detection. A cut that asserts a reveal, completion or result without qualifying evidence inside its interval is scoped down and loses score priority. | P0 | Completed | Offline verified; one live case | EVD-006 | The food trial wording ("entire step-by-step cooking process") is caught in a fixture. Titles, hooks, summaries, rationale and segment claims are scoped together. The English-only limit stays documented. | `0b0e707`, `tests/test_temporal_evidence.py`, [OBSERVATION_CONTRACT.md](OBSERVATION_CONTRACT.md). Live: the 0–60 s cut that promised the rock formation was scoped to a source excerpt and lost its 89.8 score priority. English wording only. |
| EVD-008 | Targeted live observation-contract verification: one request on the travel source, following the protocol in `docs/OBSERVATION_CONTRACT.md`. | P0 | Completed | Live verified, one request | EVD-001, EVD-002, EVD-003, EVD-004, EVD-005, EVD-006 | Met on December 4 after approval: at least one source-valid independent row, field-level diagnostics for the rejected row and a matching offline replay. One response does not establish general compatibility. | [OBSERVATION_TRAVEL_RESULT.md](OBSERVATION_TRAVEL_RESULT.md), `1627123`: 3 rows returned, 2 valid, 5,637 input and 791 output tokens, 115.897 YouTube seconds, no retry. |
| EVD-011 | Payoff review: Studio flags unsupported payoff claims from reviewed intervals. | P0 | Completed | Offline verified | — | Travel and education fixtures are flagged and repaired with zero provider calls. | `63e2599`, `fa7c3bd`, [EDITORIAL_QUALITY.md](EDITORIAL_QUALITY.md). |
| EVD-012 | Evidence trace separation: raw candidates, observations, validation, planning pool and selected intervals. | P0 | Completed | Offline verified | — | Diagnostic fields are present in reports and tested. | `09723ab`, `c762385`. |
| EVD-013 | Temporal evidence contract v1 (opt-in) and observation-aware saved-evidence planning. | P0 | Completed | Offline verified | — | A mocked late observation survives candidate rejection and reaches both planners. | `c762385`, `tests/test_temporal_evidence.py`, [TEMPORAL_EVIDENCE.md](TEMPORAL_EVIDENCE.md). |
| EVD-014 | Controlled four-request temporal comparison. An executed experiment with a negative result. The capability stays under EVD-009. | P0 | Completed | Live executed | EVD-013 | Four requests with matched arms, usage and cuts recorded. | `ea5e076`, [TEMPORAL_LIVE_RESULTS.md](TEMPORAL_LIVE_RESULTS.md). |
| EVD-015 | Out-of-source timestamps: offline investigation of why the provider placed the travel reveal beyond the end of the source. | P0 | Completed | Offline verified, cause unconfirmed | EVD-008 | Met: a written analysis tests duration mismatch, offset, scale, segment offsets, parsing and units against the accepted rows and decoded footage and states which are ruled out. No provider request. The live probe is proposed separately as EVD-017. | [TEMPORAL_LOCALISATION.md](TEMPORAL_LOCALISATION.md). Leading explanation: clock digits written as a number. 83 of 83 tests. |
| EVD-016 | Accuracy of accepted observations against decoded source frames. | P0 | Completed | Offline verified, one reviewer | EVD-008 | Met: each accepted row in the saved live reports is recorded against frames decoded every second. Shares are reported with denominators. | [TEMPORAL_LOCALISATION.md](TEMPORAL_LOCALISATION.md): 2 timed rows, 1 corroborated and 1 partly, neither with both boundaries inside 4 s. 11 candidates: 5 corroborated, 4 partly, 2 contradicted. Too few for a rate. |
| EVD-017 | Timestamp-format experiment. Ask for each time as a clock string beside the numeric field and compare the two within one response. | P0 | Completed | Live executed, two requests, one reviewer | EVD-015 | Met: one request on travel and one on food, one attempt each, no retry. The report states for every field whether the numeric value is the digit form of its own clock value, with usage before and after. | [TEMPORAL_LOCALISATION.md](TEMPORAL_LOCALISATION.md#second-attempt--result): travel reveal written as 143.6 beside clock 1:43, and the clock reading 103–115 s lies on the arch. Food: 16 of 16 fields agree, yet two rows and one candidate run to 4:05 on a 2:58 source, so that fault is not the written form (EVD-024). 13,879 input tokens and 293.866 YouTube seconds. First attempt on December 4 failed with HTTP 503. |
| EVD-018 | Local shot index: hard cuts and gradual changes measured with FFmpeg, with exact source times, saved in its own cache by file revision and settings. | P1 | Completed | Offline verified on four fixtures, one reviewer | — | Met: built and cached with zero provider requests. A boundary lies within 0.5 s of each reference event start on travel and food. Limits on dissolves, dark footage, overlays and motion are documented. Analysis, planning and rendering are unchanged because nothing uses the index yet. | [SHOT_INDEX.md](SHOT_INDEX.md): 67 of 72 known boundaries found, 14 of 81 reported are false, all 27 high-grade cuts true. `tests/test_shot_index.py`, 99 of 99 tests. |
| EVD-022 | Coverage map: join the local shot index with the saved evidence of one analysis, classify every shot by the evidence reported for it and rank uncovered intervals as targets for later checks. A target is never a finding. | P1 | Completed | Offline verified on nine saved reports, one reviewer | EVD-018 | Met: the map lists every shot with the observations that overlap it, their modality, timing and origin, and candidate and selected inclusion. Uncovered shots are listed with their times. Incompatible inputs are refused. Built with zero provider requests and not used to choose cuts. | [EVIDENCE_COVERAGE.md](EVIDENCE_COVERAGE.md): candidates overlap the three reference events by 0.0 s. At the default budget every event start is inside a target. At smaller budgets the arch and the finished dish drop out. `tests/test_evidence_coverage.py`, 114 of 114 tests. |
| EVL-010 | Editorial quality baseline and blind review pack for 11 exports. | P1 | Completed | Prepared; ratings are EVL-001 | — | Inventory, criteria and an anonymous pack exist. | `11d0b75`, [EDITORIAL_EVALUATION.md](EDITORIAL_EVALUATION.md). |
| PRV-007 | Source routing by verified YouTube title, independent of the project name. | P2 | Completed | Offline verified | — | Renamed projects take the same route in tests. | `6f5b1f2`, `tests/test_analysis_cache.py`, [ANALYSIS_CACHE.md](ANALYSIS_CACHE.md). |
| PRV-008 | Request-fingerprint cache with separate evidence and planning identities. | P2 | Completed | Offline verified | — | Schema, prompt, model and sampling changes miss. Identical requests hit. | `6f5b1f2`. The live Studio check is PRV-002. |
| TST-001 | Persistent browser regression suite: 129 tests in seven suites on an isolated Studio. | P2 | Completed | Offline verified | — | Two consecutive full passes with zero provider usage. | `6821bcc`, [STUDIO.md](STUDIO.md#browser-regression-suite). |
| UIX-011 | Studio redesign for professional local editing. | P2 | Completed | Offline verified | — | Ten-view audit, build and tests. | `cb840ae`, [STUDIO_UI_SPRINT.md](STUDIO_UI_SPRINT.md). |
| UIX-012 | Light, Dark and System appearance. | P2 | Completed | Offline verified | — | axe clean. Light and Dark exports decode identically. | `f524d6c`, `0f61554`. |
| UIX-013 | Interactive timeline: drag reorder, trim handles, scrubbing, zoom, undo and redo, shortcuts and panels. | P2 | Completed | Offline verified | — | Covered by the browser suites. | `dd01a3a`. |
| UIX-014 | Six editor defects found by the regression suite. | P2 | Completed | Sandbox verified; live restart is UIX-001 | — | Each has a passing test. | `9cec6d0`. |
| UIX-001 | Restart the live Studio so it serves the six editor fixes. | P2 | Completed | Live bundle verified, not clicked through | — | Met on December 5 with approval: nothing was queued or running, `start.cmd --no-open` rebuilt the interface, the API, web interface and worker answered, and all 6 projects, 7 clips and 22 jobs were intact. The served bundle contains the text of two of the six fixes. The regression driver refuses the live ports by design, so no fix was exercised by hand in the live editor. | Build at 10:04 IST on December 5, after `9cec6d0`. |

Commit history in order: `b2a1b33` Studio and pipeline · `dc5ead0` routing and stories · `68335bb` stabilisation · `e562b6f`, `ceef75f` real-world validation · `63e2599`, `fa7c3bd` payoff and caption fidelity · `09723ab` evidence instrumentation · `cb840ae` Studio redesign · `f524d6c`, `0f61554` appearance · `30dc823` layout and source-end fixes · `dd01a3a` interactive editing · `9cec6d0` editor fixes · `6821bcc` browser suite · `11d0b75` editorial baseline · `6f5b1f2` routing and cache · `c762385` temporal evidence · `ea5e076` live temporal results · `0b0e707` observation contract v2 · `1627123` V2 travel verification.

## Documentation responsibilities

| Document | Holds |
| --- | --- |
| ROADMAP.md | Tasks, priorities, dependencies, acceptance criteria and status. The only backlog. |
| [PROJECT_STATUS.md](PROJECT_STATUS.md) | The current state in brief: checkpoint, active sprint and major blockers. |
| [WORK_LOG.md](WORK_LOG.md) | Dated history and handoffs. Entries are never rewritten. |
| [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) | Architecture-level delivery strategy by milestone. |
| [PHASE_4_PLAN.md](PHASE_4_PLAN.md) | Design and delivery order for multimodal editing. |
| [BENCHMARKS.md](BENCHMARKS.md) | Measurements and validation evidence. |
| [LONG_FORM_ANALYSIS.md](LONG_FORM_ANALYSIS.md) | Limits on long sources, the progressive design, the cost model and offline feasibility. |
| [MULTILINGUAL_TRANSCRIPTION.md](MULTILINGUAL_TRANSCRIPTION.md) | The local speech model, its installation, the speech fixtures, measured accuracy by language, the Malayalam investigation and the proposed recogniser comparison. |
| [MVP_RELEASE_PLAN.md](MVP_RELEASE_PLAN.md) | MVP scope, non-goals, release gates and validation set. Tasks and their milestones stay here in the roadmap. |
| [README.md](../README.md) | Introduction, setup and navigation. |

Topic references: [STUDIO.md](STUDIO.md), [ANALYSIS_CACHE.md](ANALYSIS_CACHE.md), [TEMPORAL_EVIDENCE.md](TEMPORAL_EVIDENCE.md), [TEMPORAL_LIVE_RESULTS.md](TEMPORAL_LIVE_RESULTS.md), [OBSERVATION_CONTRACT.md](OBSERVATION_CONTRACT.md), [OBSERVATION_TRAVEL_RESULT.md](OBSERVATION_TRAVEL_RESULT.md), [TEMPORAL_LOCALISATION.md](TEMPORAL_LOCALISATION.md), [SHOT_INDEX.md](SHOT_INDEX.md), [EDITORIAL_EVALUATION.md](EDITORIAL_EVALUATION.md), [EDITORIAL_QUALITY.md](EDITORIAL_QUALITY.md), [GEMINI_RELIABILITY.md](GEMINI_RELIABILITY.md), [REAL_WORLD_VALIDATION.md](REAL_WORLD_VALIDATION.md), [ORACLE_READINESS.md](ORACLE_READINESS.md), [CAPTION_PIPELINE.md](CAPTION_PIPELINE.md), [YOUTUBE_ANALYSIS.md](YOUTUBE_ANALYSIS.md), [STORY_TIMELINE.md](STORY_TIMELINE.md).

Older sections of BENCHMARKS.md and WORK_LOG.md describe gaming and food as pending, routes that depend on the project name, and trimming by numeric fields only. They are history and were true when written. Where they disagree with this file, this file is current. Five reference documents still describe superseded behaviour and are tracked as DOC-002.

## Open questions

- Whether the provider writes clock digits as numbers, which would explain the travel reveal rows at 140 to 156 s on a 115.897 s source. EVD-017 can settle it. The food row at 196–230 s is not explained by it.
- Whether the missed payoffs come from sparse sampling, recognition or reporting. Frame positions are not exposed.
- Which contents the earlier blank review packs still need (EVL-009).
