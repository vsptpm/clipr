# Long-form analysis

December 5, 2026. Audit, design and offline feasibility for sources longer than 60 minutes. **Nothing here is in production.** The duration limits are unchanged, no provider request was made, and the held-out vlog was not downloaded or analysed. [Why this matters](MALAYALAM_VLOG_BASELINE.md)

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

## Blockers

1. **No whole-source transcript route for most sources.** Third-party videos have no authorised captions, and local recognition runs only per exported clip. Transcript-first analysis has nothing to read until this exists.
2. **Malayalam recognition is unmeasured** (CAP-004). The podcast and vlog targets both need it.
3. **Reservation rules.** The whole-source reservation per window (PRV-006) makes verification on long sources unaffordable, and the byte-based transcript estimate turns one Malayalam request into several.
4. **Unknown provider accounting** for bounded windows. One approved measurement would settle it.
5. **No stage store.** Recovery after a partial failure does not exist.
6. **Timestamp faults stay open** (EVD-009, EVD-024, BUG-002). The design avoids provider absolute times where it can. It does not fix them.
7. **Authorised long media.** No rights-cleared source over an hour is in the fixtures.
8. **Worker ceilings** (PLT-003) are absent, and a cancelled shot index leaves its temporary folder.

## Smallest implementation sequence

Podcasts first:

| Step | Task | Work | Provider |
| --- | --- | --- | --- |
| 1 | LFA-001 | Whole-source transcript: supplied file, authorised captions, or resumable local recognition on an authorised file | None |
| 2 | LFA-004 | Token estimate from a token count instead of bytes, and one measurement of what a bounded window is charged | One approved measurement |
| 3 | LFA-003 | Stage store, budget enforcement and continuation in the worker | None |
| 4 | LFA-002 | Chunked transcript discovery and global ranking on top of EDT-007 and EDT-006 | Text requests |
| 5 | LFA-005 | Raise the duration limits for the transcript route, with export from a long local file checked | None |
| 6 | LFA-006 | Selective audiovisual verification within a fixed budget | Short windows |

Then lifestyle vlogs:

| Step | Task | Work |
| --- | --- | --- |
| 7 | LFA-007 | Per-shot local signals, the labelled-frame survey (EVD-021), coverage-driven verification with a reserved share for uncovered and late intervals |
| 8 | EDT-001, EDT-002 | Story assembly from verified evidence, then the vlog validation |

Steps 1 and 3 need no provider and no approval. The limits are raised only at step 5, after the stages beneath them are measured.
