# Release-critical UI backlog · December 14 personal MVP

Written December 10, 2026, at the end of sprint 15. **Updated the same day by sprint 16 (frontend polish) and sprint 17 (final refinement; see "Status after sprint 17").** Each item has a roadmap ID, what was seen, what counts as done and, since sprint 16, what was built and how it was checked. [Roadmap](ROADMAP.md) · [Sprint 16](SPRINT_16.md) · [Studio](STUDIO.md)

Rules for the polish sprint:
- **Defaults.** Keep behaviour and the production defaults: local clip building off, captions off for visual moments, 480p choice kept.
- **Tests.** Every item keeps the existing browser suites passing. Selectors the suites use (`data-*` attributes, button text) change only together with the suite.
- **Scope.** No redesign of the editors' logic. Layout, states and presentation only.

**Where it was checked:**
- **Sandbox:** a Studio on a copy of the owner's projects (ports 8012/3013, no Gemini key).
- **Browser suites.**
- **Workflow run:** a recorded end-to-end run, `tests/ui_workflow.mjs`.

**Live state.** Since the approved restart in sprint 18 the live Studio runs `262a032`, carrying sprints 17 and 18. [SPRINT_18.md](SPRINT_18.md)

## Status after sprint 18

| ID | Status | Evidence |
| --- | --- | --- |
| UIX-025 | Completed, live verified | 5 %, 17.2 %, 49.5 % with MB/s and time left in the live browser; cancel and retry |
| UIX-026 | Completed, live verified | 7 %, then 23.7 % "0:13 of 0:56 rendered"; cancel and re-export |
| UIX-027 | Completed, live verified | Split canvas in the live editor |
| UIX-028 | Completed, live verified | Visual moment and clip with captions from the one form |
| UIX-029 | Completed, live verified | Not-calculated badge, then the planned layout; owner's split sample planned as rendered (sandbox copy) |
| UIX-030 | Completed, live verified | 84.3 MB, as in Finder |
| UIX-022 | In progress | Tabs reviewed and kept (Video, Layout, Captions, Audio); Rebuild captions live. Not met: Cut/Picture/Sound names, timing note in the Captions tab for saved captions. Owner decides |

## Status after sprint 17

| ID | Status | Evidence |
| --- | --- | --- |
| UIX-016 | **Completed, live verified** | Live browser on the downloaded Paalukachal source: 854 × 480, 80.4 MB, played and seeked to 15:37 of 15:58. Sprint 17: the position uses the file's real length (sandbox). |
| UIX-017 | **Completed** | Every job kind has measured progress or an honest indeterminate bar (table below). Download and export cancelled and retried in the workflow run. |
| UIX-018 | **Completed** | All buttons 38 px at 768–1920 px in both themes, except the appearance switcher, breadcrumb, logo and disclosure lines. |
| UIX-019 | **Completed, live** | Live dashboard on the sprint 16 build. |
| UIX-020 | **Completed** | Live on the sprint 16 build; sprint 17 puts the disclosures on one line (sandbox). |
| UIX-021 | **Completed (sandbox)** | Concerns behind one counted line, "Why it needs review n"; the caption note under Details; smaller thumbnail. Card about 170 px at 1440 × 900, down from about 240 px on the live build. |
| UIX-022 | **In progress** | Rebuild captions is in the editor's Captions tab. The story inspector separates the story from the selected segment. Split subject sliders added to the story editor. **Not done:** tab regrouping. The names stay, because the suites use them. |
| UIX-023 | **Completed (sandbox)** | Project loading skeleton; the empty clip list says what to do and links there. |
| UIX-024 | **Completed (sandbox)** | Workspace suite at seven sizes including 768 × 1024 and 1024 × 768; editor toolbar and shortcuts panel fixed under 900 px; audit at 768, 1024, 1280, 1440 and 1920: no overflow. |
| UIX-025 | **Completed (sandbox)** | Bytes done against the exact sum of the chosen formats' sizes. The bar is indeterminate while yt-dlp prepares (11–13 s), then 2.5 % → 100 % of 80.0 MB. |
| UIX-026 | **Completed (sandbox)** | FFmpeg `-progress` against the planned output length. About 7 s of "Preparing the export", then 23 % → 43 % → done in 14 s. |
| UIX-027 | **Completed (sandbox)** | Canvas preview with the export's panel geometry. It matches the rendered frame of the owner's split sample. |
| UIX-028 | **Completed (sandbox)** | One Mark a moment form: Visual moment or Clip with captions. |
| UIX-029 | Pending (new) | Automatic layout's per-shot choice is not previewed (owner's sample saved `auto`, rendered with a split). |
| UIX-030 | Pending (new) | Sizes labelled MB are binary megabytes. |

