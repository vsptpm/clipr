# Adaptive Visual and Music Intelligence: technical audit and benchmark plan

December 18, 2026. Phase 1 of the initiative: audit and plan only. **Later the same day Phase 0 measured and corrected several statements below** (the cut count, the shot-index figure, the range as "the chorus", and two acceptance criteria): see [MUSIC_BENCHMARK_PHASE0.md](MUSIC_BENCHMARK_PHASE0.md), which takes precedence where the two differ. No production code was changed and nothing here is approved for implementation yet. Roadmap tasks: EVL-027, AUD-006, AUD-007, EDT-046, RFM-018 to RFM-020, EVD-037, PLT-011, PLT-012, UIX-061, UIX-062, TST-014.

## Summary

- **The experiment's result can be reproduced inside Clipr without rebuilding the renderer.** Framing, the blurred background, the shot index, the stage store and the manual layout controls already exist and can be extended.
- **Three things do not exist at all:** any music analysis (tempo, beats, bars, chorus, loop), any detection of burned-in text, and a crop window whose width changes over time.
- **Four parts of the experiment were set by hand** and are the real engineering work: bar lines, the chorus choice, the lyric word widths and the framing keyframes.
- **No Gemini is needed.** The experiment used none, and the default profile should use none.
- **No new dependency is needed** for the audio, shot and framing parts: NumPy, OpenCV, the YuNet model and FFmpeg are already in use.
- **Measured on the Eastern source with Clipr's own shot index:** it finds 17 of the 21 cuts in the chorus. The four it misses are fast dance cuts with low scores (EVD-037).

## What was looked at

- **Clipr:** `main` at `aca4be3`, read only. Three read-only code sweeps (framing and render; audio, shots and stages; Gemini, manual controls, platforms and tests), with the key claims checked against the code by hand.
- **The experiment:** the method folder of December 18 (`analyse.py`, `render_v1.py`, `render_refined.py`, `analysis.json`, `refined-geometry.json`, notes), copied to [experiments/music_short_2026-12-18](../experiments/music_short_2026-12-18/README.md) as reference material. It is not production code and nothing imports it.
- **The source:** `chicken song part 1.mp4`, 2880×2160, 30 fps, 89.8 s, SHA-256 `1ee71d737d8fbbfdd5ecae762b015164f4da45ba265b7d18f94c7a56092be59c`. It stays outside Git.
- **Measured here:** the experiment's speed and memory, and one run of Clipr's shot index on the source with a private state folder. No provider was called. The live Studio and its storage were not touched.

## 1. Audit of Clipr against the experiment's capabilities

