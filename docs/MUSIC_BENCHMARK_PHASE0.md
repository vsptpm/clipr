# Adaptive Visual and Music Intelligence: Phase 0 results

December 18, 2026. Benchmark and reference validation for the initiative audited in [ADAPTIVE_VISUAL_MUSIC_AUDIT.md](ADAPTIVE_VISUAL_MUSIC_AUDIT.md). Evaluation only: no production code was changed, the live Studio was not restarted, and no provider was called. Roadmap tasks: EVL-027, EVD-037, RFM-018, RFM-021, RFM-022, UIX-062, PLT-011, PLT-013, TST-014.

## Summary

- **The benchmark exists and runs from the repository.** A manifest with hashes, a reference set read from frames by hand, a scoring script and two isolated prototype scripts. Media stays outside Git.
- **Clipr's Automatic layout cannot frame this film today.** It shows the whole 4:3 picture over a blur for the entire clip, so the picture fills 42% of the screen height. The two reference exports fill 100% and 85%.
- **A plain Manual crop at the centre already keeps the lead in frame on 99.3% of frames,** against 99.7% for the original reference export. On this centre-framed film the experiment's per-shot positioning adds little; its real gains are lyric preservation and the choice of range.
- **A changing crop width works in FFmpeg alone.** Scaling per frame reproduces the Python-rendered reference (37 dB, no frame under 30 dB) in 13 s with Clipr's software encoder and 6 s with the hardware encoder. Python frame-by-frame rendering is not needed.
- **The shot index misses 4 of 20 verified cuts,** and the cause is measured: the dance footage between cuts scores up to 0.25, the weakest real cut 0.257, and the index needs 0.30 or a spike three times its neighbours.
- **Three corrections to the experiment's own account** came out of the hand checks. They are listed in the next section.
- **The Manual crop preview defect is confirmed** by running the interface.
- **Nothing has been confirmed by listening.** Tempo is measured two ways; bar lines, the choice of range and the loop are not verified by ear.

## Corrections to earlier statements

| Earlier statement | What the hand check shows |
| --- | --- |
| The range starts on a cut at frame 1398 | Frame 1398 is a single flash frame inside a shot that runs from 1348. Frames 1397 and 1399 are the same continuous shot. It is still a usable start, on the bar line. |
| 21 cuts in the range; Clipr finds 17 | 20 cuts; Clipr finds 16. The 21st was the flash frame. |
| The film's cuts sit on the beat | Only loosely. 9 of 20 are within 35 ms of a half beat and the rest are up to 82 ms away. The two ends of the range are within 25 ms of a bar line. |
| The 16-bar range is the chorus | The loud section runs 22 bars, from 46.63 s to 83.6 s, at a level within 1.4 dB throughout. Loudness does not mark 73.5 s as an end. That end was chosen because the lyric text stops and a cut falls there. Other 16-bar ranges are equally valid by measurement. |
| Lyric words start on cuts | KOODANDE? begins 4 and 5 frames before the cuts at 1826 and 2030. The reference framing still shows it whole. |

## 1. Reference baselines

| Baseline | File id | What it is |
| --- | --- | --- |
| Original | `reference-original` | Fixed full-screen window per shot |
| Refined | `reference-refined` | Window widens for burned-in lyrics, eased or on cuts |

Both are in [music-fixtures.json](../examples/music-fixtures.json) with their SHA-256, and each is scored separately below. They are baselines to compare with, not targets to copy: the refined export's framing events were written by hand.

The holdout, Eastern part 2, is in the manifest as "not received". The script refuses to open it. It must not be viewed, analysed or used for tuning before the acceptance run.

## 2. Shot boundaries, verified by hand

**Method.** Every frame from 1396 to 2205 was viewed as a 96 px tile with its frame number, and the first frame of each new shot read off. Three places that looked abrupt were enlarged to 320 px. Done by the assistant, by eye. Outside the range the film was not verified frame by frame.

