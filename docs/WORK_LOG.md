# Clipr development handoff

## Resume here

- **Latest (December 23, Windows, third entry of the day):** offline development wave, see the entry below. Open after it: only work that needs the owner's ratings, the Mac, a provider or footage that is not on the Windows computer. Owner decisions wanted: the sandbox retention rule (INF-016) and the next step for music analysis (AUD-006).
- **Latest (December 23, Windows):** five pending defects fixed and the backend suite passes on Windows; see the entry below. Next: the owner's acceptance test of Publishing Package V1, then PUB-007; on the Mac, a check of INF-021, INF-022 and UIX-056 in a real release.
- **Tasks and priorities:** [ROADMAP.md](ROADMAP.md) holds every open task with its status and acceptance criteria. Start there, then read the entries below for history.
- **Next checkpoint (Adaptive Visual and Music Intelligence):** Phase 0 is done and waits for the owner's choice of implementation sequence at the end of [MUSIC_BENCHMARK_PHASE0.md](MUSIC_BENCHMARK_PHASE0.md). Recommended first steps: EVD-037 and AUD-006. No production code before approval. Listening checks, the holdout and Windows runs are all still pending.
- **Earlier next checkpoint (Publishing Package V1):** the Studio runs `1adb952`. During the owner's acceptance test, run PUB-007: one live generation on a Malayalam interview clip and one on a documentary clip, and read the output.
- **Earlier next checkpoint (December 15, later):** restart the Studio on 8010/3011 with the owner's approval so RFM-016, RFM-017 and the second design pass are live, then export one of the owner's clips with Automatic crop and one with Follow one face.
- **Earlier on December 15:** in the Studio restarted onto `64db65b`, run one long authorised 1080p download with a pause and a resume (SRC-006). Then the owner's review of the previews (UIX-058).
- **Earlier checkpoint:** Development frozen (December 11, session concluded). The isolated dev Studio (3020, release `rc3-65957fbfd6c4`) is in owner production testing. Stable release blockers before any rollout: INF-021, INF-022, TST-012. Start and stop with `~/Clipr/bin/clipr`. Do not update the checkout at `~/Projects/clipr` while the live Studio runs from it. Before that: editorial intelligence programme done (December 11): owner decisions on EVL-022 and a fresh vlog next (EVL-026). Earlier: Sprint 32 closed (December 11; DSC-010: live Discover deferred, sample mode kept); owner visual acceptance of v0.1.1 candidate `3e543f7` next. Before that: Autonomous programme (December 11): Sprint 26 UI and fixes committed, not live; owner visual review of the dev Studio (http://127.0.0.1:3020), then an approved rollout. [Report](AUTONOMOUS_DEVELOPMENT_2026-12-11.md). Before that: release `v0.1.0-mvp` (December 11) on the live build `dc15cbc`. Open: owner decisions and an export on the 5 EVL-022 clips, then English rule decisions. [Release report](RELEASE_v0.1.0-mvp.md) · [MVP guide](MVP_GUIDE.md)
- **Earlier milestone:** The approved V2 Travel verification is complete. Two of three observations passed structural validation, and the late arch is outside the selected clip. Review the findings before any further experiments. Independent editorial ratings remain pending. [Travel results](OBSERVATION_TRAVEL_RESULT.md) · [Historical comparison](TEMPORAL_LIVE_RESULTS.md)
- **Product direction:** General-purpose YouTube-to-Shorts/Reels editing. Speech is one useful signal. Silent visual moments, screen content, demonstrations and sound-driven events deserve their own evidence.
- **Code baseline:** `0b0e707` provides the V2 observation contract used in the Travel verification. The editorial evaluation reuses the existing exported files and saved analysis.
- **Last verification:** The live Travel request, offline replay and cache-only repeat passed on December 4, 2026. All 68 Windows backend tests passed again. The preceding code checkpoint passed 129 isolated browser checks, TypeScript and the isolated Next.js production build. [How to run the browser suite](STUDIO.md#browser-regression-suite)
- **Local setup:** [STUDIO.md](STUDIO.md) lists the API, worker and frontend commands. Local uploads, model files, secrets, databases and exports are ignored by Git. Establish the required environment separately on a new machine. Existing verified outputs and quota observations are described in [BENCHMARKS.md](BENCHMARKS.md).
- **Known constraints:** Independent editorial ratings, multilingual ASR and alignment accuracy, and cross-platform performance remain pending. Agentic and batched visual paths remain experimental. Keep the free-tier and local CPU defaults.


## December 23, 2026 · Offline development wave (Windows, owner request)

**Tasks:** UIX-002, UIX-003, UIX-004, UIX-005, UIX-008, EVD-019, EVD-033, EVD-034, PRV-011, LFA-011, LFA-012, INF-016, INF-024, AUD-006, TST-014, RFM-022. New: PUB-009 (fixed), PUB-010, TST-015.

**Request:** "finish what is left for development". Most open tasks need the owner's ratings, the Mac, a provider or footage that is not here; the wave took what could be built and verified on this computer. Five agents worked on separate files; the combined tree was reviewed and verified afterwards.

**Changes:**
- Editor (`apps/web/app`): `aria-valuemax` on the end handle; arrow keys ignored on a focused button, link or summary; the draft is clean again when undo returns to the opening state; a volume slider on the player bar; `#project=<id>&tab=…` in the address, followed on load and on Back and Forward. New browser suite `a11y` (12 checks).
- `studio/publishing.py`: the status reads the job before the package (PUB-009).
- `studio/worker.py`: Windows-only notes of stage processes and `recorded_orphans`; writing a note is best effort and cannot fail a job.
- `studio/system_status.py`: `sandboxes` storage category. `tests/run_browser_regression.py`: `prune_sandboxes`, called only when `CLIPR_REGRESSION_KEEP` is set.
- `engine/music.py` (new, called by nothing), `engine/audio_events.py` (streamed), `engine/observation_contract.py` (`clockDigits` diagnostic), `engine/routing.py` and `engine/provider_health.py` (catalogue age), `engine/stages.py` (`prune`, dry run by default), `engine/__main__.py` and `engine/caption_placement.py` (owned folders), `engine/visual_events.py` and `tests/visual_benchmark.py` (resume), `engine/reframe.py` (a cut exactly two samples away).

**The publishing defect (PUB-009):** in one full browser run the check "no publishing action re-exported or changed the clip" timed out: the server had the text, the page showed none. The kept sandbox's access log shows the page read the status once after starting the job and never again; that happens only when the reply says the job is not active. The status read the package, ran ffprobe on the export, then read the job, in separate snapshots; the worker committed text and "completed" in between. The reply bodies are not logged, so the torn reply is inferred; it is the only one that fits the log and the screenshot. The defect dates from `c3d4889`. A unit test now finishes the job between the two reads; it failed before the fix and passes after.

**Verification:** Backend on Windows with the project's `.venv`: 968 tests, 0 failures, 0 errors, 13 skipped on the final tree (967 before the PUB-009 test was added; one run in between gave 25 errors, all from that new test leaving the worker's connection on another thread, corrected in the test). TypeScript clean. Browser suite on the isolated sandbox (8011/3012), 21 suites and 247 checks, three full runs: 246 of 247 (the failure that led to PUB-009), then 247 of 247, then 247 of 247 with the fix; `publishing` alone 16 of 16 three more times. Sandbox provider usage none. The one failed check is described above. Provider usage: none. No Gemini or YouTube request, no download, no model, no dependency. The Studio was not started; `storage/studio` was not touched; no sandbox folder was removed (22 before the wave; the runs of the wave added their own).

**Not verified:** anything on macOS or Linux; the music analysis on real music or the benchmark film; audio events with the real model; a real render killed mid-export on Windows; the vision benchmark with a real model; the volume control and deep links by a person.

**Known limits recorded in the rows:** music analysis answers double or half tempo on synthetic drum patterns and does not follow drift; only the latest review key is kept (UIX-060, earlier today); stage pruning is by age only.

**Decisions wanted from the owner:** the sandbox retention rule (INF-016); the next step for AUD-006.

## December 23, 2026 · Windows maintenance, second batch: environment-owned caches and the launcher's Python minimum (Windows, owner request)

**Tasks:** INF-021, PLT-013.

**Changes:**
- `engine/runtime.py`: `state_storage()`, `caption_cache()`, `semantic_cache()` and the list `MUTABLE_DEFAULTS`. With `CLIPR_STATE_DIR` set the two caches are under it; without it they are where they were (the caption cache stays relative to the working folder, which the worker sets to the code folder).
- `engine/project.py`, `engine/transcript.py`, `engine/semantic_check.py`: the defaults come from those functions; an explicit `--cache` or argument still wins.
- `studio/__main__.py`: `MINIMUM_PYTHON = (3,12)`; `README.md` says 3.12.
- Tests: `tests/test_environment_caches.py` (9), one launcher test in `tests/test_validation.py`.

**Verification:** Backend on Windows with the project's `.venv`: 900 tests, 0 failures, 0 errors, 13 skipped, run twice. Browser suite on the isolated sandbox (8011/3012) on the final tree: 20 of 20 suites, 235 checks, 0 failed; sandbox provider usage none. The `.env` on this computer does not set `CLIPR_STATE_DIR`, so its caches do not move. Provider usage: none. The Studio was not started.

**Not verified:** a named environment on a real release on the Mac (the release folder staying unchanged is the first half of INF-021's criterion). In an environment the caption cache starts empty in its new place; the file inside release `rc2-5c4ea9c30e50` was recorded as holding no rows.

**Left as found:** `engine/project.py --output` default, `studio/expiry.py` and `studio/feedback_summary.py` relative defaults, `CLIPR_OLLAMA_BIN` not set by the launcher (all noted in INF-021's row).

**Note for a restart:** engine files changed, so the code hash changed; a running worker would refuse jobs until restarted. No Studio is running on this computer.

## December 23, 2026 · Windows maintenance: pending defects and the Windows test suite (Windows, owner request)

**Tasks:** UIX-062, UIX-060, TST-010, INF-023, INF-022, UIX-056, TST-012, TST-013, BUG-004. New: INF-024, BUG-004, PLT-014.

**Request:** work through pending items until 10:00, with approval given and several agents allowed. Three agents worked on separate files; the combined tree was reviewed and verified afterwards.

**Changes:**
- `apps/web/app/highlight-editor.tsx`: the preview passes the framing to the crop calculation for a Manual crop, not only when keyframes exist (UIX-062).
- `apps/web/app/studio.tsx`: the latest A or R pressed while a decision is saving is kept and applied once when the save ends; it is dropped on leaving the project or tab, on moving the preview, after 10 s or when the save fails (UIX-060). Only the latest key is kept.
- `tests/run_browser_regression.py`: `manualcrop` registered; a suite's process tree is stopped after 900 s (`--timeout`, `CLIPR_BROWSER_SUITE_TIMEOUT`), was 600 s with only the node process stopped (TST-010).
- `studio/backup.py`: read connections closed, so the snapshot's `.part` file can be renamed on Windows; each `.part` file removed separately on failure (INF-023). Registry lines record environment, release, revision and code hash (INF-022).
- `studio/system_status.py`: the model total covers the folders the Studio uses, each once (UIX-056).
- `studio/worker.py`: `close_reader()` added for tests; no product code calls it.
- Tests: `tests/studio_support.py` (a temporary Studio folder that closes the worker's connection first); Node output read as UTF-8; the caption parity script sent on stdin; 7 POSIX-only tests skipped on Windows with reasons; `test_validation` brings its own Gemini setup (TST-012).

**Verification:**
- Backend on Windows with the project's `.venv`: 890 tests, 0 failures, 0 errors, 13 skipped (889 before the BUG-004 test was added, run twice) (before, on `6eb8296`: 877 tests, 2 failures, 61 errors, 6 skipped).
- TypeScript clean (`npx tsc --noEmit`).
- Browser suite on the isolated sandbox (8011/3012): 20 of 20 suites, 235 checks, 0 failed, run twice in full (the second time on the final tree); `polish` and `manualcrop` twice more, 8 of 8 and 6 of 6 each time. Sandbox provider usage none.
- The snapshot command against a temporary Studio folder: integrity ok, 16 table hashes match, 0 `.part` files; from a simulated release folder the registry line carries the release and revision.
- TST-012: It passed alone in a copy of the tracked files with no `.env` and no `storage/ai`, and with the real setup hidden by the environment (the original test body failed there with 409).
- Provider usage: none. No Gemini or YouTube request, no download, no model, no dependency. The Studio was not started and `storage/studio` was not touched.

**Not verified:** anything on macOS or Linux (the POSIX branch of the timeout, the stdin delivery of the parity script, a real release folder); the timeout inside a real hung run; UIX-060 with auto-advance on.

**Found:** the stage-process orphan check never matches on Windows (INF-024); the Gemini status raised when the `google` package is absent (BUG-004, fixed in `studio/__main__.py` with a test); named environments cannot work on Windows as written (PLT-014).

**Next:** the owner's acceptance test of Publishing Package V1, then PUB-007.

## December 18, 2026 · Adaptive Visual and Music Intelligence, Phase 0: benchmark and reference validation (Mac, owner approved)

**Tasks:** EVL-027 and TST-014 (in progress); EVD-037, RFM-018, UIX-062, PLT-011 (updated, pending); RFM-021, RFM-022, PLT-013 (added, pending).

**Approvals:** the owner approved Phase 0 and ruled out production code changes and any Studio restart. None was made. No provider request, no Oracle change.

- **Reference set by hand:** every frame from 1396 to 2205 viewed as tiles; 20 cuts confirmed, frame 1398 found to be a flash frame and two fast zooms found not to be cuts. Lyric timing from 240 px strips of every frame of each phrase. Lead named and marked per shot on gridded frames.
- **Tempo by a second method:** autocorrelation in three bands peaks at 1.680 s in each (142.86 bpm). A first attempt from kick intervals read 133.3 bpm, fitted badly and is recorded as rejected.
- **Structure:** level per bar shows a 22-bar loud section from 46.63 s to 83.6 s; the 16-bar range is not marked off by loudness.
- **Clipr's layouts, unchanged code** (`tests/music_benchmark.py bench`, `/usr/bin/time -l`, M4 MacBook Air): Automatic 6.5 s plan and 13.6 s render, 336 MB, resolved to the blurred whole picture; Follow one face 3.3 s and 15.1 s, 362 MB; Manual crop 15.4 s, 351 MB; Blurred background 14.7 s, 338 MB. Private `CLIPR_STATE_DIR` under `storage/validation/music/state`.
- **Shot index:** 16 of 20, with per-cut scores (EVD-037).
- **Prototypes** (`tests/crop_width_prototypes.py`): per-frame scale 13.2 s libx264 and 6.2 s VideoToolbox, 586 MB, 37.3 dB; zoom-and-pan 14.8 s and 8.4 s, 34.3 dB; joined segments 14.6 s and 5.9 s, 1,049 MB, no eased moves; crop-width commands no effect. The frame-counter error (changes one frame early) was found by per-frame PSNR and removed by using timestamps.
- **Manual crop preview** reproduced in the browser sandbox on 8011/3012 with `tests/browser/manualcrop.mjs`; the sandbox was stopped afterwards and the live and dev Studios were not contacted.
- **Windows:** requirement files, launcher and the package index read; nothing run on Windows.
- **Regression guard:** `tests/test_framing_regression.py` with `examples/framing-regression-baseline.json`, recorded on `aca4be3`.
- **Tests:** `python -m unittest discover -s tests` in the worktree, twice: 877 tests, 876 pass, 2 skipped, 1 error, `test_analysis_failure_is_readable_in_project_status` (TST-012, fails in any clean copy). TypeScript and the registered browser suites not run: no frontend or engine file changed.
- **Provider usage:** none before or after; the live ledger was not touched. Media: the source and the two reference exports were cloned into the worktree's `storage/validation/music` (ignored by Git); the source hash is unchanged.
- **Not done:** any listening check; the holdout; anything on Windows; cuts outside the range; baselines on rights-cleared podcast and lifestyle footage.
- **Next:** the owner's choice of sequence. Recommended: EVD-037 and AUD-006 in parallel.

## December 18, 2026 · Adaptive Visual and Music Intelligence: audit and benchmark plan (Mac, owner initiative)

**Tasks:** EVL-027, AUD-006, AUD-007, EDT-046, RFM-018, RFM-019, RFM-020, EVD-037, PLT-011, PLT-012, UIX-061, UIX-062, TST-014 (all added, pending; M3 except UIX-062 in M1).

**Approvals:** the owner asked for the audit and plan and for implementation to wait. No restart, no provider request and no Oracle change was involved.

- **Read-only audit** of `main` at `aca4be3` against the nine capabilities of the external experiment, in a worktree (`music-audit`). Three code sweeps; the claims used in the document were checked against the code.
- **Experiment measured** with `/usr/bin/time -l` on the M4 MacBook Air (16 GB, FFmpeg 9.1): analysis 32.9 s and 405 MB with nothing cached, 23.3 s with the proxy cached; original render 4.1 s; refined render 12.1 s and 507 MB. A second analysis run gave identical tempo, phase, cut frames and positions.
- **Clipr shot index on the source:** `python -m engine.shot_index` with `CLIPR_STATE_DIR` pointed at a scratch folder and bytecode writing off, so neither the live storage nor the checkout changed. 25.8 s, 105 MB, 52 boundaries; 17 of the 21 chorus cuts, exact to the frame, none false (EVD-037). The reference cut list is not yet hand-verified.
- **Reference material:** the experiment's scripts, notes, `analysis.json` and `refined-geometry.json` copied to `experiments/music_short_2026-12-18`. The source video, exports and title badge stay outside Git.
- **Also recorded, on the Mac since the last entry (December 16, owner instruction "pull the latest code and restart"):** the Mac checkout was fast-forwarded from `8312b56` to `aca4be3` and the live Studio (8010/3011) started from it after a verified snapshot (`storage/studio/backups/pre-restart-20261216-aca4be3`); the dev Studio moved to release `rc4-aca4be3ec329` after a verified snapshot that still matched after the stop. A YouTube title lookup then failed with error 500 on both Studios: the network advertised IPv6 that carried no traffic, Python tried it first and answered after about 32 s. Not a code defect of the update; not fixed in Clipr.
- **Verification:** documents and reference files only, so no test suite was run. Provider usage: none before or after; the ledger was not touched.
- **Not done:** anything on Windows; Clipr's own framing on the source; a listening check of the loop; the hand verification of the reference set.
- **Next:** the owner's five decisions at the end of [ADAPTIVE_VISUAL_MUSIC_AUDIT.md](ADAPTIVE_VISUAL_MUSIC_AUDIT.md); then Phase 0 (EVL-027).

## December 15, 2026 · Resumable downloads, redownload, larger previews, design pass (Windows computer, owner request)

Tasks: SRC-006, SRC-007, SRC-008, UIX-058, UIX-059; found: TST-013, INF-023.

**Before the work.** `main` fast-forwarded from `2ffa39b` to `69934f9` (139 commits). With the owner's instruction the Studio on 8010/3011 was restarted onto it: queue idle, database copied by hand because `studio.backup snapshot` crashed (INF-023), five tables compared equal after the stop, web interface rebuilt, `/api/runtime` answering. That Studio has not been restarted since and does not have this entry's changes.

**Diagnosis.** The owner reported 1080p downloads breaking part-way, with no way to continue. In `engine/download.py` and `studio/worker.py`: `CLIPR_YOUTUBE_MAX_BYTES` defaulted to 512 MiB; staging was capped at the smaller of twice that and `CLIPR_LOCAL_MAX_TEMP_BYTES` (1 GiB) while it holds the video part, the audio part and the merged file; the staging folder was a temporary folder removed on every exit; `continuedl=False`, two retries; every message said "retry starts a fresh transfer". No source-download job exists in this computer's database, so which limit the owner hit is inferred, not observed.

**Built.**
- Engine: `--staging` keeps a partial transfer and continues it for the same video and resolution; up to four tries of the transfer in one run; a known size over the limit is refused before the first byte; the default limit is 2 GiB and the default timeout three hours; `--failure` records Clipr's own reason; AAC is asked for by name (SRC-008).
- Worker and API: staging in `storage/studio/downloads/<project>`, removed with the project; a cancelled download reports what is kept; `partialDownload`, `fresh`, `replace`, `DELETE …/download`; a replacing download swaps the source only when it is still the one it set out to replace.
- Interface: download card (Pause, Resume, Start over, Discard, Download again); `player-bar.tsx` with a scrubber, sound and a large view on both previews; a taller preview panel; larger clip pictures; platform-neutral wording; Source assets tidied.

**Verification.** Backend on this Windows computer: 752 tests, 6 new, all 6 pass; 63 fail and all 63 also fail on the unchanged checkout of `69934f9` (746 tests, 64 failing there; none is new, TST-013). TypeScript clean. Browser suite on the isolated sandbox (8011/3012): the full run gave 209 of 213 checks; two download checks and one decisions check were written for the old controls and wording and were updated, and one polish check (rejection reasons after a key press) timed out once and passed unchanged on the rerun. The three suites rerun: download 3 of 3, polish 8 of 8, decisions 14 of 14. Sandbox provider usage none.
- New tests, `tests/test_download.py`: a broken connection continues in the same run and keeps bytes for the next; nothing kept or retried without staging; size refusal with both sizes; a file that fails validation is not kept; pause, resume, discard and start over through the API and worker; redownload replaces only when validated.
- Live, engine command, authorised NIH video `1CGzk-nV06g`, 1080p: rate-limited run killed with 3,369,373 of 11,444,081 bytes on disk; the next run logged `Resuming download at byte 3369373`, finished in 6.7 s, 1920 × 1080 H.264, 80.8 s. Its audio was `eac3`; after SRC-008 the same video downloads with `aac`.
- Screens: before and after at 1440 × 900, dark, in a sandbox copy of the Studio data on ports 8013/3013 (stopped afterwards). The live Studio was only read for the before screenshots.
- Windows baseline, unchanged `69934f9` in a separate worktree: 746 tests, 2 failures and 62 errors. With this work: 752 tests, 2 failures and 61 errors, the same tests (one baseline error, `test_analysis_failure_is_readable_in_project_status`, did not recur: TST-012).

**Provider usage.** No Gemini request before, during or after; the router ledger was not opened. YouTube was reached only by the engine download command above.

**Environment change.** `yt-dlp[default]==2026.12.6` from `requirements-download.txt` installed into `.venv`; it was missing, so no download could have run on this computer.

**Restart after the work (owner approved).** Restarted with the owner's approval on December 15 at 16:12 onto `64db65b`: queue idle, database copied by hand first (INF-023), five tables equal after the start, `/api/runtime` unchanged, the project answer carries `partialDownload`. Backup: `storage/studio/backups/pre-restart-20261215b/`. No job ran in it.

**Not done.** No long 1080p run in Studio. No live redownload. Nothing on the Mac. The rest of the design audit is listed under UIX-059.


## December 15, 2026 · Publishing Package V1 (Windows computer, owner sprint, branch `publishing-package-v1`)

Tasks: PUB-001 to PUB-006; recorded: PUB-007, PUB-008.

**Audit.** The export left a clip as `clip-01.mp4` in a job folder, served without a file name, which is why browsers saved `media.mp4`. No SRT writer, no thumbnail code beyond posters, no settings for a channel, and every Gemini call ran in the worker. The source channel name is not stored anywhere. Pillow is not installed; FFmpeg here has libass and HarfBuzz, the path the caption burn already uses for Malayalam. Baseline before the sprint: 762 backend tests with 63 failing on Windows (TST-013), browser suite passing.

**Built.** `engine/publishing.py`: one structured request (`publishing-v1`), validation, grounding checks, cache, usage. `studio/publishing.py`: tables `publishing`, `brand_profiles`, `publishing_state`; routes; the worker job `publishing-metadata`; stale detection by a key over the kept parts and their words; file names. `studio/thumbnail.py`: frame scoring and the headline render through libass. `studio/package.py`: safe file names, SRT in output time, TXT, ZIP and folder. `apps/web/app/publishing.tsx`: the workspace and the brand profile panel. The media route takes `?download=1`. Four parts were written by parallel agents against a fixed contract and integrated here; the interface agent's review of the API led to nine corrections before the browser run.

**Decisions.** Text generation is a worker job like every other provider call, not a request from the API process. The clip's words are read when the owner asks and travel in the job. The credit line is composed by code from recorded source details and says nothing about permission; the TXT states that attribution is not permission. Thumbnails use FFmpeg and libass, so no dependency was added. A regeneration of an unchanged edit asks for a fresh answer, because the owner asked for new wording; any other repeat reuses the saved text without a request.

**Tests.** Backend on this Windows computer: 873 tests, 111 new (`test_publishing_metadata` 38, `test_publishing_package` 27, `test_publishing_thumbnail` 29, `test_publishing_studio` 17), all 111 pass; 63 fail, the same 63 as before the sprint (TST-013). TypeScript clean. Browser suite on the isolated sandbox (8011/3012), 19 suites: the full run gave 228 of 229 checks, the new publishing suite 16 of 16. The one failure was the polish check on review keys, which had timed out once earlier in the day; it now failed three times in a row. Cause: the check pressed R while the approval before it was still saving, a moment in which the interface ignores review keys (UIX-060). The check now waits for the confirmation and passed three runs in a row; the other 18 suites were not rerun after that one-line test change. Sandbox provider usage: none.

**Provider usage and time.** No Gemini request was made in this sprint: every generation in the tests and the sandbox was answered from saved answers (`CLIPR_STUDIO_PUBLISHING_ANSWERS`), and the sandbox ledger recorded no call. The prompt has not been tried against a live model. Measured locally: candidate frames 0.9–1.2 s and a thumbnail render 0.4–0.9 s on a 30 s 1080 × 1920 test clip; the publishing browser suite 43 s for 16 checks.

**Restart after the work (owner instructed).** Restarted with the owner's instruction on December 15 at about 18:00 onto `1adb952`. Before: no queued or running job; database copied with an integrity check to `storage/studio/backups/pre-restart-20261215c/`; face model file present and loading (229,738 bytes, SHA-256 `ebafce4e…`). After: API, web and worker answering; the running code hash equals the checkout's (`db0b9eb1…`); `faceDetector` ready. Smoke test through the API and the interface on a 12 s local test video in a project named "Smoke test after restart 1adb952 (safe to delete)": export completed; the MP4 download carries the clip's name (Malayalam in `filename*`, ASCII fallback beside it) and the playback address carries none; the publishing workspace opens; text typed as fixture data is saved and marked edited; eight candidate frames; a 1080 × 1920 thumbnail with a Malayalam headline; ZIP and folder packages under one stem with an MP4 byte-identical to the export; revision and export unchanged, one render job before and after, no publishing job, no provider call in the ledger. The layout picker lists six layouts with no detector warning. No Gemini request was made; the first real generation is left for the owner's acceptance test (PUB-007). **Found before the restart:** the live Studio held no projects. The seven projects present in the 16:12 backup were deleted one at a time through the API (`DELETE /api/projects/…` in `storage/studio/logs/api.log`, each after the project was opened), after the 16:12 restart; their source and export files are gone with them. The owner confirmed afterwards that they deleted the seven projects on purpose. Nothing was restored; the database backups are kept for now.

**Not done.** No live generation. No owner review. Not on the Mac. Limitations are listed under PUB-008 and in [PUBLISHING.md](PUBLISHING.md).


## December 15, 2026 · Layouts checked and fixed; rest of the design audit (Windows computer, owner request)

Tasks: RFM-016, RFM-017, UIX-059.

**Check.** One clip of the mapo tofu project (0–8 s: one person for 4 s, then a chopping board) was exported in each of the six layouts through Studio's API and worker, in a sandbox copy of the data, and frames were compared. All six finished at 1080 × 1920. Blurred background, Split screen, Full picture and Manual crop matched their descriptions. Without a face model, which is how this computer was configured, Automatic crop and Follow one face were the same picture as Blurred background and the job said nothing. With the existing local YuNet file, Automatic crop cropped onto the person and returned to the whole picture at the cut; Follow one face still gave the blurred whole picture for all 8 s ("Insufficient single-face coverage").

**Fix.** `engine/reframe.py`: `partial_track` follows each stretch of one second or more with a single face and returns whole-picture ranges for the rest; `track_faces(..., gaps=[])` uses it when the face is not there throughout. `engine/project.py`: Follow one face asks for it; Automatic crop does not. `studio/worker.py`: `framing_note` turns the engine's framing warnings into the finished job's detail. `studio/api.py`: `faceDetector` in `/api/status`. Interface: a notice under the layout choice in both editors and in Settings when the detector is not set up, and a Face detector row in Settings.

**After the fix, same clip, sandbox.** Follow one face: face crop for 0–4.1 s, whole picture for 4.1–8 s, the same picture as Automatic crop, and the job reads "A face was followed where there is one; the rest of the clip shows the whole picture over a blurred background." Without the model both face layouts still export the blurred whole picture and the job now says the detector is not set up.

**Configuration on this computer.** `CLIPR_FACE_MODEL` added to the untracked `.env`, pointing at `storage/phase2-bench/yunet.onnx` (229,738 bytes, SHA-256 `ebafce4e3c118d6554634be5c27ab333b4c047a9a8c3faf1d7cf93101c22f0f0`, matching the model recorded in SPRINT_10). No file was downloaded or copied.

**Design audit, second pass (UIX-059).** Title above the metadata line; a visible label on the Find clips disclosure; Source assets in two columns; start times on Processing rows; shorter notes on the clip list. A one-line player bar was tried and removed: it made the story editor scroll sideways at 768 px, and a label wrapper broke nine history and shortcut checks; both were caught by the browser suite and corrected before commit. Light theme and three widths reviewed on screenshots.

**Tests.** Backend on this Windows computer: 762 tests, 10 new (`tests/test_face_following.py`), all 10 pass; 63 fail, the same 63 as before this change and as on the unchanged checkout (TST-013). TypeScript clean. Browser suite on the isolated sandbox (8011/3012): the full run gave 202 of 213 checks; all 11 failures, in the history, shortcuts and workspace suites, came from this session's own player-bar changes (a label wrapper and a one-line rule) and were corrected; those three suites then passed 98 of 98. The other suites were not rerun after that correction. An earlier run of the day was invalid because code was edited while it ran and the sandbox worker refused its jobs. Sandbox provider usage: none.

**Provider usage.** None.

**Not done.** One clip only. No clip with two separate face stretches exported. Not live until the Studio is restarted. No owner review. The editor preview for Follow one face does not show the planned crop.


## December 11, 2026 · Session concluded; development frozen

- **Owner accepted** the rc3 restart and verification report, and UIX-057 (completed).
- **State at close:**
  - **Releases:** `rc2-5c4ea9c30e50` and `rc3-65957fbfd6c4` in `~/Clipr/releases`.
  - **Running:** dev on rc3 (8020/3020).
  - **Stopped:** stable and experimental, on rc2.
  - **Untouched:** the live Studio (8010/3011, `dc15cbc`, PIDs 7943 to 7945) and the checkout at `~/Projects/clipr` (`8312b56`).
  - **Branch:** `isolation` carries everything pushed to `origin/main`. The worktrees `.claude/worktrees/isolation` and `captions-fit` remain.
- **Pending:** INF-021, INF-022 and TST-012 (stable release blockers); UIX-056; the live migration (needs approval).
- **Preserved:** all projects, exports, releases and backups. No service was restarted after the rc3 start.
- **Provider usage today in these steps:** none (no Gemini, no YouTube API, no model download, no new dependency).

## December 11, 2026 · Dev Studio restarted on rc3; UIX-057 verified there (owner approved)

- **Restart** (owner approved):
  - idle check;
  - snapshot `~/Clipr/environments/dev/backups/pre-rc3-65957fbfd6c4-20261211-233458` (integrity ok, 12 table hashes), verified;
  - `clipr stop dev`, then `compare` (unchanged);
  - `clipr switch dev --release rc3-65957fbfd6c4` (web rebuilt for the release);
  - `clipr start dev`.

  Identity: dev, rc3, code `2816b50b…`, unchanged. Projects, clips (edits with captions, decisions, revisions, media), export files and jobs are identical to the baseline taken before the restart.
- **UIX-057 on dev, real browser 5/5** (Kochi excerpt sample, link added with owner approval):
  - "Add YouTube link" opens the field under Source assets;
  - `https://youtu.be/4Xm_oTR58Jo` is saved as `https://www.youtube.com/watch?v=4Xm_oTR58Jo` and shown in the header;
  - the link opens that address in a new tab (`noopener noreferrer`), checked at the click without loading YouTube;
  - copy puts the complete address on the clipboard, recorded through the page, with the "YouTube link copied" confirmation;
  - remove, then add again.
- **No side effects:**
  - the only writes were three `PUT /original-url`, plus the batch panel's read-only dry-run counts;
  - jobs unchanged (6), no new job folders, no download, transcription or analysis;
  - both projects still local;
  - everything else identical.
- **Pending:** INF-021, INF-022 and TST-012, as instructed. No further development.
- **Untouched:** the live Studio (no jobs; no new tables) and the checkout. Discover live off.
- Evidence: `storage/dev/acceptance-2026-12-11/url/`.

## December 11, 2026 · UIX-057 built: original YouTube URL in the project header, copyable (candidate rc3)

Task: UIX-057 (in progress). Owner request: "add the url functionality now" (pause lifted for this change only).

- **Built** in the `isolation` worktree, commits `f4c5bb6` and `65957fb`:
  - `original_url()` and `originalUrl` / `originalUrlFrom` on every project (from the video ID for YouTube projects; from the owner for local-file projects);
  - `PUT /api/projects/{id}/original-url`: validated with the existing YouTube URL parser, stored canonically in the additive `project_links` table, refused for YouTube projects, and an empty value removes it;
  - header link opening YouTube in a new tab, and a copy button (Clipboard API, selected-field fallback, toast);
  - "Add YouTube link" for local projects, opening the field under Source assets.

  Nothing is fetched from YouTube, and local projects stay local.
- **Defect found and fixed before release:** the exact-candidate unit run of `f4c5bb6` showed a project with no video reference breaking the project list (`test_system_status`). Fixed in `65957fb`, with a test.
- **Tests:** `tests/test_original_url.py` (5); `tests/browser/originalurl.mjs` (2, the clipboard checked through a recorded write).
- **Exact candidate** `65957fb` (release `rc3-65957fbfd6c4`, code `2816b50b…`; pristine archive with a matching code hash, the release's interpreter, clean environment):
  - unit 745/746 (TST-012);
  - TypeScript clean;
  - production build OK;
  - browser 18 of 18 suites, 215 checks, sandbox provider usage none.
- **Not deployed to the dev Studio.** The restart onto rc3 (snapshot, stop, switch, start) was blocked by the session's permission check, because this request did not approve a dev restart while the owner is testing there. Nothing ran: dev still runs rc2 and no snapshot was taken. Waiting for the owner's approval.
- **Untouched:** the live Studio; the checkout at `~/Projects/clipr`.
- **Provider usage:** none.

## December 11, 2026 · Owner request recorded: original YouTube URL in the project header (UIX-057)

- **Request:** while testing the dev Studio, the owner asked to show the original YouTube URL in the project header, copyable. Recorded as UIX-057 (P2, M1, pending); to be built when development resumes, in the same candidate as the INF-021, INF-022 and TST-012 blockers. No code changed; the dev Studio keeps running unchanged.
- **Finding:** the header shows no URL for any project. YouTube projects store the video ID, so their link can be shown directly. Local-file projects store none and need an optional owner-entered URL, kept apart from the internal video ID. The "[Dev acceptance] Kochi excerpt" sample came from https://youtu.be/4Xm_oTR58Jo (uploaded as a local excerpt, so not recorded on the project).

## December 11, 2026 · Dev Studio restart and acceptance test; defects recorded; development paused

Tasks: INF-021 and INF-022 (new, P1, M0, stable release blockers), TST-012 (raised to P1, M0, release blocker), UIX-056 (new, P2, M1). No code changed.

- **Restart** of the isolated dev Studio on release `rc2-5c4ea9c30e50`: `studio.backup check` (idle), `snapshot` to `~/Clipr/environments/dev/backups/pre-restart-20261211-230856` (integrity ok, 12 table hashes), `verify`, `clipr stop dev` (graceful), `compare` (unchanged), `clipr start dev` (identity checked).
- **Acceptance test** on the owner's Kochi vlog (296 s, Malayalam; uploaded into dev, the live copy only read) and a 120 s excerpt of it:
  - **Project:** created and uploaded.
  - **Transcription:** the first run reused a cached transcript of the full vlog from the copied dev state (a 295 s chunk from 17:24), so the excerpt was transcribed fresh with Sherpa: 10 segments, 1,711 Malayalam characters, 2.6 s.
  - **Analysis:** Fast offline and Smart offline completed (4 clips built on the full vlog; 1 recommended on the excerpt). New clips use Noto and Automatic layout.
  - **Framing:** automatic plans (blurred background and face-following crop); project recalculation of 15 cuts in 8 s; batch layout dry run counted 4 clips and 15 segments and changed nothing.
  - **Editing and export:** trim and approve made revision 2; MP4 export 1080×1920, 42.7 s, in 18 s, recording environment dev, release rc2 and its code. Exported frames show Noto captions on two lines inside the margins.
  - **Real browser 4/4:** assets, worker, preview and editor playback, Noto selected, Layout and batch panels, System panel all OK, Discover in sample mode.
  - **Isolation:** `/api/runtime` reports dev, rc2 and unchanged code; storage marked dev; job logs show the engine running from the release with dev's configuration file.
  - **Expected, not a defect:** a cut trimmed after its layout was calculated shows "not calculated" until recalculated (RFM-010); the export plans it anyway.
- **Defects found, recorded, not fixed:**
  - INF-021: the engine's caption cache defaults to a relative path, so it was created inside the release folder (`releases/rc2-…/storage/transcripts/cache.sqlite3`, 22:56, still empty) and is shared by every environment on that release.
  - INF-022: the backup registry recorded `commit: null`, because a release has no Git files.
  - UIX-056: the System panel's storage summary says no models folder exists, while its health section shows the models available.
- **Owner decisions:** INF-021, INF-022 and TST-012 are stable release blockers; every mutable cache must belong to its environment, never to the release directory. Development stays paused.
- **Left running:** dev Studio on 8020/3020, with the two "[Dev acceptance]" test projects as samples. Stable and experimental are stopped.
- **Untouched:** the live Studio (no job since 15:16); the checkout at `~/Projects/clipr` (`8312b56`).
- **Provider usage:** none. No Gemini, YouTube API, model download or new dependency.
- Evidence: `storage/dev/acceptance-2026-12-11/` (outside Git).

## December 11, 2026 · Runtime isolation implemented (INF-020), dev Studio isolated, release candidate v0.1.1-rc2

Tasks: INF-020 (in progress: dev isolated, live pending), TST-012 (new). [Guide](RUNTIME_ENVIRONMENTS.md) · [Candidate](RELEASE_v0.1.1-rc2.md)

- **Owner decisions used.**
  - `~/Clipr` as the parent folder.
  - No files replaced under the live Studio (phase 3 dropped); no live processing.
  - Python environments from existing packages, verified, with no new versions.
  - Shared read-only models.
  - Dev migrated first with the backup procedure.
- **The Mannan project was deleted from the dev Studio before the migration.** At about 22:30, a `DELETE /api/projects/447f0fed…` came through the web proxy after a sequence of editor actions (Recalculate, story map, layout). My read-only probe had finished by 22:27 and made none of these requests. The owner chose to leave it deleted. A verified restore set is kept in `storage/dev/restore-mannan-staged/`: the database from the 22:25 snapshot (approved, revision 7), the source, the transcripts, and the export, hash-identical.
- **Disk audit before copying:** 47 GB free (228 GB APFS). Sizes: `.venv` 444 MB, `node_modules` 463 MB, models 8.8 GB, live storage 1.0 GB, dev storage 14 MB. Copies are APFS clones. Measured use: a release 19 MB, the models 11 MB, dev with its web build 60 MB. Free space fell 0.8 GB over the hour including other activity.
- **Built** (commits `282d8bf`, `2c9fac6`, `a9138a4`, `5c4ea9c` on branch `isolation`):
  - `engine/runtime.py`: code identity, verification before jobs, the engine self-check, storage markers, configuration checks.
  - `studio/environment.py`: build-release, setup-models, create, build-web, start, stop, verify, switch, status, install, remove-release.
  - `export_identity` table; `/api/runtime`; `exportEngine` on clips.
  - `tests/test_runtime_isolation.py` (14 tests); `tests/isolation_check.py`.
- **Python environments.** A new `.venv` per release from the same Homebrew Python 3.13.18, with `site-packages` cloned from the checkout. Verified for each release:
  - the interpreter reports the release's prefix;
  - `pip freeze --all` is identical (58 packages);
  - nothing in `site-packages` names the source environment.

  The first build recorded the staging path as the prefix; fixed by creating the environment at its final location (`2c9fac6`).
- **Dev migration.** Queue idle; snapshot `pre-isolation-20261211-224836`; web, worker and API stopped. Storage copied through the SQLite backup API and file clones, with integrity and row counts checked. Started from the release on 8020/3020; `/api/runtime` reports environment dev, the release, its code hash and `unchanged: true`. The old dev storage still matches its snapshot.
- **Isolation experiments** (evidence in `storage/dev/isolation-evidence/`):
  - **A change in a disposable worktree:** a red caption outline, built as an experimental release. Only the experimental environment rendered it (video `b9d4eb90…`). Dev and stable renders before and after were byte-identical: video `e64961ab…`, file `2034c3ca…`.
  - **Paths:** every job log starts with the engine's root, interpreter, code, release, environment and configuration file. Services run from the release folder.
  - **Tampered release:** the next job was refused ("changed after this worker started … not run"), `/api/runtime` reported `unchanged: false`, and `clipr start` refused the release.
  - **Storage:** dev configuration on stable storage, stable on dev, an unnamed launch on dev storage, and dev on the live storage: all refused.
  - **Configuration:** all `config.env` mode 600; no live-only setting in any environment process; keys empty; Discover live and render-first off.
  - **Models:** Sherpa, Whisper and the face model resolve to `~/Clipr/models`; a Sherpa transcription ran from it; writes are refused.
  - **Rollback:** switching the experimental environment back to the candidate reproduced the baseline exactly; the `dc15cbc` code opened a database written by the new code.
- **The exact candidate** (`5c4ea9c`, release `rc2-5c4ea9c30e50`, code `7a17de1f…`). Tests ran in a pristine `git archive` whose code hash equals the release's, with the release's interpreter and a clean environment:
  - unit 740/741; the one error is `test_validation`, which needs the local Gemini key and model catalogue (TST-012; no request is sent; not run with the real key);
  - TypeScript clean;
  - production build OK;
  - browser 17 of 17 suites, 213 checks, sandbox provider usage none;
  - real browser on dev 4 of 4: assets, project and export, font selector and Layout, Settings and `/api/runtime`. A first probe expected the "earlier fitting" option, which a new Malayalam clip correctly lacks.
  - Dev and stable renders on rc2 were byte-identical to the rc1 baseline.
- **Clean-up.** Test projects deleted through the Studios: all three environments have 0 projects and 0 export records. The experimental release, worktree and branch were removed. Stable and experimental are stopped; dev runs.
- **Pushed from the branch** (`git push origin isolation:main`). The checkout at `~/Projects/clipr`, which the live Studio runs from, stays on `8312b56`, so no file changes under it.
- **After the candidate:** this docs commit, and a corrected description in `tests/isolation_check.py`. No engine or Studio code changed.
- **Provider usage.** None: no Gemini, YouTube API, model download or new dependency. The live Studio ran no job (last 15:16) and its database is unchanged. `~/CliprBackups/v0.1.0-mvp-20261211` and the `v0.1.0-mvp` tag untouched.
- **Next.** Owner review on http://127.0.0.1:3020; approval of the live migration.

## December 11, 2026 · Dev Studio on `9643640`; runtime isolation investigated and planned (INF-020, release blocker)

Tasks: INF-020 (raised to P1, M0), CAP-023 and CAP-022 (owner accepted; on the dev Studio). [Plan](RUNTIME_ISOLATION_PLAN.md)

- **Approvals used.** Dev Studio restart onto `9643640`. Nothing else; the live Studio was not touched.
- **Restart.** Queue idle; snapshot `pre-9643640-20261211-222511` verified; web stopped before the rebuild; all three processes restarted.
- **Browser check (read-only).** Assets load; the Mannan project opens with its export; the Malayalam font selector offers both fonts; the saved clip is on the earlier fitting. On the unsaved draft, Noto fitted the joined word (size 51, 120–905 px) and a long two-line caption (120–905 px); the draft was undone and nothing saved. Clip (approved, revision 7) and exports hash-identical afterwards.
- **Isolation investigation (read-only on live).**
  - Live processes run from the repository folder with the default storage, `.next` and the shared `.venv`; exports start `python -m engine` from the folder.
  - No live export since December 10 17:08; three live jobs today, all before 15:17, with no code change before 15:29.
  - Caption output of 44 live clips, engine at `dc15cbc` against the folder: 21 identical, 23 different (all Malayalam).
  - Live web build untouched since 14:37:23; live database has no newer tables; `.venv` unchanged since December 7; `.env` modified at 18:56.
- **Plan.** Per-environment directories, pinned code and builds, per-environment configuration and storage, shared read-only models, guards, five phases, four owner decisions.
- **Tests.** No code changed in this step; unit 727/727 and browser 17 of 17 suites stand from the previous entry.
- **Provider usage.** None. No Gemini, model or dependency.
- **Next.** Owner decisions in the plan; then phase 1 in a worktree.

## December 11, 2026 · Font-aware caption fitting (CAP-023), Noto default for new Malayalam clips, dev Studio on `7bca151`

Tasks: CAP-023 (new, P1, M0), CAP-022 (owner decision), INF-020 (new limitation). [Report](MANNAN_PRODUCTION_FIXES_2026-12-11.md#font-aware-caption-fitting-and-the-noto-default-cap-023-december-11)

- **Approvals used.** Dev Studio restart onto `7bca151`; Noto Sans Malayalam SemiBold as the preferred font subject to line fitting. Nothing else.
- **Restart.** Queue idle; snapshot `pre-7bca151-20261211-215321` verified; web stopped before the rebuild; read-only browser check passed; clip and exports hash-identical. A first comparison reported a change because my check script read the older manifest; the direct comparison showed every field identical, and the script was fixed.
- **Worked in a separate worktree** (`.claude/worktrees/captions-fit`): both Studios launch exports from the repository folder (INF-020), so unfinished engine code there could have reached an export.
- **Built.**
  - `engine/caption_metrics_build.py` measures advances through libass; `engine/caption_metrics.json` (copied to the web app) holds them.
  - `engine/caption_metrics.py`: width, fit, font resolution, scale. `caption-lines.ts` repeats it.
  - Fitting applies to styles that name `malayalamFont`; others are unchanged. `engine/project.py` untouched so saved layout plans stay valid.
  - Malayalam font choice in both editors; `GET /api/settings/caption-fonts`; new Malayalam and mixed clips start with Noto when installed.
  - Preview line pitch corrected (upper line of two-line captions was about 15 px high).
- **Verified.** Table within 0.6% of rendered lines. Mannan clip exported with Noto in the copy: all lines inside 115–910 px; preview within 3 px of the export at 1080×1920 and at 390 px; mixed-script captions rendered in both fonts.
- **Tests.** Unit: 727/727 on `main` (17 new in `test_caption_metrics.py`). TypeScript clean. Browser: 17 of 17 suites, 213 checks, with the new `captionfit` suite (4). Sandbox provider usage none, 0 YouTube seconds.
- **Provider usage.** None before or after. No model, dependency or font added in this step (Noto was installed earlier with approval).
- **Live Studio.** 8010/3011 untouched. Discover live requests stay off.
- **Next.** Owner verification on http://127.0.0.1:3030; then an approved dev Studio restart onto the commit.

## December 11, 2026 · Dev Studio rollout onto `f8d62cd`, Noto Sans Malayalam comparison, RFM-015

Tasks: RFM-011, RFM-012, RFM-013, CAP-020 (owner accepted, on the dev Studio), CAP-022 (blocked to in progress), RFM-015 (new), RFM-014 and CAP-021 (recorded as future improvements). [Report](MANNAN_PRODUCTION_FIXES_2026-12-11.md#dev-rollout-and-font-comparison-december-11)

- **Approvals used.** Dev Studio restart onto `f8d62cd`; downloading and installing Noto Sans Malayalam SemiBold for local testing. Nothing else.
- **Restart.**
  - Before: queue idle (4 completed jobs); snapshot in `storage/dev/sprint26/backups/pre-f8d62cd-20261211-213226/` (integrity ok, table counts equal) with a manifest of the Mannan clip and export hashes.
  - Web stopped before the rebuild; then worker and API; all three started.
  - After, in a real browser and read-only: all assets 200; the Mannan project and editor open; the export is served; batch layout and recalculation controls present.
  - Clip (approved, revision 7), edit, candidate and both exports hash-identical; no outdated mark.
- **Font.** Noto from the Noto project's GitHub (OFL 1.1), installed in `~/Library/Fonts`. Default unchanged; reference renders hash-identical before and after. Same clip exported in both fonts in the reproduction copy: Noto heavier, 24% wider (912 against 738 px on the widest line; safe area 795 px), easier to read at 390 px; the text repair is still needed with Noto.
- **RFM-015.** Blurred background black after a paused seek (2 of 2 probe runs); both editors now redraw when the frame arrives (2 of 2 painted). Reproduction copy only.
- **Mistake caught.** One shell wait loop never ended because a process-name match missed the reproduction web server; it was stopped after its 10-minute limit and redone by PID. No Studio was affected.
- **Tests.** TypeScript clean. Browser: 16 of 16 suites, 209 checks, with the paused-seek check added to `layout`. Unit suite not rerun: no Python changed since 710/710.
- **Provider usage.** None before or after: no Gemini, YouTube API or model. One download: the font file and its licence from GitHub.
- **Live Studio.** 8010/3011 (`dc15cbc`, PIDs 7943 to 7945) untouched. Discover live requests stay off.
- **Next.** Owner verification on http://127.0.0.1:3020; the font decision (CAP-022); approval to move the dev Studio onto the RFM-015 commit.

## December 11, 2026 · Mannan production fixes: reframing, Malayalam captions, batch layout (owner production blockers)

Tasks: RFM-011, CAP-020 (P1, M0), RFM-012, RFM-013 (P2, M1) added, in progress; CAP-021, CAP-022 and RFM-014 added (limits). [Report](MANNAN_PRODUCTION_FIXES_2026-12-11.md)

- **Reproduced in a copy, not in the owner's project.** The Mannan Tribe clip (63.6 s, 6 non-contiguous segments) was copied from the dev store into `storage/dev/mannan`, served on 8030/3030 with Gemini and YouTube keys blank. The owner's dev store and the live Studio were not modified or restarted.
- **Reframing (RFM-011).**
  - Blurred background without the picture at 54.82 s: a CSS sibling rule missed when the playhead badge sat between the blurred canvas and the video. Fixed.
  - The face crop against "blurred background" at 62.59 s: the panel described the selected segment, not the one at the playhead. The badge now names the segment at the playhead and its layout, and the panel names its segment.
  - Export frames from all 6 segments checked.
- **Recalculate (RFM-012).**
  - Per segment or for every Automatic segment, through `/layout-plan?refresh=true`.
  - Only saved plans change; no transcript, analysis or Gemini request.
- **Batch layout (RFM-013).**
  - One layout for all segments of a clip (editor) or every clip of a project; dry-run counts first; hand-chosen layouts kept unless replacing is ticked.
  - Exports kept and marked outdated (`export_outdated`).
  - Project-wide Automatic recalculation, each clip and cut planned on its own.
  - Default layout for new clips in Settings.
- **Malayalam captions (CAP-020).**
  - Causes: recogniser output with orphan vowel signs and viramas; the ൻ്റ spelling the installed fonts cannot shape; no named Malayalam font. The preview's `font-weight: 100 900` made Chrome draw the Regular face.
  - Fix: the drawn text is repaired (NFC, ന്റ, orphan signs dropped; saved cues never changed), and one font, Malayalam Sangam MN Bold, is used in export and preview.
  - Joined words come from the recogniser and are not repaired (CAP-021).
  - Noto Sans Malayalam is not installed and needs owner approval (CAP-022).
- **Verified on the exported MP4** (`storage/dev/mannan/export-frames/`):
  - clear picture over the blur in segments 1–5;
  - the face crop follows the speaker across a shot change in segment 6;
  - captions at full resolution and at 390 px with no dotted circle;
  - before/after through libass: 4 dotted circles before, 0 after;
  - preview matches export in layout, text, line breaks and weight.
- **Tests.**
  - Unit: 710/710 (8 new in `test_layout_batch.py`, 8 in `test_malayalam_captions.py`; 3 caption tests updated for the font tags).
  - TypeScript clean.
  - Browser: 16 of 16 suites, 209 checks, including the new `layout` suite (5).
  - Sandbox provider usage none, 0 YouTube seconds.
- **Provider usage.** No Gemini, YouTube API or other provider request, before or after. No new model, font, dependency or infrastructure change.
- **Next.** Owner review in the reproduction copy (http://127.0.0.1:3030), then an owner-approved restart of the dev Studio (3020/8020) onto the commit.

## December 11, 2026 · Editorial intelligence programme (Sprints 33–37, autonomous, 20:06–22:20)

Tasks: EVL-025, EVL-026, EDT-043, EVD-036, EDT-044 and EDT-045 (new). EDT-032 and EDT-027 updated.

- **Built.**
  - `engine/editorial_eval.py`: dataset from blind sheets and Studio decisions (read-only); Spearman or AUC with bootstrap intervals; baselines; consistency report; development checks excluded by default.
  - `engine/hook_judge.py`: experimental local judge.
  - 5 unit tests.
  - Commit `0a5a03e`.
- **Measured** (development data only):
  - Gemma 3 4B judge: hook ρ −0.14, worth ρ −0.44 (n = 16), 575 s for 43 clips.
  - Qwen3 4B: hook ρ 0.00, worth ρ 0.19, 915 s.
  - Rule opening: hook ρ −0.24.
  - Length: worth ρ 0.50 on blind clips but decision AUC 0.18.
  - Shot index for Paalukachal: 21 s and 39 MB; not evaluable.
  - Repeated decisions: 3 of 8 agree.
- **Research survey.** Done by an agent from model knowledge, not web-verified; recorded as unverified.
- **Verification.** Unit 694/694. Browser not run: there were no editor or frontend changes.
- **Provider usage.** No Gemini or YouTube request (before 0, after 0). Local models only, already installed.
- **Not touched.** The live Studio, `3e543f7`, Discover (off), and every default.

## December 11, 2026 · Sprint 32 closed: DSC-010 decided, roadmap counts reconciled

The owner accepted the maintenance report and decided DSC-010: live Discover activation is deferred, and the implementation is kept in sample mode with `CLIPR_DISCOVER_LIVE` off. There will be no further Discover development for now.

- **Recorded from the owner, not verified here.** Google's API branding guidelines suggest the standard YouTube logo is more appropriate for a feature within an independently useful application such as Clipr. Archived guidelines specify a 20 dp minimum digital height for the standard logo. The current minimum could not be verified from the official brand site, so DSC-013 stays open.
- **Kept:**
  - local-files-only configuration (DSC-012);
  - January 9 evidence expiry (DSC-011);
  - candidate `3e543f7`.
- **Roadmap reconciled from the task rows.** There are 287 unique IDs, each with one detail row.
  - The SRC-003 detail row was misplaced in the M2 list; it moved to Deferred features.
  - The EVL-012 milestone row now says in progress, matching its detail row.
  - The stale count table (271) was replaced.
  - Totals: 101 completed, 80 in progress, 72 pending, 6 blocked, 28 deferred. 186 open: P0 6, P1 58, P2 81, P3 41; M0 60, M1 46, M2 57, M3 23.
  - DSC-001 to DSC-005, DSC-007 to DSC-010, DSC-012 and DSC-014 moved to deferred.
- **What this pass did.** Documentation only. No code change, test run, live API, Gemini or provider request, dependency, infrastructure change or restart.
- **Next:** owner visual acceptance of `3e543f7`, then an approved rollout by hash.

## December 11, 2026 · Discover maintenance after owner acceptance (no live requests)

The owner accepted the Sprint 32 implementation and the live test report, and kept Discover disabled for live use pending DSC-010. Tasks: DSC-004, DSC-007, DSC-010, DSC-011, plus new DSC-012, DSC-013 and DSC-014.

- **Credentials.** `.env` was restored to mode 600. A scan for both key values, without printing them, found neither in tracked files, Git history, storage (dev, validation, studio, regression), Discover's database or logs. The backup `config/.env` is mode 600.
- **Live switch.** `CLIPR_DISCOVER_LIVE` is off by default. Live calls are refused with 403 before sending. Sample mode is unchanged. The interface says "Configured, live requests off".
- **Branding.** The negative margins are removed, so the file's transparent border is kept as clear space. The logo is drawn 64 px tall (artwork about 127×16 px). The minimum size on the YouTube brand site could not be read, because it redirects to the brand.youtube gallery (DSC-013, owner to check).
- **Presets.** 18 built-in presets cover the last 365 days: 11 Malayalam, including 2 in Malayalam script, and 7 English. Podcasts run 10 to 120 minutes. Seeding is versioned, and the dev copy upgraded from 5 to 18. The keywords are untested live.
- **Evidence expiry.** `studio/expiry.py` uses a guarded registry. It deletes the sprint32 `live`, `live-ui` and `live-ui.log` from 2027-01-09 and purges the dev Discover store a day early. The worker runs it hourly; the manual command is `python -m studio.expiry`. `--check` shows all three entries present and none due.
- **Local-files-only.** The `CLIPR_LOCAL_FILES_ONLY` guard covers the API and the worker. [LOCAL_FILES_ONLY.md](LOCAL_FILES_ONLY.md) lists every non-API YouTube access.
- **Approval process.** Researched in [YOUTUBE_API_APPROVAL.md](YOUTUBE_API_APPROVAL.md). Nothing submitted.
- **Verification.**
  - unit 689/689 (31 Discover tests, 7 new local-files and expiry tests);
  - `npx tsc --noEmit` clean;
  - browser 204/204 in 15 suites, including the `discover` clear-space check;
  - sandbox provider usage `[]`, 0 YouTube seconds.
- **Dev copy.** Rebuilt with the web stopped first. API, worker and web restarted on 8020/3020. Status shows sample mode, live off, and 18 presets.
- **Provider usage.** YouTube Data API: before 0 calls in this pass, after 0. Gemini: none.
- **Not touched.** The live Studio (PIDs 7943–7945, `dc15cbc`, running for about 5 h 11 min) and its data. The v0.1.1 candidate stays `3e543f7`. `main` is not deployed.

## December 11, 2026 · Sprint 32 follow-up: live check, branding, terms, retention, compliance review (owner-approved)

- **Owner decisions:** Sprint 32 accepted. Approved:
  - one connection test, and one live search page with one batched `videos.list`;
  - downloading the official YouTube branding asset;
  - minimal terms and privacy pages with local acceptance;
  - resolving DSC-009 conservatively;
  - a review of Discover alongside the downloader.
- **Live check (DSC-008):**
  - The key was configured by the owner in `.env`. Its presence was checked without printing it.
  - The dev API (8020) was restarted without the blank-key and sample-mode overrides, and two `curl` requests were sent: the connection test and the specified search.
  - The dev API was then restarted in sample mode again. No retry and no further page.
  - Results: 4 returned by YouTube, 2 after the 5–60 min filter, 1 clearly Malayalam lifestyle. All Creative Commons. Language metadata unreliable. No missing statistics. Thumbnails rendered.
  - Watchlist and duplicate detection were verified with real data, using a temporary dev-copy project, since deleted.
  - Quota: 1 search call and 2 units by the local count.
  - The key was found nowhere in the evidence, the logs or the database.
- **Built:**
  - Official "Developed with YouTube" logo (DSC-007).
  - `/terms` and `/privacy`, sidebar links, and an acceptance step; requests return 403 until accepted.
  - Delete all Discover data.
  - Conservative retention: IDs are deleted after 30 days or when YouTube no longer returns the video; owner notes are kept apart; presets never store a channel ID (DSC-009).
  - The `authError` reason is mapped.
  - The duration was moved off the thumbnail, and the sample-mode wording corrected.
- **Compliance review (DSC-010, P1, owner decision):** III.E.1 and III.I.14 bind the whole API Client, so Discover in the same application as the yt-dlp downloader and lookups is likely not made compliant by separating the modules. Options and the interim position are in the report. `main` should not go live until this is decided.
- **New task:** DSC-011, delete the live evidence by 2027-01-10.
- **Tests:** unit 680/680; browser 204/204 in 15 suites (sandbox provider usage none); Discover suite 10/10.
- **Provider usage:** YouTube Data API 1 search call and 2 units, all approved. No Gemini request. Live Studio untouched.

## December 11, 2026 · Sprint 32: YouTube Discover module (owner request)

- **Tasks:** DSC-001 to DSC-005 (in progress; sample data only, not live), DSC-006 (deferred), DSC-007 and DSC-009 (pending), DSC-008 (blocked on the owner's key and approval). Report: [SPRINT_32_DISCOVER.md](SPRINT_32_DISCOVER.md).
- **Terms review first:** Developer Policies III.E.1 forbids an API client to enable downloading YouTube audiovisual content, so Discover never hands videos to the downloader. "Use in Clipr…" needs reuse and media permission, then opens only the local-file form. API data kept at most 30 days (III.E.4); no derived metrics (III.E.4.h); YouTube attribution and Terms and Privacy links (III.F, III.A).
- **Built:**
  - `studio/discover.py`: the Data API v3 through the standard library; key in the header only; two daily budgets; cache; deduplication; 30-day purge.
  - `studio/discover_samples.py`: labelled sample mode.
  - `/api/discover/*` routes, with cross-site GETs refused.
  - `apps/web/app/discover.tsx`: Discover view and the Settings › YouTube Data API panel.
  - Its own `discover.sqlite3`; the Studio schema is unchanged.
- **Dev copy:** `serve.sh` now blanks `CLIPR_YOUTUBE_API_KEY` and sets `CLIPR_YOUTUBE_MOCK=1`; the regression sandbox does the same. The dev API was restarted and the dev web stopped, rebuilt and restarted (INF-019 guard respected). Live 3011/8010 untouched.
- **Tests:**
  - Unit 677/677 (`unit-s32b.log`), 26 new in `tests/test_discover.py`.
  - Browser `discover` 9/9; full regression 203/203 in 15 suites (sandbox provider usage none) (`browser-s32.log`).
  - tsc clean.
  - Defects found by tests and fixed: the thumbnail link name lacked its visible duration (axe label-content-name-mismatch); the duration badge used raw colours (appearance token test).
- **Provider usage:** none. No YouTube Data API request, no Gemini request; sandbox provider usage `[]`.

## December 11, 2026 · Autonomous development programme (owner away until 19:00)

- **Scope:** owner-approved local autonomous work under the standing limits (no Gemini or paid request, no model or dependency, no infrastructure change, no live restart, no owner-data change). Consolidated report: [AUTONOMOUS_DEVELOPMENT_2026-12-11.md](AUTONOMOUS_DEVELOPMENT_2026-12-11.md).
- **Commits:**

  | Commit | Content |
  |---|---|
  | `84b4e31` | Sprint 31 feedback summary |
  | `d5e0c22` | Sprints 27–28 experimental editorial variant, off by default |
  | `1894b56` | Sprint 26 UI, committed after an independent review and fixes |
  | `8ddf478` | INF-014, TST-011, EVL-024 fixes; INF-015 opt-in render-first |
  | docs commit | Roadmap, status, work log, Sprint 30 report, consolidated report |

- **Verified in the dev copy (8020/3020):**
  - English and Malayalam MP4 exports: duration matches the cut, 1080×1920, both streams start at 0, captions, automatic framing, no black frames, sources unchanged.
  - Cancel and retry.
  - Worker crash recovery: an orphan was found and fixed (INF-014).
  - Sprint 31 persistence across an API restart.
- **TST-011 root cause:** a poster request raised for a project deleted mid-request, which reset the proxy's keep-alive connection, so the dashboard's next request failed with `ECONNRESET`. Fixed without changing the assertion.
- **Cleanup (owner approved):** 21 unreferenced failed browser sandboxes removed from `storage/regression`, 4.0 GB recovered (free space 46.6 → 50.6 GB). 12 kept: 11 cited in docs or validation logs, and 1 active. The list is in `storage/validation/autonomous/cleanup/`.
- **Release backup verified, unmodified:** 1,194 of 1,194 manifest hashes match, 9 SQLite copies pass `integrity_check`, and `.env` is mode 600.
- **Tests:** unit 627/627; browser 193/193; tsc clean. The final integrated run is recorded in the report.
- **Later the same afternoon:**
  - System panel (UIX-054, `63125d9`).
  - Sprint 30 refused batched decoding (`153d0b6`); owner decision: keep the English settings and do not trade accuracy for speed.
  - UIX-053: export status separated from project status.
  - UIX-055: Show in Finder for exports; failed and cancelled exports labelled; the earlier MP4 is kept.
  - INF-017: backup registry, `studio.backup verify`, last verified backup in the panel.
  - A browser check that review keys typed in the rejection note decide nothing.
  - Rollout and rollback plan in the report.
- **Final independent review (INF-018, `3e543f7`):** six defects confirmed and fixed with tests that fail on the old behaviour: start-up cleanup now ends only orphaned `python -m engine` stage commands (and their children); cross-site GETs to `/api/youtube/language` and `/api/system` refused; System refresh at most once per 10 s, one walk at a time, database check cached; snapshots staged as `.part` and published when complete; `compare` accepts a folder; the panel keeps the newest good backup aged from when it was taken. Unit 651/651 (`unit-final6.log`); browser 194/194 checks in 14 suites, sandbox provider usage none, 0 YouTube seconds (`browser-final6.log`). Dev API and worker on 8020 restarted; live Studio untouched.
- **Dev Studio would not load (INF-019, owner report 18:10):** the dev web server (3020, started 17:36) kept running while `serve.sh build` replaced `.next-dev26` at 17:51; the restart attempt then failed with EADDRINUSE, so the old server sent HTML naming chunks the rebuild had deleted (`/_next/static/chunks/1dj_mtfq00trr.js` answered 500) and the page showed "This page couldn't load". Fixed by stopping the dev web, rebuilding `.next-dev26` at the candidate and restarting it; `serve.sh build` now refuses while 3020 is listening. Verified in headed Chrome with a fresh profile: dashboard, project, editor and Settings › System render, 0 console errors, 0 failed requests. Dev API and worker already ran the candidate code (no code diff to `3e543f7`). Live 3011/8010 untouched. Release candidate unchanged.
- **Proposed release:** [RELEASE_v0.1.1-rc.md](RELEASE_v0.1.1-rc.md), candidate `3e543f7`, not tagged (owner approval needed for the tag and the rollout).
- **Provider usage:** none (no Gemini request; sandbox provider usage `[]`, 0 YouTube seconds). Live Studio (8010/3011, `dc15cbc`) not restarted.

## December 11, 2026 · Sprint 26: professional UI/UX refinement (committed `1894b56`)

- **Tasks:** UIX-043 to UIX-051 added (P2, M1); UIX-042 built (owner approved). All in progress: sandbox verified, not live, not committed. The owner will review and commit.
- **Isolation:** dev copy of the owner data under `storage/dev/sprint26`, API 8020 and web 3020 (`serve.sh`, own build folder `.next-dev26`). Ports 8010/3011, `storage/studio` and `apps/web/.next` untouched; no restart of the live Studio. No change under `engine/`; no selection, model or dependency change.
- **Audit:** [UI_AUDIT_SPRINT26.md](UI_AUDIT_SPRINT26.md); before and after screenshots at 1280, 1440 and 1920, light and dark, in `storage/validation/sprint26/{before,after}/` (not in Git).
- **Built:** Find clips panel (Fast offline, Smart offline with its language reason, Gemini-assisted with its consent dialogs and the reason when not configured, Experimental local AI under Advanced), each badged "On this Mac" or "Sends … to Google Gemini"; Create project as the primary, "Create & analyse with Gemini" secondary; review from the preview with A, R, E, ↑ ↓, Esc, filters, opt-in auto-advance (remembered), reasons, source times and checker notes; dashboard search, sort, filters, totals and marked development checks (`clipCounts` gains `undecided` and `rejected`); fill-height editor with resizable rail and inspector, timeline zoom buttons and ticks that follow the zoom, m:ss time fields, framing under Layout › Advanced framing, cue times from the playhead.
- **UIX-042:** `GET /api/youtube/language`: saved download evidence first, otherwise one yt-dlp metadata lookup without media (`download=False`; about six HTTP requests and format resolution even with `process=False`, measured by the reviewer), one at a time across Studio, a 15 s deadline, confident answers cached (hashed file name, ID checked), weak or empty answers for 6 hours, failures remembered (bounded) and not retried in the run; the form asks once per video and only shows a suggestion. `CLIPR_LANGUAGE_LOOKUP=0` turns it off (set in the browser sandbox). Not done: reuse by the download (needs `engine/download.py`) and a live YouTube check.
- **Tests:** `npx tsc --noEmit` clean; `serve.sh build` ok; browser regression 193 of 193 (provider 6, download 3, language 7, smoke 6, timeline 14, history 33, shortcuts 29, captions 11, workspace 35, export 13, transcript 11, visual 3, polish 8, decisions 14), with new checks for panel resizing, review keys, fast review and the dashboard; tests updated for text time fields and the new panel, none removed. Unit: 622 run, 9 failures, all in another session's untracked `tests/test_editorial_experimental.py` (its engine work in progress); `tests.test_language` and `tests.test_ui_backend` pass, including 2 new UIX-042 tests.
- **Review fixes (same day, independent review):** UIX-042 lookup limited (one at a time, 15 s deadline, bounded failure memory, cache by hashed name with the ID checked, non-object JSON a miss, weak answers 6 h); cue time fields fit the default inspector; remembered panel widths fitted to the window (preview at least 360 px, re-fitted on resize; Home and End on the handles); ↑ ↓ act only while a clip is previewed; A, R and E ignored on buttons, disclosures, links, media and widgets and while a menu is open, where Esc closes the menu; development checks only for known prefixes (`[Sprint N…]`, `[Internal evaluation]`, `[Dev…]`, `[Check…]`, `[Test…]`); nits (suggestion reused for an earlier URL, Find clips panel no longer pinned open after clips arrive, checkbox wording, chip contrast, "1:75" rejected, dead branch and duplicate rule removed). Not done: clamping time fields on blur (the timeline suites require invalid entries to be blocked at Save, not silently corrected). `studio/feedback_summary.py` still treats any "[" title as development (not changed here; it is outside this sprint).
- **Provider usage:** none. Sandbox provider usage `[]`, 0 YouTube seconds; no Gemini request; the UIX-042 lookup is mocked in unit tests and off in the sandbox.

## December 11, 2026 · Release v0.1.0-mvp (owner decision)

- **EVL-022 decisions:** read twice from the live database and the API log. All 5 clips were still pending, with no feedback and no render job; the project was opened once, and no decision request was made or failed.
  - Asked the owner, who chose to release with EVL-022 open.
  - Nothing was inferred or recorded as a rating.
- **Owner decisions:** the Kochi vlog counts as the Malayalam acceptance evidence; the owner restart requirement is waived.
- **Checks:** database integrity ok, no foreign-key errors, queue idle; the launcher checks pass (ports in use only because Studio runs).
- **Release backup** in `~/CliprBackups/v0.1.0-mvp-20261211` (mode 700):
  - database snapshot;
  - Studio files;
  - 8 AI databases copied with `.backup`;
  - models, 8.8 GB;
  - transcripts;
  - `.env` (mode 600).
  - Verification: `MANIFEST.sha256`, 1,184 files and 10.57 GB compared with 0 mismatches; every database copy passes its integrity check; `compare` same.
- **Roadmap:**
  - 16 implemented tasks closed with their evidence, and EVL-013 closed with the release decision;
  - CAP-016, CAP-017, RFM-010, UIX-015, UIX-035 and EDT-034 kept open (owner acceptance, export or EVL-022 still needed);
  - the 16 incomplete tasks kept post-MVP;
  - counts 247 tasks, 100 completed, 147 open.
- **Written:** `docs/RELEASE_v0.1.0-mvp.md`; README release section; MVP guide (daily workflow, restore from the release backup, English status); Sprint 25 checklist.
- **No code change,** no restart, no Gemini request; provider ledger unchanged (20 calls).
- **Tag:** `v0.1.0-mvp` on the release documentation commit, whose code is identical to `dc15cbc`.

## December 11, 2026 · EVL-022 run on The Linux Foundation interview (owner approved)

- **Licence:** CC BY, as read from the public watch page. The attribution requirement is recorded in `storage/validation/evl022/licence.txt`.
- **Source check:** frames and audio show no music intro; the host speaks from 1.3 s. It is a remote interview with both speakers visible, in split and framed windows. The talk ends with the closing thanks at 1696.6 s.
- **Normal workflow through the Studio API, the same calls the form makes:**
  - oEmbed preflight;
  - Create project (English, Podcast, 5 clips, 15–60 s, Minimal captions);
  - 480p download;
  - Smart offline with the confirmation's payload.
- **Timing and memory:** the download took 32.7 s and Smart offline 298.7 s (transcript 290.4 s, editorial 8.3 s). Peak memory was 1.69 GB during transcription and 1.07 GB during the editorial stage.
- **Results:**
  - 46 stories, 10 passed, 5 recommended (4/0/1 by third);
  - 15 stories held back, mostly because the ending was not established (12);
  - all clips pending, with Automatic layout and Minimal captions.
- **Preservation:** other projects untouched (9 projects and 44 clips now, from 8 and 39); source hash recorded; no provider call (ledger 20 before and after).
- **Observations:**
  - clip 2 is the closing thanks (EDT-038 added);
  - clip 1 ends on a set-up (EDT-035 pattern).
  - No rule change.
- **Roadmap:** EVL-022 in progress; counts 247 tasks, 164 open.

## December 11, 2026 · Sprint 25: final MVP acceptance preparation

- **Rollout:** sprint 24 rollout accepted; `dc15cbc` stays live. No restart, no code change, no Gemini request, no model or dependency.
- **EVL-022 source search:**
  - A research agent searched the web for CC BY or public-domain English video podcasts of 15–30 minutes.
  - I confirmed the recommended one with one read of its public watch page: licence "Creative Commons Attribution license (reuse allowed)", The Linux Foundation, 1699 s, published May 16, 2025, English automatic captions.
  - Two alternatives are recorded, checked by the agent only.
  - Nothing was downloaded; waiting for owner approval.
- **Verification on the live code:**
  - unit tests 590/590 (`storage/validation/sprint25/unit.log`); browser 189/189, sandbox provider usage `[]` (`storage/validation/sprint25/browser.log`);
  - live job table read-only: downloads, transcripts, Smart offline and renders completed;
  - live logs: no error since the restart (the connection-refused lines are from startup order; the database-lock traceback is from December 9);
  - 59 GB free.
- **Found while writing the guide:** **Create & analyse** queues the Gemini analysis after a confirmation, so the guide and EVL-022 use **Create project**.
- **Readiness classification:** 101 open M0/M1 tasks. A script checked that each one appears in exactly one group.
- **Written:**
  - `docs/MVP_GUIDE.md`: daily use, recommended settings, known limitations, backup with `studio.backup`, database restore that moves the old `-wal` and `-shm` aside, rollback to `52c19a7` (schema unchanged);
  - `docs/SPRINT_25.md`: proposal, readiness, classification, checklist.
- **Roadmap:**
  - EVL-013 in progress;
  - EDT-037 added (P3, M3, deferred);
  - owner decisions recorded;
  - counts 246 tasks, 163 open.
- **Review fixes (same day, independent review):** UIX-042 lookup limited (one at a time, 15 s deadline, bounded failure memory, cache by hashed name with the ID checked, non-object JSON a miss, weak answers 6 h); cue time fields fit the default inspector; remembered panel widths fitted to the window (preview at least 360 px, re-fitted on resize; Home and End on the handles); ↑ ↓ act only while a clip is previewed; A, R and E ignored on buttons, disclosures, links, media and widgets and while a menu is open, where Esc closes the menu; development checks only for known prefixes (`[Sprint N…]`, `[Internal evaluation]`, `[Dev…]`, `[Check…]`, `[Test…]`); nits (suggestion reused for an earlier URL, Find clips panel no longer pinned open after clips arrive, checkbox wording, chip contrast, "1:75" rejected, dead branch and duplicate rule removed). Not done: clamping time fields on blur (the timeline suites require invalid entries to be blocked at Save, not silently corrected). `studio/feedback_summary.py` still treats any "[" title as development (not changed here; it is outside this sprint).
- **Provider usage:** none.

## December 11, 2026 · Sprint 24 rollout onto `dc15cbc` (owner approved)

- **Before the stop:**
  - queue idle;
  - database snapshot (integrity ok), 133 file hashes, 34 clip rows saved.
- **Stop:** graceful through the launcher ("Clipr Studio stopped"), no process left.
- **Backup after shutdown:** identical to the snapshot.
- **Start on `dc15cbc`:**
  - database unchanged, integrity ok, clips identical;
  - only the 4 Studio logs changed.
- **Provider usage:** 20 calls in the ledger before and after; the last one is from before the stop.
- **Live check:**
  - labelled project `792ad1c8…` made from a copy of the NASA subtitle file (first 3590 s);
  - Hindi refused with the language named; corrected to English through the control;
  - English smart offline completed through the UI confirmation: 5 of 5 recommended, 53 stories, 50 pass, captions on every clip;
  - Kochi and NASA offered;
  - form: English on first use, then the remembered Malayalam; the Kochi URL showed the Malayalam suggestion without changing the choice (the page's existing oEmbed preflight).
  - The first script timed out on a card title, so the remaining steps were rerun (`live-check-2.mjs`).
- **Finding, EDT-036:** the subtitle path is much more lenient than the word-timed path, and two picks are introductions. The cause is not established. Not tuned, per the owner's decision.
- **Conflict banner:** not exercised live, because no live project has a conflict.
- **Owner decisions recorded:**
  - UIX-042 approved (to build after acceptance testing);
  - LFA-014 added (English transcription speed, post-MVP);
  - EDT-035 pending;
  - no further NASA tuning;
  - EVL-022 prepared.
- **Code:** no changes made.

## December 11, 2026 · Sprint 24: English smart offline support and language usability

- **EVL-020 closed:** the owner approved both smart offline clips on the Kochi vlog, checked in the database: 38.79–91.3 s and 151.138–182.908 s, bounds unchanged, not exported. Recorded as 2 of 2 on one source, with no reliability claim. The earlier English-language analysis clip is excluded.
- **EDT-034 (in progress, not live):**
  - New `engine/editorial_english.py`: English phrases, endings and context. `candidate_fusion.rules_for` chooses the rules by the requested language, and the phrase list carries them into `editorial_refine.ending` and `editorial_refine.context`.
  - Shared fusion, hook, payoff, refinement and ranking are untouched.
  - `studio/api.py` adds English to `SMART_LANGUAGES`; `studio/worker.py` builds smart offline captions from the same phrases.
- **Validation:**
  - Source: NASA HWHAP 418 (existing fixture, hash verified), wrapped into MOV without re-encoding.
  - New local Whisper transcript: 664.7 s, 1.78 GB.
  - Results: English rules 22 of 55 pass and 5 picks; Malayalam rules 0. Fusion took 14.6 s.
  - The first run picked credits, intro and pleasantries, so the `show-housekeeping` cue was added. This is development evidence.
- **Malayalam preserved:** the Kochi frozen run is identical apart from run IDs and timings, and the source hash is unchanged.
- **UIX-038–UIX-041:** built by a sub-agent in a worktree and cherry-picked as `f93b6f9`; sandbox verified.
- **Tests:**
  - unit 590/590 (14 new English rule tests, an English Studio smart offline test, Hindi refusals);
  - TypeScript clean;
  - browser 189/189;
  - sandbox provider usage `[]`, 0 YouTube seconds.
- **Provider usage:** no request made, before or after.
- **Roadmap:**
  - EVL-020 completed;
  - EDT-034 and UIX-038–UIX-041 in progress;
  - EVL-022, EDT-035 and UIX-042 added;
  - counts 243 tasks, 160 open; the table's pending total was corrected from 70 to 71.
- **Not done:** no restart; the live Studio stays on `52c19a7`. Stopped for the rollout approval.

## December 11, 2026 · Kochi vlog language fix and EVL-020 run (owner approved)

- **Root cause:** the project was created with the English default although the metadata shows Malayalam (uploader, original captions). The explicit choice was kept, so smart offline correctly refused it. The conflict showed only in Source assets.
- **Fix:** with owner approval, the language was corrected to Malayalam through the existing control. The source and the earlier clip are kept; nothing was downloaded again.
- **Roadmap:** UIX-038–UIX-041 added.
- **EVL-020:**
  - fresh Malayalam transcript;
  - smart offline job: 2 of 5 clips (38.8–91.3 s, 151.1–182.9 s);
  - frozen fusion at 60 and 90 s gives the same 2 clips; 1.5 s, 0.85 GB;
  - the English-language analysis is excluded;
  - owner feedback pending through normal use.
- **Preserved:**
  - source checksum unchanged;
  - only the project's language and 2 new clips changed in the database;
  - integrity ok.
- **Evidence:** `storage/validation/evl020/`, `storage/validation/sprint23/kochi-language/`.
- **Review fixes (same day, independent review):** UIX-042 lookup limited (one at a time, 15 s deadline, bounded failure memory, cache by hashed name with the ID checked, non-object JSON a miss, weak answers 6 h); cue time fields fit the default inspector; remembered panel widths fitted to the window (preview at least 360 px, re-fitted on resize; Home and End on the handles); ↑ ↓ act only while a clip is previewed; A, R and E ignored on buttons, disclosures, links, media and widgets and while a menu is open, where Esc closes the menu; development checks only for known prefixes (`[Sprint N…]`, `[Internal evaluation]`, `[Dev…]`, `[Check…]`, `[Test…]`); nits (suggestion reused for an earlier URL, Find clips panel no longer pinned open after clips arrive, checkbox wording, chip contrast, "1:75" rejected, dead branch and duplicate rule removed). Not done: clamping time fields on blur (the timeline suites require invalid entries to be blocked at Save, not silently corrected). `studio/feedback_summary.py` still treats any "[" title as development (not changed here; it is outside this sprint).
- **Provider usage:** none. No restart, no rule change.


## December 11, 2026 · Activation of `52c19a7`: smart offline, Most Replayed, diagnostics (owner approved)

- **Scope:**
  - activated smart offline (opt-in), Most Replayed preservation and nominations, report-only diagnostics and the feedback summary;
  - density-v1 stays the offline default;
  - no editorial rule change.
- **Restart:**
  - the queue was idle; snapshot taken;
  - graceful stop ("Clipr Studio stopped"), with no process left;
  - the database after shutdown was identical (10 tables, integrity ok);
  - started on `52c19a7` with request limit 3, web interface rebuilt.
- **Preserved:**
  - all 10 tables identical after the start;
  - 31 clips unchanged;
  - 82 owner files hash OK;
  - jobs 24 before and after the checks.
- **Live checks** (read-only):
  - smart offline is enabled on both Malayalam projects, and its confirmation shows and cancels;
  - on English projects the button is disabled, and the API refuses with 409 on both;
  - the density-v1 offline action is unchanged;
  - the existing sources have no heatmap and their projects load normally;
  - no download, so no metadata request;
  - the feedback summary ran read-only;
  - no page exceptions.
- **Owner decisions:**
  - EVL-020 will use a fresh Malayalam vlog supplied through normal Studio use, compared on the frozen engines before any rule change;
  - feedback comes from normal approvals, rejections, edits and exports, with no review pack;
  - EDT-034 comes next after EVL-020, for English podcasts.
- **Evidence:** `storage/validation/sprint23/restart-52c19a7/`.
- **Review fixes (same day, independent review):** UIX-042 lookup limited (one at a time, 15 s deadline, bounded failure memory, cache by hashed name with the ID checked, non-object JSON a miss, weak answers 6 h); cue time fields fit the default inspector; remembered panel widths fitted to the window (preview at least 360 px, re-fitted on resize; Home and End on the handles); ↑ ↓ act only while a clip is previewed; A, R and E ignored on buttons, disclosures, links, media and widgets and while a menu is open, where Esc closes the menu; development checks only for known prefixes (`[Sprint N…]`, `[Internal evaluation]`, `[Dev…]`, `[Check…]`, `[Test…]`); nits (suggestion reused for an earlier URL, Find clips panel no longer pinned open after clips arrive, checkbox wording, chip contrast, "1:75" rejected, dead branch and duplicate rule removed). Not done: clamping time fields on blur (the timeline suites require invalid entries to be blocked at Save, not silently corrected). `studio/feedback_summary.py` still treats any "[" title as development (not changed here; it is outside this sprint).
- **Provider usage:** none. No model.


## December 11, 2026 · Sprint 23: replay nominations, structural diagnostics and smart offline (owner approved)

- **Scope:** EVL-021 ratings; EVD-035 and EDT-033 as approved; smart offline as an opt-in; feedback from normal use; frozen baseline for EVL-020. No new model, Gemini request, dependency, broad benchmark, infrastructure change or restart.
- **Ratings (EVL-021, completed):**
  - worth 4.33/5, first 3 s 3.67/5, understood alone 5/6, finished 5/6;
  - clip 9's moment rated 5/5 at 49 s and at 69.7 s;
  - the same end time was judged unfinished from an earlier start.
  - Sheet `storage/validation/sprint22/owner-ratings-sprint22-blind.json`.
- **Frozen baseline:** the three Sprint 22 engines are byte-identical to `8aad11c`. Fusion with defaults gives a result identical to `fusion-60.json`. Manifest at `storage/validation/evd035/frozen-baseline.json`.
- **EVD-035 (offline and sandbox verified):**
  - `engine/replay.py` keeps the heatmap from the download's own metadata, still two calls, and validates it;
  - it is stored with provenance; a missing heatmap is normal;
  - peaks become fusion nominations with no score or credit;
  - the worker stores the record revalidated and passes it to smart offline.
  - Paalukachal: same five picks, two marked as replayed, no replay-only pick.
- **EDT-033 (offline verified, report-only):**
  - `engine/structure.py` has four checks;
  - the "കൊണ്ട്" bug is fixed;
  - on 16 rated clips there is 1 flag, on an owner 5/5 clip, recorded as a disagreement; no separation.
- **Smart offline:** an opt-in Studio selector (`smart`) and a menu action for Malayalam and mixed projects. English endings are not read: EDT-034 added.
- **Feedback:** `python -m studio.feedback_summary` (read-only). Live: density-v1 4 approved and 9 rejected, no reasons given.
- **EVL-020:** pending; no fresh vlog supplied.
- **Tests:** backend 572/572; TypeScript clean; browser 187/187 in 14 suites. The new language check first failed on its own test data (a title prefix, then an English project without clips); it was fixed and the suite re-run 5/5. Logs: `storage/validation/evd035/`.
- **Provider usage:** none before or after.
- **Commits:** `3d19f64` (engine), plus the Studio and documentation commits that follow it. [SPRINT_23.md](SPRINT_23.md)


## December 11, 2026 · Hook and engagement detection research

- **Scope:** research only. Four external projects were checked by parallel research agents (repositories, model cards, papers); the yt-dlp heatmap was checked locally. No model downloaded, nothing installed, no Gemini call, no production code changed, EVL-020 untouched.
- **Heatmap:**
  - yt-dlp 2026.12.06 returns `heatmap` in the metadata `engine/download.py` already fetches but discards; none of our saved metadata has it.
  - One metadata-only request per existing project video (2–3 s each, no media): Paalukachal and Singapore have 100 markers; the fitness vlog (33k views) has none.
  - Diagnostic on 20 decided Paalukachal clips: no separation. Kept at `storage/validation/heatmap-research/`.
- **Verdicts:** Most Replayed recommended as an optional fusion proposal source (EVD-035); Reel Runbook ideas only (EDT-033); Acliptic evaluation only for English (no licence, deletes Malayalam); SnapUGC rejected (CUDA-era stack, no licence, ignores speech); Lighthouse rejected for now (unchanged since our pin).
- **Tasks:** EVD-035 and EDT-033 added (pending).
- **Review fixes (same day, independent review):** UIX-042 lookup limited (one at a time, 15 s deadline, bounded failure memory, cache by hashed name with the ID checked, non-object JSON a miss, weak answers 6 h); cue time fields fit the default inspector; remembered panel widths fitted to the window (preview at least 360 px, re-fitted on resize; Home and End on the handles); ↑ ↓ act only while a clip is previewed; A, R and E ignored on buttons, disclosures, links, media and widgets and while a menu is open, where Esc closes the menu; development checks only for known prefixes (`[Sprint N…]`, `[Internal evaluation]`, `[Dev…]`, `[Check…]`, `[Test…]`); nits (suggestion reused for an earlier URL, Find clips panel no longer pinned open after clips arrive, checkbox wording, chip contrast, "1:75" rejected, dead branch and duplicate rule removed). Not done: clamping time fields on blur (the timeline suites require invalid entries to be blocked at Save, not silently corrected). `studio/feedback_summary.py` still treats any "[" title as development (not changed here; it is outside this sprint).
- **Provider usage:** none.


## December 11, 2026 · Activation of `ddec42b` (owner approved)

- **Scope:** the app fixes only: UIX-036, UIX-037 and RFM-010. No selector, default or editorial rule change.
- **Restart:**
  - The queue was idle; launcher task stopped gracefully ("Clipr Studio stopped") at 12:52; no process left.
  - Backups before and after shutdown: integrity ok, compare identical (9 tables).
  - Started on `ddec42b` with request limit 3; the web interface was rebuilt. The Gemini start check reads local configuration only.
- **Preserved:**
  - after the start, the 9 original tables are unchanged; only the empty `layout_plans` table was added (by design);
  - 31 clips unchanged (decision, revision, media, timeline, candidate);
  - 55 owner files hash OK; integrity ok.
- **Live checks** (read-only, headless Chrome on the live ports, no decision, edit or export clicked):
  - the fitness vlog card and page read Completed with the quiet note "Gemini analysis unavailable. Existing clips are unaffected.", not Failed and not loud;
  - all 5 decided fitness clips show a collapsed "Checker's notes 1", with no prominent warning;
  - the quick preview requested only `/layout-plan/saved` and showed "Automatic · not calculated" (no plan saved yet);
  - no page exceptions; `layout_plans` still empty and the database unchanged after the check.
- **Owner decisions recorded:** 90 s for experimental evaluation; 60 s production default; story completion preferred over arbitrary duration; shorter alternatives kept where they work; silence alone never a completed thought; both selectors and fusion kept for comparison; rules frozen until EVL-021; EVL-020 unseen.
- **Evidence:** `storage/validation/sprint22/restart-ddec42b/` (snapshots, manifests, `live-check.mjs`, `live-check.json`, screenshots).
- **Provider usage:** none; no model download.


## December 11, 2026 · Sprint 22: editorial refinement and candidate fusion

- **Tasks:**
  - EVL-019: completed (owner blind ratings recorded).
  - EDT-028 (P0), EDT-029, EDT-030: added, in progress (offline, evaluation only).
  - EVL-021: added, blocked on owner ratings.
  - EDT-031, EDT-032: added, pending.
  - RFM-010: in progress (sandbox, not live).
  - EDT-022, EDT-024: notes added.
- **Owner evidence:** sheet `rating-sheet-filled.json` (reviewer vs, December 11), kept at `storage/validation/sprint22/owner-ratings-sprint21-blind.json`. A 3.6/4.2/5 of 5/4 of 5; B 2.6/3.6/2 of 5/2 of 5. Clip 9 5/5 but ends mid-dialogue. The 174 s baseline clip, rejected before, was rated 5/5.
- **Clip 9 diagnosis:** the original end is followed by a bridging phrase. The payoff ("…ഹണി … ഞാൻ കരഞ്ഞു") ends at 2518.85 s, then an answer and 3.5 s of untranscribed sound. 69.7 s whole; no clean 60 s version by the rules.
- **Built:**
  - `engine/editorial_refine.py`: spelling-tolerant Malayalam keys, sentence-form ending cues, reaction tail, audio quiet share, context gate, refinement order.
  - `engine/candidate_fusion.py`: density-v1 in-process without a stage store, plus the editorial-v1 pool. 140 proposals, 69 stories, 23 pass, 5 picks. Cached audio evidence: `storage/validation/sprint22/loudness.npy`, `reaction-events.json`.
- **RFM-010** (commit `af3dcfa`, delegated agent in a worktree, reviewed and cherry-picked): saved layout plans in a new `layout_plans` table and a read-only `/layout-plan/saved` endpoint.
- **Blind pack:** `storage/validation/sprint22/blind-review/` (6 clips, seed 22).
- **Timing:** fusion 0.6 s cached, 12.7 s from source, peak 1.10 GB (YAMNet). About 2 minutes with the owner's measured download and transcription, as a sum of parts.
- **Tests:** backend 545/545, TypeScript clean, browser 186/186 in 14 suites (sandbox provider usage none).
- **Provider usage:** none before or after; no Gemini request, no model download, no Gemma or Qwen run.
- **Not done:** no live restart; no production default changed; no owner project, clip, decision or export modified; source SHA-256 unchanged.


## December 10, 2026 · Sprint 21: local editorial intelligence

- **Tasks:**
  - EVL-018: added, completed.
  - EDT-025 (P0), EDT-026, EDT-027, UIX-036, UIX-037: added, in progress.
  - EDT-022, EDT-024: moved to in progress.
  - RFM-010, EVL-020: added, pending.
  - EVL-019: added, blocked on owner ratings.
- **Owner evidence:** fitness vlog `e26c1d91`, 3 of 5 approved, rejections for weak hooks and bad endings, all from the first 40 %, all with the payoff warning. Decisions only read.
- **Investigation:** the stored job shows full coverage (32 windows, nominations 28/33/34 by third). The cause is per-window score normalisation plus start-time tie-breaks, and Malayalam words split into fragments.
- **Built** (commit `31e8ab0`): `engine/local_discovery.py`, opt-in via selector `editorial` or `engine highlights --editorial`.
  - Phrases cut at token pauses inside rows; caption track at the same phrases.
  - Whole-source single-scale scoring with position-free ties.
  - Opening, ending and drift features; 40-candidate pool; repetition penalty; no forced coverage.
  - Optional loudness and chunked YAMNet reactions.
  - On the vlog: picks 2/2/1 by third; 18.1 s and 1.03 GB with audio, idle M4.
- **Semantic check** (commit `0ec8c0e`, agent): Gemma 3 4B on 25 candidates, 754 s, 3.78 GB peak, yes share 0.10, grounded 0.93. Qwen said yes to everything. Evaluation only.
- **App fixes** (commit `a415661`, agent): provider failure apart from project status; Checker's notes on decided clips. RFM-010 investigated, not implemented.
- **Blind pack:** `storage/validation/sprint21/blind-review/` (10 clips, seed 21).
- **Tests:** backend 523/523, TypeScript clean, browser 185/185 in 14 suites (sandbox provider usage none, 0 YouTube seconds).
- **Provider usage:** none before or after; no Gemini request, no model download.
- **Not done:** live Studio not restarted; no production default changed; no owner project, clip, decision or export modified.

## December 10, 2026 · Activation of `1c8d833` (owner approved)

- **Restart:** the queue was idle. SIGTERM went to the launcher; Studio stopped in 2 s at 20:16:12.
- **Backups:** before and after shutdown, both with integrity ok, compare identical (9 tables). Started on `1c8d833` with request limit 3; the web interface was rebuilt.
- **Preserved:** database identical after the start; 26 clips unchanged (decision, revision, media, timeline, candidate); 14 files hash OK; `141de907` approved with its export.
- **Live checks (read-only):**
  - dashboard Paalukachal "10 clips · 1 approved · 3 exported", with no false review count;
  - header, tabs and list right edges at 1284 px;
  - the approved card offers Reject, Undecide and Export, with no Approve button;
  - the editor caption uses the "Clipr Caption" face and the 69% shadow; CC present.
- **Evidence:** `storage/validation/polish/restart-1c8d833/`.

## December 10, 2026 · UI polish, second pass (UIX-035)

- **Approved by the owner:** four remaining issues, including a targeted backend change for the dashboard count.
- **Dashboard count:** "to review" now counts only undecided clips with review status, matching the clip list. Paalukachal's card no longer says "8 to review". Test added.
- **Width:** header, notices, tabs and lists share 1040 px. Right edges are equal at 1280, 1440 and 1920 on the Clips, Source and Processing tabs; clip cards are 80 px wider than before.
- **Decision buttons:** a card no longer shows the button for its current decision (approved: Reject and Undecide; rejected: Approve and Undecide). Three browser waits updated.
- **Captions over bright footage:** Minimal outline 3 → 4 and shadow 1 → 2, Karaoke shadow 1 → 2, shadow 50% → 69% black.
  - On real Paalukachal frames at 530 s and 650 s (caption-area luma 226 and 205), the ring around the letters goes from luma 103 to 72 and from 90 to 64. The dark frame at 755 s is unchanged.
  - Renders are in `storage/validation/polish/captions/`.
  - Existing exports are untouched; re-exports use the new edge.
- **Preview parity:** a pre-existing gap was found. Preview glyphs were 12–18% wider than the export's, because CSS sizes the em while libass sizes the line height.
  - Caption faces with `size-adjust` fix it: Arial 89.5%, macOS Malayalam fonts 84.7%.
  - Line widths now match within 1 px; the two-line block within 1 px at the bottom and 5–7 px at the top.
  - `tests/test_caption_style_parity.py` pins the template table and shadow colour.
- **Tests:** browser 183/183 (provider usage none); backend 492/492; TypeScript clean; production build ok. Screenshots in both themes at 3 widths: `storage/validation/polish/final-light/`, `final-dark/`.

## December 10, 2026 · Final UI polish (UIX-035)

- **Setup:** an isolated sandbox (ports 8012/3013) on an APFS clone of the latest live backup, assets and jobs. Live Studio not touched or restarted; no owner data changed.
- **Screenshots:** before and after, 1280/1440/1920, in `storage/validation/polish/before/` and `after/`, plus dark at 1440.
- **Review:** an independent review agent found 12 issues; 9 were fixed, plus 4 found directly.
- **Fixes:**
  - Automatic badge shortened to one line, with a tooltip;
  - compact caption status lines, with the timing notice in warning colour; the rebuild description became a tooltip;
  - clip actions sit on the poster's bottom edge; spacing below the history note; clip counts separated;
  - project menu aligned with Analyse; segment numbers aligned; accent stripe on the selected segment;
  - play and pause icons, with an ink-coloured monitor button; CC target 34×28;
  - timeline blocks hide the source time when narrow.
- **Tried and reverted:** two-column Add and Duplicate (clipped at 1280) and a fixed-width number (wrapped the source times).
- **Not fixed:**
  - dashboard "to review" counts rejected clips (API SQL, backend);
  - clip list capped at 960 px;
  - disabled button for the current decision;
  - caption contrast over bright footage (export appearance).
- **Tests:** browser 183/183 in 14 suites (provider usage none); TypeScript clean; production build ok; backend 488/488.
- **Not live:** needs owner approval to activate.

## December 10, 2026 · Activation of `a4b32c5` (owner approved)

- **Restart:** the queue was idle. SIGTERM went to the launcher; Studio stopped in 2 s.
- **Backups:** before and after shutdown, both with integrity ok, compare identical (9 tables). Started on `a4b32c5` with request limit 3.
- **Preserved:** 26 clips, all decisions, 14 files and `141de907`.
- **Live checks (read-only):** labels, Rejected collapsed, CC with no write request, wall notice.
- **Offline checks:**
  - the live NASA long cue renders as 5 screens of at most 118 px;
  - the Automatic default was verified on a deleted database copy.
- **Not done:** no clip created in owner projects; no provider call.
- **Evidence:** `storage/validation/sprint20/restart-a4b32c5/`.

## December 10, 2026 · Sprint 20 · Live rollout and owner usability requests (CAP-017, CAP-018, CAP-019, UIX-031–034, RFM-009, EDT-022–024)

- **Restart (owner approved):**
  - The queue was idle. SIGTERM went to the launcher; its ports closed at 18:42:00.
  - Backups `studio-before.sqlite3` and `studio-after-shutdown.sqlite3` both have integrity ok and compare identical: 5 projects, 26 clips, revision sum 54, 21 jobs.
  - Started on `b0428c1` with request limit 3.
  - Compared with the backup: 8 tables unchanged plus `clip_feedback`; 14 files hash OK.
  - Evidence: `storage/validation/sprint20/activation/`.
- **Legacy caption rebuild (owner decision):**
  - A snapshot was taken first.
  - `rebuild-old` rebuilt `2b23530f`, `69f904d1`, `53eedc03`, `67a8f169`, `14ff163b` and `df788f72`; skipped none.
  - Afterwards: 0 walls; only those 6 clips changed; `141de907` byte-identical; decisions and media unchanged.
  - The read-only live screenshots are in `live/`.
- **Two-line maximum (CAP-018):**
  - `display_screens` splits cues that cannot fit two lines at draw time; the TypeScript port has exact parity.
  - Real renders: 598–1090 px blocks became screens of at most 158 px.
  - No live Paalukachal cue needs it; 5 pending NASA evaluation clips do.
  - A subagent built the split and its parity tests.
- **UIX-033:** Automatic layout for new highlights and story cuts; existing clips untouched; the test render with Automatic passes.
- **UIX-034:** CC button on the preview monitors, local state only. The first version failed axe (accessible name lacked "CC"); fixed.
- **UIX-032:**
  - `recordedAt` and `engineRevision` on new clips. The first version called `git` through `subprocess`, which a test patching `Popen` intercepted; the revision is now read from the Git files.
  - New / Earlier version / Development check tags and a history note.
- **CAP-019:**
  - The approved export (Minimal 60, outline 3, no box) matches its sandbox preview: 15 px on 270 px, same lines and height.
  - No change made; bright-background legibility not measured.
- **Recorded:** EDT-023 (visual payoff, M1) and EDT-024 (topic drift). RFM-009 completed by owner decision.
- **Tests:**
  - backend 488/488;
  - TypeScript clean;
  - browser 183/183 in 14 suites (first run 10 failures from this sprint's changes, all fixed);
  - sandbox provider usage none, 0 YouTube seconds.
- **Provider use:** none before or after; no provider could be called.
- **Commits:** `f24afff`, `92a1a1d`, plus this record. No further restart: sprint 20 code is not live.

## December 10, 2026 · Sprint 19 · Owner acceptance feedback (EVL-017, CAP-017, EDT-021, EDT-022, UIX-031, RFM-009)

- **Owner evaluation (human):** Paalukachal, 1 approved (`141de907`, 50 s, 4 cuts, two-line Minimal captions, Automatic layout) and 9 rejected. Reasons reported: caption placement, endings; not per clip. Snapshot `storage/validation/sprint19/owner-eval/studio-at-feedback.sqlite3` (integrity ok); record `owner-review.json`. Decisions not changed.
- **Captions:**
  - 6 rejected clips hold pre-CAP-016 cues (152–230 characters); the editor preview of `2b23530f` shows a 9-line block.
  - 2 of 116 shaped screens drew three lines in the export renderer; now 0 (`{\q2}` with the shaper's break), extent 112–916 px.
  - Preview in container units with the export's size, margins and break; `caption-lines.ts` parity 0/116.
  - Sandbox: Rebuild old captions rebuilt 6 clips, skipped 0, decisions kept; sandbox export of `2b23530f` all ≤2 lines.
- **Endings:**
  - The offline run reproduced live job `c8c25cb3` exactly, then the rerun after the change compared against it (`storage/validation/sprint19/endings/`).
  - Approved clip cuts unchanged (+0.07 s tail); filler "ഏ" dropped on one; +0.55 s reaction room on two; two mid-sentence endings flagged.
  - EDT-022 recorded for sub-row cuts (pauses of 1.76 s and 3.32 s inside those rows).
  - A first, global version was narrowed because it rebuilt the approved clip differently.
- **UI:** rejection reasons (`clip_feedback` table, separate from the clip), counts, approved clips in place, Needs review for undecided only, Rejected collapsed, Checker's notes, Undecide. A first version moved approved clips to the end; reverted after it broke 3 browser suites.
- **Agents:** an independent review subagent found 10 issues; 9 fixed with tests. A test subagent wrote `tests/browser/decisions.mjs` and ran the full regression.
- **Tests:** 482/482 backend; TypeScript clean; browser 181/181 in 14 suites; sandbox provider usage none, 0 YouTube seconds.
- **Provider usage:** none before or after. No Gemini request, no model download, approved export untouched, no production default changed.
- **Live Studio:** not restarted or written to (still `262a032`). Sandbox (8012/3013, copy of live data) stopped after verification.

## December 10, 2026 · Sprint 18 · Final activation and acceptance testing (UIX-022, UIX-025–030)

- **Restart (approved):** queue idle; SIGTERM to launcher 26399, stopped in 2 s; snapshot `storage/validation/sprint18/activation/studio-before.sqlite3` (integrity ok, 4 projects, 16 clips, revision sum 31, 16 jobs) and `assets-before.sha256` (5 files); started `CLIPR_STUDIO_HIGHLIGHT_REQUESTS=3 ./start.sh --no-open` on `262a032`; `studio.backup compare` same, 8 tables; API and web 200, worker PID 35639 active.
- **Live acceptance** (`tests/ui_workflow.mjs`, `95e2030`, `CLIPR_LIVE_ACCEPTANCE=1`, project "[Sprint 18 acceptance check] 2026-12-10T11:36"):
  - download 0 → 5 % → cancelled → retried → 17.2 % → 49.5 % with MB/s and time left;
  - source 15:57, 84.3 MB;
  - visual moment and clip with captions;
  - offline analysis 10 cards (8 review);
  - Rebuild captions "Story · 4 segments";
  - split canvas;
  - Automatic plan "Blurred background…";
  - export 7 % → cancelled → 23.7 % → 1080 × 1920, 56.1 s;
  - no page errors.

  Screenshots in `storage/validation/sprint18/live/`.
- **Data after:** integrity ok; 5 asset hashes OK; 14 of 16 owner clips byte-identical. `7812a008` and `10525240` (Paalukachal) went approved → rejected through two PATCH requests from a browser session after the restart and before the acceptance run (API log). Reported to the owner, not reverted.
- **Fixes:** UIX-029 (`automatic_framing`, read-only `layout-plan` endpoint, not-calculated badge and Preview button; commits `e514a4e`, `215b149`, `262a032`) and UIX-030 (decimal MB), both live verified. UIX-022 tabs reviewed and kept; renaming and a Captions-tab timing note not done (owner decision).
- **Tests:** 460/460 backend; TypeScript clean; browser 172/172 in 13 suites (polish 5/5); sandbox provider usage none, 0 YouTube seconds.
- **Provider usage:** none before or after; no Gemini request, model, benchmark or Instabox.
- **Sandbox** on 8012/3013 stopped; live processes untouched after the restart.
- **Docs:** [SPRINT_18.md](SPRINT_18.md), [OWNER_ACCEPTANCE_GUIDE.md](OWNER_ACCEPTANCE_GUIDE.md), roadmap, UI backlog, release plan, project status.

## December 10, 2026 · Sprint 17 · Final UI refinement and release stabilisation (UIX-016–030, RFM-008)

- **Restart (approved once):** `studio.backup check` idle → SIGTERM to launcher PID 17413 (stopped in 2 s) → snapshot `storage/validation/sprint17/activation/studio-before.sqlite3` (integrity ok, 4 projects, 16 clips) → `CLIPR_STUDIO_HIGHLIGHT_REQUESTS=3 ./start.sh --no-open` on `fa008eb` → `studio.backup compare`: same, 8 tables.
- **Live checks (read-only):** Paalukachal source player 854 × 480, 80.4 MB, played 2.45 s, seeked to 15:37 (`storage/validation/sprint17/live/`). Split sample `e3378f07` revision 3 rendered to `storage/validation/sprint17/split/` with the worker's command: captions on the seam in the split shot, both faces clear (`compare.jpg`). The owner's export was not replaced. Test Studio stopped afterwards; restarted later for development on the sprint 16 data copy.
- **UIX-025:** `engine.download --progress` (exact format sizes only); worker detail "Downloaded: X of Y MiB"; `job_progress` parses it.
- **UIX-026:** `engine.media.progress_arguments` adds `-progress` when `CLIPR_RENDER_PROGRESS` is set; worker `render_progress` reads `out_time_us`.
- **UIX-027:** `SplitPreview` canvas in both editors; story editor split sliders.
- **UIX-022:** Rebuild captions moved into the editor.
- **UIX-028:** one marking form.
- **UIX-023:** skeleton and empty states.
- **UIX-021:** collapsible concerns.
- **UIX-024:** toolbar and shortcuts panel under 900 px; workspace suite sizes 768 × 1024 and 1024 × 768.
- **Position fact:** uses the file's length.
- **Workflow** (`tests/ui_workflow.mjs`, test Studio, Paalukachal `Hd0DQzywopU`):
  - download cancelled at 5 %, retry finished in 25 s;
  - played and seeked; visual moment marked;
  - offline rules with clip building: 9 cards, 8 for review, 0 scores;
  - edited and approved;
  - export cancelled at 23 %, re-export 1080 × 1920, 56.1 s, in 14 s;
  - no page errors. Evidence `storage/validation/sprint17/workflow/`.
- **Screenshots:** `storage/validation/sprint17/screens/` (`after-dark`, `after-light`, `after-small`, `mid`, `compare`). No overflow at 768–1920 px.
- **Regression fixes:** a story-editor focus test now reads the segment name from the inspector heading's span. The shortcuts popup is left-aligned under 900 px. The polish test's escaped regex is fixed.
- **Verification:** 459/459 backend tests; TypeScript clean; browser 171/171 in 13 suites in one run on the final tree with the isolated production build, sandbox provider usage none.
- **Provider usage:** none (no Gemini request; test Studio provider usage empty, 0 YouTube seconds).
- **Not done:** sprint 17 live (needs approval); UIX-022 tab regrouping; UIX-029 and UIX-030 added.
- **Next:** owner review of [SPRINT_17.md](SPRINT_17.md); approval for an idle restart onto the sprint 17 build.

## December 10, 2026 · Sprint 16 · Frontend polish and UX (UIX-016–028, RFM-008, PRV-012)

- **Approval used:** one Gemini capability check (15:23 IST): 503 ServerError, 0 tokens used, 2,000 reserved; no retry; the 3 NASA requests not sent. Ledger 17→18 calls, 40,349 input and 803 output tokens unchanged, reserved 662,404→664,404; 0 YouTube seconds. Evidence `storage/validation/sprint16/gemini/`.
- **Backend for the UI:** `studio.store.job_progress` (stages, elapsed, parts and percentage, staged bytes and MB/s, estimate after two parts, reused parts); project summary `clipCounts`, `updated`, `activeJob`; detail `sourceFile`; `POST /api/projects/{id}/source/reveal` (list arguments, Windows `explorer /select,`); `GET /api/clips/{id}/poster` (cached first-cut frame). Engine caption placement `seam` for split layouts without a chosen position. `tests/test_ui_backend.py`, `tests/test_split_captions.py`.
- **Frontend:** source player and facts, marking, Show file, 480p default; `JobProgress` with a running-jobs strip; one control height; project cards; clip cards without AI scores, with posters, method, source span, estimated-timing tag and concern chips; Needs review section; plain layout choices with hints; blurred-background preview in the highlight editor; split caption preview on the seam.
- **Audit:** `tests/ui_screens.mjs` (read-only; live clips unchanged, 16 clips, revision sum 24). Screenshots in `storage/validation/sprint16/screens/` (`before2`, `after`, `compare`).
- **Workflow:** `tests/ui_workflow.mjs` in the sandbox (ports 8012/3013): YouTube `Hd0DQzywopU` downloaded at 480p (80.4 MB, 30 s), played and seeked, moment marked, offline analysis with clip building (9 cards, 8 for review, cached transcript), layout edited, approved, exported 1080 × 1920 56.1 s. Fresh transcript progress on the Singapore copy: 25 %, 50 % with estimate, done in 16 s. Evidence `storage/validation/sprint16/workflow/` and `progress/`.
- **Regression fixes:** smoke reads the kind as the first meta span; shortcuts select test no longer assumes the first option; the project menu keeps itself open for Delete so focus returns; project cards drop an aria-label that hid their text (axe label-content-name-mismatch); the polish progress test accepts a failed transcript job where the regression sandbox has no recogniser. The first full run was on an older build; earlier reruns used the system Python 3.9 by mistake and are discarded.
- **Verification:** 453/453 backend tests (`.venv`); TypeScript clean; browser 171/171 in 13 suites with the isolated production build (shortcuts 29/29 rerun alone after a test fix), sandbox provider usage none.
- **Not done:** live restart (needs approval); UIX-022 tab regrouping, UIX-023 skeletons, UIX-024 small widths, UIX-025–028.
- **Next:** owner review of [SPRINT_16.md](SPRINT_16.md); approval for an idle restart onto the sprint 16 build.

## December 10, 2026 · Sprint 15 · Final backend fixes and live validation (CAP-016, RFM-008, PRV-012, EVD-029, UIX-016–024)

- **Approvals used:** one idle restart; one Gemini capability check. **Not used:** the 3 NASA highlight requests, because the check failed. [SPRINT_15.md](SPRINT_15.md)
- **CAP-016:** `POST /api/clips/{id}/captions` rebuilds captioned segments from the cached transcript; it refuses edited captions (409) unless `replaceEdited` is set; screens carry `estimated` or `recognised` timing; the editor has Rebuild captions and an estimated-timing hint. `tests/test_caption_regeneration.py`. Commit `867ca27`.
- **RFM-008:** story cuts get the group plan; with no safe crop, automatic layout uses `fit` (blurred whole picture); `MIN_CROP_SECONDS = 2.5`; crop-position slider; `tests/framing_eval.py`. Commit `a4f8a81`.
- **Restart:** queue idle (11 completed, 2 cancelled); SIGTERM to the launcher; snapshot `storage/validation/sprint15/activation/studio-before.sqlite3` (integrity ok); `CLIPR_STUDIO_HIGHLIGHT_REQUESTS=3 ./start.sh --no-open` on `e642d28`; `studio.backup compare`: same, 8 tables; 4 projects, 15 clips.
- **Live Malayalam:** `141de907` 5→18 screens, `e3378f07` 6→15, all estimated; re-exported 1080 × 1920, 50.0 s and 56.5 s, audio and video equal, −16.0 and −16.2 LUFS; layouts fit×4 and fit×3 + split; containment 100%. Frames: two lines in the blurred area, faces clear. Paths in SPRINT_15.md.
- **Live visual moment:** "[Sprint 15 check] Visual moment" (`7812a008`, Paalukachal 300–316 s after edit), approved and exported: 16.0 s, 0 captions, −16.1 LUFS. Source Range request returned 206. This is a manual nomination.
- **Gemini (PRV-012):** two probe attempts failed locally before any reservation (FFmpeg not on PATH; then no `flite` filter in any FFmpeg build here); the ledger was unchanged at 16 calls. `engine/discovery.py` now skips media fixtures for `text`/`json` (`tests/test_discovery_probe.py`). Check sent once at 15:11 IST: 503 ServerError, 0 tokens used, 2,000 reserved, 60 s cooldown recorded; no retry; NASA requests not sent.
- **Provider usage:** before, 16 calls, 40,349 input and 803 output tokens; after, 17 calls, 40,349 and 803 (unchanged), 1 failed request; 0 YouTube seconds. No model download. EVL-006 untouched.
- **UI:** [UI_RELEASE_BACKLOG.md](UI_RELEASE_BACKLOG.md), UIX-016 to UIX-024 added to the roadmap (P1, M0, pending). Nothing built.
- **Verification:** 443/443 backend tests; TypeScript clean; browser 159/159 in 12 suites with the isolated production build.
- **Next:** owner review; a fresh approval for 1 check and the 3 NASA requests (same budget); then the UI polish sprint.

## December 10, 2026 · Sprint 14 · Live integration and MVP validation (EVD-029, EDT-018, EDT-019, EVL-016, CAP-016, RFM-008, PRV-012)

- **Approvals used:** NASA 418 audio download (after a rights re-check of the episode page and the NASA guidelines, including the new SI section); idle restart. **Not used:** the Gemini run. [SPRINT_14.md](SPRINT_14.md)
- **Restart:** queue idle; SIGTERM to the launcher, stopped in about 1 s; snapshot `storage/validation/sprint14/activation/studio-before.sqlite3` (integrity ok); `./start.sh --no-open` on `d897ba4`; API, web 200, worker, local selector ready; `studio.backup compare`: same, 8 tables.
- **Audio:** `storage/validation/transcription/raw/nasa-hwhap-418.mp3`, 47,235,340 bytes, SHA-256 identical to December 6, read-only, ignored by Git.
- **Gemini stopped (PRV-012):** reservation of the 3 Studio requests built offline with the worker's code: 11,103 + 10,975 + 4,484 = 26,562 > 25,000 approved; and no passed `json` capability check in this Mac's router, so Studio and the engine refuse to send (the check is another live request). Ledger `calls: []` before and after.
- **Hybrid offline (EDT-019):** `tests/moments_hybrid.py` on the 16 saved Gemini nominations: 60 s 1/7/0/5 (recommended/review/rejected/refused), 364 s, 25 local calls; 90 s 2/10/0/0, 608 s, 30 calls; peak RSS 3.25 GB.
- **Blind pages (EVL-016 unblocked):** `storage/validation/sprint14/blind-review/` (22 excerpts) and `blind-review-hybrid/` (15); headless Chrome click-through passed.
- **EVD-029:** `POST /visual-clips`, "Mark a visual moment", captionless one-cut stories for manual and automatic visual candidates (origins kept apart); unit render test; new browser suite `visual` 3/3.
- **Malayalam live (Paalukachal):** rules route with local clip building: 8 review, 2 refused. Two review stories approved and exported (50.0 s and 56.5 s, 1080 × 1920, −16 LUFS, 0 s recognition, 0 Gemini tokens). Found CAP-016 (7-line caption wall; fixed offline with `caption_screens_for`) and RFM-008 (framing fallback). Owner clip hash unchanged. Reference page checked headlessly.
- **Verification:** 438/438 backend tests; TypeScript clean; browser 159/159 in 12 suites (TST-010 did not recur).
- **Provider usage:** none; 0 YouTube seconds. No model download. EVL-006 untouched.
- **Next:** owner review; approvals in [RELEASE_CRITICAL_PLAN.md](RELEASE_CRITICAL_PLAN.md#next-gemini-approval-needed).

## December 10, 2026 · Sprint 13 · MVP integration (EDT-018, EDT-019, EDT-020, EVD-031, EVL-016, CAP-012)

- **Scope:** the owner's Sprint 13 brief. Broad benchmarking closed; architecture approved (Gemini nominates complete moments, local processing constructs valid clips); no live Gemini experiment approved. [SPRINT_13.md](SPRINT_13.md)
- **Checker calibration (EDT-018, in progress):** `moments.hard_checks` (invalid only), `moments.concerns` (labelled doubts), `rank` with a review tier (≤ 2× count, unranked), `rejected` and `noisyTranscript` in the output; no-model clips never get an invented verdict. 4 new unit tests. Cached replay of English v2 (`storage/validation/sprint13/benchmark-calibrated.json`, 0 calls made, 50 reused): local arm 2 recommended / 10 review / 0 rejected / 10 held / 6 refused; no-model arm 0 / 10 / 0 / 13 / 5.
- **Blind review (EVL-016, blocked):** `engine/moments_review.py` plus 6 tests; page for the 22 candidates in `storage/validation/sprint13/blind-review/`. No audio: NASA 418 media is not on this Mac. Submit flow not clicked through.
- **Nominations (EVD-031, completed offline):** `visual_events.nominate` spreads across equal stretches, ignores saturated fields, scores novelty against both neighbours. Cached replay: 4/4/4 across thirds for both models (was 12/0/0); boil-over not nominated, not tuned. 3 tests replace the old one.
- **Hybrid Studio route (EDT-019, in progress):** `buildClips` on the transcript-highlight API and worker (`construct_clips` runs `engine.moments` as a stage-store run, cancellable, progress "Clip building"; podcast or vlog policy from category or language; 90 s podcast stories with the 90 s budget). Frontend: "Build complete clips locally", "Highlights without AI (offline)", review badges and concerns. 2 new Studio tests. Off by default.
- **Malayalam (EDT-020 added):** rules selector plus vlog-policy construction with no model on Paalukachal: 8 review stories (50–59 s), 0 rejected, 2 refused (`storage/validation/sprint13/malayalam/`). `tests/reference_transcript.py page` wrote `transcribe.html` for the three reference excerpts (CAP-012).
- **Verification:** 436 of 436 backend tests (FFmpeg on PATH), `npx tsc --noEmit` clean, browser suites 156 of 156 checks in the sandbox (history hung once in its caption-edits test, was stopped after 921 s, and passed 33/33 alone; TST-010), sandbox provider usage none.
- **Provider usage:** none before or after; no Gemini request, 0 YouTube seconds. No model download. Live Studio not restarted or interrupted. EVL-006 untouched.
- **Next:** owner review. Approvals: (1) NASA 418 audio for the blind page, (2) idle restart to bring sprint 13 live, (3) one Gemini transcript-highlight run on NASA 418 with local clip building (3 text requests, about 20,000–25,000 input and up to 2,000 output tokens, 0 YouTube seconds). [RELEASE_CRITICAL_PLAN.md](RELEASE_CRITICAL_PLAN.md#next-gemini-approval-needed)

## December 10, 2026 · Sprint 12 · Multimodal editorial intelligence (EDT-013, EDT-015–018, EVD-027–034, LNG-003)

- **Activation:** approved idle restart; snapshot `storage/validation/sprint12/activation/`; 8 of 8 tables unchanged; EDT-015 live (409 on the Malayalam project).
- **Models:** `gemma3:4b-it-q4_K_M` (3,350,272,403 B, Gemma Terms), `qwen3.5:2b-q4_K_M` (1,945,781,358 B, Apache-2.0), YAMNet fp16 ONNX (Apache-2.0); full SHA-256 verified; Ollama models listed as evaluation-only.
- **English (NASA 418):** `engine/moments.py` v1 → 1 clip (18 of 28 refused); v2 core change (tuned on NASA, disclosed) → 2 clips, 6 refused, 20 held back. AI reading: 1 complete, 1 nearly complete. v1 522 s / 38 calls; v2 103 s / 16 new calls (construction reused).
- **Malayalam (Paalukachal):** first run invalid for editorial comparison (EDT-016, EDT-017); glosses and resources kept (Qwen3 616 s, 35,123 prompt tokens; Gemma 415 s, 13,200; Gemma more accurate, 2 repeat aborts). Policies and row units fixed; Gemma vlog-policy rerun 427 s: 12 clips, 0 complete (verifier).
- **Vision (Paalukachal, 240 windows):** Qwen 3.5 1,281 s, Gemma 3 3,474 s; boil-over missed by both; EVD-030–032 recorded. Singapore Qwen 3.5 survey cancelled at 55 windows (partial file kept, EVD-033).
- **Audio:** YAMNet 3 s per vlog, 1.3 GB peak (EVD-034); music only.
- **Budget replay:** cached, no model calls; cues no better than uniform at 50/25/10%; a tie-by-time bug in the first version found and fixed, both outputs kept.
- **Deferred by the owner:** Gemma repetition probe, Qwen and Singapore Malayalam reruns, summary arm, remaining comparisons.
- **Tests:** 417 of 417 backend tests (FFmpeg on PATH), 156 of 156 browser checks across 11 suites, frontend unchanged.
- **Provider usage:** no Gemini request; all inference on the private local Ollama child.

## December 10, 2026 · Live local selector run (EDT-014, EDT-015, EVD-029)

- **Approved by the owner:** the EDT-015 fix, the Singapore language correction, the NASA 418 internal evaluation project, and one local highlight job in live Studio. No downloads, no Gemini.
- **EDT-015:** English-only guard in the engine (live), API and editor (live after the next restart).
- **Singapore vlog:** `en` changed to `ml` through the language endpoint; only its config changed; source hash identical.
- **Run:** 9 windows, cancel 1.02 s, retry reused 3, 286 s processing, peak 3.53 GB resident / 0.92 GB footprint, no swap, 29,144/3,341 tokens, 36/36 valid, 5/5 clips, coverage 99.7%. Developer reading: 1 complete, 1 partial, 3 incomplete; every score 98. EDT-014 completed.
- **Research:** Malayalam recommendation unchanged (Gemma 3 4B, weaker lead); vision on the existing Ollama runtime (`qwen3.5:2b-q4_K_M`). EVD-029 added.
- **Tests:** 388/388 backend; browser export 13/13; transcript 9/11 then 11/11 on rerun (flake recorded as TST-009); TypeScript clean.
- **Provider usage:** none before or after.
 (EDT-014, INF-011)

- **Approved by the owner:** set `CLIPR_LOCAL_SELECTOR_MODEL=qwen3:4b-instruct-2507-q4_K_M` in `.env` and restart Studio.
- **Procedure:** queue idle (`studio.backup check`), launcher stopped with SIGTERM (all children gone in 2 s), snapshot taken while stopped, `./start.sh --no-open` detached.
- **Results:** API and web 200, worker active, `localSelector.ready=true`, `studio.backup compare`: 8 of 8 tables the same. Idle worker 956 B/s logical, 0 B/s disk over 60 s (was about 110 KB/s): INF-011 completed.
- **Not run:** a local highlight job. Studio's projects are two Malayalam vlogs and an 8 s clip; the approved model is English-only. Recorded EDT-015.
- **Review fixes (same day, independent review):** UIX-042 lookup limited (one at a time, 15 s deadline, bounded failure memory, cache by hashed name with the ID checked, non-object JSON a miss, weak answers 6 h); cue time fields fit the default inspector; remembered panel widths fitted to the window (preview at least 360 px, re-fitted on resize; Home and End on the handles); ↑ ↓ act only while a clip is previewed; A, R and E ignored on buttons, disclosures, links, media and widgets and while a menu is open, where Esc closes the menu; development checks only for known prefixes (`[Sprint N…]`, `[Internal evaluation]`, `[Dev…]`, `[Check…]`, `[Test…]`); nits (suggestion reused for an earlier URL, Find clips panel no longer pinned open after clips arrive, checkbox wording, chip contrast, "1:75" rejected, dead branch and duplicate rule removed). Not done: clamping time fields on blur (the timeline suites require invalid entries to be blocked at Save, not silently corrected). `studio/feedback_summary.py` still treats any "[" title as development (not changed here; it is outside this sprint).
- **Provider usage:** none. Evidence in `storage/validation/sprint11/activation/` (outside Git).
 · Local selector in Studio jobs (EDT-014)

- **Browser export suite** on the sprint 11 tree: 13/13.
- **Built:** `selector` on the transcript-highlight job, `localSelector` status, 409 when not ready, worker `--local`/`--deterministic` routing without provider gates, `selectionSource` labels in the editor.
- **Tests:** 386/386 backend, browser transcript 11/11 and export 13/13, TypeScript clean.
- **Open:** a real-model Studio run (progress, cancel, resume) after an approved restart.
- **Provider usage:** none before or after; Studio not restarted.

## December 9, 2026 (evening) · Sprint 11 · Provider-independent intelligence (paused)

- **Approvals used:** the 2.69 GB English selector, Whisper Small on the Mac, and the remote switched to SSH. No Gemini, Oracle or Instabox action; no Studio restart.
- **Downloads (outside Git, all hash-verified):** Ollama 0.40.21 tarball (`f6eb3742…`, notarised), `qwen3:4b-instruct-2507-q4_K_M` (5 layers, 2,497,293,803 B), and faster-whisper-small at `536b0662`. GitHub assets and PyPI timed out for about 20 min; the model was fetched in parallel ranges because R2 stalled single connections.
- **Built:**
  - `engine/local_selector.py` and `--local`/`--deterministic` options on the highlights command;
  - `narrativeFlags` and an origin kind in `highlights.build`;
  - `tests/local_selector_benchmark.py`, `resource_probe.py`, `concurrency_probe.py`, `sherpa_recognition_profile.py`, `malayalam_code_switch_probe.py` and `reference_transcript.py`;
  - `studio/backup.py` and the worker `queued()` idle check.
- **Found and fixed:**
  - llama-server's prompt cache (4.9–5.7 GB footprint): now `LLAMA_ARG_CACHE_RAM=0`.
  - The token window undercount: 7 of 8 windows were refused before sending; windows now count rendered lines.
  - The idle worker's 110 KB/s of writes (INF-011).
- **Measured:** see [BENCHMARKS.md](BENCHMARKS.md) and [SPRINT_11.md](SPRINT_11.md).
- **Research (agents, reviewed):** [MALAYALAM_EDITORIAL_MODELS.md](MALAYALAM_EDITORIAL_MODELS.md) and [LOCAL_VISUAL_EVIDENCE.md](LOCAL_VISUAL_EVIDENCE.md). EVD-028 was confirmed in code.
- **New tasks:** EDT-014, EVD-027, EVD-028, LNG-002, INF-011, INF-012 and INF-013.
- **Tests:** 382 of 382 backend tests pass. The browser export suite was not run (pending).
- **Provider usage:** none before or after.

## Checkpoints

### December 9, 2026 · Sprint 10: approved activation, Malayalam captions, group framing (CAP-012, LNG-001, RFM-006)

- **Approvals:** the owner approved the idle Studio restart, the Sherpa artifacts and YuNet, then the continuation until 21:00. Clean baseline `6e4433a`, with three commits still unpushed (GitHub credentials missing).
- **Downloads:** pinned and hash-verified, staged as `.part` files.
  - Sherpa `ml/model.int8.onnx`, plus the root `tokens.txt` (`ml/tokens.txt` does not exist), at revision `9721eb71`.
  - The arm64 wheels, installed offline into an isolated runtime with no `.pth` hooks.
  - YuNet 2026may at opencv_zoo `26cc381e`.
- **Configuration:** three keys appended to the Git-ignored `.env`.
- **Sherpa on the vlog:** 0.017× real time and 1.1 GiB peak. Source hash unchanged.
- **Group framing:** `engine/group_framing.py`, with a switch in the renderer driven by `fitRanges` and validated in the timeline.
  - It is the fallback for Automatic layout. The `CLIPR_PEOPLE_AUTO_FRAMING` opt-in for new analyses is off by default.
  - The crop-speed statistic now ignores the deliberate jumps at cuts.
  - On 595–653 s: 5 of 19 shots cropped, 135 of 136 face samples contained, median face 8.5% → 9.2%, maximum crop speed 0.058.
- **Restart incident:** the pre-flight backup ran inside its own write lock and waited on itself. The worker hit "database is locked" and the launcher stopped all services. The queue was idle and no job was lost.
- **Restart:** backup taken after the stop, then a clean start. API, web and worker healthy; 8 of 8 tables and 3 of 3 sources identical; integrity OK.
- **Live checks:** language switched to Malayalam, recogniser `sherpa-int8`, a local transcript job completed. An end-to-end export produced 17 Malayalam cues, copied to `~/Downloads/clipr-vlog-auto-malayalam-test.mp4`.
- **Tests:** 352 of 352 backend tests (11 new) and the browser export suite 13 of 13. One existing test read the machine `.env` and was fixed (TST-008). One render was killed with exit 137, did not reproduce, and remains unexplained.
- **Usage:** Studio usage for the day `[]` before and after, 0 YouTube seconds. Sandbox `[]`. No Gemini, Oracle or remote-server action.
- **New pending work:** RFM-007, where a group crop cut off a person at the frame edge (M1, P2).
  - **Cause:** the sampler dropped boxes that were not wholly inside the picture. YuNet had detected him at 0.81, and lower thresholds changed nothing.
  - **Fix:** boxes are clamped to the picture and kept when at least half inside. 2 tests, 354 of 354 backend tests.
  - **Clip re-measured:** 6 of 19 shots cropped, 145 of 147 face samples contained. The export was re-made and replaced the copy in Downloads.
  - **Still open:** people seen from behind.
- **EDT-013 stage 0 (covered by the owner's approval to continue until 21:00):**
  - Three pinned `tokenizer.json` files (63,581,623 B, SHA-256 verified, outside Git). No weights or inference.
  - Measured with `tests/tokenizer_fertility_study.py`. Malayalam tokens per word: Qwen3 9.90, Qwen3.5 3.92, Gemma 4 2.43. English: 1.2 for all three.
  - Malayalam minutes per 4k window: 3.1, 6.9 and 9.8 respectively. Qwen3 is ruled out for Malayalam.
  - The Malayalam input is Sherpa output from the owner's vlog, not EVL-006.
- **Next:** owner review of the export, then the rest of RFM-007. EDT-013 stage 1 needs its own download approval (about 2.69 GB). [SPRINT_10.md](SPRINT_10.md)

### December 8, 2026 · Remote Instabox server audit and keep-alive (INF-010)

- Owner-provided remote settings already in the Git-ignored `.env` (remote disabled); left unchanged. `.env.example` gained empty `CLIPR_REMOTE_*` placeholders. The server authenticates by username alone (SSH method `none`), so the username is a credential; host key verified from `known_hosts`. Oracle was not contacted.
- Read-only audit: Debian 13 KVM guest, 4 vCPU AMD EPYC with AVX-512 VNNI, 7.8 GiB RAM, no GPU, 16 GB free on `/data`, Docker 29.8.2, Python 3.13.5, no FFmpeg, no AI runtimes, no Malayalam fonts, idle. Suitable for CPU transcription, Sherpa, face tracking and rendering after setup; not for visual models; local LLM CPU-only and slow. [REMOTE_SERVER_AUDIT.md](REMOTE_SERVER_AUDIT.md)
- At the owner's request, installed a job-aware keep-alive probe into the agent's `activity.d` (`deploy/instabox`): active only while Clipr processes run or during an owner hold, and never past a 7 h 45 min budget, ahead of the provider's 8-hour cooldown. Dry run on the server passed for idle, hold, job, budget and reset. Provider-side effect not yet verified.
- Mistake recorded: one command piped a tar stream into the server's shell instead of `tar -x`. Every line failed; the stray script stopped at its first privileged `mkdir`; no file or setting changed (checked). A temporary test folder was removed.

### December 8, 2026 · Sprint 9: fixes from real-world use (LNG-001, CAP-012, EDT-006, BUG-003, EVD-026, CAP-015, RFM-006)

- Trigger: the owner's export of a Malayalam vlog (`Hd0DQzywopU`, 480p by choice) had no captions, one clip of five, a description that did not match the footage, a missed milk boil-over and small subjects. Clean baseline `0a41ff4`. The vlog is used as a development diagnostic only; the boil-over time is not a discovery input.
- Measured causes: the provider nominated 2 of 5 and placed the boil-over at 1016–1076 s on a 958 s source (rejected correctly, EVD-024); the candidate had no timestamped observations; no speech model exists on the Mac and the edit held `captions: []`; the language stayed English because the selector was in advanced settings; framing honoured the provider's `fit` with no detector (YuNet absent).
- Built: spoken-language choice and evidence with correction endpoint and language-keyed transcript retirement; download records yt-dlp language metadata (no new request, no URLs); opt-in `sherpa-int8` backend for transcripts and export captions (pinned artifacts, isolated worker, Silero gating, speech-region timing, token points as provenance, no word highlighting); shortfall summary; description grounding label; coverage tolerance 0.75 s; empty-caption reset in the editor. Malayalam caption rendering verified through libass on macOS fallback fonts.
- Not done: Sherpa recognition on the Mac (model, tokens and runtime absent; about 220 MB, needs approval), framing implementation (needs a detector decision), deterministic local recommender (no transcript on the Mac; shot, loudness and motion signals did not rank the boil-over highly), Studio restart (needs approval).
- Verification: 341 backend tests OK in 49.4 s; TypeScript clean; isolated production build; 155 browser checks (language suite failed once on a test selector for the "Clips 1" tab, passed after the fix). Provider usage: live ledger 16 calls / 40,349 input tokens / 10,538 reserved YouTube seconds before and after; sandbox usage none. Local LLM proposal in [LOCAL_LLM_FEASIBILITY.md](LOCAL_LLM_FEASIBILITY.md). [SPRINT_9.md](SPRINT_9.md)

### December 8, 2026 · In-app full-source playback (UIX-015)

- Owner requested full downloaded-video playback inside Studio. Clean baseline `ba412db`; added UIX-015 to M0 before implementation. Reused the existing local `/api/projects/{id}/source` stream; no API/schema/provider/default changes, source analysis, model download or new media acquisition.
- Source assets now contains **Full video** when a local source is attached. Native controls expose play/pause, seeking, audio volume and full screen; metadata-only preload, no autoplay, responsive contained sizing. Leaving the tab/project pauses, clears the source and releases the connection; effect setup restores the source during development Strict Mode remounting. No local source means no player.
- Browser additions use the generated 60-second audiovisual fixture under a simulated provider cooldown: verify the whole duration, play, pause, seek past 55 seconds, volume control and decoded video; leaving the tab releases the player. No analysis job is queued. Verification: **321 backend tests pass in 60.678 s**, TypeScript clean, isolated production build passes. Full browser run passed 150 of 151 checks: the new cleanup check used an exact “Clips” text selector that omitted the displayed clip count. Corrected that test selector and reran the provider suite against the final frontend (including development effect restoration and contained sizing): **6/6 pass**, for **151 unique checks verified across the full run plus rerun**. Native fullscreen is supplied by browser controls; OS fullscreen behavior and audible listening were not separately exercised in headless Chrome. Both sandboxes recorded zero provider calls/YouTube seconds. Ledger stays **16 calls, 40,349 input/803 output tokens, 10,538 reserved YouTube seconds**. Current attached files exist and SQLite quick check passes. The live project/asset inventory has changed since the prior activation checkpoint; no old snapshot was restored, no live project/source was edited by this task, and only generated footage was used for verification. Logs and current source inventory: `storage/validation/source-playback/` outside Git. Commit/push verified changes, then request fresh idle Mac-only restart approval under AGENTS.md to activate; no Gemini retry is authorised. Next unblocked M0 work remains EDT-013 no-model baseline/local-caller contract. Running Studio remains unchanged; a fresh restart approval is needed to activate the new frontend.

### December 8, 2026 · Approved Mac activation of provider resilience (PRV-010)

- Owner explicitly requested “restart mac studio”. Clean baseline `cfd2627`; this authorises only the local restart, not another Gemini experiment or source analysis. Queue was idle under `BEGIN IMMEDIATE`; saved table hashes, both attached-source hashes, quota counters and an online SQLite backup before stopping the exact Mac launcher and all its children gracefully. Windows Studio untouched.
- Restarted native `start.sh --no-open` using existing `.env`, without test-only process overrides or credential changes. API 8010, frontend 3011/proxy, worker heartbeat and new status fields pass. Fetched served JavaScript contains **Create manual clip**; its invalid-body API check returns 422 before any database write. No manual candidate or test project was added to the live database.
- After activation: every original saved table and both source hashes match; quick check ok, no foreign-key errors. Provider ledger **14→14 generation calls / 8,622→8,622 reserved YouTube seconds**, input/output usage unreported. The baseline had one more request/source reservation than the previous checkpoint before this restart began; this activation adds none. No generation, discovery refresh, video retry, new model or Oracle action.
- Verification is service/data/build activation, not another regression-suite run: prior **321 backend /149 browser**, TypeScript and isolated builds remain the code regression evidence. Running-build startup builds the current frontend as needed. No application code changed in this follow-up. Evidence and backup: `storage/validation/provider-resilience/activation/` outside Git.
- PRV-010 completed at offline failure-handling and live local activation level; actual Gemini recovery remains unknown. EDT-013 feasibility remains complete with implementation pending. Next highest-priority unblocked work: opt-in no-model candidate baseline and bounded local-caller contract on supplied transcripts. Commit/push this activation record and stop for review. User can refresh the project and create a manual clip without uploading the already-attached source again.

### December 8, 2026 · Provider resilience and offline feasibility (PRV-010 / EDT-013)

- Clean baseline `5185395`; owner explicitly requested investigation and implementation without live Gemini retries, discovery refresh, new models, production-default changes or Studio restart. Added PRV-010 and EDT-013 to M0 before development; existing PRV-003 remains blocked. Used the deep-research skill for cited feasibility research and report synthesis; no upstream application installed or code copied.
- Read-only audit: 28 catalogue IDs, one failed youtube-low evidence row, no passed JSON evidence, three expired model cooldowns. The original missing-ID problem preceded generation and was repaired by PLT-009; historical 503 controls reached generation. Expired cooldowns and discovery listing are not proof of current recovery. No new network request to Gemini was made. Saved source files include the downloaded 386,759,832-byte video; all project-table and source hashes remain identical after this task, database quick check is ok and foreign keys empty.
- Implemented SDK/key/free-project validation before reservations, read-only readiness, distinct configuration/404/429/outage messages, durable model backoff (60→120→240→480→900 seconds, with project scope for 429), no automatic native outage retries/fallback, hybrid pause propagation and transcript-window stopping. A 404 prevents another reservation for that ID until deliberate metadata refresh. Completed cache/stage results retain their existing identities. Studio rejects new provider jobs/retries during local cooldown, and its worker does not schedule provider failure continuations. Unknown provider usage is kept reserved, not refunded (PRV-006 still open).
- Added a local manual-range API/form (1–180 s, normal timeline validation, manual origin, no AI score) reusing the existing editor, caption and export paths. Native and transcript readiness are separate; local-only transcripts never depend on provider readiness. Existing external-processing permissions, English four-hour policy, Windows adapters and model/schema/render defaults remain. The requested outage retry safety policy is tightened; no alternative production model is adopted.
- Verification: **321 backend tests**, full **149/149 browser checks** across ten suites, TypeScript and isolated production builds pass. New tests cover missing-catalogue and missing-credential reports before reservation, explicit empty routes, durable backoff, 404 suppression, no second native/video reservation, no hybrid fallback, transcript unread-window stopping, no worker auto-schedule, API new/retry refusal, and local manual/transcript/preview/edit/export. The first browser attempt found a new test passing IDs to an index-based helper and a native-readiness gate that wrongly disabled saved transcript fixtures; corrected both. Stopped only that already-failing sandbox's test client, retained its evidence, then reran all ten suites successfully. Original Studio/worker were not interrupted. Generated Next.js type/config edits were restored; isolated build cache removed.
- Live usage before/after: **13→13 generation requests, 7,664→7,664 reserved YouTube seconds; input/output counts unreported**. Both browser sandboxes recorded no provider calls and zero reserved YouTube seconds. Logs, read-only snapshots and after-checks: `storage/validation/provider-resilience/`, outside Git. No held-out source processing, Oracle change or credentials exposed.
- [Feasibility study](../reports/Offline%20Clipr%20feasibility.md) covers MLX/Ollama, approved English/Malayalam backends/artifact transfers, token-bounded transcript nomination, fingerprinted candidate IDs, narrative reuse, local scene evidence, memory/storage estimates and upstream AutoClip/Chopify/OpenShorts concepts/licences. A 3–4B quantized model is plausible, unverified; no local inference ran. Existing 4 GiB process-tree safeguards and roughly 4.47 GiB available RAM constrain even that trial. Malayalam and silent-visual editorial quality remain separate gates; no automatic local editorial route is claimed.
- Newly recorded limits: PRV-011 (M2), no persisted discovery refresh age; PLT-010 (M3), duplicate AVFoundation classes in current OpenCV/PyAV wheels, warning only with no reproduced failure. No dependency upgrade. Reconciled stale task counts/classifications against the canonical task tables, removing three already-completed tasks from open classification. PRV-010 offline verified/activation pending; EDT-013 feasibility complete/implementation pending. Next unblocked M0 task: opt-in no-model candidate baseline and bounded local-caller contract on supplied transcripts. Commit/push verified work, leave running Studio unchanged and stop for review.

### December 8, 2026 · Remaining configured-model controls (PRV-003)

- Owner approved two text-only generateContent requests: one each on configured 3.8 Flash and 4 Hydrogen, 1,024 reserved input tokens total, at most 256 output tokens, 0 YouTube seconds, no media or automatic retries. Clean baseline `94eac5f`; no production model, transport, source or service changes.
- Both returned HTTP 503 / UNAVAILABLE with the provider high-demand message: 1.517 s for 3.8 Flash, 0.728 s for 4 Hydrogen. No working replacement is verified. Redacted reports remain outside Git under `storage/validation/provider-failures/`. All five approved diagnostic requests are used; no further request is authorised.
- Ledger before/after this pair: 11→13 generation requests, input/output usage unreported, YouTube reservations unchanged at 7,664 seconds. Two additional failed user Studio attempts preceded the pair and explain the increase from the last checkpoint's 9 calls / 5,748 seconds. Do not describe unknown usage as zero.
- Verification is the two bounded live controls and ledger inspection; documentation-only follow-up, no application changes, so the prior 310 backend tests remain the latest regression result and browser/TypeScript were not repeated. PRV-003 remains blocked on provider availability; further experiments require new approval. Pause video retries pending provider recovery. Next unblocked local migration task: PLT-005 offline packaging audit. Commit/push this evidence and stop for review.

### December 8, 2026 · Native analysis failure controls (PRV-003 / PRV-009)

- Clean baseline `b24004f`. Inspected saved failure reports and installed SDK; no source media analysis, service restart or automatic job retry. Native Studio still submits the YouTube URL after local download. Three user jobs each exhausted two attempts: 6 failed requests, unreported tokens and 5,748 reserved YouTube seconds.
- Owner explicitly approved two text-only controls on 3.1 Flash Lite (1,024 input tokens reserved / at most 256 output tokens total / 0 YouTube seconds, no retries). Interactions returned 503 in 0.654 s; after the normal cooldown, generateContent returned 503 / UNAVAILABLE / high-demand class in 0.646 s. Owner separately approved one fallback text control on already-configured 2.5 Flash Lite (512 reserved / 128 output cap / 0 YouTube seconds); it returned 404 / NOT_FOUND in 0.344 s. No source, transcript or private media was submitted. No production defaults changed.
- Ledger moved 6→9 generation requests, all failed; token meters unreported, not zero consumption. YouTube reservations remain 5,748 seconds. Official documentation treats 503 as retryable and continues to support generateContent; these observations do not establish a global outage. API hostname checked locally as generativelanguage.googleapis.com, without exposing keys.
- Found PRV-009: current Interactions exceptions use `body`, while the diagnostics helper only read `details`. Added both-shape support and preferred structured message extraction, retaining only safe status/reason/message-class/length fields. Regression rejects echoed private source text and keys. `python -m unittest discover -s tests -v` with native FFmpeg PATH: **310 passed in 48.796 s**. No frontend/editor changes, so browser/TypeScript were not repeated. Existing Studio stays running; analysis child processes will import the corrected helper on their next explicit job.
- Recorded [diagnosis and exact results](GEMINI_RELIABILITY.md#mac-analysis-failure-investigation--december-8-2026); redacted artifacts and dry-run/live control scripts stay under `storage/validation/provider-failures/`. PRV-009 completed offline; PRV-003 remains provider/approval blocked. A proposed pair of text-only controls on configured 3.8 Flash and 4 Hydrogen (2 requests / 1,024 reserved input / 256 output caps / 0 YouTube seconds) is awaiting separate owner approval. It has only been dry-run. No additional request is authorised by the preceding budgets.

### December 7, 2026 · Fresh Mac model discovery repaired (PLT-009)

- Owner screenshot showed completed source download and failed normal Studio analyses: `No configured IDs discovered`. Clean baseline `c5c7efa`; local router had 0 model rows, 0 evidence rows and 0 generation-call rows. The key/configuration was present; the fresh Mac catalogue had never been initialised. Added PLT-009 (M3 owner-requested setup repair) before mutation.
- Ran `python -m engine.discovery list` using the existing settings. This contacts the model metadata API, not a generation endpoint: no prompt, media or held-out source is submitted and no model weights are downloaded. It returned 28 available IDs. Verified `models_for(router,'low',None)` resolves `models/gemini-3.1-flash-lite`; did not invent capability evidence or change routing defaults.
- API/status, active heartbeat and SQLite quick check pass. Failed analysis jobs remain untouched, no Studio restart, no generation request/probe, and ledger remains 0 calls / 0 reserved YouTube seconds. Generation and editorial quality were not tested. Local metadata verification is `storage/validation/model-discovery/metadata-check.json`. No application code changed; verification was catalogue/route/service/data inspection, not a repeated regression suite.
- Observed one owner-initiated source-download job completed, with `rights=true` and an attached file present; no additional media processing was performed. SRC-001 now has user-workflow acquisition evidence, beyond its generated-media tests. The downloader's broader format/platform coverage remains limited as documented.
- Added model discovery to the Mac setup guide. PLT-009 complete at metadata-verification level. Next user action: retry one failed normal Studio analysis if desired. Next migration task available without generation/reviewer/model transfer remains PLT-005 offline packaging audit. Commit/publish documentation; no credentials exposed or altered.

### December 7, 2026 · Approved Mac restart using existing environment (PLT-001)

- Owner reported the key present in `.env` while Studio showed it missing. The prior local-only launcher explicitly set an empty `GEMINI_API_KEY` and free-project override; `load_settings` correctly preserves process settings. Confirmed only key presence and free-tier flag, without displaying credentials or changing `.env`.
- Owner explicitly approved the restart. Queue idle under `BEGIN IMMEDIATE`; snapshotted all saved tables, stopped only the Mac launcher gracefully and confirmed no surviving children. Relaunched with the two process overrides unset, allowing the existing `.env` values to load.
- Verified API 8010, frontend 3011, proxied configuration status, active heartbeat, SQLite integrity/foreign keys and identical saved-table hashes. Studio reports the key present and the free-tier project confirmed. No Gemini request; ledger remains 0 calls / 0 reserved YouTube seconds. Local evidence: `storage/validation/env-restart/{before,after}.json`, outside Git. No application code changed, so verification was the local service/data/configuration check; regression suites were not rerun.
- Next: a specific authorised source for SRC-001 live acquisition, independent local quality review when a reviewer is available, or PLT-005 offline packaging audit. Windows Studio and Oracle untouched.

### December 7, 2026 · Rights-confirmed YouTube source downloader (SRC-001)

- Clean baseline `62c5e80`; no pre-existing tracked changes. Owner requested a YouTube downloader. Added SRC-001 to M0 before implementation; retained the engine/API/SQLite single-worker/Next.js architecture. No deployment, Oracle access, AI model acquisition, paid service or Gemini request. The known EVL-006 held-out ID is refused before client construction.
- Added `engine/download.py` and `python -m engine download`: canonical single video, explicit download/edit rights, 480/720/1080 maximum height, H.264/AAC MP4 selection, metadata identity/duration/live/DRM checks before media transfer, actual file/probe validation and atomic non-overwriting publication. Owned staging is cleaned on failure/cancellation. Source acquisition uses yt-dlp 2026.12.6 with bundled yt-dlp-ejs 0.9.0 and existing Node/FFmpeg, no browser cookies/netrc/plugins or remote challenge-component acquisition. Runtime additions are pinned in `requirements-download.txt` and the Mac snapshot; existing dependencies were not broadly upgraded.
- Studio `POST /api/projects/{id}/download` requires strict Boolean rights confirmation and queues `source-download`. Source assets offers resolution choice and an explicit checkbox; Processing supports progress, cancellation and retry. Worker validates payload and current project again, supervises resource/timeout limits and atomically attaches only while uncancelled and still lacking a source. A racing upload wins; an existing source is never replaced. Retry restarts transfer from scratch. This permission does not confirm any external-processing rights; provider gates remain unchanged.
- Review found SRC-002: a killed worker could leave a validated file between acquisition and attachment. Startup now removes that unpublished staging and does not automatically restart a transfer; regression passes.
- Defaults: final file capped at 512 MiB (also bounded by `CLIPR_MAX_BYTES`), staging at twice that and the existing temp budget, one-hour worker timeout, existing memory/disk/duration safeguards. No defaults changed for recognition, rendering, planning schemas or temporal evidence. Formats requiring transcoding, private/protected/live sources, bulk playlists and byte-level resume remain outside this implementation; manual upload remains available.
- Verification: `PATH=/opt/homebrew/opt/ffmpeg-full/bin:$PATH .venv/bin/python -m unittest discover -s tests -v` — **309 passed in 48.293 s**, including nine acquisition checks. These cover identity/rights/held-out refusal before network, staged success/corrupt/oversize cleanup, actual running-subprocess cancellation and retry, existing-source races and interrupted-worker recovery. `npx tsc --noEmit`, `npm run build`, and `pip check` passed. Browser full run passed all 142 existing checks; the new download suite's empty-project fixture failed the shared helper's clip-list precondition. Corrected it with saved manual candidates; `python tests/run_browser_regression.py download --keep` passed all three checks, for **145/145 across the full run and targeted correction**. Browser download submission is mocked and starts no real acquisition. Logs are copied to `storage/validation/source-download` outside Git.
- Usage: live Mac ledger stayed 0 calls and 0 reserved YouTube seconds before and after; both browser sandboxes 0/0. No live YouTube video was downloaded. One source-specific rights confirmation is needed before live acquisition verification. After the owner explicitly approved the Mac-only restart, checked the queue idle under a write lock, snapshotted all saved tables, stopped the launcher gracefully and started the published build. API/frontend/heartbeat, SQLite integrity and foreign keys passed. The live download route refused missing rights (422) and false rights (403); no transfer was queued. Deleted only the temporary activation project and verified every original table hash matched. Provider usage remains 0/0; Windows Studio untouched. Activation evidence is `storage/validation/source-download/activation.json`.
- Status: SRC-001 remains in progress with implementation/offline criteria met and live acquisition unverified; SRC-002 completed offline. [Studio guide](STUDIO.md#download-an-authorised-youtube-source-src-001). Code published as `a8f1d75` via the connected GitHub account, with every blob/tree hash checked against local `fac82bc` (preserved on `src001/local-verified`). This documentation follow-up records activation. Next: a specific authorised source for live smoke. Without those inputs, next unblocked migration work is PLT-005's offline packaging audit. Commit/publish the verified changes separately from Sprint 8.

### December 7, 2026 · Sprint 8 — Apple Silicon migration

- **Publication:** Git HTTPS push rejected the Mac's existing keychain credential. Published through the connected GitHub account instead, checking each blob SHA and complete tree `689fba1dd32cd343de81a3f0a22b2bee84bcf69b` against local commit `d3cc533` and moving `main` only from expected baseline `2ffa39b`. Published code checkpoint `24c334a` has that identical tree. Original local metadata is retained on `sprint8/local-verified`. PLT-008 records owner authentication needed for future CLI pushes; no credential was exposed or changed. This follow-up changes documentation only.
- **Scope:** owner-requested PLT-001 (M3), PLT-002 and resource-management PLT-003 (M2). Clean baseline `2ffa39b` on `main`; no pre-existing tracked edits. The local ignored `.env` was preserved. No Windows/Oracle access, no provider request, no held-out Malayalam media, no ASR/face model acquisition.
- **Environment:** macOS 26.3.1 (a) ARM64, 16 GiB RAM, initial 63 GiB available. Native FFmpeg full 9.1 installed for libass/libx264; native CPython environment, speech/vision runtime imports and locked frontend dependencies installed. No Rosetta. Existing Python manifests and frontend lockfile unchanged; `requirements-macos.lock.txt` preserves the exact new Mac runtime resolution.
- **Compatibility:** `start.sh` selects native caption-capable FFmpeg and starts the existing architecture. Mac launcher defaults to a configurable 40 GiB disk reserve, respects explicit settings, and puts its children in separate POSIX sessions for Ctrl+C cleanup. Worker SIGTERM cleans up/relinquishes its SQLite slot and heartbeat. Export disk/memory admission and polling added; interrupted staged exports now carry ownership markers and are safely swept. Windows Job Object/launcher behavior preserved. Resource limits are not OS-hard quotas, so PLT-003 remains in progress.
- **Found/fixed:** PLT-004 — TIME_WAIT sockets falsely looked occupied; native socket regression now covers active listeners and closed connections. TST-005 — `/var`/`/private/var` comparison; TST-006 — native select behavior in headless shortcuts; TST-007 — default duration tests inheriting local alpha configuration. All are recorded as verified M3 compatibility fixes. Diff review also found PLT-006: cleanup by a worker waiting for the slot could remove the active owner's heartbeat. Cleanup now belongs to the lock owner, with a two-process signal regression. That regression exposed PLT-007: a 900-second SQLite busy wait delayed SIGTERM. Worker admission now retries one-second waits while other slot defaults stay unchanged.
- **Installation issues and constraint exception:** removing the redundant minimal FFmpeg package let Homebrew auto-remove its unused-dependency CPython 3.13.7. Restored `python@3.13` as an explicit package (3.13.18), refreshed the venv, `pip check` passed and reran complete regressions. A run overlapping the removal was invalidated, not counted. The full FFmpeg dependency chain also bundled unapproved Tesseract OCR model data: English/orientation files totaling 14,675,815 bytes. Removed unused data and its 10,342,145-byte cached bottle; retained the linked library. No OCR inference occurred. PLT-005 records the remaining packaging defect; do not reproduce this installation under a no-model-download constraint without auditing the distribution first.
- **Final verification:** `.venv/bin/python -m unittest discover -s tests -v` — **300/300 passed in 46.989 s** on CPython 3.13.18. `npx tsc --noEmit` — passed. `npm run build` — passed. `.venv/bin/python tests/run_browser_regression.py --keep` — **142/142 passed in one complete run** across smoke 6, timeline 14, history 33, shortcuts 29, captions 11, workspace 26, export 13 and transcript 10; no provider calls or reserved YouTube seconds. Native FFmpeg full was first on PATH for all final media checks. The first complete browser run had two Windows select assumptions; those failures are retained as history, not final results.
- **Fresh live Studio:** frontend 3011 / API 8010, active worker, zero initial projects, SQLite integrity/foreign-key checks passed. Created one generated-media demo, attached SRT, cancelled/retried a local transcript job, downloaded transcript, edited/approved/exported a captioned five-second clip and verified source range playback. Four-hour English accepted, over-four-hour/non-English-over-hour rejected, native-long-route rejected, absent external consent and known restricted publication refused. The owner continued the proposed Mac-only restart. Under a write lock the queue was idle and all table hashes snapshotted; the old launcher stopped gracefully with no surviving children. New Python 3.13.18 services passed health/heartbeat, integrity and foreign-key checks, identical application table hashes, and zero provider usage. The Windows Studio is untouched.
- **Measurements:** three software/VideoToolbox encode runs and decoded SSIM/bitrate/sync, three caption exports and three shot-index runs, forced hardware-surface H.264 decoding, late five-second export from synthetic four-hour media. Five-minute alternating workload completed 104 encodes per arm alongside browser activity; this cannot isolate thermal effects. `pmset` reports no recorded warning, not a measured temperature. Defaults unchanged. [Exact settings, values and limitations](M4_BENCHMARKS.md).
- **Usage:** fresh Mac ledger 0 calls / 0 reserved YouTube seconds before and after smoke; all browser sandboxes 0/0. Historical Windows ledger not accessed or changed. Models/real authorised fixtures are missing locally, so no Mac WER/CER, recognition/face performance or matched Windows speedup is claimed. [Exact transfer inventory and reproducible setup](MACOS_SETUP.md).
- **Status:** PLT-001 in progress (Mac passes; Ubuntu pending), PLT-002 in progress (matched real-media/model studies outstanding), PLT-003 in progress (OS-hard quotas outstanding), PLT-005 pending. Next unblocked migration task: PLT-005 distribution audit. Next M0 quality step: independent local review when a reviewer is available. Commit this verified Sprint 8 checkpoint and push `origin/main`; stop for review. Logs and snapshots are retained under `storage/validation/m4/verification` and `storage/validation/m4/live`.

### December 7, 2026 · Personal alpha restart

- Restarted Studio on the owner-approved build `bc8bb74`. The queue was idle under the shutdown lock. The launcher rebuilt the production frontend, and the API, frontend and worker passed the live smoke check.
- LFA-005 preserved the 240-minute English transcript and local media limits, 60-minute native and other-language limits, and recognition defaults. LFA-009 passed live checks for consent denial, the Mercatus restriction and local synthetic transcript creation and download.
- SQLite integrity and foreign-key checks passed. After removing the two temporary smoke projects, all snapshotted tables matched the idle pre-restart snapshot. Gemini usage was zero. [Live verification](PERSONAL_ALPHA.md#approved-studio-restart) · [Owner guide](PODCAST_STUDIO.md)

### December 7, 2026 · Local-only podcast follow-up

- Cancelled the Mercatus live experiment before any job or provider request. Retained the media and transcript locally. The ledger stayed at 105 calls, 676,400 input tokens, 35,277 output tokens and 27,679.981 seconds of video input.
- LFA-009 added **Build local transcript** and a timed JSON download. A separate external-processing confirmation is required for live transcript highlights. Known Mercatus publication, media and transcript identities are blocked from Studio's provider paths. Consent is tied to the attached media and subtitles. No quota rules were changed.
- LFA-005 profiled the existing English recogniser on AMI and FLEURS. Four threads slowed both runs and used more CPU. Batching improved speed but raised AMI word and timing error. The 18.6-minute-per-hour full-source result leaves the ten-minute target open. [Offline measurements](PERSONAL_ALPHA.md#independent-reference-follow-up)
- Verified the running 240-minute English alpha, 60-minute native and other-language limits, a current worker heartbeat, and an idle and consistent database with eight projects, 13 clips and 29 jobs. Studio continued running while the updated build was validated in isolation.
- Passed 296 backend tests, 142 browser checks across the eight suites, TypeScript and the isolated production build. The backend default-duration checks ran with the alpha switch off. The browser sandbox had the switch on for four-hour checks. The final transcript suite passed after correcting the new test's empty-project fixture.

### December 7, 2026 · Windows personal alpha

- Pushed the verified Sprint 7 checkpoint `d51f215`, added estimated first-pass recognition time and enabled the local alpha. Restarted only while idle and verified the preserved project, clip and job rows.
- Found no external-processing clearance in the local environment or source record. Used zero provider requests and prepared a review page from existing offline exports. Profiled the installed English model with two thread counts and batch size two. The original performance criterion remains open. [Alpha measurements and owner guide](PERSONAL_ALPHA.md)

### December 7, 2026 · Sprint 7 English podcast validation

- Centralised duration policy, added local podcast project setup, reused transcript cues, and integrated saved narrative roles and experimental shot framing with the Story editor.
- The 82-minute English source produced a complete local transcript. Isolated Studio replay used three saved windows and no provider calls. Court and four-hour boundary fixtures verified late continuous and Story exports.
- Fixed continuous-export start and end drift and the Studio worker's handling of the recogniser's partial-result exit code. The live duration policy stays at 60 minutes while the processing-time gate remains open. [Full results and provider cost proposal](SPRINT_7.md)
- On `ee0ce14`, 294 backend tests, 141 isolated browser checks, TypeScript and the isolated production build passed. The Gemini ledger stayed at 105 calls. Live Studio stayed healthy. The verified commits remain local for review.

### December 7, 2026 · Sprint 6 consolidation

- Synchronized `main` at `cc701a8` with a clean worktree and preserved the sibling worktree. Restarted Studio when the existing jobs were terminal. API, frontend, worker and SQLite verified.
- CAP-014, AUD-005 and the shot-aware research plan were implemented alongside an isolated Studio regression for long transcript window recovery. Used nine approved Gemini text-only requests for EDT-012 with no retry. Four 90-second assemblies are in the anonymous review pack. No rating has been filled.
- Malayalam and visual priorities were reconciled from existing artefacts. Independent conversation and timed references remain pending. [Implementation, reproducible measurements and local review packs](SPRINT_6.md)
- Clean-code checkpoint `d879860` passed 293 backend tests, 139 browser checks, TypeScript and the isolated Next.js production build. The sandbox made zero Gemini calls. Live Studio remained healthy and its eight projects, 13 clips and 28 terminal jobs passed the final database check.

### December 7, 2026 · Malayalam timing, routing and visual replay

- Sherpa INT8 is the preferred experimental Malayalam recogniser. The isolated prototype compared four arms, separated CTC token emissions from word estimates and tested source-relative joins and in-flight cancellation. Hybrid mixed WER was 26.88% with 56/69 exact Latin words. Monolingual WER and runtime were worse than Sherpa alone. Natural code-switching and independently timed Malayalam words remain pending. [Results](MALAYALAM_HYBRID_RESEARCH.md)
- EVD-025. A closing-interior reservation recovered two of three late quiet events at two slots on the known fixtures. The frozen baseline covered three and the frozen enhancement zero. The diagnostic replay leaves the original files and scorer intact. [Visual replay](VISUAL_PRIORITY_HOLDBACK.md#diagnostic-temporal-slot-replay)
- RFM-002. Verified the canonical Mercatus checksum and sampled A/V decodes. Reused the other worktree's scout, contact sheets and unlabelled manifest; no second scout or accuracy run. The dry run returned no speaker votes. A human needs to label turns and faces before scoring accuracy or handoff delay. [Speaker handoff](SPEAKER_FRAMING_EVALUATION.md#acquisition-handoff)
- Rebased on sprint 5, preserving its six commits. Gemini ledger held at 95 calls, 545,522 input and 28,174 output tokens. Studio stayed running. No models or dependencies were acquired.
- Backend verification passed 265 tests before the rebase and 290 on the combined branch. This checkpoint changes research tools and documentation only.

### December 6, 2026 · Sprint 5: recovery, long-source export, narrative assembly, video acquisition

- **Phase 0, coordination.** Another session was changing files in the main tree while this one worked. Created the worktree `clipr-sprint` on branch `sprint/recovery-narrative`, rebased onto its first push `a49c3b2`, merged its second `e1503a8` at the end, and did all work there. Its uncommitted files were left alone. The web build refuses a linked `node_modules`, so the worktree has its own copy.
- **LFA-013** (commit `6f4b869`): `Store.reopen`, `--retry-failed` on the highlight and transcript commands, Studio Retry granted once per press, a named failed part with Retry or Continue without failed parts. Six new tests with saved answers and simulated failures. No request.
- **LFA-005** (commit `f060187`): `tests/test_duration_limits.py`, `tests/long_source_export_study.py`, `tests/long_source_preview_check.py`. Late highlights and a start-middle-end story from a 7,745 s file: 0 ms sound offset on every cut. Limits unchanged.
- **EDT-012** (commit `acb3e01`): `engine/narrative.py`, 14 tests, nine developer-annotated NASA moments. 5 of 9 fit 60 s, 9 of 9 fit 90 s. Four assembled stories exported, every cut within 20 ms of plan. Roles are the developer's: mechanics only.
- **RFM-002, EVL-011** (commit `0493720`): the Mercatus recording downloaded from Wikimedia Commons with approval, 1,406,466,954 bytes, SHA-1 equal to the Commons record, SHA-256 `9c31d8dd…6246`. The first transfer broke at 185 MB and was resumed. `tests/speaker_excerpt_scout.py` chose ten excerpts; `tests/speaker_framing_dry_run.py` ran both framing methods on them and on six single shots. Today's framing declined all 10 of ten 60 s excerpts that contain cuts ("Insufficient single-face coverage"), which leaves the export on its default framing; it tracked the face in 3 of three single close shots with no cut (crop travel 0.55 to 0.88 of the frame width) and declined 3 of three single wide shots. The speaker prototype cast 0 votes in 1,791 half-second windows and changed the crop on 0 of 16 runs. Framing a 60 s excerpt took 3.1 to 3.6 s today and 8.1 to 11.2 s with the prototype on. No annotation, so no accuracy.
- **New defects.** AUD-005 (loudness gate missed on two of six normalised exports of real speech), CAP-014 (subtitle cue across a cut start).
- **Verification.** From the worktree with nothing uncommitted, at `0493720`: 286 of 286 backend tests, TypeScript clean, browser suite 138 of 138 on the sandbox ports with no provider usage. At the merge `7bef4b8`: 287 of 287 backend tests; the browser suite was not repeated, since the merge changed no application code. An earlier browser attempt failed to build because the worktree's `node_modules` was a link; it passed once the folder was copied.
- **Usage.** Provider ledger 95 calls, 545,522 input and 28,174 output tokens before and after. No Gemini request, no YouTube time, no model download, no paid service. One 1.4 GB download of the approved file and two small Commons API reads. Studio and its worker answered on 8010 and 3011 throughout and were not restarted.
- **Not done.** Studio restart for LFA-013; any Studio test on a source over an hour; any annotation by a person; any model request for roles. The main working tree was not fast-forwarded, because the other session has uncommitted edits to the same documents.


### December 6, 2026 · Sherpa and frozen validation

- CAP-012. Installed the owner-approved Sherpa INT8 pilot into isolated CPython 3.12 x64. Checked the pinned model and vocabulary, the root wheel and its one required core wheel. Kept the existing Python environment intact. [Pilot report](SHERPA_MALAYALAM_PILOT.md)
- EVD-022. Froze both scoring modules before generating the late-event, low-motion and distractor cases. The comparison evaluates the same count and duration budgets for both arms and makes no provider requests. [Holdback report](VISUAL_PRIORITY_HOLDBACK.md)
- RFM-002. The acquisition file appeared in shared storage and was still incomplete. Its downloader and separate worktree were left untouched. The real benchmark awaits source verification and independent turns and face boxes. The staged evaluator passed a synthetic attribution, handoff, containment and off-screen check. [Framing handoff](SPEAKER_FRAMING_EVALUATION.md#acquisition-handoff)
- Sherpa measured 5.68% CER, 22.09% WER and 0.102× real time on matched Malayalam read speech with 513 MiB peak. Both recognisers missed every Latin-script reference word on the constructed mixed inputs. No forced alignment or recogniser adoption. The visual enhancement scored 0/6 at two slots, against 3/6 for the baseline. Added EVD-025 and kept both production defaults. Provider ledger remained at 95 calls, 545,522 input and 28,174 output tokens. Studio and its worker stayed active.
- All 262 backend tests passed. The speaker benchmark CLI also staged and scored a labelled synthetic excerpt end to end. No frontend or production runtime changed.

### December 6, 2026 · Open-source prototypes

- RFM-002 is in progress. The opt-in CPU probe uses measured presentation times and stable YuNet pairs. It rejected all 478 injected invalid regions with no false switches, returning the same fallback crop as the current framing. Two-speaker accuracy remains open.
- EVD-022 opt-in visual ranking was compared with frozen baseline targets at two, four and six windows on seven saved reports. It achieved full coverage of all reference report-event pairs at four and six windows. At two, it gained the finished dish and lost plating coverage. EVD-021 provider verification remains pending.
- CAP-012, CAP-005 and CAP-003 now have a pinned, isolated three-path feasibility plan and reference scorer. Additional artifacts, Python dependencies and independently timed Malayalam references await review. No new model binaries were retrieved.
- Provider ledger remained at 95 calls, 545,522 input and 28,174 output tokens. Studio and its worker stayed active. English highlights and defaults were untouched. [Prototypes and measures](OPEN_SOURCE_PROTOTYPES.md) · [Malayalam approval breakdown](MALAYALAM_ALIGNMENT_FEASIBILITY.md)
- All 261 backend tests passed. The Food CLI opt-in produced its expected target file, and synthetic speaker keyframes compiled through the existing crop expression. No frontend changed.

### December 6, 2026 · Late sprint

- Approved by the owner: six text requests on the NASA transcript in two arms, a blind page of both, a preflight of one two-speaker video without downloading it, and an audit of the 60-minute limit without changing it.
- Before sending: `excluded` intervals through `end_range`, `candidates`, `resolve`, `prompt` and `build`, and `--exclude` on the command line; `reserve_estimate` by wording. Two tests. Quota read from the ledger: 5 of 400 requests that day, no cooldown, 75,336 tokens to reserve.
- Sent: arm A (v3) windows 0, 1, 2, then 65 s later arm B (v2) windows 0, 1, 2. Arm A window 2 failed with a provider 503 after 4.5 s and was not sent again. Raw answers in `storage/validation/highlights/nasa-arm-A-raw.json` and `-B-raw.json`, results in `nasa-arm-A.json` and `-B.json`, measures in `nasa-comparison.json`. Ledger 89 calls, 495,198, 26,624 before; 95 calls, 545,522, 28,174 after.
- The failed window's stage is abandoned in `live-stages.sqlite3` (one attempt allowed). To read it later, invalidate that stage first. Recorded as LFA-013.
- Review pack: `engine.review_page` gained `--shuffle` and writes `arm-key.json`. Built offline from the saved answers; arm B's picks are cut with the limit lifted to 180 s for the review only (`nasa-arm-B-for-review.json`). `tests/review_page_check.mjs` now also fails if the page source names a run or a wording: three checks passed on the new page and on the earlier one. A test sheet was scored per arm to prove the path and is not a rating.
- Video preflight: Commons API record, the YouTube watch page and 25 thumbnails from the Commons thumbnail service were read. The stills were viewed in a scratch folder and not kept.
- Long-form audit: by a read-only agent, with the main claims checked against the code.
- Tests: 255 of 255 backend. Browser suite: first run 137 of 138, one check of the captions suite failed with "fetch failed" during a re-export; second run on the same code 138 of 138. Recorded under TST-002. Sandbox provider usage none. TypeScript clean.

### December 6, 2026 · Open-source research

- Audited all eleven requested source snapshots. Deep investigations covered OpenShorts (RFM-002), WhisperX (CAP-012) and Chopify (EVD-021, EVD-022). An isolated Lighthouse interval-suppression check supplied a comparison for overlap handling.
- The single-speaker negative control exposed false OpenShorts votes for an invalid background track and mismatched audio and motion window counts. Chopify's global motion peak missed both late review windows. WhisperX's pinned Malayalam default is documented, and inference was unavailable in the installed runtime.
- Backend unittest summary was 255 passing in the existing working tree with unrelated local changes. The probes left the ledger at 95 calls, 545,522 input and 28,174 output tokens. Studio and worker were left running. An initial pyautoflip clone transferred committed model blobs, which were left unused outside Clipr. [Findings, source pins and licence checks](OPEN_SOURCE_RESEARCH.md)

### December 6, 2026 · Night sprint

- Approved by the owner: an offline prototype of constrained candidate selection, two-pass loudness normalisation, NASA episode 418 as the first podcast benchmark if its rights allow, and a click-test of the review page. Not approved and not done: any provider request, any model download, any change to duration limits, any restart.
- EDT-010, `efdaaa1`: `candidates`, the `v3` wording and `candidate` answers in `engine/highlights.py`. Five tests. `tests/highlight_candidate_study.py` writes `storage/validation/highlights/candidate-study.json`. Court transcript: 6,636 candidates from 1,080 starts, no row out of reach, 16 of 16 valid saved nominations on offer; three endings per start would keep 10 of 16. NASA transcript: 2,650 candidates from 478 starts in three windows.
- AUD-004, `6d74857`: `loudness_pass`, `loudness_filter` and `rendered_loudness` in `engine/media.py`; `engine/project.py` warns when the measured file is outside the gate. Four tests that measure exported files. The first full test run failed: a 3 s story segment of noise came out at -0.1 dBFS true peak. A limiter after the loudness filter fixed it; at the peak aim itself a noise clip still measured -1.2 dBFS after AAC coding, so the limiter sits 1 dB lower. `tests/loudness_study.py` writes `storage/validation/audio/loudness-study.json`. One live Studio export of the smoke project's clip, no restart: -16.0 LUFS, -3.0 dBFS (`storage/validation/smoke-restart/two-pass.json`).
- EVL-011, `38d575a`: rights read on the episode page before the download. Fixture `nasa-hwhap-418`; media, transcript and annotations outside Git. Recognition took 1,352 s for 3,936 s. 510 word errors of 8,885. `tests/podcast_annotations.py` writes draft annotations and a spot-check sheet.
- Review page: `tests/review_page_check.mjs`, three checks passed. The page now keeps answers on `change` as well as `input`. A test sheet was scored for both runs to prove the path and is not a rating.
- Two-speaker video: a web-only agent listed eight candidates from Wikimedia Commons and DVIDS. No frame was seen.
- Status: AUD-004 completed. EDT-010 and EVL-011 stay in progress. CAP-012, BUG-002, EVD-009 and EVD-024 unchanged.
- Tests: 253 of 253 backend. Browser suite 138 of 138, sandbox provider usage none. TypeScript clean. Provider ledger 89 calls, 495,198 input and 26,624 output tokens before and after.

### December 6, 2026 · Evening sprint

- Approved by the owner: at most five more text-only requests on the court transcript (EDT-010), a restart of the live Studio, an export audio setting defaulting to normalised for new projects, and preparation of podcast validation. Not approved and not done: any download, any further request, any change to duration limits.
- EDT-010: `engine/highlights.py` gained `edges` and `end_range`; the opt-in wording prints each row's allowed end rows. A test checks the printed range against the resolver for every start row. Estimated before sending: about 56,000 input tokens, reservation 76,308. Charged: 67,698 input, 1,511 output. Ledger 84 calls, 427,500, 25,113 before; 89 calls, 495,198, 26,624 after. Five sent, five answered, none retried; the ledger's pacing deferred the fifth once before it was sent. 9 of 16 accepted. Criterion not met.
- A highlight result now lists each window's accepted nominations (`accepted`), so a comparison can show every nomination. Stored answers were rebuilt with no request.
- `engine/review_page.py`: blind review page, blank sheet, and a comparison of runs. `engine.podcast_gates.for_result` scores a sheet that holds clips of several runs for one of them. Pack written to `storage/validation/highlights/review-v2/`, nine clips.
- Export audio: `audio` in the project settings, `studio/store.py` sets `normaliseAudio` on new clips and story segments, a select in the new-project form, a line in the preview panel, clearer editor labels. The browser suites seed projects at the source level, as they were written; the export suite checks the default on its own project.
- Studio restart: stopped and started with `start.cmd --no-open`. Database snapshot identical before and after. Smoke test through the API on a new project titled "Smoke test after restart (safe to delete)", which reuses the MRI fixture already in Studio. Results in `storage/validation/smoke-restart/`.
- Found by the smoke test: the normalised export measured -14.8 LUFS, outside the gate. Recorded as AUD-004. The first try of the smoke script sent two overlapping candidates, which Studio rightly refused; the second used one clip exported twice.
- Podcast sources: searched by a web-only agent. Licence wording is as relayed by a summarising tool and unverified by a person. [PODCAST_VALIDATION_SOURCES.md](PODCAST_VALIDATION_SOURCES.md).
- Tests: 244 of 244 backend. Browser suite 138 of 138, sandbox provider usage none. TypeScript clean.

### December 6, 2026 · Autonomous session

- Approved by the owner: the first live highlight run (at most five text requests), the CAP-012 optimisation sprint, and an unattended session until 16:00 covering LFA-009, CAP-003, EDT-009 and further M0 work, with no further provider request, download or limit change.
- Live run (EDT-007, LFA-002): five requests to Gemini 3.1 Flash Lite, one per window, no retry. Ledger 79 calls, 377,062 input and 23,148 output tokens before; 84 calls, 427,500 and 25,113 after. The minute allowance deferred the fifth window three times before it was sent; nothing was sent twice. 40 of 40 row references valid. 13 of 20 nominations refused as longer than 60 s. 5 recommendations, exported as audio with a review pack under `storage/validation/highlights/review-pack/`.
- EDT-009: one accepted nomination had been removed on the label "constitutional law" alone. A label now needs shared wording, inflected words count as one, equal scores are ordered by window standing, and windows report their score range. Replayed on the saved answers: no false repeat, one clip of the five changes.
- EDT-010 (new): the model ignores the length limit. `CLIPR_HIGHLIGHT_PROMPT=v2` is written and untried.
- CAP-012: `tests/malayalam_speed_study.py`. Two threads are fastest. Greedy decoding, no timestamp tokens and batches of 8 give 1.39 times real time and 8.4% character error on the 60 clips, English control 8.5% word error. Word times are faulty or too slow. Not adopted. 60 of the 90 minutes were used.
- LFA-009: job kind `transcript-highlights` in the Studio worker, an API route, the project menu action, stage progress, cancel, resume after a worker restart, deferral and reuse. Sandbox only, with saved answers.
- CAP-003: `engine/caption_screens.py`, used at export for generated cues. 1,439 of 2,474 cues on the two-hour transcript were over two lines; none of 4,219 screens is. One Malayalam sentence rendered and checked by eye.
- EVL-011: `engine/podcast_gates.py`, measured gates and a blank reviewer sheet.
- Found while building: the first screen splitter left 50 cues uncut where the recogniser wrote one word in two pieces, and let a sentence end in the middle of a screen. Both fixed before commit.
- CAP-013, complete: `tests/no_speech_study.py` compared seven recogniser settings. The library's voice filter removed 36 of 38 invented words and looked better on read English, then lost 58 more words than the baseline on five minutes of a meeting (39.3% word error against 34.1%). Dropping short unsure segments reached zero and deleted "Okay" and "Very good". A filter that skips only gaps of five seconds or more, with a second kept each side of speech, gives zero invented words and 34.5% on the meeting. Adopted in `speech_options()` for both local recognition paths.
- Found by exporting a real clip: with the voice filter the recogniser returns NumPy numbers, which the timeline check refused on the first, uncached run. Times are now plain numbers. The unit tests had not caught it because the second run reads the cache.
- CAP-003: locally recognised captions carry word times marked `recognised`. A sentence split across two cues is rejoined before screens are cut.
- CAP-003, measured again (`tests/caption_screen_study.py`): rejoining and a 0.7 s minimum hold give 3,885 screens on the two-hour transcript, 78 ending on a dangling word against 257 as recognised, no screen over two lines, every word kept. Found and fixed: screens sharing one time where the recogniser stacked words on an instant, and a 0.02 s cue that had no time to share.
- CAP-008, complete: `caption_source` tells Studio whether an export will have captions, and the preview and the export confirmation say so. English uses the installed Whisper Small by default. A browser check was added to the `export` suite.
- LFA-004, in progress: `reserve_estimate` from the measured 3.3 bytes per token.
- Status: CAP-013 and CAP-008 completed. LFA-009, CAP-003, EDT-009, LFA-004, AUD-002 and AUD-003 in progress. New: EDT-010. 131 tasks, 91 open. M0 28, M1 15, M2 31, M3 17.
- AUD-002, in progress: `tests/cut_boundary_study.py` measures cuts against the sound. On the five live clips no cut is inside a recognised word, all ends are in quiet, and two starts are not: one sits on the tail of the previous speaker's word because the recogniser ended that word 80 ms early, the other has no gap between speakers. Then measured on all 1,138 sentence starts: never starting before the middle of the gap to the sentence before gives 625 starts in quiet against 585 and 268 loud starts against 302. Adopted for starts in `resolve`. Replay of the saved answers: same clips, one start 50 ms later.
- AUD-003, in progress: measured with FFmpeg's EBU R128 meter. An engine export without normalising is -13.6 LUFS and -0.3 dBFS true peak; with `--normalise-audio` it is -16.7 LUFS and -2.1 dBFS, inside the release gate. Studio does not ask for normalising. Left as an open question for the owner, not changed. Joins: on a three-cut story cut mid-speech the largest sample step at a hard join is 0.36 times the clip's ordinary large steps, and 0.02 to 0.03 times with the 12 ms soften option. Two joins, no listening review.
- EVL-011: `python -m engine.podcast_gates --ratings` reports the release plan's human gates from a filled reviewer sheet. Without a named reviewer or with a clip unanswered a gate is not measured. The blank sheet of the first live run reports all five as not measured.
- Tests: 243 of 243 backend. Browser suite 137 of 137. TypeScript clean.
- Studio: running throughout and not restarted. The transcript route, the no-caption notice and the default English model need a restart (API, worker and web). Engine changes are on disk and each job starts a fresh engine process, so the caption screens and the voice filter should apply to the next live export; not tried on the live Studio.
- Tried and abandoned: the Malayalam fine-tune with the voice filter on six clips gave no result in 19 minutes and was stopped. Not measured.
- EVD-009, EVD-024 and BUG-002 stay open. The held-out vlog stays untouched. No download, no paid service, no limit change.
- Next: approval for the EDT-010 live test, an approved Studio restart, and a podcast with reviewer labels.

### December 6, 2026 · Transcript-grounded highlights

- Tasks: EDT-006, EDT-007, LFA-002. Baseline `188328d`. The owner accepted selective reuse of AutoClip ideas.
- Studio: its process had exited on its own. Restarted with `start.cmd --no-open`, which rebuilt the web interface. Verified: API 200 on `/api/projects` and `/api/usage`, web interface 200, API and worker processes running, SQLite integrity check ok, 6 projects, 7 clips, 22 jobs, 70 events, 12 analysis runs.
- CAP-012 optimisation sprint: confirmed not started. Only step 1 ran, on December 5. The owner called the follow-up approved on December 6. It needs no download and is queued.
- `engine/highlights.py`: sentence rows with stable identifiers from measured word times, overlapping windows, a request of `id|time|text` lines, answers as row identifiers, times resolved from rows, refusal of missing, malformed, unknown, out-of-window and reversed references and of lengths outside the limits, global ranking with overlap merging and topic distinctness, shortfall causes, windows as stages with a request budget, deferral handling and reuse. `python -m engine highlights` with `--plan-only`, `--answers` and a guarded `--live`.
- A provider caller exists and goes through the quota ledger. It is tested with a stand-in client. It has not been used.
- No AutoClip code was copied. Three ideas are credited in the module header and in the document.
- Offline check on the two-hour English recording with a rule in place of the model (`tests/highlights_offline_check.py`): 1,139 rows, 5 windows overlapping by about 175 s, 30 of 30 bad references refused, one overlap duplicate merged, 5 of 5 recommendations on measured sentence boundaries and within 15 to 60 s, nominations by third 7, 6, 7, a run stopped after 2 requests resumed with windows 2 to 4 and repeated none, reuse with 0 requests, 0.22 s, 42 MiB. This is not editorial evidence.
- Found while building: the first likeness weights let common words make unrelated passages look alike, and a count limit applied before validation hid bad answers. Both fixed before commit.
- Status: EDT-006, EDT-007 and LFA-002 in progress. New: EDT-009 (ranking limits). 130 tasks, 92 open. M0 29, M1 15, M2 31, M3 17.
- Tests: 213 of 213 backend (22 new). No frontend change: browser suite, TypeScript and build not rerun. Provider ledger before and after: 79 calls, 377,062 input and 23,148 output tokens. No request was made.
- EVD-009, EVD-024 and BUG-002 stay open. The held-out vlog stays untouched.
- Next: approval for the live experiment of five text requests. [TRANSCRIPT_HIGHLIGHTS.md](TRANSCRIPT_HIGHLIGHTS.md)#proposed-first-live-experiment

### December 6, 2026 · AutoClip evaluation

- Isolated evaluation of AutoClip at commit `be2b1bc`, cloned outside Clipr. The application was not installed or started: its highlight pipeline needs a language model and none was approved. Single modules were run on Clipr's rights-cleared fixtures. No network request, model download or provider request. No Clipr code changed.
- Measured: sentence-safe cuts land within 1 s of a real sentence boundary for 90% of cuts against 41% for subtitle row edges. Cue snapping returned 100 of 100 ranges on cue edges. Two-line caption layout held on 600 rows. Mouth-motion framing found the one speaker in 180 of 180 looks at 0.09 of real time, and fails silently on an unbroken 60 s shot with FFmpeg 8.1.2.
- Not measured: highlight relevance, two-person speaker choice, rendering, its speech recognition. Its language list has no Malayalam and its models are stock Whisper and SenseVoice.
- Recommendation: selective reuse of ideas and small MIT modules for EDT-007, LFA-002, CAP-003 and RFM-002. Not a foundation. Stopped for review. No roadmap status changed. [AUTOCLIP_EVALUATION.md](AUTOCLIP_EVALUATION.md)
- Studio is not running: its background process exited on its own before this work. It was not restarted.

### December 5, 2026 · Malayalam model comparison, step 1

- Task: CAP-012. Baseline `b93e3ab`. The owner approved step 1 of the proposed benchmark.
- Downloaded one model, `smcproject/vegam-whisper-medium-ml-int8` at revision `9f9d8e6b`, 785 MB, MIT, hash equal to the hub's, into `storage/models`. The tokenizer file was copied from the Small model's folder. Nothing else was installed. No provider request.
- `tests/malayalam_clip_study.py` recognises the 60 FLEURS Malayalam clips one at a time, whole and in windows of at most 9 s cut at quiet points. `tests/transcription_benchmark.py` takes the model folder from `CLIPR_BENCH_MODEL`.
- Result: whole clip 51.2% word and 36.7% character error with 269 of 903 words lost. Short windows 38.1% and 13.6% with 28 lost. All output in Malayalam script. The stock model scored 99%.
- Cause of the loss: about 21 tokens per second of Malayalam against Whisper's 224 tokens per 30 s window, and the fine-tune emits no timestamps to continue from.
- Speed: 3.96 times real time with short windows. One whole-clip run took 9,960 s for a 13.8 s clip. The cause was not established.
- Controls: English 8.5% word error against 9.1% for Small on 10 clips. 35 invented words over 60 s of music.
- Not adopted: speed and timing rules are not met, the clips may have been in its training data, and mixed speech is unmeasured.
- Status: CAP-012 in progress. 129 tasks, 91 open.
- Tests: 191 of 191 backend. Provider ledger unchanged at 79 calls. Studio API answered 200 and was not restarted.
- Next: batch the short pieces and decode in one greedy pass to reach the speed limit, check unseen speech, add timings by alignment. Mixed speech waits for the owner's recording and reference. [MULTILINGUAL_TRANSCRIPTION.md](MULTILINGUAL_TRANSCRIPTION.md)#comparative-benchmark-step-1-result

### December 5, 2026 · Real multilingual transcription and podcast validation

- Tasks: LFA-010, LFA-001, CAP-004, EVL-011. Baseline `250d34c`.
- Installed with approval: `faster-whisper` 1.2.1, `ctranslate2` 4.9.2, PyAV 18.1.1 (pinned below 19, which breaks faster-whisper), and one model, `Systran/faster-whisper-small` at revision `536b0662`, 464 MB in `storage/models`. `requirements-speech.txt` records it. The environment grew from 264 MB to 505 MB. CPU INT8: the laptop has no supported GPU.
- Fixtures with rights and references in `examples/transcription-fixtures.json`: Commons narration, FLEURS English, Malayalam and Hindi (CC BY 4.0), AMI meeting ES2002a (CC BY 4.0), a public-domain court argument of 2 h 9 min, and no-speech files. Media stays under `storage/validation/transcription`. No standard-licence YouTube video was downloaded. The held-out vlog was not touched.
- `engine/transcript_eval.py`: documented normalisation, exact alignment, WER and CER, missing and invented runs, word timing, boundary agreement and readability. `tests/transcription_benchmark.py` prepares fixtures, runs them through the transcript stage and scores them.
- Results: English 7.2% (narration), 13.4% (read), 38.6% (meeting with overlap) and 6.5% (two-hour argument) word error. Hindi 57.9%. Malayalam 99.3% forced and 98.8% detected, output in Latin letters. Word starts on the meeting: median 0.05 s, 83.2% within 250 ms. Recognition at 0.20 to 0.34 of real time for English on four threads and 0.85 to 1.55 for Malayalam and Hindi. Peak memory 0.6 to 1.1 GB.
- Long-form on the real recording: 14 chunks, 77 duplicates removed, none left, no disorder, times correct at 127 minutes, cancellation in 1.1 s, killed run resumed with 4 chunks reused.
- Malayalam investigation: model hash equals the hub's, task is transcribe, language detected as Malayalam at 0.975, pipeline chunk identical to the source samples, raw model output is the same garbage in four settings, voice activity filter off, and the raw model also drops the first 30 s. A recognition failure, not a pipeline defect.
- Fixed: `stop_tree` did not wait for the process tree to exit, so recovery straight after a kill released nothing. A recording with no speech raised an error and now gives an empty transcript. The scorer could not align texts with nothing in common. PyAV 19 was installed first and replaced.
- Added a named registry of speech backends and a `--backend` option, so another recogniser is one adapter.
- Researched alternatives without installing anything: stock Whisper Medium, Large V3 Turbo and Large V3, a Malayalam fine-tune of Whisper Medium, AI4Bharat IndicConformer and Gemini audio-only. A small comparative benchmark on identical audio is proposed as CAP-012 and needs approval.
- Missing fixtures reported, not fabricated: mixed Malayalam and English, two-person podcasts, conversational Malayalam, Malayalam word timings, long-form Malayalam, and sources P1 to P6.
- Status: LFA-010 and LFA-001 completed against their criteria, on English. CAP-004 and EVL-011 in progress. New: CAP-012 (Malayalam recogniser, blocked on approval) and CAP-013 (invented words over music). 129 tasks, 91 open. M0 28, M1 15, M2 31, M3 17.
- Tests: 191 of 191 backend (12 new). No frontend change: browser suite, TypeScript and build not rerun. Provider ledger before and after: 79 calls, 377,062 input and 23,148 output tokens, 37 YouTube reservations totalling 24,652.981 s. No request was made. Studio API answered 200 and was not restarted.
- The kill test on the real recording was not repeated after the `stop_tree` fix. The unit tests cover it.
- EVD-009, EVD-024 and BUG-002 stay open. Next: EDT-006 with EVL-011, and the owner's decision on CAP-012.

### December 5, 2026 · Long-form podcast foundation

- Tasks: LFA-001, LFA-003, LFA-008. Baseline `6a08c9e`.
- `engine/transcript.py`: whole-source transcript with one contract (`transcript-v1`) for subtitle files, owner YouTube captions and local recognition. Absolute source seconds, origin, language and writing systems, confidence, coverage, dropped-cue counts. Word timings only when measured. Long files are recognised in chunks of at most 600 s with 15 s overlap, cut at quiet stretches, joined at sentence ends with duplicates removed. The subtitle parser, the caption provider and the speech-model loader are reused. The loader moved into one function shared with per-clip captions, with the same behaviour.
- `engine/stages.py`: persistent stage records in their own SQLite file. Pending, running, completed, failed and cancelled. Input and output fingerprints, dependencies including ones found while running, atomic completion by the claiming process, cascading invalidation, lease and dead-process recovery, a budget schedule over stored state, run status with unread intervals.
- `engine/workspace.py`: temporary folders with an owner marker, removed on every exit path and swept after a kill. Configurable limits for local processing. The shot index uses it. The Studio worker sweeps at start and after stopping a job. This takes effect at the next approved restart. The running Studio was not touched.
- `python -m engine transcript` is the opt-in entry point. Analysis, Studio, export, quota reservation and the 60-minute limits are unchanged.
- The folder left by the earlier cancellation test was removed after confirming its name, contents, age and that no process used it. 54 other unmarked `clipr-*` folders in the system temporary directory were left alone.
- Measured on a synthetic four-hour sound file with a stand-in recogniser (mechanics only): transcript 12.6 s, 25 chunks, peak memory 69 MiB, peak temporary storage 18.3 MiB, 1,973 of 1,973 tones found once with 0.000 s start error at 5 ms resolution, reuse 0.10 s, cancellation 0.47 s, killed-run recovery 0.009 s and resume 6.2 s with 9 chunks reused, imported 4,800-cue subtitles 0.26 s. A real four-hour shot index stopped part-way left 524 KB, removed by the sweep.
- **Blocker found:** `faster-whisper` is not installed in the environment and the only speech model on disk is English-only. No speech was recognised. Nothing was downloaded. Recorded as LFA-010, blocked on approval.
- A test was flaky under load: a killed process could still be reported present for a moment on Windows. Stopping a process tree now waits for exit and the liveness check asks three ways. Three full runs then passed.
- Status: LFA-001 and LFA-003 in progress, LFA-008 completed. New: LFA-009 (stages in the Studio worker), LFA-010 (speech library and model), LFA-011 (store retention), LFA-012 (render-path temporary folders). CAP-004, LFA-004 and LFA-005 unchanged. The held-out vlog stays untouched under EVL-006.
- 127 tasks, 91 open. M0 28, M1 15, M2 31, M3 17.
- Tests: 179 of 179 backend (35 new). No frontend change: browser suite, TypeScript and build not rerun. Provider ledger before and after: 79 calls, 377,062 input and 23,148 output tokens, 37 YouTube reservations totalling 24,652.981 s. No request was made. Studio API answered 200 throughout.
- EVD-009, EVD-024 and BUG-002 stay open.
- Next: EDT-006 with EVL-011, then EDT-007 and LFA-002.

### December 5, 2026 · Vlog preflight stop and long-form audit

- A baseline run on the held-out Malayalam vlog was requested with one approved request. Preflight stopped it: 11,441 s against a 3,600 s limit, an estimated 606,000 input tokens against 200,000, no open licence, no authorised copy, and only an auto-generated Malayalam caption track. No request was sent and nothing was downloaded. The source stays held out under EVL-006. Recorded in `docs/MALAYALAM_VLOG_BASELINE.md`.
- Audit of long-source limits: three 3,600 s limits (Studio, engine, media probe), the token allowance that makes them necessary, whole-source YouTube reservation per window, byte-based transcript estimates, no whole-source transcript route for third-party videos, no stage record for recovery, no job time or memory ceiling.
- Design in `docs/LONG_FORM_ANALYSIS.md`: transcript-first for podcasts, per-shot survey and coverage-driven verification for vlogs, a cost model for 30 to 240 minutes marked as estimates, resumable stages with budgets.
- Added `engine/long_form.py` (windows, time mapping, transcript chunks, merging, cost model, stage keys, scheduling) and 14 tests. Not called by the pipeline. The limits are unchanged.
- Offline feasibility on a generated four-hour file: shot index 30.7 s, 87.9 MiB, 847 of 847 known cuts; 9 windows with no gap; exact time mapping; 878 overlapping reports merged to 846. Dense Malayalam text is 56 bytes a second, so one request holds about 59 minutes under the current estimate. Synthetic footage shows nothing about editorial quality.
- Defect found: a cancelled shot index leaves its temporary folder, 2.9 MB in the test (LFA-008). One such folder from the test remains in the system temporary directory.
- Added LFA-001 to LFA-008. 123 tasks, 88 open. M0 26, M1 15, M2 30, M3 17.
- Tests: 144 of 144 backend. No frontend change. No provider request: ledger unchanged at 79 calls.
- EVD-009, EVD-024 and BUG-002 stay open. The design avoids provider absolute times where it can and does not fix them.
- Next: LFA-001 and LFA-003, with EDT-006 and EVL-011.

### December 5, 2026 · Focused MVP roadmap

- Product decision: the MVP targets podcasts and conversational videos first, then lifestyle and family vlogs. The general-purpose goal is unchanged.
- Planning and documentation only. No code change, no provider request, no Studio interruption.
- Added `docs/MVP_RELEASE_PLAN.md`: scope, non-goals, blockers, ordered milestones, proposed release gates with measured and human evidence kept apart, a ten-source validation set and risks.
- Roadmap: every open task now has a milestone in a new MVP classification section. M0 podcast blockers 20, M1 vlog blockers 14, M2 29, M3 17. Priorities, statuses, dependencies and evidence are unchanged.
- Added seven tasks the scope needs and the roadmap lacked: EDT-007 and EDT-008 (transcript-grounded highlights and stories), EVL-011 to EVL-013 (podcast set, validation, readiness review), EVL-014 and EVL-015 (vlog set and validation). 115 tasks, 80 open.
- Deferred by classification: gaming HUD and title handling (RFM-003, CAP-010, EVL-005), diagram handling (CAP-009), food and Mandarin review (EVL-002, CAP-007), other platforms and deployment.
- Not hidden: EVD-009, EVD-024 and BUG-002 stay open and block the vlog MVP. BUG-001 and the editor defects stay open in M2. No gate has been measured and readiness is not declared.
- Needs the owner: validation sources with rights, an independent reviewer, confirmation of the gate targets.
- Next: EDT-006 with EVL-011.

### December 5, 2026 · Intelligent caption placement (CAP-002)

- Added `engine/caption_placement.py`. Position `auto` in `captionAppearance` scores seven positions per cue on the laid-out picture (detail, movement near detail, YuNet faces when configured, known backdrop) and picks one per clip. Named positions are never analysed. No position means the template's own, as before.
- Renderer: a placed cue gets a margin and an alignment tag on its subtitle line. Unplaced lines are byte-identical to before. The render report carries `captionPlacement`.
- Studio: `POST /api/projects/{id}/caption-placement` returns the placement of a draft with the export's own function. Both editors show cues at the returned position. The story editor gained a Position menu per segment.
- Found during validation and fixed: without a face detector the first version moved captions onto the speaker's hair in a centre crop, then onto the wok via the middle position. Upper and middle positions are now withheld on canvas-filling pictures when no detector is present. A story segment kept Bold on a thin diagram overlap, so a position with nothing under it now beats a template position that touches something.
- Education, 9 cues: Bold 9 → 0 on the diagram in full frame and blurred fit, other templates 0 → 0. Centre crop 9 → 9 for all four. Not met there.
- Other genres, 6 evaluation cues each, Bold in fitted layouts: face 2 → 0, arch 3 → 0, food subtitles 6 → 0, gaming titles 6 → 0. Talking head centre crop Bold 6 → 0. Gaming centre crop Bold 0 → 6, worse. Travel centre crop 6 → 6.
- 0 position changes in 72 automatic exports. Overhead 0.5–3.4 s per export. Labels were drawn by hand for evaluation and are not read by the engine. Four of five clips used evaluation sentences because they have no speech captions.
- A machine sleep stalled two evaluation renders for 52 minutes. They were run again.
- Tests: 130 of 130 backend (16 new), 130 of 130 browser (1 new), TypeScript clean, isolated production build made by the browser runner. The first full browser run failed the new check on its own timing: the editor merges same-field edits within 0.9 s into one undo step. The check now spaces its edits.
- Usage: no provider request. Ledger unchanged at 79 calls, 377,062 input and 23,148 output tokens, 24,652.981 YouTube seconds over 37 reservations. The live Studio was not restarted and serves its earlier build.
- Added CAP-009 (no free area), CAP-010 (burnt-in text and HUDs), CAP-011 (face detection by default, split layouts).
- Next: EDT-006. The Malayalam vlog and the Oracle deployment stay deferred.

### December 5, 2026 · Studio restart and EVD-017 result

- UIX-001: started Studio with `start.cmd --no-open` after approval. It had stopped when the previous session ended. The interface was rebuilt at 10:04 IST. API and web answered 200, the worker was active, and the database held the same 6 projects, 7 clips, 22 jobs (19 completed, 3 failed) and an empty schedule as before. The served bundle contains the text of two of the six fixes of `9cec6d0`. The regression driver refuses the live ports, so no fix was clicked through in the live editor.
- EVD-017: two approved requests, one per source, no retries. The first-attempt records were moved to `storage/validation/dual-clock/attempt-1`.
- Travel: 10 of 12 fields agree. The reveal start is 143.6 beside clock 1:43. The clock reading 103–115 s is on the arch (102.53–115.83 s). Digit copying confirmed, per field.
- Food: 16 of 16 fields agree, and two rows and a candidate still run beyond the source, to 4:05 on 2:58. A different fault, cause not established. Added EVD-024.
- Nothing was repaired. The disputed row was rejected and its candidate withheld. No cut reached the arch or the dish. BUG-002 stays open. No contract change.
- Usage: 13,879 input and 2,851 output tokens, 293.866 YouTube seconds. Ledger 77 → 79 calls. Replay matched and the cache repeat made zero requests for both.
- A first start of the food run was stopped by the runner's one-minute spacing check before any request. It was started again and sent once.
- Next: CAP-002. The Malayalam vlog and the Oracle deployment stay deferred.

### December 4, 2026 · Evidence coverage map

- Completed EVD-022. Added `engine/evidence_coverage.py`, a command-line entry and 15 tests. It joins a shot index with one saved analysis report and changes neither. [Evidence coverage](EVIDENCE_COVERAGE.md)
- Each shot records overlapping observations, modality, timing, origin, candidate and selected inclusion and one of five classes. Candidate inclusion is never evidence. A description attached to a whole candidate and an observation that touches three or more shots are uncertain. Rejected and out-of-source claims are kept exactly as written and labelled, never moved.
- Targets: open shots become windows of at most 20 s, scored by class, activity, boundary grade and candidate overlap, then chosen in turn from the closing, middle and opening thirds within a budget. Each lists its reasons. No genre, fixture or event time is in the code.
- Inputs with a different video ID, revision or duration, or an incomplete index, are refused. The cache is its own SQLite file keyed by the shot index, evidence and settings fingerprints.
- Measured on nine saved reports: no shot is covered by credible timed evidence, speech and sound have no timed evidence, and candidates overlap the three reference events by 0.0 s. At six windows and 90 s every event start is inside a target. At four windows the arch and the finished dish drop out. The default budget takes 74–100% of these short sources.
- One scoring rule was revised after the first run: a window now takes the best boundary grade inside it, not the grade of its first boundary. The report says so.
- Proposed, not run: native windows against labelled frames on the closing-third targets of travel and food. Six windows on a short source cost about as much as a full pass.
- Roadmap: EVD-022 completed. EVD-017 stays blocked, BUG-002 open, EVD-023 pending, the Malayalam vlog deferred.
- Verification: `python -m unittest discover -s tests`, 114 of 114. Ledger unchanged at 77 calls, 363,183 input and 20,297 output tokens, 24,359.115 reserved seconds. Measurements used a separate state folder. Studio and its worker were not touched.
- Next: EVD-017 needs a fresh approval. Without it, CAP-002.

### December 4, 2026 · Local shot index

- Completed EVD-018. Added `engine/shot_index.py`, a command-line entry and 12 tests. One FFmpeg pass gives a per-frame scene score, mean luma and a half-second lag score, each with its exact frame timestamp. [Shot index](SHOT_INDEX.md)
- Hard cuts are isolated spikes, which also finds cuts in dark footage. Gradual changes are lag-score peaks above the local median with no cut inside. Close boundaries collapse, black shots and incomplete endings are marked.
- The cache is its own SQLite file. A changed file, revision tag, setting or index version misses and names the reason. A new revision replaces the old one.
- Measured on four fixtures against a reference built by one developer: 67 of 72 known boundaries found, 14 of 81 reported false, all 27 high-grade cuts true. The arch, the plating and the finished dish each start at a cut. No event time is in the code.
- Cost: 59 minutes of 480p in 66 s with 72 MiB peak. 15 minutes of 1080p60 in 123 s with 109 MiB.
- Roadmap: EVD-018 completed. The coverage map moved out of it into EVD-022. EVD-023 tracks the false and missed boundaries. EVD-017 stays blocked and BUG-002 stays open.
- Verification: 99 of 99 backend tests. Ledger unchanged at 77 calls. Measurements used a separate state folder. Studio and its worker were not touched.
- Next: EVD-017 needs a fresh approval. Without it, EVD-022.

### December 4, 2026 · EVD-017 first attempt

- Approved experiment: clock strings beside the numeric timestamps, travel first and food only if travel was usable.
- Added the hidden opt-in option `--dual-clock-timestamps`, `engine/clock_timestamps.py` and five tests. Disputed rows are rejected and disputed candidates withheld. Nothing is repaired and Studio never sets the option.
- Preflight at 16:48 IST: provider ready, worker active, no queued or running Studio job, no cooldown, no call in the previous minute, 1,266.527 of 23,040 YouTube seconds reserved. The unchanged V2 request still hit its saved result with zero calls.
- Travel was sent once. The provider returned HTTP 503 after 43.876 s. No tokens were reported. 115.897 YouTube seconds were reserved. Ledger 76 → 77 calls. No retry, and food was not sent.
- The experiment gave no evidence either way. EVD-017 stays blocked on a fresh approval. BUG-002 stays open.
- Verification: 87 of 87 backend tests. No frontend change, so browser checks were not rerun.

### December 4, 2026 · Temporal localisation and evidence accuracy

- Completed EVD-015 and EVD-016 offline. Read the provider ledger read-only, decoded the authorised travel, food and gaming copies into time-labelled sheets and compared every accepted row and candidate with the footage. [Report](TEMPORAL_LOCALISATION.md)
- Finding: three travel rows (143.5, 140–155.897 and 144–155 s on a 115.897 s source) coincide with the arch at 102.50–115.8 s when read as clock digits. The food candidate at 103–136 s matches footage at 63–96 s. One food row at 196–230 s is not explained. The cause is unconfirmed.
- Added an isolated prototype and 15 tests under `tests/` for window mapping, overlap merging, strict clock parsing, ambiguity labels and frame labels. No engine or frontend file changed and no timestamp correction exists anywhere.
- Roadmap: EVD-015 and EVD-016 completed. New tasks EVD-017 to EVD-021 and BUG-002. EVD-010 now depends on EVD-017 and no longer on EVD-009, which removed a circular wait.
- Verification: 83 of 83 backend tests. Replay of the V2 envelope matched. Ledger unchanged at 76 calls, 363,183 input and 20,297 output tokens and 24,243.218 reserved YouTube seconds. Studio and its worker were not touched.
- Next: EVD-017 needs approval. Without approval, EVD-018.

### December 4, 2026 · Central roadmap

- Added [ROADMAP.md](ROADMAP.md): 96 tasks with stable IDs, priority, status, verification state, dependencies, acceptance criteria and evidence. 29 are completed, 47 pending, 6 blocked and 14 deferred. AGENTS.md now sets the steps before, during and after every task.
- Statuses were checked against the code, `git log` and a fresh run of the backend suite (68 passed), not only against earlier documents. The earlier pending list in PROJECT_STATUS.md now points to roadmap IDs. Historical entries are unchanged.
- Documentation only. No application code changed, no provider request was made, and Studio and its worker were not touched.
- Next: EVD-015, the offline look at why the provider placed the travel reveal beyond the end of the source.

### December 4, 2026 · Single-request V2 Travel verification

- Checked quota, cooldown and worker activity. The exact approved request completed once with no retry, additional planning or sampling change. The ledger recorded 5,637 input and 791 output tokens. Studio and its worker stayed active.
- Kept two rows and rejected the third for both timestamps exceeding the source duration. The valid rows broadly overlap opening footage, with timing and description limits visible in the decoded samples. The 0–60 s recommendation misses the late arch and was scoped to a source excerpt.
- Replayed the redacted response and verified an exact cache hit with provider admission and transport blocked. Both checks added zero provider requests. [Result and local review bundle](OBSERVATION_TRAVEL_RESULT.md)

### December 4, 2026 · Observation contract and timestamp reliability

- The previous schema advertised observation fields without requiring them in each row. V2 aligns the schema and validator, saves bounded diagnostics and supports offline replay.
- Archived reports and cache records do not contain the eight original rejected rows. The historical travel range was already outside the source on arrival. Its provider cause remains unresolved.
- Expanded claim detection catches the food trial's completeness phrasing. The recommended footage remains reviewable with a scoped description. The single-request verification has not run. [Contract and budget](OBSERVATION_CONTRACT.md)

### December 4, 2026 · Controlled temporal evidence run

- Food and travel each ran a control and trial with matching model and native media settings. All four requests completed, and each exact cache repeat made zero provider calls. Studio and its worker stayed active.
- Both trials returned four independent observation rows and retained zero. Travel proposed the arch outside the source. Food's purported complete process still ended during preparation or early cooking. Six local comparison renders confirm both payoffs are absent.
- The report records measured usage, request and candidate outcomes, coverage limits and the local review bundle. Hold further sampling experiments until the invalid-row and grounding findings have been reviewed. [Run record](TEMPORAL_LIVE_RESULTS.md)

### December 4, 2026 · Visual evidence and temporal grounding

- Trace separation now covers raw candidates, independent observations, validation, the planning pool and the selected intervals. Model observations remain labelled, and retained evidence can extend beyond accepted candidates.
- Replayed legacy failures and exercised changed behaviour with mocked provider responses and reviewed food and travel windows. Full and compact both assembled the reviewed intervals locally. No autonomous discovery claim follows from this.
- The proposed four-request comparison holds native media, 0.25 fps sampling and the model fixed. Offline admission capture estimates 69,516 input tokens reserved and 587.732 YouTube seconds. Await approval before sending any provider request. [Protocol and budget](TEMPORAL_EVIDENCE.md)

### December 4, 2026 · Source routing and analysis cache

- Reproduced the two gaming routes using the saved titles. Studio now identifies source metadata by video ID and ignores editable project titles during analysis.
- Cache entries fingerprint the actual request and validation settings. Evidence and planning are tracked separately. Studio publishes cache entries only when its successful job import is committed.
- Legacy rows remain available for inspection and do not automatically replay. No editorial prompts, render logic or full-schema defaults changed. [Compatibility details](ANALYSIS_CACHE.md)

### December 4, 2026 · Editorial quality evaluation

- Audited all 11 exports against local media and saved plans. Kept AI scores and assisted versions separate from the blank ratings.
- Prepared an anonymous viewing package and an optional blind preference between the two saved food cuts. The final report ranks missing payoff evidence and unsupported editorial claims ahead of planner changes.
- Read-only counters showed zero additional Gemini usage. Studio and the worker remained active, and both earlier quota-deferred jobs were already completed. No implementation changes are planned until reviewers return ratings. [Evaluation baseline](EDITORIAL_EVALUATION.md)

### December 4, 2026 · Editor regression hardening

The scripted browser checks from the editing sprint lived outside the repository and `tests/browser_story_smoke.mjs` targeted removed selectors. They are replaced by a persistent suite: `tests/run_browser_regression.py` starts an isolated Studio (API 8011, web 3012, own storage, quota state and web build, blank Gemini key), generates footage whose picture and sound encode the source second, runs seven suites from `tests/browser/` on a shared DevTools driver, and stops everything afterwards. Coverage, options and limits are in [STUDIO.md](STUDIO.md#browser-regression-suite).

The suite found six defects in the editors, all fixed in the web interface. The engine, API and timeline mapping are unchanged.

| Defect | Fix |
| --- | --- |
| Delete removed the selected segment while focus was on an unrelated button, tab, slider, checkbox or the shortcut list | Delete acts only from the page or from the selected segment's own button or block |
| A highlight cue was not marked current, and not shown over the preview, after navigating to it when the cut start was not a round number (22.34 + 1.2 − 22.34 < 1.2) | The playhead offset is rounded before comparison |
| Deleting a project showed "Record not found" in place of the "Project deleted" notice | The action no longer reloads the project it just deleted |
| Trim handles allowed a 0.5 s highlight or single-segment story that Save then refused, since the server minimum is 1 s | Highlight handles stop at 1 s. A story segment keeps whatever the story needs to reach 1 s, and Save explains a shorter story |
| The highlight preview stayed on the old source position when the cut start changed or was undone before any scrub | A paused preview follows the cut, as the readout already did |
| Ctrl+Z or Ctrl+Shift+Z with nothing to undo marked the editor as edited, so leaving asked to discard changes | Empty undo and redo do nothing |

Ctrl+S while a dialog is open now also suppresses the browser's own Save Page.

| Check | Result |
| --- | --- |
| `python -m unittest discover -s tests` | 56 passed |
| `tsc --noEmit` | Passed |
| Production build (`next build`, sandbox output folder) | Succeeded |
| Browser regression, two consecutive full runs | 129 of 129 both times, about five minutes each |
| axe WCAG 2 A/AA, four views, Light and Dark | No violations |
| Export integrity | Decoded frames and tone match the mapping at 0.5×, 1× and 2×; Light and Dark exports of one timeline decode identically |
| Sandbox provider usage | No calls, 0 YouTube seconds |
| Live Gemini ledger before and after | 8 requests, 32,908 tokens, 562.898 YouTube seconds, unchanged |

All of this ran against the sandbox. Nothing was validated against the live Studio's data. The live Studio was restarted earlier the same day on the `dd01a3a` build, while its queue was idle, and does not yet serve these six fixes. A restart with `start.cmd` rebuilds and serves them: check that no job is queued or running on the Activity tab first, since a restart interrupts a running render or analysis. Saved projects and timelines need no migration. A saved highlight shorter than 1 s could not exist, because Save already refused it.

Limits: Chrome on Windows only. The analysis dialogs, touch input, burned-in caption wording and the temporary ASS file are not covered. End trim handles expose no `aria-valuemax`. Arrow keys still seek while a plain button has focus. Undoing every edit leaves the editor marked as edited.

Next: independent ratings from the review pack, then the food payoff gap.

### December 4, 2026 · Interactive editing

Both editors gained a direct-manipulation timeline on top of the existing mapping: drag to reorder story segments, trim handles on every block, scrubbing on the ruler, zoom to 400%, and separate source and output readouts. A shared history (`apps/web/app/editor-tools.tsx`) gives undo and redo to both editors, with one step per drag and per burst of typing. Shortcuts cover play, seek, undo, redo, save and segment removal, and stand down while a field has focus. The segment list and inspector collapse. Caption lists have previous and next cue controls and mark the cue under the playhead. The track is `apps/web/app/segment-track.tsx`. The engine, API and timeline validation are unchanged.

One behaviour changed: in the highlight editor, moving the cut's start now shifts its cues at once so they stay on the same source moment in the preview, the caption track and the export. Before, the shift happened only on save and only if no cue had been edited.

Verified in Chrome against a sandbox copy of Studio (copied projects, spare ports, zero analysis requests; the usage ledger was byte-identical afterwards and the live ledger stayed at 562.898 s):

| Check | Result |
| --- | --- |
| Widths | Two cuts of 10 s and 32 s drew at 23.8% and 76.2%. |
| Drag reorder | Order changed in the track and the list; playback began at the new first cut's source time (21 s). |
| Trim handles | 150 px on a 1,340 px, 42 s track moved the source end by 4.70 s (expected 4.70). The start handle moved 2.23 s (expected 2.23). At 2× speed a 100 px drag moved 3.88 source seconds (expected 3.88). The numeric fields and labels agreed each time. |
| Undo and redo | Reorder, both trims, speed, layout, audio, caption text, duplicate and Delete each reversed in one step. Typing four characters was one step. |
| Shortcuts | Space and K toggled playback; arrows moved the playhead 1 s and 5 s. With focus in a text field, Space, a letter, Delete and an arrow changed only the text. Ctrl+S saved from inside a field. |
| Appearance | Switching mid-edit left the draft, selection, playhead and history unchanged, and playback continued. |
| Highlight trim | Start moved 19.32 to 23.47 s; cue two moved from 6.10 to 1.95 s, the same source moment. Three arrow presses on the end handle were one undo step. |
| Export | The reordered story exported at 34.00 s and, after another trim, at 30.97 s with a new media revision in both the player and the download link. Decoded frames at 1 s and 25 s matched the source at 22 s and 108 s. The highlight exported at 46.17 s for a 46.15 s cut. |
| Layout and accessibility | No overflow at 1280 × 720, 1366 × 768 or 1920 × 1080 in either appearance. axe-core reported no violations in either editor after two fixes. No console errors. |

Screens are in `storage/validation/editor-sprint/shots` and six short interaction recordings in `storage/validation/editor-sprint/recordings`.

Limits: left-edge trims ripple, so later blocks shift and the handle does not stay under the pointer. Segments cannot be dragged between tracks or overlapped. There is no snapping, no resizable panel width and no adjustable timeline height. Touch input was not tested. The frontend has no unit-test runner, so these checks are scripted browser runs, not part of `unittest`. `tests/browser_story_smoke.mjs` predates the frontend redesign and still targets removed selectors. The running Studio serves the previous build until it is restarted.

### December 4, 2026 · Appearance stabilisation

The confirmation dialog now opens with focus on Cancel; a modal dialog otherwise focuses Close, its first control. An axe-core audit of 18 views (nine per appearance, 1366 × 768) first reported three issues and now reports none: the clip preview button's name omitted its visible duration, the sidebar, preview, segment rail and inspector landmarks were unnamed, and the caption and segment tracks carried a label without a role. No contrast violations were reported in either appearance.

Light mode at 1280 × 720 and 1366 × 768 showed no horizontal overflow or clipped controls across dashboard, setup, Settings, clips, captions and both editors. Native selects resolve `color-scheme` to the active appearance, and to dark inside the draft monitor. Browser tooltips are drawn by the operating system and were not restyled. One unchanged timeline was exported once in Light and once in Dark: the decoded video and audio MD5 values were identical across the two render jobs. All checks ran in a sandbox copy of Studio on spare ports with no analysis requests. Screens are in `storage/validation/editor-sprint/shots`.

### December 4, 2026 · Gaming and food live validation

Both queued analyses ran at the reset on the first attempt. Gaming gave one cut and food two; all were approved and exported through Studio in Chrome. Decoded frames showed every automatic export padded with black, so automatic plans now recommend blurred fit instead of full frame (`engine/editorial.py`, `engine/director.py`, `engine/evidence_plans.py`, `engine/story_selection.py`, and `studio/store.py` for saved analyses). Full frame remains a manual choice. A rerun export failed because the cut ended 40 ms past the picture stream; render validation now clamps up to 0.5 s (`END_SLACK` in `engine/timeline.py`). The review pack numbered exports per project and overwrote two when projects shared a source; it now numbers per source.

Verification: 56 tests pass. Five exports played in Studio. Reruns as new projects produced blurred-fit exports with zero render-time Gemini tokens. The four schema requests succeeded. [Results](BENCHMARKS.md) · [Schema pairs](GEMINI_RELIABILITY.md)

Open: no automatic food cut reaches the finished dish. Uncropped 16:9 still fills a third of the frame. No captions without a subtitle file. Routing changed with the project title. Compact and full disagreed on the one pair with a real choice. Human sheets are blank.

### December 4, 2026 · Light, Dark and System appearance

Studio now has three appearances through `next-themes` (class on `<html>`, default System, stored as `clipr-appearance`). All 40 colour literals in `studio.css` rules became semantic tokens with a Light set in `:root` and a Dark set in `.dark`. Light uses a darker green accent (#36730a, 5.8:1 with white text) and Dark keeps lime (#b3eb57, 12:1). The draft monitor and export preview are scoped to the dark tokens in both. The switcher (Sun, Moon, Monitor) is in the sidebar footer and in Settings. Dark input borders were raised from 2.3:1 to about 3:1, and the timeline playhead is 2 px with a halo.

Verified in Chrome at 1440 × 900 against the live API: first launch followed emulated OS dark and light; System followed a live OS change; Dark and Light applied at once, survived reload and a full Studio restart; the first animation frame already carried the stored appearance with the OS set to the opposite; an unsaved title stayed in the highlight editor and the discard prompt still appeared; source playback kept running through three switches (21.28 s to 24.00 s, never paused); `/api/usage` was byte-identical before and after; no console errors, warnings or hydration messages. Screens for dashboard, setup, processing, clips and export, dialog, Settings, captions and both editors are in `storage/validation/theme`, with three dark-only before captures.

Not checked: a full screen-reader pass, browsers other than Chrome, and widths below 1440 px in Light. The confirm dialog focuses Close instead of Cancel in both appearances; that predates this change.

### December 4, 2026 · Professional Studio frontend

- The browser audit covered ten views. The new Studio keeps actions and data visible where they are needed, separates processing from clip review and puts live draft playback above the mapped ruler.
- The source and caption workflows use the existing API. Local fixtures reproduce the education and travel editing paths, with the active quota queue untouched.
- Local before-and-after screenshots and browser evidence are recorded under `storage/validation/ui-sprint`. Review the visual and accessibility limitations before planning the next UI iteration. [Sprint report](STUDIO_UI_SPRINT.md)

### December 4, 2026 · Live evidence coverage preparation

- Reconstructed the historical travel settings from the completed Studio job. The two comparison arms have matching video and schema fingerprints and different prompt fingerprints. Both were deferred before the Gemini call. No source timestamps from review were included.
- The audit records Gemini's timed claims before timestamp validation and fingerprints the evidence supplied to each planning schema. Actual provider frame timestamps remain unknown. The regression exercises a dropped out-of-range observation and validates the matching request inputs and separate arm caches.
- The local Studio worker is active. Let it process both existing jobs when eligible, then archive their first successful analysis and export before editing. After that, run the controlled travel pair and compare full and compact on each untouched report. Record editorial outcomes separately from tokens, numeric validation and assisted edits.

### December 4, 2026 · Editorial intelligence audit

- Neither saved-evidence Director run received a timed rock-arch observation. The initial visual request nominally sampled the reveal window but persisted no relevant range. Its only recorded rejected candidate began outside the source. A chronological two-cut story fits the original duration bounds.
- Both planners reuse observations and role sequences from valid saved story proposals. These associations remain unverified. The fresh visual prompt asks for located outcomes without expanding the constrained schema. No fresh Gemini call was made in this checkpoint.
- The education export retained all nine cues. Local PCM correlation and frame time inspection found no accumulated drift. The cached local ASR cross-check recovered the restored narration and flagged small wording differences for listening review. Caption modes and audio sync code are untouched.
- The extended review pack is `storage/validation/review-editorial-intelligence-2026-12-04.zip`. Independent ratings remain blank. After quota admission, archive each original gaming and food result before any correction, export and inspect the autonomous edit first, then compare the full and compact planners against the same saved evidence. Keep the full schema as default.

### December 4, 2026 · Editorial completeness and caption fidelity

- Studio now flags missing or unverified payoffs using reviewed source ranges. Reviewing a proposed boundary change opens an editable draft and preserves the previous revision. The travel draft required a separate rock-arch cut because continuous extension exceeded the target limit.
- The caption comparison detected omitted and substituted words in the prior education revision. The repaired copy uses verbatim reference wording and retains all nine cue boundaries. Caption modes and findings are advisory and saved manual wording stays editable.
- Both corrected MP4s were rendered locally with zero Gemini calls. The new archive is `storage/validation/review-editorial-fidelity-final-2026-12-04.zip`. It contains original revisions, both repairs, inspection evidence and blank independent scores.
- Next check the gaming and food queue after quota admission, validate the located payoffs against the actual media, then run their full-versus-compact comparisons. The existing gaming trailer still lacks a demonstrated gameplay HUD check.

### December 4, 2026 · Local quality and regression checkpoint

- Measured the letterbox correction, two-cut travel variants and education re-export. Found that the travel highlight does not reach the advertised scenic payoff. The education caption correction preserves timing but omits part of the spoken sentence. Reported the one-frame education video offset separately.
- Added regressions for the combined Gemini schema, narrow source-end rounding, real multipart upload above 10 MB, human-readable queued-job failures, millisecond subtitle offsets and export preview version replacement. Earlier sampled letterbox checks still apply.
- Measured compact token savings of 63.8% on travel and 51.1% on education. Full remains the default. Included attribution, timelines, measurements, schema figures and blank independent ratings in the review pack.
- Gaming and food have clearly labelled local layout checks. Their live Studio analyses and controlled full-versus-compact pairs are still pending. The trailer excerpt has no sampled HUD, so it cannot establish HUD preservation. Mandarin edit continuity needs independent review.

### December 3, 2026 · Stabilisation and live story acceptance

- Added quota-accounted connectivity probes, request metadata, compact evidence-ID compilation, cached evidence provenance and a labelled deterministic fallback. The full schema remains the default after the small comparison.
- A minimal JSON timeout and an early compact HTTP 503 established two different failure modes. Both full and compact story requests later succeeded. The compact plan used 879 measured tokens, compared with 1,694 for full, and both used zero YouTube video seconds.
- The compact live plan passed browser playback, approval, 450-frame export, reordering and re-export with zero additional Gemini calls. Decoded picture samples matched the original source ranges. Authorised education and Malayalam speech exports and a captioned Blender check supplement the silent scenic story.
- Blank independent review sheets and attributed MP4s are packaged in `storage/stabilisation/review/clipr-independent-review.zip`. Leave human scores blank until reviewers compare the exports with their sources.
- Prepared a dedicated Oracle runtime and systemd templates. No deploy or host changes were made. Capture read-only host inventory before selecting resource ceilings. [Oracle deployment readiness](ORACLE_READINESS.md)

### December 3, 2026 · Editing Director and browser workflow

- Studio supports Auto, Continuous highlight and Story with optional pacing and preferred duration. The Director applies flexible category guidance and compiles reviewed fields into existing timelines.
- CLI saved-evidence mode can plan against matching analysis and permitted captions without consuming YouTube input duration. Tested cache replay and approval, rendering and reordered re-export using a mocked provider response. The two renders made no additional Gemini calls.
- Found that an injected endpoint-security script blocked browser parsing. The local test runner filters that request in its isolated Chrome session. Dashboard, edit, source preview and MP4 playback were exercised through the production Next.js build, FastAPI and a separate worker.
- The EduWiki live video attempt was deferred before contacting Gemini. A single saved-evidence request returned HTTP 503 with no token meter. The tests establish the application workflow. Live AI output quality and independent editorial scores remain pending.
- Resume with the evidence comparison in [BENCHMARKS.md](BENCHMARKS.md) after quota resets. Collect separate human ratings for continuity, pacing and source meaning using `engine.editorial_review`.

### December 3, 2026 · Ordered story editing and export

- Added version 3 timelines, the shared source/output map, and a version 2 highlight migration. Segment IDs preserve the identity of repeats and edits. The existing approved-job and immutable source paths handle story export.
- Studio can convert a highlight, edit cuts and captions, preview the source sequence, and reorder using buttons. The local browser source preview omits the export composition. Use the final MP4 to review exact framing and caption appearance.
- The API and worker round trip passed. Headless Chrome did not load the dashboard in the browser check, so cross-cut playback still needs browser verification.
- Decoded two-cut regression exports confirmed order, tones, captions, correct frames and preserved source bounds in both directions. A separate EduWiki run compared one filtergraph against intermediate MP4 concatenation.
- Optional Gemini stories reuse the existing analysis request. A live video request was deferred by the shared duration allowance. Transcript attempts returned HTTP 503, so the updated response format remains verified with mocked responses only.
- Next run the approved provider comparison from [BENCHMARKS.md](BENCHMARKS.md) when the shared allowance resets. Check each AI story for evidence and continuity against the actual source. Continue subject-aware framing and cross-platform performance checks after that review.

### December 3, 2026 · First Phase 4 implementation

- Added local category hints and explainable routing using supplied metadata and permitted captions. The Studio worker sends the project title and optional category override to the existing YouTube engine.
- Extended the editorial response in the same request. Analysis reports preserve local hints separately from model observations. Transcript-only results exclude visual and audio claims. Category weights and the original model score are saved for review. Hybrid retains selective visual checks and preserves transcript evidence when a candidate is refined.
- Added full-frame framing with an editable Studio default for protected content. The layout preserves source edges and fits the original composition inside the vertical canvas. Caption and audio recommendations remain advisory.
- Tests cover captioned travel routing, mixed category hints, audio and visual evidence isolation, Studio candidate defaults and pixel-level edge preservation. The updated response schema has local coverage. Live provider validation and independent editorial ratings are pending.
- Next implement an ordered source-segment timeline with explicit cut order and clip-relative captions. Begin with a two-segment test that verifies reorder, original audio, boundary timing and re-export. Keep the Phase 3 single-interval path supported.

### December 3, 2026 · Phase 4 scope and audit

Preserved the Phase 4 brief and checked the actual YouTube routing, Studio configuration, timeline validators, render path and tests. Recorded the current gaps and ordered implementation steps. This checkpoint changed documentation. The first coding task is a local classifier with evidence and unknowns, followed by routing integration.

### Phase 3 baseline · `b2a1b33`

Studio, durable jobs, editing, caption templates and export were delivered. Chrome played an approved export. A subtitle correction saved in Studio was rendered from local media. The baseline passed 21 tests and the production frontend build. The [Phase 3 benchmark record](BENCHMARKS.md) includes the authorised sample, measurements and remaining quality work.

## Update this log when stopping work

Add a dated checkpoint after a meaningful implementation, benchmark, decision, or blocker, and update the affected task rows in [ROADMAP.md](ROADMAP.md) in the same commit. Keep the resume section current. Record the change and related paths, the commit or branch when available, the exact verification command and result, and the next action. Put product status in [PROJECT_STATUS.md](PROJECT_STATUS.md), measurements in [BENCHMARKS.md](BENCHMARKS.md), and lasting design choices in [DECISIONS.md](DECISIONS.md). Keep unsuccessful and deferred results distinguishable from measured successes.

```markdown
### YYYY-MM-DD · Step and status
- Changed
- Verified (command, fixture, result)
- Decisions or blockers
- Next concrete action
```
