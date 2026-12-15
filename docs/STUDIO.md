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

Paste a public YouTube URL. Studio looks up the title and channel through YouTube's public oEmbed endpoint and reads the duration from the embedded player, so neither needs typing. To export, attach a local copy you are allowed to edit, or create the YouTube project and use **Source assets → Download from YouTube** after confirming download/edit permission. Downloading does not start AI analysis. Studio measures the file in the browser and refuses a copy whose length differs from the YouTube upload by more than two seconds, because suggested cuts would land on different moments. Uploads go directly to the local API. The Next.js proxy forwards only the first 10 MB of a request.

Choose Auto, Highlight or Story, and optionally set a preferred duration, category, pacing, caption template or editorial instructions. Advanced settings hold analysis mode, language, requested clip count and duration limits. **Create project** saves setup locally. **Create & analyse** asks for consent before queuing Gemini analysis. Under **Source assets**, attach permitted subtitles before transcript-based analysis or import a saved Clipr analysis JSON. **Processing** shows actual stages, eligibility times, failures, retries and cancellation. Review the AI selection evidence under **Clips**, edit and approve a clip, then export from its preview. The preview explains any blocker and reports actual MP4 dimensions and duration after loading the media. Project deletion remains in the project actions menu. **Settings** shows quota reservations, local services and storage.

Queue events are retained in SQLite and available from `GET /api/jobs/{id}/events`. Studio polls the current persisted stage. A quota-deferred job remains queued until the reported retry time and releases the worker to process other jobs. Cancel requests stop the local worker subprocess and accessible descendants. A provider request already sent can still count against quota. Interrupted work is marked failed and can be retried. Render jobs capture a revision and only publish to that revision. The application uses separate job status and quota records.

Use `GET /api/usage` to see grouped provider outcomes, cache hits, provider retries, job retries and YouTube duration reservations. Use `GET /api/projects/{id}/cache` to count cached selections and the explicit invalidate endpoint to remove that video's native analysis results. Invalidation preserves project edits and quota reservations. Attachments and exported files remain locally stored under `storage/studio` or the directory supplied by `CLIPR_STUDIO_DIR`. The first implementation retains old physical exports for inspection.

Studio uses a stable YouTube title for analysis and keeps the editable project title separate. Cache status includes evidence, planning and legacy entry counts. Analysis reports explain compatibility and any settings that changed. [Analysis routing and cache compatibility](ANALYSIS_CACHE.md)

## Highlights from the transcript

An opt-in route beside **Analyse** (LFA-009). It builds a timed transcript of the whole source and recommends highlights from it, with every clip time taken from a transcript sentence. The usual analysis is unchanged and stays the default.

1. Attach the matching local video, a subtitle file, or both under **Source assets**.
2. Open the project menu (···) and choose **Highlights from transcript**. Studio says what will be sent and asks first: the transcript text goes to the configured Gemini project, and no video or audio is sent.
3. **Processing** shows the job with its stage: *Building transcript*, then *Finding highlights*, each with the number of parts done.
4. The recommendations arrive as ordinary clips under **Clips**. Review, edit, approve and export them like any other. Each keeps the transcript rows it came from.

How it runs:

- The worker runs `engine transcript` and then `engine highlights` as two commands in the job's folder. Both record their parts in the persistent stage store.
- With a subtitle file the transcript comes from it. Without one, the local video is recognised with the Whisper model in `storage/models/faster-whisper-small` or `CLIPR_STUDIO_WHISPER_MODEL`. A two-hour English source takes about 43 minutes on the development laptop.
- **Cancel** stops the running command. Finished parts are kept, and **Retry** continues from them.
- **A part that fails** is tried the number of times the stage allows and then left alone: no later run sends it again by itself. A finished job that could not read some parts says which, with their time range, and shows **Retry unread parts**. A transcript part that cannot be recognised fails the job, names the range, and shows **Retry** and **Continue without failed parts**. Either button is one explicit permission: each failed part is sent once more, within the same request cap and quota reservation, and parts that finished are never sent again. Pressing nothing sends nothing. (LFA-013: verified with saved answers and simulated failures; the buttons are not in the browser suite, and a Studio started before December 6, sprint 5, needs a restart to have them.)
- If the worker is restarted mid-job, the job goes back to the queue and continues from its finished parts. No finished transcript part is recognised again and no answered request is sent again.
- When the request allowance for the minute is used up, the job waits and resumes by itself, like a quota-deferred analysis.
- One request is sent per 30-minute part of the transcript, at most `CLIPR_STUDIO_HIGHLIGHT_REQUESTS` per run (default 8).
- A second run on the same source and settings reuses the stored transcript and answers and adds no duplicate clip.

