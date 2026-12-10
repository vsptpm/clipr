# Sprint 15 · Final backend fixes and live validation

December 10, 2026. Tasks: CAP-016, RFM-008, PRV-012, EDT-019, EVD-029, UIX-016 to UIX-024 (M0/M1). [Roadmap](ROADMAP.md) · [Release-critical plan](RELEASE_CRITICAL_PLAN.md) · [Sprint 14](SPRINT_14.md)

## Summary

- **Captions (CAP-016): live verified.** Saved clips can rebuild their captions from the cached transcript without a new analysis. On both Paalukachal samples the long recognised cues became two-line screens: 5 cues became 18 screens, and 6 became 15. Every screen is marked *estimated* timing, and the clip card says so.
- **Framing (RFM-008): live verified on the two samples.** Constructed stories now get the group framing plan. When no crop is safe, automatic layout shows the whole picture over a blurred surround instead of black bars. Face containment was 100% on every cut (7 blurred whole picture, 1 split).
- **Restart:** the one approved idle restart was used. Studio now runs `e642d28` with all 8 tables unchanged, and its highlight request limit is 3.
- **Visual moment (EVD-029): live verified** through the API. It was created, edited, approved and exported. It is a manual moment, not autonomous discovery.
- **Gemini (PRV-012): the capability check failed.** It was 1 request, answered with a provider 503 (server unavailable), using 0 input and 0 output tokens. Under the brief there was no retry, and the 3 NASA highlight requests were not sent. **The hybrid live comparison (Phase 4) was not run.**
- **UI backlog:** written in [UI_RELEASE_BACKLOG.md](UI_RELEASE_BACKLOG.md) as UIX-016 to UIX-024. Nothing was built.
- **Verification:** 443/443 backend tests; TypeScript clean; browser 159/159 in 12 suites, including the isolated production build.

## Phase 1 · Captions (CAP-016)

**Cause:** saved captions count as the user's and are rendered exactly. Sherpa rows, which can be 12 s and unpunctuated, were stored unshaped and burned in as a 7-line block.

**Fixes:**
- **New recogniser cues:** these were already cut into two-line screens when stored (sprint 14). The helper `caption_screens_for` now lives in `studio/store.py` and marks every screen with its timing: `estimated` when times are shared out by phrase length, `recognised` when word times exist.
- **Saved clips:** the new endpoint `POST /api/clips/{id}/captions` regenerates the captioned segments from the cached transcript. It sends no analysis request and no provider request. Segments with captions off (silent visual moments) are left untouched. Times stay inside each segment's source interval.
- **Manual edits:** if the captions differ from the last generated baseline, the endpoint refuses with 409 unless `replaceEdited` is set. The editor asks the owner before sending that flag. Rebuilt captions become the new baseline.
- **Editor:** a *Rebuild captions* button, plus a hint on the clip card when timing is estimated rather than aligned to words.

**Tests:** `tests/test_caption_regeneration.py` (2 tests): a long cue becomes estimated two-line screens within the segment, a silent segment is untouched, and edited captions are kept unless the owner asks.

**Live results (Paalukachal):**

| Clip | Before | After | Export | Loudness | Audio/video |
| --- | --- | --- | --- | --- | --- |
| `141de907` | 5 cues, up to 7 lines | 18 screens, estimated | 1080 × 1920, 50.0 s | −16.0 LUFS, −3.0 dBTP | equal, offset 0 |
| `e3378f07` | 6 cues | 15 screens, estimated | 1080 × 1920, 56.5 s | −16.2 LUFS, −2.8 dBTP | equal, offset 0 |

- **Frames** (`storage/validation/sprint15/activation/sheet.jpg`): two lines of Malayalam under the picture, in the blurred area. No caption over a face. Malayalam conjuncts render correctly.
- **Recogniser errors remain:** caption text accuracy is CAP-012 and is unmeasured without the owner's references.

**Exports (outside Git):**
- `storage/studio/jobs/a149ae9934bb49ee88615e93e58c2612/run-95f762ae9d374f1cb793969103bc2f19/clip-01.mp4`
- `storage/studio/jobs/08f1ef7adec74fcaa651dede9c157315/run-94c7d03ebeb2405cbad373613e028d36/clip-01.mp4`

## Phase 2 · Framing (RFM-008)

**Diagnosis:** `frame_clip` skipped group framing for stories (`and not story`). Every story cut then fell to single-face tracking, which failed ("Insufficient single-face coverage"), and to the full picture with black bars.

The YuNet measurement on the two samples (`tests/framing_eval.py`; `storage/validation/sprint15/framing/`) showed:
- Faces appear in 90–100% of samples, 1.5–2.6 per sample.
- Every cut's group is wider than a portrait crop.
- A centre crop would keep every face in only 0–27% of samples, so cropping would cut people out.

**Fixes:**
- Story cuts get the same group plan as single clips.
- With no safe crop, automatic layout uses `fit` (the whole picture over a blurred surround). *Full frame* with bars stays as an explicit choice.
- Shots shorter than 2.5 s keep the whole picture (`MIN_CROP_SECONDS`), so brief crops do not flicker or cut off a person.
- The editor gains a horizontal position slider for manual centre crop.
- Automatic framing stays opt-in per segment.

**Tests:**
- `test_automatic_layout_without_a_safe_crop_uses_the_blurred_whole_picture`
- `test_a_shot_too_short_for_a_stable_crop_keeps_the_whole_picture`

