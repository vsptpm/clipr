# Second Cut Studio production fixes: Mannan Tribe clip (December 11, 2026)

Owner-reported blockers on the Mannan Tribe documentary clip:
- automatic reframing;
- Malayalam captions;
- batch layout controls, added later.

Roadmap: RFM-011, RFM-012, RFM-013 and CAP-020, with the new limits CAP-021, CAP-022 and RFM-014.

**State: accepted by the owner on December 11. Running on the dev Studio (3020/8020, `f8d62cd`) after an approved restart; not on the live Studio (8010/3011, `dc15cbc`), which was not touched.** See [Dev rollout and font comparison](#dev-rollout-and-font-comparison-december-11) for the restart, the Noto Sans Malayalam comparison and one further preview fix (RFM-015) that is not on the dev Studio yet.

## How it was reproduced without touching the owner's project

- **Copy.** The owner's project lives in the dev store `storage/dev/sprint26/studio`:
  - project `447f0fed…`, clip `38e57888…`;
  - 63.60 s, 6 segments, source 128.9–277.7 s, non-contiguous.

  It was copied to `storage/dev/mannan/studio` through a database backup, with the other projects deleted from the copy. The source was copied with its timestamps (`cp -p`), because saved layout plans are keyed by name, size and mtime.
- **Reproduction Studio.** It runs from the working tree on ports 8030/3030 with Gemini and YouTube keys blank (`storage/dev/mannan/serve.sh`).
- **Owner's store.** It has no `export_outdated` table, so none of the new code has run against it. The clip there is now at revision 7 with a newer export, made by the owner's own use of the dev Studio during this work.

## 1. Automatic reframing

### Root causes

| Report | Cause | Where |
| --- | --- | --- |
| 54.82 s (source 4:22.55, segment 5): blurred background without the clear picture | **Preview only.** `.sourceMonitor .fitBackdrop + video { position: relative }` lifts the video above the absolutely positioned blurred canvas, but only when the video directly follows the canvas. For an Automatic segment planned as Blurred background, the playhead badge (`<p class="layoutBadge">`) sits between them. The rule then missed and the canvas covered the video. Manual Blurred background (segment 1) has no badge, which is why it worked. | `apps/web/app/studio.css` |
| 62.59 s (source 4:36.68, segment 6): the preview shows a face crop, the panel says blurred background | The Layout panel describes the **selected** segment (segment 5, Blurred background), not the segment at the playhead (segment 6, face crop). Both were right about different segments, and nothing said which segment the panel meant. | `story-editor.tsx`, `editor-tools.tsx` |
| No way to reprocess framing | The plan button disappeared once a plan existed, and plans were served from an in-memory cache. | `editor-tools.tsx`, `studio/api.py` |

Checked and found correct:
- **Plan identity.** Name, size and mtime, engine revision and cut times; a stale plan is never shown.
- **Source-to-output mapping across the gaps.** Each badge and plan matched its segment at every output time probed.
- **The export.** It plans again with the same `automatic_framing` as the preview, so preview and export agree on the layout.
- **Shot changes inside a segment.** Segment 6 follows the man, then the woman after the cut.

### Fixes

- **Picture in front.** The rule is now `.fitBackdrop ~ video`, which holds with the badge in between.
- **Playhead badge.** It names the segment at the playhead and its layout, for example "Segment 6 of 6 · Automatic · Crop that follows the face", "Segment 4 of 6 · Automatic · Blurred background" or "Segment 2 of 3 · Manual crop (chosen)".
- **Panel subject.** The Layout panel now starts with the segment it describes ("Segment 5: planned for export as …").
- **Recalculating (RFM-012).**
  - "Recalculate segment N" and "Recalculate all automatic segments" in the story editor; "Recalculate layout" in the highlight editor.
  - `POST /layout-plan?refresh=true` bypasses the in-memory result and reads the faces again.
  - It only saves layout plans. No transcript, analysis or Gemini request; cut times, captions, edits and the decision are unchanged.
- **Manual override per segment.** This already existed: the Layout select. It is now named on the badge as "(chosen)".

### Verification on the exported MP4

- **Export.** Exported in the reproduction copy (job `7b58d08a…`): 1080×1920, 63.6 s.
- **Frames.** One or more per segment: output 5.8, 14.0, 30.0, 51.0, 54.82, 57.5, 60.0 and 62.59 s, in `storage/dev/mannan/export-frames/` (`contact.png`).
- **Segments 1–5.** The clear picture sits over the blurred copy in every frame, including the reported 54.82 s.
- **Segment 6.** A face crop that follows the man (60.0 s), then the woman after the shot change (62.59 s).
- **Preview at 54.82 s.**
  - Before: `videoPosition: static`, canvas on top (`storage/dev/mannan/probe/mannan-before/`).
  - After: `relative`, the video on top while paused and while playing (`mannan-after/`, `mannan-play-after/after-s5-playing.jpg`).
- **Preview against export.** `export-frames/preview-vs-export-s4.png`: same layout and caption.

## 2. Malayalam captions

### Root causes

- **The text arrives already malformed.** It comes from the recogniser (Sherpa IndicConformer) and passes through caption generation, saving, wrapping and rendering unchanged. Malformed sequences found in this clip's saved cues:
  - a doubled vowel sign: രുചിിയ;
  - a vowel sign after an independent vowel: ഇീ;
  - a vowel sign after a virama: ശ്ി, ത്ൈ.

  No font can shape these, so HarfBuzz draws a dotted circle (U+25CC).
- **The ൻ്റ spelling.** The recogniser writes the chillu-virama-ra form (U+0D7B U+0D4D U+0D31). The installed Malayalam Sangam MN and Malayalam MN draw a dotted circle for it. The traditional ന്റ spelling shapes correctly.
- **Different fonts in preview and export.** Neither named a Malayalam font:
  - the export asked libass for Arial and got whatever fallback it found;
  - the preview's `@font-face` used a weight range (`100 900`) that makes Chrome draw the Regular instance of a local font, so the preview was lighter than the export.
- **Checked and correct:**
  - Wrapping splits only at spaces and never inside a cluster.
  - A virama before a space (samvruthokaram) is valid and kept.
  - Chillus and conjuncts are kept.
- **Not fixable at render time: joined words** such as സമൂഹമാണ്ത്തശ്മാണ്ടായിരുന്നില്ലോ. The recogniser emits them, and a word boundary cannot be inferred safely, so they need a manual edit or a better recogniser (CAP-021).

### Fixes (CAP-020)

- **`engine/malayalam_text.display()`**, with a browser twin in `apps/web/app/malayalam.ts`. It changes the text as drawn only:
  - NFC normalisation;
  - ൻ്റ becomes ന്റ;
  - a vowel sign or virama that does not follow a consonant is left out.

  Valid text, chillus, conjuncts, spacing, Latin, numbers and punctuation are unchanged. **The saved cue, including manual corrections, is never modified.**
- **Export.** Every Malayalam run is drawn in one named font through override tags, outside any existing override block: Malayalam Sangam MN, Bold, so strokes survive the outline at phone size. `CLIPR_MALAYALAM_CAPTION_FONT` overrides the font, and a Malayalam font chosen in the caption style is kept.
- **Preview.** The caption face lists the same font by PostScript name first, with one face for weight 400 and one for 700, both the Bold font. The preview now matches the export's weight.
- **Noto Sans Malayalam SemiBold.** Installed later with owner approval and compared; not the default (CAP-022, see the comparison below). The CSS and the environment variable already accept it.

### Verification

- **Export, full resolution.** `export-frames/captions-after.png` shows segments 4, 6 and 3 with no dotted circle. ന്റെ, ഷ്ഠ and the chillus ൻ, ൽ and ൾ shape correctly.
- **Before and after through the same libass path.** `export-frames/captions-before-after.png`: four dotted circles before, none after, on the clip's own malformed cues.
- **Preview against export.** `preview-vs-export-s4.png`: same text, line breaks, glyph shapes and weight.
- **Phone size.**
  - `export-frames/export-phone-390.png`: exported frames scaled to 390 px wide.
  - `probe/mannan-captions-phone/`: the editor at a 390×844 viewport.

  Shaped and legible. The size is the clip's caption style setting and was not changed.
- **Tests.** `tests/test_malayalam_captions.py` covers:
  - chillus, conjuncts, vowel signs, long words, mixed script, numbers and punctuation;
  - orphan signs; the NTA spelling; NFC;
  - font runs outside override blocks; the saved cue untouched;
  - Python/TypeScript parity.

  Three existing caption tests were updated to read the text through the new font tags; one of them now expects the orphan sign ത്ൈ to be dropped from the drawing.

## 3. Batch layout controls (RFM-013)

- **One clip.** In the story editor, "Use this layout for N other segments" applies to the whole clip:
  - one undo step;
  - "Also replace layouts chosen by hand" is off by default;
  - the hint says how many segments keep their chosen layout.
- **Every clip in the project.** The clip list has a "Layout for all clips" panel:
  - `POST /api/projects/{id}/layout/apply`, which counts first (`dryRun`, the default) and states "N of M clips will change (K segments)" before applying;
  - hand-chosen layouts are kept unless replacing is ticked.
- **Applying a layout:**
  - changes only `framing` and bumps the revision;
  - keeps cut times, captions, edits and the decision;
  - keeps an existing export linked and on disk, marked "Exported before its layout was changed" (`export_outdated`, cleared by the next export).
- **Recalculating every clip.** "Recalculate automatic framing for N clips" asks before it runs. `POST /api/projects/{id}/layout/recalculate` plans each clip and cut from its own shots and reports per-clip failures. It never copies coordinates, and changes no timeline.
- **Default for new clips.** In Settings: `GET/PUT /api/settings/layout`, stored in `settings.json` in the Studio folder. Existing clips are unchanged.
- **Never involved.** Transcription, analysis and Gemini.
- **Known limit (RFM-014).** Project recalculation runs as one request, so a project with many Automatic clips can take minutes and is not shown as a job.

## Tests

- **Backend.** `tests/test_layout_batch.py`, 8 tests:
  - dry-run counts;
  - manual layouts kept and replaced;
  - captions, times, decision and export kept, and the export marked outdated;
  - Automatic never copied as coordinates;
  - clip and project scope;
  - per-clip recalculation and `refresh`;
  - default layout for new clips only;
  - deleting a project with an outdated mark.
- **Browser.** The `layout` suite, 5 checks, in `tests/browser/layout.mjs`:
  - the playhead badge;
  - recalculating with `refresh=true`;
  - the picture in front of the blurred background;
  - applying to all segments, with and without replace;
  - the project batch with counts and confirmation;
  - the Settings default.
- **Results.** Unit 710/710; TypeScript clean; browser 16 of 16 suites (209 checks); sandbox provider usage none, 0 YouTube seconds.

## Dev rollout and font comparison (December 11)

### Dev Studio restart onto `f8d62cd` (owner approved)

- **Before.**
  - Queue idle: 4 jobs, all completed.
  - Database snapshot through the SQLite backup API to `storage/dev/sprint26/backups/pre-f8d62cd-20261211-213226/`: integrity ok, every table count equal to the source.
  - A manifest records the Mannan clip (approved, revision 7), its edit and candidate hashes, and the SHA-256 of both export files.
- **Restart.** Web server stopped first, frontend rebuilt, then worker and API stopped and all three started from the working tree at `f8d62cd`.
- **After, in a real browser (read-only probe, nothing saved or recalculated).**
  - Dashboard and every frontend asset answered 200.
  - The Mannan project opens: approved, exported, not marked outdated.
  - The export is served (206, `video/mp4`, 26,033,458 bytes).
  - "Layout for all clips" is present and counts "1 of 1 clips will change (6 segments)" for Blurred background; "Recalculate automatic framing for 1 clip" is offered.
  - The editor opens with 6 segments, the badge "Segment 5 of 6 · Automatic · Blurred background", and "Recalculate segment 5" and "Recalculate all automatic segments".
- **Unchanged.** Clip decision, revision 7, edit, candidate and both export files are hash-identical to the manifest; no outdated mark; integrity ok.
- **Live Studio.** PIDs 7943 to 7945 on 8010/3011 untouched.

### Noto Sans Malayalam SemiBold against Malayalam Sangam MN Bold (CAP-022)

- **Font.** `NotoSansMalayalam-SemiBold.ttf` from the Noto project's GitHub repository (`notofonts/notofonts.github.io`), SIL OFL 1.1, SHA-256 `707a349aa9340fa87911b5af43713857c4390c50d1e84f4bd05c3ae5dc015f5e`. Kept in `storage/dev/fonts/` and installed for the user in `~/Library/Fonts`.
- **Default unchanged.** Malayalam Sangam MN Bold stays the default in export and preview. Two reference renders (system fallback and the named Sangam font) are hash-identical before and after the install, so installing the font changed no other output.
- **Method.** The same clip was exported twice in the reproduction copy, the second time with `CLIPR_MALAYALAM_CAPTION_FONT="Noto Sans Malayalam"` on that copy's worker only. Frames at the same times were compared; the preview was compared by loading Noto into the reproduction page for the probe, with no code change.

| | Malayalam Sangam MN Bold (default) | Noto Sans Malayalam SemiBold |
| --- | --- | --- |
| Dotted circles on repaired text | none | none |
| ൻ്റ spelling without the repair | dotted circle | drawn correctly |
| Orphan vowel sign without the repair | dotted circle | dotted circle, so the repair is still needed |
| Widest line of the clip (1080 px frame) | 738 px | 912 px, 24% wider |
| Caption safe area (795 px between the margins) | inside | passes both margins on that line |
| At 390 px wide | legible, thin | clearly easier to read |
| Preview matches export | yes | yes, with a size adjustment of 80.7% |

- **Reading.** Noto is the more readable face at phone size, but at the current size its lines are about a quarter wider, and the line-fitting measure is tuned for the narrower font. Adopting it needs either the measure recalibrated or a smaller size, then the two-line checks rerun. No default was changed; the choice is the owner's.
- **Evidence** in `storage/dev/mannan/font-compare/`:
  - `export-captions-sangam-over-noto.png`: three caption pairs from the two exports at full resolution;
  - `export-phone-390-sangam-noto.png`: exported frames at 390 px;
  - `preview-sangam-noto-vs-export-noto-s4.png`: preview in each font beside the Noto export;
  - `preview-phone-sangam-noto-s6.png`: the editor at a phone viewport;
  - `noto-raw.png`: Noto on the unrepaired text.

### Blurred background black after a paused seek (RFM-015)

- **Found** during the font comparison: the preview's blurred copy was black in 2 of 2 probe runs that seeked while paused. The picture was correct; only the blurred copy behind it was missing. The export is not affected.
- **Cause.** The blurred copy was drawn only when the playhead time changed, and the draw was skipped while the frame was still decoding.
- **Fix.** Both editors also draw when the frame arrives (`seeked`, `loadeddata`). Painted in 2 of 2 runs after; a browser check seeks while paused and reads the canvas.
- **Not on the dev Studio.** It runs `f8d62cd`, as approved. Picking this up needs another approved restart.

### Future improvements recorded at the owner's request

- **Batch framing progress feedback (RFM-014):** project-wide recalculation as a worker job with progress.
- **Malayalam word segmentation (CAP-021):** joined words from the recogniser.

## Font-aware caption fitting and the Noto default (CAP-023, December 11)

Owner decisions: restart the dev Studio onto `7bca151`; Noto Sans Malayalam SemiBold is the preferred Malayalam caption font, subject to fixing line fitting.

### Dev Studio restart onto `7bca151`

Same procedure as before:
- queue idle (4 completed jobs);
- snapshot `storage/dev/sprint26/backups/pre-7bca151-20261211-215321/` (integrity ok, table counts equal, manifest of the clip and export hashes);
- web stopped before the rebuild, then worker and API, then all three started;
- read-only browser check passed: assets, project, export, editor and controls;
- clip (approved, revision 7) and both exports hash-identical afterwards. The live Studio was not touched.

### What was built

- **Measured widths.** `engine/caption_metrics.json` holds the advance of every Malayalam consonant, every two-consonant conjunct, the ligating vowel signs, the other signs, chillus, vowels and the word space, for both Malayalam fonts, and the ASCII advances of Arial regular and bold. They are measured by drawing each item with libass (the export's renderer) between two marker bars: 1,627 clusters per font. `python -m engine.caption_metrics_build` rebuilds the table; `--check` compares whole lines with the renderer.
- **Accuracy.** 60 whole lines (Malayalam, English and mixed, both fonts, regular and bold templates) are within 0.6% of the drawn width, and never narrower than drawn.
- **One table for export and preview.** `engine/caption_metrics.py` and `apps/web/app/caption-lines.ts` compute the same widths from the same table. Tests compare widths, line breaks, screens and scaling between Python and TypeScript.
- **Fitting.** A caption style that names a Malayalam font (`malayalamFont`: `noto` or `sangam`) is fitted to the caption safe area, 795 px between the 115 and 170 px margins:
  - one line when it fits, else two lines at the best word boundary;
  - a caption too long for two lines becomes successive two-line screens with the existing timing rules;
  - breaks fall only on spaces of the saved text, never inside a word or a grapheme cluster;
  - the font size is reduced only for a screen holding a single word wider than the safe area, only for that screen, and never below 60%.
- **Existing clips.** A style without `malayalamFont` is laid out exactly as before, byte for byte. `engine/project.py` is unchanged, so saved Automatic layout plans stay valid.
- **Settings.** The Captions tab of both editors has a "Malayalam font" choice: Noto Sans Malayalam SemiBold or Malayalam Sangam MN Bold. In a story it applies to every segment of the clip. A font that is not installed cannot be chosen, and a clip that names a missing font is drawn and measured in the installed one. Choosing a font changes only the appearance: cues, times and text are kept.
- **Default.** New clips of Malayalam and mixed projects start with Noto when it is installed, otherwise with Sangam. English projects and existing clips are unchanged. Rebuilding captions keeps the clip's own setting.
- **Saved text.** Recognised words and manual corrections are never rewritten: the drawn-text repair and the fitting both work on a copy.
- **Preview line pitch.** The preview drew the upper line of every two-line caption about 15 px too high (at 1080×1920), in any language: its line height was 1.22 against the export's measured pitch. Fixed in the preview CSS; one-line captions stay where they were.

### Verification on the Mannan clip (reproduction copy, Noto chosen on the copy only)

Choosing Noto on the copied clip left all 23 cues identical. The clip was exported (job `cfc5a464…`, 1080×1920, 63.6 s) and the longest captions compared with the preview at the same moments.

| Caption (output time) | Lines | Export text extent (px) | Preview text extent (px) |
| --- | --- | --- | --- |
| മന്നാൻ ഒൻപത് കാണിമാ പിതാ / അദ്ദേഹത്തോടൊപ്പം ഉണ്ടേ (46.3 s) | 2 | 126–898 | 123–901 |
| നാല് മന്നാന ഒമ്പത് കാണി / പത്തൊൻപത്രി പത്തൊൻപത്രി (20.3 s) | 2 | 130–892 | 127–895 |
| വിവിധ ജില്ലകളിലേക്ക് / പ്രവേശിക്കുകയാണ് ചെയ്തത് (10.0 s) | 2 | 138–892 | 134–895 |
| ദേവിദേവന്മാർക്ക് നിങ്ങൾക്ക് (33.3 s) | 1 | 156–874 | 153–876 |
| സമൂഹമാണ്ത്തശ്മാണ്ടായിരുന്നില്ലോ (62.8 s), one joined word | 1, size 51 instead of 60 | 125–899 | 122–901 |

- **Safe area.** Every exported line is inside 115–910 px. Before the fitting, the joined word ran 56–968 px in Noto.
- **Preview against export.** Same text, same line breaks, same reduced size for the joined word. Horizontal extents agree within 3 px on each side (outline thickness); vertical positions within 1–2 px.
- **Phone width.** At a 390×844 viewport the preview agrees with the export within 3 px at 1080 scale, under one device pixel. The exported frames scaled to 390 px are legible.
- **Mixed English and Malayalam.** Rendered through the export's caption path in both fonts: Latin in Arial, Malayalam in the chosen font, every line inside the margins, long captions as successive two-line screens.
- **Evidence** in `storage/dev/mannan/fit-compare/`:
  - `preview-left-export-right-1080.png`: five captions, preview beside export;
  - `phone-390-preview-export-pairs.png`: preview and export at 390 px;
  - `mixed-script-noto.png` and `mixed-script-sangam.png`: mixed captions with the margins marked;
  - `export-*.png`: the exported frames.

### Tests and safety check

- Unit 727/727 on `main` (17 new in `tests/test_caption_metrics.py`); TypeScript clean; browser 17 of 17 suites, 213 checks, with the new `captionfit` suite; sandbox provider usage none.
- The owner's Mannan clip (dev store, read-only) gives byte-identical caption output with the engine at `7bca151` and with this change, so an export of it from either Studio is unaffected.

### Limits

- The table covers Arial for Latin text. A clip with another caption font is measured as Arial.
- Clusters of three or more consonants are built from the measured pairs (within 0.6% on the lines checked).
- The fonts are found by file name in the system font folders. Noto Sans Malayalam is not in the repository.
- **Exports use the engine code in this repository folder (INF-020).** Both Studios launch `python -m engine` from here, so engine changes on `main` apply to their next export without a restart. For this change that is safe: clips without the new setting render exactly as before. The work itself was done in a separate worktree so no unfinished code could reach an export.
- The font setting and the preview changes appear in the dev Studio only after an approved restart onto the commit.

## Not done or not verified

- Not on the live Studio. The dev Studio runs `f8d62cd` without the RFM-015 fix.
- Joined Malayalam words from the recogniser are not repaired (CAP-021).
- The dev Studio runs `7bca151`: it does not show the Malayalam font setting or the new fitting yet.
- The export used for frame checks was made before two small follow-ups:
  - keeping a caption style's own Malayalam font: inactive for this clip's Arial style;
  - the preview weight fix: preview only.

  Neither changes this clip's export.
