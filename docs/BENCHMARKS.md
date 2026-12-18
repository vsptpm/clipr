# Benchmark record

## Music benchmark, Phase 0 · Eastern New Year Chicken Song, part 1 — December 18, 2026

M4 MacBook Air, 16 GB, FFmpeg 9.1, measured with `/usr/bin/time -l`. One export of 807 frames (26.9 s) from a 2880×2160 source, unchanged engine code. Evaluation only; no provider call. Full account and method: [MUSIC_BENCHMARK_PHASE0.md](MUSIC_BENCHMARK_PHASE0.md).

| Framing | Lead wholly in frame | Lyric words complete | Full-screen frames | Mean picture height | Plan + render | Peak memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Reference export, original | 99.7% | 0% | 100% | 100% | 4.1 s (hardware) | 377 MB |
| Reference export, refined | 99.9% | 100% | 55% | 85% | 12.1 s (hardware, Python) | 507 MB |
| Clipr Automatic (resolved to blurred whole picture) | 100% | 100% | 0% | 42% | 6.5 + 13.6 s | 336 MB |
| Clipr Follow one face | 97.1% | 44% | 26% | 57% | 3.3 + 15.1 s | 362 MB |
| Clipr Manual crop, centre | 99.3% | 0% | 100% | 100% | 15.4 s | 351 MB |
| Clipr Blurred background | 100% | 100% | 0% | 42% | 14.7 s | 338 MB |

| Crop-width prototype | libx264 veryfast, 2 threads | VideoToolbox | Peak memory | PSNR against the refined export |
| --- | ---: | ---: | ---: | ---: |
| Scale per frame and overlay | 13.2 s | 6.2 s | 586 MB | 37.3 dB (worst frame 30.6) |
| Zoom-and-pan on a canvas | 14.8 s | 8.4 s | 553 MB | 34.3 dB (worst frame 29.4) |
| One chain per state, joined | 14.6 s | 5.9 s | 1,049 MB | different framing |

Shot index on the source: 50.4 s for two passes; 16 of 20 hand-verified cuts in the range, none false. Tempo by autocorrelation in three bands: 142.86 bpm in each. Nothing was confirmed by listening and nothing was run on Windows.

## Sprint 22 · candidate fusion on the fitness vlog — December 11, 2026

The source was the owner's 49 m 52 s Malayalam fitness vlog (development data). The machine was an M4 MacBook Air, measured with `/usr/bin/time -l`. These runs are evaluation only and never part of the production route. [SPRINT_22.md](SPRINT_22.md)

| Run | Audio evidence | density-v1 | editorial-v1 | Fusion | Total | Peak memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Cached transcript, audio and selector results | cached | saved | saved | 0.58 s | 0.62 s | 34 MB |
| From the source, nothing cached | 11.6 s (loudness 50 ms + chunked YAMNet) | 0.27 s | 0.20 s | 0.56 s | 12.7 s | 1.10 GB |

The owner's measured download (53 s) and transcription (54 s) bring the whole route to about 2 minutes. That figure is a sum of parts, not an end-to-end Studio run. Coverage: 140 proposals made 69 stories; 23 of the 68 refined stories passed the gates, by third 10/5/8; the 5 picks fell 3/1/1 by third.

## Sprint 12 local multimodal measurements — December 10, 2026

MacBook Air M4, 16 GB; private Ollama 0.40.21 child; one model resident at a time; temperature 0. About 2.7–2.8 GB of swap was already in use before the runs; "swap added" is the change during a run. AI readings are the developer agent's, not human ratings. Details: [SPRINT_12.md](SPRINT_12.md).

| Run | Source | Time | Calls · prompt / output tokens | Peak resident / footprint | Min. available · swap added | Result |
| --- | --- | ---: | --- | --- | --- | --- |
| English moments v1, Qwen3-4B | NASA 418, 28 passages | 522 s | 38 · 24,030 / 9,632 | 3.29 / 0.80 GB | 3.78 GB · 0 | 1 clip (AI: complete) |
| English moments v2, Qwen3-4B | same, construction reused | 103 s | 16 · 7,671 / 2,475 | 3.27 / 0.77 GB | — · 0 | 2 clips (AI: 1 complete, 1 nearly) |
| Malayalam gloss + construct (invalid construct), Qwen3-4B | Paalukachal, 14 × 75 s | 616 s | 28 · 35,123 / 7,770 | 3.33 / 0.80 GB | 3.88 GB · 0 | glosses valid |
| Same, Gemma 3 4B | same | 415 s | 26 · 13,200 / 7,213 | 4.10 / 1.61 GB | 3.78 GB · 0 | 2 gloss aborts |
| Malayalam vlog policy, Gemma 3 4B | same | 427 s | 38 · 21,750 / 9,103 | 4.16 / 1.69 GB | 3.27 GB · 0 | 12 clips, 0 complete |
| Vision survey + verify, Qwen 3.5 2B | Paalukachal 958 s, 240 windows | 1,281 s (≈80 s per source min) | 360 · 185,730 / 31,678 | 2.38 / 1.11 GB | 4.56 GB · 0 | boil-over missed |
| Same, Gemma 3 4B | same | 3,474 s (≈218 s per source min) | 360 · 161,075 / 29,524 | 3.80 / 1.47 GB | 2.75 GB · 0 | boil-over missed |
| Vision survey, Qwen 3.5 2B (cancelled) | Singapore 841 s, 55 of 211 windows | 347 s | 55 answered · 38,225 / 6,965 | — | — | partial |
| YAMNet fp16 ONNX, CPU | Paalukachal / Singapore | 3.2 s / 3.0 s | — | 1.38 / 1.30 GB · 1.24 / 1.16 GB | — | 87 / 173 events, music only |

