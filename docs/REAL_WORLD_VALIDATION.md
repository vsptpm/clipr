# Real-world validation summary

December 4, 2026 · Windows, local Studio, Gemini free tier. Measured figures are in [Benchmarks](BENCHMARKS.md) and [Gemini reliability](GEMINI_RELIABILITY.md). Sources and licences are in the [source manifest](../examples/validation-sources.json).

## What was run

Four Creative Commons YouTube uploads went from pasted URL to a played MP4 in Studio, driven through Chrome: travel (speech-light), education (speech-driven, with subtitles), a gaming trailer and a Chinese-language cooking video. Analysis mode was automatic and no timestamps were supplied. Manual corrections (trim, layout, caption text, convert to story, add and reorder cuts) re-exported with zero Gemini tokens.

| Source | Route chosen | Why | Live requests to first accepted cut |
| --- | --- | --- | ---: |
| Travel | Visual-first | Content hints suggest visual highlights | 3 (two failed before fixes) |
| Education | Hybrid | Dialogue available, visuals verified selectively | 1 |
| Gaming | Visual-first | No qualifying caption track | 1 |
| Food | Visual-first | No qualifying caption track | 1 |

## Defects found by use and fixed

- Default video analysis always failed with HTTP 400 because the response schema had too many states. Array limits moved from the schema to local validation.
- Every candidate was rejected when the model rounded the video end up to a whole second, and no reason was saved.
- Uploads over 10 MB failed through the web proxy.
- Automatic exports padded the picture with black: travel with baked letterbox bars, then gaming and food. Bars are detected and removed, scenery defaults to a centre crop, and protected content uses blurred fit.
- An export failed when a cut ended at the container end, 40 ms past the picture stream.
- The caption editor refused real subtitle timings, the preview replayed the previous export, and job errors showed a raw Python dictionary.
- A local copy that was a different edit from the YouTube upload was accepted silently. Setup now blocks a mismatch over two seconds.
- The review pack overwrote exports when two projects shared a source.

## Usability

One command starts everything: `start.cmd`. It checks Python packages, FFmpeg, Node.js, the Gemini configuration and disk space, waits for readiness, and stops all services together. Studio shows worker and Gemini state, storage use, quota waits with the next eligible time, readable failures, cancel, retry and delete. Light, Dark and System appearances are covered in [Studio](STUDIO.md).

## Remaining quality limitations

The [editorial evaluation baseline](EDITORIAL_EVALUATION.md) inventories the shipped review pack, explains the failure evidence and directs reviewers to the blind viewing package.

- **Payoff.** The travel highlight missed the overlook its own rationale promised. No automatic food cut reached the finished dish. Studio flags this on the card but does not fix it.
- **Framing.** An uncropped 16:9 source fills a third of a vertical frame even with blurred fit. Centre crop clips off-centre subjects. There is no subject-aware crop for screen or food content.
- **Captions.** Without a subtitle file and with no local speech model configured, exports have no captions. Source subtitles produce long three-line cues split mid-sentence.
- **Candidate count.** Five were requested; one or two came back per source.
- **Classification.** Titles alone left the gaming trailer and the Chinese-titled food video unclassified, and renaming a project changed its analysis route.
- **Model timestamps.** One cut started after the video ended and one ran 52 s past the end. Both were rejected locally.
- **Schema.** Compact planning saved 51-64% of tokens across four pairs. On the only pair with two candidates it chose a different cut from full. Full stays the default.
- **Quota.** Each native-video request reserves the whole source duration, including failed ones. Two fixes cost a day's wait for gaming and food.
- **Not done.** Independent human ratings: every sheet in `storage/validation/review-final-2026-12-04.zip` is blank. Only four of fourteen categories were run. Nothing was tested outside Windows and Chrome.
