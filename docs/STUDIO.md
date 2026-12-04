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

Choose Auto, Highlight or Story, and optionally set a preferred duration, category, pacing, caption template or editorial instructions. Advanced settings hold analysis mode, language, requested clip count and duration limits. **Create project** saves setup locally. **Create & analyse** asks for consent before queuing Gemini analysis. Under **Source assets**, attach permitted subtitles before transcript-based analysis or import a saved Clipr analysis JSON. **Processing** shows actual stages, eligibility times, failures, retries and cancellation. Review the AI selection evidence under **Clips**, edit and approve a clip, then export from its preview. The preview explains any blocker and reports actual MP4 dimensions and duration after loading the media. Project deletion remains in the project actions menu. **Settings** shows quota reservations, local services and storage.

Queue events are retained in SQLite and available from `GET /api/jobs/{id}/events`. Studio polls the current persisted stage. A quota-deferred job remains queued until the reported retry time and releases the worker to process other jobs. Cancel requests stop the local worker subprocess and accessible descendants. A provider request already sent can still count against quota. Interrupted work is marked failed and can be retried. Render jobs capture a revision and only publish to that revision. The application uses separate job status and quota records.

Use `GET /api/usage` to see grouped provider outcomes, cache hits, provider retries, job retries and YouTube duration reservations. Use `GET /api/projects/{id}/cache` to count cached selections and the explicit invalidate endpoint to remove that video's native analysis results. Invalidation preserves project edits and quota reservations. Attachments and exported files remain locally stored under `storage/studio` or the directory supplied by `CLIPR_STUDIO_DIR`. The first implementation retains old physical exports for inspection.

## Editing on the timeline

Block widths on the timeline are output durations. The label on each block, the trim handles and the inspector's **Source start** and **Source end** fields are source times. The readout beside the heading shows both for the playhead.

- **Trim:** drag either edge of a block. The edit is to the source range, so a segment at 2× speed moves two source seconds per output second. Each handle also takes focus: arrow keys trim 0.1 s, or 1 s with Shift. A cut cannot be shorter than 0.5 s.
- **Reorder (stories):** drag a block onto another position. **Move earlier** and **Move later** do the same from the keyboard.
- **Scrub:** drag along the time labels above the track, or use the slider. Zoom goes to 400%.
- **Highlight captions** are timed from the start of the cut. Moving the start keeps every cue on the same source moment. Cues left outside the cut stay in the list, marked, and are not exported.
- **Undo and redo** cover reordering, trimming, adding, duplicating and removing segments, caption, layout, speed and audio changes, and the title. One drag is one step. Quick typing in one field is one step. Appearance changes are not part of history.
- **Panels:** the two buttons in the editor bar hide the segment list and the inspector to enlarge the preview. The choice is remembered in this browser.

| Shortcut | Action |
| --- | --- |
| Space or K | Play or pause. Space is left to a focused button or field. |
| ← → | Seek 1 s. With Shift, 5 s. |
| Ctrl/Cmd+Z, Ctrl/Cmd+Shift+Z | Undo, redo |
| Ctrl/Cmd+S | Save changes, also while typing |
| Delete | Remove the selected story segment. Undo restores it. |

Shortcuts other than Save are ignored while a text field, number field or select has focus, so typing and the browser's own text undo work as usual. The keyboard button in the editor bar lists them.

The draft preview plays the source file with the mapped cut order, trims and speed. The server's timeline mapping remains the authority: playback and saving wait for it after a timing change, while widths use a local estimate for the moment in between. Reframing, tracking and caption styling are still only final in the exported MP4.

## Appearance

Studio has Light, Dark and System appearances. The switcher sits at the foot of the sidebar and under **Settings**. System is the default and follows the operating system while selected. An explicit choice is kept in this browser's local storage under `clipr-appearance`. The appearance class is applied before first paint, and switching does not reload the page, so playback and unsaved edits continue.

Every colour is a token in `apps/web/app/studio.css`: `:root` holds Light and `.dark` holds Dark. Component rules must use tokens only, which `tests/test_validation.py` checks. The draft monitor and export preview keep the dark tokens in both appearances so footage is judged on a neutral ground. Appearance changes the interface only. Caption colours, templates, render settings and exported video are unaffected.