| Capability | What Clipr has today | Verdict |
| --- | --- | --- |
| BPM and beat detection | Nothing. `engine/audio_events.py` is YAMNet sound classes only; `local_discovery.loudness` is an RMS envelope every 50 ms at 8 kHz. | **Missing.** Reuse the audio decode and the loudness envelope. |
| Chorus selection | Nothing. Candidates come from transcript sentences, pauses and Gemini; music is only an exclusion interval in `highlights.py`. | **Missing.** |
| Beat-aligned boundaries | Boundaries snap to sentence rows and pauses. Nothing snaps to beats or shots. Trim precision is 0.01 s by drag and 0.001 s by typed value; no frame snapping. | **Missing.** The timeline already accepts millisecond bounds, so no data change is needed. |
| Shot-specific subject-aware crop | Yes. YuNet at 4 samples a second, median of 5 and a speed limit, about one keyframe a second, hold then jump at cuts (`engine/reframe.py`). Group framing plans per shot from the shot index (`engine/group_framing.py`). | **Exists. Extend.** Differences from the experiment are listed in section 3. |
| Burned-in lyric preservation | Nothing. Caption placement measures pixel detail and does not recognise text (CAP-010, RFM-003 pending). `content.report` always has `textOrGraphics: None`. | **Missing.** |
| Dynamic framing with smooth transitions | The crop centre moves, piecewise-linear, no easing. **The crop width never changes:** it is always a 9:16 window of the picture height. | **Partly.** Width and easing are missing. |
| Blurred fill behind a wider picture | Yes, as the `fit` layout, and `track` already switches between crop and whole picture by time range (`fitRanges`, RFM-016). | **Exists. Extend** to in-between widths. |
| Musical loop evaluation | Nothing. | **Missing.** |
| Hardware-accelerated export | No. Production is `libx264 -preset veryfast -crf 21`, AAC with no bitrate set, no colour tags. VideoToolbox is probed only in `tests/platform_benchmark.py`; `M4_BENCHMARKS.md` kept libx264 as the default after measuring it. | **Missing, by decision.** Reopen as an option, not a default. |
| Contact sheet | No. Thumbnail stills and posters exist (`studio/thumbnail.py`, poster endpoints). | **Missing, small.** |
| Shot cuts with exact frames | Yes. `engine/shot_index.py` scores every frame, stores `frame` and `pts`, and caches by file hash. | **Exists and is better engineered than the experiment's.** One recall gap, below. |
| Stage caching and resume | Yes. `engine/stages.py`: declared stages, output digests, invalidation, recovery. | **Exists. Use it** for the new analysis. |
| Content profile | 15 categories in `engine/content.py`; scoring profiles in `engine/editorial.py`; two editorial policies (podcast, vlog) in `engine/moments.py`. No music category. | **Extend.** |

Two findings outside the capability list:

- **The requirement names automotive and documentary workflows, and Clipr has no category with either name.** Those videos run today under other categories or as unclassified. Preserving them therefore means preserving the default behaviour for every existing category, which the plan does.
- **A likely preview defect (UIX-062, to verify):** the highlight editor passes framing to the crop preview only when keyframes exist, so a Manual crop position appears not to move the picture in that preview. Read from `apps/web/app/highlight-editor.tsx:53`; not reproduced in a browser.

## 2. What to extend instead of duplicating

| Need | Extend this | Do not build |
| --- | --- | --- |
| Shot cuts | `shot_index.load` and its cache. Fix the recall gap there (EVD-037). | A second cut detector. The experiment's `detect_cuts` is not carried over. |
| Face position per shot | `reframe.track_faces` and `group_framing.plan`, which already sample faces per shot. Add a lead-subject choice for crowd shots. | The experiment's `face_positions`. |
| Blurred fill | The `fit` graph in `media.video_filters`. | A Python compositing path in the renderer. |
| Switching framing by time | `fitRanges` and the `track` branch in `media.video_filters`. | A new layout engine. |
| Framing data | The `framing` object in the clip edit, validated in `timeline.options`. | A second data model. |
| Analysis caching | A new stage kind in the stage store, declared like `silence`. | A separate cache file. |
| Loudness curve | `local_discovery.loudness`. | Another envelope. |
| Manual control | The six layouts, Recalculate, batch layout and "hand-chosen layouts are kept" (`studio/layout_batch.py`). | A separate music editor. |
| Benchmark harness | The `examples/` manifest plus `tests/*_benchmark.py` convention, results in `storage/validation` and `BENCHMARKS.md`. | A new harness style. |
| Export identity and gates | The existing loudness gate and export record. | — |

## 3. Review of the experiment's algorithms and dependencies

