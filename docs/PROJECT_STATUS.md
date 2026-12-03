# Clipr project status

Updated December 3, 2026.

## Phase 3 · professional editing and Studio

The initial Studio connects a Next.js dashboard and editor to FastAPI, a SQLite job queue and the existing engine. It supports project creation, source attachment, analysis import and execution, candidate decisions, timeline edits, export jobs, cancellation, retry and playback. The engine supports four caption templates, pose-independent split controls, and automatic layout with confidence fallbacks.

The authorised Blender open-movie sample was exported through the Studio API and worker, played in Chrome, corrected in the caption editor, and re-rendered. A separate Studio analysis job reused the selection cache and published three candidates without calling Gemini. Quota-deferred Studio jobs persist with a retry time and release the worker for other work. Real speech-recognition and alignment accuracy, independent editorial ratings, automatic multi-person accuracy, and macOS/Ubuntu benchmarks remain pending. See [Studio setup](STUDIO.md) and [Phase 3 benchmarks](BENCHMARKS.md).

## Phase 2 · editorial quality and vertical export

Hybrid analysis, per-stage and project usage, bounded retries, topic deduplication, an independent editorial rubric, and optional YuNet framing are implemented. Approved timelines can select centre crop, fit with blur or single-face tracking and request audio normalisation. The fixture manifest covers educational talks, interviews, a Kerala podcast, Malayalam, mixed language and visually driven sources with documented reuse provenance. Eighteen automated tests passed.

Remaining work includes independent ratings and source-timestamp annotations, reliable multi-window verification, permitted caption tracks for paired transcript comparisons on the expanded dataset, and macOS/Ubuntu resource tests. See [benchmarks](BENCHMARKS.md) and the [review and export workflow](EDITORIAL_QUALITY.md).

## YouTube-native work

The standalone YouTube command provides transcript-first, native agentic and low-resolution analysis, plus static and segment comparisons. It returns editorial metadata and per-request token, latency and duration reservation data. The embedded review sheet supports trim adjustment and exports approved clips. Fifteen automated tests passed.

The 12-minute open-movie trial produced three transcript-first candidates, three low-resolution candidates and one bounded-segment candidate that passed numerical validation. Repeating the bounded request used the cache. Both advanced agentic models returned HTTP 503. The roughly 30- and 60-minute comparisons need rights-cleared public fixtures. Verified agentic execution and independent editorial, timing and transcript assessments remain pending. [YouTube analysis](YOUTUBE_ANALYSIS.md) · [Benchmarks](BENCHMARKS.md)

## Working now

- The local CLI probes MP4/MOV media and exports validated timelines as vertical H.264/AAC MP4. It supports SRT/VTT caption reuse, source-to-clip timestamps and manual correction.
- The official SDK authenticated and listed 28 model IDs. The router selects from ordered models that have passed the relevant probe. SQLite stores model evidence, per-model and shared quota reservations, token usage, cached selections and deferred jobs. The CLI resumes due jobs. Analysis and rendering each have one slot.
- Flash Lite selected two clip intervals from a synthetic transcript and rendered both. It reused captions for both clips, ran zero local transcription and used 87 input plus 92 output tokens in one request. Project defaults are 60 minutes maximum source duration and five requested clips.
- The production Files API path also selected and rendered one synthetic clip with Flash Lite. It used 165 input plus 56 output tokens in one request. The output probe confirmed 1080 × 1920 H.264 video with AAC audio.
- Repeating the transcript project hit the selection cache and rendered both clips with zero Gemini tokens.
- Twelve tests passed, including live FFmpeg output, cache reuse, shared quota limits, simulated HTTP 429 and 503 behavior, and persistence of deferred work.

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

1. Compare Hydrogen and 3.8 Flash on the same authorised long-form footage with static and agentic processing. Record tokens, latency, editorial quality and validation failures.
2. Retry Gemma text evaluation and verify additional fallback models. Confirm separate Live API availability before evaluating Transcribe Live.
3. Review highlights against real speech footage. Add richer editorial scoring and refine trim edges with speech timing.
4. Benchmark Whisper and forced alignment on annotated English, Malayalam, Hindi and mixed speech. Verify YouTube caption retrieval with an editable video and account OAuth token.
5. Add face tracking, an always-running queue worker, the private API and editor. Verify the target host before deployment.

[Architecture](ARCHITECTURE.md) · [Quota policy, privacy and SDK commands](COST_ANALYSIS.md) · [Implementation plan](IMPLEMENTATION_PLAN.md)
