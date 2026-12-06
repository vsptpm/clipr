# AutoClip evaluation

December 6, 2026. An isolated look at [AutoClip](https://github.com/zhouxiaoka/autoclip) to decide whether it can speed up Clipr or solve its open blockers. About one hour of the two allowed was used.

## Recommendation

**B. Selectively reuse AutoClip components.** Four small, self-contained pieces address open Clipr tasks, and each was run here on Clipr's fixtures. AutoClip is not a better foundation: it does not solve Clipr's two hardest blockers, and its highlight quality could not be measured without a language-model request.

| Option | Verdict |
| --- | --- |
| A. Continue unchanged | Leaves measured gains unused: sentence-safe cut points and a tested design for active-speaker framing |
| **B. Selective reuse** | **Preferred.** MIT licence, pure-Python modules, no new model, each maps to an open task |
| C. AutoClip as the foundation | Not supported by evidence. Same speech model family, so Malayalam fails the same way. No answer to late visual events. A large application with its own services to adopt |

## How it was evaluated

- Cloned to `learn/autoclip-eval/repo`, outside Clipr. Commit `be2b1bc9dcf79d91274962f64fdcc0a855392d7f`, version 1.6.9 in `pyproject.toml`.
- **The application was not installed or started.** Its highlight pipeline needs a language model, by API key or a local model, and neither was approved. Its installers and on-demand runtime downloads were not run.
- Single modules were loaded from the checkout without the package start-up code, and run with Clipr's Python environment on Clipr's rights-cleared fixtures. Harness and results: `learn/autoclip-eval/harness` and `learn/autoclip-eval/out`.
- No network request, no model download, no Gemini request, no paid service. Crash reporting is off without a `SENTRY_DSN`, and none was set. The held-out vlog was not used. Clipr's code was not changed, and Studio was not touched.

Everything under "Measured here" was run. Everything under "From the code" or "Claimed" was read and not run.

## What AutoClip is

From the code and the README:

| Item | Finding |
| --- | --- |
| Licence | MIT |
| Size | 2,454 tracked files. Python backend (FastAPI, SQLAlchemy, optional Celery and Redis), React frontend, Tauri desktop shell, MCP server |
| Python | 3.11 or later |
| Highlight discovery | A language model reads the transcript. Cloud providers or a local server (Ollama, LM Studio). Prompts are written in Chinese |
| Speech recognition | faster-whisper (tiny to large-v3) or SenseVoice, both downloaded on demand. Cloud speech services as options |
| Framing | OpenCV YuNet face detection, bundled, plus mouth-motion and transcript speaker labels |
| Telemetry | Sentry crash reports, PostHog analytics, a sponsor promotion client. Sentry is off in a source checkout without a DSN |
| Windows and CPU | Windows builds exist. The modules run here worked on CPU. One failure with FFmpeg 8.1.2 is reported below |

## Findings by area

### Long-form transcript chunking

From the code (`backend/pipeline/clip_finder.py`): the transcript goes to the model as `id|time|text` rows. Long sources are split into windows of about 60 minutes with 4 minutes of overlap for cloud models, and about 20 minutes or 12,000 characters for local models. Windows are analysed in parallel and overlapping picks are merged.

Measured here on the 2 h 9 min court transcript: 3 cloud windows, or 12 local windows of 11 to 13 minutes.

This chunks text for a model. It does not chunk audio. AutoClip recognises a whole file in one pass, with no stored stages. Clipr's resumable 600-second audio chunks have no counterpart there.

### Highlight discovery, scoring and deduplication

From the code:

- The model returns clips as **row numbers**, not times, with a title, a reason and one score from 0 to 1. Clips under 0.7 are dropped, with a minimum and maximum count by source length.
- Deduplication is by time overlap only: a clip sharing more than a set share of the shorter clip with a better-scored one is dropped. There is no semantic deduplication.
- For a source over 30 minutes the target clip length is 2 to 6 minutes, with a floor of 90 seconds. That is longer than a Short.
- If the model fails, a deterministic slicer cuts at pauses and sentence ends and ranks by speech rate, hook words and audio energy.

Measured here, the deterministic slicer only, on the court recording: 8 clips in 4.7 s, 79 to 192 s long, none overlapping, all starting and 7 of 8 ending at a sentence boundary. Its titles are the first words of the clip ("Well", "And second"). It is a safety net, not a highlight finder.

**Not measured: highlight relevance and completeness.** That needs a model request on AutoClip's side and on Clipr's. No comparison of editorial quality is claimed.

### Timestamp grounding

From the code: because the model answers in row numbers, it cannot invent a time. Every clip is then snapped to subtitle cue edges, extended or trimmed to the length limits, and merged with neighbours it overlaps (`quality.refine_timeline`).

Measured here: 100 ranges shifted by up to 3 s were all returned on exact cue edges. 48 were merged into neighbours and 69 were stretched to the 90-second floor, so the routine also changes which clips exist, not only where they start.

This is a strong fit for Clipr's transcript-first route. It does not help with Clipr's open timestamp faults on visual events, where there is no transcript row to point at.

### Sentence-safe cut points

`backend/services/studio/boundaries.py`, 415 lines, no model needed. It moves a cut to the start and end of a complete sentence, cutting inside a subtitle row when the sentence ends there.

Measured here, 300 random cuts of 30 to 60 s on the court transcript, checked against Whisper's measured word times:

| Cut lands within 1 s of a real sentence boundary | Subtitle row edges | After AutoClip's routine |
| --- | ---: | ---: |
| Start | 41.7% | 89.7% |
| End | 40.7% | 91.0% |
| Start, within 0.3 s | 39.3% | 85.3% |
| End, within 0.3 s | 35.7% | 38.3% |

Ends moved by a median of 3.9 s. The routine has only row text and no word times, so its end cuts are estimates: median 0.4 s from the measured word end. Clipr has measured word times, so the same idea would land closer in Clipr than it does in AutoClip.

### Active-speaker detection and portrait reframing

From the code (`backend/services/studio/framing.py`, 1,729 lines): shots are split at cuts and dissolves, each shot is sampled once a second with a pair of frames 0.25 s apart, YuNet finds faces, and the difference between the two frames inside the mouth box decides who is talking. Turned heads are never the crop centre. Groups that do not fit are shown whole on a blurred backdrop. Speaker labels in the transcript bind names to positions. No new model: Clipr already uses YuNet.

Measured here on the Wikitongues recording, one speaker facing the camera, 180 s in four 45-second scenes:

| Measure | Result |
| --- | --- |
| Looks with a frontal face | 180 of 180 |
| Looks judged talking | 180 of 180 |
| Horizontal face centre | 0.45 to 0.49, spread 0.02 to 0.03 |
| Track | One steady crop per scene |
| Time | 0.08 to 0.10 of real time |

**Not measured: choosing between two people.** No rights-cleared two-person video is on disk. The mouth-motion threshold is 4.0 and the lowest tenth of talking looks measured 14 to 22, which says nothing about a silent listener.

**Defect found.** With FFmpeg 8.1.2 on this machine, one unbroken shot of 60 s makes AutoClip's frame-selection expression too large, FFmpeg stops with "Cannot allocate memory", the error is swallowed and the scene silently falls back to the whole frame. Shots of 45 s worked. A static-camera podcast is exactly one long shot. AutoClip ships its own FFmpeg in its desktop builds, which may behave differently.

AutoClip also refuses OpenCV 5, which Clipr has. Its stated reason concerns a different model. The harness bypassed the check and YuNet worked.

### Captions

`backend/services/studio/caption_layout.py`, 365 lines, no dependencies. It cuts text into clauses at punctuation, keeps each screen to two lines and shares time by displayed width.

Measured here on 600 court transcript rows at a width limit of 18, chosen for this test: 842 screens, none over two lines, no line over the limit, every word kept in order, 7.7% of lines ending on a function word such as "the" or "of". Twelve seconds of Malayalam text was laid out in three two-line screens with no letter cluster split.

Not measured: rendering, fonts and caption timing in an export. Only a Chinese Noto font and display fonts are bundled, so Malayalam glyph shaping in AutoClip's renderer is unverified. Clipr's shaped Malayalam rendering has no counterpart that was confirmed.

### Malayalam and mixed-language support

From the code:

- The language list for speech recognition has 11 languages. **Malayalam and Hindi are not in it.** Only automatic detection would reach them.
- The recognisers are stock Whisper models and SenseVoice (Chinese, English, Japanese, Korean, Cantonese).
- The interface is translated into 20 languages including Hindi. That is the screen text, not speech support.

Clipr measured stock Whisper Small at 99% error on Malayalam on December 5. AutoClip uses the same model family with no Malayalam model, so it offers nothing for CAP-012. This is inference from the code and Clipr's own measurement. AutoClip's recogniser was not run.

## Comparison with Clipr

| Area | AutoClip | Clipr | Evidence |
| --- | --- | --- | --- |
| Highlight relevance and completeness | Not measured | Not measured on podcasts | Needs model requests |
| Long sources | Whole-file recognition, text windows for the model | Resumable audio chunks, stage store, 2 h 9 min measured. Analysis still limited to 60 minutes | Code, and Clipr's benchmark |
| Timestamp grounding from a transcript | Row numbers plus cue snapping | Not built for the transcript route | Measured: 100 of 100 on cue edges |
| Sentence-safe cuts | 90% within 1 s of a sentence boundary | Recogniser segments end on a sentence 32% of the time | Measured on the same recording |
| Active speaker | Mouth motion plus transcript labels | Single-face tracking and two-face splits. Nothing chooses the speaker | Measured on one speaker only |
| Captions | Two-line clause layout | Three-line cues that break mid-sentence are an open task. Shaped Malayalam rendering exists | Measured layout only |
| Malayalam speech | Not selectable, stock models | Stock model fails. A fine-tune reaches 13.6% character error and is too slow | Clipr's benchmark |
| Late visual events | Vision calls on still frames, not examined | Open blocker | Not examined |
| Speed | Slicer 4.7 s for two hours. Framing 0.09 of real time | Shot index and face tracking not compared on the same clip | Measured, AutoClip only |
| Memory | Under 100 MiB for the modules run | — | Measured |
| Provider cost control | Per-job budgets and retries | Quota ledger, reservations, cache | Code |

No end-to-end clip was produced by AutoClip here, so no framing, caption or timing comparison of finished exports exists.

## Reusable components

All MIT. Reuse means porting the idea or the module with attribution, after review. Nothing has been copied into Clipr.

| AutoClip component | What it gives | Clipr task | Effort | Confidence |
| --- | --- | --- | --- | --- |
| Row-number answers and cue snapping (`clip_finder.py`, `quality.refine_timeline`) | A model that cannot invent a time on the transcript route | EDT-007, LFA-002 | Small: a prompt format and a validator | High. Measured |
| Sentence bounds (`boundaries.py`) | Clips that start and end on whole sentences | EDT-007, CAP-003 | Small. Better with Clipr's word times | High. Measured |
| Text windows with overlap and overlap deduplication (`clip_finder.py`) | A worked design for chunked discovery | LFA-002, EDT-006 in part | Small. Time overlap only, so semantic repeats remain | Medium |
| Mouth-motion speaker choice with shot awareness (`framing.py`) | Active-speaker framing with no new model | RFM-002 | Medium to large: 1,729 lines, tuned thresholds, and the long-shot defect to avoid | Medium. One speaker measured, two not |
| Two-line clause layout (`caption_layout.py`) | Cues that break at punctuation | CAP-003 | Small | Medium. Layout measured, rendering not |
| Deterministic slicer (`local_fallback_slicer.py`) | Candidates when the provider is unavailable or deferred | EDT-006 shortfall, as a fallback | Small | Low to medium. Weak titles and ranking |

Nothing reusable was found for CAP-012 (Malayalam recognition), EVD-009 and EVD-024 (late visual events), or LFA-003 (resumable stages).

## Why not adopt it whole

- It leaves Clipr's hardest blockers where they are: Malayalam speech and timestamps for visual events.
- Its long-source clips are 90 seconds to 8 minutes by design. Clipr targets Shorts.
- It recognises a whole file in one pass. A two-hour source that is interrupted starts again.
- Adopting it means taking on a desktop shell, a web service, analytics, crash reporting and sponsor promotion code, and prompts written in Chinese.
- Its editorial quality is unmeasured here. A substantial advantage was not demonstrated, which is the test option C sets.

## Limits of this evaluation

- No language model ran, so highlight selection, titles and scoring were read, not observed.
- The application, its installer, its renderer and its speech recognition were not run.
- Framing was measured on one single-speaker clip.
- Sentence boundaries were judged against Whisper's punctuation and word times, not a human annotation.
- One hour, one commit.

## Suggested next step, for review

If option B is accepted: build EDT-007 and LFA-002 on the English transcripts with row-number answers and sentence bounds from the start, and take the framing design into RFM-002 once a two-person fixture exists. Each needs a roadmap decision first. Running AutoClip end to end for an editorial comparison would need approval for a model, local or by key.
