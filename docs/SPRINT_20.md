# Sprint 20 · Live rollout of sprint 19 and owner usability requests

December 10, 2026. Tasks: CAP-017, CAP-018, CAP-019, UIX-031, UIX-032, UIX-033, UIX-034, RFM-009, EDT-021, EDT-022, EDT-023, EDT-024 (M0, EDT-023 M1). [Roadmap](ROADMAP.md) · [Sprint 19](SPRINT_19.md) · [Acceptance guide](OWNER_ACCEPTANCE_GUIDE.md)

## Summary

- **Live now (`b0428c1`, sprint 19):**
  - The owner approved one idle restart, which put sprint 19 live.
  - The database was backed up after a graceful shutdown.
  - Owner data is preserved: the 8 original tables are unchanged, `clip_feedback` was added, and 14 export and caption files are hash-identical.
- **Legacy caption rebuild (owner decision):**
  - Rebuild old captions ran on Paalukachal: 6 rebuilt, none skipped, 0 caption walls left.
  - Approved and rejected decisions, exports, edited captions and the approved clip `141de907` are unchanged.
- **Built after the restart, verified offline and in the sandbox, not live.** Each needs another approved restart.
  - **Two-line maximum (CAP-018):** a saved cue too long for two lines is drawn as consecutive two-line screens in the export and the preview. The saved text is never changed.
  - **Automatic layout (UIX-033, RFM-009):** newly built clips start on Automatic and the editor's Layout control overrides it. Existing clips are not changed.
  - **CC in the preview (UIX-034):** hides captions in that preview only. Nothing is saved.
  - **Clip origin (UIX-032):** clips are marked New, Earlier version or Development check. A note says decisions on earlier clips do not describe the current engine.
- **Readability (CAP-019):** reviewed against `141de907`. The preview matches the export, and no size or padding change is warranted.
- **Limitations recorded:**
  - EDT-022: cuts inside the last row;
  - EDT-023: visual payoffs;
  - EDT-024: topic drift at clip ends.
- **Tests:**
  - 488/488 backend;
  - TypeScript clean;
  - browser 183/183 in 14 suites;
  - sandbox provider usage none, 0 YouTube seconds.
- **Not done:** no Gemini request, no model download, no benchmark, no editorial rewrite.

## The historical approval rate is not engine performance

The owner approved 1 of 10 Paalukachal clips in sprint 19 (EVL-017). That is human evidence about those 10 clips, built in sprint 18 by development sessions with the engine as it was then. It is **not** a measure of the current engine:
- the endings change (EDT-021) and the caption fixes (CAP-017, CAP-018) came after those clips were built;
- no clip has yet been built by the current engine on a fresh owner run.

Studio now shows this. In the live project's data, all 10 Paalukachal clips read Earlier version or Development check, with that note above the list.

## Phase 1 · Approved restart onto `b0428c1`

| Step | Result |
| --- | --- |
| Queue before stop | Idle: no queued or running job |
| Graceful stop | SIGTERM to the launcher; ports 3011 and 8010 closed at 18:42:00 |
| Backups | `storage/validation/sprint20/activation/studio-before.sqlite3`, then `studio-after-shutdown.sqlite3` after the processes had exited. Integrity ok for both. The two compare identical (8 tables): 5 projects, 26 clips, revision sum 54, 21 jobs |
| Owner files | `files-before.sha256`: 14 MP4 and SRT files |
| Start | `CLIPR_STUDIO_HIGHLIGHT_REQUESTS=3 ./start.sh --no-open` on `b0428c1`. Web 200, status API answers, worker request limit 3 |
| After start | Compared with the backup: the 8 original tables are unchanged and `clip_feedback` is new (9 tables). All 14 files hash OK |

## Phase 2 · Rebuild of the legacy caption sequences (owner decision)

- **Before:** snapshot `studio-before-caption-rebuild.sqlite3`.
- **Request:** `POST /api/projects/{Paalukachal}/captions/rebuild-old`. The result is in `rebuild-old.json`.
  - **Rebuilt:** `2b23530f`, `69f904d1`, `53eedc03`, `67a8f169`, `14ff163b` and `df788f72`.
  - **Skipped:** none.
- **After:**
  - 0 clips with screens over two lines;
  - only those 6 clips changed;
  - every decision and media link is unchanged;
  - `141de907` is byte-identical;
  - all 14 files still hash OK.
- **Live browser check (read-only, `storage/validation/sprint20/live/`):**
  - **List:** reads "0 recommended, 0 need review, 1 approved, 9 rejected". No rebuild banner and no walls; Rejected is collapsed.
  - **Editor:** `2b23530f` segment 2 shows a two-line screen at 15 px on a 270 px monitor.

## Phase 3 · Two lines at most, everywhere (CAP-018)

