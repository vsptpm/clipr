# Autonomous development programme, December 11, 2026

Owner away until 19:00 IST; local autonomous development approved, with standing limits: no Gemini or paid request, no new model or dependency, no infrastructure change, no live restart, no change to owner data or production defaults. This report covers the work from the release of `v0.1.0-mvp` to the end of the programme.

## Summary

- **The live MVP is untouched.** The live Studio (API 8010, web 3011, build `dc15cbc`, pids 7943/7945) ran throughout with no restart. The `v0.1.0-mvp` tag still points at `7bc9cf8`. The live database passes `quick_check` with 9 projects and 44 clips. The release backup is intact (see [Owner data and live MVP](#owner-data-and-live-mvp)).
- **Sprint 26, the UI refinement, is committed (`1894b56`) and running in the dev Studio, not live.** An independent review found 7 should-fix defects and no blockers; all 7 were fixed before the commit.
- **Sprint 30 (English transcription speed):** batched decoding is 1.9–2.3× faster on full-length podcasts. It is not integrated: it uses about twice the memory, loses sentences at chunk joins and changes words inside recommended clips. The current default is unchanged.
- **Sprints 27–28 (`d5e0c22`)** add an experimental ranking and stricter English story completion behind a flag that is off by default. Story completion fixes the three known defects on recorded runs. The experimental rank is **not** better (Spearman 0.08 against 0.10 with owner ratings, n = 16), so it stays disabled with no further weight tuning.
- **Sprint 31 (`84b4e31`):** a read-only feedback summary. Its persistence is verified in the dev copy.
- **Sprint 29 (visual and audio scoring) is deferred:** no local signal was found that separates good clips from bad (EVD-030).
- **Dev Studio:** http://127.0.0.1:3020 (API 8020), a copy of owner data with Gemini disabled. It is left running for owner review.

## Commits

| Commit | Content |
|---|---|
| `84b4e31` | Sprint 31: passive editorial feedback summary (read-only) |
| `d5e0c22` | Sprints 27–28: experimental editorial variant behind `fuse(experimental=True)`, off by default |
| `1894b56` | Sprint 26: UI/UX refinement (UIX-042 to UIX-051) with the review fixes |
| `8ddf478` | Fixes: INF-014 orphaned stage processes ended at worker start-up; TST-011 poster 404 for deleted projects and a clear 5xx message; EVL-024 decision-only saves separated in the feedback summary; INF-015 opt-in render-first queue (`CLIPR_STUDIO_RENDER_FIRST=1`, off by default) |
| `98c4634` | Docs checkpoint: roadmap, status, work log, this report |
| `63125d9` | System panel (UIX-054): read-only health, storage and job queue in Settings |
| `153d0b6` | Sprint 30 report (LFA-014): batched decoding refused; English default kept (owner decision) |
| `4395fef` | UIX-053 export status separated from project status; UIX-055 Show in Finder and export outcome labels; INF-017 backup registry and `verify`; review-key typing check. **Code candidate for v0.1.1** |
| *(final docs commit)* | Roadmap, status, work log, [RELEASE_v0.1.1-rc.md](RELEASE_v0.1.1-rc.md), this report |

Every commit is pushed to `origin/main`. The tag was not moved, and nothing was force-pushed.

## Completed and deferred

**Built and verified in this programme. None of it is live or owner-accepted.**

| Sprint | Tasks | State |
|---|---|---|
| 26 UI/UX | UIX-042 to UIX-051 | Sandbox verified, independently reviewed, committed; owner visual review pending |
| 27–28 story completion | EDT-035, EDT-036, EDT-038 | Offline verified behind a flag; acceptance waits for EVL-022 owner decisions |
| 27 ranking | EDT-032 (tried), EDT-033 | Not better than the baseline; kept disabled |
| 30 transcription speed | LFA-014 | Full-length speed, memory and difference measured; batched decoding about 2× faster but refused (missing text at joins, changed words in recommended clips); not integrated |
| 31 feedback | EVL-023 (new), EVL-024 | Unit tested and checked for persistence in the dev copy; decision-only saves separated from edits (`8ddf478`) |
| Reliability | INF-014, TST-011, INF-015, INF-013 (reviewed) | Fixed and unit tested; INF-014 re-tested in the dev copy; render-first stays opt-in |
| Housekeeping | INF-016 | 4.0 GB of unreferenced failed test sandboxes removed (owner approved) |
| Operations | UIX-054 (new) | Read-only System panel in Settings: health, storage by category and job queue (see below) |
| Project status | UIX-053 | A failed or cancelled export no longer marks a usable project Failed. Source, analysis and export status are reported apart, and an export problem is shown as its own note. Unit tests |
| Export usability | UIX-055 | Show in Finder for finished exports (path-guarded, arguments as a list). "This export failed/was cancelled. The earlier MP4 is kept." The earlier file is never cleared by a failed render (media is only set on success). Unit test |
| Backups | INF-017 | `studio.backup snapshot` verifies the copy and records it in `backups.jsonl`; `verify` re-checks read-only; the System panel shows the last verified backup. No secrets stored. 6 unit tests; dev snapshot and verify shown as OK |
| Review keys | UIX-048, UIX-050 (verified) | Covered by the browser suites: previous/next, A/R/E, Esc, opt-in auto-advance, keys ignored on focused buttons, in menus, dialogs and the editor. New check added: A and R typed into the rejection note stay in the text field and decide nothing |

**Deferred, with reasons**
- **Sprint 29, visual and audio scoring:** no discriminating local signal (EVD-030). Forcing a score would be unsupported.
- **Flexible 15–90 s durations in Studio (EDT-042):** built offline only; they need an owner viewing first.
- **UIX-042 live check and download reuse (UIX-052):** a live check makes real YouTube requests, and download reuse needs `engine/` changes.
- **Clamping time fields on blur:** the tests require invalid entries to be blocked at Save with a message rather than silently corrected.
- **EVL-022 stays open:** the owner has not decided on the 5 clips. No rating was invented.

## Sprint 26: UI/UX

Changes:
- **Find clips panel:** all four analysis modes, each badged "On this Mac" or "Sends … to Google Gemini". Gemini is disabled, with the reason shown, when it is not configured, and every Gemini path still goes through the consent dialog.
- **Fast review from the preview:**
  - Approve, Reject, Undecide, Edit, previous/next, and an "N of M" position.
  - Keys A, R, E, ↑, ↓ and Esc. They are guarded against fields, buttons, menus, dialogs and the editor.
  - Filters with counts, and auto-advance (off by default).
- **Dashboard:** search, sort, filters and totals. Known development-check prefixes are marked.
- **Editor:**
  - fills the window;
  - resizable side panels, fitted to the window, with keyboard and Home/End support;
  - timeline zoom;
  - time fields accept seconds or m:ss;
  - caption cue times can be set from the playhead.
- **UIX-042:** an early language suggestion through `GET /api/youtube/language`. One lookup runs at a time, with a 15 s deadline and a case-safe cache. Weak answers expire after 6 h. It never overrides the chosen language, and `CLIPR_LANGUAGE_LOOKUP=0` turns it off.

**Independent review** (Fable, using the rendered dev app and the diff) found 7 should-fix defects:
- the lookup was not capped (it makes about 6 HTTP requests);
- cache poisoning;
- clipped cue fields;
- panel widths not limited to the window;
- arrow keys taking over page scroll;
- review keys firing while a button had focus;
- development-check detection too broad.

All 7 were fixed, plus the nits apart from blur clamping. Details are in [UI_AUDIT_SPRINT26.md](UI_AUDIT_SPRINT26.md).

**Screenshots** (light and dark at 1280, 1440 and 1920):
- before: `storage/validation/sprint26/before/<theme>/<width>/<page>.png` (60);
- after: `storage/validation/sprint26/after/…` (66, including the new Find clips and caption-cues pages);
- side-by-side comparisons (before above, after below) for the dashboard, project clips, clip preview, highlight editor and new project, at 1440 in both themes: `storage/validation/autonomous/compare/`.

## Test results

| Check | Result | Evidence |
|---|---|---|
| Unit (`python -m unittest discover -s tests`) | **643 / 643 OK at `4395fef`** (623 at `1894b56`) | `storage/validation/autonomous/unit-final5.log` |
| TypeScript (`npx tsc --noEmit`) | Clean | — |
| Dev production build (`serve.sh build`) | OK | `storage/dev/sprint26/build.log` |
| Browser regression (14 suites) | **194 / 194 at `4395fef`**, and 193 / 193 and 194 / 194 on the runs in between. Earlier, at `1894b56`: 192 / 193, when the workspace delete check failed once (TST-011, cause since fixed) | `storage/validation/autonomous/browser-final5.log` |
| Accessibility (axe, WCAG 2 A/AA) | No violations: dashboard, project page, source assets, processing list, highlight editor, story editor (light) | workspace suite |
| Sandbox provider usage | None; 0 YouTube seconds | browser log |

## End-to-end exports in the dev Studio

These are real MP4 exports through the dev API and worker, from copied sources.

To get past the render guard, two English clips were approved temporarily in the dev copy and set back to pending afterwards. These are not owner decisions.

| Clip | Language | Cut | Output | Video | Audio | Black frames | Render |
|---|---|---|---|---|---|---|---|
| `2343a582` EVL-022, 351.2–407.6 s | English | 56.40 s | 56.40 s | H.264 1080×1920 9:16, starts at 0 | AAC, starts at 0, 56.40 s, mean −19.2 dB, peak −2.9 dB | None | 80.2 s |
| `7abe9140` Thiruvananthapuram push day, 361.0–412.3 s | Malayalam | 51.31 s | 51.30 s | H.264 1080×1920 9:16, starts at 0 | AAC, 51.30 s, mean −19.3 dB | None | 88.2 s |
| `7e6fcfef` EVL-022 (cancel, then retry) | English | 15.67 s | 15.67 s | H.264 1080×1920 | AAC, 15.67 s, mean −19.7 dB | None | Retry 12.0 s |

Render times are inflated: the Sprint 30 measurement and the test suites shared the CPU (load average 10–12).

**Captions and framing**, from frame sheets in `storage/validation/autonomous/e2e/*-sheet.jpg`:
- **English:** opens on the two-person shot over a blurred fill, then the automatic framing switches to a crop on the speaker. Two-line captions follow the speech.
- **Malayalam:** the whole three-person picture over a blurred background, with two-line Malayalam captions.

**Audio and video sync:** in every output both streams start at 0 and have equal lengths. Earlier today the Kochi clip `15f774e4` was also verified (52.5 s, Malayalam captions).

**Cancel and retry:** the cancelled job showed `cancelled` and the retry completed. The retry is a new job, and the clip's media points at it.

**Crash recovery:** I hard-killed (SIGKILL) the dev worker mid-render.
- On restart the job was marked failed with "Previous worker exited before completing the job", and a retry completed in 14.1 s.
- **Defect found (INF-014):** the render subprocess outlived the killed worker, finished, and left an unattached 7 MB output in the failed job's folder. A normal (SIGTERM) shutdown stops its child processes.
- **Fixed in this programme (not live):** at start-up the worker now ends processes whose arguments name an interrupted job's folder. The test was repeated: 2 orphans were ended on restart, nothing was published, and the live worker (pid 7944) was untouched. There is a unit test in `tests/test_worker_resources.py`, and the logs are `storage/validation/autonomous/e2e/recovery{,-fixed}.log`.

**Transcription recovery (dev copy, 17:25):** I hard-killed the dev worker during a local Malayalam transcript of the 16-minute Paalukachal project, after part 1 of 4.
- The orphaned recogniser (`python -m engine transcript …`, pid 37389) was ended by the restarted worker.
- The job was requeued as "Continuing after a worker restart. Finished parts are kept.", resumed from part 1 of 4, and completed 32 s after the restart with a transcript.

Log: `storage/validation/autonomous/e2e/recovery-transcript.log`.

**Persistence:** decisions, reasons and exports survived a dev API restart (Sprint 31 check below).

**Source immutability:** the source files' hashes are unchanged before and after (`1f38d7d7…`, `66b8a11c…`).

**Full workflow (dev copy, 17:56–17:58), the final candidate code from start to finish:**
1. A new project "[Dev] E2E workflow check" was created from a local video (the Kochi vlog copy, Malayalam, Lifestyle, Minimal captions, 3 clips, 60 s).
2. The source was uploaded with the rights confirmation.
3. Smart offline completed: 7 stories refined, 3 passed, 2 recommended.
4. One clip was approved and exported in 22.1 s. The MP4 is 58.67 s, matching the cut, H.264 1080×1920 and AAC, both starting at 0, with two-line Malayalam captions over a blurred whole picture (`storage/validation/autonomous/e2e/workflow-sheet.jpg`).
5. Project status was OK with no export issue, and the areas were reported apart (analysis completed, export completed).
6. The uploaded source hash (`d2538570…`) equals the original.

## Rollback compatibility

- **Schema:** after the new code had written to the dev copy, its schema (tables, indexes and SQL) was identical to the live database's.
- **Old code on new data:** the `v0.1.0-mvp` code (`git archive` of the tag, in a scratch folder) was started on port 8030 against a copy of the post-change dev database. `/api/projects`, `/api/status` and a project detail all answered 200, with 9 projects and 44 clips. The server was stopped afterwards.
- **Configuration:** `.env` is unchanged, and the new environment variables are optional.

## System panel: read-only and cheap

- **Speed:** five cached calls took 27, 4, 2, 2 and 2 ms; three forced refreshes took 7–9 ms.
- **Read-only:** no file under the dev Studio folder changed or appeared, apart from SQLite's shared-memory file and the worker heartbeat.

## Final independent review

An independent reviewer read the changes since `v0.1.0-mvp` for data integrity, file access, backup handling, process cleanup, cancellation, accidental cloud requests, credentials, accessibility and export preservation. It confirmed six defects. All six were fixed in `3e543f7` (INF-018) with tests that fail on the old behaviour; no assertion was weakened.

| # | Defect | Fix | Test |
|---|---|---|---|
| 1 | Start-up cleanup (INF-014) killed any same-user process whose arguments mentioned the job folder, for example a shell or viewer | Only an orphaned (parent PID 1) `python -m engine` stage command naming the folder is ended, with its children | `test_worker_resources`: a re-parented stub stage is ended; a live child stage, a shell mentioning the folder and another job's stage survive |
| 2 | `GET /api/youtube/language` (contacts YouTube) and `GET /api/system?refresh=true` (walks storage) could be triggered by another site | Refused with 403 when the browser marks the request `Sec-Fetch-Site: cross-site` | `test_cross_site_gets_with_side_effects_are_refused` |
| 3 | `refresh=true` re-walked storage on every call, walks could run concurrently, and `quick_check` ran on every panel load | Refresh honoured at most once per 10 s; one walk at a time; database check cached for 60 s | `test_repeated_refresh_walks_storage_once`, `test_database_check_is_cached`, `test_storage_is_cached` |
| 4 | `studio.backup snapshot` wrote straight to the destination, so a failure could leave a partial copy | Copy and manifest staged as `.part` files, moved into place only when complete, cleaned up on failure | `test_failed_snapshot_leaves_nothing_and_retry_succeeds` |
| 5 | `studio.backup compare` failed when given the backup folder | Uses the same folder resolution as `snapshot` and `verify` | `test_compare_accepts_the_backup_folder` |
| 6 | A failed `verify` of any path hid an earlier good backup, and re-verifying an old copy reset its age | The panel shows the newest good backup, aged from when it was taken; a later failure of the same copy marks it Failed, a failure elsewhere is noted | `test_reverifying_an_old_copy_keeps_its_age`, `test_failed_check_elsewhere_does_not_hide_the_good_backup`, `test_failed_check_of_the_same_copy_marks_it_failed` |

The review confirmed no other defect in the areas listed. Export preservation, cancellation and retry were also checked by the end-to-end runs above; the dev copy runs with Gemini blanked (`serve.sh`).

After the fixes: unit 651/651 OK (`unit-final6.log`); browser regression 194/194 checks in 14 suites, sandbox provider usage none, 0 YouTube seconds (`browser-final6.log`). The dev API and worker on 8020 were restarted to load them; the dev web was not rebuilt (no frontend change). The live Studio was not touched.

## Sprint 28: story completion against the known defects

Recorded runs from `storage/validation/sprint27/`, default against experimental:

| Known defect | Default | Experimental |
|---|---|---|
| EDT-038, closing thanks (EVL-022 1672–1697 s, "…Thank you. Thank you very much.") | Offered (pick 2) | Not offered |
| EDT-035, set-up ending (EVL-022 "So there are two different aspects.") | Offered (pick 1) | Not offered |
| EDT-035, set-up ending (NASA "Well, in 2003, Rick was the division chief.") | Offered | Extended to a complete ending ("…for shuttle in the division office.") |
| EDT-036, subtitle-only input (NASA subtitle file) | 46 of 52 pass; picks unlabelled | 24 pass; all 5 picks labelled "uncertain: boundary from subtitle timing only" (`strict` offers none) |

**Caveats:**
- One new NASA pick carries "starts after an edit, mid-sentence".
- A question followed by a hedge still passes the set-up check (EDT-040).
- The EVL-022 middle third has no passing story in either variant (EDT-039).
- These are development readings, not owner ratings. The flag stays off.

## Editorial comparison (Sprint 27 ranking)

On the 16 owner-rated clips, Spearman correlation with the owner's ratings was 0.08 for the experimental rank against 0.10 for the baseline. Both are noise at that size. Spreading picks across the source changed nothing where it mattered: where a third had no pick, it also had no story that passed the gates. The ranking stays disabled (owner direction, December 11). Details are in [SPRINT_27_28.md](SPRINT_27_28.md).

## Sprint 31: feedback reporting and persistence

In the dev copy, one pending clip was rejected with the reasons "poor-ending" and "other" plus a note. The summary showed the change at once: rejected count +1, undecided −1, and the reasons and note counted.

After a restart of the dev API, the database row and the summary were identical. Setting the clip back to pending cleared the reasons, and every count returned to its start value apart from the revision counters.

**Limitation found, then fixed (EVL-024, `8ddf478`):** a decision change raised the clip revision, so the "revised" figures overstated edits.
- The summary now reports `savedBeyondFirst`, `resavedWithoutEdit` (saved again with an unchanged timeline, meaning a decision-only change or an undone edit) and `meanSaves`.
- `edited` stays the editorial figure.
- Its development filter now uses the same prefixes as the dashboard, so "[4K] Kochi vlog" counts as an owner project.

Evidence: `storage/validation/autonomous/s31/` and `tests/test_feedback_summary.py`.

## Sprint 30: English transcription speed (LFA-014)

**Verdict: faster, but not acceptable as run. It is not integrated, not even as an opt-in setting (owner rule: integrate only if accuracy is not materially worse).** Details are in [SPRINT_30.md](SPRINT_30.md).

These are full-length runs through the production transcript build (chunking and joining), comparing `BatchedInferencePipeline(batch_size=8)` at 4 threads with production (int8, 2 threads, beam 5, production voice filter):

| | EVL-022 (28.3 min) | NASA HWHAP 418 (65.6 min) |
|---|---|---|
| Wall time, production | 320.3 s (5.3× real time) | 686.4 s (5.7×) |
| Wall time, batched | 171.3 s (9.9×): 1.87× faster | 300.8 s (13.1×): 2.28× faster |
| Peak memory, production / batched | 1.87 / 3.34 GB | 1.82 / 3.60 GB |
| Words differing from production | 5.5 % (261 of 4,714) | 4.8 % (416 of 8,669) |
| Word start difference: median / p95 / share over 250 ms | 10 ms / 290 ms / 5.5 % | 10 ms / 280 ms / 5.3 % |
| Sentence-end pauses kept | 49 of 64 | 251 of 258 |
| Segments, production / batched | 486 / 68 | 634 / 138 |

**Why it is refused:**
- **Missing text:** whole sentences are lost at chunk joins on NASA (for example, a 37-word passage at 596 s, and wrong text at 1766–1770 s).
- **Changed wording in recommended clips:** 10 words differ inside 3 of the 5 recommended EVL-022 clips. Pick 5 loses a negation ("you're not doing it"), and pick 1's ending words change.
- **Different segments:** they become about 30-second blocks, because the batched pipeline defaults to no timestamps, which would change the rows the editorial rules and captions read.
- **Different settings:** the batched run used the pipeline's own voice filter, not the production one.

- **Sentence-sized segments are worse:** a follow-up run with sentence-sized segments (`without_timestamps=False`) drops a phrase about every 30 s, with 8.6 % (EVL-022) and 11.0 % (NASA) of words different.
- **Other settings tried on a 9-minute excerpt:** more threads alone give identical text and no reliable gain. Unbatched beam 1 is about 1.4× faster with 2.1 % of words different; it can't be judged without a reference.

**The figures are differences from production, not accuracy.** No human reference transcript exists on this machine: the NASA "reference" subtitle file is Clipr's own Whisper output, and EVL-022 has no saved YouTube captions.

A fresh production run reproduced the saved transcripts exactly. Production timings match the earlier quiet runs within 10 % despite a load average of 5–9.

**Next step, if pursued:**
- batched decoding with sentence-sized segments and the production voice filter;
- a human-checked reference;
- owner listening on the changed clips.

## System panel (UIX-054)

This is a read-only report in **Settings › System**, served by `GET /api/system` and implemented in `studio/system_status.py` and `apps/web/app/system-panel.tsx`. It loads when Settings opens and on Refresh, and never polls. It takes about 165 ms on the first call and 2–17 ms after that, because storage figures are cached for 60 s. Nothing is deleted.

- **Health:**
  - worker heartbeat (OK, Stale or Missing);
  - FFmpeg and ffprobe versions;
  - Whisper, Sherpa and the local selector;
  - database `quick_check` and size;
  - free disk;
  - last verified backup, which shows "Not recorded" because `studio.backup` keeps no record of its latest snapshot.
- **Storage:** source media, posters, exports and job outputs, transcripts, temporary artifacts, models and caches. Only temporary artifacts are marked as possible cleanup candidates.
- **Jobs:** counts by state, the job running now, and why queued jobs wait (one heavy job at a time, or scheduled for later). It also shows whether the experimental render-first order is on.

In the dev copy, Whisper shows "Missing". That's accurate: Studio looks for models beside its own storage folder, and the dev copy has none.

Tests: 7 unit tests in `tests/test_system_status.py`, plus a browser check with axe in light and dark. Screenshots are in `storage/validation/autonomous/system/`.

## Investigations

- **Scheduling and resource contention (INF-013, INF-015):**
  - **Within one Studio, heavy work never overlaps:**
    - one worker (the `studio-worker` slot; a second worker exits);
    - one job at a time;
    - one active job per project and kind (a database constraint);
    - renders and analyses also take the `render` and `analysis` slots per state folder.
  - **Overlap remains possible** between separate Studios or command-line runs with different state folders. Today the dev renders ran about 2× slower while the Sprint 30 transcription benchmark was running (80 s for a 56 s clip).
  - **Cancellation releases resources:** no FFmpeg left after a cancel (tested earlier today).
  - **No duplicates or orphans:** duplicate jobs are blocked by the constraint, and orphans after a hard kill are now ended (INF-014).
  - **Queue responsiveness:** renders queued behind a long transcription wait, about 5 min for a 28-minute English podcast at current speed. `CLIPR_STUDIO_RENDER_FIRST=1` (experimental, off by default) claims a queued render first. It is not measured in Studio, so it stays opt-in.
- **Recovery after interruption:**
  - On start-up the worker sweeps leftover folders.
  - It requeues interrupted transcript-highlights jobs, keeping their finished parts.
  - It removes staged downloads.
  - Other running jobs are marked failed with a clear message, and a retry works (tested).
  - Gap found and fixed: an orphaned render subprocess survived a hard kill (INF-014; fixed in the dev copy, not live).
- **Disk usage (INF-016):**

  | Location | Size |
  |---|---|
  | `storage/models` | 8.8 GB |
  | `storage/regression` | 6.9 GB (32 kept sandboxes from failed test runs) |
  | `storage/validation` | 4.6 GB (evidence) |
  | `storage/dev` | 1.1 GB |
  | `storage/studio` | 1.0 GB (assets 879 MB, jobs 133 MB) |
  | Release backup (outside the repo) | 9.8 GB |
  | Free on the volume | 47 GB (77 % used) |

  **Cleanup, approved by the owner at 17:08 and done:**
  - Removed 21 failed browser sandboxes from `storage/regression`. Each held only generated fixtures and test projects (titles such as "Smoke 179…"), and none is cited in a document or validation log.
  - Recovered 4.0 GB (4,198,084 KB). Free space went from 46.6 to 50.6 GB.
  - Kept 12 (3.1 GB): 11 are cited by name in `docs/ROADMAP.md` or `storage/validation/*/browser*.log`, and 1 was the browser run in progress.
  - Nothing outside `storage/regression` was touched. The exact lists, with sizes, are in `storage/validation/autonomous/cleanup/{removed,kept}.tsv` and `df-{before,after}.txt`.
- **Backup verification:** see [Owner data and live MVP](#owner-data-and-live-mvp).

## Performance

| Measurement | Value |
|---|---|
| Unit suite | 115 s |
| Browser regression | about 6 min |
| English 56.4 s render (contended) | 80.2 s |
| Malayalam 51.3 s render (contended) | 88.2 s |
| 17.7 s retry render | 14.1 s |
| 15.7 s retry render | 12.0 s |
| EVL-022 (28 min) transcript on the live build, earlier today | 290.4 s, peak 1.69 GB |
| English transcription, full length (production / batched, refused) | EVL-022 320.3 / 171.3 s; NASA 686.4 / 300.8 s; peak 1.8 / 3.3–3.6 GB |

## Limitations

- **Not checked live:** nothing in this programme is live. The new UI is visually reviewed only by an agent, not the owner. UIX-042 has not been tested against YouTube.
- **No owner ratings:** the Sprint 28 and Sprint 27 readings are development evidence on sources used in development (NASA) or reported only (EVL-022). There are no owner ratings for experimental output.
- **Contended timings:** render timings in this report were measured under CPU contention.
- **TST-011:** the root cause was found in the failed run's log:
  1. The clip poster request for the project being deleted raised in the API.
  2. That reset the keep-alive connection the Next.js proxy reused.
  3. The dashboard's next `GET /api/projects` failed with `ECONNRESET`, and the proxy answered 500 without a JSON body, which the UI showed as "Check the submitted fields".

  It is fixed in `8ddf478`, and the assertion was not weakened. Because the failure was intermittent (1 in 18 runs), later clean runs are only consistent with the fix; they don't prove it.

## Owner data and live MVP

| Check | Result |
|---|---|
| Live web 3011 / API 8010 | 200 / 200; processes 7943 and 7945 running since the `dc15cbc` restart, never restarted |
| Tag `v0.1.0-mvp` | `7bc9cf8` (unchanged) |
| Live database | `quick_check` ok; 9 projects, 44 clips |
| `python -m studio.backup check` | idle, no live job |
| Release backup `~/CliprBackups/v0.1.0-mvp-20261211` | Verified read-only at 17:13. 1,194 of 1,194 manifest hashes OK. `integrity_check` ok on `studio.sqlite3` and all 8 `ai/` databases (opened immutable). `config/.env` mode 600. No file newer than the manifest apart from `studio.sqlite3-shm`/`-wal`, both dated 15:27:40 (the release-time check). Evidence: `storage/validation/autonomous/backup/` |
| Owner projects, decisions, sources, exports | Not modified; all work used the dev copy `storage/dev/sprint26/` |

## Recommended rollout and rollback

Everything below is verified offline, in the browser sandbox or in the dev copy. **None of it is live.** The live Studio still runs `dc15cbc`, the release `v0.1.0-mvp` (`7bc9cf8`).

### What a rollout would bring

| Area | Change | Default after rollout |
|---|---|---|
| UI (UIX-042 to UIX-051) | Find clips panel, fast review keys and filters, dashboard search, fill-height editor, m:ss time fields | On |
| UIX-042 | Early language suggestion: one YouTube metadata lookup per new URL | On, unless `CLIPR_LANGUAGE_LOOKUP=0` |
| UIX-053, UIX-055 | Project status ignores failed or cancelled exports; Show in Finder for exports; outcome labels | On |
| UIX-054, INF-017 | System panel; backup registry; `studio.backup verify` | On (read-only panel) |
| INF-014, TST-011 | Orphaned stage processes ended at start-up; poster 404 instead of 500 | On |
| EVL-023, EVL-024 | Feedback summary (command line only) | n/a |
| INF-015 | Render-first queue order | **Off** (`CLIPR_STUDIO_RENDER_FIRST=1` to try) |
| EDT-035, EDT-036, EDT-038, EDT-032 | Experimental editorial variant | **Off** (not wired into Studio) |
| LFA-014 | Batched decoding | **Not included** |

No database schema change, no new dependency and no model change. The only new file in the Studio folder is `backups.jsonl`, which is written only when a snapshot or verify is run.

### Steps (each needs owner approval at the time)

1. **Review the dev Studio** at http://127.0.0.1:3020. The comparison images are in `storage/validation/autonomous/compare/`, and the final screenshots in `storage/validation/sprint26/final/`.
2. **Before stopping, while idle:** check that `python -m studio.backup check` reports idle, then run `python -m studio.backup snapshot ~/CliprBackups/pre-rollout-<date>` and `python -m studio.backup verify` on that folder. The release backup stays as it is.
3. **Graceful stop** of the live Studio (no running job), then `git checkout` the final commit of this programme.
4. **Start** with `./start.sh --no-open`. For the first run, set `CLIPR_LANGUAGE_LOOKUP=0` if live YouTube metadata requests are not wanted yet.
5. **Live checks:**
   - dashboard, project page, Find clips, fast review keys on one owner project;
   - Settings › System (worker OK, database OK, the backup just taken shown as OK);
   - one export with Show in Finder;
   - `quick_check` on the live database, and project and clip counts unchanged (9 and 44 at the time of writing).

### Rollback

1. Graceful stop.
2. `git checkout v0.1.0-mvp`. The code is identical to `dc15cbc`.
3. Start again.

The database needs no change: the new code adds no column or table, so the MVP build reads it as before. The extra `backups.jsonl` file is ignored by the old build.

If the database itself were damaged, restore `studio.sqlite3` from the pre-rollout snapshot, or from the release backup (`~/CliprBackups/v0.1.0-mvp-20261211`; recovery steps in [MVP_GUIDE.md](MVP_GUIDE.md)).

### Outstanding issues to keep in view

- **EVL-022:** stays open with no owner decisions.
- **UIX-052:** UIX-042 not checked against YouTube live, and the download does not yet reuse its lookup.
- **INF-015:** render-first not measured in Studio.
- **EDT-039 to EDT-042:** English and Malayalam story-completion limits, development readings only.
- **LFA-014:** faster transcription needs a human reference transcript first.
- **INF-016:** disk use is now visible in the System panel, but old sandboxes still need manual pruning.