| ID | Area | Done when | Sprint 16 status |
| --- | --- | --- | --- |
| UIX-016 | Full downloaded source playback | Source assets opens with the player first; marking is beside it; playback verified live on a downloaded source (closes UIX-015). | **Built, sandbox verified.** The player comes first, with marking at its side on laptop widths. Facts: position against total, resolution, file size, origin. *Show file* reveals the source in Finder or Explorer (`POST /source/reveal`, arguments as a list). Workflow run: a real 480p download (80.4 MB, 854 × 480), 2.16 s of playback, a seek to 937 of 957 s, then a moment marked from the playhead. Live check pending restart. |
| UIX-017 | Progress bars | One progress component for every job kind: stage, parts or percent where known, elapsed, Cancel. | **Built, sandbox verified.** `JobProgress` reads only stored job events (`job_progress`, unit tested). Cancel, Retry and Resume (Retry continues from finished parts) are kept; reused cached parts are shown. See "Progress by job kind" below. |
| UIX-018 | Buttons | One height; a primary action per area; card actions in two groups; the checkbox reads as an option. | **Built.** Buttons, navigation and tabs share one 38 px control height. Card actions come in two groups: Preview, Edit, Rebuild captions; then Approve, Reject, Export (primary). *Build complete clips locally* sits under the analysis button as its option. The project menu closes after a choice and its buttons are aligned. |
| UIX-019 | Project cards | Fixed-height cards; poster or placeholder; two-line title; length, language, clip count; internal-evaluation label. | **Built.** Each card shows language, content type and source state. It also shows clip count with review, approved and exported counts, status, and the last update. An *Internal evaluation* tag replaces the title prefix, on cards and in the header and breadcrumb. |
| UIX-020 | Clip preview cards | Thumbnail and length; title; one status line; one optional detail line; the rest behind Details. | **Built.** Un-exported clips get a frame of their own first cut as a thumbnail (`GET /api/clips/{id}/poster`, cached, source only read). Each card has title, decision, kind, who chose it, its tags, the source interval and cut count, and *caption timing estimated* where it applies. **No AI score is shown.** Payoff and grounding notes are hidden on clips the owner made, since they are not AI picks. |
| UIX-021 | Needs review presentation | A separate counted section with a one-line explanation; concerns as chips; never an AI score. | **Built.** *Needs review (n)* is a section of its own with dashed cards. Concerns show as chips, the payoff note sits under Details, and every action is still available. The undecided pill now reads *Undecided*, not *Needs review*. |
| UIX-022 | Timeline and editor organisation | Panels grouped as Cut, Picture, Captions, Sound; timeline visible while editing. | **Partly built.** Layout choices are renamed: Automatic crop, Blurred background, Split screen, Full picture, Manual crop, Follow one face. Each has a line on what it does to the people in the shot. The highlight editor previews the blurred background. Split-screen captions sit on the join, both in export (engine `seam` position) and in the preview. **Not done:** regrouping the tabs into Cut / Picture / Captions / Sound, and Rebuild captions inside the editor. |
| UIX-023 | Loading and error states | Skeletons for lists; provider messages in a consistent callout with a short title; empty states say what to do. | **Partly built.** Provider callouts have a short title: *Gemini not set up*, *Gemini paused*, *Gemini unavailable*. A Source tab without video says what to do. **Not done:** a skeleton for the clip list, and a review of the remaining empty states. |
| UIX-024 | Responsive layouts | No overflow and usable controls at 1024 × 768 and 768 px wide; the workspace suite covers the new sizes. | **Partly built.** The workspace suite now checks 1280 × 720, 1280 × 800, 1366 × 768, 1440 × 900 and 1920 × 1080. It covers six views, adding Source assets and Processing, in both themes, plus axe on those views. Screenshot audit at 1280 × 800, 1440 × 900 and 1920 × 1080: no horizontal overflow on any screen. **Not done:** 1024 × 768 and 768 px wide. |

## Progress by job kind (UIX-017)

| Job | What the bar shows | Measured in the sandbox |
| --- | --- | --- |
| Download | *Preparing download* (indeterminate) until yt-dlp starts the transfer. Then, since sprint 17, a percentage from bytes against the exact total, with MB/s and an estimate after two measurements. Indeterminate if any chosen format has no exact size. | Sprint 17: 12 s preparing, then 2.5 % → 100 % of 80.0 MB; cancelled at 5 %; the retry finished in 25 s |
| Transcript | Percentage from "N of M parts". Elapsed time. *About n s left (estimate)* once two parts are done. Reused cached parts. | Singapore vlog, fresh Sherpa run: 25 %, 50 %, done in 16 s; a repeat run read 8 parts, 8 reused, in 1.5 s |
| Highlights | Percentage from parts, otherwise indeterminate | No fresh run this sprint |
| Clip building | Indeterminate, with stage and elapsed time | Workflow run, about 0.6 s |
| Export | Since sprint 17: *Preparing the export*, then a percentage of output time rendered against the planned length, then *Checking the export*. Also shown in the export panel. | Sprint 17: about 7 s preparing, then 22.8 % and 43 %; done in 14 s; an earlier run cancelled at 23 % |

## New items found in sprint 16 (all completed in sprint 17)

| ID | Area | Seen | Done when |
| --- | --- | --- | --- |
| UIX-025 | Download percentage | The worker reports only the staged size, so the download bar cannot show a percentage or time left. yt-dlp's own progress is not read. | The download bar shows a percentage from yt-dlp's reported total, or stays indeterminate when there is none. |
| UIX-026 | Export progress | Rendering reports no frame count, so export is indeterminate with elapsed time only. | The render reports frames done out of the total, and the bar uses it. |
| UIX-027 | Split preview | The editor preview shows the source letterboxed for Split screen, not the two stacked panels the export makes. Caption position in the preview is approximate. | The editor previews the two panels. |
| UIX-028 | Two marking forms | *Mark a moment* (captions off) and *Create manual clip* (seconds typed) are separate forms on the Source tab. | One marking panel offers both "visual moment" and "clip with captions". |

## New items found in sprint 17

| ID | Area | Seen | Done when |
| --- | --- | --- | --- |
| UIX-029 | Automatic layout preview | A segment saved as Automatic is split or blurred per shot only at export. The editor previews the whole picture. | The editor shows the per-shot layout, or says which shots will be split. |
| UIX-030 | Size units | Sizes say MB, but the numbers are MiB (80.4 "MB" is 84.3 MB in Finder). | Decimal MB, or labelled MiB. |

Out of scope for the polish sprint: UIX-002 to UIX-010 (accessibility values, keyboard focus, undo state, volume, deep links, snapping, batch actions) unless one blocks an item above.
