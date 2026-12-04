# Clipr Studio

Clipr Studio is a local desktop-first interface around the existing analysis and rendering engine. It uses a Next.js App Router frontend, a loopback FastAPI service and a separate SQLite worker.

## Run locally

Install once: `python -m pip install -r requirements-app.txt` from the Clipr root and `npm ci` from `apps/web`. Then start everything with one command from the Clipr root:

```
start.cmd
```

`python -m studio` does the same on any platform. The launcher checks Python packages, FFmpeg (libx264 and libass), Node.js, the web build, the Gemini settings in `.env` and free disk space. It builds the web interface when it is missing or older than its sources, starts the API on port 8010, the worker and the web interface on port 3011, waits until they answer and opens http://127.0.0.1:3011. Press Ctrl+C to stop all three. Closing the console or killing the launcher also stops them, and a second launch is refused while the ports are in use. Service logs are in `storage/studio/logs`. Projects, uploads and exports persist in `storage/studio` between runs, including analysis jobs waiting for quota.

| Option | Effect |
| --- | --- |
| `--check` | Report the checks and exit |
| `--no-open` | Start without opening a browser |
| `--no-build` | Fail instead of building the web interface |

A missing Gemini key is a warning. Editing, importing saved analyses and export still work without it. The three services can still be started separately with `python -m uvicorn studio.api:app --host 127.0.0.1 --port 8010`, `python -m studio.worker` and `npm run start -- --port 3011` in `apps/web`. Keep the listeners on loopback. A hosted or shared installation needs authentication and storage policy work.

## Use Studio

Paste a public YouTube URL. Studio looks up the title and channel through YouTube's public oEmbed endpoint and reads the duration from the embedded player, so neither needs typing. Clipr never downloads from YouTube. To export, choose a local copy you are allowed to edit, either in the project form or later under **Source assets**. Studio measures the file in the browser and refuses a copy whose length differs from the YouTube upload by more than two seconds, because suggested cuts would land on different moments. Uploads go directly to the local API. The Next.js proxy forwards only the first 10 MB of a request.

Configure count, length, language and caption style. Advanced analysis settings offer category and mode overrides. Attach permitted subtitles before transcript-based analysis or import a saved Clipr analysis JSON for the same video. Authorise analysis explicitly. The completed analysis job displays the selected strategy and its reason, and a failed job explains in a sentence whether to retry. Review the AI selection evidence, edit and approve a clip, then export. The preview explains what is missing while **Export MP4** is disabled. Rendered clips play in the native video element and support HTTP range requests. **Delete** removes a project with its uploads, job folders and exports after its active jobs are cancelled. **Usage** shows quota reservations and local storage in use. Studio warns when Gemini is not configured or no worker is running.

Queue events are retained in SQLite and available from `GET /api/jobs/{id}/events`. Studio polls the current persisted stage. A quota-deferred job remains queued until the reported retry time and releases the worker to process other jobs. Cancel requests stop the local worker subprocess and accessible descendants. A provider request already sent can still count against quota. Interrupted work is marked failed and can be retried. Render jobs capture a revision and only publish to that revision. The application uses separate job status and quota records.

Use `GET /api/usage` to see grouped provider outcomes, cache hits, provider retries, job retries and YouTube duration reservations. Use `GET /api/projects/{id}/cache` to count cached selections and the explicit invalidate endpoint to remove that video's native analysis results. Invalidation preserves project edits and quota reservations. Attachments and exported files remain locally stored under `storage/studio` or the directory supplied by `CLIPR_STUDIO_DIR`. The first implementation retains old physical exports for inspection.

## Engine options

The editing workflow can be checked from the Clipr root with `python tests/run_browser_story_smoke.py` after `npm run build` in `apps/web`. The runner seeds generated media, starts Next.js, FastAPI and the worker on loopback, then drives Chrome through the editor and export. `CLIPR_TEST_CHROME` can select a Chrome executable. On the tested Windows host, the isolated runner needed `CLIPR_TEST_BLOCK_URLS=*kaspersky-labs.com*` and `CLIPR_TEST_BROWSER_NO_SANDBOX=1`. The browser settings are scoped to the test profile.

To build a story from an existing highlight, open **Edit** and choose **Convert to story**. Add cuts, trim them and use the keyboard-accessible **Move earlier** and **Move later** controls to order them. The visual timeline shows server-calculated output positions. Source preview requires a matching local video. Save, approve and export to preview the composited result. [Story timeline workflow and schema](STORY_TIMELINE.md)

Version 1 plans remain supported. Version 2 Studio export plans store local source reference and YouTube identifier, separate clip instructions, time ranges, output raster, frame rate and quality, crop coordinates and keyframes, cue text and timing, style, and audio processing. Clip times are source-relative. Cue and crop-keyframe times are clip-relative.

Minimal and Bold creator use static cue text. Karaoke highlights words with genuine matching audio alignment. Dynamic emphasis adds contrast to the active word and uses a cue fade when alignment is absent. Style can specify font, text and active colours, position, size, outline, shadow and wrapping. The renderer uses complex libass shaping with safe-area margins. To supply fonts without system installation, set `CLIPR_FONT_DIR` to a local directory of licensed font files. Noto Sans Malayalam and Noto Sans Devanagari are available under the SIL Open Font License. [Noto Malayalam](https://github.com/notofonts/malayalam) · [Noto Devanagari](https://github.com/notofonts/devanagari)

Full frame preserves the whole source picture inside the vertical canvas, adding black padding where the aspect ratios differ. It is suitable for slides, gameplay HUDs, scenery and original vertical footage. Users can change the suggested layout before export.

For optional local inference configure `CLIPR_FACE_MODEL`, `CLIPR_STUDIO_WHISPER_MODEL` and `CLIPR_STUDIO_ALIGN_MODEL` with their local model paths. Keep the existing inference dependencies for the providers you use. Face analysis uses 320 × 320 frames and an adaptive 240-frame cap. `CLIPR_TRACK_FPS` can lower the sampling rate. Automatic layout selects a split only when two separated faces remain stable throughout a shot. It follows a single face with smoothing and resets across detected shot cuts. Uncertain layouts use the deterministic fallback. Split can also be positioned manually.

TalkNet is a candidate for a separate active-speaker evaluation because it combines face clips and audio, with published pretrained models. The upstream CPU instructions require adapting the demo, and no Clipr runtime or accuracy measurement exists for it. A useful comparison would score speaking identity on independently annotated handoffs and compare CPU/RAM with mouth-motion and audio-envelope correlation. Current YuNet layout selection uses visual detections only. [TalkNet research implementation](https://github.com/TaoRuijie/TalkNet-ASD)
