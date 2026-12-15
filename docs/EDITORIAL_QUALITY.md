# Editorial quality and hybrid analysis

## Review a promised payoff

Clipr checks payoff language in the title, hook, summary, rationale and narrative objective against located source evidence. The category rules identify likely reveal, outcome, result, transformation, punchline, conclusion or verdict claims. A candidate with no identifiable claim can still be a useful highlight. The current detector uses English wording and asks for source review when it lacks sufficient evidence.

Augment a saved analysis JSON with `editorialEvidence` records. Each record has a matching `videoId`, `event`, `modality` (`picture`, `speech` or `sound`), `origin`, `observation` and start/end source seconds. Use `local-media-review` or `reviewed-transcript` for intervals a reviewer has actually inspected. A model-only observation leaves the payoff unverified. See the [travel evidence fixture](../examples/editorial-travel-evidence.json).

Import the augmented report into Studio or use it as saved evidence. When the chosen range excludes a reviewed payoff, **Review payoff edit** opens a draft. Clipr proposes a nearby extension only if it fits the requested duration. For a later distinct interval, it can propose a chronological two-cut story that fits the same limits. Review speech, joins and composition before saving or approving. The verdict `payoff-included` means the located interval is in the edit. Narrative truth, pacing and publishability still require review.

Saved-evidence planning carries forward timed observations and their roles from existing story proposals as well as continuous candidates. A stored narrative can represent setup and payoff, action and outcome, question and answer, preparation and result, journey and destination, before and after, demonstration and verdict, or setup and punchline. Each retained cut needs a source-matched interval, a purpose and a concrete speech, visual or sound observation. A malformed or overlapping sequence is skipped. Both planners can reuse the supported intervals, and the association retains unverified status. The same interval and assembled-duration checks apply. An older report with no observation for the payoff still requires source review.

Fresh visual story requests ask the model to locate the outcome, including in later scenes, and to use separate cuts when a continuous edit would exceed the duration limit. The change uses the existing story response schema and adds no request to the pipeline. Live validation of the revised instruction remains pending. [Travel investigation](BENCHMARKS.md)

## Caption fidelity

Verbatim dialogue is the default caption text mode. Choose **Condensed dialogue** for deliberate summaries and **Editorial overlay** for independent text. Overlays use the upper preview and render position and do not enter dialogue comparisons. Condensed dialogue and overlays do not use word-level highlighting.

When a permitted reference subtitle track is attached, Studio compares manual cues in source time. It reports missing, inserted and substituted tokens, timing differences, and likely wrong-segment matches. Checks support mixed scripts and preserve edited text and time values. A mismatch is advisory. A cue outside the actual source or an invalid timeline still fails timeline validation. Retained story cues crossing a trim boundary are flagged and clipped when rendered.

The comparison folds case and punctuation without changing displayed text. It measures agreement with the supplied track and leaves actual speech accuracy unverified. The education fixture compares edits with published timed text. No automatic transcript is treated as ground truth.

Use `python -m engine youtube URL --duration SECONDS --mode hybrid --captions TRACK.srt --confirm-analysis`. Clipr asks Flash Lite to rank transcript candidates, flag specific visual questions and group closely related topics. The default budget checks at most one flagged window with a two-second buffer on either side. Set `--visual-budget 0` for transcript-only operation or `--force-visual` to request verification even when the transcript model supplies no visual question. A failed visual call preserves the original transcript cuts. Separate stage caches allow a later run to retry the missing work.

`--visual-budget 2 --probe-batch` explicitly trials multiple offsets in one Interactions request. Clipr enables batching by default for a model only after a successful response refines all submitted windows. Provider 429s cool down the project, and transient server or connection errors can receive one jittered retry within local quota. Agentic analysis remains experimental and requires linked processing steps. The quota ledger conservatively reserves the full source duration for each video part sent, even when that part uses offsets.

AI scores rank candidates. To collect an independent review with the scores and generated descriptions hidden, run:

```
python -m engine.editorial_review analysis.json --output blind-review.json
python -m engine.editorial_review analysis.json --review completed-review.json --output scored-review.json
```

Watch the original media and mark the exact start and end for the same moment. Score each dimension from 1 to 5. A 1 indicates a substantial problem, 3 indicates usable with edits, and 5 indicates the dimension works as-is. Leave an unevaluated cut out of the completed review and report how many were reviewed. If a candidate has no matching moment, record that in reviewer notes outside the matched-cut MAE calculation.

| Human dimension | Evidence to consider |
| --- | --- |
| Opening hook | The first seconds create a specific reason to continue. |
| Standalone context | A new viewer can identify the speaker's point without the preceding video. |
| Story completeness | The segment contains a setup and payoff or a complete explanation. |
| Information value | The clip makes a useful and specific point. |
| Emotional engagement | The human reaction or stakes are clear. |
| Visual relevance | The picture supports the moment and fits the crop. |
| Sentence boundaries | Spoken thoughts begin and finish cleanly at the chosen cuts. |
| Overall suitability | The moment works at short-form pacing and length. |
| Start and end accuracy | The evaluator derives two independent source timestamps for the same moment. Clipr reports absolute error and mean absolute error separately for each edge. |

## Vertical export

Use `python -m engine process --input AUTHORISED.mp4 --timeline APPROVED.json --language en --framing track --tracking-fallback fit --normalise-audio --confirm-rights`. The existing caption path can reuse supplied subtitles and use the local Whisper and alignment options. The timeline saves framing mode and crop keyframes. Use `--framing center` for a fixed crop or `--framing fit` for a blurred portrait background.

Tracking requires the optional `opencv-python-headless` dependency and an official YuNet ONNX model. Place the 2026 May model at `models/face_detection_yunet_2026may.onnx` or set `CLIPR_FACE_MODEL`. Clipr samples at most 240 frames per selected interval, follows a single confidently detected face, and uses a smoothed, speed-limited crop. Follow one face follows each stretch of a second or more that shows a single face and shows the whole picture over a blurred surround for the rest (RFM-016); the fallback handles a clip with no such stretch, and the finished export says which happened (RFM-017). [OpenCV YuNet and model licence](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet)

The processing report includes encoding and tracking time, sampled CPU and peak RSS when psutil is installed, transcription time, output bytes, stream start and duration differences, and maximum crop velocity where tracking succeeds. Stream offsets measure container timing. Check perceived A/V and caption synchronisation against visible and audible events. Render metrics describe the tested platform and media.
