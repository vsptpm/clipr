# Clipr project status

Updated December 8, 2026.

## Current checkpoint

- **Analysis remains provider-blocked, December 8 (PRV-003).** Download completed; six user analysis attempts returned 503. Approved minimal text controls on 3.1 Flash Lite also returned 503 via both Interactions and generateContent; the latter reports high demand. Separately approved 2.5 Flash Lite control returned 404. This is not specific to the video; no working replacement is verified. Diagnostic generation ledger 6→9, tokens unreported, YouTube reservations unchanged at 5,748 s. No defaults, source media or running services changed. PRV-009 now preserves redacted error metadata from both SDK shapes; 310 backend tests pass. Further configured-model controls await separate approval. [Evidence](GEMINI_RELIABILITY.md#mac-analysis-failure-investigation--december-8-2026).

- **Model catalogue repaired, December 7 (PLT-009).** Fresh Mac model discovery had not been run. Metadata-only API listing populated 28 available IDs; the existing video route now resolves to Gemini Flash Lite. No prompt/media/generation request, no restart and no failed-job retry. Generation ledger remains 0 calls / 0 reserved video seconds. The user may retry one normal Studio analysis; generation remains unverified here. One user-initiated, rights-confirmed YouTube download is observed completed with its file attached.

- **Mac configuration restored, December 7.** Owner-approved idle restart removed the temporary blank process-level Gemini overrides, so Studio now reads the existing `.env` key and free-tier confirmation. Credentials were neither printed nor changed. API/frontend/worker, database integrity, foreign keys and preserved table hashes pass; provider usage stays 0/0. This is local configuration verification, not a Gemini capability test.

- **YouTube downloader, December 7 (SRC-001).** Implemented rights-confirmed source downloads in Source assets and `engine download`, with resolution/size/duration/free-space limits, cancellation/retry, probing before attachment and preservation of existing uploads. Downloading does not start AI analysis or grant external-processing consent. 309 backend tests, 145 browser checks across the full run plus corrected downloader-suite rerun, TypeScript and production build pass. No live YouTube media acquired; one specific cleared source is still needed for live verification. The owner-approved Mac restart activated the feature; services, SQLite, original table hashes and live rights-denial checks pass, with no video queued. [Usage and limitations](STUDIO.md#download-an-authorised-youtube-source-src-001)

- **Sprint 8, December 7 — native Mac migration.** Fresh Mac Studio served frontend 3011 / API 8010, active worker, intact SQLite, local transcript cancellation/retry, editing, preview and captioned export. 300 backend tests, all 142 browser checks, TypeScript and the production build pass on ARM64. `start.sh` and an exact Mac Python package snapshot are available. English four-hour policy and provider safeguards pass; local ledger remains zero calls/seconds. Software encoding remains default after three-run VideoToolbox comparison. Approved Windows models/fixtures are absent, so recognition/face and matched-host performance remain pending. A five-minute mixed workload cannot establish thermal throttling. PLT-001/002/003 remain in progress; Ubuntu and hard OS limits are unverified. Homebrew unexpectedly bundled unused OCR model data; it was removed and PLT-005 tracks a smaller distribution. Python was restored as explicit 3.13.18 after auto-removal during cleanup; the owner-authorised Mac-only restart onto that interpreter passed with identical saved table hashes and an idle queue. Windows Studio was untouched. [Setup and transfer inventory](MACOS_SETUP.md) · [Measurements and limitations](M4_BENCHMARKS.md)

- **Personal alpha, December 7.** Windows Studio was restarted on accepted build `bc8bb74` while idle. The API, frontend, worker, database integrity, local transcript download and external-processing permission checks passed on the running build. English transcript projects and local media retain the 240-minute limit. Native video and other Studio languages retain the 60-minute limit. Recognition defaults were preserved. The measured 18.6 minutes per source hour leaves the ten-minute target open. The Mercatus recording stays local and Gemini usage was zero. [Live verification](PERSONAL_ALPHA.md#approved-studio-restart) · [Podcast guide](PODCAST_STUDIO.md)

- **Sprint 7, December 7.** The 82-minute English podcast completed whole-source recognition and an isolated Studio replay. Court and four-hour fixtures passed local ingest, transcript replay and late export. 294 backend tests, 141 browser checks, TypeScript and the isolated production build passed at that checkpoint. The later personal alpha approval enabled the English route on Windows. [Results and owner guide](SPRINT_7.md)

- **Sprint 6, December 7.** Studio restarted while idle and passed health and database checks. CAP-014 and AUD-005 verified on real exports. Nine text-only role requests yielded three 90-second stories and one continuous cut for review, and zero passes at 60 seconds. 293 Windows backend tests and 139 browser checks passed with TypeScript and the isolated production build. Blind listening and speaker annotation packs are ready. [Sprint 6 results](SPRINT_6.md)

- **Malayalam research.** Sherpa INT8 is the preferred experimental Malayalam recogniser. The offline hybrid recovered 56 of 69 exact Latin-script words in the constructed mixed clips and was slower and less accurate than Sherpa on monolingual Malayalam. CTC token emission points and inferred word ends remain separate. The acquired Mercatus source is verified and has ten unlabelled excerpts. [Malayalam research](MALAYALAM_HYBRID_RESEARCH.md) · [Speaker handoff](SPEAKER_FRAMING_EVALUATION.md#acquisition-handoff)
- **Sherpa and frozen validation.** Sherpa improved read-speech WER and speed on the matched Malayalam pilot and missed all Latin-script reference words on synthetic mixed sequences. It remains unadopted. The frozen visual enhancement regressed at two windows and stays opt-in. No annotated two-speaker video was available to score. [Sherpa results](SHERPA_MALAYALAM_PILOT.md) · [Visual holdback](VISUAL_PRIORITY_HOLDBACK.md)
- **Open-source follow-up.** Opt-in speaker framing passed the invalid-region control. Two-speaker accuracy is pending. Visual prioritisation recovered all annotated report-event pairs at four and six windows on the saved fixtures, with a preparation/payoff tradeoff at two. The Malayalam model and dependency plan is ready for approval and independent references. [Prototype results](OPEN_SOURCE_PROTOTYPES.md) · [Malayalam requirements](MALAYALAM_ALIGNMENT_FEASIBILITY.md)
- **Open-source research.** Eleven upstream implementations audited, with deeper checks of OpenShorts, Chopify and WhisperX. The Windows probes found unsafe votes when a second face track is invalid and showed that whole-source motion maxima missed both reviewed late visual windows. No adoption decision or production change. [Research and five proposed improvements](OPEN_SOURCE_RESEARCH.md)
- **Product focus:** the first release targets podcasts and conversational videos, then lifestyle and family vlogs. 32 open tasks block the podcast MVP (M0) and 15 more block the vlog MVP (M1). 49 are deferred until after it. Sources over 60 minutes are refused today and are now a release requirement ([long-form design](LONG_FORM_ANALYSIS.md)). No release gate has been measured. [Release plan](MVP_RELEASE_PLAN.md) · [Classification](ROADMAP.md#mvp-classification)
- **Latest change:** sprint 5, December 6. Failed analysis stages can be retried on an explicit request (LFA-013). Exports from the end of a two-hour file verified by engine command, limits pinned and unchanged (LFA-005). Narrative assembly prototyped offline on developer-annotated moments (EDT-012). The Mercatus two-speaker recording acquired, ten excerpts chosen, unannotated (RFM-002). No provider request. 286 backend tests and 138 browser checks pass at `0493720`, and 287 backend tests after merging the other session's push (`7bef4b8`). [Sprint 5](#sprint-5-december-6)
- **Baseline:** `f7fbbfe` on `main` plus the evidence coverage map. 114 backend tests pass. The browser suite last passed 129 checks at `6821bcc`.
- **Active sprint:** CAP-002 is built, measured and still in progress: its criterion holds in full frame and blurred fit and fails in a centre crop. The transcript highlight stage has had its first live run and is reachable from Studio in the sandbox. The CAP-012 optimisation sprint is finished. The first live podcast experiment ran on December 6. Next is an independent review of its blind page. The timestamp-format experiment (EVD-017) and the Studio restart (UIX-001) were completed on December 5. [Roadmap](ROADMAP.md#active-sprint)
- **Major blockers:** No independent editorial evidence: no podcast set with reviewer labels (EVL-011) and blank human ratings (EVL-001). The model ignores the clip length limit on the transcript route (EDT-010). No adopted Malayalam recogniser: the candidate lacks usable word times and unseen-speech evidence (CAP-012). Clipr has not yet located a late payoff unaided (EVD-009). Further live Gemini experiments need explicit approval.
- **Open work:** 96 tasks of 137, 2 of them P0. Sprint 5 added EDT-012, AUD-005 and CAP-014 and moved LFA-013 and LFA-005 to in progress. The roadmap is the only backlog. [Tasks, priorities and acceptance criteria](ROADMAP.md)

The sections below summarise each area as it stood at its own checkpoint, newest first. Older sections are kept as history and can name work as pending that later sections report as done.

## Sprint 5, December 6

No provider request. Ledger 95 calls, 545,522 input and 28,174 output tokens before and after. No model downloaded, no paid service, no limit changed, the live Studio left running and not restarted, the held-out vlog untouched.

- **Two sessions, one repository.** Another session was editing the main working tree. This sprint ran in a second worktree, `clipr-sprint`, on its own branch, rebased onto that session's first push (`a49c3b2`) and merged with its second (`e1503a8`). None of its uncommitted files were read into a commit, changed or discarded. Regression results are from this worktree with nothing uncommitted: at `0493720`, 286 of 286 backend tests, 138 of 138 browser checks, TypeScript clean; at the merge `7bef4b8`, which added that session's documents and test scripts, 287 of 287 backend tests. The earlier browser runs of this evening were made in the shared tree and are not attributable to one commit.
- **Recovery of failed stages (LFA-013, in progress).** A stage that used its attempts is still left alone by default. An explicit retry reopens only failed stages, keeps finished ones, goes through the same lease, quota reservation and request cap, and is granted once per press. Studio names the failed part and offers Retry or Continue without failed parts. Verified with saved answers and simulated failures. **Not verified:** the buttons in a browser, and the running Studio, which needs a restart. [LONG_FORM_ANALYSIS.md](LONG_FORM_ANALYSIS.md#recovering-a-failed-stage-december-6)
- **Long-source export (LFA-005, in progress).** From a 2 h 9 min file: a highlight ending two minutes before the end, one at 80%, and a story from the start, middle and end. Sound 0 ms from the planned source time on every cut, burned-in source time read on two frames, 203 to 449 MB, under 11 s each, under 1 MB of temporary files. Chrome seeks to 2 h 5 min in 20 ms. Each of the limits is now pinned by a test and none was changed. **Limits of the evidence:** engine command, not Studio; a generated picture over authorised audio, since no authorised camera recording over an hour was on disk; trim handles not tested on a long source. [LONG_FORM_ANALYSIS.md](LONG_FORM_ANALYSIS.md#export-from-a-source-over-an-hour-december-6)
- **Narrative assembly (EDT-012, new, in progress).** Moment discovery and story construction are separated. `engine/narrative.py` keeps the sentences a story needs, in order, as cuts of an ordinary Story, and refuses when it is incomplete, would mislead by dropping a qualifier, or does not fit. On nine saved nominations: 5 fit 60 s, 9 fit 90 s, 4 refused at 60 s and not forced. None of three constrained candidates holds every role of its moment. **The roles were written by the developer. This verifies mechanics. It is not autonomous editorial discovery and not an independent judgement.** A mechanical guess with no model finds a third of the needed rows. [NARRATIVE_ASSEMBLY.md](NARRATIVE_ASSEMBLY.md)
- **Video benchmark (RFM-002, EVL-011).** The approved recording is on disk, checksum equal to the Commons record, read-only, outside Git, with audience questions left out. A scouting pass found 263 cuts in 63 minutes; ten excerpts cover camera cuts, close-up to close-up cuts, wide shots with small faces and face loss. **They are not annotated**, so no accuracy exists. Today's framing declined all 10 of ten 60 s excerpts that contain cuts ("Insufficient single-face coverage"), which leaves the export on its default framing; it tracked the face in 3 of three single close shots with no cut (crop travel 0.55 to 0.88 of the frame width) and declined 3 of three single wide shots. The speaker prototype cast 0 votes in 1,791 half-second windows and changed the crop on 0 of 16 runs. Framing a 60 s excerpt took 3.1 to 3.6 s today and 8.1 to 11.2 s with the prototype on. It is a three-camera stage recording and not a static two-shot. [PODCAST_VALIDATION_SOURCES.md](PODCAST_VALIDATION_SOURCES.md#acquired-candidate-1-december-6)
- **Coordination with the open-source research session.** Its speaker prototype and its benchmark runner were used as they are and not rewritten; this sprint supplied what its handoff note asks for: the canonical file, checksum, rights record and an unfilled manifest in its schema. It pushed twice during the sprint; this branch was rebased onto the first push and merged with the second, and the task counts include its EVD-025.
- **Found.** AUD-005: two of six normalised exports of real speech were outside the loudness gate. CAP-014: a subtitle cue that straddles the start of a cut shows words spoken before it.
- **Open as before.** Editorial completeness is unresolved: no person has rated a clip or a story. CAP-012, BUG-002, EVD-009 and EVD-024 are unchanged.

## Late sprint, December 6

Six approved text requests were sent and no other. Ledger: 89 calls, 495,198 input and 26,624 output tokens before; 95 calls, 545,522 and 28,174 after. No YouTube time, no paid service, no new model, no limit changed, the live Studio left running, the held-out vlog untouched.

- **Podcast highlight experiment (EDT-010, in progress).** NASA episode 418, same model, transcript and windows in both arms, music intervals excluded. **Technical:** candidates 8 of 8 nominations valid and inside 15 to 60 s, five recommendations; the range wording 0 of 9, at 80 to 150 s, no recommendation. One candidate request failed at the provider (503) and was not retried, so that arm has two windows of three. 50,324 input and 1,550 output tokens; every reservation held. **Editorial: not measured.** By the developer's reading, not a rating, five of the eight candidate clips stop before the payoff and the model's own complete thoughts here run 80 to 150 s. [TRANSCRIPT_HIGHLIGHTS.md](TRANSCRIPT_HIGHLIGHTS.md#first-live-podcast-experiment)
- **Blind comparison.** `storage/validation/highlights/review-nasa/review.html`: 16 audio clips of both arms in a fixed random order, with no run, wording, title, reason, rank or score; the arm of each clip is kept in `arm-key.json`. Click-tested. **No rating exists.** Audio only: nothing here bears on portrait framing or video podcasts.
- **Two-speaker video preflight (EVL-011, RFM-002).** The Tyler Cowen and Kareem Abdul-Jabbar recording is CC BY on YouTube and on Wikimedia Commons, 82 minutes, 1080p. It is a three-camera stage event with an audience: both speakers share the frame only in the wide shot. Partly suitable. Not downloaded. [PODCAST_VALIDATION_SOURCES.md](PODCAST_VALIDATION_SOURCES.md#preflight-of-candidate-1-december-6) · [SPEAKER_FRAMING_EVALUATION.md](SPEAKER_FRAMING_EVALUATION.md)
- **Sources over 60 minutes (LFA-005, pending; LFA-013 new).** The limit is four separate literals. The transcript route is held back only by project creation and export by the local-file probe. Proposed: 60 minutes for native video, four hours for English transcript highlights and export, with five steps first. Nothing changed. [LONG_FORM_ANALYSIS.md](LONG_FORM_ANALYSIS.md#studio-readiness-for-sources-over-60-minutes)

## Night sprint, December 6

No provider request: the ledger reads 89 calls, 495,198 input and 26,624 output tokens before and after. No model download, no change to duration limits, the live Studio left running, the held-out vlog untouched.

- **Constrained candidates (EDT-010, in progress).** Opt-in with `CLIPR_HIGHLIGHT_PROMPT=v3`: Clipr builds every valid 15 to 60 s excerpt that starts and ends on a sentence, the model picks one by identifier, and times are resolved locally. On the court transcript: 6,636 candidates, every row in reach, all 16 valid nominations of the two live runs on offer, 3% more bytes than the range wording. Pruning to three endings per start would lose 6 of those 16 and was rejected. **Not sent to a model.** [TRANSCRIPT_HIGHLIGHTS.md](TRANSCRIPT_HIGHLIGHTS.md#constrained-candidates)
- **Two-pass loudness (AUD-004, completed).** Measure, apply, limit, then measure the exported file and warn when it is outside the gate. Quiet, loud and unchanged speech, music, a level jump and two stories: -15.9 to -16.3 LUFS and true peaks of -2.9 to -6.6 dBFS. Audio and video aligned, 0 ms lag. Silence left alone. About one second more per export. The live Studio clip that missed the gate now measures -16.0 LUFS and -3.0 dBFS. The preview still plays the source level, and Studio's guide says so. No listening review. [BENCHMARKS.md](BENCHMARKS.md#two-pass-loudness-normalisation--local)
- **First real podcast (EVL-011, in progress).** NASA's Houston We Have a Podcast 418, 66 minutes, two speakers, for local internal evaluation; rights, checksum and exclusions recorded. Local English recognition against the official transcript: 5.7% word error, 3.3% character error, 92% of the recording found as speech, 0.34 times real time, clean joins. Draft annotations time 421 of 438 sentence ends and all 32 turns; a person has not checked them. Audio only, and the guest speaks 88% of the time. [PODCAST_VALIDATION_SOURCES.md](PODCAST_VALIDATION_SOURCES.md#selected-nasa-houston-we-have-a-podcast-418)
- **Two-speaker video (RFM-002, not started).** Eight candidates with a stated licence, none with a verified picture layout, none downloaded.
- **Review page.** Click-tested in headless Chrome: nine players load and play, no model title, reason, rank or score is shown, answers survive a reload, and the downloaded sheet is scored by `engine.podcast_gates`. A fault found and fixed: a choice made with a select was not always kept. **No rating exists.** Open `storage/validation/highlights/review-v2/review.html`.
- **Proposed next:** six text requests on the NASA transcript, three with constrained candidates and three with the range wording, about 53,000 to 58,000 input tokens on the free allowance. [Proposal](TRANSCRIPT_HIGHLIGHTS.md#proposed-first-live-podcast-experiment)

## Evening sprint, December 6

- **Length-aware highlights (EDT-010, in progress).** Each row now shows the rows a moment starting there may end on. Five text requests, no retry: 67,698 input and 1,511 output tokens; ledger 84 calls, 427,500 and 25,113 before, 89 calls, 495,198 and 26,624 after. 9 of 16 nominations accepted (56%) against 7 of 20 (35%). Over-long picks are 65 to 94 s, against 65 to 186 s. One part of the recording still yields nothing, and one recommended clip ends mid-sentence. Nobody independent has rated either list. [TRANSCRIPT_HIGHLIGHTS.md](TRANSCRIPT_HIGHLIGHTS.md#second-live-run-length-aware-wording)
- **Studio restart.** Restarted with the existing launcher after confirming no active job. The six existing projects, their seven clips and 22 jobs are byte-identical before and after. API, web and worker healthy. On one new project: the transcript route's guards, a local English transcript part, cancel, candidate import, an edit, a refused stale save, a cancelled export resumed to completion, and two exports with locally recognised captions. No provider request: ledger unchanged at 89 calls. Not done on the live Studio: resuming the transcript route (the next stage would send requests) and the screen checks, which ran in the sandbox. [STUDIO.md](STUDIO.md#restart-check-december-6)
- **Export audio (AUD-003, in progress; AUD-004 new).** A project setting, normalised or original. New projects default to normalised; older projects keep the source level. One live clip both ways: -14.8 LUFS and -1.4 dBFS normalised, -22.6 LUFS and -6.8 dBFS original, audio and video aligned, 0 ms lag. The normalised export misses the gate of -16 LUFS within 1 LU by 0.2 LU: the engine's one-pass filter is the cause, recorded as AUD-004.
- **Podcast validation (EVL-011, in progress).** [PODCAST_VALIDATION_SOURCES.md](PODCAST_VALIDATION_SOURCES.md) lists nine candidates with stated licences. Only two NASA episodes have two speakers, a clear status and an official transcript. Nothing is downloaded. `python -m engine.review_page` makes a local page with players, source times, transcripts and rating controls, with no model scores; the pack for the two live runs holds nine clips. No rating exists.
- **CAP-012** stays open: no reliable word times and no independent Malayalam accuracy.

## Autonomous session, December 6

- **Live highlight run.** Five approved text requests on the two-hour court transcript: 50,438 input and 1,965 output tokens, no retry, no media sent. Row identifiers were kept in 40 of 40 references. 13 of 20 nominations were longer than 60 s and were refused. 5 of 5 recommendations, from all thirds of the recording, exported as audio with a review pack outside Git. No reviewer has judged them.
- **Studio (LFA-009, in progress).** *Highlights from transcript* in the project menu queues a job that builds the transcript and recommends highlights through stored stages, with stage progress, cancel, resume after a worker restart and reuse. Verified in the sandbox with saved answers. The live Studio needs an approved restart to carry it.
- **Captions (CAP-003, in progress).** Generated cues are cut into screens of at most two lines at clause boundaries with every word kept. User-edited captions are untouched.
- **Ranking (EDT-009, in progress).** A topic label alone no longer removes a nomination. Replayed on the saved answers with no request.
- **Length limit (EDT-010, new).** A length-aware request wording exists as an opt-in and has not been tried with a model.
- **Validation (EVL-011).** Measured release gates and a blank reviewer sheet can be produced from any highlight result.
- **Malayalam (CAP-012).** 1.39 times real time and 8.4% character error with batches of 8, greedy decoding and no timestamp tokens. Not adopted: no usable word times, and the test clips may be training data.
- **Invented words (CAP-013, complete).** The local recogniser skips stretches of five seconds or more with no voice. Music, silence and noise fixtures: 38 invented words before, none after. English word error changes by at most 0.4 points on the meeting and improves on narration. A stricter filter lost real words and was rejected.
- **Word times for local captions (CAP-003).** Locally recognised captions keep measured word times, so screens are cut at word edges and split sentences are rejoined. On the two-hour transcript: 3,885 screens, none over two lines, 78 ending on a dangling word against 257 as recognised, every word kept.
- **No-caption notice (CAP-008, complete).** Studio says before export when a clip will have no captions and why, checked in the browser suite. English sources use the installed model by default.
- **Reservation (LFA-004, in progress).** The highlight request reserves tokens from the measured 3.3 bytes per token, with margin.
- **Cut boundaries (AUD-002, in progress).** Measured against the sound: no cut of the five live clips is inside a word and every end is in quiet. A clip now never starts before the middle of the gap to the sentence before, which puts 625 of 1,138 sentence starts in quiet against 585.
- **Loudness and joins (AUD-003, in progress).** Studio exports keep the source level (-13.6 LUFS, -0.3 dBFS on one clip). The engine's existing normalising option meets the release gate (-16.7 LUFS, -2.1 dBFS). Whether Studio uses it is the owner's decision. Two story joins measured without a click-sized step.
- **Reviewer sheet (EVL-011).** A filled sheet is scored against the human gates. None has been filled in.
- **Not done.** RFM-002 has no two-speaker video fixture. EVD-024 was not needed.

[AUTONOMOUS_SESSION.md](AUTONOMOUS_SESSION.md)

## Transcript-grounded highlights

Built on December 6 and verified offline. Opt-in and command line only. Analysis, Studio, export and the 60-minute limits are unchanged.

- **Grounding.** The transcript becomes sentence rows with stable identifiers, cut at measured word times. The model answers with row identifiers only, and every time in the result comes from the rows.
- **Validation.** Missing, malformed, unknown, out-of-window and reversed row references are refused with a reason, as are nominations outside the clip length limits.
- **Long sources.** Overlapping windows of 30 minutes cover the whole recording. Each window is a stage in the persistent store, so a stopped run resumes without repeating a request.
- **Ranking.** Nominations from all windows are merged, made distinct by topic and ranked for the whole source. A shortfall is reported with its causes.
- **Measured on the 2 h 9 min English recording, with a rule in place of the model:** 1,139 rows, 5 windows, 30 of 30 bad references refused, 5 of 5 recommendations on measured sentence boundaries and within 15 to 60 s, a run stopped after 2 windows resumed with 0 repeats, 0.22 s and 42 MiB.
- **Not verified.** Editorial quality: no model has chosen a highlight. Podcasts, reviewer labels, other languages and Studio use.
- **Ideas from AutoClip** (MIT): row-number answers, overlapping windows, sentence-safe edges. No code was copied. [Evaluation](AUTOCLIP_EVALUATION.md)
- **Studio** was restarted on December 6 with the existing launcher. API, web interface and worker answer, the database passes its integrity check, and 6 projects, 7 clips and 22 jobs are present.
- **CAP-012 optimisation sprint:** not started.

[TRANSCRIPT_HIGHLIGHTS.md](TRANSCRIPT_HIGHLIGHTS.md)

## Multilingual transcription

Measured on December 5 with the one approved model, Whisper Small multilingual, on the laptop's CPU. Opt-in and command line only. Studio, analysis, export and the 60-minute limits are unchanged.

- **Installed (LFA-010, completed).** `faster-whisper` 1.2.1 and a 464 MB model outside Git. CPU INT8, no GPU.
- **English (LFA-001, completed).** A recording of 2 h 9 min with twelve speakers gives one timed transcript at 6.5% word error in about 43 minutes, with 0.9 GB peak memory. Read sentences score 13.4% and a four-person meeting with overlapping speech 38.6%. Word starts are within 250 ms for 83% of words.
- **Long-form checks on the real recording.** 14 chunks, no repeats or disorder at the joins, correct times at the end of the source, cancellation in 1.1 s, and a killed run resumed without repeating finished chunks.
- **Malayalam fails.** 99% word and character error, and the output is not Malayalam script. Model identity, settings, audio, normalisation, voice activity filtering and chunking were each ruled out. Hindi is 57.9%.
- **Not measured.** Mixed Malayalam and English, two-person podcasts, conversational Malayalam and Malayalam word timings. No rights-cleared recording with an independent reference was found (EVL-011, in progress).
- **Also found.** The model invents short words over music (CAP-013). Its segments cut continuous speech mid-sentence and carry no speaker (CAP-003).
- **Next decision.** Step 1 of the Malayalam comparison ran with approval (CAP-012, in progress). A Malayalam fine-tune of Whisper Medium writes correct script at 13.6% character error when the sound is cut into windows of at most 9 s, against 99% for the stock model. It runs at 3.96 times real time, has no established word timings and may have seen the test clips in training, so it is not adopted. Next: speed work, an unseen check and timings, none needing a download. The speech backend is chosen by name, so a replacement does not change the pipeline.

[MULTILINGUAL_TRANSCRIPTION.md](MULTILINGUAL_TRANSCRIPTION.md)

## Long-form foundation

Built on December 5 and verified offline. Nothing in Studio, analysis or export uses it yet, and the 60-minute limits and quota rules are unchanged.

- **Whole-source transcript (LFA-001, in progress).** One contract for three routes: a supplied subtitle file, the owner's YouTube captions, and local recognition over an authorised file in overlapping chunks. Times are absolute source seconds. Word timings appear only when a recogniser measured them. Origin, language, writing systems, confidence and coverage are recorded. The existing parser, caption provider and speech-model loader are reused.
- **Stage store (LFA-003, in progress).** Each stage has an input fingerprint and a separate output fingerprint, five states, dependencies, atomic completion, explicit invalidation that cascades, and recovery of stages whose process died. A resumed run repeats no completed stage.
- **Cleanup (LFA-008, completed).** Temporary folders carry an owner marker. They are removed on success, failure and cancellation, and a sweep removes the folder of a killed process. Only folders that are provably Clipr's and whose owner is gone are removed. Local processing has configurable limits for source length, step time, temporary space, free disk and memory.
- **Measured on a synthetic four-hour source with a stand-in recogniser:** 12.6 s, 69 MiB peak memory, 18.3 MiB peak temporary storage, every tone found once with no timing error at 5 ms resolution, reuse in 0.10 s, cancellation in 0.47 s, and a killed run resumed in 6.2 s with 9 of 25 chunks reused.
- **Not verified:** real speech recognition. `faster-whisper` is not installed and the only model on disk is English-only, so no recording has been transcribed and Malayalam accuracy is unmeasured (LFA-010, CAP-004). The Studio worker does not run stages (LFA-009). The stage store is never pruned (LFA-011) and the render path still uses unmarked temporary folders (LFA-012).

[Contract, lifecycle and measurements](LONG_FORM_ANALYSIS.md#foundation-built)

## Long-form sources

A preflight on the held-out Malayalam vlog stopped before any request: the source is 3 h 10 min, Studio and the engine refuse anything over 60 minutes, one whole-video request would need about 606,000 tokens against a 200,000 allowance, and no authorised copy or transcript route exists. The source is still unseen. The audit found that the 60-minute limit and the per-minute token allowance are the same wall, that windowed video over a whole long source costs days of YouTube allowance under the current reservation rule, and that text is cheap: a four-hour English transcript fits one request. The proposed route is transcript-first with chunked discovery, global ranking and a few short verification windows, and for vlogs a per-shot frame survey with budget reserved for uncovered and late intervals. Offline, on a synthetic four-hour file, the shot index took 31 s and 88 MiB and found every known cut, windows covered the source without gaps, times mapped back exactly and duplicates merged. This is arithmetic, not editorial evidence. Nothing is wired into production and the limits are unchanged. [Preflight](MALAYALAM_VLOG_BASELINE.md) · [Design](LONG_FORM_ANALYSIS.md)

## Focused MVP

The roadmap was reorganised on December 5 without any code change. Podcasts come first because their highlights can be grounded in a timed transcript, which avoids the provider timestamp faults that still block visual payoffs. The podcast blockers are recommendation diversity, transcript-grounded highlights and stories, active-speaker framing, measured caption accuracy in English, Malayalam and mixed speech, dialogue boundaries and audio joins, long sources within quota, and an end-to-end validation with an independent reviewer. The vlog blockers are the open temporal-evidence and storytelling tasks. Gaming, education, food and deployment work is classified M3. The release gates are proposed targets with no baseline yet, and the held-out Malayalam vlog stays untouched until the end. [Release plan](MVP_RELEASE_PLAN.md)

## Intelligent caption placement

A caption position of `auto` lets Clipr choose where captions go from local measurements of the laid-out picture: detail, movement, faces when the optional YuNet model is configured, and the known backdrop of fitted layouts. It measures pixels and recognises nothing. One position is chosen per clip, single cues move only off a clearly obstructed spot, and any doubt or failure falls back to the template position. Named positions, wording, timing and saved projects are unchanged, and the editor preview asks the server for the same placement the export computes. On the education fixture Bold went from 9 of 9 cues on the diagram to 0 in full frame and blurred fit, and the other templates stayed at 0. Faces, the travel arch, burnt-in food subtitles and gaming titles were cleared in fitted layouts. It is not met where the picture fills the canvas: education and travel in a centre crop keep every cue on the region, and on the gaming centre crop Bold got worse because burnt-in titles are not recognised. No position changed between cues in 72 exports. Overhead was 0.5–3.4 s per export. No provider request was made. [Design, results and limits](INTELLIGENT_CAPTION_PLACEMENT.md)

## Timestamp-format experiment and Studio restart

EVD-017 ran with two approved requests. On travel the provider wrote the reveal as 143.6 beside the clock string 1:43, and the clock reading of 103–115 s lies on the rock arch. That confirms that a numeric time can be clock digits. On food every number agrees with its clock string, yet the completion is placed at 3:50–4:05 on a source of 2:58, so food has a different, unexplained fault (EVD-024). Disputed rows were rejected and nothing was repaired, so no cut reached a late event and BUG-002 stays open. The experiment used 13,879 input tokens and 293.866 YouTube seconds. The live Studio was restarted with approval and now serves a build that includes the six editor fixes. All 6 projects, 7 clips and 22 jobs were intact. [Result](TEMPORAL_LOCALISATION.md#second-attempt--result)

## Evidence coverage map

`engine/evidence_coverage.py` joins the shot index of a source with one saved analysis report. Each shot gets the observations that overlap it, their modality, timing and origin, whether a candidate or the selected cut includes it, and one of five classes from no reported evidence to independently corroborated. Coverage means something was reported, not that it is true, and candidate inclusion never counts as evidence. Rejected and out-of-source claims are kept exactly as written. The map then ranks uncovered intervals as verification targets within a budget, taking turns from the closing, middle and opening thirds. On nine saved reports no shot is covered by credible timed evidence. The provider's candidates overlap the arch, the plating and the finished dish by 0.0 s, and at the default budget of six windows every event start is inside a target. At smaller budgets the arch and the dish drop out. It made zero provider requests and nothing in analysis, planning or rendering uses it. [Evidence coverage](EVIDENCE_COVERAGE.md)

## Local shot index

`engine/shot_index.py` measures where the picture changes with one FFmpeg pass and saves the result in its own cache, keyed by the file's hash, its revision tag and the detection settings. Times are exact to the frame for hard cuts. On the travel, food, gaming and education fixtures it found 67 of 72 known boundaries, and 14 of its 81 reported boundaries are false. All 27 high-grade cuts are true and each of the three reference events starts at one. Dissolves are found through a half-second comparison: 12 of 15 scene changes in the gaming trailer, which has no hard cut. An hour of 480p video took 66 s and 72 MiB. A boundary is not an event, and analysis, planning and rendering do not use the index yet. [Shot index](SHOT_INDEX.md)

## Temporal localisation and evidence accuracy

An offline audit of every saved provider response found that the three travel rows beyond the end of the source all land on the rock arch when their digits are read as a clock time, 144 as 1:44. The arch starts at 102.50–102.75 s. An accepted food candidate at 103–136 s shows the same pattern and was exported with footage that does not match its description (BUG-002). Duration mismatch, offsets, scaling, segment offsets, local parsing and unit confusion are ruled out. The explanation is unconfirmed until a request compares both forms in the same row (EVD-017). The approved travel request failed at the provider with HTTP 503 on December 4 and returned nothing. The food request was not sent. Of two accepted timed observations, one is corroborated and one partly, and neither has both boundaries within 4 s. No correction was added to the engine. [Investigation](TEMPORAL_LOCALISATION.md)

## Observation contract and timestamp reliability

V2 adds required row fields, field-level diagnostics and redacted offline replay. The single approved Travel request retained two of three observations and diagnosed both endpoints of the out-of-range reveal. Source review found timing limitations in the accepted rows, and the selected 0–60 s clip misses the late arch. Offline replay and the exact cache repeat used zero additional requests. Temporal extraction remains opt-in, and full remains the default. Further experiments await review. [Travel results](OBSERVATION_TRAVEL_RESULT.md) · [Contract](OBSERVATION_CONTRACT.md)

## Temporal evidence extraction

An opt-in visual response contract keeps source-valid observations independently of candidate cuts. The approved four-request comparison produced eight independent rows, all rejected locally. Neither arm included the reviewed food or travel payoff. The temporal contract stays opt-in, full stays default and independent editorial ratings remain pending. Further implementation and sampling experiments await review of the results. [Live results](TEMPORAL_LIVE_RESULTS.md) · [Pipeline audit](TEMPORAL_EVIDENCE.md)

## Source routing and analysis reuse

Studio now snapshots verified YouTube metadata by video ID. Cosmetic project titles do not affect the route or request cache. Evidence and saved-evidence plans have separate compatibility records, and project edits remain independent. Older rows without a request fingerprint remain available for inspection and explicit evidence reuse. Full remains the default. Human editorial ratings are still pending. [Routing and compatibility details](ANALYSIS_CACHE.md) · [Editorial evaluation](EDITORIAL_EVALUATION.md)

## Editor regression suite

`python tests/run_browser_regression.py` runs 130 browser tests in seven suites against an isolated local Studio on generated footage: timeline editing, undo and redo, shortcuts, captions and preview, workspace and accessibility, export integrity and an end-to-end smoke pass. It makes no provider request and does not touch the running Studio. Two consecutive full runs passed on Windows with Chrome. Writing it exposed six editor defects, now fixed. [Coverage and limits](STUDIO.md#browser-regression-suite) · [Checkpoint](WORK_LOG.md)

## Professional Studio interface

Studio has a dark Geist interface, real project thumbnails and status, simplified setup, processing history, clip review, a three-panel editor and a mapped timeline. Caption editing preserves source timing unless changed explicitly, and export playback identifies the current media revision. Browser verification used the live projects for read-only checks and copied education and travel fixtures for changes. The production worker continues to handle its existing queue. [Frontend audit and verification](STUDIO_UI_SPRINT.md)

## Live evidence coverage

The controlled original and revised travel requests match on model, input video, sampling settings, schema and editorial objective. Both were deferred by the existing quota guard before reaching Gemini. New diagnostic fields separate returned observations, validated cuts, planning inputs and the chosen timeline. Actual provider frame coverage remains unknown. Gaming and food still await quota admission. Autonomous discovery of the travel payoff and the remaining live schema pairs remain unverified. [Benchmarks](BENCHMARKS.md) · [Run procedure](YOUTUBE_ANALYSIS.md)

## Editorial intelligence validation

Saved travel evidence contained only the hike, with no usable timed observation of the 104–114 s rock-arch reveal. Both schema variants received the same earlier evidence and missed the payoff. The corrected 42-second story depends on a human-reviewed interval, so autonomous editorial completeness remains unproven. Saved-evidence planning now retains supported story cuts and roles with unverified provenance. The revised visual instruction still needs a live benchmark.

Education retains all nine timed cues and the published English wording. The offline narration check recovered the restored sentence and flagged minor wording differences for listening review. Sampled captions sit below the diagrams. The measured 33 ms video start offset is fixed, with no detected accumulation. Gaming and food remain in the shared quota queue, with independent review and live schema comparisons pending. [Benchmark record](BENCHMARKS.md) · [Development handoff](WORK_LOG.md)

## Editorial completeness and caption fidelity

The travel edit now reaches the reviewed scenic payoff. The education revision restores reference dialogue and keeps its cue timing, with a caption layout below the diagram. Both revisions were exported locally with zero Gemini calls. Studio flags unsupported payoff claims and caption differences while preserving user edits. The education render's one-frame container offset remains open. The gaming and food live jobs and independent editorial assessments remain pending. [Editorial checks](EDITORIAL_QUALITY.md) · [Benchmarks](BENCHMARKS.md)

## Real-world validation

Travel and education completed live Studio analysis and export, with zero Gemini calls for corrections and re-export. Decoded review found a missing scenic payoff in the travel highlight and an incomplete caption correction in the education revision. Gaming and food then completed live Studio analysis and export after the quota reset. Their first exports were padded with black, so automatic plans now use blurred fit, confirmed by rerun exports. Schema pairs exist for all four sources; compact saved 51-64% of planning tokens and chose a different food cut. No automatic food cut reaches the finished dish. Independent ratings remain blank. [Benchmarks](BENCHMARKS.md) · [Gemini reliability](GEMINI_RELIABILITY.md)

## Stabilisation

The live Gemini full and compact schemas both returned valid Manhattan stories from saved evidence. The compact result passed Studio playback, export and reordered re-export without additional requests. The local fallback is separate and labelled. The Windows regression suite and production build passed. Remaining acceptance work includes independent editorial ratings, broader representative exports and macOS, Ubuntu and Oracle profiling. Oracle templates are prepared for isolated validation after host inspection and approval. [Benchmarks](BENCHMARKS.md) · [Gemini reliability](GEMINI_RELIABILITY.md) · [Oracle readiness](ORACLE_READINESS.md)

## Phase 4 · general-purpose multimodal editing

The Editing Director adds editable plans for Auto, Continuous highlight and Story with flexible category and pacing guidance. The local Chrome workflow now plays a multi-cut sequence and its exported MP4. Studio approval, rendering and reordered re-export also passed with a mocked Director response. Live AI generation remains unverified after a shared YouTube duration deferral and a saved-evidence HTTP 503. [Verification record](BENCHMARKS.md)

Version 3 story timelines add ordered cuts and per-segment layout, captions, playback speed and audio normalisation. Studio supports migrating a highlight, trimming and reordering cuts, editing captions, previewing the source sequence and exporting approved revisions. Both two-cut orders passed decoded media checks using local footage, with zero additional Gemini or transcription calls. The editing foundation is available. Live multimodal validation is pending after the duration deferral and transcript HTTP 503s. [Timeline workflow](STORY_TIMELINE.md) · [Verification and benchmarks](BENCHMARKS.md)

Clipr now uses available title and caption hints for category-aware routing. Studio offers category and mode overrides in advanced analysis settings. Versioned Gemini responses can carry speech, picture and sound evidence, adaptive AI scores and editable layout recommendations. Full-frame export preserves the original composition inside the vertical canvas and passed a Windows FFmpeg check on an authorised educational clip. All 25 Windows tests and the Studio production build passed. Provider behaviour for the new prompt and independent editorial quality remain unverified. [Resume from the handoff](WORK_LOG.md) · [Phase 4 delivery plan](PHASE_4_PLAN.md)

## Phase 3 · professional editing and Studio

The initial Studio connects a Next.js dashboard and editor to FastAPI, a SQLite job queue and the existing engine. It supports project creation, source attachment, analysis import and execution, candidate decisions, timeline edits, export jobs, cancellation, retry and playback. The engine supports four caption templates, pose-independent split controls, and automatic layout with confidence fallbacks.

The authorised Blender open-movie sample was exported through the Studio API and worker, played in Chrome, corrected in the caption editor, and re-rendered. A separate Studio analysis job reused the selection cache and published three candidates without calling Gemini. Quota-deferred Studio jobs persist with a retry time and release the worker for other work. Real speech-recognition and alignment accuracy, independent editorial ratings, automatic multi-person accuracy, and macOS/Ubuntu benchmarks remain pending. See [Studio setup](STUDIO.md) and [Phase 3 benchmarks](BENCHMARKS.md).

## Phase 2 · editorial quality and vertical export

Hybrid analysis, per-stage and project usage, bounded retries, topic deduplication, an independent editorial rubric, and optional YuNet framing are implemented. Approved timelines can select centre crop, fit with blur or single-face tracking and request audio normalisation. The fixture manifest covers educational talks, interviews, a Kerala podcast, Malayalam, mixed language and visually driven sources with documented reuse provenance. Eighteen automated tests passed.

Remaining work includes independent ratings and source-timestamp annotations, reliable multi-window verification, permitted caption tracks for paired transcript comparisons on the expanded dataset, and macOS/Ubuntu resource tests. See [benchmarks](BENCHMARKS.md) and the [review and export workflow](EDITORIAL_QUALITY.md).

## YouTube-native work

The standalone YouTube command provides transcript-first, native agentic and low-resolution analysis, plus static and segment comparisons. It returns editorial metadata and per-request token, latency and duration reservation data. The embedded review sheet supports trim adjustment and exports approved clips. Fifteen automated tests passed.

The 12-minute open-movie trial produced three transcript-first candidates, three low-resolution candidates and one bounded-segment candidate that passed numerical validation. Repeating the bounded request used the cache. Both advanced agentic models returned HTTP 503. Later benchmarks include a completed 31-minute low-resolution analysis and a 59-minute comparison affected by provider and local quota limits. Independent editorial, timing and transcript assessments remain pending. [YouTube analysis](YOUTUBE_ANALYSIS.md) · [Benchmarks](BENCHMARKS.md)

## Working now

- The local CLI probes MP4/MOV media and exports validated timelines as vertical H.264/AAC MP4. It supports SRT/VTT caption reuse, source-to-clip timestamps and manual correction.
- The official SDK authenticated and listed 28 model IDs. The router selects from ordered models that have passed the relevant probe. SQLite stores model evidence, per-model and shared quota reservations, token usage, cached selections and deferred jobs. The CLI resumes due jobs. Analysis and rendering each have one slot.
- Flash Lite selected two clip intervals from a synthetic transcript and rendered both. It reused captions for both clips, ran zero local transcription and used 87 input plus 92 output tokens in one request. Project defaults are 60 minutes maximum source duration and five requested clips.
- The production Files API path also selected and rendered one synthetic clip with Flash Lite. It used 165 input plus 56 output tokens in one request. The output probe confirmed 1080 × 1920 H.264 video with AAC audio.
- Repeating the transcript project hit the selection cache and rendered both clips with zero Gemini tokens.

## Live capability results

| Discovered SDK model | Probe | Outcome | Total tokens |
| --- | --- | --- | ---: |
| `models/gemini-3.1-flash-lite` | Schema-constrained transcript JSON | Passed after initial HTTP 503 | 83 |
| `models/gemini-3.1-flash-lite` | Inline video with structured output | Passed on synthetic blue video | 309 |
| `models/gemini-3.1-flash-lite` | Inline audio | Recognised “silver maple” and returned two estimated word intervals | 113 |
| `models/gemini-3.1-flash-lite` | Google's documented public YouTube example | Returned a visual description | 13,608 |
| `models/gemini-4-hydrogen` and `models/gemini-3.8-flash` | Structured video and agentic video | HTTP 503. Structured-video retries and Hydrogen's Files API agentic retry also returned 503. | Unreported |
| `models/gemma-4-26b-a4b-it` and `models/gemma-4-31b-it` | Text extraction | HTTP 503, including a 26B retry | Unreported |
| `models/gemini-2.5-flash-lite` | Structured JSON | SDK listing succeeded, generation returned HTTP 404 | Unreported |

Gemini 3 Flash, Gemini Decision 1 and Gemini 3.5 Transcribe Live had no matching entries in this SDK listing. Whisper remains the local transcription fallback. The audio probe has no independent timing reference.

## Pending work

Pending work is tracked in [the roadmap](ROADMAP.md#prioritised-backlog). The four items this section used to list are now EDT-001 and RFM-001, EVL-001 and EVL-004, CAP-004 with CAP-006 and PLT-001, and PRV-003 with INF-001 to INF-003.

[Architecture](ARCHITECTURE.md) · [Quota policy, privacy and SDK commands](COST_ANALYSIS.md) · [Implementation plan](IMPLEMENTATION_PLAN.md)
