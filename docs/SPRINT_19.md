# Sprint 19 · Owner acceptance feedback: captions, endings, rejection feedback

December 10, 2026. Tasks: EVL-017, CAP-017, EDT-021, EDT-022, UIX-031, RFM-009 (M0). [Roadmap](ROADMAP.md) · [Sprint 18](SPRINT_18.md) · [Acceptance guide](OWNER_ACCEPTANCE_GUIDE.md)

## Summary

- **Owner evaluation (EVL-017):** the owner reviewed the Paalukachal project and approved 1 clip and rejected 9.
  - This is human evaluation evidence, recorded apart from every developer-agent reading.
  - The decisions are kept exactly as the owner made them.
- **Caption walls (CAP-017, P0):** found and fixed.
  - **Cause:** six of the rejected clips were saved before captions were cut into two-line screens (CAP-016). They still held one recogniser row per cue, up to 230 characters and 12 s. Saved captions render exactly as stored, so these burned in as blocks of five to nine lines over people's faces.
  - **Detection:** Studio now finds such clips.
  - **Rebuild:** they can be rebuilt one at a time or in bulk. Edited captions and exported clips are never replaced in bulk.
  - **Two lines guaranteed:** a two-line screen now always burns in as two lines.
  - **Preview matches export:** the editor preview draws captions at the export's size, margins and line breaks.
- **Endings (EDT-021, P0):** new clips now end where speech pauses. Only the end of a clip moves; cuts inside a story are never changed. The approved clip's construction is unchanged.
  - **Window cuts:** a clip whose last row is a 12 s recogniser window cut in the middle of speech is extended to the pause, or moved back.
  - **Fillers:** a one-word filler at the end is dropped.
  - **Reactions:** vlogs keep up to 0.8 s of silence after the last word.
  - **No safe fix:** when none of these is possible, the clip says it ends mid-sentence.
- **Rejection feedback and clip list (UIX-031):**
  - optional rejection reasons;
  - counts for recommended, needs review, approved and rejected;
  - approved clips keep their place in the list; rejected clips are collapsed under Rejected and nothing is deleted;
  - an approved clip no longer shows "Needs review"; the checker's concerns stay under "Checker's notes";
  - Undecide.
- **Not live:** the live Studio still runs `262a032`. These changes need an approved idle restart.
- **Provider use:** no Gemini request, no model download, no change to the approved export and no production default changed.

## Phase 1 · Owner evaluation (EVL-017)

Source: the clip decisions in the live database when the feedback arrived, saved as a lock-free snapshot at `storage/validation/sprint19/owner-eval/studio-at-feedback.sqlite3`, with integrity ok. The owner's summary is the other source. The record is in `storage/validation/sprint19/owner-eval/owner-review.json`.

| Clip | Owner decision | Built by | Length | Captions as saved | Layout saved |
| --- | --- | --- | --- | --- | --- |
| `141de907` "ഡാനി ചാച്ചൻ പാത്രം…" (sample export) | **Approved** | local rules, vlog policy | 50.0 s, 4 cuts | 18 two-line screens (rebuilt in sprint 15), Minimal | Automatic (exported with the whole picture over a blurred background) |
| `10525240` "Unboxing the Apartment" | Rejected | Gemini highlight | 58.0 s | none | Whole picture |
| `2b23530f` "വെൽക്കം ടോ…" | Rejected | local rules | 56.1 s, 4 cuts | 7 old cues, up to 218 characters | none saved |
| `e3378f07` "ഇനി നമ്മുടെ വണ്ടി…" | Rejected | local rules | 56.5 s, 4 cuts | 15 two-line screens | Automatic |
| `69f904d1` "പ്ലാന ഒന്നും…" | Rejected | local rules | 58.2 s, 5 cuts | 7 old cues, up to 230 characters | none saved |
| `53eedc03` "ഇനി നമ്മുടെ മെയിൻ ഐറ്റം…" | Rejected | local rules | 53.6 s, 2 cuts | 7 old cues, up to 157 characters | none saved |
| `67a8f169` "ഉ എവിടെയെങ്കിലും…" | Rejected | local rules | 58.9 s, 5 cuts | 8 old cues, up to 157 characters | none saved |
| `14ff163b` "ഇത് ഹന്നജയസിന്റെ…" | Rejected | local rules | 55.8 s, 4 cuts | 6 old cues, up to 152 characters | none saved |
| `df788f72` "എടു എ തിയുടെ…" | Rejected | local rules | 57.5 s, 5 cuts | 6 old cues, up to 210 characters | none saved |
| `7812a008` "[Sprint 15 check] Visual moment" | Rejected | developer test clip (manual) | 16.0 s | off | Automatic |

