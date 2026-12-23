# Clipr project status

Updated December 23, 2026 (offline development wave on the Windows computer; no Studio start, no provider request).

## Current checkpoint

- **December 23, 2026 · Offline development wave (owner request; Studio not started, no provider request).**
  - **Editor:** end trim handle maximum, arrow keys on a focused button, the edited mark after a full undo, a volume control on the monitor, links to a project and its tab (UIX-002, UIX-003, UIX-004, UIX-005, UIX-008).
  - **Publishing defect fixed:** the status could answer "completed" with no text, leaving the page empty until a reload; only clips with an export were exposed (PUB-009).
  - **Windows:** stage processes left by a killed worker are ended at the next start (INF-024).
  - **Engine, opt-in or diagnostic only:** clock-digit label (EVD-019), streamed audio events (EVD-034), catalogue age (PRV-011), stage store pruning by command (LFA-011), owned temporary folders (LFA-012), resumable vision benchmark (EVD-033).
  - **Music analysis (AUD-006):** `engine/music.py`, called by nothing; exact on click tracks, octave errors on synthetic drum patterns, no real music analysed.
  - **Off until the owner approves:** removal of old browser sandboxes (INF-016).
  - **Tests:** Backend on Windows with the project's `.venv`: 968 tests, 0 failures, 0 errors, 13 skipped on the final tree (967 before the PUB-009 test was added; one run in between gave 25 errors, all from that new test leaving the worker's connection on another thread, corrected in the test). TypeScript clean. Browser suite on the isolated sandbox (8011/3012), 21 suites and 247 checks, three full runs: 246 of 247 (the failure that led to PUB-009), then 247 of 247, then 247 of 247 with the fix; `publishing` alone 16 of 16 three more times. Sandbox provider usage none.
  - **Not live:** the Studio on this computer is stopped; engine and Studio files changed, so the next start runs the new code.
- **December 23, 2026 · Windows maintenance (owner request; Studio not started, no provider request).**
  - **Fixed:** Manual crop position in the highlight preview (UIX-062); review key lost during a save (UIX-060); database snapshot tool on Windows (INF-023); self-contained Gemini status test (TST-012); Windows backend suite (TST-013).
  - **Built, to be checked in a real release on the Mac:** release identity in backups (INF-022), model total in the System panel (UIX-056). Browser suites now stop after 900 s (TST-010).
  - **Tests:** Backend on Windows with the project's `.venv`: 890 tests, 0 failures, 0 errors, 13 skipped (889 before the BUG-004 test was added, run twice) (before, on `6eb8296`: 877 tests, 2 failures, 61 errors, 6 skipped). TypeScript clean. Browser suite on the isolated sandbox (8011/3012): 20 of 20 suites, 235 checks, 0 failed, run twice in full (the second time on the final tree); `polish` and `manualcrop` twice more, 8 of 8 and 6 of 6 each time. Sandbox provider usage none.
  - **Run the backend suite with the project's `.venv`** (`.venv\Scripts\python.exe -m unittest discover -s tests`): the system Python on this computer lacks the packages.
  - **Not live:** the Studio on this computer is stopped; the changes take effect at its next start.
  - **New:** INF-024 and PLT-014 (pending); BUG-004 (fixed).
  - **Second batch:** caches belong to the environment's storage when it has one, unchanged in a checkout (INF-021, built, to be checked in a real release on the Mac); launcher minimum Python 3.12 (PLT-013). Backend on Windows with the project's `.venv`: 900 tests, 0 failures, 0 errors, 13 skipped, run twice. Browser suite on the isolated sandbox (8011/3012) on the final tree: 20 of 20 suites, 235 checks, 0 failed; sandbox provider usage none.
- **December 18, 2026 · Adaptive Visual and Music Intelligence, Phase 0 (benchmark and reference validation; owner approved; no production code changed).**
  - **Benchmark:** manifest with hashes, a reference set read from frames by hand, a scoring script and prototype scripts, all in the repository; media outside Git.
  - **Clipr today on the Eastern film:** Automatic shows the whole picture over a blur for the entire clip (42% of the screen height; RFM-021). A centre Manual crop keeps the lead wholly in frame on 99.3% of frames; the original reference export 99.7%. No existing layout gives a full-screen subject and whole lyric words together.
  - **Shot index:** 16 of 20 verified cuts; the four misses score 0.257 to 0.295 against a 0.30 threshold, with non-cut dance frames up to 0.25 (EVD-037).
  - **Changing crop width:** works with FFmpeg filters alone at today's render cost (13 s software, 6 s hardware), matching the Python-rendered reference at 37 dB (RFM-018). It must be driven by timestamps.
  - **Confirmed defect:** the highlight editor's preview ignores the Manual crop position; the export is correct (UIX-062). Not fixed.
  - **Windows:** read from files and the package index only; OpenCV is not installed by any documented Windows step (PLT-011).
  - **Tests:** 877 backend tests, 876 pass, 2 skipped, 1 error (TST-012, already recorded). 4 new regression tests pass. Provider usage: none.
  - **Pending:** every listening check; the holdout (Eastern part 2, not received); anything on Windows; the owner's choice of implementation sequence.
  - **Reference:** [MUSIC_BENCHMARK_PHASE0.md](MUSIC_BENCHMARK_PHASE0.md)
- **December 18, 2026 · Adaptive Visual and Music Intelligence, phase 1 (audit and benchmark plan; no production code changed).**
  - **Why:** an experiment outside Clipr made a 26.9 s music Short from the Eastern New Year Chicken Song film; the owner wants the same quality from an automated Clipr workflow.
  - **Audit:** framing, blurred fill, shot index, stage store and manual layout controls can be extended. Music analysis, burned-in text detection and a crop window that changes width do not exist. The experiment's bar lines, chorus, lyric widths and framing keyframes were set by hand.
  - **Measured (M4 Mac):** experiment analysis 32.9 s, original render 4.1 s, refined render 12.1 s; Clipr's shot index on the source 25.8 s, finding 17 of 21 chorus cuts (EVD-037). No provider call.
  - **State:** proposed. Thirteen tasks recorded as pending. Implementation waits for the owner's approval.
  - **Live Studio on the Mac:** since December 16 the Mac checkout is on `aca4be3` with the live Studio (8010/3011) started from it, and the dev Studio (8020/3020) runs release `rc4-aca4be3ec329`, by the owner's instruction. Database snapshots were taken and verified first.
  - **Reference:** [ADAPTIVE_VISUAL_MUSIC_AUDIT.md](ADAPTIVE_VISUAL_MUSIC_AUDIT.md)
- **December 15, 2026 · Publishing Package V1 (PUB-001 to PUB-006), branch `publishing-package-v1`.**
  - **Built:** text for a finished clip from one Gemini request (three titles, description, hashtags, tags, pinned comment, thumbnail headlines; Malayalam, English or mixed) with checks against unsupported claims; a workspace that saves the owner's edits and never replaces them without asking; thumbnails from frames of the export with a headline, Malayalam included; brand profiles; a package of MP4, JPEG, SRT, JSON and TXT as a ZIP or folder; downloads named after the clip instead of `media.mp4`.
  - **Not changed:** analysis, clip finding, editing and export. No publishing action changes a clip, its revision or its export.
  - **State:** implemented, offline verified. **Not live verified:** the prompt has not met a real model (PUB-007, needs approval). **Live on this computer:** the Studio on 8010/3011 runs `1adb952`. Restarted with the owner's instruction on December 15 at about 18:00 onto `1adb952`. Before: no queued or running job; database copied with an integrity check to `storage/studio/backups/pre-restart-20261215c/`; face model file present and loading (229,738 bytes, SHA-256 `ebafce4e…`). After: API, web and worker answering; the running code hash equals the checkout's (`db0b9eb1…`); `faceDetector` ready. Smoke test through the API and the interface on a 12 s local test video in a project named "Smoke test after restart 1adb952 (safe to delete)": export completed; the MP4 download carries the clip's name (Malayalam in `filename*`, ASCII fallback beside it) and the playback address carries none; the publishing workspace opens; text typed as fixture data is saved and marked edited; eight candidate frames; a 1080 × 1920 thumbnail with a Malayalam headline; ZIP and folder packages under one stem with an MP4 byte-identical to the export; revision and export unchanged, one render job before and after, no publishing job, no provider call in the ledger. The layout picker lists six layouts with no detector warning. No Gemini request was made; the first real generation is left for the owner's acceptance test (PUB-007). **Found before the restart:** the live Studio held no projects. The seven projects present in the 16:12 backup were deleted one at a time through the API (`DELETE /api/projects/…` in `storage/studio/logs/api.log`, each after the project was opened), after the 16:12 restart; their source and export files are gone with them. The owner confirmed afterwards that they deleted the seven projects on purpose. Nothing was restored; the database backups are kept for now.
  - **Tests:** Backend on this Windows computer: 873 tests, 111 new (`test_publishing_metadata` 38, `test_publishing_package` 27, `test_publishing_thumbnail` 29, `test_publishing_studio` 17), all 111 pass; 63 fail, the same 63 as before the sprint (TST-013). TypeScript clean. Browser suite on the isolated sandbox (8011/3012), 19 suites: the full run gave 228 of 229 checks, the new publishing suite 16 of 16. The one failure was the polish check on review keys, which had timed out once earlier in the day; it now failed three times in a row. Cause: the check pressed R while the approval before it was still saving, a moment in which the interface ignores review keys (UIX-060). The check now waits for the confirmation and passed three runs in a row; the other 18 suites were not rerun after that one-line test change. Sandbox provider usage: none.
  - **Provider usage:** No Gemini request was made in this sprint: every generation in the tests and the sandbox was answered from saved answers (`CLIPR_STUDIO_PUBLISHING_ANSWERS`), and the sandbox ledger recorded no call. The prompt has not been tried against a live model.
  - **Reference:** [PUBLISHING.md](PUBLISHING.md)
- **December 15, 2026 · Layouts checked and fixed; rest of the design audit (RFM-016, RFM-017, UIX-059).**
  - **Found:** all six layouts export without error. Blurred background, Split screen, Full picture and Manual crop did what they say. Automatic crop and Follow one face were identical to Blurred background on this computer because the face detector was not configured, and nothing said so. With the detector, Automatic crop worked; Follow one face still fell back whenever the face was absent for part of the clip.
  - **Now:** Follow one face crops onto the face where there is one and shows the whole picture elsewhere. A finished export that could not use its layout says why. The layout choice and Settings warn when the detector is not set up. This computer's `.env` points at the existing local model file; nothing was downloaded.
  - **State:** implemented and verified in a sandbox copy on one 8 s clip. **Not live:** the Studio on 8010/3011 still runs `64db65b` and needs a restart, with the owner's approval, for the code and the `.env` line to take effect.
  - **Tests:** Backend on this Windows computer: 762 tests, 10 new (`tests/test_face_following.py`), all 10 pass; 63 fail, the same 63 as before this change and as on the unchanged checkout (TST-013). TypeScript clean. Browser suite on the isolated sandbox (8011/3012): the full run gave 202 of 213 checks; all 11 failures, in the history, shortcuts and workspace suites, came from this session's own player-bar changes (a label wrapper and a one-line rule) and were corrected; those three suites then passed 98 of 98. The other suites were not rerun after that correction. An earlier run of the day was invalid because code was edited while it ran and the sandbox worker refused its jobs. Sandbox provider usage: none.
  - **Provider usage:** none. No Gemini request, no YouTube request, no download.
- **December 15, 2026 · Resumable downloads, redownload, larger previews, design pass (SRC-006, SRC-007, SRC-008, UIX-058, UIX-059).**
  - **Why 1080p downloads broke:** a 512 MiB limit on the file and a 1 GiB limit on staging, and a stop of any kind deleted everything fetched. Read from the code; no failed job was on this computer to confirm it.
  - **Now:** a stopped download keeps its bytes; Pause, Resume, Start over and Discard in Source assets; the limit is 2 GiB and an oversize video is refused before it starts, with the sizes; "Download again from YouTube" replaces the source once the new file is checked; previews have a scrubber, sound and a large view, and the panel beside the clip list shows the whole picture.
  - **State:** implemented, offline verified, one live engine resume. **Live on this computer:** the Studio on 8010/3011 runs `64db65b`. Restarted with the owner's approval on December 15 at 16:12 onto `64db65b`: queue idle, database copied by hand first (INF-023), five tables equal after the start, `/api/runtime` unchanged, the project answer carries `partialDownload`. Not run in Studio on a long video, and not on the Mac.
  - **Tests:** Backend on this Windows computer: 752 tests, 6 new, all 6 pass; 63 fail and all 63 also fail on the unchanged checkout of `69934f9` (746 tests, 64 failing there; none is new, TST-013). TypeScript clean. Browser suite on the isolated sandbox (8011/3012): the full run gave 209 of 213 checks; two download checks and one decisions check were written for the old controls and wording and were updated, and one polish check (rejection reasons after a key press) timed out once and passed unchanged on the rerun. The three suites rerun: download 3 of 3, polish 8 of 8, decisions 14 of 14. Sandbox provider usage none.
  - **Provider usage:** no Gemini request; the ledger was not touched. YouTube: two metadata reads and two transfers of the 80 s NIH video by the engine command.
  - **Windows:** the pinned downloader (`requirements-download.txt`) was not installed in `.venv` here and was installed for the live check. The snapshot tool fails on Windows (INF-023), and 63 backend tests fail here unchanged (TST-013).

