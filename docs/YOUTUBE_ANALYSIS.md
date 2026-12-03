# YouTube-native analysis

Public YouTube URLs are Clipr's analysis inputs. Run the CLI from the project root with the configured billing-disabled Gemini project.

```powershell
python -m engine youtube 'https://www.youtube.com/watch?v=OHOpb2fS-cM' --duration 734 --mode segment --segment 120 300 --min-duration 10 --clips 3 --confirm-analysis --output storage/youtube-bench/tears-segment.json --preview storage/youtube-bench/tears-review.html
```

Use the duration shown by the player or authorised YouTube metadata. Provide the metadata ETag or another known source revision with `--version` when available. The CLI normalises supported YouTube URL forms. Gemini's public-video availability rules apply to native video requests. Use permitted captions only. [Gemini video documentation](https://aistudio.google.com/docs/video-understanding)

| Mode | Input and purpose |
| --- | --- |
| `auto` | Provisional default. Uses qualifying captions first, then low-resolution native analysis when captions are unavailable. |
| `transcript` | Uses Gemini 3.1 Flash Lite and timestamped SRT/VTT via `--captions` or authorised YouTube retrieval via `--youtube-captions`. |
| `agentic` | Uses Hydrogen or 3.8 Flash with an Interactions API YouTube video part and `processing: "agentic"`. Requires linked processing call and result steps before accepting recommendations. |
| `low` | Static native analysis with low resolution and 0.25 frames per second. |
| `static` | Provider-default static processing as a benchmark baseline. |
| `segment` | Low-resolution static processing with source-time clipping offsets. |
| `hybrid` | Flash Lite transcript ranking with a capped number of native visual checks and cached stage results. [Editorial quality workflow](EDITORIAL_QUALITY.md) |

The model returns timestamps, title, hook, summary, editorial score, rationale, layout, caption style, description and hashtags together. Local validation discards invalid timestamps, invalid metadata and substantial overlaps without another AI call. Transcript excerpts are opt-in and come from the authorised captions. Recommendations remain estimates until reviewed. Each cached result is keyed by video ID, available version, model, prompt revision, input mode, language, transcript or video scope, and editorial preferences.

The quota ledger reserves the full input video duration for each native request, including a bounded segment or an unsuccessful request. Provider-side duration usage is unavailable in the response. The local safety margin applies to the documented eight-hour daily allowance. Reservations share the project and model rate limits. Full static analysis can exceed the local token envelope for long videos. Re-running the same successful request reads the cache. [Free-tier and input limits](https://aistudio.google.com/docs/video-understanding#youtube) · [Gemini rate limits](https://aistudio.google.com/docs/rate-limits)

## Preview and export

The optional review sheet uses the official YouTube embed. Serve the directory through a local HTTP server, such as `python -m http.server 8000 --bind 127.0.0.1 --directory storage/youtube-bench`, and open the generated page at that local origin. You can adjust the intervals, preview them and download an export timeline containing only approved clips. Embed parameters use whole seconds. The timeline retains finer precision. [YouTube player parameters](https://developers.google.com/youtube/player_parameters)

Analysis and preview require no source-file acquisition. For export, obtain an authorised local original matching the YouTube edit and confirm rights to edit and republish it. Pass the approved timeline and that local file to `python -m engine process` with `--confirm-rights`. The caption path can reuse permitted cues or run local Whisper on selected clips when needed.

## Comparison protocol

`python -m engine.youtube_benchmark MANIFEST --output storage/youtube-bench/matrix --confirm-analysis` runs the modes and writes per-mode reports plus a matrix. Each manifest row takes `url`, verified `duration` in seconds, optional `captions` relative to the manifest, and a `segment` pair of source seconds. Add the rights-cleared approximately 10-, 30- and 60-minute samples. Hold clip limits, language and preferences constant. Use the cache indicator to distinguish warm runs from provider requests.

Review the mode outputs against independent reference cuts. Record editorial usefulness, average absolute start/end error in seconds on matched cuts, and transcript word error rate against manually checked lines where text exists. Leave metrics unevaluated until reference data exists. Use measured input, output, thinking and tool-use tokens, HTTP failures, elapsed time and reserved duration alongside the quality review. A shorter segment examines less source material than full-video analysis and can miss highlights outside its window. See [measured results](BENCHMARKS.md).
