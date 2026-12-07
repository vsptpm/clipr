# Clipr Sprint 6 · December 7, 2026

## Baseline and live Studio

The main worktree began clean and matched `origin/main` at `cc701a8`, which already included sprint 5. The sibling worktree was preserved. The existing Studio launcher was restarted when all 27 jobs were terminal. The API and frontend returned HTTP 200 and the worker heartbeat was current. SQLite quick and foreign-key checks passed before and after the restart. One unrelated Studio job completed subsequently. Browser validation uses separate ports, job storage, render locks and quota state.

## CAP-014 and AUD-005

- At a selection boundary a dialogue cue keeps only whole words supported by recognised or audio-aligned times that match the displayed wording. For an untimed partial cue, the editor preserves its input for further trimming and withholds its text in preview and export. Editorial overlays can be clipped by time. Cue provenance stays on the original source clock. Word timing is shifted with edits and mapped through story playback speed and joins.
- Normalised exports get at most one additional AAC pass if the encoded file fails its loudness or true-peak gate. The pass copies the picture, limits gain to ±3 dB, and uses an oversampled peak limiter only where gain alone would drop speech below the loudness floor. The original encode is kept if the attempt fails either audio gate, changes the video timing or fails audio/video timing checks. Stories containing original-level audio skip the whole-output correction.
- The gate passed on 11 speech-bearing exports from NASA, the court argument and the MRI lesson, and on one Travel music export. The two high-peak NASA cases ended at −16.1 and −16.0 LUFS, both at −2.2 dBTP, with zero measured envelope lag and a 10 ms audio/video duration difference. The late court highlight improved from −17.2 to −16.6 LUFS and finished at −1.8 dBTP. A second court highlight initially measured −17.5 LUFS and reached −16.7 LUFS with one +0.75 dB correction. It had zero envelope lag and a 16 ms audio/video duration difference. The MRI exports measured −15.9 and −16.0 LUFS with peaks of −2.8 and −2.9 dBTP. The silence fixture was left at source level.
- All five measured cuts on the long court fixture lined up with their source audio at 0 ms. The screen text on its 30-second export contained 16 of 17 exact cue matches to the saved transcript. Full transcription fidelity remains outside that boundary check.
- Local measurements are in `storage/validation/sprint6/audio.json`, the `audio-continuity` and `audio-education` subfolders, and `storage/validation/long/sprint6-court-study.json`. The NASA and Travel study reused its generated filenames. Prior published measurements remain in [BENCHMARKS.md](BENCHMARKS.md).

## EDT-012 · Live sentence-role assignment

One request per existing NASA moment was sent using the verified Gemini 3.1 Flash Lite text route. Only transcript rows with stable IDs went in. Developer role labels, edited cuts and duration budgets were withheld. The quota guard recorded 11 prior calls for the provider day, zero in the previous minute and no cooldown. The reserve estimate was 12,155 input tokens across nine calls, paced at four per minute. There were nine responses with no retries, comprising 4,603 input and 4,904 output tokens and zero YouTube seconds.

| Moment | 60-second decision | 90-second decision |
| --- | --- | --- |
| 1 | Requires at least 67.2 s | 77.58 s assembly |
| 2 | Requires 105.01 s | Same refusal |
| 3 | Requires 121.48 s | Same refusal |
| 4 | Omission would change meaning | 82.71 s assembly |
| 5 | Requires 73.50 s | 73.50 s assembly |
| 6 | Requires 122.75 s | Same refusal |
| 7 | Requires 102.11 s | Same refusal |
| 8 | Multiple rows of one sentence had different roles | Same structural rejection |
| 9 | Requires 80.66 s | 80.66 s continuous cut with boundary padding |

Both budgets were replayed from identical responses. The standalone narrative CLI defaults to 60 seconds. Pass `--budget 60 90` to run the longer opt-in configuration. The four 90-second passes comprise three multi-cut stories and one continuous cut. The blind pack pairs each with a rendition of its whole source moment. It includes anonymous labels, playable audio and a blank CSV. Record duration and listening preference separately. Open `storage/validation/sprint6/narrative/blind/index.html`. The identity key is a separate file in the parent directory. Independent review is pending.

The shared ledger went from 95 calls and 545,522 input / 28,174 output to 105 calls and 676,400 input / 35,277 output. The ninth study request was followed by a separate Studio analysis using 126,275 input and 2,199 output tokens. Those tokens are excluded from EDT-012. Offline replay, exports and the browser sandbox made zero Gemini calls.