| Part | Method | Assessment |
| --- | --- | --- |
| Onset envelope | Spectral flux of a log magnitude spectrum, 20 ms frames every 5 ms, NumPy only. | Sound and standard. Keep. |
| Tempo | Projection of the envelope on a complex sinusoid for each tempo from 120 to 160 bpm in steps of 0.05. | Accurate here (142.90 bpm). **Assumes one constant tempo** and a hand-picked steady section. The search range hides half and double tempo errors. |
| Beat phase | Angle of the winning projection. | Good for constant tempo. No tracking of drift. |
| Bar lines | Not computed. Set from the drop, the lyric period and the film's cuts. | **Manual.** |
| Chorus | Not computed. Chosen from loudness and the lyric repeating every 16 beats. | **Manual.** |
| Loop evaluation | Correlation of log spectra of whole bars. | A useful measure, used once. Needs a defined score and a listening check. |
| Shot cuts | FFmpeg scene score above 0.255, merged within 0.15 s, snapped to the largest frame difference within 3 frames. | Threshold tuned to this film. Superseded by Clipr's shot index. The snapping step is worth keeping as a check. |
| Face position | Median centre of the largest YuNet face per shot on every second frame; picture centre when the median is outside 0.36 to 0.64. | Per-shot fixed position is the right idea for fast edits. **The centre fallback is specific to centre-framed footage.** |
| Lyric timing | HSV mask for saturated yellow, opening, size limits. | **Colour is specific to this film.** Timing was reliable, extents were not. |
| Lyric widths | Read off enlarged frames by hand. | **Manual.** |
| Framing keyframes | 13 hand-written events with five written rules. | The **rules** generalise. The events are specific. |
| Refined render | Raw 2880×2160 BGR frames piped through Python, cropped, resized and composed with OpenCV, piped back. | Works for 27 s. **Not suitable for Clipr:** all Clipr pixels come from FFmpeg filters, and 18.7 MB frames through a pipe will not scale. |
| Encode | `h264_videotoolbox`, 10 Mbps target, BT.709 tags, AAC 192 kbps. | macOS only. Needs a Windows equivalent or the software encoder with a bitrate target. |

**Dependencies of the experiment:** FFmpeg (VideoToolbox for encode and decode), Python, NumPy 2.5.5, OpenCV 4.13 and the YuNet model already approved for the Mac. No other model, no network, no paid service. SciPy, librosa and similar libraries were not used and are not in any Clipr requirements file.

**Dependency finding (PLT-011):** `numpy`, `opencv-python-headless` and `onnxruntime` are declared only in `requirements-macos.lock.txt`. `engine/reframe.py` imports OpenCV on every platform and falls back to "OpenCV unavailable" without it, and RFM-017 already records that the face model is not set up on the Windows computer. So the picture analysis this initiative depends on is not guaranteed on Windows today.

## 4. Generalisable techniques and source-specific heuristics

| Generalisable: carry into Clipr | Source-specific: must not be carried |
| --- | --- |
| Spectral-flux onset envelope | The 120 to 160 bpm search range |
| Tempo and phase by projection, as a first estimator | The 45 s to 82.5 s "steady section" |
| Boundaries on bar lines that coincide with picture cuts | 142.9 bpm, phase 0.017 s, frames 1398 to 2205 |
| One fixed crop position per shot for fast edits | The 0.36 to 0.64 centre fallback |
| Hold a framing across a cut when text lingers past it | The yellow HSV mask and its thresholds |
| The five framing rules: change on a cut when you can; ease inside a shot otherwise; return when the text is gone; go straight from one width to the next; never jump inside a shot | Word widths 0.84, 0.56, 0.66 and their centres |
| Widen only as much as the text needs, on a blurred copy of the frame | The 13 `EVENTS` frame numbers |
| Smoothstep easing over 10 to 14 frames | The scene threshold 0.255 |
| Audio as one continuous piece, so sync cannot drift | The badge crop coordinates and position |
| Bar-to-bar spectral similarity as a loop measure | The 0.50 against 0.65 to 0.77 reading of it |
| Contact sheet and per-shot crop sheet as review aids | The Santa-opening conclusion |
| Reproducibility check: analysis output compared field by field | — |

A check to enforce this split is in section 9: the acceptance run includes a second music source and synthetic fixtures at other tempos and text colours, so constants fitted to the Eastern film fail it.

## 5. The Eastern Chicken Song benchmark (EVL-027)

