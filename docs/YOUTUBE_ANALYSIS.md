# YouTube-native analysis

Public YouTube URLs are Clipr's analysis inputs. Run the CLI from the project root with the configured billing-disabled Gemini project.

```powershell
python -m engine youtube 'https://www.youtube.com/watch?v=OHOpb2fS-cM' --duration 734 --mode segment --segment 120 300 --min-duration 10 --clips 3 --confirm-analysis --output storage/youtube-bench/tears-segment.json --preview storage/youtube-bench/tears-review.html
```

Use the duration shown by the player or authorised YouTube metadata. Provide the metadata ETag or another known source revision with `--version` when available. The CLI normalises supported YouTube URL forms. Gemini's public-video availability rules apply to native video requests. Use permitted captions only. [Gemini video documentation](https://aistudio.google.com/docs/video-understanding)

| Mode | Input and purpose |
| --- | --- |
| `auto` | Uses title, description and permitted captions as category hints. Selects transcript-first for speech-led projects with qualifying captions, hybrid for other captioned projects, or sparse native video for picture-led or sound-led projects and when captions are unavailable. |
| `transcript` | Uses Gemini 3.1 Flash Lite and timestamped SRT/VTT via `--captions` or authorised YouTube retrieval via `--youtube-captions`. |
| `agentic` | Uses Hydrogen or 3.8 Flash with an Interactions API YouTube video part and `processing: "agentic"`. Requires linked processing call and result steps before accepting recommendations. |
| `low` | Static native analysis with low resolution and 0.25 frames per second. |
| `visual-first` / `audio-visual` | Explicit editorial strategy overrides. Both use the sparse native YouTube video input, with instructions tailored to the strategy. |
| `static` | Provider-default static processing as a benchmark baseline. |
| `segment` | Low-resolution static processing with source-time clipping offsets. |
| `hybrid` | Flash Lite transcript ranking with a capped number of native visual checks and cached stage results. [Editorial quality workflow](EDITORIAL_QUALITY.md) |

Use `--source-title` and `--source-description` for known metadata, or `--content-category` to override the category. `--mode auto --segment START END` selects the supplied interval. Reports record the route rationale and local category evidence. Caption coverage measures qualifying cues. Actual speech density and other unaudited signals remain unknown until there is model observation or separate verification.

The model returns timestamps, title, hook, summary, editorial score, rationale, layout, caption style, description and hashtags together. The multimodal contract adds optional evidence and editing direction to the same response. Adaptive scores retain their component weights and both scores are AI editorial estimates. Transcript excerpts are opt-in and come from authorised captions. Local validation discards invalid timestamps, invalid metadata and substantial overlaps without another AI call. Cache identity includes video ID, available version, model, prompt revision, input mode, language, transcript or video scope, and editorial preferences. Multimodal requests also include the content strategy and editorial schema version.

Add `--story` to request optional multi-cut recommendations alongside continuous highlights. Stories use a separate cache revision and are available in the JSON report for Studio import. Individual cuts must be inside the inspected scope and the proposed cuts may not overlap. Review all retained evidence and narrative continuity before approval. A story can be omitted when a continuous clip works better. [Story timeline workflow](STORY_TIMELINE.md)

Use `--output-mode auto|highlight|story` for the Editing Director and optionally set `--pacing` and `--target-duration`. The report identifies the selected format and includes an editable `directorTimeline`. Supply `--reuse-analysis REPORT.json` with one of those modes to use saved candidate evidence. The video ID, verified duration and source revision must match. Resulting cuts must stay inside supplied candidate intervals. This route sends text and reserves no YouTube video seconds. It still uses the existing Gemini free request and token budget. An exact replay can use the application cache.

`--plan-schema compact` requests a compact plan with stable evidence IDs when using `--reuse-analysis`. `--local-fallback` enables conservative assembly on temporary remote failure or quota deferral. `--local-only` runs it without a provider request. [Live comparison and fallback constraints](GEMINI_RELIABILITY.md)