- **Problem:** the sprint 19 two-line break applies only when the text fits two lines. A saved cue that does not fit, such as legacy or hand-written text, was still left to the renderer.
- **Export:** `engine/caption_screens.display_screens(cue, size)` runs the shaper on a copy of the cue. It uses the same cut points and timing rules: word times when usable, otherwise shared by length, with a 0.6 s hold cap. `engine/media.caption_lines` draws each screen through the existing path, with its own break and its own word highlighting.
- **Saved data:** the saved cue is untouched. `rendered_sizes` still returns one measurement per saved cue.
- **Preview:** `apps/web/app/caption-lines.ts` `displayScreens` and `displayLinesAt` port the split exactly, including Python's whitespace split, compensated float sum and ties-to-even rounding. The editor and Clip preview draw the screen visible at the playhead.
- **Parity:** 10 cues (Malayalam, English and mixed; with and without word times; condensed; too little time; one long token; overlay) at sizes 60, 66 and 80, about 9,000 sample times. Python and TypeScript agree exactly.
- **Real render** of a 12 s cue through the export's ASS path, heights in output pixels. Two lines measure about 102–136 px on Latin reference text; three lines would start near 180–240 px.

| Template | Malayalam, 234 characters, before | After | English, 224 characters, before | After |
| --- | --- | --- | --- | --- |
| Minimal 60 | 598 px (~10 lines) | 5 screens, 118–126 px | 412 px | 7 screens, 52–112 px |
| Karaoke 66 | 732 px (~11 lines) | 6 screens, 118–138 px | 518 px | 8 screens, 56–122 px |
| Bold 80 | 1090 px (~14 lines) | 7 screens, 142–158 px | 790 px | 8 screens, 56–150 px |

- **Live data impact (read-only check):**
  - No Paalukachal clip has a cue that needs splitting, so the approved export would be drawn the same.
  - The 5 pending NASA internal-evaluation clips have cues that would be split.
- **Still over two lines:** one word wider than two lines, text with its own line breaks, and overlay text. These are drawn as before.
- **Gaps:** with measured word times and a pause over 0.6 s, a screen can end before the next begins.
- **Wording:** the wall notices on cards and in the Captions tab now say these captions are shown as several two-line screens, and that a rebuild times them to the speech.

## Phase 4 · Automatic layout for new clips (UIX-033, RFM-009)

- **Default:** `studio/store.record_candidates` gives new highlights and every new story cut `framing: {"mode": "auto"}`, unless the candidate carries a layout. The planner's own suggestion (`editingRecommendation.layout`) stays in the candidate for reference.
- **Override:** the editor's Layout control overrides the default per clip or cut.
- **Existing clips:** never changed. The update path for existing clips does not touch layouts, and no migration was run.
- **Export:** resolves Automatic for highlights and story cuts, as before. A real render with Automatic passes in `tests/test_studio.py`.
- **Browser suites:** the older suites were written for the earlier editor default (centre crop for highlights, whole picture for story cuts). Their seed helper now sets that layout unless a suite asks for Automatic, as it already did for audio.

## Phase 5 · CC in the preview (UIX-034)

- **Where:** a CC button in the bottom-right corner of the editor and Clip preview monitors, a corner no caption position reaches.
- **What it does:** hides or shows the preview's spoken captions. It is local state: no request is sent, and the clip's revision and timeline stay the same. The browser test records every non-GET request and finds none.
- **Accessibility:** the accessible name includes the visible "CC", and `aria-pressed` gives the state. Axe is clean in both themes.
- **Exports:** an exported MP4 has its captions burned in, so the switch does not apply to it.

## Phase 6 · Earlier and new clips (UIX-032)

- **Stamp:** new clips record `recordedAt` and `engineRevision`. The revision is read from the checkout's Git files without starting a process.
- **Tags on each card:**
  - **New:** stamped, not made by the owner;
  - **Earlier version:** an unstamped engine clip;
  - **Development check:** the project or clip title starts with "[Sprint N".
