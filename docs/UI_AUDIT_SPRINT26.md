# Sprint 26 UI audit

December 11, 2026. Baseline: commit `7bc9cf8` (v0.1.0-mvp) in the isolated dev Studio (3020/8020, copied owner data, Gemini blanked). Screenshots at 1280×800, 1440×900 and 1920×1080 in light and dark: `storage/validation/sprint26/before/<theme>/<width>/<page>.png` (taken by `storage/validation/sprint26/capture.mjs`). Severity: **H** blocks or misleads a common task, **M** costs clicks or attention every time, **L** polish.

## Whole app

| # | Finding | Sev | Planned fix |
|---|---|---|---|
| A1 | Page titles are display-sized (`h1` up to 2.5 rem: "Start a new edit", "New project", "Settings"). The app reads like a landing page, not a desktop editor. | M | One title scale: 1.5 rem for page titles, 1.25 rem for the project title. |
| A2 | The project view is capped at 1040 px. At 1920 px a third of the window is empty while clip cards wrap their actions. | M | Raise the project view to 1280 px. Clip cards go two to a row on wide windows when no preview is open. |
| A3 | Button hierarchy is inconsistent. The project header's only primary is the Gemini "Analyse", which is disabled when Gemini isn't set up, so the page has no usable primary action. | H | No Gemini primary in the header. One primary per area: Create project in the form, Export MP4 in the preview, Save changes in the editor. |
| A4 | The "Gemini not set up" banner fills the full width on every project page, even though local work needs no Gemini. | M | Show the reason in the Gemini-assisted mode card. Keep the full callout only for a temporary cooldown. |

## Dashboard

| # | Finding | Sev | Planned fix |
|---|---|---|---|
| D1 | The hero panel uses 250 px of height for one URL field. At 1280×800, only one row of projects is visible. | M | A compact start bar: URL field, Set up project, and Use a local video in one row. |
| D2 | "New project" (header) and "Set up project" (hero) do the same job with different names. | L | Keep both: the header button stays the global action, the start bar takes a URL. Same form. |

## New project

| # | Finding | Sev | Planned fix |
|---|---|---|---|
| N1 | **Create & analyse** (sends the video to Gemini) is the green primary. **Create project** (local, free) is the secondary. That is the wrong way round for the zero-cost default. | H | Create project becomes the primary. The Gemini button reads "Create & analyse with Gemini", is a secondary button with a cloud icon, and has a line saying the video is sent to Google Gemini after confirmation. |
| N2 | One long column of 14 fields with no grouping. Source, language and edit settings are mixed together, and the local-video field sits near the bottom. | M | Three titled groups: Source (URL, local video, name, duration), Language, and Edit (output, duration, category, pacing, captions, audio). Advanced settings stay collapsed. |
| N3 | The language hint wraps under a half-width select, leaving the right column empty. | L | Language gets its own row, with the hint beside the select. |

## Project: Clips tab

| # | Finding | Sev | Planned fix |
|---|---|---|---|
| P1 | Analysis modes are hidden. Fast offline, Smart offline and local AI live only in the "···" menu next to Delete project. The visible "Analyse" is Gemini-only. Nothing says what runs locally and what leaves the Mac. | H | A "Find clips" panel with one card per mode: Fast offline, Smart offline (language tooltip kept), and Gemini-assisted (Analyse video, Highlights from transcript). Experimental local AI goes under an Advanced disclosure. Each card has an "On this Mac" or "Sends … to Google Gemini" badge, and a disabled card states its reason in text. The panel opens on its own when the project has no clips. Existing `data-*` hooks and every consent dialog stay. |
| P2 | Each clip card is about 250 px tall. A full-width yellow payoff warning repeats on every card, so only two cards fit at 1440×900. | M | The warning becomes one compact icon line. Spacing and the thumbnail get tighter. |
| P3 | Reviewing takes many clicks. Open the preview, close it, find the next card, then decide on the card. The preview panel has no Approve, Reject or Edit. | H | Approve, Reject and Edit in the preview. Previous and next clip buttons. Review shortcuts: ↑ ↓ clip, A approve, R reject, E edit, Esc close. They are active only on the Clips tab, outside fields and dialogs, and never in the editor. |
| P4 | The "Build complete clips locally" checkbox sits under the Gemini button and seems to belong to it, but it applies to every mode. | M | Move it into the Find clips panel as a shared option. |

## Project: Source assets and Processing

| # | Finding | Sev | Planned fix |
|---|---|---|---|
| S1 | Mark a moment takes seconds only. The owner reads m:ss in the player. | M | Time fields accept m:ss or seconds and show m:ss beside the value. |
| S2 | Processing is clear. Each job has its own rule and stage chips. | — | No change beyond shared spacing. |