**Result.** 20 cuts, all exact to the frame, the same 20 the experiment listed after its snapping step. No cut was missed. Three things that are not cuts: the flash frame at 1398, and two fast zooms (around 1903 to 1907 and 2080 to 2086).

**Why Clipr misses four** (`tests/music_benchmark.py shots`, default settings):

| Cut frame | Time | Score | Strongest frame within 0.5 s | Ratio | Found |
| ---: | ---: | ---: | ---: | ---: | --- |
| 1450 | 48.33 s | 0.257 | 0.150 | 1.7 | no |
| 1497 | 49.90 s | 0.280 | 0.185 | 1.5 | no |
| 1789 | 59.63 s | 0.295 | 0.250 | 1.2 | no |
| 1996 | 66.53 s | 0.279 | 0.225 | 1.2 | no |
| the other 16 | | 0.323 to 0.661 | | 0.9 to 3.6 | yes |

- The index accepts a cut when its score is at least 0.30, or at least 0.10 and three times the strongest frame within half a second.
- The four cuts score 0.257 to 0.295, just under 0.30.
- They cannot pass the second rule either: dance movement and light flashes between cuts score up to 0.25 (95th percentile 0.163, median 0.012), so no cut here is three times its neighbours. Only 2 of the 20 cuts reach a ratio of 3.
- **Lowering the threshold is not a fix.** The gap between the weakest cut (0.257) and the strongest non-cut frame (0.250) is 0.007 on this film.
- A more promising test, not tried: a cut changes the picture and it stays changed, while a flash or a fast move returns. Comparing the frames two before and two after a candidate separates those cases. This is EVD-037.

## 3. References recorded independently of the experiment

All in [music-eastern-reference.json](../examples/music-eastern-reference.json), each with its method and who verified it.

| Reference | How it was obtained | State |
| --- | --- | --- |
| Tempo 142.9 bpm | Autocorrelation of onset envelopes in three separate frequency bands: each peaks at a 1.680 s bar and a 0.42 s or 0.21 s beat. Shares no code with the experiment's method. | Two methods agree. **Not confirmed by ear.** |
| Bar lines on beats 111 + 4k | Bass energy rises 6.7 dB at beat 111; spectral change is largest on that beat position; the mid band repeats every 4 bars from there. | Medium confidence. **Not confirmed by ear.** |
| Loud section 46.63 s to 83.6 s, 4-bar phrases | Level per bar; the lyric word returning every 16 beats. | Measured. **Not confirmed by ear.** |
| Acceptable ranges | A rule, not one answer: inside the loud section, starting on a phrase, a whole number of phrases, 20 to 30 s. | Two examples recorded. |
| Lyric timing | Every frame of each phrase viewed at 240 px. | By eye, to 2 frames. |
| Lyric extents | Read from 720 px frames. | By eye, to 0.02 of the width. |
| Lead per shot | Named and marked by eye on three gridded frames per shot. | By eye, to 0.04 of the width. |
| Lead face box per frame | The face detection nearest each hand mark. 758 of 807 frames have one. | Identity by hand, box measured. |
| Loop | Not a reference. The bar-similarity figures are recorded as a similarity measure only. | **Listening pending.** |

**A first independent tempo attempt was wrong and is recorded as such.** A histogram of kick-drum intervals suggested 133.3 bpm. It fitted badly (about half the onsets off the grid), and the autocorrelation rejects it: −0.08 at its bar length against 0.59 at 1.680 s. The lesson for the design is that tempo needs more than one estimator and a goodness-of-fit figure.

## 4 and 5. Clipr's native framing against the reference exports

Run with unchanged engine code through `project.automatic_framing` and `media.render`, exactly as an export does, on the same 807 frames. M4 MacBook Air, 16 GB, FFmpeg 9.1. Time and memory are for one export of the 26.9 s range from the 2880×2160 source.