**Purpose:** one fixed source with reference answers, so each component can be scored alone and the whole workflow can be compared with the two reference exports.

**Layout, following the existing convention:**

- `examples/music-fixtures.json`: the source's name, SHA-256, size, duration, the owner's statement of authorisation, and `localPath` under `storage/validation/music/`. Media stays outside Git.
- `examples/music-eastern-reference.json`: the reference answers below.
- `tests/music_benchmark.py`: a standalone script that checks the SHA-256 first, runs each component, and writes JSON to `storage/validation/music/`. Results are summarised in `BENCHMARKS.md`.
- The two reference exports (original and refined) and their contact sheets are kept beside the source, outside Git, with their hashes in the manifest.

**Reference answers and where they come from:**

| Reference | Value | State |
| --- | --- | --- |
| Tempo | 142.90 bpm, beat 0.4199 s | Measured by the experiment. Not confirmed by tapping or a second method. |
| Bar lines | Beats 111, 115, … 175 (46.60 s to 73.50 s) | Set by hand from evidence. Needs the owner or a musician to confirm by ear. |
| Chorus | 46.600 s to 73.500 s, 16 bars | Chosen by hand. |
| Cuts in the chorus | 21 frame numbers, 1398 to 2205 | From detection plus viewing. **Needs one frame-by-frame pass** before it is called ground truth. |
| Lead position per shot | 20 values | From YuNet with the centre rule. Needs hand marks on the crowd shots. |
| Lyric intervals | Four phrases plus HAPPY NEW YEAR, by frame | Read from frames. |
| Lyric extents | NAMUKKONNU 0.08 to 0.89, KOODANDE? 0.25 to 0.75, HAPPY / NEW YEAR 0.18 to 0.80 | Read from frames. |
| Refined framing | Window width and centre for all 807 frames | The experiment's output, as a comparison, not as truth. |

**Baseline already measured (December 18, M4 MacBook Air, 16 GB, FFmpeg 9.1):**

| Step | Wall time | Peak memory |
| --- | ---: | ---: |
| Experiment analysis, nothing cached (includes the 720 px proxy) | 32.9 s | 405 MB |
| Experiment analysis, proxy cached | 23.3 s | 313 MB |
| Original render, one FFmpeg command, hardware encode | 4.1 s | 377 MB |
| Refined render, frames through Python, hardware encode | 12.1 s | 507 MB |
| Clipr shot index on the same source, 2 threads | 25.8 s | 105 MB |

Memory is the largest process, from `/usr/bin/time -l`. The experiment's analysis output reproduces exactly on a second run (tempo, phase, 61 cut frames and 61 positions identical).

**Clipr's shot index on this source:** 52 boundaries in the whole file. In the chorus it finds 17 of the 21 reference cuts, all exact to the frame, with no false cut. It misses the cuts at 48.33 s, 49.90 s, 59.63 s and 66.53 s. Against the unverified reference this is 81% recall (EVD-037).

**Not measured yet:** anything on Windows; Clipr's own framing on this source (it needs a Studio project or an engine render, which was out of scope for a read-only audit); listening checks of the loop.

**Limits of a one-film benchmark:** it cannot show generality. A second music source with a different tempo, text colour and framing is required before any acceptance claim (section 9), and it needs the owner's choice of an authorised source.

## 6. Proposed Music & Entertainment profile (EDT-046)

- **A new content category, `music`,** chosen by the owner in Studio like any other category. Nothing switches to it automatically in the first version: the YAMNet "Music" class labels the owner's vlogs as music almost throughout (EVD-030), so it cannot be trusted to choose a profile.
- **What the profile changes, all through existing switches:**

  | Area | Podcast and vlog today | Music profile |
  | --- | --- | --- |
  | Analysis | Transcript, then selection | Music analysis and shot index; no transcript required |
  | Candidates | Sentences and pauses | Sections between bar lines that sit on picture cuts, ranked by loudness, repetition and loop score |
  | Boundaries | Sentence and silence | Bar line and cut, to the frame |
  | Duration | 15 to 60 s | 20 to 30 s by default, owner-adjustable |
  | Audio | Loudness normalised to the speech gate | Original mix untouched, one continuous piece, 8 ms edge fades |
  | Layout default | Automatic | Adaptive: full screen, widening for on-screen text |
  | Captions | On | Off by default; burned-in lyrics are preserved instead |
  | Gemini | Optional selection | None by default |

