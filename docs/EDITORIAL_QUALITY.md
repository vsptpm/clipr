# Editorial quality and hybrid analysis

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

Tracking requires the optional `opencv-python-headless` dependency and an official YuNet ONNX model. Place the 2026 May model at `models/face_detection_yunet_2026may.onnx` or set `CLIPR_FACE_MODEL`. Clipr samples at most 240 frames per selected interval, follows a single confidently detected face, and uses a smoothed, speed-limited crop. The fallback handles insufficient single-face coverage. [OpenCV YuNet and model licence](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet)

The processing report includes encoding and tracking time, sampled CPU and peak RSS when psutil is installed, transcription time, output bytes, stream start and duration differences, and maximum crop velocity where tracking succeeds. Stream offsets measure container timing. Check perceived A/V and caption synchronisation against visible and audible events. Render metrics describe the tested platform and media.
