# Clipr MVP release plan

December 5, 2026. Planning only. Nothing in this document has been built or measured unless it says so. [The roadmap](ROADMAP.md) stays the task tracker, and its [MVP classification](ROADMAP.md#mvp-classification) assigns every open task to a milestone below.

## Product scope

The first release serves two kinds of source, in this order:

1. **Podcasts and conversational videos.** One or more people talking: solo shows, interviews, panels.
2. **Lifestyle and family vlogs.** People moving through a day or an outing, with a handheld or moving camera.

The long-term goal is unchanged: a general-purpose AI video editor for many genres. Travel, food, gaming and education work already done is kept. It is not extended until the MVP ships.

## Supported use cases

| Use case | Podcast MVP (M0) | Vlog MVP (M1) |
| --- | --- | --- |
| Analyse a YouTube source or authorised local media | Yes | Yes |
| Find interesting moments without a human-supplied interval | From the transcript | From picture, sound and speech |
| Continuous highlight that stands on its own | Yes | Yes |
| Multi-cut story | Question, answer and payoff with tangents removed | Setup, progression and payoff |
| Framing | One person, two people, panels, following the active speaker | People in motion, moving camera |
| Captions | English, Malayalam and mixed speech | Same |
| Cut boundaries | On sentence and silence boundaries | Same |
| Audio | Normalised loudness, clean joins | Same |
| Editing | Every recommendation and timeline can be changed in Studio | Same |
| Export | 1080 × 1920 H.264/AAC | Same |
| Cost | Inside the existing free-tier limits, on a local CPU | Same |

## Explicit non-goals for the MVP

- Gaming HUD protection, burnt-in title recognition and game-action detection (RFM-003, CAP-010, EVL-005).
- Educational diagram and slide handling beyond what CAP-002 already does (CAP-009 stays open, not blocking).
- Food-specific tracking and the food review tasks (EVL-002, CAP-007).
- Hindi and Mandarin captions. Hindi stays in CAP-004 and CAP-005 as written, and is not a release gate.
- Hosted deployment, authentication, multi-worker scaling and Oracle work (INF-001 to INF-008).
- macOS and Ubuntu support (PLT-001).
- New AI models and paid services. The zero-cost default stands.

## What exists today

Measured and committed, from the roadmap and its evidence:

- URL and local-file analysis, candidate review, the editor, story timelines, four caption templates, loudness normalisation as an option and vertical export work end to end on four non-podcast sources.
- Single-face tracking and stable two-face splits use YuNet picture detections. Nothing chooses the active speaker (RFM-002).
- Captions come from a supplied subtitle file or a configured local speech model. English recognition is measured against independent references: 6.5% word error on a two-hour recording and 38.6% on a four-person meeting with overlap (CAP-004, in progress). Malayalam recognition fails with the installed model, at 99% error (CAP-012). Mixed speech is unmeasured. A Malayalam request once returned English editorial copy (CAP-005). [MULTILINGUAL_TRANSCRIPTION.md](MULTILINGUAL_TRANSCRIPTION.md)
- A whole-source transcript stage and a persistent stage store exist behind an opt-in interface. A real English recording of 2 h 9 min yields one timed transcript in resumable chunks (LFA-001 and LFA-010 completed, LFA-003 in progress). A highlight stage reads that transcript in overlapping windows and takes every clip time from its sentences (EDT-007 and LFA-002, in progress). It is verified offline only: no model has chosen a highlight, and Studio does not use it. [TRANSCRIPT_HIGHLIGHTS.md](TRANSCRIPT_HIGHLIGHTS.md) [Foundation](LONG_FORM_ANALYSIS.md#foundation-built)
- Recommendations fall short and repeat: one or two candidates returned of five requested (EDT-006).
- Provider timestamps are unreliable for late visual events (EVD-009, EVD-024, BUG-002). Clipr has not yet located a late payoff unaided.
- Human editorial ratings are blank (EVL-001).
- No podcast or vlog source has been run through the current pipeline with measurements. Earlier Phase 2 trials used interview, podcast, Malayalam and mixed-language segments. Their rights and usefulness as fixtures need checking before reuse.

## Release blockers

### M0 · Podcast MVP: 28 tasks

| Area | Tasks |
| --- | --- |
| Recommendations | EDT-006 diversity and deduplication · EDT-007 transcript-grounded highlights · EDT-008 transcript-grounded multi-cut stories |
| Framing | RFM-002 multi-person tracking and active-speaker selection |
| Captions | CAP-004 recognition and alignment benchmark · CAP-003 accuracy and cue segmentation · CAP-005 Malayalam, English and mixed speech end to end · CAP-006 YouTube caption retrieval · CAP-008 no captions without a model · CAP-002 placement (in progress) · CAP-011 face-aware placement and split layouts · INF-009 YuNet and FFmpeg licence check |
| Dialogue and audio | AUD-002 sentence and silence boundaries · AUD-003 join quality |
| Long sources and quota | LFA-001 whole-source transcript · LFA-002 chunked discovery and ranking · LFA-003 resumable stages and budgets · LFA-004 reservation accuracy · LFA-005 raise the 60-minute limits · LFA-006 selective verification · LFA-009 stages in the Studio worker · LFA-010 local speech recognition is not installed · EVL-007 sources of 30 to 60 minutes · PRV-006 ledger reserves the whole duration per request · PRV-002 live cache verification |
| Validation | EVL-011 podcast validation set · EVL-012 end-to-end podcast validation · EVL-013 readiness review |

### M1 · Lifestyle vlog MVP: 15 tasks

| Area | Tasks |
| --- | --- |
| Temporal grounding | EVD-009 autonomous payoff discovery · EVD-019 clock-digit label · EVD-024 timeline overrun · BUG-002 wrong footage inside the source · EVD-020 bounded windows · EVD-021 frame checks on uncovered intervals |
| Storytelling | EDT-003 timed roles · EDT-001 narrative understanding · EDT-005 duration and pacing · EDT-002 autonomous multi-segment editing · AUD-001 sound events |
| Long vlogs | LFA-007 per-shot signals, labelled-frame survey and coverage-driven verification |
| Validation | EVL-014 vlog validation set · EVL-015 end-to-end vlog validation · EVL-006 held-out Malayalam vlog, run last |

M1 also needs everything in M0 that is shared: framing, captions, dialogue boundaries, audio and quota.

## Ordered implementation milestones

The order follows the requested sequence, moved where a dependency requires it. The validation set comes first because every gate needs reference data, and the caption benchmark comes before caption fixes because nothing is measured yet.

| Step | Work | Tasks | Why here |
| --- | --- | --- | --- |
| 1 | Recommendation diversity and deduplication. Choose the podcast fixtures and confirm rights. Whole-source transcript and the stage store. | EDT-006, EVL-011, LFA-001, LFA-003 | No dependency. The shortfall affects every later measurement. |
| 2 | Transcript-grounded podcast highlights | CAP-006, EDT-007 | Needs a transcript source. Timestamps come from the transcript, which avoids the provider timestamp faults. |
| 3 | Dialogue boundaries, audio joins, then multi-cut podcast stories | AUD-002, AUD-003, EDT-008 | Stories need clean boundaries at every join. |
| 4 | Person-aware and active-speaker reframing | RFM-002 | Independent of 2 and 3. Needs the annotated handoffs from EVL-011. |
| 5 | Caption benchmark, then accuracy, languages and placement | CAP-004, CAP-003, CAP-005, CAP-008, INF-009, CAP-011, CAP-002 | The benchmark sets the baseline the gates are checked against. |
| 6 | Long sources and quota | LFA-004, LFA-002, LFA-005, LFA-006, EVL-007, PRV-006, PRV-002 | LFA-001 and LFA-003 started at step 1 and are built and in progress, because sources over 60 minutes are refused today and real podcasts and vlogs exceed that. PRV-002 and the LFA-004 measurement need approval. [Design](LONG_FORM_ANALYSIS.md) |
| 7 | End-to-end podcast validation | EVL-012 | Needs 1 to 6 and an independent reviewer. |
| 8 | Podcast MVP readiness review | EVL-013 | Decides from the measured gates. |
| 9 | Vlog evidence and storytelling | EVD-019, EVD-024, BUG-002, EVD-020, EVD-021, EVD-009, AUD-001, EDT-003, EDT-001, EDT-005, EDT-002, EVL-014 | Live provider work. Each experiment needs approval. |
| 10 | End-to-end vlog validation, then the held-out source | EVL-015, EVL-006 | EVL-006 runs once, unmodified, after approval. |

## Acceptance criteria

These are proposed targets. None has been measured on a podcast or a vlog, so the first measurement may show that a target is wrong. A changed target is recorded in the roadmap with its reason.

Two kinds of evidence are kept apart. **Measured** gates come from local tools against annotated references. **Human** gates come from a reviewer who did not build the clip and does not see AI scores. AI-generated scores are recorded for comparison and never count towards a gate.

| Gate | Measured | Human |
| --- | --- | --- |
| Highlight relevance | — | At least 70% of the top five recommendations per source rated 4 or 5 of 5 for "worth posting" |
| Hook quality | The clip starts at a sentence start with no more than 0.5 s of silence or filler before speech | At least 60% of clips rated 4 or 5 of 5 for the first three seconds |
| Standalone comprehensibility | — | At least 80% of clips understood without the source, answered yes or no |
| Narrative completeness | Every clip ends within 0.3 s after a sentence end. No cut inside a word | At least 80% of clips judged to end on a finished thought. For stories, setup and payoff both present |
| Timestamp accuracy | At least 90% of cut points within 0.25 s of an annotated sentence boundary. No clip whose footage contradicts its description | — |
| Caption accuracy and synchronisation | Word error rate at most 10% English, 20% Malayalam and 20% mixed speech. Median cue start offset at most 150 ms and 95% within 400 ms. At most two lines per cue | A fluent reader accepts the Malayalam and mixed captions |
| Speaker framing | The active speaker's face is fully in frame in at least 95% of sampled speaking frames. Framing follows a handoff within 1.0 s. No caption on a face | No framing change rated distracting in more than 10% of clips |
| Audio quality | Integrated loudness −16 LUFS within 1 LU. True peak at most −1.5 dBTP. No clipped samples at joins. Audio and video start within 45 ms | No join rated audible as a fault in more than 10% of stories |
| Recommendation diversity | At least four of five requested recommendations on sources of 20 minutes or more. No pair overlaps by more than 20% of source time | No two recommendations judged to be the same topic |
| Export reliability | Every validation export completes at 1080 × 1920 H.264/AAC with duration within one frame of its timeline. At least 30 exports, none failed | — |
| Processing time | Local stages for a 60-minute source finish within 10 minutes on the development laptop. Export takes at most twice the clip duration. Provider latency is reported separately | — |
| Provider quota | At most two requests per source analysis. YouTube seconds reserved at most once the source duration. An identical repeat makes no request | — |

The caption error targets now have an English baseline from CAP-004 and none that is usable for Malayalam or mixed speech. The targets are confirmed or changed once CAP-012 has chosen a Malayalam recogniser. [MULTILINGUAL_TRANSCRIPTION.md](MULTILINGUAL_TRANSCRIPTION.md)

## Validation strategy

A small set, each source rights-cleared before any media is fetched, with a transcript reference and annotated sentence boundaries. Podcast sources also carry annotated speaker turns.

| ID | Source type | Covers |
| --- | --- | --- |
| P1 | Single-speaker English podcast, 20 to 30 minutes | Solo framing, English captions |
| P2 | Two-person English interview | Handoffs, split and active-speaker framing |
| P3 | Conversation with three or more people | Multi-person framing, overlapping speech |
| P4 | Malayalam podcast | Malayalam recognition and shaping |
| P5 | Mixed Malayalam and English conversation | Code switching |
| P6 | Long-form podcast, 45 to 60 minutes | Quota, processing time, diversity |
| V1 | Family vlog | People, setup and payoff |
| V2 | Lifestyle vlog with a moving camera | Moving-subject framing |
| V3 | Long-form vlog, 30 minutes or more | Long-source evidence |
| Held out | The Malayalam vlog named in EVL-006 | Final acceptance only |

Rules:

- The sources are not chosen yet. Stand-in speech fixtures exist for English and for read Malayalam and Hindi (`examples/transcription-fixtures.json`), and they are not podcasts. Choosing them and confirming rights is EVL-011 and EVL-014.
- Annotations are evaluation data. No production code reads them.
- Tuning uses P1 to P6 and V1 to V3. The held-out vlog is not analysed, downloaded or used for tuning until its dependencies are complete and its run is approved. It is run once, unmodified.
- Every live provider request beyond normal Studio use needs approval first, with its estimated tokens and YouTube seconds.
- Human review uses blind packs, as the existing review pack does.

## Known risks

| Risk | Effect | Handling |
| --- | --- | --- |
| No independent reviewer is available. EVL-001 has been blocked on this. | Human gates cannot be met, so readiness cannot be declared | Name a reviewer before step 7. Measured gates still proceed |
| Rights-cleared Malayalam and mixed-language podcasts are hard to find | P4 and P5 are missing | The owner may supply or record sources |
| Local speech recognition for Malayalam fails with the approved model: 99% word error, measured | Caption and transcript gates fail for Malayalam podcasts | CAP-012: compare a Malayalam fine-tune and other recognisers on identical audio, after approval. Supplied or YouTube captions are the fallback |
| Active-speaker selection without a new model may be weak | Framing gate fails | Try mouth motion with the audio envelope first. A new model needs a recorded decision |
| Provider timestamps are still wrong for late visual events | M1 storytelling cannot be trusted | M0 avoids it by grounding in the transcript. M1 keeps the open evidence tasks as blockers |
| A 60-minute source reserves 3,600 of 23,040 daily YouTube seconds per request | Few analyses per day | PRV-006 and PRV-002 are M0 blockers |
| Real sources exceed the 60-minute limit. The held-out vlog is 3 h 10 min | They cannot be analysed at all | LFA-001 to LFA-007. Whole-video analysis cannot scale past about an hour, so the route is transcript-first with selective checks |
| Third-party videos have no authorised caption route | No transcript, so no transcript-first analysis | LFA-001: local recognition on an authorised file, measured by CAP-004. The route is built and works for English. Malayalam waits for CAP-012 |
| A transcript has no timings or poor timings | Cut points drift | Forced alignment through CAP-004, checked by the timestamp gate |
| Open defects carried into the MVP: BUG-001 (33 ms offset), UIX-002 to UIX-008 | Polish, not function | Classified M2 and listed, not hidden |

## Post-MVP expansion

- **M2 · Shared improvements, 30 tasks.** Human-validated scoring, subject-aware reframing for objects, the draft monitor, editor polish and accessibility, performance and worker limits, remaining regression coverage, and the archived human review.
- **M3 · Genre expansion and infrastructure, 17 tasks.** Gaming, education, food and Mandarin work, broader genre validation, advanced provider modes, other operating systems and deployment.

Order after the MVP is decided then, from measured results and user need.

## Status

MVP readiness is not declared. No release gate has been measured.

December 10 (sprint 15): captions rebuilt as two-line screens and vlog framing without black bars are live verified on two Malayalam samples (CAP-016, RFM-008). The live Gemini hybrid run is still unmeasured: its capability check got a provider 503 (PRV-012). The UI release backlog is UIX-016 to UIX-024. [SPRINT_15.md](SPRINT_15.md)
