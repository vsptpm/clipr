# Sprint 16 · Frontend polish and UX

December 10, 2026. Tasks: UIX-016 to UIX-028, RFM-008 (split captions), PRV-012 (M0/M1). [UI backlog](UI_RELEASE_BACKLOG.md) · [Roadmap](ROADMAP.md) · [Sprint 15](SPRINT_15.md)

## Summary

- **Gemini (PRV-012):** the one approved capability check was sent at 15:23 IST and answered 503 again, with 0 tokens used. There was no retry and no highlight requests were sent. The frontend work went ahead, as the brief directs.
- **Built:**
  - a full-source player with source facts and *Show file*;
  - measured progress bars for every job;
  - project cards with counts and status;
  - clip cards with per-clip thumbnails and a separate *Needs review* section, **no AI scores**;
  - one control height;
  - layout choices in plain words;
  - split-screen captions on the seam between the panels.
- **Workflow:** the full browser workflow ran in a sandbox Studio on a copy of the owner's projects: YouTube URL → download → watch → mark → offline analysis → review → edit → approve → export.
- **Not live.** The live Studio still runs `e642d28`. No restart was requested or made.
- **Verification:** 453/453 backend tests, TypeScript clean, browser 171/171 in 13 suites.

## Gemini

| | Requests | Input tokens | Output tokens | Reserved |
| --- | --- | --- | --- | --- |
| Before (router ledger) | 17 | 40,349 | 803 | 662,404 |
| After | 18 | 40,349 | 803 | 664,404 |

- The capability check was `python -m engine.discovery probe --model models/gemini-3.1-flash-lite --feature json`.
- Result: `ServerError` 503, no answer. The router recorded `json` failed with a 60 s cooldown.
- YouTube seconds: 0.
- That makes two 503s about 12 minutes apart (15:11 and 15:23).
- Under the approval, the 3 NASA 418 requests were not sent. The live hybrid comparison is still unmeasured.

## Phase 1 · Audit

**Tool:** `tests/ui_screens.mjs` takes read-only screenshots of every major screen at 1280 × 800, 1440 × 900 and 1920 × 1080: dashboard, clips, source assets, processing, editor, and editor layout and caption tabs. It also reports horizontal overflow and button heights. It never saves, approves, exports or analyses, so it is safe on the live Studio; live clip revisions were unchanged afterwards (16 clips, revision sum 24).

**Screenshots** (outside Git, in `storage/validation/sprint16/screens/`):
- `before2/` is the live Studio, sprint 15 build.
- `after/` is the sandbox on the sprint 16 build.
- `compare/` holds side-by-side pairs at 1280 × 800.

| Seen before | Change |
| --- | --- |
| Clip cards showed "AI score 90/100" | Removed. The card shows who chose the clip (Gemini, Local AI, Rule no model, You) |
| The undecided pill read "Needs review", the same words as the checker's review status | The pill reads *Undecided*. *Needs review* means only the checker's status |
| The owner's visual moment showed "No explicit payoff…" and "AI description, not checked…" | Hidden on clips the owner made |
| The full-video player was below the language panel and off screen at 1280 × 800 | Player first, with facts and marking beside it, all on screen at 1280 × 800 |
| Button heights 20, 28, 33, 38, 39 and 40 px across Studio | One 38 px control height for buttons, navigation and tabs. The 28 px appearance switcher and the 49 px collapsed navigation stay as they are |
| Seven same-weight actions on each card | Two groups. *Export options* is the primary action on approved clips |
| Processing listed job names and status only | Measured progress, stages, elapsed time, cached parts reused |
| Every un-exported card had the same project poster | A frame from each clip's first cut |
| Project titles took two or three lines in the header; "[Internal evaluation]" was part of the title | A two-line clamp and a smaller title; an *Internal evaluation* tag instead |
| The project menu stayed open after a choice, with uneven buttons | It closes after a choice; buttons are full width and left aligned |
| The highlight editor previewed "Blurred fit" with black bars | The blurred background is previewed |
| No horizontal overflow at any audited size | Still none |