## Engine options

The editing workflow can be checked from the Clipr root with `python tests/run_browser_story_smoke.py` after `npm run build` in `apps/web`. The runner seeds generated media, starts Next.js, FastAPI and the worker on loopback, then drives Chrome through the editor and export. `CLIPR_TEST_CHROME` can select a Chrome executable. On the tested Windows host, the isolated runner needed `CLIPR_TEST_BLOCK_URLS=*kaspersky-labs.com*` and `CLIPR_TEST_BROWSER_NO_SANDBOX=1`. The browser settings are scoped to the test profile.

To build a story from an existing highlight, open **Edit** and choose **Convert to story**. The editor has a segment rail, source monitor, inspector and timeline. Add, duplicate or remove cuts and use **Move earlier** and **Move later** to reorder. The story ruler and segment widths come from the server's timeline map. Seek with the playhead slider or a segment button, and use the zoom control to expand the ruler. The **Captions** tab shows source-time cues for stories and clip-relative cues for highlights. Selecting a cue seeks when local source preview is available. The draft monitor previews the source sequence, while the rendered MP4 applies compositing, final caption appearance and audio treatment. [Story timeline workflow and schema](STORY_TIMELINE.md)

For frontend testing alongside an active Studio, use a separate build directory specified by `CLIPR_WEB_DIST_DIR` and a spare web port. Set `NEXT_PUBLIC_CLIPR_API_PORT` for a separate loopback API during build and start. Give that API and its worker their own `CLIPR_STUDIO_DIR` and `CLIPR_STATE_DIR`, and allow the test browser origin in that API's `CLIPR_STUDIO_ORIGIN_REGEX` if testing direct uploads. Avoid rebuilding the directory used by the running production frontend. [Studio sprint audit](STUDIO_UI_SPRINT.md)

Version 1 plans remain supported. Version 2 Studio export plans store local source reference and YouTube identifier, separate clip instructions, time ranges, output raster, frame rate and quality, crop coordinates and keyframes, cue text and timing, style, and audio processing. Clip times are source-relative. Cue and crop-keyframe times are clip-relative.

Minimal and Bold creator use static cue text. Karaoke highlights words with genuine matching audio alignment. Dynamic emphasis adds contrast to the active word and uses a cue fade when alignment is absent. Style can specify font, text and active colours, position, size, outline, shadow and wrapping. The renderer uses complex libass shaping with safe-area margins. To supply fonts without system installation, set `CLIPR_FONT_DIR` to a local directory of licensed font files. Noto Sans Malayalam and Noto Sans Devanagari are available under the SIL Open Font License. [Noto Malayalam](https://github.com/notofonts/malayalam) · [Noto Devanagari](https://github.com/notofonts/devanagari)

Full frame preserves the whole source picture inside the vertical canvas, adding black padding where the aspect ratios differ. It is suitable for slides, gameplay HUDs, scenery and original vertical footage. Users can change the suggested layout before export.

For optional local inference configure `CLIPR_FACE_MODEL`, `CLIPR_STUDIO_WHISPER_MODEL` and `CLIPR_STUDIO_ALIGN_MODEL` with their local model paths. Keep the existing inference dependencies for the providers you use. Face analysis uses 320 × 320 frames and an adaptive 240-frame cap. `CLIPR_TRACK_FPS` can lower the sampling rate. Automatic layout selects a split only when two separated faces remain stable throughout a shot. It follows a single face with smoothing and resets across detected shot cuts. Uncertain layouts use the deterministic fallback. Split can also be positioned manually.

TalkNet is a candidate for a separate active-speaker evaluation because it combines face clips and audio, with published pretrained models. The upstream CPU instructions require adapting the demo, and no Clipr runtime or accuracy measurement exists for it. A useful comparison would score speaking identity on independently annotated handoffs and compare CPU/RAM with mouth-motion and audio-envelope correlation. Current YuNet layout selection uses visual detections only. [TalkNet research implementation](https://github.com/TaoRuijie/TalkNet-ASD)