## RFM-002 · Shot framing and independent labels

The opt-in research plan uses an exact shot index and independent YuNet tracks for each shot. For stable close-ups it holds a fixed crop. For moving faces it uses smoothed tracks. For an uncertain or small-face shot it fits the frame. When two valid faces are stable, the existing speaker scorer may supply a crop if it passes attribution checks, with split as fallback. A visible face on its own is recorded as visual evidence only. The production framing path retains its existing defaults.

The annotation pack reads the authorised Mercatus recording after a checksum check. Open `storage/validation/sprint6/framing/annotations.html`, enter a reviewer ID, select an excerpt, label turns and camera cuts, and draw face boxes on paused frames. Download the JSON to preserve progress. The pack excludes predictions. Measure independent face containment, speaker accuracy and handoff delays only once there are labels. The benchmark's detector-derived containment uses the same YuNet family as the framing system and reports only geometry on detected boxes.

The benchmark found 59 shots across ten 60-second excerpts. Fixed portrait crops covered 209.1 seconds, tracked crops 206.0 seconds and fit fallback 184.9 seconds. All 1,670 valid detected boxes were within the planned picture, including boxes retained by fit. No shot used speaker attribution. The largest cumulative crop travel within a single shot was 0.511 of the source width. None of these counts captures faces the detector missed. Shot indexing and decision latency was 6.18–18.73 seconds per excerpt under concurrent local test load, with 1.95–5.67 seconds of Python CPU time. The latter excludes FFmpeg. The comparable whole-excerpt framing runs took 2.88–10.73 seconds without speaker scoring and 8.04–28.54 seconds with it. The local five-shot sample, `e01-shot-framing.mp4`, uses the existing Story renderer. Per-shot framing remains a research workflow.

## LFA-013 · Long-source Studio

The isolated browser run reproduced a failed middle window between two successful windows and preserved both completed windows and their candidates when retrying the middle. The partial result provided the two available candidates before the retry. A deterministically scheduled sandbox job was cancelled and retried in Processing. It reused all completed windows. The run attached a generated 60-minute source, previewed, trimmed and exported a clip from the last three minutes. A 3,601-second project was rejected. Local transcript and export limits have separate backend tests. The test used the supported production limits. A concurrent file-deletion race on the Studio status route was reproduced and fixed.

Cancellation during an in-flight subprocess has backend coverage. The browser verifies a scheduled job and the highlight route's partial result. The recognition-specific **Continue without failed parts** button still needs a browser run with a failed recognition chunk.

## Malayalam and visual research

The diagnostic reran only the existing continuous recording and reproduced 35 edits over 169 whole-run words: 29 substitutions, four deletions and two insertions. Measured by the recognisers' token-derived anchors, only 1 of 35 disagreements was within 0.5 seconds of a join, 3 within one second and 7 within two seconds. Of 171 aligned operations, 7, 18 and 40 respectively were inside those bands. Disagreements were spread through chunk interiors on this fixture. The 0.5-second overlap and inferred word grouping preserve source coordinates, and native CTC emissions stay distinct from inferred ends. The gap-removal language probe abstained on the mixed window and on a Malayalam shoulder mislabelled English at low confidence. Independent conversational Malayalam-English references and timed words remain needed. The diagnostic measures recogniser disagreement. No equivalent read-speech comparison was repeated. Sherpa INT8 and the hybrid route remain experimental. [Prior measurements](MALAYALAM_HYBRID_RESEARCH.md)

The frozen visual baseline remains the default. The enhanced scorer remains opt-in. The holdback fixtures were neither tuned nor rerun. A new independent source is required for another visual prioritisation comparison. [Frozen results](VISUAL_PRIORITY_HOLDBACK.md)

## Final verification

- On clean commit `d879860`, 293 Windows backend tests, 139 isolated browser checks across all eight suites, TypeScript and the isolated Next.js production build passed. The browser sandbox used zero Gemini calls and zero YouTube seconds.
- Live Studio was healthy at the final check after the initial idle restart. The frontend and API responded, the worker heartbeat was current, and SQLite quick and foreign-key checks passed. The live database held eight projects, 13 clips and 28 terminal jobs. The verified feature changes ran in the isolated sandbox after the baseline restart.
- Independent listening, speaker annotation and conversational Malayalam references remain pending. The technical evidence here does not establish publishing quality, speaker attribution accuracy or verified Malayalam word alignment.