Limits that have not changed: a project source is at most 60 minutes, and an exported clip at most 180 s. The transcript and highlight stages themselves handle a two-hour source from the command line ([TRANSCRIPT_HIGHLIGHTS.md](TRANSCRIPT_HIGHLIGHTS.md)), so the limit is Studio's safeguard and not the pipeline's.

Verified in the sandbox with saved answers in place of the model (`CLIPR_STUDIO_HIGHLIGHT_ANSWERS`, used only by tests). No live request has been made from Studio through this route.

## Export audio

A new project has an **Export audio** setting: normalised loudness, the default, or the original source level. It sets each clip the project creates. The editor's Audio control changes it per clip, and per segment in a story. The preview panel says which level an export will have. The preview itself always plays the source; only the exported file is normalised.

Projects made before this setting have no value and keep the source level, and so do their new clips. Nothing about an existing clip changes.

Normalisation runs in two passes (AUD-004). The engine measures the clip, applies the gain that brings it to -16 LUFS, holds the peak with a limiter, and then **measures the exported file**. A file outside -16 LUFS within 1 LU or above -1.5 dBTP gets a warning on the clip. In a story each normalised segment is measured and levelled on its own and the whole export is measured. A silent clip is left alone and the clip says so. It adds about a second to an export, two for a story.

**The preview is not normalised.** The player in Studio plays the source at its own level, before and after export. To hear the exported level, play or download the exported file. Original mode changes nothing about the sound.

## Restart check, December 6

The live Studio was restarted with `start.cmd --no-open` after confirming no job was active, and checked through its API. No provider request was made.

