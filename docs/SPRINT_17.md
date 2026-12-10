# Sprint 17 · Final UI refinement and release stabilisation

December 10, 2026. Tasks: UIX-016 to UIX-030, RFM-008 (M0/M1). [UI backlog](UI_RELEASE_BACKLOG.md) · [Roadmap](ROADMAP.md) · [Sprint 16](SPRINT_16.md)

## Summary

- **Live rollout:** the one approved idle restart is done. The live Studio (http://127.0.0.1:3011) runs the sprint 16 build `fa008eb`, with all 8 tables unchanged.
- **Live checks:** the downloaded-source player works in the live browser. Split-screen captions now sit on the join between the panels in a render of the owner's sample.
- **Sprint 17 UI work:**
  - real download and export percentages (UIX-025, UIX-026);
  - a two-panel split preview (UIX-027);
  - Rebuild captions inside the editor (UIX-022);
  - one marking form (UIX-028);
  - loading placeholder and actionable empty states (UIX-023);
  - Needs review cards about a third shorter, with expandable concerns (UIX-021);
  - layouts checked and fixed at 1024 × 768 and 768 px wide (UIX-024).
- **Sprint 17 checks:** all of this is built and verified in the test Studio. The full browser workflow ran with a cancelled and retried download and a cancelled and re-run export.
- **Not live:** the sprint 17 changes need another approved restart.
- **Provider use:** no Gemini request, no new model and no benchmarking.

## Phase 1 · Live rollout

| Step | Result |
| --- | --- |
| Queue idle | `studio.backup check`: idle, nothing live (14 completed, 2 cancelled jobs) |
| Graceful stop | SIGTERM to the launcher (PID 17413); API, worker and web stopped in 2 s; ports 8010 and 3011 free |
| Backup after shutdown | `storage/validation/sprint17/activation/studio-before.sqlite3`, integrity ok, 4 projects, 16 clips |
| Start | `CLIPR_STUDIO_HIGHLIGHT_REQUESTS=3 ./start.sh --no-open` on `fa008eb`; web interface rebuilt |
| Verify | API status answers, worker active, web 200; the worker carries the request limit 3; `studio.backup compare`: same, 8 tables |
| Data | Projects, clips, sources and manual edits untouched |

**Live browser (read-only), Paalukachal project:**
- Source facts read "0:00 / 15:58 · 854 × 480 · 80.4 MB · Downloaded from YouTube".
- Playback reached 2.45 s, and a seek reached 15:37.
- Native controls, Show file and marking are present, with no horizontal overflow.
- Screenshots: `storage/validation/sprint17/live/`.

**Split-screen captions, owner's sample `e3378f07`:**
- **Method:** the saved revision 3 was rendered with the worker's command into `storage/validation/sprint17/split/`. The owner's Studio export was not replaced.
- **Result:** in the split shot (44.3–56.5 s), the sprint 15 export had captions on the lower person's chin. The new render puts them on the join, with both faces clear.
- **Evidence:** `storage/validation/sprint17/screens/compare/split-export-captions.jpg` (top row before, bottom row after).

**Test Studio on port 3013:** stopped after the live checks. It was restarted later for sprint 17 development, on the same sprint 16 copy of the owner's data.

## Phase 2 · UI improvements

### P0

**UIX-025 · Download percentage**

*How it works:*
- After choosing formats, `engine.download` sums YouTube's exact sizes for them.
- It writes bytes done against that total to a progress file (`--progress`).
- When any chosen format lacks an exact size, nothing is written and the bar stays indeterminate. An approximate size is never used.
- The worker turns the file into "Downloaded: X of Y MiB". `job_progress` gives a percentage from that, plus MB/s and an estimate once there are two measurements.

*Measured on a real download:*
- Indeterminate ("Preparing download") for 11–13 s while yt-dlp prepares.
- Then a percentage: 2.5 %, 5 %, 17.2 %, 46.8 % … of 80.0 MB.
- The total is the sum of the stream sizes. The merged file is 80.4 MB.

**UIX-026 · Export progress**

*How it works:*
- When Studio asks, the export encode passes `-progress FILE`, with the planned output length written beside it.
- The worker reports "Rendered: X of Y s" from FFmpeg's `out_time_us`.
- Before the encode it says "Preparing the export" (loudness measurement, caption placement); afterwards, "Checking the export".

*Measured on a real export:*
- About 7 s preparing.
- Then 22.8 % and 43 %; done in 14 s at 1080 × 1920, 56.1 s.

**UIX-027 · Split preview**
- When a segment's layout is Split screen, a canvas draws the two halves with the export's geometry: each panel covers 1080 × 960, cropped around the chosen subject with the 0.40 headroom. Captions sit on the join.
- Sound and time stay with the one preview video.
- The story editor gains Top subject and Bottom subject sliders, like the highlight editor.
- Checked on the copy of the owner's sample against the rendered frame: same halves, same caption place.
- Evidence: `compare/split-preview.jpg`.
- **Limit (UIX-029):** a segment saved as Automatic is split only at export, so the editor still previews the whole picture for it.

**UIX-022 · Rebuild captions in the editor**
- Moved from the clip card into the editor's Captions tab, with a line on what it does.
- It is blocked while the editor has unsaved changes.
- Afterwards the editor reopens on the new revision. An edited-captions confirmation is kept.

### P1

**UIX-028 · One marking form**
- Mark a moment, beside the player, has "Create as: Visual moment / Clip with captions".
- The typed-seconds manual clip form is shown only when no local video is attached.

**UIX-023 · Loading and empty states**
- Opening a project shows a placeholder with its header, tabs and three clip cards. The animation stops under reduced motion.
- The empty clip list says what to do next. It links to the video, to Source assets or to the running analysis.

**UIX-021 · Needs review cards**
- Concerns sit behind one counted line, "Why it needs review 3", beside Details.
- On review cards the caption-wording note moves under Details.
- The thumbnail is smaller.
- Card height at 1440 × 900 drops from about 240 px to about 170 px.
- Evidence: `compare/review-cards.jpg` (left: live sprint 16 build; right: sprint 17).

**Editor tabs**
- The story inspector's Video tab now separates the story title from "Selected segment".
- The four tab names are kept, because the browser suites depend on them. Regrouping is not done (UIX-022 stays in progress).

**Buttons**
- The audit at five sizes in both themes found every button at 38 px.
- The exceptions are the 28 px appearance switcher, the breadcrumb, the logo and the disclosure lines.

### P2 · Responsive (UIX-024)

- At 768 px the editor toolbar pushed Save changes off screen. The toolbar now wraps under 900 px; evidence `compare/editor-768.jpg`.
- The workspace suite adds 768 × 1024 and 1024 × 768: seven sizes, six views, both themes. Under 1024 px the editor has two columns, with the inspector below.
- The screenshot audit (dashboard, clips, source, processing, editor tabs) at 768, 1024, 1280, 1440 and 1920 found no overflow and no clipped controls.
- At 1024 × 768 the editor keeps all three panels.

## Phase 3 · Visual audit

- **Screenshots:** `storage/validation/sprint17/screens/`:
  - `after-dark/`: 1280, 1440 and 1920 px, two projects;
  - `after-light/`;
  - `after-small/`: 1024 × 768 and 768 × 1024;
  - `mid/`: working shots;
  - `compare/`.
- **Light and dark themes:** both checked.
- **Running jobs:**
  - Running jobs show a determinate bar only with a measurement, and an indeterminate bar otherwise.
  - Cancelled jobs read "Download stopped. Retry starts a fresh transfer." Failed jobs keep their message.
  - The export panel shows progress itself, so the owner need not switch to Processing.
- **Position fact:** it showed 15:58 while the player showed 15:57. It now uses the file's real length once loaded.
- **Live Studio:** before the audit, it was still running the sprint 16 build.

## Phase 4 · Release stabilisation

**Workflow:** `tests/ui_workflow.mjs` ran in the test Studio with the owner's authorised Paalukachal video. No page errors.

1. YouTube URL → project (Malayalam) → 480p download.
2. **Cancel** at 5 % (4.0 of 80.0 MB) → "Download stopped. Retry starts a fresh transfer." → **Retry**: completed in 25 s.
3. Source player: facts as above; played 2.16 s; seeked to 937 s; a visual moment marked at 600–614 s.
4. Offline rule highlights with clip building: 9 cards, 8 in Needs review, 0 AI scores, 8 with estimated caption timing. The transcript came from 8 cached parts.
5. Edited the first review clip's layout to Automatic, saved, approved.
6. Export → **Cancel** at 23 % → export again → 1080 × 1920, 56.1 s MP4, playing in the page.

Log and screenshots: `storage/validation/sprint17/workflow/`.

**Verification:**
- Backend: 459/459 tests (`.venv`), 6 of them new in `tests/test_ui_backend.py`:
  - download and export progress maths;
  - FFmpeg progress parsing;
  - progress arguments only on request;
  - downloader bytes against the exact total;
  - no total from inexact sizes.
- TypeScript: clean.
- Browser regression: 171/171 checks in 13 suites, in one run on the final tree with the isolated production build. Sandbox provider usage: none.
- The first full run failed 6 checks, all from sprint 17 changes, fixed before the final run:
  - a focus test read the old inspector heading;
  - the shortcuts panel opened off screen at 768 px;
  - an escaped regex was wrong in the new polish check.

## Constraints kept

- No Gemini request.
- No new model.
- No Oracle or Instabox change.
- No new major backend feature: the two progress readers use existing yt-dlp hooks and FFmpeg's own progress output.
- 480p default kept.
- Existing projects untouched.
- Subprocess arguments as lists.
- Windows: `-progress` takes a file path, with no shell.
- One restart only, as approved.

## Remaining release blockers and defects

1. **Not live:** sprint 17 needs an approved idle restart, and then a live check of a download or export percentage.
2. **UIX-022:** editor tabs not regrouped into Cut / Picture / Captions / Sound.
3. **UIX-029:** Automatic layout's per-shot choice (crop, blur or split) is not previewed.
4. **UIX-030:** sizes are labelled MB but computed in MiB (80.4 "MB" is 84.3 MB in Finder).
5. **Download preparation:** yt-dlp's preparation (about 12 s) has no measure and shows indeterminate. That is honest, not a defect.
6. **Release-level items unchanged:**
   - PRV-012: the Gemini transcript route is blocked by two 503s;
   - owner ratings on the blind pages (EDT-018);
   - the Malayalam reference page (CAP-012).