**What the owner said:**
- One clip was approved for good overall quality and caption placement.
- Nine were rejected. The reasons reported include poor caption placement and unsatisfactory endings.
- No reasons were given per clip. This report does not assign a reason to any one clip.

**The approved reference (`141de907`):**
- Cuts, in source seconds: 715.30–727.30, 739.30–744.11, 756.51–780.51 and 792.51–801.71.
- Captions: two-line screens from the whole-source transcript, timing estimated, template Minimal, default position (lower safe area).
- Layout: Automatic. Its export shows the whole picture over a blurred background, with the captions in the blurred band below the picture, clear of faces.
- Contact sheet: `storage/validation/sprint19/owner-eval/sheet-141de907-approved.png`.
- It ends on a complete sentence. Two of its internal cuts fall inside running speech, and the owner approved it with them.

## Phase 2 · Captions (CAP-017)

**Findings.** These are developer-agent diagnostics, not owner ratings:

| Defect | Evidence | Fix |
| --- | --- | --- |
| Old saved caption sequences | 6 rejected clips hold pre-CAP-016 cues: 152–230 characters, up to 12 s. In the editor, cue 105.9–117.8 s of `2b23530f` draws nine lines over both faces (`storage/validation/sprint19/screens/editor-old-caption-wall.png`). | The project detail reports `captionLayout` for each clip: screens, screens over two lines, and whether the captions were edited. The clip card and the editor's Captions tab say so. **Rebuild old captions** rebuilds every unedited clip that has no export and no running export. The editor's Rebuild captions handles the rest, one clip at a time, with confirmation for edited text. |
| Two-line screens burned in as three | Measured with the export's own renderer: 2 of 116 shaped Malayalam screens drew three lines. Widest glyphs reach 35 px per width unit against the 31.2 px estimate. The approved export and `e3378f07` each show one three-line screen. | The export writes the shaper's balanced break as `\N` and turns wrapping off (`{\q2}`) for that cue. Result: 116 of 116 screens draw one or two lines, horizontal extent 112–916 px of 1080. A cue that cannot fit two lines, such as a long word or a manual wall, is still left to the renderer. |
| Preview versus export | The preview's caption font was a fixed 10–14 px with its own margins and wrapping, unrelated to the export. | The preview monitor is the 1080 px canvas in container units: the template's font size and outline, the export's 115/170 px margins and each position's vertical margin, and the same line break, ported to `caption-lines.ts`. Parity is tested against Python, with 0 of 116 project screens differing. Measured on a 270 px monitor: 15 px Minimal font (60/1080 × 270), and the same break as the approved export's frame. |
| Captions over faces in a split | The `e3378f07` export (made before sprint 17) places the lower-safe-area caption over the lower subject's chin and hands (`e3378f07-51s.png`). | Already fixed in sprint 17: split captions sit on the seam, including an Automatic cut that resolves to a split. It was not re-rendered for the owner. |
| Malayalam segmentation | The recogniser writes no punctuation, so screens break by width and pauses only. | Unchanged. Clause-aware Malayalam breaking would need punctuation or a language model (EDT-017). |