| Check | Result |
| --- | --- |
| API, web, worker | 200, 200, worker active with a fresh heartbeat |
| Existing data | 6 projects, 7 clips, 22 jobs and 6 asset records identical to the snapshot before the restart. SQLite integrity check ok |
| Existing projects | All load with their clips. None has an audio setting, so all keep the source level |
| Caption source | Reported per project: a subtitle file for one, local English recognition for five. The no-caption notice itself was checked on screen in the sandbox suite, not here |
| Transcript route | Refuses a project without a source (409) and a request without consent (422). On a new project it built 1 of 3 transcript parts locally and stopped on cancel, keeping the part. **Not resumed here**: the next stage would send provider requests. Resume and reuse are verified in the sandbox with saved answers |
| English recognition | Both exports carry six locally recognised cues, four with word times. The first reads "Amorize these protons,": recognition works and is not error-free |
| Candidates, edit, export | A candidate imported, its start trimmed and approved, a stale save refused (409), exported, switched to the source level (the old export withdrawn), exported again |
| Cancel and resume | An export cancelled in 0.6 s, then retried to completion in 26.5 s |
| Audio | See [Export audio](#export-audio) and [BENCHMARKS.md](BENCHMARKS.md) |
| Not checked on the live Studio | Anything on screen. The browser driver refuses the live ports by design; the same build passed 138 of 138 in the sandbox |

The check left one project in Studio, "Smoke test after restart (safe to delete)".

## Editing on the timeline

Block widths on the timeline are output durations. The label on each block, the trim handles and the inspector's **Source start** and **Source end** fields are source times. The readout beside the heading shows both for the playhead.

- **Trim:** drag either edge of a block. The edit is to the source range, so a segment at 2× speed moves two source seconds per output second. Each handle also takes focus: arrow keys trim 0.1 s, or 1 s with Shift. A story segment cannot be shorter than 0.5 s. A highlight, or a whole story, cannot be shorter than 1 s, which is the shortest clip Save accepts.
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
| Delete | Remove the selected story segment. Undo restores it. Ignored while another control has focus. |

Shortcuts other than Save are ignored while a text field, number field or select has focus, so typing and the browser's own text undo work as usual. The keyboard button in the editor bar lists them.

The draft preview plays the source file with the mapped cut order, trims and speed. The server's timeline mapping remains the authority: playback and saving wait for it after a timing change, while widths use a local estimate for the moment in between. Reframing, tracking and caption styling are still only final in the exported MP4.

## Appearance

Studio has Light, Dark and System appearances. The switcher sits at the foot of the sidebar and under **Settings**. System is the default and follows the operating system while selected. An explicit choice is kept in this browser's local storage under `clipr-appearance`. The appearance class is applied before first paint, and switching does not reload the page, so playback and unsaved edits continue.

Every colour is a token in `apps/web/app/studio.css`: `:root` holds Light and `.dark` holds Dark. Component rules must use tokens only, which `tests/test_validation.py` checks. The draft monitor and export preview keep the dark tokens in both appearances so footage is judged on a neutral ground. Appearance changes the interface only. Caption colours, templates, render settings and exported video are unaffected.

## Engine options

To build a story from an existing highlight, open **Edit** and choose **Convert to story**. The editor has a segment rail, source monitor, inspector and timeline. Add, duplicate or remove cuts and use **Move earlier** and **Move later** to reorder. The story ruler and segment widths come from the server's timeline map. Seek with the playhead slider or a segment button, and use the zoom control to expand the ruler. The **Captions** tab shows source-time cues for stories and clip-relative cues for highlights. Selecting a cue seeks when local source preview is available. The draft monitor previews the source sequence, while the rendered MP4 applies compositing, final caption appearance and audio treatment. [Story timeline workflow and schema](STORY_TIMELINE.md)

For frontend testing alongside an active Studio, use a separate build directory specified by `CLIPR_WEB_DIST_DIR` and a spare web port. Set `NEXT_PUBLIC_CLIPR_API_PORT` for a separate loopback API during build and start. Give that API and its worker their own `CLIPR_STUDIO_DIR` and `CLIPR_STATE_DIR`, and allow the test browser origin in that API's `CLIPR_STUDIO_ORIGIN_REGEX` if testing direct uploads. Avoid rebuilding the directory used by the running production frontend. [Studio sprint audit](STUDIO_UI_SPRINT.md)

Version 1 plans remain supported. Version 2 Studio export plans store local source reference and YouTube identifier, separate clip instructions, time ranges, output raster, frame rate and quality, crop coordinates and keyframes, cue text and timing, style, and audio processing. Clip times are source-relative. Cue and crop-keyframe times are clip-relative.

Minimal and Bold creator use static cue text. Karaoke highlights words with genuine matching audio alignment. Dynamic emphasis adds contrast to the active word and uses a cue fade when alignment is absent. Style can specify font, text and active colours, position, size, outline, shadow and wrapping. The renderer uses complex libass shaping with safe-area margins. The Position menu also offers **Automatic, avoid the picture**, which measures the laid-out picture locally and chooses the position, with the preview showing the same placement the export will use. A named position is never changed. [How it chooses and where it falls short](INTELLIGENT_CAPTION_PLACEMENT.md) To supply fonts without system installation, set `CLIPR_FONT_DIR` to a local directory of licensed font files. Noto Sans Malayalam and Noto Sans Devanagari are available under the SIL Open Font License. [Noto Malayalam](https://github.com/notofonts/malayalam) · [Noto Devanagari](https://github.com/notofonts/devanagari)

Full frame preserves the whole source picture inside the vertical canvas, adding black padding where the aspect ratios differ. It is suitable for slides, gameplay HUDs, scenery and original vertical footage. Users can change the suggested layout before export.

For optional local inference configure `CLIPR_FACE_MODEL`, `CLIPR_STUDIO_WHISPER_MODEL` and `CLIPR_STUDIO_ALIGN_MODEL` with their local model paths. Keep the existing inference dependencies for the providers you use. Face analysis uses 320 × 320 frames and an adaptive 240-frame cap. `CLIPR_TRACK_FPS` can lower the sampling rate. Automatic layout selects a split only when two separated faces remain stable throughout a shot. It follows a single face with smoothing and resets across detected shot cuts. Uncertain layouts use the deterministic fallback. Split can also be positioned manually.

Where export captions come from (CAP-008): a subtitle file attached to the project, otherwise local recognition. English sources use `storage/models/faster-whisper-small` when it is installed; `CLIPR_STUDIO_WHISPER_MODEL` overrides it and is required for other languages. When neither exists, Studio says in the export confirmation and the export preview that the clip will have no captions, and why. Captions typed in the editor are always kept.

TalkNet is a candidate for a separate active-speaker evaluation because it combines face clips and audio, with published pretrained models. The upstream CPU instructions require adapting the demo, and no Clipr runtime or accuracy measurement exists for it. A useful comparison would score speaking identity on independently annotated handoffs and compare CPU/RAM with mouth-motion and audio-envelope correlation. Current YuNet layout selection uses visual detections only. [TalkNet research implementation](https://github.com/TaoRuijie/TalkNet-ASD)

## Publishing package (PUB-001 to PUB-006)

From the export preview, **Publishing package** opens the text, thumbnail and files for uploading a finished clip by hand, and **Download MP4** saves under the clip's name. Brand profiles are under Settings. Everything about it is in [PUBLISHING.md](PUBLISHING.md).

## Browser regression suite

```powershell
python tests/run_browser_regression.py                  # every suite, about five minutes
python tests/run_browser_regression.py timeline export  # named suites
python tests/run_browser_regression.py --serve          # leave the sandbox running and print the suite environment
```

The runner needs Node, FFmpeg and Chrome. It builds the web interface into `apps/web/.next-regression` when the sources changed, generates one minute of footage, and starts its own API (8011), worker and web server (3012) on a new folder under `storage/regression`. It never uses ports 8010 or 3011, and the suites refuse to run against them. The Gemini key is blanked for the sandbox processes, no analysis is requested, and the run fails if the sandbox ledger records any provider usage. Services are stopped afterwards. A passing run deletes its folder; a failing run keeps it and prints the path, with one screenshot per failed test under `artifacts/`. The exit code is non-zero when any test fails.

Projects are seeded through `POST /api/projects/{id}/candidates`, so there is no analysis step. Every frame of the footage is a flat grey whose brightness encodes the source second, and the tone's pitch does the same for audio. A test can therefore read which source second an exported frame or stretch of sound came from.

| Suite | Tests | Covers |
| --- | ---: | --- |
| `smoke` (`tests/browser_story_smoke.mjs`) | 6 | Dashboard, convert to story, numeric edits, caption and cross-cut playback, save, approve, export |
| `timeline` | 14 | Block widths, drag reorder, trim limits, trims at 0.5×, 1× and 2×, ripple, scrubbing, zoom, numeric fields, invalid input |
| `history` | 33 | Undo and redo per edit kind in both editors, one step per drag or typing burst, redo clearing, appearance, isolation between clips and projects |
| `shortcuts` | 29 | Every shortcut, inactivity while typing, Save from a field, Delete and Space with other controls focused, open dialog |
| `captions` | 10 | Cue shift with the cut start, cues outside the cut, preview against track against saved timeline, cue navigation, re-export, appearance during playback |
| `workspace` | 26 | Panel preferences across reload, dialog focus, Tab order, axe in both editors and both appearances, overflow at 1280×720, 1366×768 and 1920×1080 |
| `export` | 12 | Decoded duration, size, frames and tone against the mapping for a highlight and a three-speed story, cut boundaries, burned-in caption timing, identical Light and Dark output, the no-caption notice |
| `transcript` | 6 | The transcript highlight route: confirmation, stages in Processing, grounded candidates, edit and export, reuse on a second run, the usual analysis still offered |

Suites live in `tests/browser/` and share `driver.mjs`, which starts a headless Chrome per suite and drives it over the DevTools protocol. There is no test framework. `axe-core` is the one added development dependency. `CLIPR_TEST_CHROME` selects a Chrome executable, `CLIPR_TEST_BLOCK_URLS` blocks extra URL patterns and `CLIPR_TEST_BROWSER_NO_SANDBOX=1` passes `--no-sandbox`. `CLIPR_TEST_API_PORT`, `CLIPR_TEST_WEB_PORT` and `CLIPR_TEST_BROWSER_PORT` move the sandbox ports. `python tests/run_browser_story_smoke.py` still runs the smoke suite alone.

Not covered: the analysis confirmation dialogs, touch input, browsers other than Chrome, the words of burned-in captions (only their presence and timing), the temporary ASS file, and macOS or Linux. Four timeline checks and the typing-pause checks use short fixed waits where the expected result is that nothing changes.

## Download an authorised YouTube source (SRC-001)

Install the pinned downloader runtime with `python -m pip install -r requirements-download.txt` (also included by `requirements-app.txt`). Use the existing native Node and FFmpeg/FFprobe tools. No AI models are installed. After an authorised Studio restart, create a YouTube project with the correct source duration, open **Source assets**, select a maximum resolution (480p, 720p default, or 1080p), confirm **I have permission to download and edit this video**, and choose **Download source video**.

The single worker downloads a single canonical video to the project's staging folder (`storage/studio/downloads/<project>`), then verifies its MP4 and duration against the project before attaching it. **Pause** stops the transfer and keeps what was fetched; **Resume** continues from there, as does a retry after a failure (SRC-006). A broken connection is tried again inside the same run. **Start over** and **Discard** remove the kept bytes. A download replaces an attached file only through **Download again from YouTube**, and only once the new file is validated (SRC-007). If an upload wins a race with a download, the upload is preserved and the download is discarded. Existing external-processing permission checks are unchanged.

Defaults (changed December 15, SRC-006): 2 GiB maximum final download (`CLIPR_YOUTUBE_MAX_BYTES`, also capped by `CLIPR_MAX_BYTES`; was 512 MiB — remove an old `CLIPR_YOUTUBE_MAX_BYTES=536870912` line from `.env` to get the new default); staging up to twice that plus 64 MiB; three-hour timeout per run (`CLIPR_YOUTUBE_TIMEOUT_SECONDS`), after which Resume continues; four tries of a broken transfer per run (`CLIPR_YOUTUBE_RESUME_ATTEMPTS`). A video whose stated size is over the limit is refused before it starts; existing memory/free-space reserve and route-specific duration limits. The 40 GiB Mac reserve applies when started through the Mac launcher. Actual downloaded bytes and probed duration are checked, not just advertised metadata. 720p is a maximum: only available compatible H.264/AAC MP4 formats at or below the selected height are used. Download failure leaves the manual upload path available.

Private, protected, live/upcoming streams and playlists are unsupported. Cookies, browser sign-ins, netrc, external plugins and remotely fetched yt-dlp challenge components are not used. Node runs the challenge scripts bundled with the pinned `yt-dlp-ejs` runtime. The EVL-006 held-out source is refused before a network client is constructed. No automatic subtitle download or AI analysis occurs. A public URL alone is not a rights confirmation, and permission to download does not grant permission to submit content to Gemini.

CLI equivalent, using an **authorised** URL and the correct duration:

```sh
python -m engine download 'https://www.youtube.com/watch?v=VIDEO_ID' --confirm-rights --duration 600 --height 720 --output storage/downloads/source.mp4
```

The destination must be new. A validated `.mp4` and adjacent metadata `.json` are published. The CLI never imports a downloaded source into Studio by itself; attach the resulting MP4 manually or use the Studio action. MP4 publication refuses an existing destination, including concurrent creation. The Studio job owns cancellation, timeout supervision and final attachment.

Verification uses generated media and a fake downloader; a running subprocess cancellation/retry is exercised without contacting YouTube. No real YouTube source was acquired during implementation. Live acquisition and platform-specific YouTube restrictions remain unverified until a particular source is authorised. The pinned extraction runtime may need a future deliberate update if YouTube changes; no automatic update is enabled. [yt-dlp upstream options and format selection](https://github.com/yt-dlp/yt-dlp#usage-and-options).

## Work during a Gemini outage

A missing discovery catalogue is a setup error before generation; HTTP 503 means a request reached the provider and failed. **Configured · availability unverified** describes local routing only. Cooldown expiry does not prove Gemini has recovered. [Diagnosis, backoff and activation limits](PROVIDER_RESILIENCE.md).

Provider failures require an explicit later retry; do not repeatedly retry a full video. In **Source assets**, **Build local transcript** accepts supplied subtitles or approved locally installed recognition artifacts. **Create manual clip** takes a title and a 1–180 second source range without AI or an AI score. Edit, caption, approve and export it through the usual local controls. The downloaded source stays attached. Missing local recognition models require transfer of existing approved artifacts, not an automatic download.

A provider-independent automatic editorial route is proposed separately in the [offline feasibility study](../reports/Offline%20Clipr%20feasibility.md); it has no adopted runtime/model or measured local editorial quality yet.

## Play the full attached video (UIX-015)

Open the project → **Source assets → Full video**. The in-app player uses the entire attached local source, including videos downloaded through Studio. Native controls provide play/pause, seeking, volume and full screen; the player does not autoplay. Leaving Source assets or changing projects stops playback and releases the media connection. No source is fetched from YouTube and no analysis or Gemini request is started by playback. Attach a local source first if none is present. Browser codec support still applies.
