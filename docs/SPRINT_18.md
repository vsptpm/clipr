# Sprint 18 · Final activation and acceptance testing

December 10, 2026. Tasks: UIX-022, UIX-025 to UIX-030 (M0/M1). [Owner acceptance guide](OWNER_ACCEPTANCE_GUIDE.md) · [Sprint 17](SPRINT_17.md) · [UI backlog](UI_RELEASE_BACKLOG.md) · [Roadmap](ROADMAP.md)

## Summary

- **Live activation:** the one approved idle restart is done. The live Studio (http://127.0.0.1:3011) now runs `262a032`, which carries everything from sprints 17 and 18. All 8 tables were unchanged across the restart, and the owner's source and export files have the same hashes.
- **Live acceptance:** the browser workflow ran against the live Studio in its own labelled project, with these results:
  - real download percentages (5 %, 17.2 %, 49.5 % with MB/s and time left);
  - real export percentages (7 %, 23.7 %);
  - cancel and retry for both;
  - consolidated moment marking;
  - analysis;
  - caption rebuilding in the editor;
  - the split-screen preview;
  - the Automatic layout plan;
  - a 1080 × 1920 export.

  No page errors.
- **Usability fixes:**
  - UIX-029: the editor previews the layout Automatic will export, and says when it has not been calculated.
  - UIX-030: sizes use decimal MB.
  - UIX-022: the editor tabs were reviewed and kept as they are. It stays in progress, because two parts of its criterion are not met.
- **Provider use:** no Gemini request, no new model, no benchmarking and no Instabox.
- **Stopped for owner acceptance testing.** No further restart without approval.

## Phase 1 · Live activation

| Step | Result |
| --- | --- |
| Queue idle | `studio.backup check`: idle, nothing running |
| Graceful stop | SIGTERM to the launcher (PID 26399). API, worker and web stopped in 2 s. |
| Backup after shutdown | `storage/validation/sprint18/activation/studio-before.sqlite3`: integrity ok, 4 projects, 16 clips (revision sum 31), 16 jobs. Hashes of the 5 owner asset files in `assets-before.sha256`. |
| Start | `CLIPR_STUDIO_HIGHLIGHT_REQUESTS=3 ./start.sh --no-open` on `262a032`. The web interface was rebuilt. |
| Verify | `studio.backup compare`: same, 8 tables. API status 200, web 200, worker active (PID 35639) with request limit 3. |

**Data after acceptance:**
- Integrity ok.
- The 5 owner asset files match their hashes.
- 5 projects: the 4 owner projects and the new acceptance project.
- 26 clips: the 16 owner clips and 10 in the acceptance project.
- 14 of the 16 owner clips are byte-identical to the backup. The other two are in Paalukachal: "[Sprint 15 check] Visual moment" `7812a008` and clip `10525240`. They moved from approved to rejected through two `PATCH` requests from a browser session after the restart and before the acceptance run started. In the API log they come after that session browsed the Singapore project and Paalukachal and played clips, and before the acceptance project's `POST /api/projects`. The acceptance script works only inside its own project and never opens Paalukachal. The changes were left as they are and reported to the owner. A rejection can be undone on the card.

## Phase 2 · Usability fixes

**UIX-029 Automatic layout preview (completed, live verified):**
- `engine.project.automatic_framing` is now the single decision that `frame_clip` uses: face tracking, then a two-subject split, then group framing, then the fallback.
- `POST /api/projects/{key}/layout-plan` runs it read-only:
  - for the Automatic segments of a story, or for a highlight;
  - results are cached by file, modification time and cut;
  - it returns the framing in source time with a plain note.
- Both editors show "Automatic layout not calculated · whole picture shown" until **Preview automatic layout** is clicked. The preview then draws what the export will do: crop keyframes, a split, or the whole picture with the reason.
- **Owner's split sample** (sandbox copy): planned fit, fit, fit, then split (left 0.31, right 0.62) in 2.8 s, which matches the render.
- **Live:** on the acceptance clip the plan read "Blurred background: no crop keeps everyone in frame".
- Screenshots:
  - `storage/validation/sprint18/screens/auto-plan-split.png`
  - `storage/validation/sprint18/live/21-editor-layout.png`

**UIX-030 size units (completed, live verified):**
- `size()` and `megabytes` divide by 10^6 and 10^9.
- The live source reads 84.3 MB, which is what Finder shows.
- Remaining difference: the download total comes from YouTube's format sizes (83.9 MB) and is slightly below the merged file.

**UIX-022 editor organisation (reviewed, still in progress):**
- Both editors have four tabs in the same order: Video, Layout, Captions and Audio.
- Sprint 17 moved Rebuild captions into Captions, and this sprint added the Automatic plan to Layout.
- No control sits in an unrelated tab, so regrouping would add risk for no clear gain. The tabs were kept.
- Two parts of the criterion are not met:
  - the tabs are not renamed Cut, Picture and Sound;
  - the Captions tab says timing is estimated only in the Rebuild captions help, not for captions already saved with estimated timing.
- Both are small, but were not done without the owner's view on names.
- The owner can name any control to move during acceptance.

## Phase 3 · Live acceptance workflow

Command:

```
CLIPR_LIVE_ACCEPTANCE=1 CLIPR_WORKFLOW_LABEL="[Sprint 18 acceptance check]" node tests/ui_workflow.mjs http://127.0.0.1:3011 storage/validation/sprint18/live <the owner's Paalukachal URL> 958 ml
```

The live mode refuses to run without `CLIPR_LIVE_ACCEPTANCE=1` and works only in a new, labelled project. Screenshots and the log are in `storage/validation/sprint18/live/`.

| Step | Live result |
| --- | --- |
| Project | "[Sprint 18 acceptance check] 2026-12-10T11:36" created |
| Download | Measured from 10 s: "0 %", "5 % 4.2 MB of 83.9 MB · 2.1 MB/s · about 39 s left (estimate)". Cancelled at 16 s ("Download stopped. Retry starts a fresh transfer."), then retried: "17.2 % … 7.1 MB/s", "49.5 % 41.5 MB of 83.9 MB … about 6 s left". Done in about 25 s. |
| Source player | 15:57, 854 × 480, 84.3 MB, "Downloaded from YouTube"; playback and a seek near the end |
| Moment marking | One form: visual moment, then a clip with captions (300–330 s) |
| Analysis | Offline local highlights: 10 cards, 8 in Needs review, no AI score shown, 8 cached transcript parts reused |
| Caption rebuilding | Rebuild captions in the editor: "Story · 4 segments" |
| Split preview | Two-panel canvas shown |
| Automatic plan | "Not calculated" badge, then the plan: blurred background, with the reason |
| Export | "7 % 0:03 of 0:56 rendered" then cancelled; re-exported: "23.7 % 0:13 of 0:56 rendered · about 9 s left (estimate)". Result: 1080 × 1920, 56.1 s. |
| Page errors | none |

The same script passed twice beforehand in the sandbox Studio on copies of the owner's data (`storage/validation/sprint18/dryrun`, `dryrun2`). The first run produced no clip with saved captions, so the analysis wait was fixed before the second.

## Verification

- **Backend:** 460/460 tests (`python -m unittest discover -s tests`), including the layout-plan test in `tests/test_ui_backend.py`.
- **TypeScript:** `npx tsc --noEmit` clean.
- **Browser regression:** 172/172 checks in 13 suites in one run on the final tree, with the isolated production build (polish 5/5, including the UIX-029 and UIX-030 checks). Sandbox provider usage: none, 0 YouTube seconds. Log: `storage/validation/sprint18/browser-regression.log`.
- **Live acceptance:** above.
- **Provider usage:** none before or after. No Gemini request was possible from the workflow: analysis was offline and the consent step was not taken.

## Not done, by the brief

- No Gemini request, new model, benchmark or Instabox.
- No further restart.
- No redesign.

## Owner decisions still open

See the [acceptance guide](OWNER_ACCEPTANCE_GUIDE.md#release-critical-decisions-for-the-owner):
- PRV-012 Gemini check when the provider recovers, or accept local-only;
- the hybrid default;
- EDT-018 blind ratings;
- CAP-012 Malayalam references;
- any tab changes;
- approval for any further restart.
