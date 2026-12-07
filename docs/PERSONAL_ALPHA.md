# Windows personal alpha

## Rollout

On December 7, 2026, the owner accepted Sprint 7's 18.6 minutes of recognition per source hour for a personal alpha. The [MVP target](MVP_RELEASE_PLAN.md#acceptance-criteria) stays at ten minutes. It remains unmet.

Sprint 7 commit `d51f215` was pushed before the rollout. The local configuration enables `CLIPR_LONG_FORM=1`. English transcript projects and local media can run up to 240 minutes. Native YouTube video analysis and other-language Studio projects retain their 60-minute limits. The Studio setup, project and analysis confirmation estimate roughly 20–30 minutes of local recognition per hour for a first pass. Subtitles and a compatible cached transcript can avoid that work. Resource caps and the local worker's safeguards remain in place.

The existing launcher was restarted after confirming no queued, running or cancelling jobs. A SQLite write lock kept new jobs from entering during shutdown. The eight projects, 13 clips and 29 terminal jobs had identical row hashes before and after restart. SQLite quick and foreign-key checks passed. The API and frontend responded, and the worker heartbeat was active.

## Cancelled Mercatus experiment

The owner cancelled the Mercatus experiment on December 7. The proposed three text requests were never queued, and the budget is closed. No new provider requests are approved. Retain the recording and transcript for permitted local evaluation.

The cached Mercatus transcript identified by SHA-256 `7bd39e9c31e7f930f3909917e73168ba1a811dc54752f64fc879824e2779a382` includes the audience section. The manifest records internal evaluation only and does not establish clearance for sending that transcript to an external provider. The local `.env` contains Gemini configuration. It contains no clearance entry or comment. The recording's CC BY attribution terms and Google's unpaid data use were checked separately. Google's terms describe product improvement and possible human review of input and output, and exclude sensitive, confidential and personal information from unpaid submissions. [Fixture and conditions](../examples/speaker-framing-fixtures.json) · [Wikimedia source](https://commons.wikimedia.org/wiki/File:Kareem_Abdul-Jabbar_with_Tyler_Cowen_at_the_Mercatus_Center,_February_2016.webm) · [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/legalcode) · [Gemini unpaid-service terms](https://aistudio.google.com/docs/terms#unpaid-services)

No transcript was sent and no Gemini request was made. For a future experiment, use a user-owned or explicitly authorised podcast, verify that clearance includes the exact text and all speakers, and obtain separate provider approval. Live editorial relevance, standalone completeness, caption accuracy and independent framing scores remain unmeasured.

Studio has a **Build local transcript** action with a local JSON download. The Gemini action requires a separate check confirming external-processing rights. The worker checks consent and asset identity before the provider stage. Studio blocks native analysis and live transcript highlights for the known publication ID. The transcript highlights worker also blocks the original and converted media hashes and the exact cached transcript row fingerprint. Transformed copies and excerpts remain subject to the same local-only restriction and may have different hashes. These controls are active on build `bc8bb74`.

## Approved Studio restart

On December 7 the owner approved restarting on `bc8bb74`. The pre-shutdown database lock confirmed no queued, running or cancelling jobs. The launcher rebuilt the production frontend and brought up the API, frontend and worker. SQLite integrity and foreign-key checks passed. All snapshotted tables matched before shutdown, after startup and after cleaning up the smoke test. The idle snapshot contained seven projects, eight clips, seven asset records and 27 terminal jobs.

The live smoke test served the new controls, accepted a synthetic four-hour English project, and refused English beyond four hours and Malayalam beyond 60 minutes. Studio refused transcript highlights without external-processing consent and refused both native and transcript Gemini routes for the known Mercatus source ID. The worker built and served a timed JSON transcript from synthetic SRT without entering the highlights stage. The native limit stayed at 60 minutes. Recognition defaults and provider safeguards were preserved. The temporary projects were removed. The usage ledger stayed at 105 calls, 676,400 input tokens, 35,277 output tokens and 27,679.981 video seconds.

