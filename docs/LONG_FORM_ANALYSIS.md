# Long-form analysis

The Sprint 7 sandbox validates English transcript projects and local source processing up to four hours, with the live rollout held on recognition performance. [Current results](SPRINT_7.md) ? [Studio workflow](PODCAST_STUDIO.md)

December 5, 2026. Audit, design and offline feasibility for sources longer than 60 minutes. **Nothing here is in production.** The duration limits are unchanged, no provider request was made, and the held-out vlog was not downloaded or analysed. The first two steps of the sequence, and the cleanup defect, are built behind an opt-in interface: [Foundation built](#foundation-built). [Why this matters](MALAYALAM_VLOG_BASELINE.md)

## Audit: what limits a long source today

| Area | Finding | Where |
| --- | --- | --- |
| Studio | A project's duration must be at most 3,600 s. The new-project form says the same | `studio/api.py`, `apps/web/app/studio.tsx` |
| Engine | Analysis refuses a duration over 3,600 s | `engine/youtube.py` |
| Local media | The renderer's probe refuses a file over `CLIPR_MAX_SECONDS`, default 3,600 | `engine/media.py` |
| Token rate | Configured allowance: 5 requests and 250,000 tokens a minute and 500 requests a day for the project, used at a 0.8 margin, so 200,000 tokens in any one request | `engine/router.json` |
| Video cost | The engine reserves 53 tokens per source second for low-resolution video. A whole-video request therefore stops fitting at about 62 minutes. The 60-minute limit and the token allowance are the same wall | `engine/youtube.py` |
| Measured video cost | 78,852 input tokens on a 31-minute source, 42.4 per second. A 59-minute request returned HTTP 503 and was never measured | [BENCHMARKS.md](BENCHMARKS.md) |
| YouTube time | 28,800 s a day at a 0.8 margin: 23,040 s. Every native request reserves the whole source duration, and a request with several windows reserves it once per window | `engine/youtube.py`, `engine/routing.py`, PRV-006 |
| What the provider charges | Not known. Clipr has never measured whether a bounded window is charged as the window or as the whole video. The design below assumes the whole video until measured | — |
| Transcript-first | Exists as `transcript` and `hybrid` modes: one text request with every cue, then optional video windows for flagged candidates. It needs a qualifying caption track | `engine/youtube.py`, `engine/hybrid.py` |
| Transcript cost | The engine reserves the UTF-8 size of the transcript as its token estimate. Measured below: about 23 bytes a second for English and 56 for Malayalam. A Malayalam transcript stops fitting one request at about 59 minutes, an English one at about 141, whatever the real token count is | `engine/youtube.py` |
| Captions | Three routes: a supplied subtitle file, the official YouTube captions API with the owner's token, and local speech recognition. The API route is unverified (CAP-006) and does not serve third-party videos. Local recognition runs per exported clip, not over a whole source, and its accuracy is unmeasured (CAP-004) | `engine/providers.py`, `engine/project.py` |
| Shot index | Local, one FFmpeg pass, limit four hours, own cache. Measured at one hour before today | `engine/shot_index.py`, [SHOT_INDEX.md](SHOT_INDEX.md) |
| Coverage map | Joins the shot index with one saved report and ranks uncovered intervals. Keeps at most 2,000 observations. Nothing in production reads it | `engine/evidence_coverage.py` |
| Bounded windows | No general implementation. The hybrid mode sends a few short windows for chosen candidates, and the two-window batch trial ended in HTTP 503 twice (EVD-020 is pending) | `engine/hybrid.py` |
| Timestamp-labelled frames | Not implemented (EVD-021). The coverage map only names the intervals | — |
| Worker | One analysis at a time. Cancellation stops the process tree. A provider request times out after 90 s. An analysis job has no overall time limit and no memory or disk ceiling (PLT-003) | `studio/worker.py` |
| Cache and recovery | Results are cached per request fingerprint and published together when the job succeeds. A deferred job is rescheduled whole. There is no record of which stages of a job finished, so a job that fails after three of five requests keeps only what the request cache happens to hold | `engine/analysis_cache.py`, `studio/worker.py` |
| Timestamps | Provider times for late visual events are unreliable: EVD-009, EVD-024 and BUG-002 are open. Longer sources make this worse, not better | [TEMPORAL_LOCALISATION.md](TEMPORAL_LOCALISATION.md) |

## Design: progressive analysis

One principle for both kinds of source: **spend local work on the whole source, spend provider tokens on text, and spend provider video only on short intervals chosen for a stated reason.** Every result carries source time derived locally, from the transcript or from the window's known offset, never from a provider's absolute timestamp alone.

Stages are independent. Each has a key made of the source revision, the stage kind, its settings and its interval, so a finished stage is reused and a changed setting invalidates only the stages that depend on it.

### Podcasts

| Stage | Work | Provider cost |
| --- | --- | --- |
| 1. Transcript | Whole-source timed transcript: supplied file, authorised captions, or local recognition on an authorised file, done in resumable pieces | None |
| 2. Segmentation | Split the conversation at long pauses and speaker turns into topics. Chunk the transcript between cues to fit one request, with 30 s repeated across each break | None |
| 3. Discovery | One text request per chunk. Each chunk nominates its own candidates with cue indices, so times come from the transcript | Text only |
| 4. Ranking | Merge duplicates from the repeated cues, then rank all candidates together for relevance, hook and standalone sense, with diversity across topics and across the source | One small text request |
| 5. Verification | Optional. A short video window around the top candidates only, to check who is on screen and that the picture matches | A few short windows |
| 6. Boundaries | Snap cut points to sentence ends and silence, locally | None |

### Lifestyle vlogs

| Stage | Work | Provider cost |
| --- | --- | --- |
| 1. Local index | Shot index for the whole file. Per shot: speech presence, loudness peaks, motion, faces | None |
| 2. Transcript | As for podcasts, where there is speech. Vlogs have long stretches without it | None |
| 3. Speech discovery | As podcast stages 2 to 4, on the spoken parts | Text only |
| 4. Visual survey | One or more timestamp-labelled frames per shot, not per minute, sent as images with their source times burned in. Finds events nobody talks about | Images only |
| 5. Coverage map | Classify every shot by what is known about it. Rank the shots that nothing covers | None |
| 6. Verification | Short video windows for promising candidates and for uncovered intervals, under a fixed budget | A few short windows |
| 7. Story assembly | Setup, progression and payoff from verified evidence (EDT-001, EDT-002) | One text request |

### Not missing late events or silent payoffs

- **Equal treatment by position.** Every chunk nominates candidates before any global ranking, so the end of the source is read as carefully as the start. A single request over a long transcript has no such guarantee.
- **Sampling by shot.** The visual survey samples each shot at least once. A two-second reveal in hour three gets a frame. Sampling by time would give it a one-in-many chance.
- **A reserved share for the uncovered.** Part of the verification budget is held for intervals that no evidence covers and for the last third of the source, whatever the ranking says. The coverage map already produces that list.
- **Silence is a signal.** A shot with strong motion or a loudness peak and no speech is ranked for the visual survey ahead of a quiet static one.
- **This is a design claim, not a result.** Whether it finds a late silent payoff is exactly what EVD-009 has failed to show so far. It must be measured on annotated vlogs before it is believed.

## Quota-aware processing

### Cost model

**Everything in this table is an estimate** from `engine/long_form.budget`, using the engine's own reservation rates and the configured limits. Measured figures are listed after it.

Input tokens, requests, and YouTube seconds reserved, per source:

| Strategy | 30 min | 60 min | 120 min | 180 min | 240 min |
| --- | --- | --- | --- | --- | --- |
| Whole video, one request | 96k · 1 · 1,800 | 192k · 1 · 3,600 | 383k, does not fit | 573k, does not fit | 764k, does not fit |
| Video in 30-minute windows, reserving as today | 96k · 1 · 1,800 | 289k · 3 · 10,800 | 482k · 5 · 36,000 | 675k · 7 · 75,600 | 868k · 9 · 129,600 |
| Same, if only the window were reserved | 96k · 1 · 1,800 | 289k · 3 · 5,400 | 482k · 5 · 9,000 | 675k · 7 · 12,600 | 868k · 9 · 16,200 |
| Transcript, English | 15k · 1 · 0 | 30k · 1 · 0 | 59k · 1 · 0 | 87k · 1 · 0 | 116k · 1 · 0 |
| Transcript, Malayalam | 37k · 1 · 0 | 73k · 1 · 0 | 145k · 1 · 0 | 218k · 2 · 0 | 290k · 2 · 0 |
| Transcript, Malayalam, as the engine reserves it today | 102k · 1 · 0 | 204k · 2 · 0 | 407k · 3 · 0 | 611k · 4 · 0 | 814k · 5 · 0 |
| Labelled frames, 6 a minute | 13k · 1 · 0 | 25k · 1 · 0 | 49k · 1 · 0 | 72k · 1 · 0 | 96k · 1 · 0 |
| Transcript and six 90 s checks, reserving as today | 57k · 7 · 10,800 | 79k · 7 · 21,600 | 122k · 7 · 43,200 | 165k · 7 · 64,800 | 209k · 7 · 86,400 |
| Same, if only the window were reserved | 57k · 7 · 540 | 79k · 7 · 540 | 122k · 7 · 540 | 165k · 7 · 540 | 209k · 7 · 540 |

Reading it:

- **Whole-video analysis ends at about an hour**, at the estimated rate and at the measured one (306k tokens at 120 minutes).
- **Windowed video over a whole long source is not affordable.** A 240-minute source takes about 868k tokens, and under today's reservation rule six days of YouTube allowance. Even if only the window were reserved it would use most of a day.
- **Text is cheap.** A four-hour English transcript fits one request. Malayalam needs one or two.
- **Verification windows are affordable only if the reservation rule changes.** Six checks on a three-hour source reserve 64,800 s today, three days of allowance, for nine minutes of video.
- The daily allowance is 23,040 YouTube seconds and 400 requests after the margin. The request count is never the limit here.

Assumed rates: video 53 tokens a second as reserved; transcript 8 tokens a second for English and 20 for Malayalam; 66 tokens for a low-resolution frame from provider documentation. The transcript and frame rates have not been measured by Clipr.

### Measured

| Quantity | Value | Source |
| --- | --- | --- |
| Low-resolution video | 42.4 input tokens a second (78,852 on 31 minutes) | Saved request |
| Low-resolution video, short sources | 46 to 49 a second (5,671 on 115.9 s, 8,208 on 178.0 s) | Saved requests |
| Transcript bytes, education fixture | 18.0 bytes a second, 9 cues | Local |
| Transcript bytes, synthetic dense English | 23.5 bytes a second | Local, synthetic |
| Transcript bytes, synthetic dense Malayalam | 56.2 bytes a second | Local, synthetic |
| Longest transcript one request can reserve today | 141 minutes English, 59 minutes Malayalam | Local, synthetic |

### Resumable processing

- **Stage store.** Each stage result is saved under its key as soon as it succeeds, separately from the final report. A second run asks for the same keys and gets them back.
- **Budget.** A run is given a token, request and YouTube-second budget. `schedule` returns the stages that fit now, in order, and names the ones waiting for budget. Nothing over budget is sent.
- **Partial failure.** A failed chunk does not stop its siblings. It is retried up to a fixed number of attempts and then recorded as given up. Ranking runs on what exists and the report says which intervals were not read, so a gap is visible.
- **Continuation.** When the minute or the day runs out, the job is deferred with its finished stages intact and continues from the first unfinished one.
- **Cancellation.** Stops the process tree, as today. Finished stages stay.

## Offline feasibility

Run with `storage/validation/long-form/feasibility.py` on a generated four-hour file: flat grey, a luma jump every 17 s, 847 known cuts, 66 MB. Synthetic footage proves arithmetic and resource use. It says nothing about editorial quality.

| Check | Result |
| --- | --- |
| Shot index on four hours | 30.7 s wall, 53.0 CPU seconds, 87.9 MiB peak, 324 KB index. Reuse 0.08 s |
| Known cuts found | 847 boundaries reported, 847 of 847 known cuts among them |
| Windows of 30 minutes with 60 s overlap | 9 windows, none longer than 1,800 s, no gap, 8 of 8 later windows start on a measured cut |
| Time mapping | Every known cut maps from window time back to its exact source time, in every window that contains it |
| Overlaps | 32 cuts fall in two windows. 878 ten-second reports merged to 846, one per distinct cut, each doubled one kept once |
| Transcript chunking | Four hours of dense Malayalam (809 KB) splits into 5 chunks of at most 59.4 minutes in 0.04 s, breaking only between cues |
| Budget and resumption | Covered by tests: budget enforced, finished stages never repeated, a failed stage does not block the others |
| Cancellation | The worker's stop routine ended a running shot index in 0.02 s. No cache row and no orphan process were left. **One temporary folder of 2.9 MB was left behind** |
| Memory | Under 90 MiB on the synthetic file. An earlier real 59-minute 480p file peaked at 72 MiB. A real four-hour file has not been measured |

`engine/long_form.py` holds the planning functions and `tests/test_long_form.py` has 14 tests. Neither is called by the pipeline.

Not tested, because it needs a provider or real long media: any provider request, real token counts for transcripts and frames, local speech recognition over a long file, and export from a long local file.

## Foundation built

December 5, 2026. LFA-001, LFA-003 and LFA-008. Built and verified offline. **Opt-in only:** Studio, analysis, export, the quota rules and the 60-minute limits are unchanged, and nothing in the pipeline reads a transcript from here yet. No provider request was made.

### Whole-source transcript

`engine/transcript.py`. Run with `python -m engine transcript --confirm-rights`, or call `transcript.build`.

Routes, tried in this order. The first that yields timed text wins, and the error names every route that was unavailable.

| Route | Reuses | Needs |
| --- | --- | --- |
| Subtitle file (SRT or WebVTT) | The existing subtitle parser | A file with source times. Works without local media if the duration is given |
| Owner's YouTube captions | The existing official-API provider | `CLIPR_YOUTUBE_TOKEN`. Not available for third-party videos. Still unverified live (CAP-006) |
| Local recognition | The existing faster-whisper loader, now shared with per-clip captions | An authorised local file with sound and a local model directory. Nothing is downloaded |

The contract, `transcript-v1`:

| Field | Content |
| --- | --- |
| `source` | SHA-256 and size of the local file, video ID, duration |
| `origin` | Route, whether the text is machine generated, and the file hash, track language or model |
| `language` | Requested language, detected language and who detected it (the recogniser, or declared by the file), share of letters per writing system, and whether the text is mixed. A language is never guessed from the script |
| `timing` | Always absolute source seconds. `words` is `recognised` or `none` |
| `segments` | `start`, `end`, `text`, dominant `script`, and `confidence` and `words` only where the recogniser measured them |
| `confidence` | Duration-weighted mean and seconds below 0.5, from the recogniser. `null` for imported text |
| `coverage` | Seconds of speech, share of the source, first and last time, longest gap, and `unread` intervals |
| `dropped` | Counts of cues removed: invalid time, outside the source, empty, duplicate, trimmed overlap |
| `chunks`, `stitching` | For local recognition: each chunk's interval and language, where chunks were joined and how many duplicates were removed |
| `complete` | False when a chunk failed and partial output was allowed |

Word timings are never created. A subtitle file carries none, so `words` is `none`. A recogniser that returns only segments gives segments only.

Local recognition on a long file:

1. One audio-only pass finds quiet stretches.
2. The source is cut into chunks of at most 600 s that overlap by 15 s, with edges moved to a quiet stretch within reach so a sentence is not cut where that can be avoided.
3. Each chunk is extracted alone as 16 kHz mono (19 MB for 600 s), recognised, deleted, and its times mapped to source time from the chunk's known offset.
4. Chunks are joined. Inside each overlap the join sits at the end of a sentence the earlier chunk heard whole. A segment touching a chunk edge is not trusted on that side. Text heard twice is kept once.

### Stage store

`engine/stages.py`, in its own SQLite file (`stages.sqlite3` in the state folder, WAL mode), separate from the analysis cache and from Studio's database.

| State | Meaning | Leaves it by |
| --- | --- | --- |
| pending | Declared, not started, or reset | A claim, once its dependencies are completed |
| running | Claimed by one process, which reports progress | Completion, failure, cancellation, or recovery |
| completed | Result stored | Invalidation only |
| failed | Raised an error. Attempts counted, message kept | A retry, until the attempt limit, then it is given up |
| cancelled | Its run was asked to stop | A later run that declares it again |

- **Identity.** A stage's key is a fingerprint of the source revision, its kind, its settings, its interval and the keys it depends on. The output has a separate SHA-256 fingerprint. Two runs that declare the same inputs share one stage.
- **Source revision.** A local file is identified by its content hash. A replaced file gives new keys and reuses nothing.
- **Atomic completion.** The result, its fingerprint, the fingerprints of everything it read and the state change are one statement, accepted only from the process that holds the claim.
- **Invalidation.** Explicit, with a reason, and it cascades to every stage that read the result. A completed stage is also reset when something it read has since produced a different output. Dependencies found while running (a transcript learns its chunk keys late) are recorded and invalidate it the same way.
- **Recovery.** A running stage whose process is gone, or whose lease of 120 s ran out, returns to pending when any run next declares work. The next run claims it. Completed stages are returned, not run.
- **Concurrency.** A claim is one transaction. A second job on the same source waits for the first and takes its result.
- **Budget.** `Store.schedule` reads stored states and costs and returns what fits a token, request and YouTube-second budget. Local stages cost nothing. No provider stage exists yet.
- **Diagnostics.** `Store.status(run)` gives each stage's state, progress, attempts, message, seconds and interval, the counts, and the intervals failed stages left unread.

Cache identities:

| Stage | Key depends on |
| --- | --- |
| `silence` | Source hash, detection settings |
| `transcript-chunk` | Source hash, model, language, interval, the silence stage |
| `transcript` | Source hash (or video ID for imports), route, language, and the subtitle file hash, video ID, or model with chunk size and overlap |

Prepared for and not built: transcript discovery, chunk analysis, global ranking, selective verification and rendering as stages.

### Temporary files and limits

`engine/workspace.py`. A terminated process cannot delete its own folder, and on Windows the worker's stop is a hard kill. So every folder made here holds a marker naming its owner (process number and start time), and a sweep removes folders whose owner has gone. The sweep runs when a folder is created, when the Studio worker starts, and after the worker stops a job. A folder is removed only if it sits directly in the temporary root, is named `clipr-…`, is not a link, and holds a valid marker for a process that no longer runs. Unmarked folders and folders of live processes are never touched.

| Case | Result |
| --- | --- |
| Success, decode failure, recogniser failure, cancellation | Folder removed before the call returns |
| Process killed (worker stop or interruption) | Folder removed by the next sweep |

The folder left by the earlier test (`clipr-shots-j7o2gnb8`, 2.9 MB) was removed after checking its name, its three expected files, its age and that no process was using it. 54 other unmarked `clipr-*` folders from earlier test sessions were left alone (LFA-012). The render path is unchanged and still uses its own folders (LFA-012).

| Limit | Variable | Default |
| --- | --- | --- |
| Longest local source | `CLIPR_LOCAL_MAX_SECONDS` | 14,400 s |
| Chunk length and overlap | `CLIPR_TRANSCRIPT_CHUNK_SECONDS`, `CLIPR_TRANSCRIPT_OVERLAP_SECONDS` | 600 s, 15 s |
| One media step | `CLIPR_LOCAL_STEP_TIMEOUT_SECONDS` | 1,800 s |
| Temporary space for one step | `CLIPR_LOCAL_MAX_TEMP_BYTES` | 1 GiB |
| Free disk kept | `CLIPR_LOCAL_MIN_FREE_BYTES` | 512 MiB |
| Memory of the process and its children | `CLIPR_LOCAL_MAX_MEMORY_BYTES` | 4 GiB, checked between chunks |
| Temporary root | `CLIPR_TEMP_DIR` | System temporary directory |

These apply to the transcript stage. The local-source limit is separate from the production analysis limit, which is unchanged.

### Measured

Development laptop, CPU only. The four-hour source is synthetic sound, a 0.4 s tone every 7.3 s, and the recogniser is a stand-in that finds tones by loudness. **This measures timing, chunking, recovery and cleanup. It says nothing about speech recognition.** Script: `storage/validation/long-form/transcript_feasibility.py`.

| Measure | Result |
| --- | --- |
| Transcript of four hours | 12.6 s wall, 5.3 CPU seconds, 25 chunks, longest 599.5 s. Silence pass 2.5 s |
| Peak memory | 69 MiB, process and children |
| Peak temporary storage | 18.3 MiB, one chunk of sound. Nothing left afterwards |
| Stage store size | 655 KB. Transcript 341 KB |
| Timestamp mapping | 1,973 of 1,973 tones found once, including a partial one at the end. Start error 0.000 s on all 1,972 whole tones, also in the last third. The detector resolves 5 ms |
| Duplicates at chunk edges | 48 removed, none left |
| Reuse | 0.10 s for the whole call. Reading the stored transcript 0.005 s |
| Cancellation | 0.47 s from request to stop. Finished chunks kept, no file left. Resumed in 8.8 s with 2 chunks reused and 23 recognised, identical transcript |
| Killed process | 10 stages complete when killed, 19 MB folder left. Recovery of the two interrupted stages 0.009 s. Resumed in 6.2 s with 9 chunks reused and 16 recognised, identical transcript, folder swept |
| Imported subtitles, four hours, 4,800 mixed Malayalam cues | 0.26 s. Reuse 0.013 s. Reported as mixed, 55% Malayalam and 45% Latin letters |
| Stopped shot index (real, four-hour file) | 524 KB folder when stopped, removed by the sweep in 0.007 s. No process left |

Tests: 35 new (`tests/test_transcript.py` 18, `tests/test_stages.py` 10, `tests/test_workspace.py` 7). 179 of 179 backend.

### Real speech

December 5, 2026, after the approved installation of `faster-whisper` and Whisper Small multilingual (LFA-010). Full record: [MULTILINGUAL_TRANSCRIPTION.md](MULTILINGUAL_TRANSCRIPTION.md).

| Check on a real recording of 2 h 9 min, twelve speakers, English | Result |
| --- | --- |
| One transcript | 2,474 segments, 22,095 words with measured timings, coverage 0.0 to 7,744.1 s, nothing unread |
| Accuracy against the official transcript | 6.5% word error, 4.4% character error |
| Chunk joins | 14 chunks, 13 joins, 77 duplicates removed, 0 repeated runs left, 0 out-of-order segments |
| Absolute times late in the source | Excerpts recognised alone at 50, 90, 117 and 127 minutes agree with the whole-source words: median 0.00 s, at least 95% within 100 ms |
| Recognition time | 0.34 of real time on four threads: about 43 minutes for the source |
| Peak memory and temporary storage | 929 MiB and 18.3 MiB. Nothing left |
| Cancellation | 1.1 s from request to exit. Finished chunks kept |
| Killed process | 4 chunks complete when killed. The next run reused them, recognised the other 10 and swept the 19.2 MB folder |
| Reuse | 0.35 s |

Two defects were found and fixed: stopping a process tree did not wait for it to exit, so recovery straight after a kill released nothing, and a recording with no speech raised an error instead of giving an empty transcript.

**Malayalam fails with this model**: 99% word and character error on read sentences, with output that is not Malayalam script. The pipeline was ruled out. Long-form Malayalam therefore has no local route until CAP-012 chooses a recogniser.

### Discovery over the transcript

December 6, 2026. `engine/highlights.py` reads the transcript in overlapping 30-minute windows, takes nominations as row identifiers, and ranks them for the whole source (LFA-002, EDT-007 and EDT-006, in progress). Each window is a stage, so a stopped run resumes without repeating a request. Verified offline on the two-hour recording with a rule in place of the model. No live request has been made. [TRANSCRIPT_HIGHLIGHTS.md](TRANSCRIPT_HIGHLIGHTS.md)

### Not verified

- **Malayalam, mixed speech and podcasts.** Real recognition is verified on English only. Malayalam fails with the installed model (CAP-012). No mixed-language or podcast recording with a reference exists (EVL-011). [MULTILINGUAL_TRANSCRIPTION.md](MULTILINGUAL_TRANSCRIPTION.md)
- **Owner captions through the API.** Tested with a stand-in response. The live route is CAP-006.
- **Provider stages.** None exists. "Repeats no provider request" is shown for local stages only.
- **Studio.** The worker does not run stages and Studio shows no stage progress (LFA-009).
- **Real long media beyond one recording.** One public-domain recording of 2 h 9 min is measured. Nothing longer, and no long Malayalam source. Hashing a multi-gigabyte file on every call was not timed.

## Blockers

Updated December 5 after the foundation and the speech benchmark.

1. **Local recognition works for English only.** The library and Whisper Small multilingual are installed (LFA-010, completed) and a two-hour English source is transcribed at 6.5% word error (LFA-001, completed).
2. **Malayalam recognition fails** with the approved model: 99% error (CAP-004, CAP-012). The podcast and vlog targets both need it. A comparison of other recognisers is proposed and needs approval. [MULTILINGUAL_TRANSCRIPTION.md](MULTILINGUAL_TRANSCRIPTION.md)#proposed-comparative-benchmark
3. **Reservation rules.** The whole-source reservation per window (PRV-006) makes verification on long sources unaffordable, and the byte-based transcript estimate turns one Malayalam request into several.
4. **Unknown provider accounting** for bounded windows. One approved measurement would settle it.
5. **The stage store is not wired in.** It exists and recovers local stages (LFA-003). The Studio worker and analysis do not use it yet (LFA-009).
6. **Timestamp faults stay open** (EVD-009, EVD-024, BUG-002). The design avoids provider absolute times where it can. It does not fix them.
7. **Authorised long media.** One public-domain English recording over two hours is in the fixtures. No long Malayalam source and no podcast.
8. **Worker ceilings** (PLT-003) are absent for analysis and rendering. The transcript stage has its own limits, and the shot index no longer leaves its folder (LFA-008, completed).

## Smallest implementation sequence

Podcasts first:

| Step | Task | Work | Provider |
| --- | --- | --- | --- |
| 1 | LFA-001 | Whole-source transcript: supplied file, authorised captions, or resumable local recognition on an authorised file. **Built, in progress:** real recognition waits on LFA-010 | None |
| 2 | LFA-004 | Token estimate from a token count instead of bytes, and one measurement of what a bounded window is charged | One approved measurement |
| 3 | LFA-003 | Stage store, budget enforcement and continuation in the worker. **Built, in progress:** the worker integration is LFA-009 | None |
| 4 | LFA-002 | Chunked transcript discovery and global ranking on top of EDT-007 and EDT-006 | Text requests |
| 5 | LFA-005 | Raise the duration limits for the transcript route, with export from a long local file checked | None |
| 6 | LFA-006 | Selective audiovisual verification within a fixed budget | Short windows |

Then lifestyle vlogs:

| Step | Task | Work |
| --- | --- | --- |
| 7 | LFA-007 | Per-shot local signals, the labelled-frame survey (EVD-021), coverage-driven verification with a reserved share for uncovered and late intervals |
| 8 | EDT-001, EDT-002 | Story assembly from verified evidence, then the vlog validation |

Steps 1 and 3 need no provider and no approval. The limits are raised only at step 5, after the stages beneath them are measured.

## Studio readiness for sources over 60 minutes

December 6, 2026, late. An audit of the code as it stands, and a proposal. **No limit was changed.** Task LFA-005.

### What stops a long source today

The 60-minute limit is four separate literals, not one setting, and no test pins any of them.

| Where | Condition | Guards | When exceeded |
| --- | --- | --- | --- |
| `apps/web/app/studio.tsx:631` | `seconds<=3600` | The new-project form | A message in the form; nothing is sent |
| `studio/api.py:81` | `duration: float = Field(gt=0,le=3600)` | **Every project, whatever route it will use** | HTTP 422 |
| `engine/media.py:92` | `CLIPR_MAX_SECONDS`, default 3600 | Any local file: upload check, caption placement, **and every export** | "Unsupported video duration" |
| `engine/youtube.py:587` | `args.duration<=3600` | `engine youtube`: native video, and its transcript and hybrid modes | Refused before any request |
| `studio/api.py:314`, `engine/media.py:84` | `CLIPR_MAX_BYTES`, default 2 GiB | An uploaded source | HTTP 422. A long 1080p file can exceed it before it exceeds any duration |

The transcript route itself is ready for more: `engine transcript` allows `CLIPR_LOCAL_MAX_SECONDS`, default four hours (`engine/workspace.py:38`), and `engine/highlights.py` has no duration check. Studio's transcript job never looks at duration again after project creation. So for that route the only blockers are the first three rows above.

### The limits, by kind

**Provider input.**

- One request may reserve at most 200,000 tokens (250,000 a minute at a 0.8 margin, `engine/router.json`). Above that the request fails outright; it is not deferred (`engine/routing.py:128`).
- Native video reserves 53 tokens a source second at low resolution, so one whole-video request stops fitting at about 62 minutes. That is where the 60-minute figure comes from, and it applies to native video only.
- YouTube time: 23,040 s a day after the margin, and each native request reserves the whole source (PRV-006).
- The transcript route sends text windows of at most 30 minutes of speech or 60,000 characters. The largest measured was 15,798 input tokens. The 60,000 is counted in characters: for Malayalam, at three bytes a character and a token reserved per byte, a full window would reserve about 180,000 tokens, close to the ceiling. Unmeasured.

**Local transcription.**

- 600 s chunks with 15 s overlap, each a stored stage tried up to three times, two threads, CPU.
- Measured: 0.34 times real time on the 66-minute podcast and 1.02 GB peak memory; 2 h 9 min in 14 chunks earlier.
- Studio has a local English model only. Malayalam has no adopted model (CAP-012).
- **A YouTube project needs local audio or captions.** SRC-001 adds an explicit rights-confirmed source download; the earlier upload, subtitle-file and owner-caption paths remain available. See [Studio download limits](STUDIO.md#download-an-authorised-youtube-source-src-001).

**Resource safeguards.**

- In the transcript stage: free disk (512 MiB and the chunk's size), memory (4 GiB), temporary space (1 GiB), a 30-minute step timeout, checked before each chunk.
- Elsewhere: each FFmpeg step times out after 900 s. There is no overall job time limit and no disk or memory check outside the transcript stage (PLT-003).
- One worker, one job of a kind per project.

**Recovery and cancellation.**

- The transcript job is two commands with their own run ids. Finished chunks and windows are kept in the stage store. After a worker restart the job goes back to the queue and resumes; analysis and render jobs are marked failed instead.
- Cancel kills the process tree and sweeps temporary files. A quota deferral reschedules the job. A run sends at most `CLIPR_STUDIO_HIGHLIGHT_REQUESTS` requests, default 8, then continues a minute later: a cap per run, not per job.
- **Gap, new (LFA-013):** a stage that has failed its allowed attempts is abandoned for good (`engine/stages.py:226`), and nothing in Studio resets it. A chunk that keeps failing makes every retry of the job fail, and Studio never passes `--allow-partial`. Seen on the command line in the podcast experiment: the window that got a 503 with one attempt allowed will not be tried again until its stage is invalidated.
- Sandbox verified with saved answers. A live resume in Studio has not been run (LFA-009).

**Export.** Every export probes the source, so a file over 60 minutes cannot be exported at all today, whatever route found the clip. Clips themselves are capped at 180 s in Studio. A clip from the last hour of a long file has never been exported (LFA-005's own criterion).

### Proposal: one limit per route

Replace the four literals with one table that each layer reads, so a project is checked against the route it will actually use.

| Route | Proposed limit | Why | Enforced |
| --- | --- | --- | --- |
| Native whole-video analysis | 60 minutes, unchanged | 53 tokens a second against 200,000 a request. A 59-minute request has never succeeded | Before any request, as now |
| Transcript highlights, English | 4 hours, the engine's existing local limit | Measured to 2 h 9 min. About 82 minutes of recognition for four hours at the measured speed | At job start: duration, free disk for the audio, and a time estimate shown before the owner confirms |
| Transcript highlights, other languages | 60 minutes, unchanged | No adopted recogniser, reservation unmeasured for non-Latin scripts (CAP-012, LFA-004) | Raised per language only after it is measured |
| Local file probe and export | 4 hours | Export must follow whatever the analysis route accepts. Seeking near the end of a long file is untested | After the export test below |
| Upload size | Unchanged at 2 GiB for now | Changing it is a disk-space decision. A long source can be supplied at 720p or lower | Message says size, not duration, is the cause |
| Clip length | Unchanged | A separate question, raised by the podcast experiment | — |

Project creation would accept up to the largest limit, and offering native analysis on a project over 60 minutes would be refused with the reason, where the route is chosen.

### Before any limit is raised

1. ~~Export a clip from the last hour of a local file of two hours or more and check its timing against the source (LFA-005).~~ Done by engine command on December 6: [below](#export-from-a-source-over-an-hour-december-6). Not yet from Studio.
2. ~~Reset abandoned stages from Studio's retry, and decide whether a partial transcript may go on (LFA-013).~~ Built and verified offline on December 6: [below](#recovering-a-failed-stage-december-6). The running Studio needs a restart to have it.
3. A live resume of the transcript job in Studio across a worker restart (LFA-009). It sends requests, so it needs approval.
4. ~~Tests that pin each limit, since none exists.~~ `tests/test_duration_limits.py`, December 6.
5. A stated time estimate before a long transcription starts, and a job ceiling (PLT-003).

None of this needs a provider request except step 3.

## Recovering a failed stage, December 6

LFA-013. No provider request was made: every test uses saved answers or a stand-in that fails on purpose.

A stage that has used its attempts is still left alone by default. What is new is one explicit way back.

| Piece | What it does |
| --- | --- |
| `Store.reopen(keys)` | Puts a **failed** stage back to pending with its attempts cleared, and counts the retry in a new `retries` column. A finished, running or pending stage is not touched. An older store gains the column when opened. |
| `engine highlights --retry-failed`, `engine transcript --retry-failed` | Reopen the failed windows, or the failed chunks and silence pass, of this run's own stage keys before the run starts. |
| Studio **Retry** | On a transcript-highlights job, passes `--retry-failed` to each of the two commands once. The grant is a marker file in the job folder, so a worker restart, a cancel or a quota wait in the middle does not grant it a second time. Also offered on a completed job whose answer has unread parts. |
| Studio **Continue without failed parts** | Passes `--allow-partial` to the transcript command, so highlights are found on what was recognised. Never chosen by default. |

What the tests hold it to (`tests/test_stages.py`, `test_highlights.py`, `test_transcript.py`, `test_studio.py`):

- **Completed windows are preserved.** A retry sends only the failed window; the answered ones come from the store and the request count shows it.
- **Retry only when authorised.** Without the flag an abandoned window is reported as abandoned and nothing is sent.
- **No duplicate request.** A window another worker is holding is not sent by a second one, with or without the flag, and a reopened window is claimed through the same lease as any other.
- **Quota accounting holds.** A reopened window goes through the same reservation and the same per-run request cap; a quota refusal defers it instead of spending an attempt.
- **Restart, cancellation, recovery.** The grant is spent once used: running the same job again, which is what a worker restart or a quota wait does, sends nothing more. Cancelling a job and continuing it after a worker restart were already covered by the Studio tests and still pass.
- **The message names the part.** A failed transcript chunk gives its time range; a finished job gives the unread windows with theirs.

Not verified: the two buttons in a browser (they are not in the regression suite), and anything against the live provider. The Studio that was running through this sprint was not restarted, so it has the old behaviour until the owner approves a restart.

## Export from a source over an hour, December 6

LFA-005. Production limits are unchanged. `tests/long_source_export_study.py` runs the ordinary `engine process` command with `CLIPR_MAX_SECONDS` raised for that one subprocess.

**Source.** No authorised camera recording over an hour was on disk. The two authorised recordings over an hour are audio only (the court argument, 2 h 9 min, and the NASA episode, 66 min). The test source is the court audio under a generated picture, 640×360 at 15 frames a second, with the source time and frame number burned into every frame, so a frame of an export can be read for where it came from. It is a real long file with real speech. It is not a camera recording: nothing here tests framing, a variable frame rate, or a phone's container.

| Case | Source interval, s | Exported | Sound against source | Wall, CPU | Peak memory | Temporary files |
| --- | --- | --- | --- | --- | --- | --- |
| Highlight in the last minutes, captions, normalised | 7,595 to 7,625 | 30.0 s video, 30.0 s audio | 0 ms | 9.7 s, 21 s | 243 MB | 0.9 MB |
| Highlight at 80%, source level, no captions | 6,196 to 6,216 | 20.0 s, 20.0 s | 0 ms | 5.3 s, 13 s | 203 MB | 0.4 MB |
| Story from the start, the middle and the end | 300 to 308, 3,873 to 3,881, 7,505 to 7,513 | 24.0 s, 24.0 s | 0, 0, 0 ms | 10.8 s, 20 s | 449 MB | 0.8 MB |

- **Source-relative timestamps.** Sound offset is the lag of the export's loudness envelope against the source at the planned time, to the millisecond. Two frames were read by eye: 01:04:34.000 one second into the cut planned at 3,873 s, and 02:05:06.000 one second into the cut planned at 7,505 s. A story's caption cues are kept in source time and a single clip's in clip time; both carried the right source seconds.
- **Audio.** Audio and video streams start together and are the same length in all three. The normalised highlight measured -17.2 LUFS and -2.4 dBFS, outside the gate. The exporter said so itself (AUD-005).
- **Captions.** From a subtitle file written out of the transcript, one cue per transcript segment. 30 of 37 cues held only words the transcript has within a second of the cue's source time. The misses are at cut starts, where a cue that began before the cut is shown whole (CAP-014), and inside long cues, whose words are spread evenly because a subtitle file has no word times. This is a check of timing against the source, not a caption accuracy figure.
- **Cost.** Time and memory do not grow with the distance into the file: the last-minutes case costs the same as a clip of that length anywhere. The job folder never held more than 1 MB besides the export.
- **Preview and trimming.** Studio refuses the source, so its editors could not be opened on it. `tests/long_source_preview_check.py` checks what they rely on instead: headless Chrome, one `<video>` fed by the same kind of file response as Studio's source route, moved with `currentTime`. Length known without reading the file (7,745 s); seek to 300 s in 437 ms, to 3,873 s in 23 ms, to 7,505 s in 20 ms; play continued from each. The trim handles and the timeline were **not** tested on a long source. The regression suite tests them on a 60 s fixture, and their arithmetic has no term in the source length, which is an argument and not a measurement.
- **Stories across distant intervals.** The three-cut story above, and four assembled podcast stories of three to five cuts ([NARRATIVE_ASSEMBLY.md](NARRATIVE_ASSEMBLY.md#export-check)).

**Limits pinned.** `tests/test_duration_limits.py`: the local-media probe refuses over 3,600 s and obeys `CLIPR_MAX_SECONDS`; the YouTube route refuses before any request; the transcript route's own limit is four hours and the highlight stage has none; the Studio API answers 422 over 3,600 s and refuses a longer upload; the web form's literal is 3,600.

Still open before a limit is raised: the same from Studio, on a camera recording; steps 3 and 5 above.