Reduced vision budgets (cached replay of the Paalukachal surveys, event recall against the full survey's own flags):

| Budget | Qwen 3.5 uniform / cues / hybrid | Gemma 3 uniform / cues / hybrid |
| ---: | --- | --- |
| 100% | 44/44 | 42/42 |
| 50% | 31 / 27 / 27 | 40 / 33 / 38 |
| 25% | 17 / 16 / 13 | 24 / 26 / 25 |
| 10% | 6 / 6 / 7 | 20 / 13 / 11 |


## Hybrid construction from saved Gemini nominations, NASA HWHAP 418 — December 10, 2026 (sprint 14)

`python tests/moments_hybrid.py --studio-job storage/validation/sprint12/editorial --output storage/validation/sprint14/hybrid/nasa-hybrid.json`. The 16 distinct Gemini nominations of December 6 (arm A and arm B), built by `engine.moments` under the podcast policy and checked by Qwen3-4B-2507 on the private Ollama 0.40.21. Music excluded. **No provider request.** Developer annotations are one developer's reading; no human rating.

| Limit | Recommended | Review | Rejected | Refused | Local calls | Prompt / output tokens | Time | Peak RSS |
| --- | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: |
| 60 s | 1 | 7 | 0 | 5 | 25 | 15,227 / 5,832 | 364 s | 3.25 GB |
| 90 s stories | 2 | 10 | 0 | 0 | 30 | 18,325 / 6,591 | 608 s | 3.24 GB |

Saved Gemini arms for comparison: arm A 8 clips of 31–55 s (annotated payoff kept in 1 of 3), arm B 8 moments of 80–150 s (7 of 8). [SPRINT_14.md](SPRINT_14.md)


## Local selector in live Studio, NASA HWHAP 418 — December 10, 2026

MacBook Air M4, 16 GB; Studio worker on Python 3.13.18; Ollama 0.40.21 private child; `qwen3:4b-instruct-2507-q4_K_M` (`85e4a5b7…`), context 4096, output 640, temperature 0, seed 7. Internal evaluation project `34b750b5…` from the public-domain transcript fixture (499 rows, 3,936 s). Evidence: `storage/validation/sprint11/studio-local/` (outside Git). Tools: `tests/studio_local_run.py`, `tests/studio_local_compare.py`.

| Measure | Result |
| --- | --- |
| Processing | 286 s in total: 77 s to 3 of 9 windows, then cancel; retry 209 s for the other 6 |
| Per window | 22.9–38.7 s |
| Cancel | 1.02 s to `cancelled`; model server gone at 1.03 s |
| Resume | 3 windows reused, 6 requests made |
| Memory | peak 3.53 GB resident and 0.92 GB footprint (worker tree); minimum available 4.24 GB; swap +0; pressure normal |
| GPU | Ollama reports 3,181,631,242 B, all GPU-resident |
| Tokens | 29,144 prompt, 3,341 output |
| Candidates | 36 of 36 valid; 5 of 5 clips; 7 duplicates merged; coverage 99.7% |
| Grounding | 5 of 5 on existing rows, padded −0.15 s/+0.25 s |
| Late source | 3 of 5 in the last third |
| Developer reading (not a rating) | 1 complete, 1 partial, 3 incomplete; model scores all 98 |

## Sprint 11 · Malayalam recognition, idle writes and concurrent memory · December 9, 2026

Development diagnostics on the owner's authorised vlog (`730ee996…`, 957.5 s); not the held-out EVL-006 source. No provider was called. [SPRINT_11.md](SPRINT_11.md)

<a id="local-editorial-selector"></a>**Local editorial selector** (EDT-013 stage 1, `tests/local_selector_benchmark.py`). NASA HWHAP 418: 499 rows, 65.6 min, both music intervals excluded. Settings: Ollama 0.40.21, `qwen3:4b-instruct-2507-q4_K_M`, context 4,096, temperature 0, seed 7, four picks per window, candidate wording with an ID `enum`. The Gemini figures are the saved December 6 answers; no request was made. Full table and developer reading: [SPRINT_11.md](SPRINT_11.md#phase-1--local-editorial-selector).

| Measure | Local, 60 s budget | Local, 90 s budget |
| --- | --- | --- |
| Windows, read first time | 9 of 9 | 11 of 11 |
| Valid candidates | 36 of 36 (0 refused) | 44 of 44 |
| Wall time, run 1 / run 2 (cache off) | 266 s / 327 s | 352 s / 366 s |
| Median per window, run 1 / run 2 | 29.4 s / 40.6 s | 32.4 s / 30.9 s |
| Cold model load | 0.52 s | 0.52 s |
| Prompt tokens per window (Ollama count; Clipr's estimate within 27) | 2,733–3,316 | 2,554–3,335 |
| Peak memory, Ollama defaults (prompt cache on) | footprint 4.9 GB, swap +3.1 GB, pressure warning | footprint 5.7 GB, swap +1.2 GB, pressure warning |
| Peak memory, `LLAMA_ARG_CACHE_RAM=0` | resident 3.18 GB, footprint 0.75 GB, swap +0, pressure normal | same |
| Cancellation 20 s into a run | stopped in 0.51 s / 0.97 s, runtime gone | — |
| Resume on the same store | 0 requests, 9 reused, same picks | 0 requests, 11 reused |
| Non-loopback sockets opened | none | none |
| Narrative-rule flags on recommendations | 3 of 5 | 2 of 5 |
| Agreement with a Gemini pick | 2 of 5 | 3 of 5 |
| Model's own scores | all 98 | 98 ×4, 97 |

**Uncached Sherpa recognition** (`tests/sherpa_recognition_profile.py`). Run on a new, empty stage store, so no transcript was reused. The OS file cache was warm, because the model had been read earlier in the evening. The model download was running in the background over the network.

| Measure | Result |
| --- | --- |
| End to end (`transcript.build`: probe, hash, decode, gate, recognise), cache miss | **17.6 s** for 957.5 s of audio, **0.018× real time**; 110 segments, 826.8 s of segment time, 10,487 characters |
| Cache hit on the same store | 0.086 s, identical segments (most of it is hashing the source) |
| Part by part | audio decode to 16 kHz PCM 0.48 s · speech gate 1.43 s · worker start (model load, warm cache) 0.30 s · recognition 13.1 s (0.0137× real time) |
| Speech coverage | 112 gated regions, 828.2 s of speech, 86.5% of the audio; all 112 regions produced text |
| Peak memory, end to end | 1.55 GB physical footprint (worker 1.21 GB, parent 0.35 GB), 1.48 GB resident; no swap growth; pressure normal |
| Silence and noise controls, 60 s each, through the gate | 0 characters for digital silence, pink noise, white noise and a 440 Hz tone |
| Same controls with the gate bypassed | 9–17 characters per minute, the same short fragment repeated in every window (for example `അി` on silence): the gate is what prevents silence hallucinations |

The 15.9 s figure from sprint 10 holds: 13.1 s of recognition, plus probing, hashing and decoding, gives 17.6 s end to end.

**Code switching** (`tests/malayalam_code_switch_probe.py`). Whisper Small language ID per speech region, using the December 6 router rule (probability ≥0.65 and margin ≥0.20). There is no reference, so this measures detection, not accuracy.

| Measure | Result |
| --- | --- |
| Routed Malayalam / English / uncertain | 85 regions, 777.2 s / **3 regions, 4.9 s** / 24 regions, 46.1 s |
| English regions | short exclamations ("Oh, thank you", "Bye guys"); Sherpa wrote them in Malayalam script or as a broken fragment |
| Uncertain regions | mostly under 1.5 s with guesses such as Korean, Japanese or Javanese, or Malayalam sentences carrying English loanwords (floor, apartment, washing machine, bathroom, gift) |
| Latin characters in Sherpa output | 0: every English word is written in Malayalam script |
| Cost | language ID 97.8 s on CPU for 112 regions (about 5× the Sherpa recognition time) |

**Idle Studio worker writes** (INF-011). Logical writes from `proc_pid_rusage`, read without touching the process.

| Measure | Result |
| --- | --- |
| Live idle worker, 20 s | 110 KB/s of logical writes (about 9.5 GB a day; macOS's advisory limit is 99 KB/s, and a disk-writes diagnostic was raised at 22:37) |
| Live idle worker after the fix, 60 s (December 10, after the approved restart) | 956 B/s logical writes, 0 B/s to disk (about 83 MB a day) |
| Per poll, simulated on a copy | new connection + schema + `BEGIN IMMEDIATE`: 49,377 B; new connection + schema only: 49,213 B; heartbeat touch: 0 B; one kept read connection: 246 B |

**Memory, workloads alone** (`tests/concurrency_probe.py`). Footprint is sampled every 2 s, so short peaks can be missed.

| Workload | Wall | Peak footprint | Peak resident | Lowest available | Swap growth |
| --- | ---: | ---: | ---: | ---: | ---: |
| Sherpa transcript of the vlog | 17.5 s | 1,485 MB | 1,413 MB | 4,467 MB | 0 |
| 58 s group-framed render | 14.0 s | 282 MB | 312 MB | 4,997 MB | 0 |
| Local selector, NASA 418 (prompt cache off) | 233.1 s | 828 MB | 3,343 MB | 4,888 MB | 0 |
| **All three at once** (each on its own store) | 266.4 s (Sherpa 39.2 s, render 28.7 s) | 2,616 MB | 4,904 MB | 4,717 MB | 0 |

## Sprint 10 · Sherpa on the M4 and group framing · December 9, 2026

Development diagnostic on the owner's vlog. This is not a benchmark set, and nothing here was independently rated. [SPRINT_10.md](SPRINT_10.md)

| Measure | Result |
| --- | --- |
| Sherpa INT8 Malayalam, whole vlog (957.5 s) | 15.9 s wall (0.017× real time), 1.1 GiB worker peak, 112 speech-region segments, 828 s of speech gated in |
| Shot index, whole 480p vlog | 9.3 s, cached; 18 cuts in 595–653 s |
| Group framing plan (58 s clip, YuNet at 4 fps) | 1.0–2.3 s; 5 of 19 shots cropped; 135 of 136 face samples contained; median face 8.5% → 9.2% of output height; maximum crop speed 0.058 source widths/s |
| Render, 58 s, 1080×1920, no captions | `fit` 13.2 s / 256 MiB child peak; group framing 14.8 s / 289 MiB (bare FFmpeg graph 12.8 s / 326 MiB) |
| End-to-end export with Sherpa captions and group framing | 19.4 s total, 17 cues, no warnings |
| Tokenizer fertility (EDT-013 stage 0), Malayalam vlog transcript | tokens/word: Qwen3 9.90, Qwen3.5 3.92, Gemma 4 2.43 (English NASA 418: 1.20–1.21); minutes per 4k window 3.1 / 6.9 / 9.8 |

## YouTube source acquisition · December 7, 2026

SRC-001: 309 backend tests passed in 48.293 s; 145 browser checks passed across the full existing-suite run and the corrected three-check downloader rerun. TypeScript, production build and dependency check passed. Acquisition mechanics use generated H.264/AAC footage and a fake downloader, plus a real sleeping subprocess for cancellation/retry; no YouTube media transfer was measured. Provider calls/reserved YouTube seconds stayed 0/0. Real throughput, format availability and platform-specific YouTube restrictions remain unverified until a particular source is authorised. [Behavior and limits](STUDIO.md#download-an-authorised-youtube-source-src-001).


## Sprint 8 · Apple Silicon migration · December 7, 2026

Native M4/macOS measurements and reproducible settings: [M4_BENCHMARKS.md](M4_BENCHMARKS.md). Three eight-second 1080×1920 encode runs: libx264 median 1.0662 s / VideoToolbox 1.2200 s; mean decoded SSIM 0.984668 / 0.985100; files 1.39 / 3.38 MB; zero measured sound-envelope lag and stream start offset. Hardware uses less sampled CPU but is slower and larger at these settings; defaults unchanged. Caption export median 1.3043 s; shot index median 0.1751 s. A late five-second export from four-hour generated media has equal stream durations and zero start offset. A five-minute mixed workload is contention evidence, not an isolated thermal result. Missing Windows models/fixtures prevent a matched recognition/face comparison. Fresh Mac and sandbox provider usage stays zero. Runtime/import checks do not count as model inference.


## Windows English recognition follow-up (December 7, 2026)

LFA-005. Two repeated offline runs per setting on human reference excerpts, with the existing Whisper Small multilingual INT8 and VAD. Batch size two reduced median model runtime by about 20% on the 55 s AMI meeting clip and 11% on 37.98 s of FLEURS. AMI WER rose from 34.62% to 36.54% and matched-word median start error from 65 to 80 ms. Four threads used about 2.4–2.5× the CPU and slowed both excerpts. Defaults were kept. The measured full-length 18.6 minutes per hour remains above the ten-minute target. The Mercatus live experiment was cancelled. [Settings, reference limitations and results](PERSONAL_ALPHA.md#independent-reference-follow-up)

## Sprint 7 · Full-length English Studio workflow

The 82-minute Mercatus source completed English speech recognition in 1,517.4 seconds with no unread intervals. An isolated Studio replay reused the transcript and three saved response windows. Late exports passed timing and loudness after correcting continuous audio duration. The 129-minute court source and generated four-hour boundary fixture also passed replay and late export. Simulated nominations and saved role comparisons are identified separately. [Sprint 7 measurements](SPRINT_7.md)

## Sprint 6 · Output reliability and narrative roles

The corrected late court highlight cleared its previous loudness warning. An additional FFmpeg study passed seven of seven sound-bearing exports after bounded correction, with zero measured envelope lag on both corrected cases. The controlled narrative trial used nine text requests, 4,603 input and 4,904 output tokens, and found four 90-second candidates for independent listening. The same responses yielded zero 60-second candidates. [Measurements and review instructions](SPRINT_6.md)

## Malayalam token timing and bilingual routing · local

On constructed mixed clips the hybrid reached 26.88% WER and 56/69 exact Latin words, at 2.391× real time. Sherpa alone was faster and more accurate on monolingual Malayalam at 0.102× real time and 22.09% WER. On 180 s of existing continuous Malayalam, twelve buffered chunks ran in 13.84 s with a 459 MiB Sherpa worker peak. The chunked and single-pass hypotheses disagreed by 35 word edits over the shared first 90 s. Independent word timing remains unmeasured. [All arms and resource results](MALAYALAM_HYBRID_RESEARCH.md)

## Speaker framing dry run · local

December 6, 2026, sprint 5. RFM-002, EVL-011. `python tests/speaker_framing_dry_run.py`, ten unannotated 60 s excerpts of the acquired Mercatus recording and six single shots, YuNet on CPU. A description of behaviour. No accuracy is measured.

| Excerpt | Source time | What it is | Detected cuts | Today's framing | Crop travel | Prototype: windows with a vote | Prototype changed the crop | Seconds: today, prototype |
| --- | --- | --- | ---: | --- | ---: | --- | --- | --- |
| e01 | 10:30 to 11:30 | close-up to other close-up | 4 | declined | 0.00 | 0 of 121 | no | 3.1, 11.2 |
| e02 | 12:04 to 13:04 | face loss | 3 | declined | 0.00 | 0 of 122 | no | 3.3, 8.7 |
| e03 | 21:33 to 22:33 | close-up to other close-up | 3 | declined | 0.00 | 0 of 120 | no | 3.2, 8.9 |
| e04 | 26:48 to 27:48 | small faces | 5 | declined | 0.00 | 0 of 121 | no | 3.4, 8.5 |
| e05 | 32:30 to 33:30 | camera cuts | 8 | declined | 0.00 | 0 of 123 | no | 3.5, 8.9 |
| e06 | 36:10 to 37:10 | small faces | 3 | declined | 0.00 | 0 of 121 | no | 3.3, 8.2 |
| e07 | 39:30 to 40:30 | camera cuts | 8 | declined | 0.00 | 0 of 123 | no | 3.3, 8.5 |
| e08 | 45:08 to 46:08 | small faces | 3 | declined | 0.00 | 0 of 121 | no | 3.2, 8.1 |
| e09 | 54:51 to 55:51 | close-up to other close-up | 3 | declined | 0.00 | 0 of 121 | no | 3.5, 9.2 |
| e10 | 57:45 to 58:45 | camera cuts | 9 | declined | 0.00 | 0 of 121 | no | 3.6, 10.0 |
| c1 | 42:23 to 43:23 | one close shot, no cut | 0 | 61 keyframes | 0.55 | 0 of 120 | no | 3.4, 9.6 |
| c2 | 43:54 to 44:54 | one close shot, no cut | 0 | 61 keyframes | 0.88 | 0 of 120 | no | 3.5, 9.9 |
| c3 | 46:47 to 47:47 | one close shot, no cut | 0 | 61 keyframes | 0.67 | 0 of 120 | no | 3.6, 9.5 |
| s1 | 27:04 to 27:31 | one wide shot, no cut | 0 | declined | 0.00 | 0 of 54 | no | 1.6, 3.8 |
| s2 | 36:22 to 36:58 | one wide shot, no cut | 0 | declined | 0.00 | 0 of 73 | no | 2.0, 4.7 |
| s3 | 45:15 to 45:59 | one wide shot, no cut | 0 | declined | 0.00 | 0 of 90 | no | 2.4, 6.0 |

Today's framing declined all 10 of ten 60 s excerpts that contain cuts ("Insufficient single-face coverage"), which leaves the export on its default framing; it tracked the face in 3 of three single close shots with no cut (crop travel 0.55 to 0.88 of the frame width) and declined 3 of three single wide shots. The speaker prototype cast 0 votes in 1,791 half-second windows and changed the crop on 0 of 16 runs. Framing a 60 s excerpt took 3.1 to 3.6 s today and 8.1 to 11.2 s with the prototype on. The scouting pass over all 4,897 s took 6 min 2 s. [PODCAST_VALIDATION_SOURCES.md](PODCAST_VALIDATION_SOURCES.md#acquired-candidate-1-december-6)

## Long-source export · local

December 6, 2026, sprint 5. LFA-005. `python tests/long_source_export_study.py`, FFmpeg 8.1.2, development laptop, CPU. Source: 7,745 s, 247 MB, the authorised court audio under a generated 640×360 picture with burned-in source time. Limits raised for the study's subprocess only.

| Case | Clip | Wall | CPU | Peak memory | Peak temporary | Sound offset |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Highlight ending 2 min before the end, captions, normalised | 30 s | 9.7 s | 21.0 s | 243 MB | 0.9 MB | 0 ms |
| Highlight at 80% of the source, source level | 20 s | 5.3 s | 12.8 s | 203 MB | 0.4 MB | 0 ms |
| Story: 8 s at 300 s, 3,873 s and 7,505 s | 24 s | 10.8 s | 20.4 s | 449 MB | 0.8 MB | 0, 0, 0 ms |
| Assembled podcast story, 3 cuts (NASA, 66 min) | 54 s | 9.8 s | 19.1 s | 290 MB | 1.4 MB | 0, 0, 2 ms |
| Assembled podcast story, 3 cuts | 54 s | 10.8 s | 22.0 s | 292 MB | 1.4 MB | 3, -10, -20 ms |
| Assembled podcast story, 5 cuts | 90 s | 19.5 s | 40.7 s | 393 MB | 2.3 MB | 11, 10, 2, 11, 4 ms |
| Assembled podcast story, 3 cuts | 86 s | 17.9 s | 39.4 s | 295 MB | 2.2 MB | 1, -17, -17 ms |

Memory is the peak resident set of the command and its children, sampled ten times a second, so short peaks can be missed. Headless Chrome seek on the same file: 437 ms to 300 s (first seek), 23 ms to 3,873 s, 20 ms to 7,505 s. Loudness outside the gate on two of the six normalised exports: -17.2 LUFS and -2.4 dBFS; -16.1 LUFS with -1.0 dBFS true peak (AUD-005). [LONG_FORM_ANALYSIS.md](LONG_FORM_ANALYSIS.md#export-from-a-source-over-an-hour-december-6)

## Narrative assembly · offline

December 6, 2026, sprint 5. EDT-012. No request. Nine saved range-wording nominations from the NASA episode, roles written by the developer. The roles check the mechanics and are not editorial evidence.

| | Annotated roles | Mechanical guess |
| --- | ---: | ---: |
| Stories inside 60 s | 5 of 9 | 7 of 9 |
| Stories inside 90 s | 9 of 9 | 8 of 9 |
| Must-stay rows of the annotation found | — | 0.33 mean |
| Constrained candidates holding every role of their moment | 0 of 3 | — |

[NARRATIVE_ASSEMBLY.md](NARRATIVE_ASSEMBLY.md)

## Sherpa Malayalam and frozen visual holdback · local

On 12 matched FLEURS Malayalam clips, Sherpa INT8 measured 5.68% CER, 22.09% WER, 0.102× real time and 513 MiB peak, against 7.88%, 32.56%, 1.671× and 1,932 MiB for Vegam. Both recognised 0/69 Latin-script reference words in three constructed mixed-language sequences. No forced alignment was run. [Sherpa pilot](SHERPA_MALAYALAM_PILOT.md)

On three new synthetic videos, the frozen visual enhancement fully covered 0/6, 4/6 and 5/6 events at budgets of two, four and six windows. The baseline covered 3/6, 3/6 and 5/6. The two-window failure shows that reserving the last eligible interval can miss all three earlier late quiet events. [Frozen visual holdback](VISUAL_PRIORITY_HOLDBACK.md)

## Opt-in framing and visual evidence priority · local

The speaker negative control rejected 478 invalid-region injections over 122 windows with zero accepted votes and zero false switches. Baseline and opt-in emitted identical crop paths, with 4.20 s and 5.60 s median wall time. The visual priority arm fully covered ten of ten annotated report-event pairs at four windows, up from three of ten in the frozen baseline. The two-window arm lost Food plating coverage in exchange for the finished dish. These are two distinct videos and seven saved reports. [Full comparisons, timings and Malayalam readiness](OPEN_SOURCE_PROTOTYPES.md)

## Open-source module probes · local

On a 60 s single-speaker sample with an intentionally invalid second region, OpenShorts reported 58 background votes and classified the pair as a conversation. Motion and audio windows differed in count (144 and 150). Chopify's 2 fps whole-range motion peaks missed both the Travel arch and the Food plating review windows. WhisperX's Malayalam alignment was audited in source, with no compatible installed runtime for measurement. These results were obtained without new provider calls. [Pinned sources, fixtures, settings and limitations](OPEN_SOURCE_RESEARCH.md)

## Transcript highlights · first podcast experiment · live

December 6, 2026, late. Six approved text requests on the NASA episode 418 transcript (499 rows, three windows), `gemini-3.1-flash-lite`, no retry, no YouTube time. Full account: [TRANSCRIPT_HIGHLIGHTS.md](TRANSCRIPT_HIGHLIGHTS.md#first-live-podcast-experiment).

| | Candidates (v3) | Row range (v2) |
| --- | ---: | ---: |
| Sent, answered | 3, 2 (one provider 503) | 3, 3 |
| Nominations inside 15 to 60 s | 8 of 8 | 0 of 9 |
| Nominated lengths | 31 to 55 s | 80 to 150 s |
| Recommendations | 5 | 0 |
| Input, output tokens | 22,513, 666 | 27,811, 884 |
| Reserved, answered requests | 34,688 | 33,978 |
| Bytes per input token | 2.69 to 2.70 | 2.53 to 2.72 |
| Seconds per request | 6.7 to 12.3 | 1.8 to 27.0 |

Ledger 89 calls, 495,198 and 26,624 before; 95 calls, 545,522 and 28,174 after. Editorial quality is not measured: no independent rating exists.

## Two-pass loudness normalisation · local

December 6, 2026, night. AUD-004. `python tests/loudness_study.py`, FFmpeg 8.1.2, every figure measured on the exported file with `ebur128=peak=true`. 20 s clips cut from two authorised fixtures and levelled by hand to make the cases. Gate: -16 LUFS within 1 LU, true peak at most -1.5 dBTP, audio and video starting within 45 ms.

| Case | Original export | Normalised export | In gate | Extra time |
| --- | ---: | ---: | --- | ---: |
| Quiet speech | -30.6 LUFS, -14.7 dBFS | -16.0 LUFS, -2.9 dBFS | yes | 0.9 s |
| Loud speech | -10.0, -0.1 | -16.1, -5.8 | yes | 1.1 s |
| Speech as recorded | -22.1, -5.5 | -16.0, -2.9 | yes | 1.2 s |
| Music | -10.0, -0.4 | -16.3, -6.6 | yes | 1.2 s |
| Level raised twelvefold mid-clip | -12.4, -0.2 | -16.1, -4.1 | yes | 0.9 s |
| Silence | -70.0 | left alone, reported as silent | not applicable | 0.9 s |
| Story of three cuts | -21.6, -7.3 | -16.0, -2.9 | yes | 2.3 s |
| Story of three cuts across the level jump | -12.2, -0.2 | -16.0, -3.6 | yes | 1.6 s |
| Quiet speech with the earlier one-pass filter | | -14.8, -1.4 | **no** | |

- Renders took 5.6 to 7.4 s without normalising, so the extra is 12% to 34%. Timed while a transcription job used the same processor.
- Audio and video streams start together and are equally long in every export (0.0 ms). The normalised sound is not shifted against the original: 0 ms lag at 1 ms resolution, envelope correlation 0.98 to 1.0, and 0.75 for the story across the jump, where each segment is rightly given a different gain.
- A limiter follows the loudness filter, 1 dB under the peak aim of -2 dBFS. Without it a 3 s story segment of pink noise came out at -0.1 dBFS, and with the limiter at the aim itself a quiet noise clip measured -1.2 dBFS after AAC coding.
- **Live Studio**, the 20 s clip that measured -14.8 LUFS and -1.4 dBFS in the evening: -16.0 LUFS and -3.0 dBFS, streams 20.0 s and aligned. No restart was needed: each job starts a fresh engine.
- Not done: a listening review. Music and noise cases are short and from two sources.

## Podcast transcription · NASA episode 418 · local

December 6, 2026, night. EVL-011. `python tests/transcription_benchmark.py run nasa-hwhap-418 --language en`. 65.6 min, host and one guest, scored against the official transcript on the episode page (8,885 words, 32 turns). The installed English model, CPU, two threads, voice filter on. The reference is NASA's edited transcript, so some differences are editing and not recognition errors.

| Measure | Result |
| --- | --- |
| Word error | 5.7%: 133 substituted, 260 missed, 117 added, of 8,885 |
| Character error | 3.3% |
| Runs of missed words | 3, 21 words in all |
| Runs of invented words | 1, 6 words |
| Speech found | 3,633 s of 3,936 s (92%). Longest gap 22.9 s, the intro music. Nothing unread |
| Time | 1,352 s, 0.34 times real time. Processor time 2,758 s. Peak memory 1.02 GB |
| Parts | 7, with 6 joins: 17 duplicated words removed, none repeated, nothing out of order |
| Reuse | 0.25 s for the finished transcript |
| Recogniser segments against reference sentence ends | 592 segments for 438 sentences. Precision 0.30, recall 0.40: the recogniser's segments are not sentences, which is why the highlight stage makes its own rows |
| Speaker changes on a segment boundary | 21 of 31 |
| Draft annotations | 421 of 438 sentence ends timed through word alignment. 32 of 32 turns have both edges, 28 with the first and last word matched exactly |

Timed while loudness renders and the test suite used the same processor at times. The annotation times are the recogniser's word times and are a draft until a person checks the 20-boundary spot-check sheet.

## Export loudness · local

December 6, 2026. FFmpeg 8.1.2, `ebur128=peak=true`. One 38 s clip of the education fixture exported by the engine. Release gate: -16 LUFS within 1 LU, true peak at most -1.5 dBTP.

| Export | Integrated loudness | True peak |
| --- | ---: | ---: |
| Source range | -13.6 LUFS | 0.0 dBFS |
| Engine export, as Studio does it | -13.6 LUFS | -0.3 dBFS |
| Engine export with `--normalise-audio` | -16.7 LUFS | -2.1 dBFS |
| Live Studio export, 20 s of the MRI fixture, project set to normalised (December 6, evening) | -14.8 LUFS | -1.4 dBFS |
| The same clip with the editor's Audio control off | -22.6 LUFS | -6.8 dBFS |

The live normalised export is 0.2 LU and 0.1 dB outside the gate (AUD-004): the filter ran in one pass and reported its own miss. Fixed the same night: [two-pass result](#two-pass-loudness-normalisation--local). In both live exports the audio and video streams start at 0 and last 20.0 s, and the normalised sound lags the original by 0 ms at 1 ms resolution (envelope correlation 0.98).

Joins, a three-cut story cut mid-speech on purpose, two joins: the largest step between neighbouring samples at a hard join is 0.36 and 0.14 times the clip's 99.9th-percentile step; with the 12 ms soften option 0.02 and 0.03 times. No listening review.

The five audio review clips of the live highlight run, cut without the engine: -16.7 to -18.8 LUFS, true peak +0.1 to +0.8 dBFS; their source peaks at +0.9 dBFS.

## Invented words where nobody speaks · local

December 6, 2026. Whisper Small, CPU INT8. 120 s each of music, digital silence and pink noise, in English and automatic language. [MULTILINGUAL_TRANSCRIPTION.md](MULTILINGUAL_TRANSCRIPTION.md)#no-speech

| Measure | Before | Voice filter for gaps of 5 s or more |
| --- | ---: | ---: |
| Invented words, six runs | 38 | 0 |
| WER, narration, 81 s | 7.2% | 5.6% |
| WER, read English, 120 s | 19.1% | 18.6% |
| WER, four-person meeting, 300 s | 34.1% | 34.5% |

The library's default voice filter gave 39.3% on the meeting and was rejected.

## Transcript-grounded highlights · first live run

December 6, 2026. Five approved text requests to Gemini 3.1 Flash Lite on the 2 h 9 min court transcript, one per window, no retry, no media sent. **The scores are the model's and no reviewer has judged the clips. A court argument is not a podcast.** [TRANSCRIPT_HIGHLIGHTS.md](TRANSCRIPT_HIGHLIGHTS.md#first-live-run)

| Measure | Result |
| --- | --- |
| Requests | 5 sent, 5 answered, 0 retried. 0 YouTube seconds |
| Tokens | 50,438 input, 1,965 output. Ledger 79 calls, 377,062 and 23,148 before; 84 calls, 427,500 and 25,113 after |
| Reservation | 167,060 bytes for 50,438 tokens: 3.3 bytes per token |
| Latency | 2.4 to 5.0 s per request |
| Row references | 40 of 40 valid |
| Length rule | 13 of 20 nominations refused as longer than 60 s (64.7 to 185.6 s) |
| Recommendations | 5 of 5, 35.0 to 57.8 s, by third 2, 1, 2. All on measured sentence edges |
| Repeats | 1 removed on a topic label alone, judged false by the developer. Fixed in the ranking afterwards and replayed with no request |
| Reuse | Second run: 0 requests, 0.03 s, same list |

## Malayalam optimisation sprint · local

December 6, 2026. `smcproject/vegam-whisper-medium-ml-int8`, the same 60 FLEURS Malayalam clips (898 s), windows of at most 9 s, CPU INT8. **The model card lists FLEURS as training data, so the clips may not be unseen.** [MULTILINGUAL_TRANSCRIPTION.md](MULTILINGUAL_TRANSCRIPTION.md#optimisation-sprint-result)

| Measure | Step 1 (beam 5, retries, 4 threads) | Batches of 8, greedy, no timestamp tokens, 2 threads |
| --- | ---: | ---: |
| Real-time factor | 3.96 | 1.39 |
| WER | 38.1% | 31.8% |
| CER | 13.6% | 8.4% |
| Deleted words of 903 | 28 | 27 |
| Peak memory | 914 MiB | 975 MiB |

English control, 10 clips: 8.5% WER at 1.07. Word times: 1.67 with batching and some words outside the clip; 2.49 without, with 10 of 143 words in silence. Not adopted: no usable word times, no unseen or mixed speech measured.

## Transcript-grounded highlights · offline

December 6, 2026. Development laptop, no provider request. The 2 h 9 min English recording, Whisper Small transcript. **A rule stood in for the model, so this measures the machinery and says nothing about which moments are good.** [TRANSCRIPT_HIGHLIGHTS.md](TRANSCRIPT_HIGHLIGHTS.md)

| Measure | Result |
| --- | --- |
| Sentence rows | 1,139 from 2,474 segments in 0.04 s. 94.1% end on sentence punctuation |
| Windows | 5 of at most 30 minutes, overlapping by 171 to 180 s. Every row covered |
| Request size | 24,549 to 34,746 bytes of rows per window |
| Bad row references | 30 of 30 refused |
| Recommendations | 5 of 5 within 15 to 60 s, all starting and ending on a measured sentence boundary |
| Interrupted and resumed | Stopped after 2 requests. Resumed with the other 3. 0 repeated. Reuse 0.04 s |
| Likeness of different passages | 1,747 pairs: highest 0.32 against a threshold of 0.45 |
| Time and memory | 0.22 s, 42 MiB |

## Malayalam model comparison, step 1 · local

December 5, 2026. Same laptop and settings as the section below. `smcproject/vegam-whisper-medium-ml-int8` at revision `9f9d8e6b`, a Malayalam fine-tune of Whisper Medium, on the same 60 FLEURS Malayalam clips (898 s), each recognised alone, language forced, no word timings. [MULTILINGUAL_TRANSCRIPTION.md](MULTILINGUAL_TRANSCRIPTION.md)#comparative-benchmark-step-1-result

| Measure | Whisper Small, stock | Fine-tune, whole clip | Fine-tune, windows of at most 9 s |
| --- | ---: | ---: | ---: |
| WER | 99.3% | 51.2% | 38.1% |
| CER | 99.4% | 36.7% | 13.6% |
| Output in Malayalam script | 0.4% | 100% | 100% |
| Deleted words of 903 | nearly all | 269 | 28 |
| Real-time factor | 0.85 | 1.75 median per clip | 3.96 |
| Peak memory | 1,044 MiB | 914 MiB | 914 MiB |

English control, 10 FLEURS clips: 8.5% WER for the fine-tune against 9.1% for Small. Music, 60 s: 35 invented words. One whole-clip run took 9,960 s for 13.8 s of sound, cause not established. The model card lists FLEURS as training data, so the clips may not be unseen. Word timings, unseen speech and mixed speech were not measured.

## Multilingual transcription · local

December 5, 2026. Development laptop, Intel i5-1345U, CPU INT8, four threads, no GPU, no provider request. Recogniser: `faster-whisper` 1.2.1 with `Systran/faster-whisper-small` at revision `536b0662`. References written by people. Normalisation rules, fixtures and provenance: [MULTILINGUAL_TRANSCRIPTION.md](MULTILINGUAL_TRANSCRIPTION.md)

| Fixture | Length | WER | CER | Real-time factor | Peak memory |
| --- | ---: | ---: | ---: | ---: | ---: |
| English narration over music | 81 s | 7.2% | 2.5% | 0.20 | 622 MiB |
| English read sentences, FLEURS | 607 s | 13.4% | 8.5% | 0.27 | 801 MiB |
| English meeting, four speakers with overlap, AMI | 1,273 s | 38.6% | 30.6% | 0.28 | 814 MiB |
| English argument, twelve speakers | 7,744 s | 6.5% | 4.4% | 0.34 | 929 MiB |
| Hindi read sentences, FLEURS | 723 s | 57.9% | 30.5% | 1.33 | 1,110 MiB |
| Malayalam read sentences, FLEURS, language forced | 958 s | 99.3% | 99.4% | 0.85 | 1,044 MiB |
| Malayalam read sentences, FLEURS, language detected | 958 s | 98.8% | 100.1% | not clean | — |

| Measure | Result |
| --- | --- |
| Word start error, AMI meeting, 1,858 hand-timed words | Median 0.05 s, 90th percentile 0.49 s. 68.1% within 100 ms, 83.2% within 250 ms, 90.3% within 500 ms |
| Cue start and end, narration subtitles | Median 0.20 s and 0.21 s |
| Sentence start and end, FLEURS English, edges measured from the sound | Median 0.41 s and 1.07 s |
| Late-source time mapping, two-hour recording | Median 0.00 s, at least 95% within 100 ms at 50, 90, 117 and 127 minutes. Same recogniser on both sides: mapping, not accuracy |
| Segment ends at sentence ends | Precision 0.85 and recall 0.93 on read English. Precision 0.32 and recall 0.63 on the argument |
| Reading speed of recogniser segments, argument | Median 19.0 characters per second. 42.8% over 20 |
| Long-form joins, two-hour recording | 14 chunks, 77 duplicates removed, 0 repeats left, 0 out-of-order segments |
| Cancellation and kill, two-hour recording | Cancelled in 1.1 s. Killed with 4 chunks complete, resumed with 4 reused and 10 recognised |
| Reuse of a finished transcript | 0.35 s |
| Peak temporary storage | 18.3 MiB. 0 left |
| Words on no speech | Silence 1 with detection and 0 with Malayalam forced. Pink noise 0. Music 18 one-word segments |
| Thread scaling, five minutes of meeting audio | 0.30, 0.24 and 0.22 of real time at 2, 4 and 8 threads |

The meeting figure is a ceiling: its reference interleaves four speakers and 310 word pairs overlap. The argument's reference is tidied by the reporters. The Malayalam output is 99.6% Latin letters, and the recogniser reported a mean confidence of 0.49 for it, so confidence is not evidence of accuracy.

Not measured: code-switched Malayalam and English, two-person podcasts, conversational Malayalam, Malayalam and Hindi word timings, and long-form Malayalam. No fixture with an independent reference exists for them. Forced alignment was not tried.

## Long-form transcript foundation · local

December 5, 2026. Development laptop, CPU only, no provider request. A synthetic four-hour sound file (a 0.4 s tone every 7.3 s, 7.2 MB) and a stand-in recogniser that finds tones by loudness. These are measurements of the pipeline around a recogniser. **No speech model ran, so they say nothing about recognition time or accuracy.** [Design and contract](LONG_FORM_ANALYSIS.md#foundation-built)

| Measure | Result |
| --- | --- |
| Whole-source transcript, four hours | 12.6 s wall, 5.3 CPU seconds, 25 chunks of at most 600 s |
| Peak memory, process and children | 69 MiB |
| Peak temporary storage | 18.3 MiB. 0 left |
| Timestamp mapping | 1,973 of 1,973 tones, each once. Start error 0.000 s at a 5 ms resolution, including the last third |
| Cache reuse | 0.10 s |
| Stage recovery after a killed process | 0.009 s to release two interrupted stages. Resume 6.2 s, 9 of 25 chunks reused, none repeated |
| Cancellation | 0.47 s. Resume 8.8 s, identical transcript |
| Imported subtitles, 4,800 cues | 0.26 s. Reuse 0.013 s |
| Stopped shot index, four-hour file | 524 KB temporary folder, removed by the sweep. No process left |

Not measured at that time: real speech recognition. It was measured later the same day, in the section above.

## Automatic caption placement · local

December 5, 2026. Development laptop, CPU only, no provider request. Exports at 720 × 1280 were decoded and compared with the same export without captions. Cells give cues with burned pixels on a hand-labelled region: template position → automatic placement. Labels are evaluation data only. [Method and limits](INTELLIGENT_CAPTION_PLACEMENT.md)

| Fixture, region, cues | Layout | Minimal | Karaoke | Bold | Dynamic | Placement seconds |
| --- | --- | --- | --- | --- | --- | ---: |
| Education, diagram, 9 | Full frame | 0 → 0 | 0 → 0 | 9 → 0 | 0 → 0 | 2.8–3.4 |
| | Blurred fit | 0 → 0 | 0 → 0 | 9 → 0 | 0 → 0 | 3.0–3.1 |
| | Centre crop | 9 → 9 | 9 → 9 | 9 → 9 | 9 → 9 | 3.1–3.4 |
| Talking head, face, 6 | Centre crop | 0 → 0 | 0 → 0 | 6 → 0 | 0 → 0 | 0.5–0.9 |
| | Fit and full frame | 0 → 0 | 0 → 0 | 2 → 0 | 0 → 0 | 0.5–0.9 |
| Travel, arch, 6 | Centre crop | 6 → 6 | 6 → 6 | 6 → 6 | 6 → 6 | 2.2–2.4 |
| | Fit and full frame | 0 → 0 | 0 → 0 | 3 → 0 | 0 → 0 | 2.2–2.4 |
| Food, subtitles, 6 | Centre crop | 0 → 0 | 0 → 0 | 0 → 0 | 0 → 0 | 0.8–1.0 |
| | Fit and full frame | 0 → 0 | 0 → 0 | 6 → 0 | 0 → 0 | 0.8–1.0 |
| Food, wok, 6 | Centre crop | 0 → 0 | 0 → 0 | 6 → 2 | 2 → 2 | 0.8–1.0 |
| | Fit and full frame | 0 → 0 | 0 → 0 | 2 → 0 | 0 → 0 | 0.8–1.0 |
| Gaming, titles, 6 | Centre crop | 6 → 6 | 6 → 6 | 0 → 6 | 6 → 6 | 1.5–1.8 |
| | Fit and full frame | 0 → 0 | 0 → 0 | 6 → 0 | 0 → 0 | 1.5–1.8 |

Position changes between consecutive cues: 0 in 72 automatic exports. Burned pixels inside the predicted caption box: 98.9% or more per cue. The talking-head rows are the same with the YuNet model configured. Education uses its nine saved cues. The other clips have no speech captions and used six evaluation sentences. Ledger unchanged at 79 calls.

## Dual-format timestamp requests · live, second attempt

December 5, 2026. Gemini 3.1 Flash Lite, low resolution, 0.25 fps, 4,096-token output cap, one request per source, no retries. [Result](TEMPORAL_LOCALISATION.md#second-attempt--result)

| Source | Input | Output | Seconds | YouTube seconds | Fields compared | Agree | Clock digits copied | Rows kept |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Travel, 115.9 s | 5,671 | 1,439 | 13.1 | 115.897 | 12 | 10 | 2 | 2 of 3 |
| Food, 178.0 s | 8,208 | 1,412 | 12.0 | 177.969 | 16 | 16 | 0 | 3 of 5 |

The travel reveal's clock reading of 103–115 s lies on the arch at 102.5–115.8 s. Two food rows end beyond the source although both forms agree. Ledger after: 79 calls, 377,062 input and 23,148 output tokens, 1,676.290 of 23,040 YouTube seconds for the quota day.

## Evidence coverage map · offline

Zero provider requests. Nine saved reports against the four fixture shot indexes. Reference events were used for evaluation only. [Method and limits](EVIDENCE_COVERAGE.md)

| Report | No evidence, s | Uncertain or disputed, s | Covered, s | In a candidate, s | Targets | Target seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Travel, Studio analysis | 115.8 | 0 | 0 | 33.5 | 5 | 85.2 |
| Travel, temporal control | 35.8 | 80.0 | 0 | 77.0 | 6 | 86.2 |
| Travel, temporal trial | 115.8 | 0 | 0 | 17.0 | 5 | 85.2 |
| Travel, V2 contract | 70.3 | 45.6 | 0 | 60.0 | 6 | 87.5 |
| Food, Studio analysis | 132.9 | 44.4 | 0 | 55.0 | 6 | 85.2 |
| Food, temporal control | 78.4 | 98.9 | 0 | 43.0 | 6 | 88.2 |
| Food, temporal trial | 117.4 | 59.9 | 0 | 49.0 | 6 | 89.1 |
| Gaming, Studio analysis | 53.8 | 49.6 | 0 | 49.0 | 6 | 79.2 |
| Education, Studio analysis | 80.8 | 0 | 0 | 50.6 | 6 | 80.8 |

| Measurement | Result |
| --- | --- |
| Independently timed evidence by modality | Picture 40.0 s in one report. Speech 0 s. Sound 0 s. |
| Reference events overlapped by candidates | 0.0 s in all nine reports |
| Event start inside a target, 6 windows and 90 s | Arch 4 of 4, plating 3 of 3, finished dish 3 of 3 |
| Event start inside a target, 4 windows and 60 s | Arch 0 of 4, plating 3 of 3, finished dish 0 of 3 |
| Event start inside a target, 3 windows and 45 s | Arch 0 of 4, plating 3 of 3, finished dish 0 of 3 |
| Build time per fixture report | 1 to 5 ms, 12 to 44 KiB peak |
| Build time, 640 shots and 505 synthetic observations | 126 ms, 1.2 MiB peak |
| Cache hit | 0.8 ms |

## Local shot index · offline

Zero provider requests. Two decoder threads on the Windows development machine. The reference boundaries were labelled by one developer from decoded frames. [Method and limits](SHOT_INDEX.md)

| Fixture | True boundaries | Found | Missed | False | Wall time |
| --- | ---: | ---: | ---: | ---: | ---: |
| Travel, 115.9 s, 1080p60 | 22 | 22 | 0 | 3 | 14.6 s |
| Food, 178.0 s, 480p25 | 30 | 29 | 1 | 2 | 5.3 s |
| Gaming, 103.5 s, 720p25 | 15 | 12 | 3 | 6 | 8.5 s |
| Education, 80.9 s, 720p30 | 5 | 4 | 1 | 3 | 4.4 s |
| Total | 72 | 67 | 5 | 14 | |

| Measurement | Result |
| --- | --- |
| High-grade cuts that are true | 27 of 27 |
| Hard cuts that are true | 50 of 54 |
| Gradual changes that are true | 17 of 27 |
| Reference events that start at a cut | 3 of 3: 102.533 s, 152.40 s and 163.72 s |
| Food looped to 59.1 minutes, 480p25 | 66.3 s wall, 172 CPU-s, 72 MiB peak, 12.9 MB temporary, 229 KB index, 640 shots |
| Travel looped to 15.4 minutes, 1080p60 | 123.2 s wall, 271 CPU-s, 109 MiB peak, 8.1 MB temporary, 74 KB index |
| Cache reuse on the 59-minute file | 0.46 s |
| Tests | 12 of 12 for the shot index, 99 of 99 in the backend suite |

## Dual-format timestamp request · live, failed at the provider

One approved travel request with `startClock` and `endClock` beside the numeric fields, Flash Lite, low resolution, static 0.25 fps, full schema. The provider returned HTTP 503 after 43.876 s. One attempt, no retry, no tokens reported, 115.897 YouTube seconds reserved, admission estimate 16,869 input tokens. The food request was not sent. The run gives no timestamp comparison. [Record](TEMPORAL_LOCALISATION.md#first-attempt--provider-failure)

## Temporal localisation and observation accuracy · offline

Zero provider requests. Figures come from the saved ledger and from decoding the authorised local copies. [Full report](TEMPORAL_LOCALISATION.md)

| Measurement | Result |
| --- | --- |
| Input tokens against source length, three sources with the same prompt | 41.0 tokens per second, intercept 702, residuals of 8 tokens or fewer |
| Travel arch onset, frames every 0.25 s | Between 102.50 and 102.75 s |
| Out-of-source travel rows that land on the arch as clock digits | 3 of 3, start errors about +0.9, −2.6 and +1.4 s |
| Accepted timed observations corroborated / partly / contradicted | 1 / 1 / 0 of 2 |
| Accepted timed observations with both boundaries within 4 s | 0 of 2 |
| Accepted candidates corroborated / partly / contradicted | 5 / 4 / 2 of 11 |
| FFmpeg scene cuts at threshold 0.30, 320-pixel frames | Travel 14, food 14, gaming 0 |
| Reference events that start at a detected cut | 3 of 3: 102.533 s, 152.40 s and 163.72 s |
| Scene detection wall time | 11.3 s for 115.9 s of 1080p, 3.0 s for 178 s of 480p |
| Past `segment` calls that failed with HTTP 503 | 9 of 13 |
| Prototype tests | 15 of 15 |

## V2 Travel verification · live

One native YouTube request used the V2 observation contract, full schema, Flash Lite, low resolution and static 0.25 fps. It consumed 5,637 input and 791 output tokens over 10.405 s, with 115.897 YouTube seconds reserved. Two of three rows passed validation, compared with zero of four in the prior Travel trial. The third row's 144–155 s reveal exceeds the 115.897 s source. Decoded frames showed the arch late in the source, outside the selected 0–60 s clip. Actual provider frame positions remain unknown. Replay and cache reuse added zero requests. [Run record and footage review](OBSERVATION_TRAVEL_RESULT.md)

## Observation contract and timestamp validation · offline

The v2 schema declares the six observation fields as required and the validator records structured errors without changing source time. An offline replay reproduced field and interval failures from a redacted synthetic response. The historical eight rejected rows remain unavailable. The food completeness wording is covered by regression, and the travel out-of-range claim stays rejected. [Offline audit and verification protocol](OBSERVATION_CONTRACT.md)

## Controlled temporal evidence comparison · live

Four Gemini requests ran at matching 0.25 fps, resolution and model, using the food and travel control/trial pairs. The trials produced eight independent observation rows. All eight failed local validation. The travel trial named the arch at 140–155.897 s of a 115.897-second source, so that proposed cut was rejected. The food trial exceeded its own evidence by claiming an entire cooking process in an early 4–53 s excerpt. No selected or rendered clip shows either payoff. Usage totalled 27,206 input and 3,585 output tokens with 587.732 reserved YouTube seconds. The four cache-only repeats added zero requests. [Run record and local comparison](TEMPORAL_LIVE_RESULTS.md)

## Temporal evidence extraction · offline

The archived food and travel reports reproduced the missing-result failures. A mocked native response retained a valid late observation outside every accepted clip, and an invalid candidate envelope did not erase it. The two reviewed fixtures fed four food observations and two travel observations into both planners. They compiled to 42 s and 33 s respectively, with both reveal orders supported in the travel fixture. These are source-review fixtures and mocked responses. Autonomous discovery and provider frame coverage remain unknown. [Audit, fixture results and live comparison budget](TEMPORAL_EVIDENCE.md)

## Gaming and food live validation · December 4, 2026

Both queued Studio jobs ran on their first attempt after the 13:30 IST quota reset. Titles alone left both sources locally unclassified, so each took the visual-first route because no caption track was available. Figures come from `python -m studio.measure`.

| Source (length) | Route · observed category | Requests / failed | Tokens in / out | Provider latency | YouTube seconds reserved | Accepted / rejected cuts |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| Gaming trailer (103.48 s) | Visual-first · gaming | 1 / 0 | 4,940 / 568 | 16.79 s | 103.48 | 1 / 0 |
| Food, Chinese narration (177.97 s) | Visual-first · none | 1 / 0 | 8,001 / 1,255 | 25.29 s | 177.97 | 2 / 1 |
| Gaming rerun, renamed project | Audio-visual · gaming | 1 / 0 | 5,504 total | 8.07 s | 103.48 | 1 / 0 |
| Food rerun, renamed project | Visual-first · food | 1 / 0 | 8,651 total | 11.70 s | 177.97 | 1 / 0 |

The rejected food cut ran 196-230 s on a 178 s source. Pressing Analyse again on the original projects hit the selection cache: zero requests, zero tokens, about 0.5 s. The reruns were new projects with different titles. They missed the cache and spent 281.4 YouTube seconds and 14,155 tokens. A different title also changed the gaming route from visual-first to audio-visual, so the route depends on the project name.

| Export | Source range | Layout | Output | FFmpeg / CPU / peak RSS | Gemini tokens |
| --- | --- | --- | --- | --- | ---: |
| Gaming original | 54-103 s | Full frame | 49.0 s | 23.08 s / 68.8 CPU-s / 292 MiB | 0 |
| Food original 1 | 103-136 s | Full frame | 33.0 s | 8.53 s / 27.0 CPU-s / 284 MiB | 0 |
| Food original 2 | 4.5-26.5 s | Full frame | 22.0 s | 5.92 s / 17.5 CPU-s / 286 MiB | 0 |
| Gaming rerun | 53.5-103.44 s | Blurred fit | 49.9 s | 18.78 s / 66.3 CPU-s / 305 MiB | 0 |
| Food rerun | 0-60 s | Blurred fit | 60.0 s | 22.89 s / 71.1 CPU-s / 295 MiB | 0 |

All five are 1080 x 1920 and played in Chrome from Studio. Temporary render files measured 0 B. None has captions: neither source has a subtitle file and no local speech model is configured.

**Decoded frames, developer inspection. These are not independent ratings.**

- The three original exports padded a 16:9 picture with black, leaving it in about 608 of 1,920 rows. The content was intact: map names, the wok, ingredients and baked-in Chinese subtitles. This is a clear framing failure. Automatic plans now use blurred fit where they used full frame. The reruns show the same uncropped picture over a blurred fill. The picture is still a third of the frame, which is the cost of not cropping a 16:9 source.
- The gaming cut is the map montage through to the end card. The last seconds are credits. It opens on a titled map, which works as a hook.
- Food 103-136 s shows the wok stage with readable subtitles but starts mid-recipe and ends before plating. Food 4.5-26.5 s is tofu preparation only. The rerun's 0-60 s stops as the wok stage begins. No automatic food cut reaches the finished dish, and Studio's own completeness check said so on every card.
- The first gaming rerun export failed: the cut ended at the 103.48 s container end, but the picture stream is 103.44 s. Render validation now clamps an overshoot of up to 0.5 s. Model output still gets no such slack.

Full and compact schema results for these sources are in [Gemini reliability](GEMINI_RELIABILITY.md). The review pack is `storage/validation/review-final-2026-12-04.zip` with 11 exports, plans, measurements, AI scores kept separate, and blank human sheets.

## Live evidence coverage checkpoint · December 4, 2026

**Controlled travel pair.** The two arms use the original Studio source title and options, the full 115.897 s YouTube URL, `models/gemini-3.1-flash-lite`, low resolution at 0.25 fps, five candidate slots, auto output and 15–60 s clip bounds. The request schema, video input, timeout and output budget match. Original prompt text is 2,850 bytes, matching the prior successful report. The revised text is 3,232 bytes. Each arm has its own cache entry. No human annotation or reveal timestamp was passed to either arm.

| Arm | Status | Gemini requests | Input/output tokens | Editorial result |
| --- | --- | ---: | --- | --- |
| Historical original | Provider accepted, one candidate retained | 1 | 5,397 / 710 | 19.5–53.0 s omits the reveal. |
| Controlled original | Deferred before the SDK call | 0 | No tokens spent | Pending |
| Controlled revised | Deferred before the SDK call | 0 | No tokens spent | Pending |

| Evidence stage | Historical original | Where to look after the live pair |
| --- | --- | --- |
| Actual provider sampling | Unknown. The request asked for low resolution and 0.25 fps. | `evidenceCoverage.actualProviderFrameTimestamps` is unknown when no timestamps are exposed. |
| Returned timed observations | Historical report archived validated output and a rejection range. Raw model observations are unavailable. | `evidenceCoverage.providerCandidates` records claims and source intervals before local checks. Failed validation attempts retain their observations in the attempt record when available. |
| Retained evidence | No timed rock-arch observation. One invalid candidate began at 143.5 s, past source end. | Compare `clips`, `stories` and the attempt's rejection counts and reasons with the provider inventory. |
| Evidence passed to Director replanning | Only the 19.5–53.0 s candidate. | Full and compact requests record evidence IDs and an input digest. Match the digest before comparing results. |
| Final cut | 19.5–53.0 s misses the payoff in both earlier schema plans. | Compare `directorTimeline` against decoded source and output. Review event identity, timing and the relationship between cuts. |

**Gaming and food.** The existing Studio worker was active and both original jobs remained in `waiting-for-quota`, due at 13:30 IST. The guard had 63.309 YouTube seconds left, below the 103.480 s gaming source, 177.969 s food source and 115.897 s travel source. The existing technical exports show gaming map flythroughs and food preparation through plating. These samples used manually chosen cuts. Their timestamps were kept out of the autonomous inputs. Automatic evidence, exports and assisted comparisons for those projects await the queued results.

**Schema and provenance.** The earlier matched-evidence comparisons remain the only measured pairs. Full and compact travel planning cost 804/525 and 310/171 input/output tokens. Both returned a valid cut that missed the payoff. Education planning cost 1,092/502 and 617/162 input/output tokens. Both selected 19.32–69.92 s with differing plan details. Full remains the default. The original education export and the human-assisted travel and caption repairs are labelled separately. No further API usage, manual corrections or independent ratings were added. [Earlier schema measurements](GEMINI_RELIABILITY.md)

The local review pack `storage/validation/review-live-evidence-coverage-2026-12-04.zip` adds the controlled admission reports, queue snapshot and blank evidence-coverage ratings. The existing ten exports are preserved. [Run procedure](YOUTUBE_ANALYSIS.md)

## Editorial intelligence validation · December 4, 2026

The original 115.897-second travel request used low-resolution static analysis at 0.25 fps across the full source. On a nominal four-second grid, two or three samples could fall in the 104–114 s reveal window. The provider did not return sampled frame positions or observations for that window, so actual coverage and recognition are unknown. A locally decoded source frame at 107 s shows the missing rock arch. The 19.5–53.0 s output shows the hike and camera sequence.

The saved original claimed an overlook in summary and rationale prose attached to 19.5–53.0 s. The report contained no timed visual evidence for it, no observed signals or classification, and no story. Its only recorded deterministic rejection began at 143.5 s, beyond the source. There is no evidence that local ranking or filtering removed a valid reveal interval. Both evidence-only Director runs received just the earlier candidate and could only cut within it. The two ran with auto output, 15–60 s bounds and no preferred duration. A continuous 19.5–114 s edit would take 94.5 s. The two source intervals would fit in 43.5 s. The original request allowed stories but returned no sequence tying the journey to the reveal. The first demonstrable failure is the original analysis output's missing timed evidence, before either evidence-only planner ran.

| Source | Initial autonomous result | Assisted changes and re-export | Publishable from initial output |
| --- | --- | --- | --- |
| Travel | Visual-first highlight at 19.5–53.0 s. It promises an overlook absent from the cut. The initial detector has no timed evidence and returns unverified. | One opening trim to 21 s and one later evidence annotation at 104–114 s. A local suggestion appended the reviewed range. The corrected MP4 is 42 s. Zero additional Gemini calls. | Failed the promised-payoff check. Independent score blank. |
| Education | Hybrid transcript highlight at 19.32–69.92 s. The first export used all nine reference cues. The later manual rewrite introduced the caption omission. | One saved rewrite and one restoration/layout pass. Reference wording and the nine cue timings are retained in the final version. Zero additional Gemini calls. | Independent score blank. |
| Gaming | Analysis deferred under the shared YouTube duration guard. | One manually selected technical export at 58–82 s. Samples show map flythroughs and labels. Meaningful gameplay action, HUD preservation, outcome and reaction context remain unverified. | Pending autonomous output. |
| Food | Analysis deferred under the shared YouTube duration guard. | One manually assembled technical export at 22–33, 107–119 and 154–168 s. Samples show hands, wok and plating. Preparation continuity, Mandarin narration and final editorial presentation still need review. | Pending autonomous output. |

The two travel variants both miss the payoff. The two education variants keep the same passage with different titles, pacing or caption advice. Full remains the default. The request-level table records plan completeness and measured tokens separately. Gaming and food schema pairs remain pending. This checkpoint made zero new Gemini requests. [Gemini measurements](GEMINI_RELIABILITY.md)

All nine final education cue texts and source bounds match the supplied English TimedText track. Cue 6 retains a 1 ms earlier display end to accommodate the next cue. In decoded frames from each cue midpoint, subtitles sit below the diagrams. FFprobe found 1,517 frames spaced at 30 fps from 0.033008 s to 50.566341 s with under 1 μs deviation from a fixed grid. The video stream ends at 50.599675 s and audio at 50.600000 s. Cross-correlation of decoded export and source narration at clip seconds 2, 24 and 47 found 0 ms lag at 0.5 ms resolution, with correlations of 0.99982, 0.99986 and 0.99955. This is a fixed start offset for the measured file, with no accumulating drift detected. Audio synchronisation code was unchanged.

An offline cross-check using the cached English Whisper small model took 7.619 s on the 50.6 s corrected export and recovered the restored sentence, “All protons spin, creating a small magnetic charge.” Out of 125 timed-text tokens it flagged two spacing differences for “radiofrequency,” a moved “either,” and “push”/“pushed” and “that”/“the” differences. Those small differences remain listening-review items. Published wording and all cues were preserved.

The updated local archive is `storage/validation/review-editorial-intelligence-2026-12-04.zip`. It adds the initial analyses, provenance, timing evidence and a blank comparison sheet to the ten-export pack. Original outputs, manual technical samples and assisted corrections are labelled separately. AI scores remain separate from blank reviewer ratings. [Source attribution](../examples/validation-sources.json)

## Editorial completeness and caption fidelity · December 4, 2026

- **Travel:** Both compact and full cached-evidence plans choose 19.5–53.0 s. The reviewed payoff is the rock arch at 104–114 s. It is a distinct later interval. Extending the original cut to it would exceed 60 seconds. The repaired story retains the 21–53 s manual opening and appends the reviewed 104–114 s range. A decoded frame at output 35 s matches source 107 s and shows the arch in full-width picture with a blurred portrait background. The render contains 1,260 frames, 42.0 s each of picture and audio, and zero stream start offset. The two-cut edit still needs independent review of pacing and audio continuity. [Review evidence](../examples/editorial-travel-evidence.json)
- **Education:** The earlier edit substituted two words for the reference's opening name and omitted six words leading into the next cue. The new export restores the supplied text and retains all nine cue boundaries and their original source timestamps. A smaller lower-position caption leaves the opening proton diagram visible. The reference comparison reports zero wording findings. Decoded audio is byte-identical to the previous edit. Video still starts approximately 33 ms after audio and has 1,517 frames. The earlier container timing limitation remains open.
- **Schema comparison:** The shared travel timestamps conceal a missing payoff in both variants. The education variants still share 19.32–69.92 s, and their differing wording and style recommendations remain subject to independent review. Previously measured compact token savings remain 63.8% and 51.1%. Full remains the default. Both corrected renders required zero Gemini calls and zero local transcription.
- **Review materials:** The expanded ten-export pack at `storage/validation/review-editorial-fidelity-final-2026-12-04.zip` includes both repaired exports, source attribution, original and revised timelines, the caption wording comparison and blank independent scoring sheets. Gaming and food still have manual technical cuts. The guard queued their live work for 13:30 IST on December 4.


## Real-world validation · December 4, 2026

The [source manifest](../examples/validation-sources.json) records attribution and local-source durations. Fresh travel analysis used visual-first routing and 5,397 input plus 710 output tokens. Education selected hybrid routing and completed in its transcript stage with 816 input plus 418 output tokens. No visual verification request was needed for that educational cut. Both completed with one provider request. Corrections and re-exports used the saved timelines with zero Gemini calls.

| Export checked | Verified media and editorial observations |
| --- | --- |
| Travel original, 19.5–53 s | The full-frame composition preserves scenery but the visible source occupies about 520 of 1,920 vertical pixels in sampled frames. The opening is dark trail and walking detail. The sequence shows the forest, hiker and camera work. The selected ending does not deliver the clear overlook payoff the AI metadata promises. |
| Travel corrected, 21–53 s | The centre crop removes the baked-in bars and fills the canvas at most sampled positions. Hiker, camera and hand details are larger. Several close-ups clip faces or lose wider scenery. The trim improves spatial emphasis, but keeps the same ending. |
| Travel manual story and reorder | Both 42-second exports contain 1,260 frames and equal A/V durations. The additional 104–114 s range shows a scenic rock arch. In chronological order it gives the forest sequence a distinct ending. The reordered version was a technical control. |
| Education original and caption correction, 19.32–69.92 s | Full-frame composition preserves arrows, field diagrams and the anatomy graphic. The first line presents the mechanism directly. The cut proceeds from protons through radiofrequency excitation to tissue contrast and stands on its own. Caption contrast is good on the dark canvas. Several six-second cues occupy three lines and split a phrase across cues. The edited opening cue removes words still present in the narration and leaves the next cue beginning mid-thought. It needs a text correction before release. |

The education renders preserve all nine cue ranges and their source boundaries to millisecond precision. The decoded audio checksums match across both revisions. Each audio stream lasts 50.600 s. Video begins 33 ms later and contains 1,517 frames at 30 fps, one frame short of the nominal interval. This is a container timing measurement. Verify perceptual sync independently. Travel A/V stream starts and lengths match in all four renders. The audio scan found no interval of at least 350 ms below −45 dB. Travel's original sample peak rounded to 0.0 dBFS and the corrected export peaked at −0.4 dBFS. Those figures alone do not establish clean audio transitions or clipping. [Travel source](https://commons.wikimedia.org/wiki/File:CZECH_SWITZERLAND_-_4K_TRAVEL_VIDEO.webm) · [Education source](https://commons.wikimedia.org/wiki/File:How_Does_an_MRI_Work-.webm)

Gaming and food have **manual, local picture-preservation checks**. The gaming 58–82 s continuous excerpt keeps maps and baked-in location labels in frame. The sampled trailer shots have no gameplay HUD to assess. The food draft keeps ingredients, hands, wok, bowl, baked-in Chinese captions and the plated dish visible across 22–33 s, 107–119 s and 154–168 s. The three ranges are in source order. The omitted preparation and Mandarin narration at joins need review before treating it as a coherent recipe edit. These exports do not count as live AI benchmarks. Both Studio analysis jobs were still queued for December 4 at 13:30 IST. [Gaming source](https://commons.wikimedia.org/wiki/File:0_A.D._Alpha_21_Ulysses_Trailer_-_YouTube.webm) · [Source attribution manifest](../examples/validation-sources.json)

| Manual technical export | Video frames and A/V duration | FFmpeg path / total wall | CPU / peak process-tree RSS | Temporary render files / output bytes |
| --- | --- | --- | --- | --- |
| Gaming | 720 frames, 24.0 s each | 6.57 s / 6.80 s | 23.20 CPU-s / 310,046,720 B | 0 B / 8,811,599 B |
| Food | 1,110 frames, 37.0 s each | 7.97 s / 8.06 s | 23.11 CPU-s / 336,560,128 B | 0 B / 6,968,230 B |

Both manual checks exported at 1080 × 1920 and 30 fps, with zero measured A/V start offset, Gemini calls or local transcription.

The independent review pack at `storage/validation/review-2026-12-04.zip` separates Studio exports, local technical drafts, AI output and blank human scoring sheets. Provider request counts and rejected suggestions for the controlled schema pairs are in [Gemini reliability](GEMINI_RELIABILITY.md).

## Stabilisation · December 3, 2026

The live Manhattan compact response selected three reviewed evidence IDs. Its 13–18 s, 138–143 s and 223–228 s cuts compiled to a 15-second timeline. Chrome loaded the production Studio, played across cuts, approved and played the first export, then moved the opening cut and played the re-export. Both exports have 450 frames at 1080 × 1920 and zero additional Gemini requests or local transcription. The source has no audio stream. Independently decoded grayscale samples matched the intended source range in all six positions. Mean absolute differences were 0.41–0.63 levels against the correct range, versus at least 42.6 against alternative ranges. [Manhattan source and licence](https://commons.wikimedia.org/wiki/File:Flight_over_mid_Manhattan_New_York.webm)

| Export | Source resolution / duration | Output duration / frames | Render / total wall | Process-tree CPU | Peak RSS | Temporary render files | Output bytes |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| Manhattan live original | 426 × 240 / 322.28 s | 15 s / 450 | 3.65 / 3.74 s | 9.83 CPU-s | 319,688,704 B | 0 B | 1,560,912 |
| Manhattan live reorder | Same source | 15 s / 450 | 3.79 / 3.87 s | 10.50 CPU-s | 319,672,320 B | 0 B | 1,559,993 |
| Manhattan local fallback | Same source | 15 s / 450 | 3.28 / 3.37 s | 9.09 CPU-s | 319,074,304 B | 0 B | 1,560,912 |
| EduWiki speech highlight | 640 × 360 / 761.96 s | 38 s / 1,140 | 5.30 / 5.46 s | 20.13 CPU-s | 323,801,088 B | Unmeasured in this run | 1,341,883 |
| Wikitongues Malayalam technical cut | 1080 × 606 / 243.70 s | 14.967 s video, 15 s audio / 449 | 7.87 / 8.11 s | 22.59 CPU-s | 327,725,056 B | Unmeasured in this run | 10,496,242 |

All exports in the table used zero AI requests and zero local transcription. Live planning used 570 input and 309 output tokens for the compact result. The earlier full result used 1,043 and 651. The original and reorder consumed no analysis cache requests because their timelines were already saved. The Windows Intel i5-1345U baseline used FFmpeg 8.1.2, libx264 `veryfast`, CRF 21, 30 fps and two configured encoder threads. Wikitongues exposes a one-frame duration difference and a 33 ms stream start offset in the legacy continuous render. Its Commons copy is a speech benchmark with no verified time mapping to the YouTube upload. EduWiki's A/V stream timing matched. [Live requests and failure comparison](GEMINI_RELIABILITY.md) · [EduWiki source](https://commons.wikimedia.org/wiki/File:EduWiki_2023_Wikipedia_as_a_learning_tool.webm) · [Wikitongues Commons source](https://commons.wikimedia.org/wiki/File:WIKITONGUES-_Netha_speaking_Malayalam.webm)

The prior authorised Blender captioned cut rerendered with six saved caption cues, 426 frames and 14.2 s each of audio and video. FFmpeg took 5.30 s and wrote 1,187 B of temporary subtitle data. The regression suite separately decodes differing speeds, repeated and trimmed cuts, mixed framing, normalisation, per-cut fades and audio association. The browser regression uses original generated footage to verify corrected captions across cuts. [Blender publisher release](https://mango.blender.org/production/tears-of-steel-download-watch/)

The ignored `storage/stabilisation/review/clipr-independent-review.zip` contains the exports, blank review sheets and source attribution. Silent-source audio and caption fields are marked inapplicable. Human scores remain blank. Cooking, gaming, product reviews, comedy and other categories still need representative media and matched independent comparisons. Windows render time in these runs was driven mainly by FFmpeg. macOS, Ubuntu and Oracle performance remain unverified.

## Editing Director · December 3, 2026

Next.js, FastAPI and the Next.js API proxy responded to direct loopback checks. Both Chrome and Edge stalled at an injected endpoint-security script. Filtering the external script request in the isolated Chrome session let hydration complete. The production browser workflow exercised opening a project, converting a highlight, adding and reordering a cut, source-time caption display across cuts, 2× playback, approval, export and playback of the 1.5-second 1080 × 1920 MP4. A decoded browser frame verified full-frame padding and centre crop in their respective cuts. The runner uses original generated footage with distinct picture and audio ranges.

The mocked Editing Director test wrote a version 3 timeline from saved candidate evidence, reused the cached plan, imported it into Studio, and rendered both cut orders. Each render has 45 frames at 30 fps. Rendering and reorder made zero additional Gemini calls. The token values returned by that fixture are test data. Independent reviewers can use `engine.editorial_review` to score both continuous and multi-cut recommendations. There are no human scores for live Director output yet.

| Authorised local verification | Duration | Frames | Total wall | Sampled CPU | Peak process-tree RAM | Output |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Blender bridge scene, picture-led technical story | 10.0 s | 300 | 2.76 s | 8.31 CPU-s | 325,320,704 B | 2,479,877 B |
| EduWiki speech-driven highlight | 38.0 s | 1,140 | 5.37 s | 19.73 CPU-s | 323,555,328 B | 1,341,883 B |

Both used existing local media and approved source intervals, with zero Gemini calls and zero transcription. The Blender story used full-frame and blurred fit, 12 ms edge fades, and no intermediate MP4s. Both containers reported matching picture and audio durations and zero start offset. The hardware and encoding baseline are recorded below. These validation edits do not measure live AI quality. [Blender publisher release](https://mango.blender.org/production/tears-of-steel-download-watch/) · [EduWiki source and licence](https://commons.wikimedia.org/wiki/File:EduWiki_2023_Wikipedia_as_a_learning_tool.webm)

The live EduWiki video run was deferred before any request by the shared daily YouTube allowance, until December 4 at 13:30 IST. The text-only run against saved *Tears of Steel* candidate evidence made one Gemini 3.1 Flash Lite request, reserved zero YouTube seconds, and returned HTTP 503 after 3.10 s. No retry was requested and the provider returned no token meter. There was no successful live plan. Continue with permitted education, verified travel, cooking and gaming sources when the allowance and provider permit. [Google's Gemini troubleshooting guide](https://ai.google.dev/gemini-api/docs/troubleshooting)

## Phase 4 · two-cut stories

The deterministic Windows test generates original footage with red and blue sections and distinct 440 Hz and 880 Hz tones. Each export has two one-second cuts. The test decodes both orders and checks the colours, audio frequencies, caption pixels, preserved corrected cue text, immutable source hash, output frames and source bounds. Both exports have 60 frames at 30 fps. The A/V comparison allows at most one output frame (33.3 ms). Separate cases cover a silent source, fractional speed, mixed framing, mixed-script cue data, source repeats and overlap. The Studio regression covers interrupted worker state, retry and playback through a byte-range request. No Gemini or transcription is needed.

The local EduWiki comparison used source intervals 131–141 s and 157–169 s, with full-frame and centre-crop layouts, on an Intel Core i5-1345U (10 cores, 12 logical processors, 15.7 GiB detected RAM). FFmpeg 8.1.2 used libx264 veryfast, CRF 21, two configured encoder threads, 1080 × 1920, 30 fps and AAC. Captions were disabled for this benchmark. Both story outputs contained 660 frames and 22.0 s of picture and audio, with zero measured stream start offset. The source and source labels are the same in both orders. [EduWiki source and licence](https://commons.wikimedia.org/wiki/File:EduWiki_2023_Wikipedia_as_a_learning_tool.webm)

| Method | Total wall | Encode and join wall | Sampled tree CPU | Peak tree RAM | Intermediate media | Output bytes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Single filtergraph, original order | 3.46 s | 3.30 s | 11.81 CPU-s | 344,952,832 B | 0 B | 787,948 |
| Single filtergraph, reversed | 3.41 s | 3.24 s | 11.78 CPU-s | 344,231,936 B | 0 B | 788,733 |
| Individual encodes then concat remux | 3.26 s | 3.02 s | 9.98 CPU-s before remux | 323,174,400 B before remux | 783,552 B | 782,341 |

The separate-encode comparison had a 21 ms stream start offset and 21 ms A/V duration difference after remux. The single filtergraph creates no intermediate MP4s and encodes an uninterrupted AAC stream. It skips tempo processing at normal speed. Output verification took 0.08–0.10 s. These are single-machine, single-run measurements. All three used zero Gemini calls and zero local transcription. Analysis cache metrics are inapplicable to supplied timelines.

A decoded greyscale sample two seconds into each EduWiki cut matched the corresponding independently encoded source range within 0.2 mean absolute grey levels in both output orders. The alternative range differed by about 114 levels. Original audio order was verified separately by the deterministic tone test.

### Live story schema attempts

| Input | Requests and result | Tokens |
| --- | --- | --- |
| EduWiki YouTube segment, 90–270 s | Zero requests. Local shared YouTube duration allowance deferred the run until December 4, 2026 at 13:30 IST. | 0 |
| *Tears of Steel* permitted captions | Two attempts on Gemini 3.1 Flash Lite, including one bounded retry, each returned HTTP 503. | Provider did not report tokens |

The live attempts produced no editorial results. The benchmark remains open for education, travel, food and gaming and for independently comparing picture, speech and sound evidence with the source. Matching YouTube and reuse records are available for [New York drone footage](https://commons.wikimedia.org/wiki/File:Flight_over_mid_Manhattan_New_York.webm), [dragon-fruit halwa](https://commons.wikimedia.org/wiki/File:Delicious_Dragon_Fruit_Halwa_Making_-_Halwa_recipe.webm) and [0 A.D. gameplay](https://commons.wikimedia.org/wiki/File:Let%27s_Play_0_AD.webm). The halwa Commons entry is awaiting independent licence review, and the gameplay YouTube URL needs an availability check.

## Phase 4 · local full-frame check

On Windows, Clipr rerendered the existing authorised EduWiki cut from 131 to 169 seconds using `--framing full-frame`. Encoding took 4.20 s of 4.38 s total wall time. Sampled process-tree RSS peaked at 288,731,136 bytes and sampled CPU was 15.03 CPU-seconds. The 1080 × 1920 MP4 was 1,180,746 bytes. Container video and audio each started at zero and lasted 38.0 s. Gemini and local speech recognition were unused. This is one run on an existing cut. Slide readability and editorial quality still need independent review. A separate synthetic regression checked both left and right source-edge markers in the exported pixels. [EduWiki source and licence](https://commons.wikimedia.org/wiki/File:EduWiki_2023_Wikipedia_as_a_learning_tool.webm)

## Phase 3 · Studio export

The approved bridge scene in Blender Foundation's CC BY *Tears of Steel* used cached YouTube-native candidates and the publisher's 720p archive version. Clipr measured 734.17 seconds against the 734-second project. The cut ran from 30.8 to 45.0 seconds. The Studio worker rendered a manually positioned two-person split with the Dynamic emphasis template and reused six published caption cues. No new Gemini requests or local transcription ran. [Blender source release](https://mango.blender.org/production/tears-of-steel-download-watch/) · [YouTube version](https://www.youtube.com/watch?v=OHOpb2fS-cM) · [Subtitle archive](https://mirror.freedif.org/blender/demo/movies/ToS/subtitles/)

| Measurement | Windows result |
| --- | ---: |
| Export | 1080 × 1920 H.264/AAC MP4 |
| Video and audio duration | 14.2 s each |
| Container start offset | 0.0 s |
| Integrated audio loudness | −16.1 LUFS |
| Audio true peak | −1.5 dBFS |
| FFmpeg wall time | 11.12 s |
| Sampled process-tree CPU time | 35.94 CPU-s |
| Sampled peak RAM | 385,343,488 bytes |
| Output size | 7,450,992 bytes |

A decoded frame confirmed that the re-used English cue overlays the split screen within the lower safe area. A separate mixed-script synthetic video rendered Malayalam, Hindi and English glyphs through complex libass shaping with the local Windows font. These checks cover shaping, caption projection and container timing. Independent caption and editorial accuracy, word-alignment quality, visual lip-sync assessment and platform-specific safe-area overlays remain unmeasured.

Headless Chrome played the native preview, loaded the six rendered cues into the editor, and saved an English spelling correction. The worker re-rendered the edited revision from local media. The frontend proxy served the corrected MP4 with HTTP 206 for a byte-range request.

For the same 15-second Wikitongues single-speaker interval, 4 fps tracking took 1.27 s and 2 fps tracking took 0.58 s. Both selected the tracked layout. Sampled peak RAM was approximately 398 MB in both full processing runs. Maximum normalised crop velocity was 0.050 and 0.023 source widths per second respectively. The timings are single runs and do not establish equivalent crop quality. A one-frame Intel QSV H.264 smoke command returned exit code zero on this machine. Studio still uses libx264 for the CPU baseline. macOS, Ubuntu and Oracle measurements remain pending.

## Phase 2 · selective verification and rendering

The [rights-labelled fixture manifest](../examples/phase2-benchmark.json) adds an educational talk, a 31-minute tutorial, a 41-minute Kerala podcast, a 59-minute interview, a Malayalam talking-head video and a French/English sample. URLs link to public YouTube uploads and the manifest identifies each reuse record. Treat the exact YouTube duration as a separate check when the Commons copy is rounded. Run `python -m engine.youtube_benchmark examples/phase2-benchmark.json --output storage/phase2-live --resume --pause 6 --confirm-analysis` to keep completed rows and retry incomplete ones.

| Fixture and mode | Requests | Known input | Known total | Outcome |
| --- | ---: | ---: | ---: | --- |
| EduWiki, three-minute segment | 1 | 7,607 | 8,301 | Two numerically valid cuts |
| EduWiki, full low resolution | 1 | 31,725 | 32,339 | Two numerically valid cuts |
| Tears of Steel, automatic hybrid | 1 | 1,864 | 2,512 | Three cuts and no visual questions flagged |
| Tears of Steel, hybrid with one forced check | 1 fresh + 1 cached stage | 1,117 fresh | 1,322 fresh | One 18.2-second visual window reviewed, two transcript cuts retained |
| Tears of Steel, forced two-window batch trial | 3 | 1,850 | 2,529 | Transcript cuts preserved through two visual HTTP 503s with unreported tokens |
| Become a Wikipedian, three-minute segment | 2 | — | — | Both attempts returned HTTP 503 |
| Become a Wikipedian, full 31-minute low resolution | 1 | 78,852 | 79,263 | Two numerically valid cuts and one rejected candidate |
| Wikipedia Weekly, 59-minute low resolution | 1 | — | — | HTTP 503, subsequent attempt constrained by the minute budget |
| Wikitongues Malayalam, three-minute segment | 1 | — | — | HTTP 503 |
| Wikitongues Malayalam, full low resolution | 1 | 10,255 | 10,746 | Two numerically valid cuts. The response used English editorial copy despite the Malayalam locale request. |
| Wikitongues Louisiana French/English, three-minute segment | 1 | 7,607 | 8,209 | Two numerically valid cuts and one rejected candidate |

On EduWiki the bounded request used 76% fewer input tokens than full low resolution. This comparison covers different amounts of the source and has no matched human quality scores. The forced hybrid trial reserved 2,936 source seconds across its two visual requests and requested 160 seconds of offsets in total. Clipr retains failed-call reservations and records missing meter fields. The benchmark runner and review command can record independent assessments. No human-rated scores or mean cut errors have been entered. See [review rubric](EDITORIAL_QUALITY.md).

The successful single-window hybrid composed the cached 1,864-input-token transcript stage and a fresh 1,117-input-token visual stage. Those two stages used 2,981 input tokens and 3,834 total tokens combined when each was originally computed. The fully cached replay used zero provider requests. The visual stage supplied editorial evidence for review and does not establish independent timing accuracy.

On Windows, the 38-second EduWiki test extract used YuNet and fell back to fit-with-blur because a single face was visible too inconsistently. Tracking took 2.09 s and FFmpeg encoding took 8.94 s. Sampled process-tree RSS peaked at 367,058,944 bytes and sampled CPU was 39.58 CPU-seconds over 11.34 wall seconds. The MP4 was 1,358,324 bytes. Container A/V streams both started at 0 and lasted 38.0 s. No subtitles or local ASR were used in that sample. [EduWiki source and licence](https://commons.wikimedia.org/wiki/File:EduWiki_2023_Wikipedia_as_a_learning_tool.webm)

The two-second synthetic captioned test encoded both blurred fit and interpolated crop keyframes. The interpolated test reused both cues, reported 0.21 normalised crop widths per second at maximum, and exported matching 2.0 s audio and video stream durations. This verifies the crop filter and rendering path. Caption accuracy, speaker framing quality, perceived sync and macOS/Ubuntu resource measurements require separate review.

A 15-second local Wikitongues Malayalam fixture used live YuNet tracking. Maximum crop velocity was 0.050 normalised source widths per second. Tracking took 1.38 s, rendering took 15.71 s, sampled peak process-tree RSS was 398,680,064 bytes, and CPU usage was 48.81 CPU-seconds over 17.46 wall seconds. Output was 10,626,287 bytes with a 33 ms container A/V start offset and 33 ms stream-duration difference. This was a local tracking fixture. Clipr rejected the original export attempt when the Commons copy's duration differed from the YouTube duration recorded in the test timeline. [Wikitongues source and licence](https://commons.wikimedia.org/wiki/File:WIKITONGUES-_Netha_speaking_Malayalam.webm)

The 59-minute segment comparison was deferred by Clipr's configured daily duration reservation cap. The 41-minute podcast has a deferred attempt during provider cooldown and needs a later run. Reservations include unsuccessful native requests. Consumed provider-side duration is still unknown.

## Native YouTube comparison · December 3, 2026

The fixture was Blender Foundation's CC BY *Tears of Steel* 4K release, approximately 12 minutes 14 seconds. Each row used one Gemini request. Clipr reserved 734 seconds on each native video request. The SDK did not report actual duration-quota consumption. [Publisher's release](https://www.youtube.com/watch?v=OHOpb2fS-cM)

| Mode | Model | Input | Output | Thinking | Tool use | Total | Seconds | Result |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Static | 3.1 Flash Lite | 62,499 | 688 | 0 | 0 | 63,187 | 21.91 | Original clip validation failed |
| Low resolution, 0.25 fps | 3.1 Flash Lite | 29,499 | 490 | 0 | 0 | 29,989 | 89.72 | Original clip validation failed |
| Low resolution, 0.25 fps | 3.1 Flash Lite | 29,527 | 592 | 0 | 0 | 30,119 | 17.48 | Three candidates passed numeric bounds checks on retry |
| Agentic | 4 Hydrogen | — | — | — | — | — | 1.43 | HTTP 503 |
| Agentic | 3.8 Flash | — | — | — | — | — | 20.11 | HTTP 503 |
| Bounded segment, 120–300 s | 3.1 Flash Lite | — | — | — | — | — | 17.37 | Initial HTTP 503 |
| Bounded segment, 120–300 s | 3.1 Flash Lite | 7,338 | 393 | 0 | 0 | 7,731 | 9.03 | One accepted clip, one rejected candidate |
| Transcript only | 3.1 Flash Lite | — | — | — | — | — | 6.61 | Initial HTTP 503 |
| Transcript only | 3.1 Flash Lite | 1,814 | 599 | 0 | 0 | 2,413 | 44.18 | Three candidates passed numeric bounds checks on retry |

Low resolution used about 53% fewer input tokens on this fixture. The published English subtitles used about 97% fewer input tokens than the initial static request and reserved zero YouTube video seconds. Both original full-video responses failed local validation. The successful bounded and transcript runs used revised validation and a shorter minimum clip duration. Repeating the bounded request used zero Gemini requests and generated a review sheet. Editorial usefulness, exact timestamp error and transcript accuracy await independent review. Agentic token savings remain unmeasured. [Published subtitle archive](https://mirror.freedif.org/blender/demo/movies/ToS/subtitles/)

The caption-first smoke run projected two SRT cues onto one two-second clip. One of one eligible clips reused captions, zero seconds went to ASR and zero Gemini tokens were consumed. The synthetic four-word text reference matched the exported text (WER 0). Word timing error was unavailable because this run used cue-level captions. Elapsed time was 2.112 s, sampled tree CPU was 2.219 s, and sampled peak tree RSS was 314,068,992 bytes. The fixture contains a tone and tests data handling. Speech recognition quality and real word alignment require annotated speech. Reproduce using the [caption pipeline example](CAPTION_PIPELINE.md).

On 2026-12-03 the Windows Intel x64 host reported 12 logical processors. Python 3.14.3 and FFmpeg/FFprobe 8.1.2 ran the test suite. Three timeline tests and one CLI integration smoke test passed in 2.952 seconds. The smoke export measured 1.655 seconds and 24,292 bytes for a 1.5-second clip from a three-second 320 × 180 black frame and tone source. These numbers describe that fixture only.

The test probes H.264 and AAC streams at 1080 × 1920, checks both durations within 50 ms, decodes the captioned frame and compares the source hash before and after rendering. Reproduce with `python -m unittest discover -s tests -v`.

For speech evaluation, record permitted footage, language mix, expected word timings and editor-selected moments. Compare WER, cue offset, speaker framing, visible cuts, perceived A/V sync, peak RSS, render speed and editorial usefulness. No ASR, face tracking or long-form performance measurements are available yet.

## Sprint 9 diagnostics on the owner's Malayalam vlog — local, December 8, 2026

Development diagnostic only (`Hd0DQzywopU`, 854×480 by owner choice, 957.498 s file, 958.0 s on YouTube). Not holdback or independent evidence. No provider request. Details: [SPRINT_9.md](SPRINT_9.md).

| Measurement | Result |
| --- | --- |
| Exported clip 595–653 s | 1080×1920, 30 fps, 58.000 s video and audio; −16.0 LUFS integrated, −2.9 dBFS peak, LRA 7.2 LU; no black, freeze or silence (−40 dB, 0.7 s) |
| Native analysis (saved report) | 1 request, 40,349 input / 803 output tokens, 958 YouTube s reserved; 2 nominated of 5 requested, 1 rejected at 1016–1076 s (source 958 s), 0 deduplicated, 1 shown |
| Shot index | 284 shots (227 cuts, 56 gradual) in 9.2 s on 2 threads; the boil-over window ranks 29th of 940 by boundary density |
| Coverage map | Refused by `duration-mismatch` at 0.5 s tolerance; with 0.75 s: 0 observations, 897.6 s without evidence, all three thirds insufficient; no local target covers 862–880 s |
| Audio transients | Clapping at 878 s ranks 1,630th of 1,916 |
| Motion activity | 0.291 at 862–880 s against 0.222 for the source |
| Framing in `fit` | Picture fills 31.6% of output height; median face 7.5% of output height against 23.8% in a 9:16 crop |
| Haar faces (diagnosis only), 2 samples/s | Faces in 47 of 116 samples, ≥2 faces in 16; all faces within one 9:16 window in 35 of 47; per-shot median-face crop keeps all faces in 18 of 47, 0 of 16 multi-face |
| Malayalam caption rendering | libass burn-in with the default Arial style shapes conjuncts correctly via macOS fallback fonts (visual check, one frame) |

## Sprint 23 smart offline and replay nominations — local, December 11, 2026

Development diagnostic only (Paalukachal `Hd0DQzywopU`, 957.498 s file, saved transcript and saved Most Replayed research data; Mac arm64). No provider, metadata or media request. Details: [SPRINT_23.md](SPRINT_23.md).

| Measurement | Result |
| --- | --- |
| `engine highlights --smart`, transcript only | 0.32–0.40 s wall clock; 5 picks; 35 stories refined, 20 pass the gates |
| `engine highlights --smart --source`, loudness, reactions and opening-picture checks | 4.6 s (loudness 0.8 s, reactions 3.1 s, 0 events); the same 5 picks with or without the heatmap |
| Most Replayed peaks | 8 of 100 markers (9.6 s each); 16 nominations, joining 11 stories; 0 replay-only picks; 2 of 5 picks hold a peak |
| Frozen fusion check (fitness vlog, cached audio) | Result identical to `storage/validation/sprint22/fusion-60.json` apart from elapsed time |
| Structural diagnostics on 16 owner-rated vlog clips (cached audio, picture from source) | 1 flag (late first word, owner 5/5); longest stretch without a change 4–10.5 s; trailing quiet ≤0.8 s |

## Sprint 24 English smart offline — local, December 11, 2026

NASA HWHAP 418 (65.6 min, existing fixture, MP3 hash verified, copied into MOV without re-encoding). Mac arm64, no provider, no model beyond the existing local Whisper.

| Stage | Wall time | Peak memory | Result |
| --- | ---: | ---: | --- |
| Local Whisper transcript (English, word timings) | 664.7 s | 1.78 GB | 634 segments, all with words, 90 % coverage |
| Fusion with audio evidence, English rules | 14.6 s (reactions 12.2 s, loudness 1.7 s) | not measured | 55 stories, 22 pass, 5 recommended (1 / 3 / 1 by third) |
| Fusion, Malayalam rules (before EDT-034) | same run | not measured | 54 stories, 0 pass, 0 recommended |

Development evidence: the `show-housekeeping` context cue was tuned on this episode. No human ratings. Kochi vlog (Malayalam) frozen run after the change: output identical apart from run IDs and timings. Evidence: `storage/validation/sprint24/`. [SPRINT_24.md](SPRINT_24.md)

## EVL-022 English podcast through live Studio — December 11, 2026

The Linux Foundation, "Should Open Source Developers Worry About EU Cyber Resilience Act?" (CC BY, 1698.9 s, two speakers, remote interview). Live Studio on `dc15cbc`, Mac arm64, normal workflow, no provider. Memory: one-second samples of the worker process tree.

| Stage | Wall time | Peak memory | Result |
| --- | ---: | ---: | --- |
| 480p download | 32.7 s | 172 MB | 114.4 MiB, 854 × 480 |
| Local Whisper Small transcript, English, word timings | 290.4 s | 1,687 MB | 486 segments, speech in 93 % of the source |
| Smart offline editorial stage | 8.3 s | 1,074 MB | 46 stories (18/15/13), 10 pass, 5 recommended (4/0/1) |
| Smart offline job in total | 298.7 s | 1,687 MB | 5 pending clips |

No human ratings yet; owner decisions pending. Evidence: `storage/validation/evl022/`. [SPRINT_25.md](SPRINT_25.md#evl-022-run-december-11-owner-approved-clips-ready-for-review)