The quota ledger reserves the full input video duration for each native request, including a bounded segment or an unsuccessful request. Provider-side duration usage is unavailable in the response. The local safety margin applies to the documented eight-hour daily allowance. Reservations share the project and model rate limits. Full static analysis can exceed the local token envelope for long videos. Re-running the same successful request reads the cache. [Free-tier and input limits](https://aistudio.google.com/docs/video-understanding#youtube) · [Gemini rate limits](https://aistudio.google.com/docs/rate-limits)

## Preview and export

The optional review sheet uses the official YouTube embed. Serve the directory through a local HTTP server, such as `python -m http.server 8000 --bind 127.0.0.1 --directory storage/youtube-bench`, and open the generated page at that local origin. You can adjust the intervals, preview them and download an export timeline containing only approved clips. Embed parameters use whole seconds. The timeline retains finer precision. [YouTube player parameters](https://developers.google.com/youtube/player_parameters)

Analysis and preview require no source-file acquisition. For export, obtain an authorised local original matching the YouTube edit and confirm rights to edit and republish it. Pass the approved timeline and that local file to `python -m engine process` with `--confirm-rights`. The caption path can reuse permitted cues or run local Whisper on selected clips when needed.

## Comparison protocol

`python -m engine.youtube_benchmark MANIFEST --output storage/youtube-bench/matrix --confirm-analysis` runs the modes and writes per-mode reports plus a matrix. Each manifest row takes `url`, verified `duration` in seconds, optional `captions` relative to the manifest, and a `segment` pair of source seconds. Add the rights-cleared approximately 10-, 30- and 60-minute samples. Hold clip limits, language and preferences constant. Use the cache indicator to distinguish warm runs from provider requests.

### Compare the visual evidence prompts

After the existing queue is admitted, run each arm once under the shared quota guard. These PowerShell commands reconstruct the original successful travel request settings. Keep source metadata, prompts and the schema pair free of reviewer annotations until the autonomous result is archived.

```powershell
$cliprTravelTitle = 'CZECH SWITZERLAND 🇨🇿 // 4K TRAVEL VIDEO'
$cliprPair = @(
    'youtube', 'https://www.youtube.com/watch?v=GvVR1SV95UU', '--duration', '115.897',
    '--mode', 'auto', '--source-title', $cliprTravelTitle, '--youtube-captions',
    '--clips', '5', '--min-duration', '15', '--max-duration', '60', '--language', 'en',
    '--output-mode', 'auto', '--pacing', 'auto', '--model', 'models/gemini-3.1-flash-lite',
    '--confirm-analysis', '--no-retry-transient'
)
foreach ($cliprArm in 'original', 'revised') {
    .\.venv\Scripts\python.exe -m engine @cliprPair --compare-visual-prompt $cliprArm `
        --output "storage/validation/live-evidence-coverage/travel-$cliprArm-live.json"
    if ($LASTEXITCODE -ne 0) { break }
}
```

The comparison cache keeps fresh arm results separate from previous requests. Compare request fingerprints, provider candidates, validated candidates, planner inputs and the final timeline. Leave provider frame coverage unknown unless it can be observed directly. For full versus compact planning, point both `--reuse-analysis` commands at the same unedited report and keep source, model, language, duration limits and editorial preferences the same. Compare `evidenceInputDigest`, then review which evidence each timeline used. A deferred arm or cache hit adds zero provider measurements. [Evidence coverage benchmark](BENCHMARKS.md)

Review the mode outputs against independent reference cuts. Record editorial usefulness, average absolute start/end error in seconds on matched cuts, and transcript word error rate against manually checked lines where text exists. Leave metrics unevaluated until reference data exists. Use measured input, output, thinking and tool-use tokens, HTTP failures, elapsed time and reserved duration alongside the quality review. A shorter segment examines less source material than full-video analysis and can miss highlights outside its window. See [measured results](BENCHMARKS.md).