The offline [Sprint 7 evidence](SPRINT_7.md#full-podcast-validation-and-release-decision) covers duration, source-time grounding, continuity, loudness and sample framing. The local review page at `storage/validation/personal-alpha-review/index.html` presents three existing technical exports with source intervals and a blank scoring sheet. Its recommendations are simulated. The page and media stay local.

## English recognition profile

The installed Whisper Small multilingual INT8 model processed the same 120-second court excerpt with word timestamps and the existing voice filter. FFmpeg extracted 16 kHz mono audio in 1.02 seconds. Profiling ran alongside isolated suite activity, with one run per setting. Timing differences against the saved court transcript measure agreement with previous recognition.

| CPU setting | Recognition wall time | CPU time | Word edits against 2-thread single run | P95 matched-word start shift |
| --- | ---: | ---: | ---: | ---: |
| 2 threads, single | 69.03 s | 111.08 s | 0 | 0 ms |
| 4 threads, single | 68.90 s | 212.52 s | 0 | 0 ms |
| 2 threads, batch size 2 | 58.02 s | 97.98 s | 13 | 70 ms |

The two-thread profile recorded 28.5 seconds in generation, 13.8 in encoding and 4.6 in alignment. About 21 seconds appeared in lock acquisition and needs attribution before drawing a finer-grained scheduling conclusion. Four threads produced the same words and timings but nearly doubled CPU time for this run. The batched path was about 16% faster by recognition wall time and changed text and timing. Neither became a default.

The full podcast's silence scan took 4.98 seconds. Its completed recogniser stage held 1,282 segments and 849 sentence rows. The isolated Studio reused that exact cache in about 1 second of transcript-stage time, including source identification. That is the largest measured improvement for repeated work.

### Independent reference follow-up

The offline profiling helper ran the same installed model and VAD twice per setting, reversing setting order for the second pass. The clips were 55 seconds of AMI meeting audio and 37.98 seconds of FLEURS English read speech. Audio extraction took 95 and 90 ms respectively. Model load took 0.99–1.11 s per setting. Times below are medians, excluding model load and extraction.

| Configuration | AMI recognition wall / CPU | AMI WER | AMI matched word start / end median absolute error | FLEURS recognition wall / CPU | FLEURS WER |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2 threads, single | 8.04 / 15.63 s | 34.62% | 65 / 60 ms (70 words) | 7.05 / 13.73 s | 21.52% |
| 4 threads, single | 9.80 / 38.09 s | 34.62% | 65 / 60 ms (70 words) | 8.81 / 34.85 s | 21.52% |
| 2 threads, batch 2 | 6.45 / 12.69 s | 36.54% | 80 / 70 ms (67 words) | 6.27 / 12.38 s | 21.52% |

Four threads consumed roughly 2.4–2.5× the CPU and increased elapsed time. Batch size two cut elapsed time by about 20% on AMI and 11% on FLEURS. On AMI it added two word errors, matched three fewer words and increased the median timing error. Even the single-input AMI run had a 680 ms P90 start error. Conversational overlap affects AMI word-order scoring. FLEURS has human reference text and no independent word times in this fixture. Process RSS after individual decodes was 415–490 MiB in the reused process. Peak RSS was unmeasured in this follow-up.

Keep the present recognition settings. The findings identify encoding and generation as the main measured inference costs. Faster batching needs a larger independent accuracy and timing check before adoption. These short samples do not supersede the measured 18.6 minutes per source hour or satisfy the ten-minute target. Reproduce locally with `python -m tests.english_recognition_profile --output storage/validation/alpha-profile/references`. [Windows owner guide](PODCAST_STUDIO.md)

## Verification

The follow-up passed 296 backend tests, all 142 browser checks across the baseline run and the corrected transcript-suite rerun, TypeScript, and the isolated Next.js production build. The new browser check built and downloaded a local transcript while preserving the project's clip. The backend checks refused unconfirmed external processing and stopped restricted source material before the provider stage. Both browser runs recorded zero provider calls and zero video-input seconds. Live Studio remained healthy and idle with eight projects, 13 clips and 29 terminal jobs. SQLite quick and foreign-key checks passed. The shared Gemini ledger remained at 105 calls, 676,400 input tokens, 35,277 output tokens and 27,679.981 video seconds.

At `9518152`, all 294 backend tests, 141 isolated browser checks, TypeScript, and the Next.js production build passed. The browser verified the 80–120-minute estimate on a four-hour local project. Both the sandbox and live ledger recorded zero new Gemini calls. The live ledger remained at 105 calls, 676,400 metered input tokens and 35,277 output tokens. The local review page's three video files were probed and the ratings were verified blank. Raw profiling data is in `storage/validation/alpha-profile/`.