- **Every existing category keeps its current values.** The profile is a new row in the tables, not a change to shared defaults.
- **Open point for the owner:** whether loudness normalisation should really be off for music. The experiment left the mix untouched; Clipr's export gate targets −16 LUFS for speech.

## 7. Reusable components

### Audio intelligence

| Component | Input | Output | Notes |
| --- | --- | --- | --- |
| `music` stage (AUD-006) | Source audio | Onset envelope summary, tempo candidates with confidence, beat times, loudness curve | A stage in the stage store, cached by source hash and settings. NumPy only. Must report "no steady beat" instead of guessing. Needs half and double tempo handling and a beat tracker that follows drift. |
| Structure (AUD-007) | Beats, onset envelope, loudness | Downbeats, phrase length, sections with repetition scores, loop score for any pair of bar lines | The hard part. Bar-synchronous features and a self-similarity matrix are the standard approach. Confidence is reported; low confidence leaves the choice to the owner. |
| Boundary snapping (EDT-046) | Candidate range, beats, shot index | Start and end on a bar line and, where one is within a frame, on a cut | Also offered as a manual "snap to beat" in the editor (UIX-061). |

### Adaptive framing

| Component | Input | Output | Notes |
| --- | --- | --- | --- |
| Lead position per shot (RFM-019) | Shot index, YuNet samples | One position per shot, with a confidence | Extends `group_framing.plan`. Replaces the centre rule with a choice across samples: the face that is largest and most persistent, with the picture centre only as a last fallback. |
| On-screen text extents (RFM-020) | Frames | Per frame range: text boxes and when they are stable | Deterministic and local. The candidate is a detector that does not depend on colour: stroke or edge statistics over time, since burned-in text is stable or animates in while the picture behind it moves. A text-detection model is a possible second step and would need approval as a new model. Recognition of the words is not needed. |
| Framing window (RFM-018) | Lead positions, text extents, cuts | Keyframes of width and centre with an easing type | The five rules of section 4 as code. Extends the `framing` object: a third value per keyframe and an easing field. Existing two-value keyframes stay valid. |
| Render (RFM-018) | Window keyframes | FFmpeg filter graph | See the open question below. |
| Preview (UIX-061) | Window keyframes | Editor preview | The preview is CSS `object-position` updated on `timeupdate`. A changing width needs a scale transform or the canvas path already used for split and blur, driven per animation frame. |

**Open technical question for RFM-018: a changing width in FFmpeg.** `crop` evaluates its width once and only its position per frame, which is why the experiment used Python. Three candidates need a short spike on both platforms before a design is fixed:

1. Scale per frame (`scale` with `eval=frame`) so the wanted window is always 1080 wide, then a fixed-size crop and an overlay on the blurred fill.
2. `zoompan`.
3. Render each framing state as its own range and switch by time, as `fitRanges` does now, with eased transitions as short ranges.

The first is the closest to the existing graphs. None has been tried in Clipr; this is a proposal, not a result.

### Shared

- **Contact sheet** as an optional export artefact and as the visual check in the benchmark.
- **Export settings:** a bitrate target, an explicit AAC bitrate and BT.709 tags as options of the existing encoder function; hardware encoding as an opt-in where the platform has it (PLT-012).

## 8. Speed, memory, dependencies and Gemini

**Speed and memory.** The measured baseline is in section 5. Read against Clipr:

- The experiment's analysis (33 s) is dominated by face detection on every second frame of every shot. Clipr samples at 4 a second inside the chosen clip only, so the Clipr version should cost less for the same 27 s clip.
- The shot index (26 s for 90 s of 2880×2160) is the largest fixed cost and is cached per source.
- Music analysis in the experiment is a few seconds of NumPy on 16 kHz audio. A full structure analysis will cost more; it is unmeasured.
- The refined render through Python (12 s, 507 MB) is the part that would not scale. An FFmpeg-only graph should be near the original render's cost; unmeasured.

Targets are set in section 9 and are provisional until the first Clipr measurements exist. Nothing was measured on Windows.

**Dependencies.** None new for phases 1 to 4. Possible later additions, each needing a recorded decision: a text-detection model (RFM-020, second step only) and a Windows hardware encoder path (PLT-012, no new package).

**Gemini.**

- **The experiment used no Gemini and no other provider.**
- **Default for the music profile: zero requests.** Tempo, beats, structure, cuts, faces, text extents and framing are all deterministic and local.
- **Where semantic reasoning could add measurable value, as opt-in experiments only:**

  | Use | What would be sent | Estimated cost | How value would be measured |
  | --- | --- | --- | --- |
  | Naming the hook or chorus among candidates | Low-resolution video of the source | About 4,400 to 4,800 input tokens for this 90 s source (41 to 53 tokens a second from `BENCHMARKS.md` and the engine's estimator); the full source duration is reserved | Agreement with the owner's chorus choice against the local ranking alone |
  | Publishing text | Lyric or description text only | About 2,600 to 3,900 tokens reserved for a 60 s clip (`PUBLISHING.md`, an estimate) | Existing PUB-007 |

- **Constraints that apply:** the source is a local file, so a video request means uploading the owner's media, which needs explicit consent each time; every live experiment needs approval with its estimate stated first. None is proposed for the first phases.

## 9. Acceptance criteria and regression tests

All figures are for the benchmark of section 5 unless stated. "Reference" means the reference set after its hand verification.

| Area | Criterion |
| --- | --- |
| Tempo | Within 0.5 bpm of the reference. On synthetic click tracks at 96, 120 and 174 bpm, within 0.5 bpm, with no half or double tempo answer. |
| Beats | Median distance to reference beats at most 20 ms; 95% within 50 ms. |
| No beat | Speech-only and silence fixtures report "no steady beat". |
| Bar lines and section | The chosen range starts and ends within 1 frame of a reference bar line; length 20 to 30 s; the reference chorus is among the top 3 candidates. |
| Loop | The chosen range's loop score is at least that of the reference chorus, and the owner confirms the loop by ear. |
| Cuts | In the chorus: at least 20 of 21 reference cuts, exact to the frame, at most 1 false cut. No loss on the four existing shot-index fixtures (67 of 72). |
| Lead in frame | On full-screen frames, the lead's face box is wholly inside the window on at least 95% of sampled frames. |
| Lyrics | On frames where a reference word is settled, its full extent is inside the window on at least 98%. |
| Framing motion | The window width changes only on a reference cut or by an eased move; no single-frame width change above 2% of the picture width inside a shot. |
| Full-screen share | At least 50% of frames (the experiment: 55%). |
| Sync | Audio envelope lag against the source range is 0 ms within one frame; audio is one continuous range. |
| Export | 1080×1920, H.264 High, 8 to 12 Mbps, AAC 192 kbps, BT.709 tags, on macOS and on Windows. |
| Speed (provisional) | On the M4 Mac: analysis of the 90 s source within 60 s with nothing cached; the 27 s adaptive render within 30 s; peak memory under 1 GB. Windows: measured and recorded, target set afterwards. |
| Gemini | The ledger shows no call for a default music run. |
| Generality | The same build passes on a second authorised music source and on synthetic fixtures with a different tempo and text colour, with no per-source setting. |
| Manual control | Every automatic choice (range, layout, each framing keyframe) can be changed by hand, and Recalculate does not overwrite a hand-made choice unless asked. |
| Owner review | The owner prefers the Clipr export to the refined reference export, or rates them equal, in a blind comparison. Kept apart from all measured scores. |

**Regression tests (TST-014):**

- **Unit, no media needed:** synthetic click tracks and swept tempos for tempo and beats; synthetic frame sequences with a moving text box for text extents; pure tests of the framing rules (inputs: cuts, text intervals, positions; output: keyframes); validation of old two-value keyframes.
- **Unchanged behaviour:** the full existing unit suite and browser suite; a fixed podcast fixture export whose filter graph and settings are identical before and after for every existing category.
- **Platform:** the new tests run on Windows as well as macOS. TST-013 (63 existing failures on Windows) stays a separate task, but the new tests must not add to it.
- **Benchmark:** `tests/music_benchmark.py`, skipped when the source is absent.

## 10. Phased roadmap

Each phase ends with measurements in `BENCHMARKS.md` and waits for the owner before the next. Phase 0 changes no production code.

| Phase | Work | Tasks | Exit check |
| --- | --- | --- | --- |
| 0 · Benchmark | Manifest, hand-verified reference set, benchmark script, baseline of Clipr's current framing and shot index on the source, second music source chosen by the owner | EVL-027 | Reference set reviewed by the owner; baseline numbers recorded |
| 1 · Audio intelligence | `music` stage: onsets, tempo, beats, loudness; then downbeats, sections and loop score | AUD-006, AUD-007 | Tempo, beat, bar and section criteria |
| 2 · Shots and subjects | Shot index recall on fast edits; lead position per shot | EVD-037, RFM-019 | Cut and lead criteria; no loss on existing fixtures |
| 3 · Text extents | Colour-independent detector for burned-in text | RFM-020 | Lyric timing and extent agreement with the reference |
| 4 · Adaptive framing | Framing rules, data model, FFmpeg graph spike and render, preview | RFM-018, UIX-061 | Lyrics, motion, full-screen share and sync criteria |
| 5 · Profile and workflow | `music` category, candidate ranking, beat and cut snapping, manual snap control | EDT-046, UIX-061 | End-to-end run in a sandbox Studio reproduces the chorus and the framing without per-source settings |
| 6 · Export and platforms | Bitrate target, colour tags, opt-in hardware encoding, contact sheet, Windows requirements | PLT-011, PLT-012 | Export criterion on both platforms |
| 7 · Acceptance | Second source, generality run, owner blind comparison | EVL-027 | Generality and owner review criteria |

Phases 1, 2 and 3 are independent of each other and could run in parallel. Phase 4 needs 2 and 3. Phase 5 needs 1 and 4.

## Risks and open questions

- **Structure detection is the least certain part.** Chorus and bar lines were chosen by a person in the experiment. If automatic choice is unreliable, the fallback is a ranked list with the owner choosing, which still removes most of the work.
- **A changing crop width in FFmpeg is unproven in Clipr** (section 7).
- **Text detection without a model may not be robust** on low-contrast or static text. A model would need approval.
- **One film is not a benchmark of generality.** A second source is needed and is the owner's choice.
- **Milestone:** music is M3 work in the roadmap's classification, taken up now at the owner's request while M0 release blockers (INF-021, INF-022, TST-012) are still open.
- **Rights:** the roadmap requires authorised footage. The manifest should record the owner's authorisation for the Eastern campaign material and for the second source.

## Decisions needed from the owner

1. Approve Phase 0 (benchmark and reference set; no production code).
2. Confirm the reference chorus and bar lines by ear, or name someone who will.
3. Choose a second authorised music source.
4. Confirm that the music profile leaves the audio mix untouched instead of normalising loudness.
5. Confirm the copy of the experiment's scripts and data in `experiments/` may stay in the repository.