| Framing | Lead wholly in frame | Lyric words complete | Full-screen frames | Mean picture height | Face width on screen | Layout jumps inside shots | Plan + render | Peak memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Reference, original | 99.7% | 0% | 100% | 100% | 17.5% | 0 | 4.1 s (hardware) | 377 MB |
| Reference, refined | 99.9% | 100% | 55% | 85% | 15.3% | 0 (5 eased moves) | 12.1 s (hardware, Python) | 507 MB |
| Clipr Automatic | 100% | 100% | 0% | 42% | 7.4% | 0 | 6.5 + 13.6 s | 336 MB |
| Clipr Follow one face | 97.1% | 44% | 26% | 57% | 9.3% | 5 | 3.3 + 15.1 s | 362 MB |
| Clipr Manual crop, centre | 99.3% | 0% | 100% | 100% | 17.5% | 0 | 15.4 s | 351 MB |
| Clipr Blurred background | 100% | 100% | 0% | 42% | 7.4% | 0 | 14.7 s | 338 MB |

How to read the columns:

- **Lead wholly in frame:** share of the 758 frames with a lead face box where the whole box is inside the window.
- **Lyric words complete:** share of the 195 frames on which a word is settled where its full extent is inside the window.
- **Mean picture height:** how much of the 1920 px height the picture fills, averaged over frames.
- **Face width on screen:** the lead's face width as a share of the output width. A measure of how large the subject is.
- **Layout jumps inside shots:** frames, not on a cut, where the window width or centre moves by more than 2% of the picture width in one frame.

What it shows:

- **Automatic resolves to the blurred whole picture for the whole clip.** Its note is "Insufficient single-face coverage", and per shot the group planner reports "group wider than a portrait crop". Nothing is cut off, but the subject is 42% of the size the references show. This is RFM-021.
- **Follow one face switches between crop and whole picture five times inside shots.** It follows a face for 26% of the clip and shows the whole picture in four ranges whose edges fall between its 4-per-second samples, not on cuts. This is RFM-022.
- **Manual crop at the centre is within 0.4 points of the original reference** on lead visibility, with no analysis at all. It cannot preserve any lyric word.
- **No existing layout gives both a full-screen subject and whole lyric words.** That is the gap the adaptive window fills.
- **Speed:** Clipr's exports take 14 to 15 s with `libx264 -preset veryfast` on two threads. The hardware encoder does the same graphs in 4 to 6 s.

**A finding about the audit's own criteria.** The refined reference fails the proposed limit of "no single-frame width change above 2%": its eased moves step up to 5.2% of the width per frame, because a 10-frame ease across a large width change is that fast. The criterion is revised in section 9.

## 6. Dynamic crop width: prototypes

`tests/crop_width_prototypes.py`, each rendering the same 807 frames from the refined reference's per-frame geometry, compared with the refined export on a region that is picture in every state.

| Approach | Software encoder | Hardware encoder | Peak memory | PSNR against the reference | Worst frame | Result |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Scale per frame, then overlay on the blurred fill | 13.2 s | 6.2 s | 586 MB | 37.3 dB | 30.6 dB | **Works. Recommended.** |
| Zoom-and-pan filter on a transparent canvas | 14.8 s | 8.4 s | 553 MB | 34.3 dB | 29.4 dB | Works, softer and slower |
| One fixed chain per framing state, joined | 14.6 s | 5.9 s | 1,049 MB | n/a (different framing) | | Works, but no eased moves |
| Crop width changed by runtime commands | | | | | | **No effect** in FFmpeg 9.1 |
| Python frame by frame (the experiment) | not run | 12.1 s | 507 MB | the reference | | Not needed |