- **Session concluded, December 11, 2026. Development frozen.**
  - **Running:** the isolated dev Studio on release `rc3-65957fbfd6c4` (http://127.0.0.1:3020) for owner production testing.
  - **Stopped:** the stable and experimental test environments.
  - **Accepted:** UIX-057.
  - **Stable release blockers pending:** INF-021, INF-022, TST-012.
  - **Untouched:** the live Studio (8010/3011, `dc15cbc`) and its checkout (`8312b56`).
  - **Preserved:** `v0.1.0-mvp` and `~/CliprBackups/v0.1.0-mvp-20261211`, dev snapshots in `~/Clipr/environments/dev/backups/`, the pre-isolation dev storage and its snapshots in `storage/dev/sprint26/backups/`, and the staged Mannan copy in `storage/dev/restore-mannan-staged/`.

- **Dev Studio on rc3, December 11 (owner approved).** http://127.0.0.1:3020 runs release `rc3-65957fbfd6c4`: rc2 plus the original YouTube URL in the project header, copyable (UIX-057). The restart followed the usual procedure (snapshot `pre-rc3-65957fbfd6c4-20261211-233458`, verified; unchanged after the stop). Projects, clips, captions, decisions and exports are unchanged. The Kochi excerpt sample now links to https://youtu.be/4Xm_oTR58Jo. INF-021, INF-022 and TST-012 stay pending. The live Studio is untouched.

- **Development paused; dev Studio in owner production testing, December 11.**
  - **Dev Studio:** http://127.0.0.1:3020 restarted on candidate `5c4ea9c` with the safe procedure (snapshot `pre-restart-20261211-230856`, verified). It passed the acceptance test on the owner's Kochi vlog: fresh Malayalam transcription, Fast and Smart offline, automatic framing and batch layout, Noto captions, editing and playback, a 1080×1920 MP4 export, the System panel and runtime isolation.
  - **Stable release blockers recorded, not fixed:**
    - INF-021: caches written inside the release directory and shared by environments;
    - INF-022: backup registry without release identity;
    - TST-012: a test that depends on the local Gemini setup.
  - **Also recorded:** UIX-056, the System panel storage summary showing no models.
  - **Live Studio (8010/3011):** untouched.

- **Runtime isolation implemented and release candidate v0.1.1-rc2, December 11 (INF-020). The live Studio was not touched.**
  - **Environments:** `~/Clipr` with immutable releases, dev, stable and experimental environments, and shared read-only models; launcher `~/Clipr/bin/clipr`. [RUNTIME_ENVIRONMENTS.md](RUNTIME_ENVIRONMENTS.md)
  - **Dev Studio (8020/3020):** isolated, running `rc2-5c4ea9c30e50`. Its project list is empty: the Mannan project was deleted through the Studio's Delete action at about 22:30, and the owner chose to leave it deleted.
  - **Verified:** a disposable code change rendered only in the experimental environment, while dev and stable stayed byte-identical. Also verified: tampered code refused, cross-environment storage refused, no configuration leak, shared models read-only, and rollback.
  - **Candidate tests:** unit 740/741 (TST-012), TypeScript clean, production build OK, browser 17 of 17 suites (213 checks), real-browser check 4 of 4. [RELEASE_v0.1.1-rc2.md](RELEASE_v0.1.1-rc2.md)
  - **Not done:** the live migration, which needs approval. The checkout the live Studio runs from stays on `8312b56`.

- **Runtime isolation, December 11 (INF-020, release blocker). Investigated and planned; nothing changed.**
  - **Finding:** every Studio launches exports from the repository folder, so engine changes there apply to the next export of the live and the development Studio without a restart.
  - **Live impact so far:** none. The newest live export is from December 10; today's three live jobs ran before any code change.
  - **Live impact if exported now:** the 23 of 44 live clips with Malayalam captions would be drawn with the newer caption code; the other 21 are identical.
  - **Plan:** one self-contained directory per environment with its own code, build, configuration, storage and Python environment, shared read-only models, and guards that refuse a job when the code changed since start. [RUNTIME_ISOLATION_PLAN.md](RUNTIME_ISOLATION_PLAN.md)
  - **Dev Studio (3020/8020):** runs `9643640` with the Malayalam font setting; the Mannan clip is unchanged and ready for the owner to set Noto and re-export.

- **Caption fitting, December 11 (CAP-023, owner decision on Noto Sans Malayalam). Built and verified in the reproduction copy against exported frames; not on the dev or live Studio's running code.**
  - **Dev Studio (3020/8020):** restarted onto `7bca151` with approval; the Mannan project is unchanged (approved, revision 7, exports hash-identical).
  - **Fitting:** caption lines are wrapped by widths measured from the real fonts, inside the 795 px safe area, two lines at most; longer captions become successive timed screens; only a single over-wide word is drawn smaller.
  - **Fonts:** Noto Sans Malayalam SemiBold and Malayalam Sangam MN Bold are both in the caption settings; Noto is the default for new Malayalam clips when installed. Existing clips are laid out exactly as before; saved text is never changed.
  - **Verified:** Mannan clip exported with Noto in the copy; every line inside the margins; preview and export agree within 3 px at 1080×1920 and at 390 px.
  - **Open:** owner verification; a dev Studio restart to show the setting there; exports use the engine code in the repository folder (INF-020).

- **Dev rollout and font comparison, December 11 (owner approved).**
  - **Dev Studio (3020/8020) runs `f8d62cd`:** queue idle and a verified database snapshot first; every asset loads in a real browser; the Mannan project is unchanged (approved, revision 7, exports hash-identical) and ready for editing and re-export.
  - **Noto Sans Malayalam SemiBold (CAP-022):** installed and compared on real exports. More readable at phone size but 24% wider, so its widest line passes the caption margins. Default unchanged; owner decision pending.
  - **RFM-015:** the blurred background could stay black after a paused seek; fixed in the reproduction copy, not on the dev Studio yet.
  - **Live Studio (8010/3011, `dc15cbc`):** untouched.

- **Mannan production fixes, December 11 (owner production blockers). Accepted by the owner; verified in a reproduction copy against the exported MP4.**
  - **Reframing (RFM-011):** fixed the preview stacking bug that hid the picture behind the blurred background; the preview now names the segment at the playhead and its layout.
  - **Recalculate (RFM-012):** per segment or whole clip, without transcription, analysis or Gemini.
  - **Batch layout (RFM-013):** clip and project scope with counts first; hand-chosen layouts kept by default; exports kept and marked outdated; default layout for new clips in Settings.
  - **Malayalam captions (CAP-020):** drawn text repaired with saved cues unchanged; one Bold Malayalam font in export and preview. No dotted circles at full resolution or at 390 px.
  - **Open:** joined words from the recogniser (CAP-021); the font decision (CAP-022); project recalculation is not a job yet (RFM-014).
  - [Report](MANNAN_PRODUCTION_FIXES_2026-12-11.md)

- **Autonomous development programme, December 11. Nothing new is live; the live Studio still runs `dc15cbc`.**
  - **Committed:**
    - Sprint 26 UI (`1894b56`);
    - fixes `8ddf478`: orphaned stage processes (INF-014), the poster race behind the intermittent delete check (TST-011), decision-only saves in the feedback summary (EVL-024), and an opt-in render-first queue (INF-015);
    - Sprints 27–28 experimental editorial variant (`d5e0c22`, off);
    - Sprint 31 feedback summary (`84b4e31`).
  - **Sprint 30 (LFA-014):** batched decoding is about 2× faster but refused: it loses sentences at chunk joins and changes words in picks. The English default is kept (owner decision). [SPRINT_30.md](SPRINT_30.md)
  - **Also built and not live:**
    - System panel (UIX-054);
    - project status ignores failed exports (UIX-053);
    - Show in Finder for exports (UIX-055);
    - backup registry with the last verified backup shown (INF-017);
    - final independent review: six defects confirmed and fixed in `3e543f7` (INF-018): orphan cleanup scope, cross-site side-effect GETs, System refresh throttle, staged snapshots, `compare` with a folder, last good backup.
  - **Dev Studio load failure fixed (INF-019):** stale build after an in-place rebuild, not a code defect; verified in headed Chrome.
  - **Proposed v0.1.1:** candidate `3e543f7`, not tagged; unit 651/651, browser 194/194 checks in 14 suites, sandbox provider usage none, 0 YouTube seconds. [RELEASE_v0.1.1-rc.md](RELEASE_v0.1.1-rc.md)
  - **Verified in the dev copy:** English and Malayalam exports, cancel, retry, crash recovery and persistence. Release backup verified unmodified. 4.0 GB of unreferenced failed test sandboxes removed (owner approved).
  - **Not done:** owner visual review; live rollout; EVL-022 owner decisions; Sprint 29 (deferred).
  - **Next:** owner review of http://127.0.0.1:3020, then one approved idle restart onto the latest commit. [Report](AUTONOMOUS_DEVELOPMENT_2026-12-11.md)

- **Editorial intelligence programme, December 11 (Sprints 33–37, evaluation only, not live).**
  - Built an evaluation framework against owner labels (EVL-025, `0a5a03e`).
  - The labels are too few to compare methods: 34, all Malayalam except one non-editorial English clip.
  - Repeated decisions on the same clips disagree (3 of 8 agree).
  - Local model judges (Gemma 3 4B, Qwen3 4B) are negative.
  - Rule opening cues run against the owner's hook ratings (ρ −0.24).
  - Unit tests: 694/694.
  - **Next:** owner decisions on EVL-022 and one fresh vlog. [Report](EDITORIAL_INTELLIGENCE_2026-12-11.md)
- **Sprint 32 (Discover) closed, December 11 (owner decision on DSC-010).**
  - Live Discover activation is deferred. The implementation stays in sample mode, with `CLIPR_DISCOVER_LIVE` off.
  - No further Discover development for now.
  - Local-files-only mode stays available for a future compliant deployment.
  - Branding, as recorded by the owner:
    - the standard YouTube logo suits a feature inside an independently useful application better;
    - archived guidelines give a 20 dp minimum height;
    - the current minimum is not verified, so DSC-013 stays open.
  - The January 9 evidence expiry stays required (DSC-011).
  - Roadmap counts reconciled: 287 tasks, 186 open.
  - The candidate stays `3e543f7`.
  - **Next:** owner visual acceptance of the v0.1.1 candidate, then an approved rollout by hash.
- **Discover maintenance, December 11 (owner accepted Sprint 32 and the live test report). Built on `main`, not live.**
  - Discover is kept but disabled for live use until DSC-010 is decided. `CLIPR_DISCOVER_LIVE` is off by default and refuses live calls even with a key in `.env`.
  - `.env` is back to mode 600, and the keys were rescanned: none found in Git, history, storage or logs.
  - The logo keeps its clear space and is drawn larger. The brand-site minimum size could not be read (DSC-013).
  - 18 presets cover the last 365 days. Their keywords have not been tried live.
  - The live-check evidence expires automatically from 2027-01-09 (DSC-011). This works only while a `main`-based worker runs; otherwise run `.venv/bin/python -m studio.expiry` by hand on or after January 9.
  - A local-files-only guard (DSC-012) is off by default. [LOCAL_FILES_ONLY.md](LOCAL_FILES_ONLY.md)
  - YouTube's approval process was researched (DSC-014). Nothing was submitted. [YOUTUBE_API_APPROVAL.md](YOUTUBE_API_APPROVAL.md)
  - Tests: unit 689/689, browser 204/204 in 15 suites, no sandbox provider usage, 0 YouTube seconds.
  - No live API, Gemini or other provider request was made. The live Studio was untouched; the candidate stays `3e543f7`.
  - **Next:** the owner's DSC-010 decision.
- **Sprint 32 follow-up, December 11 (owner-approved):**
  - One live check: 4 results, 2 after filters, 1 relevant, 1 search call plus 2 units.
  - Built: official branding, terms and privacy pages with acceptance, and conservative ID retention (DSC-007 to DSC-009).
  - **Open:** DSC-010 (P1). Discover beside the yt-dlp downloader is a likely policy conflict for the whole application. Do not roll `main` out to live until the owner decides. [Report](SPRINT_32_DISCOVER.md#follow-up-december-11-owner-approved-live-check-branding-terms-retention-and-compliance-review)
- **Sprint 32, December 11: YouTube Discover (DSC-001 to DSC-009), built on top of the v0.1.1 candidate, not live.** Search, filters, presets, watchlist, channels and Settings › YouTube Data API; sample data only, with no request sent to YouTube. Discover never hands videos to the downloader (Developer Policies III.E.1). Unit 677/677, browser 203/203 in 15 suites (sandbox provider usage none). **Next:** owner visual review on 3020, then a key and approval for a live check (DSC-008) and the decisions in DSC-009. [Report](SPRINT_32_DISCOVER.md)

- **Sprint 26, December 11: professional UI/UX refinement (UIX-042 to UIX-051), committed `1894b56`, not live.**
  - Built in the dev copy on 3020/8020; the live Studio (8010/3011, `dc15cbc`) was not touched or restarted.
  - Find clips panel with every mode and where it runs; Create project as the primary; review from the preview (keys, filters, opt-in auto-advance, reasons); dashboard search, sort, filters and marked development checks; fill-height editor with resizable panels, timeline zoom, m:ss times, framing under Layout; UIX-042 early language suggestion (mocked in tests, not live checked, download reuse not built).
  - Verified: TypeScript clean; dev build ok; browser 193 of 193 (sandbox provider usage none, 0 YouTube seconds); unit 622 run with 9 failures, all in another session's untracked `tests/test_editorial_experimental.py` (engine work in progress), none in sprint 26 code.
  - **Next:** owner review of the build, then commit and an approved rollout. [Audit](UI_AUDIT_SPRINT26.md)

- **Release v0.1.0-mvp, December 11 (owner decision): personal MVP for use from December 14, on the live build `dc15cbc`.**
  - **Accepted:**
    - Malayalam: the Kochi vlog, 2 of 2 approved, counted by the owner.
    - Operations: database integrity ok; release backup of 9.9 GB verified (1,184 files hash-identical, every database copy passes its integrity check, `compare` same, `.env` private).
    - Tests: unit 590 and browser 189 at the live code.
  - **Not accepted yet:**
    - English Smart offline: the EVL-022 run is done, but no owner decision was recorded and the release went ahead with EVL-022 open;
    - no live export in this cycle;
    - the conflict banner has not been seen live.
  - **Roadmap:** 17 tasks closed (16 implemented with sufficient evidence, plus EVL-013); 6 with acceptance still open and 16 incomplete kept post-MVP; 247 tasks, 147 open.
  - **Next:** owner decisions and an export on EVL-022, then English rule decisions (EDT-034, EDT-035, EDT-038), then UIX-042.
  - [Release report](RELEASE_v0.1.0-mvp.md) · [MVP guide](MVP_GUIDE.md)

- **EVL-022 run, December 11 (owner approved source): 5 English podcast clips are ready for owner review.**
  - **Source:** The Linux Foundation interview, CC BY. Credit The Linux Foundation and link the original on published clips.
  - **Workflow:** the normal one on `dc15cbc` (Create project, English, Podcast, 480p, Smart offline, 5 clips, 60 s, Automatic layout, Minimal captions).
  - **Timing:** download 32.7 s; transcript 290.4 s (peak 1.69 GB); editorial 8.3 s (peak 1.07 GB).
  - **Results:** 46 stories, 10 passed the gates, 5 recommended (4/0/1 by third). No Gemini request.
  - **Observations (not ratings):** clip 2 is the closing thanks (EDT-038, new); clip 1 ends on a set-up (EDT-035).
  - **Next:** owner decisions in Studio, then the acceptance checklist.

- **Sprint 25, December 11: final MVP acceptance (target: personal release Monday December 14).**
  - **Live:** `dc15cbc` stays live (sprint 24 rollout accepted). No restart, no code change.
  - **EVL-022:** proposed source awaiting owner approval: The Linux Foundation interview (https://www.youtube.com/watch?v=6in8reiDPPg, 28:19, CC BY shown on the watch page).
  - **Readiness:**
    - unit tests 590/590 and browser 189/189 on the live code;
    - live history shows downloads, transcripts, Smart offline and renders completing;
    - no critical defect blocks regular personal use.
    - Care points (each has a workaround): EDT-036 (use the downloaded source), Create & analyse uses Gemini, UIX-039 not seen live, no automatic backup.
  - **Open M0/M1 tasks classified:** 2 MVP blockers (EVL-022, EVL-013), 38 in the live build to accept at sign-off, 28 post-MVP, 33 deferred research.
  - **New:** EDT-037 (advanced hook and virality prediction, deferred).
  - **Prepared:** owner guide ([MVP_GUIDE.md](MVP_GUIDE.md): daily use, settings, limitations, backup, recovery, rollback) and the acceptance checklist ([SPRINT_25.md](SPRINT_25.md)).
  - **Next:** owner review and source approval, then EVL-022 and the checklist.

- **Sprint 24 rollout, December 11 (owner approved): the live Studio runs `dc15cbc`.**
  - **Preservation:**
    - idle graceful stop, backup after shutdown, integrity ok;
    - the database is identical to the pre-stop snapshot (10 tables);
    - 34 clips identical, and 129 of 133 files identical (the other 4 are Studio logs);
    - no provider call.
  - **Live verified:**
    - English smart offline: the labelled check project completed with 5 of 5 recommended and captions;
    - Hindi refused with the language named, then corrected through the control;
    - Kochi and NASA offered;
    - remembered language, and the suggestion without override.
  - **Not exercised:** the conflict banner is live, but no live project has a conflict.
  - **Finding (EDT-036):** a subtitle file is judged far more leniently than a word-timed transcript (50 of 53 pass against 22 of 55), and two picks are introductions. The cause is not established, and no tuning on NASA.
  - **Owner decisions:**
    - UIX-042 approved, to build after acceptance testing;
    - English transcription speed is post-MVP (LFA-014);
    - EDT-035 stays pending;
    - no more NASA tuning.
  - **Next:**
    - owner acceptance testing;
    - EVL-022 on a fresh authorised English podcast (download-and-transcribe path).
  - [SPRINT_24.md](SPRINT_24.md#rollout-december-11-owner-approved-the-live-studio-runs-dc15cbc)

- **Sprint 24, December 11: English smart offline support and language usability (EVL-020, EDT-034, UIX-038–UIX-041). Built and verified offline and in the sandbox; not live.**
  - **EVL-020 closed:** the owner approved both smart offline clips on the unseen Kochi vlog (2 of 2, bounds unchanged). This is a small sample and not a reliability claim; hook, context and ending were not rated.
  - **English rules (EDT-034):**
    - Endings and context for English live in their own module (`engine/editorial_english.py`) and are chosen by the project language. Shared fusion and ranking are unchanged.
    - Malayalam output on the Kochi vlog is identical to the saved run.
  - **NASA HWHAP 418 (development evidence; the housekeeping cue was tuned on it):** with English rules, 22 of 55 stories pass and 5 are recommended; with the Malayalam rules, 0. No human has rated the picks.
  - **Studio build:**
    - Smart offline is offered for English (opt-in); Hindi and other languages are refused with the language named.
    - Language suggestion from saved metadata, a conflict banner, a clearer tooltip, and the remembered last language (`f93b6f9`).
  - **Verification:** unit tests 590/590, TypeScript clean, browser 189/189. No Gemini request, no model, no dependency.
  - **Live:** rolled out to `dc15cbc` (entry above).
  - **New:**
    - EVL-022;
    - EDT-035 (set-up endings, seen on NASA pick 2);
    - UIX-042 (no suggestion before the first download).
  - [SPRINT_24.md](SPRINT_24.md)

- **EVL-020 run, December 11 (Kochi vlog, owner approved):**
  - **Language:** the project had been created as English (the form's default) against confident Malayalam metadata, so smart offline was correctly refused. It was corrected to Malayalam with approval.
  - **Results:** smart offline recommended 2 of 5 clips, and the frozen fusion at 60 and 90 s gives the same 2. Only 3 stories pass the gates, and one repeats another.
  - **Preserved:** source and earlier clip.
  - **Waiting for:** owner feedback through normal use.
  - **Added:** UIX-038–UIX-041 (language recommendation, conflict warning, clearer tooltip, remembered language).

- **Sprint 23 rollout, December 11 (owner approved): the live Studio runs `52c19a7`.**
  - **Active:** smart offline (opt-in, Malayalam and mixed only), Most Replayed preservation and nominations, report-only structural diagnostics, the read-only feedback summary. density-v1 stays the offline default.
  - **Preservation:** idle graceful stop; the database is identical before and after (10 tables, integrity ok); 31 clips and 82 owner files unchanged; no job created by the checks.
  - **Live checks:**
    - Malayalam projects offer smart offline;
    - English projects are refused, in the UI and by the API (409);
    - sources without a heatmap process normally;
    - no metadata request was made.
    - Evidence: `storage/validation/sprint23/restart-52c19a7/`.
  - **Next:** EVL-020 on the owner's fresh Malayalam vlog (frozen engines first, feedback from normal use), then EDT-034 for English podcasts.

- **Sprint 23, December 11 (owner approved): replay nominations, structural diagnostics and smart offline (EVL-021, EVD-035, EDT-033, EDT-034; M0/M1). Live since the rollout above (`52c19a7`).**
  - **Sprint 22 ratings (human, blind):**
    - worth 4.33/5, first 3 s 3.67/5, understood alone 5/6, finished 5/6;
    - clip 9's moment rated 5/5 at both 49 s and 69.7 s;
    - refined clip 1 went from 2 to 4; refined clip 10 lost "understood alone".
  - **Frozen baseline:** the Sprint 22 engines are unchanged or changed only additively; fusion with defaults matches the saved run exactly. EVL-020 must run against them first.
  - **Most Replayed (EVD-035):**
    - kept from the download's own metadata, with no extra request;
    - validated against the media and stored with provenance; missing is normal;
    - its peaks only nominate places to look, which then pass the same gates; intensity is never a score;
    - on Paalukachal the same five picks come back, two of them marked as replayed.
  - **Structural diagnostics (EDT-033, report-only):**
    - late first word (picture and sound aware), silence at the end, a long stretch without a change, and an opening promise not kept (only with evidence);
    - 1 flag on 16 rated clips, on an owner 5/5 clip, recorded as a disagreement.
  - **Smart offline:** an opt-in Studio action for Malayalam and mixed projects (sandbox verified). English endings are not read (EDT-034).
  - **Feedback:** a read-only summary of owner decisions per method, from normal use.
  - **Waiting for the owner:**
    - a fresh vlog for EVL-020;
    - approval of an idle restart to make smart offline available.
  - **Tests:** backend 572/572, TypeScript clean, browser 187/187 in 14 suites. No provider request. [SPRINT_23.md](SPRINT_23.md)

- **Hook and engagement research, December 11 (research only):** YouTube Most Replayed (via the installed yt-dlp) and Reel Runbook's structural checks recommended (EVD-035, EDT-033, both pending). Acliptic: English only, no licence. SnapUGC and Lighthouse: not feasible locally or not relevant to speech. No download, no install, no production change; EVL-020 untouched. [HOOK_ENGAGEMENT_RESEARCH.md](HOOK_ENGAGEMENT_RESEARCH.md)

- **Sprint 22 rollout, December 11 (owner approved): the live Studio runs `ddec42b`.** Only the app fixes are active: UIX-036 (provider failure apart from project status), UIX-037 (Checker's notes on decided clips) and RFM-010 (saved Automatic layout in the quick preview). The production selector is unchanged (density-v1, 60 s).
  - **Preservation:** idle graceful stop; database identical before and after shutdown (9 tables); after the start the 9 tables are unchanged and only the new empty `layout_plans` table was added; 31 clips and 55 owner files unchanged.
  - **Live checks:** read-only, all passed. Evidence: `storage/validation/sprint22/restart-ddec42b/`.
  - **Owner decisions:** 90 s allowed for editorial evaluation; 60 s production default kept; editorial rules frozen until the sprint 22 blind review (EVL-021); EVL-020 kept unseen.

- **Sprint 22, December 11: editorial refinement and candidate fusion (EVL-019, EDT-028, EDT-029, EDT-030, EVL-021, EDT-031, EDT-032, RFM-010; M0). Committed, not active; the live Studio still runs `1c8d833`.**
  - **Owner ratings (human, blind):** density-v1 publishability 3.6/5, hook 4.2/5, alone 5/5, finished 4/5. Editorial-v1: 2.6/5, 3.6/5, 2/5, 2/5. Coverage improved, editorial quality did not. One baseline rating changed between sessions; not over-weighted.
  - **Clip 9** (2453 s, 5/5, ends mid-dialogue): the finished thought and reaction end 13 s later (69.7 s whole). A pause alone was misleading, and so was a transcript gap: it was full of sound. No clean 60 s version by the rules.
  - **Built, offline and evaluation only:**
    - `engine/editorial_refine.py`: opening, context, payoff and ending judged apart; ending and context are gates. An ending is complete only with a closing form and a boundary after the reaction tail.
    - `engine/candidate_fusion.py`: both selectors intact, proposals merged and refined. On the vlog, 23 of 68 refined stories pass, 5 picks by third 3/1/1; 12.7 s from source, peak 1.1 GB.
  - **Diagnostic on the 10 rated clips** (development data): no unfinished clip marked complete. Context is too strict for 2 understood clips. Rule hook and density do not track owner ratings (EDT-032).
  - **RFM-010:** saved Automatic layout in the quick preview (commit `af3dcfa`), sandbox only.
  - **Waiting for the owner:** ratings of the 6-clip pack (`storage/validation/sprint22/blind-review/review.html`); a decision on the length limit for moments like clip 9; approval of an idle restart for UIX-036, UIX-037 and RFM-010.
  - **Tests:** backend 545/545, TypeScript clean, browser 186/186 in 14 suites. No provider request, no model download. [SPRINT_22.md](SPRINT_22.md)

- **Sprint 21, December 10: local editorial intelligence (EVL-018, EDT-025, EDT-026, EDT-022, EDT-024, EDT-027, UIX-036, UIX-037, RFM-010, EVL-019, EVL-020; M0). Committed, not active; the live Studio still runs `1c8d833`.**
  - **Owner evidence:** fitness vlog, 3 of 5 approved; rejections for weak hooks and bad endings; all 5 from the first 40 %. One test only.
  - **Cause:** density-v1 normalises each window to its own best, so ties at 60 go to the earliest windows. Its splitter breaks Malayalam words.
  - **New opt-in engine `deterministic:editorial-v1`:**
    - scores the whole source on one scale;
    - keeps a 40-candidate pool;
    - scores openings and endings;
    - cuts at pauses inside rows with matching captions;
    - checks topic drift.
    - Vlog picks spread 2/2/1 by third. 18 s and 1.03 GB with audio evidence; 0.3 s text only.
    - Its readings do not separate the owner's approved and rejected clips, so it is unvalidated.
  - **Semantic check (Gemma 3 4B):** discriminates but is unvalidated; 27 s per candidate, 3.8 GB. Evaluation only.
  - **UIX-036, UIX-037:** a provider failure is kept out of project status; decided clips show the payoff warning in Checker's notes. Sandbox verified, not live.
  - **Tests:** backend 523/523, TypeScript clean, browser 185/185.
  - **Next:** owner blind ratings (`storage/validation/sprint21/blind-review/review.html`). Activation needs owner approval and an idle restart. [SPRINT_21.md](SPRINT_21.md)
- **UI polish pass, December 10 (UIX-035; M0).** **Live on `1c8d833`** after an approved restart (database, clips, files and decisions preserved).
  - **Change:** frontend only, verified in an isolated sandbox on copied data. Thirteen small fixes to badges, caption notices, card alignment, counts, the segment rail, monitor controls, CC size and timeline labels.
  - **Tests:** browser 183/183, TypeScript, production build, backend 488/488.
  - **Second pass (owner approved):**
    - dashboard count fixed in the API;
    - one project width;
    - no button for the current decision;
    - firmer caption edge over bright footage (Minimal outline 4 and shadow 2);
    - preview glyphs now match the export within 1 px.
  - **Tests:** browser 183/183, backend 492/492.

- **Sprint 20, December 10 — live rollout of sprint 19 and owner usability requests (CAP-017, CAP-018, CAP-019, UIX-031–034, RFM-009, EDT-022–024; M0).**
  - **Live:** after an approved idle restart, the Studio (http://127.0.0.1:3011) runs `b0428c1` (sprint 19), worker request limit 3. The backup after graceful shutdown has integrity ok. The 8 original tables are unchanged, `clip_feedback` was added, and 14 owner files are hash-identical.
  - **Caption rebuild:** owner-approved Rebuild old captions on Paalukachal rebuilt 6 clips, skipped 0, and left 0 walls. Decisions, exports and `141de907` are unchanged.
  - **Committed in `f24afff` and `92a1a1d`, verified offline and in the sandbox, not live:**
    - every cue drawn at most two lines, with long cues split into two-line screens for display only (CAP-018);
    - Automatic layout for new clips (UIX-033);
    - CC in the preview (UIX-034);
    - New / Earlier version / Development check labels, with a note that earlier decisions are not current engine performance (UIX-032).
  - **Readability:** reviewed against the approved clip; the preview matches the export; no change (CAP-019).
  - **Limitations:** EDT-023 (visual payoff) and EDT-024 (topic drift) recorded.
  - **Tests:** 488/488 backend, TypeScript clean, browser 183/183 in 14 suites.
  - **Provider use:** no Gemini request, no model, no benchmark. Provider usage was unchanged: no provider could be called by this work, and sandbox usage was none.
  - **Activation (owner approved, after sprint 20):** the live Studio now runs `a4b32c5`.
    - The backup after graceful shutdown has integrity ok, and the database is identical after the start.
    - 26 clips, 14 owner files and all decisions are unchanged.
    - CC, the labels and the wall notice were checked live, read-only.
    - The Automatic default was checked on a temporary database copy, and the long cue rendering offline.
    - No clip was created in an owner project.
  - **Next:** fresh owner acceptance testing. [SPRINT_20.md](SPRINT_20.md)

- **Sprint 19, December 10 — owner acceptance feedback (EVL-017, CAP-017, EDT-021, EDT-022, UIX-031, RFM-009; M0).** The owner reviewed Paalukachal: 1 approved, 9 rejected (caption placement, endings), recorded as human evidence with decisions untouched. Caption walls come from 6 clips saved before CAP-016: Rebuild old captions (skips edited, exported and exporting clips), two-line burn-in with the shaper's own break (116/116), and a preview at the export's size, margins and break (parity 0/116). Endings settle at speech pauses for recogniser window cuts, drop closing fillers and keep vlog reaction room; the approved clip's cuts are unchanged and 2 endings are flagged mid-sentence (EDT-022). Rejection reasons, counts, Rejected collapsed, approved clips no longer "Needs review". Sandbox and offline verified; **not live** (Studio still `262a032`, restart needs approval). No Gemini request. 482/482 backend, TypeScript clean, browser 181/181. [SPRINT_19.md](SPRINT_19.md)

- **Sprint 18, December 10 — final activation and acceptance testing (UIX-022, UIX-025–030; M0/M1).** Approved idle restart: the live Studio (http://127.0.0.1:3011) runs `262a032` (sprints 17 and 18); 8/8 tables unchanged, owner asset hashes unchanged, worker request limit 3. Live acceptance workflow passed in its own labelled project: download and export percentages with cancel and retry, one marking form, Rebuild captions, split preview, Automatic layout plan, 1080 × 1920 export, no page errors. UIX-029 and UIX-030 completed and live verified; UIX-022 reviewed and kept, still in progress (names await the owner). Two Paalukachal clips were rejected by a browser session before the acceptance run (reported, not reverted). No Gemini request. 460/460 backend, TypeScript clean, browser 172/172. Next: owner acceptance testing with [OWNER_ACCEPTANCE_GUIDE.md](OWNER_ACCEPTANCE_GUIDE.md). [SPRINT_18.md](SPRINT_18.md)

- **Sprint 17, December 10 — final UI refinement and release stabilisation (UIX-016–030, RFM-008; M0/M1).** Approved idle restart: the live Studio (http://127.0.0.1:3011) runs the sprint 16 build `fa008eb`; 8/8 tables unchanged; worker request limit 3. Live verified: the downloaded-source player in the browser (854 × 480, 80.4 MB, play and seek), and split-screen captions on the seam in a render of the owner's sample. Built and sandbox verified: real download percentage from bytes against the exact total, export percentage from FFmpeg progress, a two-panel split preview, Rebuild captions in the editor, one marking form, loading skeleton and actionable empty states, Needs review cards about 30 % shorter with expandable concerns, layouts fixed at 768 and 1024 px. Workflow with a cancelled and retried download and a cancelled and re-run export passed. No Gemini request. **Sprint 17 is not live** until another approved restart. 459/459 backend tests, TypeScript clean, browser 171/171 in 13 suites in one run on the final tree with the isolated production build, sandbox provider usage none. [SPRINT_17.md](SPRINT_17.md)

- **Sprint 16, December 10 — frontend polish and UX (UIX-016–028, RFM-008, PRV-012; M0/M1).** Gemini: the re-approved capability check answered 503 again (0 tokens, no retry); NASA requests not sent. Built: a full-source player with position, resolution, file size, origin, Show file and marking; measured progress for download, transcript, analysis, clip building and export (percentages only from counted parts, MB/s, elapsed, estimates after two parts, cached parts reused; indeterminate otherwise); one control height; project cards with counts and status; clip cards with per-clip posters, the method that chose them, source span and estimated caption timing, and no AI score; a Needs review section; plain layout choices; split-screen captions on the seam. Browser workflow YouTube URL → download → watch → mark → offline analysis → edit → approve → export passed in a sandbox on copies of the owner's projects. **Not live:** the Studio still runs `e642d28`; a restart needs approval. 453/453 backend tests, TypeScript clean, browser 171/171 in 13 suites with the isolated production build (shortcuts 29/29 rerun alone after a test fix), sandbox provider usage none. [SPRINT_16.md](SPRINT_16.md)

- **Sprint 15, December 10 — final backend fixes and live validation (CAP-016, RFM-008, PRV-012, EVD-029, UIX-016–024; M0/M1).** Saved clips rebuild captions from the cached transcript as two-line screens with estimated timing marked, and owner edits are kept unless the owner asks (CAP-016). Constructed stories get group framing; with no safe crop, automatic layout uses the blurred whole picture instead of bars, and shots under 2.5 s are not cropped (RFM-008). Approved idle restart onto `e642d28`: 8/8 tables unchanged, request limit 3. Live: both Paalukachal samples re-exported (18 and 15 screens; 50.0 s and 56.5 s; −16.0 and −16.2 LUFS; faces 100% contained); a manual visual moment created, edited and exported. **Gemini:** the probe needed FFmpeg's flite, absent on this Mac (fixed for text/JSON probes); the approved capability check then got a provider 503, using 0 tokens; there was no retry and the NASA run was not sent. UI backlog UIX-016–024 scoped. 443/443 backend tests, TypeScript clean, browser 159/159. [SPRINT_15.md](SPRINT_15.md)

- **Sprint 14, December 10 — live integration and MVP validation (EVD-029, EDT-018, EDT-019, EVL-016, CAP-016, RFM-008, PRV-012; M0/M1).** Approved idle restart done (stopped in 1 s, snapshot, 8/8 tables unchanged, Sprint 13 controls live). NASA 418 audio re-downloaded after a rights re-check (same SHA-256). **The approved Gemini run was not made:** its reservation is 26,562 tokens against 25,000 approved, and this Mac has no structured-output capability check, which is a further live request (PRV-012). Offline hybrid from the saved Gemini nominations: 60 s 1 recommended / 7 review / 5 refused; 90 s stories 2 / 10 / 0; all grounded. Blind pages now play audio (22 English, 15 hybrid). Silent visual moments built: marked in the full video, captionless one-cut stories with the source audio, exported (EVD-029). Live on Paalukachal: the offline route gives 8 review stories; two exported as 1080 × 1920 Malayalam samples, which exposed a caption wall (CAP-016, fixed offline) and framing fallback (RFM-008). Owner clip unchanged. 438/438 backend tests, TypeScript clean, browser 159/159. No provider request. [SPRINT_14.md](SPRINT_14.md)

- **Sprint 13, December 10 — MVP integration, offline (EDT-018, EDT-019, EDT-020, EVD-031, EVL-016, CAP-012; M0).** The owner accepted sprint 12 and the architecture "Gemini nominates complete moments, local processing constructs valid clips". The checker now rejects only invalid clips, and lists valid but uncertain clips for review with labelled concerns, never ranked or scored. Cached English replay: 2 recommended, 10 for review, 0 invalid, 0 new calls. Visual nominations now span the whole source (4/4/4 across thirds on both cached Paalukachal surveys; boil-over still missed; EVD-031 completed offline). Studio's transcript-highlight job gains opt-in local clip building (`buildClips`, off by default) and an offline rules action; Paalukachal offline gives 8 review stories under the vlog policy. Blind review page for the 22 English candidates and a Malayalam transcription page are built; the blind page has no audio (EVL-016, blocked). 436 of 436 backend tests, TypeScript clean, browser suites 156 of 156 checks in the sandbox (history hung once in its caption-edits test, was stopped after 921 s, and passed 33/33 alone; TST-010), sandbox provider usage none. No provider request; live Studio not restarted, so sprint 13 is not live. [SPRINT_13.md](SPRINT_13.md)

- **Sprint 12, December 10 — multimodal editorial intelligence (EDT-013, EDT-016–018, EVD-027–034, LNG-003).** The broad benchmarking phase is closed; the release-critical plan for December 14 is in [RELEASE_CRITICAL_PLAN.md](RELEASE_CRITICAL_PLAN.md). Local English construction and verification give valid, grounded clips but only 2 on NASA 418 (AI reading: 1 complete, 1 nearly complete; target 3 of 5). The first Malayalam editorial result was invalid (punctuation and podcast-policy defects, both fixed offline); corrected, Gemma 3 builds 12 grounded clips and its verifier passes none. Local vision (Qwen 3.5 2B, Gemma 3 4B) and YAMNet missed the boil-over and give no discriminating signal; reduced vision budgets guided by shots and audio do no better than uniform. EDT-015 live verified; EVD-028 fixed; evidence clips without transcript rows built. Tests: 417 of 417 backend tests (FFmpeg on PATH), 156 of 156 browser checks across 11 suites, frontend unchanged. No Gemini request; production defaults unchanged. [SPRINT_12.md](SPRINT_12.md)

- **Live local selector run, December 10 (EDT-014 completed, EDT-015, EVD-029; M0).** With the owner's approval: EDT-015 fixed (English-only guard in the engine, API and editor), the Singapore vlog corrected to Malayalam (config only), and the public-domain NASA 418 transcript imported as an internal evaluation project. One local highlight job ran in the live Studio across the whole transcript: 9 windows, 99.7% of the source covered, 36 of 36 candidates valid, 5 of 5 clips returned, every pick grounded on real rows. Progress was shown per window. Cancel at 3 of 9 took 1.02 s, and the retry reused those 3 windows and made 6 requests. Processing took 286 s (77 s, then 209 s). Peak: 3.53 GB resident in the worker tree and 0.92 GB footprint; Ollama reported the 3.18 GB model fully GPU-resident; no swap; memory pressure normal. 29,144 prompt and 3,341 output tokens. Developer reading, not a rating: 1 of 5 picks complete, 1 partial, 3 incomplete. Every score was 98. 3 of 5 picks were in the last third. 2 of 5 overlap a saved Gemini pick (Gemini is not ground truth). Research: `gemma3:4b-it-q4_K_M` is still the Malayalam recommendation, with a weaker lead than first thought; for vision, Ollama `qwen3.5:2b-q4_K_M` on the existing runtime. Nothing downloaded. No Gemini request. [SPRINT_11.md](SPRINT_11.md#december-10-live-local-selector-run)

- **Activation, December 10 (EDT-014, INF-011).** Approved restart, December 10: queue idle, graceful stop, snapshot, restart; API, web and worker healthy, `localSelector.ready=true`, 8 of 8 tables unchanged. INF-011 live: idle worker 956 B/s logical writes, from about 110 KB/s. No local job run: Studio has no English project, and the selector does not yet refuse other languages (EDT-015). No provider request.

- **Sprint 11 resumed, December 10 — local selector in Studio jobs (EDT-014).** Studio's transcript-highlight job can now use the local model or the no-model rule instead of Gemini, with no provider gate, and every clip is labelled by source in the editor. It is off unless `CLIPR_LOCAL_SELECTOR_MODEL` is set. 386 backend tests, the browser transcript (11/11) and export (13/13) suites and TypeScript pass. Not live yet: it needs an approved idle restart, and a Studio run with the real model has not been done. No provider request. [SPRINT_11.md](SPRINT_11.md#december-10-edt-014)

- **Sprint 11, December 9 (evening) — local intelligence, paused overnight.** The approved Ollama runtime, Qwen3-4B-2507 and Whisper Small were verified and installed outside Git, and the remote is now SSH. Offline on NASA 418, the local selector met its contract (100% valid; cancel under 1 s; resume; no remote socket). Memory is 3.18 GB resident once llama-server's prompt cache is off. Editorial quality is unrated. Sherpa: uncached 17.6 s for 16 min, and the gate prevents silence hallucinations. The idle-worker write defect is fixed in code but not yet live. Research reports for the Malayalam model and local visual evidence are written; nothing is approved. 382 backend tests pass; the browser export suite is pending. No provider request. [SPRINT_11.md](SPRINT_11.md)

- **Sprint 10, December 9 — Malayalam captions and group framing live.** With owner approval, the pinned Sherpa Malayalam model and arm64 runtime and the pinned YuNet weights were downloaded, hash-verified and configured outside Git. Sherpa decodes the 16-minute vlog in 15.9 s. Studio was restarted onto the sprint 9 and 10 build with every table and source unchanged. The owner's vlog is now Malayalam, and a local transcript job completed live (LNG-001, CAP-012). Automatic layout now crops shots where everyone fits a portrait window and keeps the whole picture elsewhere (RFM-006). On the vlog clip that is 5 of 19 shots, with 135 of 136 face samples contained; one profile face missed (RFM-007). A test export with 17 Malayalam cues is in `~/Downloads`. 352 backend tests and the browser export suite pass. No Gemini request. [Sprint 10](SPRINT_10.md)

- **Remote server audit, December 8 (INF-010).** The separate Instabox server (not Oracle) has 4 AMD EPYC vCPUs, 7.8 GiB RAM, no GPU and 16 GB free storage, with no FFmpeg or AI runtimes installed. It could run CPU work (transcription, Sherpa, face tracking, rendering) as a remote worker after setup; a remote executor does not exist yet. A job-aware keep-alive probe is installed for its idle auto-pause and stops before the 8-hour cooldown; the provider-side effect is unverified. [Audit](REMOTE_SERVER_AUDIT.md)

- **Sprint 9, December 8 — fixes from real-world use.** From the owner's Malayalam vlog export (development diagnostic only). Studio now offers Auto, English, Malayalam, Hindi and Mixed in the main form, resolves Auto only from caption metadata and local speech (never the title), asks when unsure, and corrects the language without re-downloading (LNG-001). An opt-in experimental Sherpa INT8 backend is wired for transcripts and export captions with speech gating and segment-level timing, but cannot run on the Mac: model, tokens and runtime are absent (CAP-012). Studio reports nominated, rejected and shown clips: the provider nominated 2 of 5 and placed the boil-over past the end of the source (EDT-006, EVD-024). Unobserved AI descriptions are labelled (BUG-003). The coverage map accepts YouTube's rounded duration (EVD-026). Framing diagnosed, not built (RFM-006). 341 backend tests, TypeScript, isolated build and 155 browser checks pass; no Gemini request, no download, Studio not restarted. [Sprint 9](SPRINT_9.md)

- **Full-source playback, December 8 (UIX-015).** Added **Full video** inside Source assets for an attached local source, using the existing source endpoint. Native play/pause, seek, volume and fullscreen controls; metadata-only preload, no autoplay, contained video sizing and cleanup on leaving the tab/project. No provider dependency, new download or source mutation. 321 backend tests, TypeScript, isolated production build and 151 unique browser checks pass across the full run and corrected provider-suite rerun. Provider ledger unchanged: 16 calls, 40,349 input/803 output tokens, 10,538 reserved YouTube seconds. No new provider request or live project/source edit. Activation needs a separately approved Mac restart.

- **Mac Studio activated, December 8 (PRV-010).** Owner-approved idle restart onto `cfd2627`; API 8010, frontend 3011 and worker healthy. New manual-clip control is served and its API validation responds correctly without writing. Original table/source hashes match, SQLite integrity and foreign keys pass. No analysis queued or retried. Restart ledger **14→14 calls / 8,622→8,622 reserved YouTube seconds**, tokens unreported (baseline had increased from the earlier 13/7,664 checkpoint before this restart). No Gemini/discovery request. Refresh Studio to see **Create manual clip** under Source assets. PRV-010 is complete at offline regression and live local activation level; provider recovery remains unverified. Evidence: `storage/validation/provider-resilience/activation/` outside Git.

- **Provider resilience and offline feasibility, December 8 (PRV-010 / EDT-013).** Missing discovery/configuration, absent capability evidence and provider outages now have separate messages/readiness. Persistent backoff blocks new reservations during cooldown; a first outage stops automatic native retries/fallback and unread transcript windows, and 404 blocks that ID until deliberate metadata refresh. Added manual source-range creation without an AI score; local transcript, preview, editing and export remain independent of Gemini. **321 backend tests, 149/149 browser checks, TypeScript and isolated production builds pass.** The first browser pass exposed an over-broad native readiness gate on transcript fixtures and a new test's incorrect editor-helper argument; both corrected, then all suites passed. Live database table hashes and both source hashes unchanged; integrity/foreign keys pass. Ledger stays **13 calls / 7,664 reserved YouTube seconds**, tokens unreported; zero new provider or discovery requests. No service restart or model/recognition/render-default change. PRV-010 was offline verified at this checkpoint; the later approved activation is recorded above. [Audit and local workflow](PROVIDER_RESILIENCE.md).
- **Offline highlights: feasible, not implemented or adopted.** [Study](../reports/Offline%20Clipr%20feasibility.md) recommends a provider-independent transcript/candidate contract and opt-in 3–4B quantized selector trial after approval, reusing existing stages, stable IDs, narrative assembly and rendering. Only about 4.47 GiB RAM was available at the research snapshot, against a 4 GiB child-process budget; actual model fit, speed and English/Malayalam editorial quality remain unmeasured. Approved speech/face artifacts and MLX/Ollama runtimes are absent. No download or inference occurred. New limits recorded: PRV-011 discovery age unknown; PLT-010 duplicate OpenCV/PyAV AVFoundation-class warnings, without a reproduced failure. **Next highest-priority unblocked task: EDT-013's opt-in no-model baseline and bounded local-caller contract on supplied transcripts; stop for review first.**

- **Analysis remains provider-blocked, December 8 (PRV-003).** Download completed; six user analysis attempts returned 503. Approved minimal text controls on 3.1 Flash Lite also returned 503 via both Interactions and generateContent; the latter reports high demand. Separately approved 2.5 Flash Lite control returned 404. This is not specific to the video; no working replacement is verified. Diagnostic generation ledger 6→9, tokens unreported, YouTube reservations unchanged at 5,748 s. No defaults, source media or running services changed. PRV-009 now preserves redacted error metadata from both SDK shapes; 310 backend tests pass. The subsequently approved 3.8 Flash and 4 Hydrogen text controls both returned 503/high demand. Their ledger moved 11→13 with YouTube reservations unchanged at 7,664 s (two intervening user attempts account for the increase from the earlier checkpoint). No working model is verified; all diagnostic budgets are used. Pause video retries pending provider recovery; further experiments need new approval. [Evidence](GEMINI_RELIABILITY.md#mac-analysis-failure-investigation--december-8-2026).

- **Model catalogue repaired, December 7 (PLT-009).** Fresh Mac model discovery had not been run. Metadata-only API listing populated 28 available IDs; the existing video route now resolves to Gemini Flash Lite. No prompt/media/generation request, no restart and no failed-job retry. Generation ledger remains 0 calls / 0 reserved video seconds. The user may retry one normal Studio analysis; generation remains unverified here. One user-initiated, rights-confirmed YouTube download is observed completed with its file attached.

- **Mac configuration restored, December 7.** Owner-approved idle restart removed the temporary blank process-level Gemini overrides, so Studio now reads the existing `.env` key and free-tier confirmation. Credentials were neither printed nor changed. API/frontend/worker, database integrity, foreign keys and preserved table hashes pass; provider usage stays 0/0. This is local configuration verification, not a Gemini capability test.

- **YouTube downloader, December 7 (SRC-001).** Implemented rights-confirmed source downloads in Source assets and `engine download`, with resolution/size/duration/free-space limits, cancellation/retry, probing before attachment and preservation of existing uploads. Downloading does not start AI analysis or grant external-processing consent. 309 backend tests, 145 browser checks across the full run plus corrected downloader-suite rerun, TypeScript and production build pass. No live YouTube media acquired; one specific cleared source is still needed for live verification. The owner-approved Mac restart activated the feature; services, SQLite, original table hashes and live rights-denial checks pass, with no video queued. [Usage and limitations](STUDIO.md#download-an-authorised-youtube-source-src-001)

- **Sprint 8, December 7 — native Mac migration.** Fresh Mac Studio served frontend 3011 / API 8010, active worker, intact SQLite, local transcript cancellation/retry, editing, preview and captioned export. 300 backend tests, all 142 browser checks, TypeScript and the production build pass on ARM64. `start.sh` and an exact Mac Python package snapshot are available. English four-hour policy and provider safeguards pass; local ledger remains zero calls/seconds. Software encoding remains default after three-run VideoToolbox comparison. Approved Windows models/fixtures are absent, so recognition/face and matched-host performance remain pending. A five-minute mixed workload cannot establish thermal throttling. PLT-001/002/003 remain in progress; Ubuntu and hard OS limits are unverified. Homebrew unexpectedly bundled unused OCR model data; it was removed and PLT-005 tracks a smaller distribution. Python was restored as explicit 3.13.18 after auto-removal during cleanup; the owner-authorised Mac-only restart onto that interpreter passed with identical saved table hashes and an idle queue. Windows Studio was untouched. [Setup and transfer inventory](MACOS_SETUP.md) · [Measurements and limitations](M4_BENCHMARKS.md)

- **Personal alpha, December 7.** Windows Studio was restarted on accepted build `bc8bb74` while idle. The API, frontend, worker, database integrity, local transcript download and external-processing permission checks passed on the running build. English transcript projects and local media retain the 240-minute limit. Native video and other Studio languages retain the 60-minute limit. Recognition defaults were preserved. The measured 18.6 minutes per source hour leaves the ten-minute target open. The Mercatus recording stays local and Gemini usage was zero. [Live verification](PERSONAL_ALPHA.md#approved-studio-restart) · [Podcast guide](PODCAST_STUDIO.md)

- **Sprint 7, December 7.** The 82-minute English podcast completed whole-source recognition and an isolated Studio replay. Court and four-hour fixtures passed local ingest, transcript replay and late export. 294 backend tests, 141 browser checks, TypeScript and the isolated production build passed at that checkpoint. The later personal alpha approval enabled the English route on Windows. [Results and owner guide](SPRINT_7.md)

- **Sprint 6, December 7.** Studio restarted while idle and passed health and database checks. CAP-014 and AUD-005 verified on real exports. Nine text-only role requests yielded three 90-second stories and one continuous cut for review, and zero passes at 60 seconds. 293 Windows backend tests and 139 browser checks passed with TypeScript and the isolated production build. Blind listening and speaker annotation packs are ready. [Sprint 6 results](SPRINT_6.md)

- **Malayalam research.** Sherpa INT8 is the preferred experimental Malayalam recogniser. The offline hybrid recovered 56 of 69 exact Latin-script words in the constructed mixed clips and was slower and less accurate than Sherpa on monolingual Malayalam. CTC token emission points and inferred word ends remain separate. The acquired Mercatus source is verified and has ten unlabelled excerpts. [Malayalam research](MALAYALAM_HYBRID_RESEARCH.md) · [Speaker handoff](SPEAKER_FRAMING_EVALUATION.md#acquisition-handoff)
- **Sherpa and frozen validation.** Sherpa improved read-speech WER and speed on the matched Malayalam pilot and missed all Latin-script reference words on synthetic mixed sequences. It remains unadopted. The frozen visual enhancement regressed at two windows and stays opt-in. No annotated two-speaker video was available to score. [Sherpa results](SHERPA_MALAYALAM_PILOT.md) · [Visual holdback](VISUAL_PRIORITY_HOLDBACK.md)
- **Open-source follow-up.** Opt-in speaker framing passed the invalid-region control. Two-speaker accuracy is pending. Visual prioritisation recovered all annotated report-event pairs at four and six windows on the saved fixtures, with a preparation/payoff tradeoff at two. The Malayalam model and dependency plan is ready for approval and independent references. [Prototype results](OPEN_SOURCE_PROTOTYPES.md) · [Malayalam requirements](MALAYALAM_ALIGNMENT_FEASIBILITY.md)
- **Open-source research.** Eleven upstream implementations audited, with deeper checks of OpenShorts, Chopify and WhisperX. The Windows probes found unsafe votes when a second face track is invalid and showed that whole-source motion maxima missed both reviewed late visual windows. No adoption decision or production change. [Research and five proposed improvements](OPEN_SOURCE_RESEARCH.md)
- **Product focus:** the first release targets podcasts and conversational videos, then lifestyle and family vlogs. 38 open tasks block the podcast MVP (M0) and 12 more block the vlog MVP (M1); EVD-009, EVD-024 and BUG-002 were pulled forward into M0 in sprint 9. 54 are deferred until after it. Sources over 60 minutes are refused today and are now a release requirement ([long-form design](LONG_FORM_ANALYSIS.md)). No release gate has been measured. [Release plan](MVP_RELEASE_PLAN.md) · [Classification](ROADMAP.md#mvp-classification)
- **Latest change:** sprint 5, December 6. Failed analysis stages can be retried on an explicit request (LFA-013). Exports from the end of a two-hour file verified by engine command, limits pinned and unchanged (LFA-005). Narrative assembly prototyped offline on developer-annotated moments (EDT-012). The Mercatus two-speaker recording acquired, ten excerpts chosen, unannotated (RFM-002). No provider request. 286 backend tests and 138 browser checks pass at `0493720`, and 287 backend tests after merging the other session's push (`7bef4b8`). [Sprint 5](#sprint-5-december-6)
- **Baseline:** `f7fbbfe` on `main` plus the evidence coverage map. 114 backend tests pass. The browser suite last passed 129 checks at `6821bcc`.
- **Active sprint:** CAP-002 is built, measured and still in progress: its criterion holds in full frame and blurred fit and fails in a centre crop. The transcript highlight stage has had its first live run and is reachable from Studio in the sandbox. The CAP-012 optimisation sprint is finished. The first live podcast experiment ran on December 6. Next is an independent review of its blind page. The timestamp-format experiment (EVD-017) and the Studio restart (UIX-001) were completed on December 5. [Roadmap](ROADMAP.md#active-sprint)
- **Major blockers:** No independent editorial evidence: no podcast set with reviewer labels (EVL-011) and blank human ratings (EVL-001). The model ignores the clip length limit on the transcript route (EDT-010). No adopted Malayalam recogniser: the candidate lacks usable word times and unseen-speech evidence (CAP-012). Clipr has not yet located a late payoff unaided (EVD-009). Further live Gemini experiments need explicit approval.
- **Open work:** 105 tasks of 161, 2 of them P0 (recounted from the canonical tables after sprint 9, December 8). Sprint 5 added EDT-012, AUD-005 and CAP-014 and moved LFA-013 and LFA-005 to in progress. The roadmap is the only backlog. [Tasks, priorities and acceptance criteria](ROADMAP.md)

The sections below summarise each area as it stood at its own checkpoint, newest first. Older sections are kept as history and can name work as pending that later sections report as done.

## Sprint 5, December 6

No provider request. Ledger 95 calls, 545,522 input and 28,174 output tokens before and after. No model downloaded, no paid service, no limit changed, the live Studio left running and not restarted, the held-out vlog untouched.

- **Two sessions, one repository.** Another session was editing the main working tree. This sprint ran in a second worktree, `clipr-sprint`, on its own branch, rebased onto that session's first push (`a49c3b2`) and merged with its second (`e1503a8`). None of its uncommitted files were read into a commit, changed or discarded. Regression results are from this worktree with nothing uncommitted: at `0493720`, 286 of 286 backend tests, 138 of 138 browser checks, TypeScript clean; at the merge `7bef4b8`, which added that session's documents and test scripts, 287 of 287 backend tests. The earlier browser runs of this evening were made in the shared tree and are not attributable to one commit.
- **Recovery of failed stages (LFA-013, in progress).** A stage that used its attempts is still left alone by default. An explicit retry reopens only failed stages, keeps finished ones, goes through the same lease, quota reservation and request cap, and is granted once per press. Studio names the failed part and offers Retry or Continue without failed parts. Verified with saved answers and simulated failures. **Not verified:** the buttons in a browser, and the running Studio, which needs a restart. [LONG_FORM_ANALYSIS.md](LONG_FORM_ANALYSIS.md#recovering-a-failed-stage-december-6)
- **Long-source export (LFA-005, in progress).** From a 2 h 9 min file: a highlight ending two minutes before the end, one at 80%, and a story from the start, middle and end. Sound 0 ms from the planned source time on every cut, burned-in source time read on two frames, 203 to 449 MB, under 11 s each, under 1 MB of temporary files. Chrome seeks to 2 h 5 min in 20 ms. Each of the limits is now pinned by a test and none was changed. **Limits of the evidence:** engine command, not Studio; a generated picture over authorised audio, since no authorised camera recording over an hour was on disk; trim handles not tested on a long source. [LONG_FORM_ANALYSIS.md](LONG_FORM_ANALYSIS.md#export-from-a-source-over-an-hour-december-6)
- **Narrative assembly (EDT-012, new, in progress).** Moment discovery and story construction are separated. `engine/narrative.py` keeps the sentences a story needs, in order, as cuts of an ordinary Story, and refuses when it is incomplete, would mislead by dropping a qualifier, or does not fit. On nine saved nominations: 5 fit 60 s, 9 fit 90 s, 4 refused at 60 s and not forced. None of three constrained candidates holds every role of its moment. **The roles were written by the developer. This verifies mechanics. It is not autonomous editorial discovery and not an independent judgement.** A mechanical guess with no model finds a third of the needed rows. [NARRATIVE_ASSEMBLY.md](NARRATIVE_ASSEMBLY.md)
- **Video benchmark (RFM-002, EVL-011).** The approved recording is on disk, checksum equal to the Commons record, read-only, outside Git, with audience questions left out. A scouting pass found 263 cuts in 63 minutes; ten excerpts cover camera cuts, close-up to close-up cuts, wide shots with small faces and face loss. **They are not annotated**, so no accuracy exists. Today's framing declined all 10 of ten 60 s excerpts that contain cuts ("Insufficient single-face coverage"), which leaves the export on its default framing; it tracked the face in 3 of three single close shots with no cut (crop travel 0.55 to 0.88 of the frame width) and declined 3 of three single wide shots. The speaker prototype cast 0 votes in 1,791 half-second windows and changed the crop on 0 of 16 runs. Framing a 60 s excerpt took 3.1 to 3.6 s today and 8.1 to 11.2 s with the prototype on. It is a three-camera stage recording and not a static two-shot. [PODCAST_VALIDATION_SOURCES.md](PODCAST_VALIDATION_SOURCES.md#acquired-candidate-1-december-6)
- **Coordination with the open-source research session.** Its speaker prototype and its benchmark runner were used as they are and not rewritten; this sprint supplied what its handoff note asks for: the canonical file, checksum, rights record and an unfilled manifest in its schema. It pushed twice during the sprint; this branch was rebased onto the first push and merged with the second, and the task counts include its EVD-025.
- **Found.** AUD-005: two of six normalised exports of real speech were outside the loudness gate. CAP-014: a subtitle cue that straddles the start of a cut shows words spoken before it.
- **Open as before.** Editorial completeness is unresolved: no person has rated a clip or a story. CAP-012, BUG-002, EVD-009 and EVD-024 are unchanged.

## Late sprint, December 6

Six approved text requests were sent and no other. Ledger: 89 calls, 495,198 input and 26,624 output tokens before; 95 calls, 545,522 and 28,174 after. No YouTube time, no paid service, no new model, no limit changed, the live Studio left running, the held-out vlog untouched.

- **Podcast highlight experiment (EDT-010, in progress).** NASA episode 418, same model, transcript and windows in both arms, music intervals excluded. **Technical:** candidates 8 of 8 nominations valid and inside 15 to 60 s, five recommendations; the range wording 0 of 9, at 80 to 150 s, no recommendation. One candidate request failed at the provider (503) and was not retried, so that arm has two windows of three. 50,324 input and 1,550 output tokens; every reservation held. **Editorial: not measured.** By the developer's reading, not a rating, five of the eight candidate clips stop before the payoff and the model's own complete thoughts here run 80 to 150 s. [TRANSCRIPT_HIGHLIGHTS.md](TRANSCRIPT_HIGHLIGHTS.md#first-live-podcast-experiment)
- **Blind comparison.** `storage/validation/highlights/review-nasa/review.html`: 16 audio clips of both arms in a fixed random order, with no run, wording, title, reason, rank or score; the arm of each clip is kept in `arm-key.json`. Click-tested. **No rating exists.** Audio only: nothing here bears on portrait framing or video podcasts.
- **Two-speaker video preflight (EVL-011, RFM-002).** The Tyler Cowen and Kareem Abdul-Jabbar recording is CC BY on YouTube and on Wikimedia Commons, 82 minutes, 1080p. It is a three-camera stage event with an audience: both speakers share the frame only in the wide shot. Partly suitable. Not downloaded. [PODCAST_VALIDATION_SOURCES.md](PODCAST_VALIDATION_SOURCES.md#preflight-of-candidate-1-december-6) · [SPEAKER_FRAMING_EVALUATION.md](SPEAKER_FRAMING_EVALUATION.md)
- **Sources over 60 minutes (LFA-005, pending; LFA-013 new).** The limit is four separate literals. The transcript route is held back only by project creation and export by the local-file probe. Proposed: 60 minutes for native video, four hours for English transcript highlights and export, with five steps first. Nothing changed. [LONG_FORM_ANALYSIS.md](LONG_FORM_ANALYSIS.md#studio-readiness-for-sources-over-60-minutes)

## Night sprint, December 6

No provider request: the ledger reads 89 calls, 495,198 input and 26,624 output tokens before and after. No model download, no change to duration limits, the live Studio left running, the held-out vlog untouched.

- **Constrained candidates (EDT-010, in progress).** Opt-in with `CLIPR_HIGHLIGHT_PROMPT=v3`: Clipr builds every valid 15 to 60 s excerpt that starts and ends on a sentence, the model picks one by identifier, and times are resolved locally. On the court transcript: 6,636 candidates, every row in reach, all 16 valid nominations of the two live runs on offer, 3% more bytes than the range wording. Pruning to three endings per start would lose 6 of those 16 and was rejected. **Not sent to a model.** [TRANSCRIPT_HIGHLIGHTS.md](TRANSCRIPT_HIGHLIGHTS.md#constrained-candidates)
- **Two-pass loudness (AUD-004, completed).** Measure, apply, limit, then measure the exported file and warn when it is outside the gate. Quiet, loud and unchanged speech, music, a level jump and two stories: -15.9 to -16.3 LUFS and true peaks of -2.9 to -6.6 dBFS. Audio and video aligned, 0 ms lag. Silence left alone. About one second more per export. The live Studio clip that missed the gate now measures -16.0 LUFS and -3.0 dBFS. The preview still plays the source level, and Studio's guide says so. No listening review. [BENCHMARKS.md](BENCHMARKS.md#two-pass-loudness-normalisation--local)
- **First real podcast (EVL-011, in progress).** NASA's Houston We Have a Podcast 418, 66 minutes, two speakers, for local internal evaluation; rights, checksum and exclusions recorded. Local English recognition against the official transcript: 5.7% word error, 3.3% character error, 92% of the recording found as speech, 0.34 times real time, clean joins. Draft annotations time 421 of 438 sentence ends and all 32 turns; a person has not checked them. Audio only, and the guest speaks 88% of the time. [PODCAST_VALIDATION_SOURCES.md](PODCAST_VALIDATION_SOURCES.md#selected-nasa-houston-we-have-a-podcast-418)
- **Two-speaker video (RFM-002, not started).** Eight candidates with a stated licence, none with a verified picture layout, none downloaded.
- **Review page.** Click-tested in headless Chrome: nine players load and play, no model title, reason, rank or score is shown, answers survive a reload, and the downloaded sheet is scored by `engine.podcast_gates`. A fault found and fixed: a choice made with a select was not always kept. **No rating exists.** Open `storage/validation/highlights/review-v2/review.html`.
- **Proposed next:** six text requests on the NASA transcript, three with constrained candidates and three with the range wording, about 53,000 to 58,000 input tokens on the free allowance. [Proposal](TRANSCRIPT_HIGHLIGHTS.md#proposed-first-live-podcast-experiment)

## Evening sprint, December 6

- **Length-aware highlights (EDT-010, in progress).** Each row now shows the rows a moment starting there may end on. Five text requests, no retry: 67,698 input and 1,511 output tokens; ledger 84 calls, 427,500 and 25,113 before, 89 calls, 495,198 and 26,624 after. 9 of 16 nominations accepted (56%) against 7 of 20 (35%). Over-long picks are 65 to 94 s, against 65 to 186 s. One part of the recording still yields nothing, and one recommended clip ends mid-sentence. Nobody independent has rated either list. [TRANSCRIPT_HIGHLIGHTS.md](TRANSCRIPT_HIGHLIGHTS.md#second-live-run-length-aware-wording)
- **Studio restart.** Restarted with the existing launcher after confirming no active job. The six existing projects, their seven clips and 22 jobs are byte-identical before and after. API, web and worker healthy. On one new project: the transcript route's guards, a local English transcript part, cancel, candidate import, an edit, a refused stale save, a cancelled export resumed to completion, and two exports with locally recognised captions. No provider request: ledger unchanged at 89 calls. Not done on the live Studio: resuming the transcript route (the next stage would send requests) and the screen checks, which ran in the sandbox. [STUDIO.md](STUDIO.md#restart-check-december-6)
- **Export audio (AUD-003, in progress; AUD-004 new).** A project setting, normalised or original. New projects default to normalised; older projects keep the source level. One live clip both ways: -14.8 LUFS and -1.4 dBFS normalised, -22.6 LUFS and -6.8 dBFS original, audio and video aligned, 0 ms lag. The normalised export misses the gate of -16 LUFS within 1 LU by 0.2 LU: the engine's one-pass filter is the cause, recorded as AUD-004.
- **Podcast validation (EVL-011, in progress).** [PODCAST_VALIDATION_SOURCES.md](PODCAST_VALIDATION_SOURCES.md) lists nine candidates with stated licences. Only two NASA episodes have two speakers, a clear status and an official transcript. Nothing is downloaded. `python -m engine.review_page` makes a local page with players, source times, transcripts and rating controls, with no model scores; the pack for the two live runs holds nine clips. No rating exists.
- **CAP-012** stays open: no reliable word times and no independent Malayalam accuracy.

## Autonomous session, December 6

- **Live highlight run.** Five approved text requests on the two-hour court transcript: 50,438 input and 1,965 output tokens, no retry, no media sent. Row identifiers were kept in 40 of 40 references. 13 of 20 nominations were longer than 60 s and were refused. 5 of 5 recommendations, from all thirds of the recording, exported as audio with a review pack outside Git. No reviewer has judged them.
- **Studio (LFA-009, in progress).** *Highlights from transcript* in the project menu queues a job that builds the transcript and recommends highlights through stored stages, with stage progress, cancel, resume after a worker restart and reuse. Verified in the sandbox with saved answers. The live Studio needs an approved restart to carry it.
- **Captions (CAP-003, in progress).** Generated cues are cut into screens of at most two lines at clause boundaries with every word kept. User-edited captions are untouched.
- **Ranking (EDT-009, in progress).** A topic label alone no longer removes a nomination. Replayed on the saved answers with no request.
- **Length limit (EDT-010, new).** A length-aware request wording exists as an opt-in and has not been tried with a model.
- **Validation (EVL-011).** Measured release gates and a blank reviewer sheet can be produced from any highlight result.
- **Malayalam (CAP-012).** 1.39 times real time and 8.4% character error with batches of 8, greedy decoding and no timestamp tokens. Not adopted: no usable word times, and the test clips may be training data.
- **Invented words (CAP-013, complete).** The local recogniser skips stretches of five seconds or more with no voice. Music, silence and noise fixtures: 38 invented words before, none after. English word error changes by at most 0.4 points on the meeting and improves on narration. A stricter filter lost real words and was rejected.
- **Word times for local captions (CAP-003).** Locally recognised captions keep measured word times, so screens are cut at word edges and split sentences are rejoined. On the two-hour transcript: 3,885 screens, none over two lines, 78 ending on a dangling word against 257 as recognised, every word kept.
- **No-caption notice (CAP-008, complete).** Studio says before export when a clip will have no captions and why, checked in the browser suite. English sources use the installed model by default.
- **Reservation (LFA-004, in progress).** The highlight request reserves tokens from the measured 3.3 bytes per token, with margin.
- **Cut boundaries (AUD-002, in progress).** Measured against the sound: no cut of the five live clips is inside a word and every end is in quiet. A clip now never starts before the middle of the gap to the sentence before, which puts 625 of 1,138 sentence starts in quiet against 585.
- **Loudness and joins (AUD-003, in progress).** Studio exports keep the source level (-13.6 LUFS, -0.3 dBFS on one clip). The engine's existing normalising option meets the release gate (-16.7 LUFS, -2.1 dBFS). Whether Studio uses it is the owner's decision. Two story joins measured without a click-sized step.
- **Reviewer sheet (EVL-011).** A filled sheet is scored against the human gates. None has been filled in.
- **Not done.** RFM-002 has no two-speaker video fixture. EVD-024 was not needed.

[AUTONOMOUS_SESSION.md](AUTONOMOUS_SESSION.md)

## Transcript-grounded highlights

Built on December 6 and verified offline. Opt-in and command line only. Analysis, Studio, export and the 60-minute limits are unchanged.

- **Grounding.** The transcript becomes sentence rows with stable identifiers, cut at measured word times. The model answers with row identifiers only, and every time in the result comes from the rows.
- **Validation.** Missing, malformed, unknown, out-of-window and reversed row references are refused with a reason, as are nominations outside the clip length limits.
- **Long sources.** Overlapping windows of 30 minutes cover the whole recording. Each window is a stage in the persistent store, so a stopped run resumes without repeating a request.
- **Ranking.** Nominations from all windows are merged, made distinct by topic and ranked for the whole source. A shortfall is reported with its causes.
- **Measured on the 2 h 9 min English recording, with a rule in place of the model:** 1,139 rows, 5 windows, 30 of 30 bad references refused, 5 of 5 recommendations on measured sentence boundaries and within 15 to 60 s, a run stopped after 2 windows resumed with 0 repeats, 0.22 s and 42 MiB.
- **Not verified.** Editorial quality: no model has chosen a highlight. Podcasts, reviewer labels, other languages and Studio use.
- **Ideas from AutoClip** (MIT): row-number answers, overlapping windows, sentence-safe edges. No code was copied. [Evaluation](AUTOCLIP_EVALUATION.md)
- **Studio** was restarted on December 6 with the existing launcher. API, web interface and worker answer, the database passes its integrity check, and 6 projects, 7 clips and 22 jobs are present.
- **CAP-012 optimisation sprint:** not started.

[TRANSCRIPT_HIGHLIGHTS.md](TRANSCRIPT_HIGHLIGHTS.md)

## Multilingual transcription

Measured on December 5 with the one approved model, Whisper Small multilingual, on the laptop's CPU. Opt-in and command line only. Studio, analysis, export and the 60-minute limits are unchanged.

- **Installed (LFA-010, completed).** `faster-whisper` 1.2.1 and a 464 MB model outside Git. CPU INT8, no GPU.
- **English (LFA-001, completed).** A recording of 2 h 9 min with twelve speakers gives one timed transcript at 6.5% word error in about 43 minutes, with 0.9 GB peak memory. Read sentences score 13.4% and a four-person meeting with overlapping speech 38.6%. Word starts are within 250 ms for 83% of words.
- **Long-form checks on the real recording.** 14 chunks, no repeats or disorder at the joins, correct times at the end of the source, cancellation in 1.1 s, and a killed run resumed without repeating finished chunks.
- **Malayalam fails.** 99% word and character error, and the output is not Malayalam script. Model identity, settings, audio, normalisation, voice activity filtering and chunking were each ruled out. Hindi is 57.9%.
- **Not measured.** Mixed Malayalam and English, two-person podcasts, conversational Malayalam and Malayalam word timings. No rights-cleared recording with an independent reference was found (EVL-011, in progress).
- **Also found.** The model invents short words over music (CAP-013). Its segments cut continuous speech mid-sentence and carry no speaker (CAP-003).
- **Next decision.** Step 1 of the Malayalam comparison ran with approval (CAP-012, in progress). A Malayalam fine-tune of Whisper Medium writes correct script at 13.6% character error when the sound is cut into windows of at most 9 s, against 99% for the stock model. It runs at 3.96 times real time, has no established word timings and may have seen the test clips in training, so it is not adopted. Next: speed work, an unseen check and timings, none needing a download. The speech backend is chosen by name, so a replacement does not change the pipeline.

[MULTILINGUAL_TRANSCRIPTION.md](MULTILINGUAL_TRANSCRIPTION.md)

## Long-form foundation

Built on December 5 and verified offline. Nothing in Studio, analysis or export uses it yet, and the 60-minute limits and quota rules are unchanged.

- **Whole-source transcript (LFA-001, in progress).** One contract for three routes: a supplied subtitle file, the owner's YouTube captions, and local recognition over an authorised file in overlapping chunks. Times are absolute source seconds. Word timings appear only when a recogniser measured them. Origin, language, writing systems, confidence and coverage are recorded. The existing parser, caption provider and speech-model loader are reused.
- **Stage store (LFA-003, in progress).** Each stage has an input fingerprint and a separate output fingerprint, five states, dependencies, atomic completion, explicit invalidation that cascades, and recovery of stages whose process died. A resumed run repeats no completed stage.
- **Cleanup (LFA-008, completed).** Temporary folders carry an owner marker. They are removed on success, failure and cancellation, and a sweep removes the folder of a killed process. Only folders that are provably Clipr's and whose owner is gone are removed. Local processing has configurable limits for source length, step time, temporary space, free disk and memory.
- **Measured on a synthetic four-hour source with a stand-in recogniser:** 12.6 s, 69 MiB peak memory, 18.3 MiB peak temporary storage, every tone found once with no timing error at 5 ms resolution, reuse in 0.10 s, cancellation in 0.47 s, and a killed run resumed in 6.2 s with 9 of 25 chunks reused.
- **Not verified:** real speech recognition. `faster-whisper` is not installed and the only model on disk is English-only, so no recording has been transcribed and Malayalam accuracy is unmeasured (LFA-010, CAP-004). The Studio worker does not run stages (LFA-009). The stage store is never pruned (LFA-011) and the render path still uses unmarked temporary folders (LFA-012).

[Contract, lifecycle and measurements](LONG_FORM_ANALYSIS.md#foundation-built)

## Long-form sources

A preflight on the held-out Malayalam vlog stopped before any request: the source is 3 h 10 min, Studio and the engine refuse anything over 60 minutes, one whole-video request would need about 606,000 tokens against a 200,000 allowance, and no authorised copy or transcript route exists. The source is still unseen. The audit found that the 60-minute limit and the per-minute token allowance are the same wall, that windowed video over a whole long source costs days of YouTube allowance under the current reservation rule, and that text is cheap: a four-hour English transcript fits one request. The proposed route is transcript-first with chunked discovery, global ranking and a few short verification windows, and for vlogs a per-shot frame survey with budget reserved for uncovered and late intervals. Offline, on a synthetic four-hour file, the shot index took 31 s and 88 MiB and found every known cut, windows covered the source without gaps, times mapped back exactly and duplicates merged. This is arithmetic, not editorial evidence. Nothing is wired into production and the limits are unchanged. [Preflight](MALAYALAM_VLOG_BASELINE.md) · [Design](LONG_FORM_ANALYSIS.md)

## Focused MVP

The roadmap was reorganised on December 5 without any code change. Podcasts come first because their highlights can be grounded in a timed transcript, which avoids the provider timestamp faults that still block visual payoffs. The podcast blockers are recommendation diversity, transcript-grounded highlights and stories, active-speaker framing, measured caption accuracy in English, Malayalam and mixed speech, dialogue boundaries and audio joins, long sources within quota, and an end-to-end validation with an independent reviewer. The vlog blockers are the open temporal-evidence and storytelling tasks. Gaming, education, food and deployment work is classified M3. The release gates are proposed targets with no baseline yet, and the held-out Malayalam vlog stays untouched until the end. [Release plan](MVP_RELEASE_PLAN.md)

## Intelligent caption placement

A caption position of `auto` lets Clipr choose where captions go from local measurements of the laid-out picture: detail, movement, faces when the optional YuNet model is configured, and the known backdrop of fitted layouts. It measures pixels and recognises nothing. One position is chosen per clip, single cues move only off a clearly obstructed spot, and any doubt or failure falls back to the template position. Named positions, wording, timing and saved projects are unchanged, and the editor preview asks the server for the same placement the export computes. On the education fixture Bold went from 9 of 9 cues on the diagram to 0 in full frame and blurred fit, and the other templates stayed at 0. Faces, the travel arch, burnt-in food subtitles and gaming titles were cleared in fitted layouts. It is not met where the picture fills the canvas: education and travel in a centre crop keep every cue on the region, and on the gaming centre crop Bold got worse because burnt-in titles are not recognised. No position changed between cues in 72 exports. Overhead was 0.5–3.4 s per export. No provider request was made. [Design, results and limits](INTELLIGENT_CAPTION_PLACEMENT.md)

## Timestamp-format experiment and Studio restart

EVD-017 ran with two approved requests. On travel the provider wrote the reveal as 143.6 beside the clock string 1:43, and the clock reading of 103–115 s lies on the rock arch. That confirms that a numeric time can be clock digits. On food every number agrees with its clock string, yet the completion is placed at 3:50–4:05 on a source of 2:58, so food has a different, unexplained fault (EVD-024). Disputed rows were rejected and nothing was repaired, so no cut reached a late event and BUG-002 stays open. The experiment used 13,879 input tokens and 293.866 YouTube seconds. The live Studio was restarted with approval and now serves a build that includes the six editor fixes. All 6 projects, 7 clips and 22 jobs were intact. [Result](TEMPORAL_LOCALISATION.md#second-attempt--result)

## Evidence coverage map

`engine/evidence_coverage.py` joins the shot index of a source with one saved analysis report. Each shot gets the observations that overlap it, their modality, timing and origin, whether a candidate or the selected cut includes it, and one of five classes from no reported evidence to independently corroborated. Coverage means something was reported, not that it is true, and candidate inclusion never counts as evidence. Rejected and out-of-source claims are kept exactly as written. The map then ranks uncovered intervals as verification targets within a budget, taking turns from the closing, middle and opening thirds. On nine saved reports no shot is covered by credible timed evidence. The provider's candidates overlap the arch, the plating and the finished dish by 0.0 s, and at the default budget of six windows every event start is inside a target. At smaller budgets the arch and the dish drop out. It made zero provider requests and nothing in analysis, planning or rendering uses it. [Evidence coverage](EVIDENCE_COVERAGE.md)

## Local shot index

`engine/shot_index.py` measures where the picture changes with one FFmpeg pass and saves the result in its own cache, keyed by the file's hash, its revision tag and the detection settings. Times are exact to the frame for hard cuts. On the travel, food, gaming and education fixtures it found 67 of 72 known boundaries, and 14 of its 81 reported boundaries are false. All 27 high-grade cuts are true and each of the three reference events starts at one. Dissolves are found through a half-second comparison: 12 of 15 scene changes in the gaming trailer, which has no hard cut. An hour of 480p video took 66 s and 72 MiB. A boundary is not an event, and analysis, planning and rendering do not use the index yet. [Shot index](SHOT_INDEX.md)

## Temporal localisation and evidence accuracy

An offline audit of every saved provider response found that the three travel rows beyond the end of the source all land on the rock arch when their digits are read as a clock time, 144 as 1:44. The arch starts at 102.50–102.75 s. An accepted food candidate at 103–136 s shows the same pattern and was exported with footage that does not match its description (BUG-002). Duration mismatch, offsets, scaling, segment offsets, local parsing and unit confusion are ruled out. The explanation is unconfirmed until a request compares both forms in the same row (EVD-017). The approved travel request failed at the provider with HTTP 503 on December 4 and returned nothing. The food request was not sent. Of two accepted timed observations, one is corroborated and one partly, and neither has both boundaries within 4 s. No correction was added to the engine. [Investigation](TEMPORAL_LOCALISATION.md)

## Observation contract and timestamp reliability

V2 adds required row fields, field-level diagnostics and redacted offline replay. The single approved Travel request retained two of three observations and diagnosed both endpoints of the out-of-range reveal. Source review found timing limitations in the accepted rows, and the selected 0–60 s clip misses the late arch. Offline replay and the exact cache repeat used zero additional requests. Temporal extraction remains opt-in, and full remains the default. Further experiments await review. [Travel results](OBSERVATION_TRAVEL_RESULT.md) · [Contract](OBSERVATION_CONTRACT.md)

## Temporal evidence extraction

An opt-in visual response contract keeps source-valid observations independently of candidate cuts. The approved four-request comparison produced eight independent rows, all rejected locally. Neither arm included the reviewed food or travel payoff. The temporal contract stays opt-in, full stays default and independent editorial ratings remain pending. Further implementation and sampling experiments await review of the results. [Live results](TEMPORAL_LIVE_RESULTS.md) · [Pipeline audit](TEMPORAL_EVIDENCE.md)

## Source routing and analysis reuse

Studio now snapshots verified YouTube metadata by video ID. Cosmetic project titles do not affect the route or request cache. Evidence and saved-evidence plans have separate compatibility records, and project edits remain independent. Older rows without a request fingerprint remain available for inspection and explicit evidence reuse. Full remains the default. Human editorial ratings are still pending. [Routing and compatibility details](ANALYSIS_CACHE.md) · [Editorial evaluation](EDITORIAL_EVALUATION.md)

## Editor regression suite

`python tests/run_browser_regression.py` runs 130 browser tests in seven suites against an isolated local Studio on generated footage: timeline editing, undo and redo, shortcuts, captions and preview, workspace and accessibility, export integrity and an end-to-end smoke pass. It makes no provider request and does not touch the running Studio. Two consecutive full runs passed on Windows with Chrome. Writing it exposed six editor defects, now fixed. [Coverage and limits](STUDIO.md#browser-regression-suite) · [Checkpoint](WORK_LOG.md)

## Professional Studio interface

Studio has a dark Geist interface, real project thumbnails and status, simplified setup, processing history, clip review, a three-panel editor and a mapped timeline. Caption editing preserves source timing unless changed explicitly, and export playback identifies the current media revision. Browser verification used the live projects for read-only checks and copied education and travel fixtures for changes. The production worker continues to handle its existing queue. [Frontend audit and verification](STUDIO_UI_SPRINT.md)

## Live evidence coverage

The controlled original and revised travel requests match on model, input video, sampling settings, schema and editorial objective. Both were deferred by the existing quota guard before reaching Gemini. New diagnostic fields separate returned observations, validated cuts, planning inputs and the chosen timeline. Actual provider frame coverage remains unknown. Gaming and food still await quota admission. Autonomous discovery of the travel payoff and the remaining live schema pairs remain unverified. [Benchmarks](BENCHMARKS.md) · [Run procedure](YOUTUBE_ANALYSIS.md)

## Editorial intelligence validation

Saved travel evidence contained only the hike, with no usable timed observation of the 104–114 s rock-arch reveal. Both schema variants received the same earlier evidence and missed the payoff. The corrected 42-second story depends on a human-reviewed interval, so autonomous editorial completeness remains unproven. Saved-evidence planning now retains supported story cuts and roles with unverified provenance. The revised visual instruction still needs a live benchmark.

Education retains all nine timed cues and the published English wording. The offline narration check recovered the restored sentence and flagged minor wording differences for listening review. Sampled captions sit below the diagrams. The measured 33 ms video start offset is fixed, with no detected accumulation. Gaming and food remain in the shared quota queue, with independent review and live schema comparisons pending. [Benchmark record](BENCHMARKS.md) · [Development handoff](WORK_LOG.md)

## Editorial completeness and caption fidelity

The travel edit now reaches the reviewed scenic payoff. The education revision restores reference dialogue and keeps its cue timing, with a caption layout below the diagram. Both revisions were exported locally with zero Gemini calls. Studio flags unsupported payoff claims and caption differences while preserving user edits. The education render's one-frame container offset remains open. The gaming and food live jobs and independent editorial assessments remain pending. [Editorial checks](EDITORIAL_QUALITY.md) · [Benchmarks](BENCHMARKS.md)

## Real-world validation

Travel and education completed live Studio analysis and export, with zero Gemini calls for corrections and re-export. Decoded review found a missing scenic payoff in the travel highlight and an incomplete caption correction in the education revision. Gaming and food then completed live Studio analysis and export after the quota reset. Their first exports were padded with black, so automatic plans now use blurred fit, confirmed by rerun exports. Schema pairs exist for all four sources; compact saved 51-64% of planning tokens and chose a different food cut. No automatic food cut reaches the finished dish. Independent ratings remain blank. [Benchmarks](BENCHMARKS.md) · [Gemini reliability](GEMINI_RELIABILITY.md)

## Stabilisation

The live Gemini full and compact schemas both returned valid Manhattan stories from saved evidence. The compact result passed Studio playback, export and reordered re-export without additional requests. The local fallback is separate and labelled. The Windows regression suite and production build passed. Remaining acceptance work includes independent editorial ratings, broader representative exports and macOS, Ubuntu and Oracle profiling. Oracle templates are prepared for isolated validation after host inspection and approval. [Benchmarks](BENCHMARKS.md) · [Gemini reliability](GEMINI_RELIABILITY.md) · [Oracle readiness](ORACLE_READINESS.md)

## Phase 4 · general-purpose multimodal editing

The Editing Director adds editable plans for Auto, Continuous highlight and Story with flexible category and pacing guidance. The local Chrome workflow now plays a multi-cut sequence and its exported MP4. Studio approval, rendering and reordered re-export also passed with a mocked Director response. Live AI generation remains unverified after a shared YouTube duration deferral and a saved-evidence HTTP 503. [Verification record](BENCHMARKS.md)

Version 3 story timelines add ordered cuts and per-segment layout, captions, playback speed and audio normalisation. Studio supports migrating a highlight, trimming and reordering cuts, editing captions, previewing the source sequence and exporting approved revisions. Both two-cut orders passed decoded media checks using local footage, with zero additional Gemini or transcription calls. The editing foundation is available. Live multimodal validation is pending after the duration deferral and transcript HTTP 503s. [Timeline workflow](STORY_TIMELINE.md) · [Verification and benchmarks](BENCHMARKS.md)

Clipr now uses available title and caption hints for category-aware routing. Studio offers category and mode overrides in advanced analysis settings. Versioned Gemini responses can carry speech, picture and sound evidence, adaptive AI scores and editable layout recommendations. Full-frame export preserves the original composition inside the vertical canvas and passed a Windows FFmpeg check on an authorised educational clip. All 25 Windows tests and the Studio production build passed. Provider behaviour for the new prompt and independent editorial quality remain unverified. [Resume from the handoff](WORK_LOG.md) · [Phase 4 delivery plan](PHASE_4_PLAN.md)

## Phase 3 · professional editing and Studio

The initial Studio connects a Next.js dashboard and editor to FastAPI, a SQLite job queue and the existing engine. It supports project creation, source attachment, analysis import and execution, candidate decisions, timeline edits, export jobs, cancellation, retry and playback. The engine supports four caption templates, pose-independent split controls, and automatic layout with confidence fallbacks.

The authorised Blender open-movie sample was exported through the Studio API and worker, played in Chrome, corrected in the caption editor, and re-rendered. A separate Studio analysis job reused the selection cache and published three candidates without calling Gemini. Quota-deferred Studio jobs persist with a retry time and release the worker for other work. Real speech-recognition and alignment accuracy, independent editorial ratings, automatic multi-person accuracy, and macOS/Ubuntu benchmarks remain pending. See [Studio setup](STUDIO.md) and [Phase 3 benchmarks](BENCHMARKS.md).

## Phase 2 · editorial quality and vertical export

Hybrid analysis, per-stage and project usage, bounded retries, topic deduplication, an independent editorial rubric, and optional YuNet framing are implemented. Approved timelines can select centre crop, fit with blur or single-face tracking and request audio normalisation. The fixture manifest covers educational talks, interviews, a Kerala podcast, Malayalam, mixed language and visually driven sources with documented reuse provenance. Eighteen automated tests passed.

Remaining work includes independent ratings and source-timestamp annotations, reliable multi-window verification, permitted caption tracks for paired transcript comparisons on the expanded dataset, and macOS/Ubuntu resource tests. See [benchmarks](BENCHMARKS.md) and the [review and export workflow](EDITORIAL_QUALITY.md).

## YouTube-native work

The standalone YouTube command provides transcript-first, native agentic and low-resolution analysis, plus static and segment comparisons. It returns editorial metadata and per-request token, latency and duration reservation data. The embedded review sheet supports trim adjustment and exports approved clips. Fifteen automated tests passed.

The 12-minute open-movie trial produced three transcript-first candidates, three low-resolution candidates and one bounded-segment candidate that passed numerical validation. Repeating the bounded request used the cache. Both advanced agentic models returned HTTP 503. Later benchmarks include a completed 31-minute low-resolution analysis and a 59-minute comparison affected by provider and local quota limits. Independent editorial, timing and transcript assessments remain pending. [YouTube analysis](YOUTUBE_ANALYSIS.md) · [Benchmarks](BENCHMARKS.md)

## Working now

- The local CLI probes MP4/MOV media and exports validated timelines as vertical H.264/AAC MP4. It supports SRT/VTT caption reuse, source-to-clip timestamps and manual correction.
- The official SDK authenticated and listed 28 model IDs. The router selects from ordered models that have passed the relevant probe. SQLite stores model evidence, per-model and shared quota reservations, token usage, cached selections and deferred jobs. The CLI resumes due jobs. Analysis and rendering each have one slot.
- Flash Lite selected two clip intervals from a synthetic transcript and rendered both. It reused captions for both clips, ran zero local transcription and used 87 input plus 92 output tokens in one request. Project defaults are 60 minutes maximum source duration and five requested clips.
- The production Files API path also selected and rendered one synthetic clip with Flash Lite. It used 165 input plus 56 output tokens in one request. The output probe confirmed 1080 × 1920 H.264 video with AAC audio.
- Repeating the transcript project hit the selection cache and rendered both clips with zero Gemini tokens.

## Live capability results

| Discovered SDK model | Probe | Outcome | Total tokens |
| --- | --- | --- | ---: |
| `models/gemini-3.1-flash-lite` | Schema-constrained transcript JSON | Passed after initial HTTP 503 | 83 |
| `models/gemini-3.1-flash-lite` | Inline video with structured output | Passed on synthetic blue video | 309 |
| `models/gemini-3.1-flash-lite` | Inline audio | Recognised “silver maple” and returned two estimated word intervals | 113 |
| `models/gemini-3.1-flash-lite` | Google's documented public YouTube example | Returned a visual description | 13,608 |
| `models/gemini-4-hydrogen` and `models/gemini-3.8-flash` | Structured video and agentic video | HTTP 503. Structured-video retries and Hydrogen's Files API agentic retry also returned 503. | Unreported |
| `models/gemma-4-26b-a4b-it` and `models/gemma-4-31b-it` | Text extraction | HTTP 503, including a 26B retry | Unreported |
| `models/gemini-2.5-flash-lite` | Structured JSON | SDK listing succeeded, generation returned HTTP 404 | Unreported |

Gemini 3 Flash, Gemini Decision 1 and Gemini 3.5 Transcribe Live had no matching entries in this SDK listing. Whisper remains the local transcription fallback. The audio probe has no independent timing reference.

## Pending work

Pending work is tracked in [the roadmap](ROADMAP.md#prioritised-backlog). The four items this section used to list are now EDT-001 and RFM-001, EVL-001 and EVL-004, CAP-004 with CAP-006 and PLT-001, and PRV-003 with INF-001 to INF-003.

[Architecture](ARCHITECTURE.md) · [Quota policy, privacy and SDK commands](COST_ANALYSIS.md) · [Implementation plan](IMPLEMENTATION_PLAN.md)