**Rebuild in the sandbox (copy of the owner's data):**
- "Rebuild old captions" rebuilt 6 clips and skipped none. The approved clip and the exported clips were not touched.
- Every decision was kept, and 0 screens over two lines remain.
- An export of rebuilt `2b23530f` in the sandbox shows every screen on one or two lines, below the picture (`storage/validation/sprint19/screens/rebuilt-2b23530f-export-sheet.png`).
- The owner's live clips are not rebuilt. That is the owner's choice after the restart.

**Framing observation (RFM-009, recorded only):**
- Six of the rejected clips have no saved layout, so they export with the whole picture on black, letterboxed.
- The approved clip uses Automatic, which here gave the whole picture over a blur.
- Whether the owner wants Automatic as the default for new local clips is an owner decision.

## Phase 3 · Endings (EDT-021, EDT-022)

**Diagnosis of the final cuts.** This is a developer-agent reading against the cached Sherpa transcript, using token points. The owner gave no reasons per clip, and nothing here is an owner rating.

| Clip | Final cut | Reading |
| --- | --- | --- |
| `e3378f07` | 12 s window cut; the next word follows 0.44 s after the end | Stops mid-sentence ("when we normally come on a trip…" continues "…don't plan anything") |
| `69f904d1` | 12 s window cut; the next token follows 0.04 s after the end | Stops mid-word |
| `14ff163b` | Window cut, but with a 2.2 s pause | Unclear ending ("eating the fruit like this"); the next row changes topic |
| `df788f72` | Last row is a lone "ഏ" | Ends on a filler |
| `67a8f169` | Last row is a lone "guys", then a 4.8 s pause | The milk-boiling moment, the event the video is named for, follows right after the end: missing payoff |
| `53eedc03` | 4.2 s pause after the end | Pause-wise a clean ending |
| `2b23530f` | Complete sentence, next row 0.02 s later | Complete thought |
| `10525240` | Ends inside a row, mid-sentence | Gemini highlight; no captions |
| `141de907` (approved) | Complete sentence | Reference |

**Root cause.**
- Sherpa rows are speech regions cut at 12 s windows, and the Malayalam transcript has no punctuation.
- So every row was treated as a complete unit, including window cuts in the middle of speech.
- On this transcript, all 43 rows that touch the next one are 12 s window cuts. Every natural row break has at least 0.53 s between token points.

**Change.**
- Rows now carry the first and last token point of each segment (`speechStart`, `speechEnd`). The row fingerprint is unchanged.
- `narrative.speech_runs_on` marks a window cut where the speech gap is under 0.7 s.
- `moments.settle_ending` then moves only the end of the last cut, in this order:
  1. extend over run-on rows while the clip stays within the maximum;
  2. else move back to a row that ends on a pause while it stays over the minimum;
  3. else drop the last cut, if it does not hold the payoff and the cut before it ends on a pause;
  4. else keep the clip and add the concern "ends mid-sentence…", which shows on the card.
- A closing one-word filler under 1 s is dropped.
- Vlog clips keep up to 0.8 s of silence after the last row, never into the next row and never past the source.

A first version changed sentence grouping everywhere. It rebuilt the approved clip as two cuts instead of four, so it was narrowed to endings only: that change was not asked for, and the approved clip is the positive reference.

**Offline result on the cached analysis** (same transcript and seeds as live job `c8c25cb3`, rules route, no model; reproduced exactly before the change). Output in `storage/validation/sprint19/endings/`.

| Clip built at | Before | After |
| --- | --- | --- |
| 17.9 s | ends 151.33 | unchanged |
| 105.8 s (`e3378f07`) | ends mid-sentence, unflagged | same cut, now flagged "ends mid-sentence" (extending would pass 60 s; the last cut holds the payoff) |
| 199.8 s (`69f904d1`) | ends mid-word, unflagged | same cut, now flagged |
| 434.5 s (`53eedc03`) | 533.83 | 534.38 (+0.55 s reaction room) |
| 514.7 s (`67a8f169`) | 633.51 | 634.06 (+0.55 s); the payoff after the pause is still missed |
| 582.6 s (`14ff163b`) | 715.30 | unchanged (ends at a 2.2 s pause) |
| 715.3 s (approved) | 801.71, 4 cuts | 801.77, same 4 cuts |
| 768.5 s (`df788f72`) | ends on "ഏ" | filler dropped, ends 911.54 |

**What this does not fix:**
- The two mid-sentence clips can only end cleanly by cutting inside their last 12 s row. Those rows hold pauses of 1.76 s at 193.4 s and 3.32 s at 333.1 s. Rows are atomic today, so this is recorded as **EDT-022**.
- Missing payoffs, such as the milk boiling after `67a8f169`, need an understanding of the content, which the no-model route does not have.
- Topic changes near the end are not detected.
- No claim is made beyond this one project.

## Phase 4 · Rejection feedback and clip list (UIX-031)

- **Reasons:**
  - A rejected card offers optional reasons: Poor opening, Poor ending, Missing context, Caption issue, Framing issue, Uninteresting moment, Other, with a note.
  - They are stored in a new `clip_feedback` table, apart from the clip, so saving one never changes the clip's edit, revision, decision or export.
  - They are cleared when the clip is no longer rejected, and deleted with the project.
  - They are human feedback only. Clipr never writes them.
- **Clip list:**
  - counts "N recommended · N need review · N approved · N rejected";
  - recommended and approved clips first, in their original order, so a card does not jump away when it is approved;
  - then Needs review (undecided clips only);
  - Rejected collapsed by default, with "Kept, not deleted".
  - A first version moved approved clips to their own section at the end. It was changed because that moved cards out from under the pointer, and it broke three browser suites that locate cards by position.
- **Approved clips:** an approved or rejected clip no longer carries the "Needs review" tag. The checker's original concerns stay readable under "Checker's notes".
- **Undecide:** returns a decided clip to pending.
- **Screenshot:** `storage/validation/sprint19/screens/clips-top.png` (sandbox).

## Verification

- **Backend:** 482/482 unit tests, including the new `tests/test_owner_feedback.py` (20) and `tests/test_caption_line_parity.py` (2).
- **TypeScript:** `npx tsc --noEmit` clean.
- **Browser regression:** 181/181 checks in 14 suites in one run on the final tree, with the isolated production build. This includes the new `tests/browser/decisions.mjs` (9 checks): counts, list order, collapsed Rejected, "Checker's notes" on an approved clip, reasons saved without changing the clip, Undecide, the caption wall and its rebuild, and preview font size against monitor width for Minimal and Karaoke. Sandbox provider usage: none, 0 YouTube seconds. Log: `storage/validation/sprint19/browser-regression.log`.
- **Independent review:** an independent code review of the diff found 10 issues; 9 were fixed and covered by tests:
  - a vlog tail past the end of the source;
  - a forced break on an overlong word;
  - double spaces;
  - wide characters in the preview;
  - bulk rebuild during an active export;
  - "ends mid-sentence" not surfaced;
  - stale reasons after Undecide;
  - the reasons form not resetting;
  - dropping a cut that holds the payoff.

  The layout report now also measures cuts with no saved style as karaoke, as the export does.
- **Sandbox:** sandbox Studio on 8012/3013 with a copy of the live data taken at the feedback.
- **Provider usage:** none. The live Studio was not restarted or written to. The approved export and the live decisions are unchanged.

## Owner decisions

1. Approve an idle restart to put sprint 19 live.
2. Then choose whether to run **Rebuild old captions** on Paalukachal. It touches only the 6 rejected clips with old captions, and keeps their decisions.
3. Decide whether new local clips should default to Automatic layout, like the approved clip (RFM-009).
4. Optionally give reasons on the 9 rejected clips. Per-clip reasons would separate caption problems from ending problems.