- **Note above the list:** when any earlier or development clips are present, the list says "N of M clips were made by an earlier version of Clipr or during a development check. Their approvals and rejections describe that work, not how the current engine performs. Clips you make now are marked New."
- **Owner-made clips:** keep their existing labels.
- **Rejected clips:** stay in the collapsed Rejected section (UIX-031), unchanged.
- **Sandbox (copy of the owner's data, `storage/validation/sprint20/screens/clip-list-origins.png`):** 9 Earlier version and 1 Development check (`[Sprint 15 check] Visual moment`), with the note.

## Phase 7 · Readability against the approved clip (CAP-019)

- **Approved export:** `141de907`, frame at 1.5 s (`storage/validation/sprint20/readability/approved-export-1.5s.png`).
  - Template: Minimal, 60 px Arial or Noto Sans Malayalam, white, outline 3, shadow 1, **no background box**.
  - Two lines in the lower area, about 78–83% down the frame, over the blurred surround.
- **Sandbox preview of the same clip** (`approved-preview.png`): the same two lines and break ("ഡാനി ചാച്ചൻ പാത്രം / വാങ്ങിച്ചിട്ട് ഞാൻ പറഞ്ഞു"), at 15 px on a 270 px monitor (60/1080), at the same height.
  - The preview shows black rather than blur above and below, because Automatic is not yet calculated there. The layout badge says so.
- **Other Paalukachal clips:** all use the same Minimal template, so the 6 rebuilt clips now match the approved clip's typography.
- **Decision:** no change to size, outline or padding.
  - No template has a background box, so there is no box padding to adjust.
  - Legibility over bright backgrounds was not measured. It stays open under CAP-019's note and would need owner input before adding a box style.

## Limitations recorded

| ID | Limitation | Example |
| --- | --- | --- |
| EDT-022 (P1, pending) | Rows are atomic, so a clip whose last 12 s row has an internal pause cannot end at that pause | Pauses of 1.76 s at 193.4 s and 3.32 s at 333.1 s |
| EDT-023 (P1, pending, M1) | The no-model route reads only the transcript, so a clip can stop just before the visual event it leads to | The milk boiling after `67a8f169` |
| EDT-024 (P1, pending) | Topic changes near the end are not detected | `14ff163b` closes as the next row changes topic |

## Verification

| Check | Result | Evidence |
| --- | --- | --- |
| Backend | 488/488 | `storage/validation/sprint20/unit-tests.log` |
| TypeScript | `npx tsc --noEmit` clean | |
| Browser regression | 183/183 in 14 suites, sandbox provider usage none, 0 YouTube seconds | `storage/validation/sprint20/browser-regression.log` |
| Sandbox | Approved-clip preview, clip list labels | `storage/validation/sprint20/readability/`, `screens/` |
| Live | Restart and rebuild checks above; the live Studio still answers after the sandbox was stopped | `storage/validation/sprint20/activation/`, `live/` |

- **First regression run:** 10 failures, all caused by this sprint's changes:
  - 4 axe failures on the first CC label (its accessible name lacked the visible "CC");
  - 4 checks in the history, shortcuts and captions suites that expected the earlier layout default;
  - 2 bugs in the new decisions checks: a project title that contained another, and a wrong "nothing to save" check.
- **Fixes:** all were fixed, and the second run passed.
- **Unit tests:** one unit test was failing because `engine_revision` started `git`, which a test that patches process launches intercepted. The revision is now read from the Git files.

## Commits

- `f24afff`: two-line display split (CAP-018).
- `92a1a1d`: Automatic layout default, CC switch, origin labels, preview split wiring (UIX-032–034).

## What is live and what is not

| Change | State |
| --- | --- |
| Sprint 19: caption walls fix, endings, rejection reasons, counts, Rejected section | **Live** (`b0428c1`) |
| Legacy caption rebuild on Paalukachal | **Done live** |
| CAP-018, UIX-032, UIX-033, UIX-034 | **Live** (`a4b32c5`, activated after sprint 20 with owner approval) |

**Activation, December 10 (owner approved).**
- **Stop:** the queue was idle. SIGTERM went to the launcher, and Studio stopped in 2 s at 19:18:47.
- **Backups:** `storage/validation/sprint20/restart-a4b32c5/studio-before.sqlite3` and `studio-after-shutdown.sqlite3`. Integrity ok for both, and they compare identical (9 tables).
- **Start:** on `a4b32c5`; the web interface was rebuilt; worker request limit 3.
- **Preservation:**
  - database identical to the backup (9 tables);
  - 5 projects, 26 clips (decision, revision, media, timeline and candidate unchanged), 14 export and caption files hash OK;
  - `141de907` still approved with its export.
- **Live checks (read-only):**
  - **Paalukachal list:** 1 approved, 9 rejected, Rejected collapsed, 0 walls. 9 clips read Earlier version and 1 Development check, with the history note.
  - **CC:** in the editor of a rebuilt clip, CC hid the caption and restored it with no write request; the caption showed at 15 px on a 270 px monitor.
  - **NASA project:** the editor shows the reworded wall notice. It has no local source, so its preview is the YouTube player and has no caption overlay.
- **Rendering:** the NASA clip's 143-character cue, drawn offline with the live code, became 5 screens of 112–118 px (two lines) and 56 px.
- **Automatic default:** on a temporary copy of the database, new clips got Automatic, an explicit layout was kept, and the stamp was `a4b32c5`; the copy was then deleted.
- **No new clip in any owner project.** No Gemini request, no model, no benchmark.

The live Studio is ready for owner acceptance testing. See [the guide](OWNER_ACCEPTANCE_GUIDE.md#fresh-acceptance-test-sprint-20).