- **Scale per frame** uses only `scale` with per-frame evaluation, `overlay` and the blurred fill Clipr already draws. It costs the same as Clipr's existing layouts (13 s against 14 to 15 s).
- **One real defect was found and fixed in the prototype.** Driven by the frame counter `n`, `scale` and `overlay` applied every framing change one frame early: 35 of the first 240 frames were under 30 dB. Driven by the timestamp, none is. A production version must use timestamps and must be checked against a reference frame by frame, because this would not be visible in a contact sheet.
- **Small position error in wide states:** even-size rounding of the scaled picture gives up to about 1 px at the edges. It accounts for the 19 frames between 30 and 33 dB.
- **The joined-segments approach is what Clipr's story renderer already does.** With every change moved to a cut it still shows every lyric word whole, but full-screen frames fall from 55% to 47%, because a shot must stay wide for its whole length if a word appears anywhere in it. It also uses twice the memory. It is a workable fallback, not the first choice.
- **Not tested:** any of this on Windows. All three working approaches use standard FFmpeg filters with no platform-specific part, but that is a reading, not a result.
- The expressions were generated as one value per frame during eased moves (about 1,800 characters each). A production version would emit the easing curve itself.

## 7. Windows dependency compatibility

Read from the repository and the package index. **Nothing here was run on Windows.**

- **OpenCV is never installed by any documented Windows step.** `numpy`, `opencv-python-headless` and `onnxruntime` are pinned only in `requirements-macos.lock.txt`. The documented install is `requirements-app.txt`, which brings in none of them. The optional speech requirements bring in `numpy` and `onnxruntime` unpinned, through their own dependencies.
- **Wheels exist for Windows x64** for all three pinned versions (numpy 2.5.5 for Python 3.12 to 3.15; onnxruntime 1.32.0 for 3.11 to 3.14; opencv-python-headless 4.13.0.92 as an `abi3` wheel). There is no Windows ARM wheel for that OpenCV version. Whether the Windows OpenCV wheel includes the face detector class was not determined.
- **The launcher's Python floor is understated.** It accepts 3.10; `google-genai` 3.7.0 needs 3.11 and numpy 2.5.5 needs 3.12. The Windows computer was recorded on 3.14.3. This is PLT-013.
- **Missing packages degrade quietly in framing and loudly elsewhere.** Framing falls back to the blurred whole picture with a note. `audio_events` and `local_discovery` import numpy unguarded and would raise a raw error.
- **The face model has no Windows instructions.** RFM-017 already records that it was not set up on the Windows computer.
- **FFmpeg is found on PATH only,** with checks for libx264 and the caption filter. There is no hardware encoder detection. Windows builds can carry `h264_nvenc`, `h264_qsv`, `h264_amf` or `h264_mf`; a listed encoder can still fail without the hardware, so detection needs a one-frame test encode.
- **No code feeds raw video into FFmpeg's input pipe today.** Every existing pipe is FFmpeg to Python. That is a further reason not to adopt the experiment's Python renderer.
- **To do on the Windows computer before any claim:** install the three packages on its Python; load the face model through OpenCV; one Automatic export; the new tests; one prototype render.

## 8. Manual crop preview: confirmed

Reproduced in the isolated browser sandbox with `tests/browser/manualcrop.mjs` (not part of the registered suites; it exits 1 while the defect exists).

| Manual crop slider | Highlight editor preview | Story editor preview | Export |
| ---: | --- | --- | --- |
| 0.5 | centred | centred | centred |
| 0.1 | **stays centred** | far left | 0.154 of the source at the middle (expected 0.158) |
| 0.9 | **stays centred** | far right | 0.838 (expected 0.842) |

- The value is saved correctly and the export honours it. Only the highlight editor's quick preview is wrong.
- Cause: `apps/web/app/highlight-editor.tsx:53` passes the framing to the crop calculation only when keyframes exist. The story editor passes it always.
- UIX-062 is now a confirmed defect. Not fixed: no production code was changed in this phase.

## 9. Reusable visual intelligence and music-specific editorial intelligence