**Live results** (from each render's `groupFraming` report):

| Clip | Cut layouts | Faces contained |
| --- | --- | --- |
| `141de907` | fit, fit, fit, fit | 44/44, 18/18, 80/80, 36/36 |
| `e3378f07` | fit, fit, fit, split | 82/82, 68/68, 13/13 |

**Limitations** (recorded under RFM-008):
- In the whole-picture layout people are small: the picture fills about a third of the frame height, and the median face height is about 0.08 of the frame.
- In the split layout the captions sit near the lower person's chin.
- The render warning "Insufficient single-face coverage" still appears. It now explains why no tracking crop was used; the cut is not letterboxed.

## Phase 3 · Live rollout

The restart was approved once in the brief.

1. **Queue idle:** jobs 11 completed, 2 cancelled, none queued or running.
2. **Graceful stop:** SIGTERM to the launcher (PID 9184). API, worker and web stopped; ports 8010 and 3011 were free.
3. **Snapshot after shutdown:** `storage/validation/sprint15/activation/studio-before.sqlite3`, integrity ok, queue idle.
4. **Start:** `CLIPR_STUDIO_HIGHLIGHT_REQUESTS=3 ./start.sh --no-open` on `e642d28`. The web interface was rebuilt, and all three processes carry the limit.
5. **Data preserved:** `studio.backup compare` reported *same*, 8 tables. 4 projects and 15 clips.

**Then verified live:**
- Caption rebuild and export on both samples (Phase 1).
- Source playback: `GET /api/projects/{Paalukachal}/source` with a Range header returned 206 and `video/mp4`.
- **Visual moment:**
  - Created through `POST /visual-clips` on Paalukachal as "[Sprint 15 check] Visual moment" (300–318 s, clip `7812a008`), with captions off and origin `manual-visual`.
  - Edited to 300–316 s with automatic layout, then approved and exported: `storage/studio/jobs/cb97da06ea9743abbfc7b76de31fa57f/run-*/clip-01.mp4`.
  - The export is 1080 × 1920, 16.0 s, −16.1 LUFS, audio and video equal, 0 captions, blurred whole picture.
  - The clip remains in the owner's project, clearly titled, for the owner to delete.
  - Manual marking in the browser is covered by the `visual` suite (3/3), not by a live click-through.

## Phase 4 · Gemini (PRV-012)

Approved: 1 capability check, then 3 NASA highlight requests only if it passed. At most 29,500 reserved input tokens, 2,000 output tokens, 0 YouTube seconds, no retries.

**Ledger before:** 16 calls, 40,349 input and 803 output tokens; Studio usage `calls: []`.

**First two attempts: no request sent.** The probe builds synthetic media fixtures before it reserves or sends anything:
- The first attempt failed because FFmpeg was not on PATH.
- The second failed because no FFmpeg build on this Mac has the `flite` speech filter.

In both cases the ledger was unchanged at 16 calls. The `json` probe sends text only, so `engine/discovery.py` now skips the media fixtures for the `text` and `json` features (test `tests/test_discovery_probe.py`). This, and not only the missing approval, is why sprint 14 found no capability check on this Mac.

**Capability check:** one request at 15:11 IST to `models/gemini-3.1-flash-lite`.
- Result: `ServerError` 503, no answer, 2,000 tokens reserved, no tokens reported used.
- The router recorded `json` failed and a 60 s model cooldown.
- No retry was made.

**Highlight requests: not sent.** The brief stops the provider experiment when the check fails.

**Ledger after:** 17 calls, 40,349 input and 803 output tokens (unchanged), 662,404 reserved; Studio usage shows 1 failed request with no tokens. 0 YouTube seconds.

**Not done, because of the failed check:**
- The live comparison of Gemini nominations with locally built clips.
- Processing time and consumption of the live hybrid route.

The offline hybrid from saved Gemini nominations (sprint 14) remains the only hybrid evidence: 60 s 1 recommended / 7 review / 5 refused; 90 s 2 / 10 / 0. The 60 s and 90 s policies are unchanged, and *Build complete clips locally* is still off by default.

**Next approval needed:** one capability check, then the 3 NASA requests, at the same budget. This is a provider-availability failure, not a capability or permission failure.

## Phase 5 · Actual output

- **Malayalam samples:** re-exported live with two-line captions and blurred whole-picture framing. Source intervals, audio sync, loudness and MP4 playback were checked (tables above). Both are stories built from the rules route; they are not autonomous discoveries rated by anyone.
- **Silent visual moment:** created, edited and exported live (Phase 3). It is a manual nomination.
- **Ratings:** none. No developer reading here counts as a rating.

## Phase 6 · UI backlog

[UI_RELEASE_BACKLOG.md](UI_RELEASE_BACKLOG.md) lists UIX-016 to UIX-024 (P1, M0, pending): source playback, progress bars, buttons, project cards, clip preview cards, Needs review presentation, editor organisation, loading and error states, and responsive layouts. Each has what was seen and what counts as done. No frontend redesign started.

## Remaining release blockers

1. **PRV-012:** one more capability check, then the NASA 418 Gemini run with local clip building (needs approval).
2. **EDT-018 / EVL-016:** owner ratings on the two blind pages.
3. **CAP-012:** owner Malayalam references; recogniser text accuracy is unmeasured.
4. **RFM-008 follow-ups:** small subjects in the whole-picture layout; caption placement in split layout.
5. **UI polish sprint:** UIX-016 to UIX-024, including live UIX-015 playback in the UI.
6. **Post-MVP:** automatic visual discovery (EVD-029 stays manual for the release).

## Commits

- `a4f8a81` Framing (RFM-008)
- `867ca27` Caption regeneration (CAP-016)
- `e642d28` UI backlog and roadmap
- Probe fix (PRV-012) and these documents in the two commits that follow.
