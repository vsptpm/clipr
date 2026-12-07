# Windows personal alpha

## Rollout

On December 7, 2026, the owner accepted Sprint 7's 18.6 minutes of recognition per source hour for a personal alpha. The [MVP target](MVP_RELEASE_PLAN.md#acceptance-criteria) stays at ten minutes. It remains unmet.

Sprint 7 commit `d51f215` was pushed before the rollout. The local configuration enables `CLIPR_LONG_FORM=1`. English transcript projects and local media can run up to 240 minutes. Native YouTube video analysis and other-language Studio projects retain their 60-minute limits. The Studio setup, project and analysis confirmation estimate roughly 20–30 minutes of local recognition per hour for a first pass. Subtitles and a compatible cached transcript can avoid that work. Resource caps and the local worker's safeguards remain in place.

The existing launcher was restarted after confirming no queued, running or cancelling jobs. A SQLite write lock kept new jobs from entering during shutdown. The eight projects, 13 clips and 29 terminal jobs had identical row hashes before and after restart. SQLite quick and foreign-key checks passed. The API and frontend responded, and the worker heartbeat was active.

## Live experiment clearance

The approved budget for the first live attempt is three text requests with 36,700 reserved input tokens, a combined output limit of 1,500 tokens, zero retries and zero YouTube seconds. It applies only after the specific transcript is cleared for the intended processing.

The cached Mercatus transcript identified by SHA-256 `7bd39e9c31e7f930f3909917e73168ba1a811dc54752f64fc879824e2779a382` includes the audience section. The manifest records internal evaluation only and does not establish clearance for sending that transcript to an external provider. The local `.env` contains Gemini configuration. It contains no clearance entry or comment. The recording's CC BY attribution terms and Google's unpaid data use were checked separately. Google's terms describe product improvement and possible human review of input and output, and exclude sensitive, confidential and personal information from unpaid submissions. [Fixture and conditions](../examples/speaker-framing-fixtures.json) · [Wikimedia source](https://commons.wikimedia.org/wiki/File:Kareem_Abdul-Jabbar_with_Tyler_Cowen_at_the_Mercatus_Center,_February_2016.webm) · [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/legalcode) · [Gemini unpaid-service terms](https://aistudio.google.com/docs/terms#unpaid-services)

No transcript was sent and no Gemini request was made. A cleared exact payload and a Studio experiment run that enforces the fixed combined token budget are needed before execution. No live editorial relevance, standalone completeness, caption accuracy or independent framing score was measured.

The offline [Sprint 7 evidence](SPRINT_7.md#full-podcast-validation-and-release-decision) covers duration, source-time grounding, continuity, loudness and sample framing. The local review page at `storage/validation/personal-alpha-review/index.html` presents three existing technical exports with source intervals and a blank scoring sheet. Its recommendations are simulated. The page and media stay local.

## English recognition profile

The installed Whisper Small multilingual INT8 model processed the same 120-second court excerpt with word timestamps and the existing voice filter. FFmpeg extracted 16 kHz mono audio in 1.02 seconds. Profiling ran alongside isolated suite activity, with one run per setting. Timing differences against the saved court transcript measure agreement with previous recognition.

| CPU setting | Recognition wall time | CPU time | Word edits against 2-thread single run | P95 matched-word start shift |
| --- | ---: | ---: | ---: | ---: |
| 2 threads, single | 69.03 s | 111.08 s | 0 | 0 ms |
| 4 threads, single | 68.90 s | 212.52 s | 0 | 0 ms |
| 2 threads, batch size 2 | 58.02 s | 97.98 s | 13 | 70 ms |

The two-thread profile recorded 28.5 seconds in generation, 13.8 in encoding and 4.6 in alignment. About 21 seconds appeared in lock acquisition and needs attribution before drawing a finer-grained scheduling conclusion. Four threads produced the same words and timings but nearly doubled CPU time for this run. The batched path was about 16% faster by recognition wall time and changed text and timing. Neither became a default.

The full podcast's silence scan took 4.98 seconds. Its completed recogniser stage held 1,282 segments and 849 sentence rows. The isolated Studio reused that exact cache in about 1 second of transcript-stage time, including source identification. That is the largest measured improvement for repeated work. Future speed comparisons need a quiet machine, independent reference words and timestamps, and separate accounting for engine work and machine load. [Windows owner guide](PODCAST_STUDIO.md)

## Verification

At `9518152`, all 294 backend tests, 141 isolated browser checks, TypeScript, and the Next.js production build passed. The browser verified the 80–120-minute estimate on a four-hour local project. Both the sandbox and live ledger recorded zero new Gemini calls. The live ledger remained at 105 calls, 676,400 metered input tokens and 35,277 output tokens. The local review page's three video files were probed and the ratings were verified blank. Raw profiling data is in `storage/validation/alpha-profile/`.