## Clip preview and export

| # | Finding | Sev | Planned fix |
|---|---|---|---|
| E1 | The export button stays a faded primary with the reason below it ("Approve the clip to enable export"), but there is no approve control nearby. | M | Approve in the preview next to Export (see P3). |
| E2 | The export confirmation is clear and keeps the permission statement. | — | No change. |

## Editors

| # | Finding | Sev | Planned fix |
|---|---|---|---|
| R1 | The editor doesn't fill the window. At 1280×800 the 9:16 monitor is about 380 px tall, with empty bands above the timeline. The monitor's height formula ignores the space actually free. | H | Fill-height workspace (bar, panels, timeline) on desktop widths. The monitor fills its panel. Monitor heading and controls are more compact. |
| R2 | The side panels have fixed widths. They can be hidden but not resized. | M | Drag or keyboard splitters for the rail and the inspector, remembered in this browser. |
| R3 | "Plan shot framing (experimental)" takes space in the main bar next to Save. It is a framing tool. | M | Move it into the Layout tab, under Advanced framing. |
| R4 | Timeline: five fixed labels, zoom only through a select, and when zoomed the playhead scrolls out of view. | M | Zoom out, zoom in and fit buttons around the zoom select. Tick labels follow the zoom. The view follows the playhead when zoomed. |
| R5 | Source and cue times are seconds-only number fields (307.21). Times appear as m:ss everywhere else. | M | Time fields accept seconds or m:ss and show the m:ss reading. Values stay in seconds. |
| R6 | Each cue's timing can only be typed. There is no "set to playhead". | M | Set the start or end to the playhead from each cue. |
| R7 | Play controls differ between highlight and story ("0:00.00 / 0:28.10" vs "Source preview"). | L | The story readout also shows output time and the segment count. Same layout as the highlight readout. |
| R8 | The timeline hint sentence repeats on every editor open. | L | Make it a tooltip on the timeline heading. |

## Not changed

- Behaviour and wording that tests or the owner rely on: consent dialogs, the CC switch, language safety, the Automatic layout default, shortcuts, undo/redo.
- Mobile layouts below 850 px are out of scope beyond not regressing.

## Scope extension (owner approved, December 11)

- **Fast review (UIX-050):** clip filters All, Undecided, Approved and Rejected with counts; the previewed card is marked current (`aria-current`); opt-in auto-advance after Approve or Reject (off by default, stored as `clipr-review-auto-advance`); rejection reasons, source times and checker notes are in the preview as well as on the card. Review keys stay A, R, E, ↑ ↓ and Esc, only on the Clips tab and never in fields, dialogs or the editor.
- **Dashboard (UIX-051):** search, sort (recently updated, name, clips to review), filters (All, Your projects, Development checks, To review), totals for projects, clips and undecided clips. Titles starting with "[" are marked as development checks (dashed card, label from the bracket). The API still returns the 50 most recent projects; the header says so when the limit is reached.
- **Early language suggestion (UIX-042):** one cached metadata lookup per new URL, after the oEmbed preflight; only a suggestion, never applied. Download reuse not built (needs `engine/download.py`, out of scope). Not checked against YouTube live.

## Fixes after the independent review (December 11)

- UIX-042: one lookup at a time across Studio; other requests answer `pending` or `busy` at once; a 15 s deadline per lookup; failures kept in a bounded list; cache files named by a hash with the video ID checked on read; non-object JSON is a miss; weak or empty answers expire after 6 hours. yt-dlp makes about six HTTP requests and resolves formats even with `process=False` (reviewer's probe); no media is downloaded.
- Cue start and end fields fit the default 340 px inspector; the m:ss reading sits under the field, and the pair stacks when narrow.
- Remembered panel widths are fitted to the window so the preview keeps at least 360 px, re-fitted on resize; Home and End move a handle to its limits.
- ↑ ↓ act only while a clip is previewed (otherwise the page scrolls). A, R and E do nothing when focus is on a button, disclosure, link, media or widget, or while a menu is open; Esc closes an open Project actions menu before the preview.
- Development checks are recognised only by known prefixes (`[Sprint N…]`, `[Internal evaluation]`, `[Dev…]`, `[Check…]`, `[Test…]`); "[4K] Kochi vlog" stays an owner project with its full title. `studio/feedback_summary.py` still counts any "[" title as development: a known difference, not changed here.
- Not done: clamping time fields on blur. The timeline suites require out-of-range entries to be blocked at Save with a message, so silent correction would hide them.