## Phase 2 · Full source player (UIX-016)

- **Layout:** the Source tab opens with the player, built on the existing source endpoint and its native controls: play and pause, seek across the whole source, volume, fullscreen.
- **Facts beside it:**
  - current position against total, updated as it plays;
  - resolution, from stored metadata or the video;
  - file size, from the API's new `sourceFile`;
  - origin: downloaded from YouTube or attached from this computer.
- **Show file:** `POST /api/projects/{id}/source/reveal` runs `open -R`, `explorer /select,` or `xdg-open`, with arguments as a list.
- **Marking:** Start here, End here and Title, with the marked span shown. It creates a captionless visual moment.
- **Default resolution:** the download form now defaults to 480p ("recommended working copy").
- **Workflow run** (sandbox, Paalukachal video, rights confirmed in sprint 14):
  - Download: 80.4 MB at 854 × 480 in 30 s.
  - Playback: 2.16 s, then a seek to 937 of 957 s.
  - Marking: a moment marked at 600–614 s from the playhead.
- **Not checked on the real Finder:** the browser suite mocks the reveal request so the sandbox never opens Finder, and a unit test mocks the subprocess.

## Phase 3 · Processing progress (UIX-017)

`studio.store.job_progress` derives progress from the job's stored events only:
- stage list with times;
- elapsed time;
- parts done out of total, giving a percentage;
- staged bytes and MB/s;
- a remaining-time estimate only after two parts of the current stage;
- reused cached parts.

`JobProgress` draws a determinate bar only with a measured percentage. Otherwise it shows an indeterminate bar with `aria-valuetext`, never a number. Running jobs appear in a strip under the project header on every tab. Processing keeps Cancel, Retry (which continues from finished parts) and *Retry unread parts*.

**Measured in the sandbox:**

| Job | Shown |
| --- | --- |
| Download | *Preparing download* for about 8 s, then 2.0 → 76.8 MB with 0.2–1.0 MB/s. No percentage (UIX-025) |
| Fresh transcript (Singapore vlog, 4 parts, Sherpa) | Indeterminate for 4 s; 25 %; 50 % with "about 15 s left (estimate)"; done in 16 s |
| Repeat analysis (workflow) | Transcript 8 parts read, 8 reused, in 1.5 s; clip building; done |
| Export (workflow story) | Indeterminate with elapsed time; 22.6 s (UIX-026) |

**Found and fixed:** a finished job showed a stale "2 of 4 parts" because its last parts finished between progress reports. Finished jobs no longer show a part count.

## Phases 4–6 · Design system, dashboard, recommendation cards

- **Design identity kept:** neutral palette, lime accent, Geist, Lucide icons, Light/Dark/System themes.
- **Project cards (UIX-019):**
  - language, content type and source state;
  - clip count with review, approved and exported counts;
  - status and last update, from the latest job event;
  - *Internal evaluation* tag.
- **Clip cards (UIX-020):** the clip's own thumbnail and length; title; kind, decision, method and tags; source interval and cut count; *caption timing estimated* with an explanation on hover; review concern chips; Details. Video previews of exported clips and the export panel are unchanged.
- **Needs review (UIX-021):** a separate section with its count and the line "Valid clips the local checker was unsure about. Nothing here is verified: watch each one before approving it." Dashed cards; every action is kept.

## Phase 7 · Editor (UIX-022, RFM-008)

- **Layout choices:** the Layout list uses the brief's names and order: Automatic crop, Blurred background, Split screen, Full picture, Manual crop, Follow one face. Under it, one line says what the choice does to the people in the shot. Values and saved timelines are unchanged.
- **Split-screen captions:**
  - Export places captions on the join between the two panels: engine placement `seam` (ASS margin 885 on 1920). This applies unless the owner chose a caption position or automatic placement chose one. Test: `tests/test_split_captions.py`.
  - The editor preview uses the same position.
  - **Not re-rendered on the owner's split sample in this sprint.**
