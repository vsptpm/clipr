# Clipr Studio

Clipr Studio is a local desktop-first interface around the existing analysis and rendering engine. It uses a Next.js App Router frontend, a loopback FastAPI service and a separate SQLite worker.

## Run locally

From the Clipr root, install Python dependencies with `python -m pip install -r requirements-app.txt`. Install the frontend dependencies with `npm ci` from `apps/web`. Run these commands in separate terminals from the indicated directories.

| Directory | Command |
| --- | --- |
| Clipr root | `python -m uvicorn studio.api:app --host 127.0.0.1 --port 8010` |
| Clipr root | `python -m studio.worker` |
| `apps/web` | `npm run dev -- --port 3011` |

Open http://127.0.0.1:3011. The frontend proxies API requests to port 8010. The API limits accepted host names and cross-site mutations for the local workflow. Keep both listeners on loopback. A hosted or shared installation needs authentication and storage policy work.

Create a project with the public YouTube URL and duration. Configure count, length, analysis mode, language and caption style. Attach permitted subtitles before transcript-based analysis or import a saved Clipr analysis JSON for the same video. Authorise analysis explicitly. Check suggested cuts in the embedded player, edit and approve the clips, then attach a permitted local original and export. The duration check detects certain mismatches. Confirm the picture and audio edit matches the YouTube upload before approving. Rendered clips play in the native video element and support HTTP range requests.

Queue events are retained in SQLite and available from `GET /api/jobs/{id}/events`. Studio polls the current persisted stage. A quota-deferred job remains queued until the reported retry time and releases the worker to process other jobs. Cancel requests stop the local worker subprocess and accessible descendants. A provider request already sent can still count against quota. Interrupted work is marked failed and can be retried. Render jobs capture a revision and only publish to that revision. The application uses separate job status and quota records.

Use `GET /api/usage` to see grouped provider outcomes, cache hits, provider retries, job retries and YouTube duration reservations. Use `GET /api/projects/{id}/cache` to count cached selections and the explicit invalidate endpoint to remove that video's native analysis results. Invalidation preserves project edits and quota reservations. Attachments and exported files remain locally stored under `storage/studio` or the directory supplied by `CLIPR_STUDIO_DIR`. The first implementation retains old physical exports for inspection.

## Engine options

Version 1 plans remain supported. Version 2 Studio export plans store local source reference and YouTube identifier, separate clip instructions, time ranges, output raster, frame rate and quality, crop coordinates and keyframes, cue text and timing, style, and audio processing. Clip times are source-relative. Cue and crop-keyframe times are clip-relative.

Minimal and Bold creator use static cue text. Karaoke highlights words with genuine matching audio alignment. Dynamic emphasis adds contrast to the active word and uses a cue fade when alignment is absent. Style can specify font, text and active colours, position, size, outline, shadow and wrapping. The renderer uses complex libass shaping with safe-area margins. To supply fonts without system installation, set `CLIPR_FONT_DIR` to a local directory of licensed font files. Noto Sans Malayalam and Noto Sans Devanagari are available under the SIL Open Font License. [Noto Malayalam](https://github.com/notofonts/malayalam) · [Noto Devanagari](https://github.com/notofonts/devanagari)

For optional local inference configure `CLIPR_FACE_MODEL`, `CLIPR_STUDIO_WHISPER_MODEL` and `CLIPR_STUDIO_ALIGN_MODEL` with their local model paths. Keep the existing inference dependencies for the providers you use. Face analysis uses 320 × 320 frames and an adaptive 240-frame cap. `CLIPR_TRACK_FPS` can lower the sampling rate. Automatic layout selects a split only when two separated faces remain stable throughout a shot. It follows a single face with smoothing and resets across detected shot cuts. Uncertain layouts use the deterministic fallback. Split can also be positioned manually.

TalkNet is a candidate for a separate active-speaker evaluation because it combines face clips and audio, with published pretrained models. The upstream CPU instructions require adapting the demo, and no Clipr runtime or accuracy measurement exists for it. A useful comparison would score speaking identity on independently annotated handoffs and compare CPU/RAM with mouth-motion and audio-envelope correlation. Current YuNet layout selection uses visual detections only. [TalkNet research implementation](https://github.com/TaoRuijie/TalkNet-ASD)