| Reusable visual intelligence (any genre) | Music-specific editorial intelligence |
| --- | --- |
| Shot cuts that survive fast movement and flashes (EVD-037) | Onsets, tempo with a goodness-of-fit figure, beats (AUD-006) |
| Lead subject per shot; a crop for groups instead of the whole picture (RFM-019, RFM-021) | Bar lines, phrases, sections, loop score (AUD-007) |
| Burned-in text extents and when they are stable (RFM-020; also serves captions, slides and game HUDs) | Ranking sections; choosing a range of whole phrases (EDT-046) |
| The adaptive window: width and centre over time, eased or on cuts (RFM-018) | Snapping clip edges to bar lines (EDT-046) |
| Follow one face changing layout only on cuts (RFM-022) | Leaving the audio mix untouched by default |
| Manual controls and a preview for the window (UIX-061, UIX-062) | The `music` content category and its defaults |
| Export settings and platform dependencies (PLT-011 to PLT-013) | |
| Contact sheets | |

Most of the measured gap on this film is in the left column. A podcast with slides, a vlog with on-screen titles or a group shot would use the same parts with no music code at all.

**Acceptance criteria revised from the audit, in the light of these measurements:**

| Area | Audit | Revised |
| --- | --- | --- |
| Cuts | 20 of 21 | At least 19 of the 20 verified cuts, exact to the frame, at most 1 false cut, and no loss on the four existing shot-index fixtures |
| Range | The reference chorus among the top 3 | Any range that meets the "acceptable ranges" rule; the experiment's range is one example. On the holdout, the rule is checked against that film's own measured structure, and the owner judges the choice. |
| Window motion | No width change above 2% per frame inside a shot | Inside a shot the window moves only by an eased move of at least 8 frames, or not at all; no single-frame change otherwise. (The refined reference steps up to 5.2% per frame during its eases.) |
| Tempo | Within 0.5 bpm | Unchanged, plus: two estimators must agree and the fit figure is reported |
| Loop | Loop score and owner by ear | Owner by ear is the criterion. A score may rank candidates but is never the evidence. |
| Render check | Contact sheet | Frame-by-frame comparison against a reference render as well, because a one-frame timing error is invisible in a contact sheet |

## 10. Regression benchmarks for existing workflows

- **New test, `tests/test_framing_regression.py`** with its baseline in `examples/framing-regression-baseline.json`, recorded on `aca4be3`:
  - the exact FFmpeg filter graph and encoder arguments of 12 existing layouts and output settings (podcast: follow, split, manual crop, default; vlog: blurred background, follow with whole-picture ranges, black bars, baked-bar removal; 720 output; frame rate and quality);
  - the crop expression;
  - for podcast, interview, education, daily-vlog, lifestyle, travel, food and beauty: the analysis route with and without captions, caption style, editorial policy and scoring profile.
  - New categories and new framing modes may be added. Nothing recorded may change.
- **Existing suites stay the wider guard:** the backend unit suite and the 19 browser suites.
- **Speed baseline for existing layouts on real footage:** the four Clipr rows in the table above (13.6 to 15.4 s render, 336 to 362 MB).
- **Not done:** timing and output baselines on rights-cleared podcast and lifestyle footage. No such fixture is on this Mac outside the owner's live projects, which were not used. This belongs with the podcast validation set (EVL-011).

## Verification