- **Blurred background preview:** the highlight editor now draws it, as the story editor already did.
- **Not done:** regrouping the inspector tabs, the split-panel preview (UIX-027), and Rebuild captions inside the editor.

## Phase 8 · Responsive and accessibility (UIX-024)

- **Workspace suite:** now covers six views (adding Source assets and Processing), in Light and Dark, at 1280 × 720, 1280 × 800, 1366 × 768, 1440 × 900 and 1920 × 1080. It checks for horizontal overflow and clipped controls, and runs axe (WCAG 2 A/AA) on every view.
- **Keyboard:** the new controls are native buttons, inputs and selects with labels. Progress bars have `role=progressbar` with values only when measured, and the indeterminate animation stops under reduced motion.
- **Not checked:** 1024 × 768 and 768 px wide.

## Phase 9 · Workflow in the browser

`tests/ui_workflow.mjs` refuses the live ports. It ran against the sandbox and passed:

1. YouTube URL pasted on the dashboard; project form with Malayalam; project created.
2. Download at 480p with rights confirmed; the progress strip shown throughout.
3. Source player: played and seeked; facts read "0:00 / 15:58 · 854 × 480 · 80.4 MB · Downloaded from YouTube".
4. A visual moment marked from the playhead.
5. *Build complete clips locally* on; *Highlights without AI (offline)* confirmed. 9 cards: 1 visual moment and 8 in Needs review, 0 AI scores, 8 with estimated caption timing. The transcript came from cached parts, as noted above.
6. Editor opened from the first card; layout set to Automatic crop; saved.
7. Approved; Export MP4; Render MP4 confirmed. The preview played the 1080 × 1920, 56.1 s MP4 in the page.
8. No page errors.

These are rule-based stories marked Needs review. They are not rated clips, and the visual moment is a manual mark.

Screenshots and log: `storage/validation/sprint16/workflow/`.

## Verification

- **Backend:** 453/453 unit tests (`.venv`), 10 of them new:
  - `tests/test_ui_backend.py`: progress, counts, source file, reveal, clip poster;
  - `tests/test_split_captions.py`;
  - `tests/test_discovery_probe.py` (from sprint 15).
- **TypeScript:** clean.
- **Browser regression with the isolated production build:** 171/171 checks in 13 suites (provider 6, download 3, language 4, smoke 6, timeline 14, history 33, shortcuts 29, captions 11, workspace 34, export 13, transcript 11, visual 3, polish 4). Shortcuts was rerun alone after renaming a duplicate variable in its test. Sandbox provider usage: none, 0 YouTube seconds.
- **Fixes from the regression:**
  - the project menu stays open for Delete so focus returns to it;
  - project cards no longer carry an aria-label that hid their visible text (axe);
  - the smoke suite reads the kind from the first meta span;
  - the select test starts from the current layout;
  - the polish progress test accepts a failed transcript job when the regression sandbox has no recogniser.

## Constraints kept

- No new model and no benchmarking.
- No Oracle or Instabox change.
- 480p kept as the default working copy.
- Existing projects and manual edits untouched in the live Studio. The sandbox used copies.
- Subprocess arguments as lists.
- Windows paths handled for reveal (`explorer /select,`).
- No production restart.

## Remaining usability defects

1. **Live:** none of this is live until an approved restart (it includes the split-caption engine change).
2. **UIX-022:** editor tabs not regrouped; Rebuild captions not in the editor.
3. **UIX-023:** no clip-list skeleton; empty states not reviewed.
4. **UIX-024:** 1024 × 768 and 768 px unchecked.
5. **UIX-025:** download has no percentage. **UIX-026:** export has no frame progress.
6. **UIX-027:** split preview not two panels. **UIX-028:** two marking forms.
7. **Review cards:** Needs review cards are still tall when they have three concern chips and the caption notice.
8. **Gemini notices:** the "Gemini not set up" callout appears on every project when no key is set (sandbox). On the live Studio, with a key, it does not.
