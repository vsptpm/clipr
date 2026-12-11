# Second Cut Studio production fixes: Mannan Tribe clip (December 11, 2026)

Owner-reported blockers on the Mannan Tribe documentary clip:
- automatic reframing;
- Malayalam captions;
- batch layout controls, added later.

Roadmap: RFM-011, RFM-012, RFM-013 and CAP-020, with the new limits CAP-021, CAP-022 and RFM-014.

**State: implemented and verified in a reproduction copy against the exported MP4. Not live.** The live Studio (8010/3011, `dc15cbc`) and the owner's dev Studio (3020/8020) were not restarted or modified, so neither shows these fixes yet. Each needs an owner-approved restart onto the commit.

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
- **Noto Sans Malayalam SemiBold.** Evaluated but **not installed**; installing it needs owner approval (CAP-022). The CSS and the environment variable already accept it.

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

## Not done or not verified

- Not live. The owner's dev Studio and the live Studio need an owner-approved restart onto the commit.
- Joined Malayalam words from the recogniser are not repaired (CAP-021).
- Noto Sans Malayalam is not installed (CAP-022).
- The export used for frame checks was made before two small follow-ups:
  - keeping a caption style's own Malayalam font: inactive for this clip's Arial style;
  - the preview weight fix: preview only.

  Neither changes this clip's export.