- `python -m unittest discover -s tests` in the worktree: 877 tests, 876 pass, 2 skipped, 1 error. The error is `test_analysis_failure_is_readable_in_project_status`, the test already recorded as TST-012 (it depends on the developer's local Gemini setup and fails in any clean copy). The 4 new tests pass.
- `tests/test_framing_regression.py`: 4 of 4 pass.
- Browser: the sandbox ran for the Manual crop reproduction only. The registered suites were not rerun; no frontend file changed.
- Provider usage: none. The benchmark uses a private state folder, and the live ledger was not touched.
- The source file's hash was checked before every run and is unchanged.

## Not done, and limits

- **No listening check** of tempo, bar lines, the chosen range or the loop.
- **One film.** Every number above is from the Eastern film. The holdout has not been received.
- **Hand checks were made by the assistant from frames,** not by the owner or a second person.
- **Cuts outside the range are not verified.** Two whip-pan transitions near 14.3 s and 15.3 s were seen that neither detector lists.
- **Lead face boxes depend on the face detector** for their size and position; 49 of 807 frames have none.
- **Nothing was run on Windows.**
- **PSNR compares two lossy encodes,** so its level matters less than its worst frames.

## How to rerun

```sh
# media: copy the three files named in examples/music-fixtures.json to storage/validation/music/
export PATH=/opt/homebrew/opt/ffmpeg-full/bin:$PATH
python tests/music_benchmark.py verify
python tests/music_benchmark.py lead        # rewrites examples/music-eastern-lead-faces.json
python tests/music_benchmark.py shots
python tests/music_benchmark.py audio
python tests/music_benchmark.py bench       # Clipr's four layouts, timed
python tests/music_benchmark.py score
python tests/crop_width_prototypes.py [--encoder videotoolbox]
python -m unittest tests.test_framing_regression
```

Everything written goes to `storage/validation/music/`, including a private engine state folder.

## Recommended implementation sequence

For approval. Each step ends with its numbers in `BENCHMARKS.md` and the benchmark rerun. Steps 1 and 2 can run in parallel; neither touches the renderer.

| Step | Work | Tasks | Why here | Exit check |
| --- | --- | --- | --- | --- |
| 1 | Shot cuts on fast footage | EVD-037 | Everything per-shot depends on it; small and measurable | 19 of 20 cuts, no loss on existing fixtures |
| 2 | Music analysis stage: onsets, tempo with fit, beats, loudness | AUD-006 | Independent of all picture work; needed before any range can be chosen | Tempo and beat criteria; "no steady beat" on speech |
| 3 | Lead subject per shot, and a group crop for Automatic | RFM-019, RFM-021 | Closes the largest measured gap (42% against 100% picture height) and helps vlogs and group podcasts | Lead in frame on 95% of frames at full screen on the benchmark; existing framing fixtures unchanged |
| 4 | Adaptive window: data model, timestamp-driven scale-per-frame render, old keyframes still valid | RFM-018 | The prototype shows it is feasible at today's render cost | Frame-by-frame match to a reference render; regression guard passes |
| 5 | Burned-in text extents | RFM-020 | Feeds step 4; the least certain picture component, so it comes after the window exists to test it with | Lyric timing and extents against the reference; second text colour |
| 6 | Structure: bar lines, phrases, sections, loop candidates | AUD-007 | The least certain audio component; needs step 2 | "Acceptable ranges" rule on the benchmark; owner by ear |
| 7 | Music profile, range choice, snapping, manual controls and preview | EDT-046, UIX-061, UIX-062, RFM-022 | Joins the two tracks; fixes the two confirmed interface defects on the way | End-to-end sandbox run with no per-source setting; every choice editable |
| 8 | Export options and Windows requirements | PLT-011, PLT-012, PLT-013 | Needs the Windows computer | Export criterion on both platforms |
| 9 | Acceptance on the holdout | EVL-027 | Only after everything is frozen | Owner's blind comparison; listening checks recorded |

Two alternatives the owner may prefer:

- **Picture first.** Steps 1, 3, 4 and 5 before any audio work. This gives every genre better framing soonest and leaves range choice manual for music.
- **Smallest useful result.** Steps 1 and 3 only, then stop and review. Automatic would stop falling back to the blurred picture on group shots, with no new data model.

## Decisions recorded

Owner, December 18, 2026:

- Phase 0 approved.
- The experiment's scripts and documentation stay in the repository. Media, restricted assets, credentials and exports stay outside Git.
- The music workflow keeps the original audio mix by default; loudness normalisation is optional.
- Eastern part 2 is the independent holdout, if authorised and not previously analysed. No tuning against it.
- The default music workflow makes no Gemini request.
- The renderer and production workflows are unchanged during Phase 0.
