# Sprint 22: editorial refinement and candidate fusion

December 11, 2026. Tasks: EVL-019, EDT-028, EDT-029, EDT-030, EVL-021, EDT-022, EDT-024, RFM-010, EDT-031, EDT-032 (M0; RFM-010, EDT-031 and EDT-032 M1). [Roadmap](ROADMAP.md) · [Sprint 21](SPRINT_21.md)

## Summary

- **Owner ratings recorded (EVL-019, completed).** The blind sheet for the ten Sprint 21 clips is kept as human evidence. Original engine (density-v1): publishability 3.6/5, hook 4.2/5, understood alone 5/5, finished ending 4/5. Sprint 21 engine (editorial-v1): 2.6/5, 3.6/5, 2/5, 2/5. The new engine covers more of the source but is not yet better editorially.
- **Clip 9 diagnosed (EDT-028).** The best Sprint 21 find (2453.478–2505.188 s, rated 5/5, "ends mid-dialogue") stops 13 s before its payoff. The finished thought ends at 2518.85 s, followed by a reaction. Kept whole, the clip is 69.7 s: over the 60 s limit. No clean 60 s version exists by the rules, because every phrase boundary between 2453 and 2479 s is mid-sentence.
- **Boundary refinement and separate dimensions built (EDT-028, EDT-029).** In `engine/editorial_refine.py`, the opening, the standalone context, the spoken payoff and the ending are judged apart. The ending and the context are gates, not weights, so a strong opening never makes up for an unfinished ending. A pause on its own never counts as a finished thought.
- **Candidate fusion built (EDT-030).** `engine/candidate_fusion.py` runs both selectors unchanged and merges overlapping proposals into stories. It refines each story's boundaries, applies the gates, and returns fewer clips when fewer pass. It takes 0.6 s on the vlog with cached evidence and 12.7 s from scratch (peak 1.1 GB).
- **Compact blind pack ready (EVL-021, blocked on the owner).** Six clips, each meaningfully different from the ten already rated. Three of them are versions of clip 9's moment.
- **Saved Automatic layout (RFM-010, sandbox verified, not live).** The quick preview shows the saved layout while it still matches the clip, and opening the preview never runs tracking (commit `af3dcfa`).
- **Nothing activated.** No production default changed, no Gemini request, no model download, no Gemma or Qwen run. The live Studio still runs `1c8d833`.

## 1. Owner evidence (EVL-019)

The ratings are stored in `storage/validation/sprint22/owner-ratings-sprint21-blind.json` (SHA-256 `57d774b3…`; reviewer "vs", December 11). They are human ratings and are kept apart from every rule reading below.

| Arm | Clips | Worth posting (mean) | First 3 s (mean) | Understood alone | Finished thought |
| --- | ---: | ---: | ---: | ---: | ---: |
| A: density-v1 (owner's original five) | 5 | 3.6 | 4.2 | 5/5 | 4/5 |
| B: editorial-v1 (Sprint 21) | 5 | 2.6 | 3.6 | 2/5 | 2/5 |

- **Most important positive example.** Blind clip 9 (B, 2453.478–2505.188 s) was rated publishability 5, hook 5, understood alone, ending not finished: "Good thread and story, but ends mid-dialogue. A manual ending adjustment may fix it." The original engine never reached this part of the source.
- **A rating changed.** The baseline clip at 173.954–198.722 s was rejected in the owner's first review (EVL-018) but rated 5/5 and finished in the shuffled review. The other rejected baseline clip (1161 s) was rated 2/5, unfinished. One rating session must not be over-weighted. Both sessions are kept, and the 60 % approval of EVL-018 is still not generalised.
- **Caveat.** The owner had already seen the five baseline clips.

## 2. Clip 9: where a natural ending is (EDT-028)

The transcript and source audio were read around both boundaries. Token times are from the Sherpa recogniser; loudness is the 50 ms envelope (cached at `storage/validation/sprint22/loudness.npy`).

| Time (s) | Transcript | What it is |
| ---: | --- | --- |
| 2451.2 → 2453.7 | "…ഒക്കെ ചെയ്ത്" · 2.36 s gap | The original start follows a likely jump cut, mid-sentence, but the owner understood it |
| 2501.7 | "…റഷ് കിട്ടും" | Finite verb ("the rush hits"), but a short phrase follows within 1 s |
| 2503.6 → 2505.6 | "തലക്കിക്ക എട്ട" · 1.52 s gap · "ഞാൻ വന്നിട്ട്" | **Original end (2505.188).** The pause is real, but a bridging phrase ending in "-ിട്ട്" carries the sentence on |
| 2506.9 → 2517.7 | "ടു തൗസൻഡ് കലോറീസ് … ഷുഗർ … ഹണി … ഞാൻ കരഞ്ഞു" | The payoff: 2,000 calories, no sugar for three or four months, the coach introduces honey, "I cried" |
| 2518.5 → 2519.6 | "ഞ" · "അതെ ഞാൻ" | Hesitation, then an answer ("yes, I [did]") |
| 2519.6 → 2523.2 | *(no transcript)* | **Not silent:** loudness at or above the source's speech level for most of the 3.5 s. Untranscribed sound, possibly laughter or missed speech; YAMNet labelled nothing |
| 2523.2 → 2527.9 | "അപ്പാ … നീ എതിനന് ഇത്ര ശോ കാണിക്കുന്നെ …" | The other person's reaction ("why such a show") |
| 2527.9 → | "നമ്മടെ ആരംസ് ന്റെ സെക്കന്റ് സെറ്റ്" | A new topic: the next arms set |

Findings:
- The original end is at a real pause, after what sounds like a finished clause, yet the owner heard it as mid-dialogue. This confirms that silence alone is not evidence of a finished thought.
- A transcript gap is not evidence of silence either: the 3.5 s "pause" after the payoff is full of sound.
- Speaker turns are not labelled; there is no local diarisation (EDT-031). The other person's line is only recognisable from its words.

Alternatives compared. All boundaries are pause-aligned; durations include the reaction room.

| Version | Source time (s) | Length | Ending | Context | Within 60 s | Status |
| --- | --- | ---: | --- | --- | --- | --- |
| Original (Sprint 21) | 2453.478–2505.188 | 51.7 s | incomplete (sentence carried on) | pass | yes | rated 5/5, unfinished |
| Extended to the finished thought | 2453.478–2523.182 | 69.7 s | complete (finite verb, answer kept, sound kept) | pass | **no** (90 s alternative) | in the blind pack |
| Start moved later to fit 60 s | 2465.278–2523.182 | 57.9 s | complete | **fail**: starts mid-sentence (after "…പോകുന്ന", 0.8 s) | yes | rejected by the rules; in the blind pack as a diagnostic |
| Fusion pick (setup from another proposal) | 2474.134–2523.182 | 49.0 s | complete | concern: starts while speech runs | yes | fusion's 60 s pick; in the blind pack |
| Shortened to an earlier finite verb | 2453.478–2502.3 ("…റഷ് കിട്ടും") | 49 s | rejected: a short phrase is added within 1 s | — | — | an early draft chose this; fixed |
| Two-part story | — | — | — | — | — | none possible: no head ends at a cut that keeps the sentence whole |

- **Removing middle material.** The middle repeats the smell-of-rice idea (2470 s and 2489 s). It was not removed: every candidate cut inside it falls mid-sentence ("…കാരണം", "…എന്നുള്ള", "…ഴത്തേക്കും"), and the rules do not invent a clean join.
- **Duration limit.** The 60 s limit is the binding constraint for this moment. The 90 s alternative is evaluated separately; the production default is unchanged.

## 3. Boundary refinement and the four dimensions (EDT-028, EDT-029)

`engine/editorial_refine.py` (version `editorial-refine-v1`) reuses the Sprint 21 phrases, cut at token pauses of 0.6 s or more inside rows.

**Ending: complete, uncertain or incomplete, with evidence for each cue.**
- **Incomplete** when either:
  - the last word cannot end a sentence: a filler, a cut-off piece, or a continuing word or suffix ("-ിട്ട്", "-ുമ്പോൾ", "-ുള്ള", "-ഴത്തേക്കും", "-ന്നത്"…, matched with spelling-tolerant keys so "നമ്മള്", "നമ്മൾ" and "നമ്മള" are one word);
  - or the speech straight after carries the sentence on: speech running on, a phrase of three words or fewer within 1 s, or a short bridging phrase that ends mid-sentence.
- **Complete** needs both:
  - a closing form: a finite verb form (orthographic: -ു, -ും, ആണ്, ഉണ്ട്, -ില്ല, -ാം, spoken -ന്നെ…), an answer, or a reaction;
  - a boundary after the reaction tail: a heard reaction, untranscribed sound in a transcript gap (quiet share below 40 %), a settled pause heard as quiet (1.2 s or more), or a break of 3 s or more.
- **Reaction tail.** Answers, reactions and hesitations that follow within 1.5 s ("അതെ ഞാൻ") belong to the ending. After a complete ending, untranscribed sound is kept for up to 4 s, never into the next transcribed speech.
- **Uncertain** covers everything else. For example, a long pause after a noun is uncertain, never complete.

**Context: pass, concern or fail.**
- **Fail** for a dependent first word ("ഓൺ", "ആണ്", "പോലെ", English prepositions), or a mid-sentence start after a pause shorter than 1.5 s.
- **Concern** for a mid-flow start, a reference word at the start or several early references, the opening continuing the topic of the 40 s before (word likeness 0.3 or more), or a mid-sentence start after an edit-length gap.

**Payoff.** Spoken cues only (numbers, surprise, reactions, heard reactions) in the last 40 %. Visual payoff is not read (EDT-023).

**Refinement order** (chronological, never removing the centre of the clip):
1. setup recovery, up to 4 phrases or 15 s back;
2. ending repair: forward to the first complete ending within 12 phrases, or back to one that keeps 70 % of the clip;
3. if the result is too long, a later pause-bounded start that keeps the centre;
4. otherwise a two-part story whose join must not cut a sentence.

When nothing passes, the original is returned unadmitted. Nothing is forced through.

**Rank inside the gates.** Distinctive content 0.45, opening 0.35, spoken payoff 0.20, minus 5 for a context concern. These weights are hypotheses (EDT-004), not calibrated confidence and not a prediction of views.

### Diagnostic against the ten owner ratings

These are the same ten clips that informed the cue lists, so this is a consistency check, not a validation. The sentence cues were written from the clips' failure modes, not fitted to their scores.

| Clip | Arm | Owner: worth / hook / alone / finished | Rule: hook / context / ending |
| ---: | --- | --- | --- |
| 1 | B | 2 / 4 / no / no | +0.15 / pass / incomplete (filler "ഏർ") |
| 2 | A | 4 / 5 / yes / yes | +0.10 / pass / complete |
| 3 | A | 2 / 4 / yes / no | −0.60 / fail / uncertain |
| 4 | A | 5 / 5 / yes / yes | +0.10 / pass / complete (answer "യെസ്") |
| 5 | A | 3 / 3 / yes / yes | −0.20 / concern / uncertain |
| 6 | B | 2 / 2 / no / no | +0.60 / fail / incomplete |
| 7 | B | 2 / 4 / yes / yes | +0.75 / pass / uncertain |
| 8 | B | 2 / 3 / no / yes | +0.60 / fail / uncertain |
| 9 | B | 5 / 5 / yes / no | +0.60 / pass / incomplete (bridging phrase) |
| 10 | A | 4 / 4 / yes / yes | −0.40 / fail / complete |

- **Ending.** None of the 4 unfinished clips is marked complete (3 incomplete, 1 uncertain). Of the 6 finished clips, 3 are complete and 3 uncertain; none is marked incomplete.
- **Context.** It catches 2 of the 3 clips not understood alone (6, 8) and misses clip 1. It fails 2 of the 7 understood clips: clip 3 opens on "അപ്പൊ…" after a 0.1 s gap, and clip 10 on "വിത്ത് ഹൈ പൊട്ടൻഷ്യൽ". So the context gate is too strict for some openings the owner accepts (EDT-029).
- **Opening rule.** It does not track the owner's hook ratings: clip 3 is owner 4 and rule −0.60, clip 6 owner 2 and rule +0.60 (EDT-032).
- **Content density.** It does not explain the owner's favourite: clip 4 (5/5) sits at the 13th percentile of distinctive-word density (EDT-032).

### Why three of the five Sprint 21 clips were not understood alone

- **Clip 8 (34.7 s)** opens "ഓൺ യൂട്യൂബ് പക്ഷെ…" ("on YouTube, but…") 0.46 s after "…we are posting": an English sentence split in two. This is now a context failure (a dependent first word). Setup recovery would add the phrase before ("after a long break we are posting").
- **Clip 6 (1383.2 s)** opens "സിമ്പിൾ ആയിട്ട് കാണിക്ക…" 0.47 s after "എന്താണോ നമുക്ക് കാണിക്കേണ്ടത്" ("whatever we need to show"). The sentence began in the previous phrase. This is now a context failure (mid-sentence after "-ണ്ടത്"), and the clip also ends mid-sentence on "നമ്മള്".
- **Clip 1 (1749.7 s)** opens after a finite clause ("…ചെയ്യാൻ തോന്നും"), so the rules see no break in context. Its subject (followers) arrives a few seconds in, and it ends on "…ഇതുവരെ ഏർ". The rules catch the ending, not the context.

## 4. Candidate fusion (EDT-030)

`engine/candidate_fusion.py` (`deterministic:fusion-v1`, evaluation only).

**Inputs.** Both selectors are kept intact:
- A: density-v1's 5 picks and 95 per-window nominations (re-run here in-process with no stage store, or read from a saved result);
- B: editorial-v1's pool of 40 and its 5 picks.

**Steps.**
1. Every proposal is mapped onto the same phrases.
2. Proposals overlapping by more than half of the shorter become one story: 69 stories from 140 proposals.
3. Up to 3 proposed spans per story are refined, and the best version is kept. 68 stories have a version within the limits.
4. Everything is judged on the same dimensions, with one content scale for all.
5. Only clips that pass the gates can be chosen. Stories that either selector picked come first, with the same credit whichever selector picked them. One rank value orders clips within that tier and after it. A clip that repeats a chosen story is skipped (word likeness 0.35 or more, plus the Sprint 21 penalty for repetition and nearness).
6. Coverage is never forced, and fewer clips are returned when fewer pass.

**Fitness vlog, 60 s limit** (`storage/validation/sprint22/fusion-60.json`): 68 refined stories, 23 pass the gates (by third 10/5/8), 5 recommended (by third 3/1/1).

| # | Source time (s) | Length | Proposed by | Refinement | Relation to rated clips |
| ---: | --- | ---: | --- | --- | --- |
| 1 | 2474.134–2523.182 | 49.0 s | A + B (B picked) | setup from another proposal, ending to the payoff | clip 9's moment, new boundaries |
| 2 | 354.662–391.494 | 36.8 s | A (A picked) | start 6 s earlier, end at an earlier complete ending | rated clip 10 (4/5), new boundaries |
| 3 | 0.000–18.020 | 18.0 s | A + B (A picked) | unchanged | rated clip 2 (4/5), same |
| 4 | 1758.006–1814.444 | 56.4 s | A + B (B picked) | start later, ending extended | rated clip 1 (2/5, mid-dialogue), new boundaries |
| 5 | 174.274–199.092 | 24.8 s | A (A picked) | unchanged | rated clip 4 (5/5), same |

- **90 s alternative** (`fusion-90.json`, evaluation only): clip 9's moment kept whole (2453.478–2523.182 s, 69.7 s), and the 830 s story extended (824.334–894.460 s, 70.1 s).
- **Rank value alone** (`fusion-60-rank-only.json`, no picks-first tier): five different clips (473, 2474, 421, 732 and 2797 s), none of them rated by the owner. Kept for comparison, not reviewed.

**Rejected and held.** 45 refined stories fail a gate and are held, not recommended. They include clip 6 (both ends mid-sentence), clip 7 (ending uncertain), and two with the highest rank values (2289 s and 2241 s, endings uncertain).

**Performance** (M4 MacBook Air, `/usr/bin/time -l`):

| Run | Audio evidence | density-v1 | editorial-v1 | Fusion | Total | Peak memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Cached transcript and audio | cached | saved | saved | 0.58 s | 0.62 s | 34 MB |
| From the source, nothing cached | 11.6 s (loudness + YAMNet) | 0.27 s | 0.20 s | 0.56 s | 12.7 s | 1.10 GB (YAMNet) |

With the owner's measured download (53 s) and transcription (54 s), the whole route is about 2 minutes for this 50-minute source. That is a sum of measured parts, not an end-to-end Studio run, and it is within the under-five-minute target.

## 5. Validation pack (EVL-021)

The pack is at `storage/validation/sprint22/blind-review/` (`review.html`, six clips, seed 22, developer key apart, script `blind_pack22.py`). Only candidates that differ meaningfully from the ten already rated are included. Clips identical to rated ones (fusion picks 3 and 5) are not repeated.

| Role | Source time (s) |
| --- | --- |
| Clip 9 moment, fusion's 60 s pick | 2474.134–2523.182 |
| Clip 9 moment, extended (90 s alternative) | 2453.478–2523.182 |
| Clip 9 moment, start rule rejected (tests whether that rule is too strict) | 2465.278–2523.182 |
| Refined version of rated clip 10 | 354.662–391.494 |
| Refined version of rated clip 1 | 1758.006–1814.444 |
| Extended version of rated clip 5 (90 s alternative) | 824.334–894.460 |

- **Development data.** The fitness vlog is development data. Nothing here is a generalised quality claim.
- **Unseen validation.** EVL-020 (the next fresh owner vlog) stays unseen until these development decisions are frozen.
- **Source unchanged.** The source SHA-256 is unchanged (`66b8a11c…`). The owner project was only read: no clip, decision or export changed.

## 6. Usability fixes

- **UIX-036, UIX-037.** Unchanged since `a415661`. They go into the next approved rollout.
- **RFM-010** (commit `af3dcfa`; built by a delegated agent in a worktree, reviewed and cherry-picked):
  - **Saving.** A plan calculated with "Preview automatic layout" is saved in a new `layout_plans` table (created only if missing; no existing table touched). Its key is the project, the source file's name, size and modification time, the engine revision (a hash of `engine/project.py`, `reframe.py` and `group_framing.py`), and the cut times.
  - **Reading.** A read-only `/layout-plan/saved` endpoint returns only plans that still match. The quick preview and both editors show them, and opening the preview never runs tracking.
  - **Limits.** Plans are saved only when calculated in the editor, not at export. An unrelated edit to `engine/project.py` also discards saved plans; this errs safe.
  - **Status.** Sandbox and tests only, not live.

## Constraints kept

- No Gemini request.
- No model download, and no Gemma or Qwen run.
- No broad benchmark.
- No UI redesign.
- No production selector or duration change.
- No owner clip, decision or export changed.
- No live restart: the live Studio still runs `1c8d833`. Its API runs without reload and its web server is a production build, so files changed in the checkout do not reach it.

## Verification

- Backend: `python -m unittest discover -s tests`, 545/545 (`storage/validation/sprint22/unit-tests.log`). New: `tests/test_editorial_refine.py` (20 tests); 2 RFM-010 tests in `tests/test_ui_backend.py`.
- TypeScript: `npx tsc --noEmit` clean.
- Browser: 186/186 in 14 suites, sandbox provider usage none, 0 YouTube seconds (`storage/validation/sprint22/browser-regression.log`).
- Provider usage before and after: none. No provider call is possible from these modules.

## Needs the owner

1. **Ratings for the six-clip pack** (EVL-021): `storage/validation/sprint22/blind-review/review.html`. Rate each clip as you find it; three are versions of one passage.
2. **A decision on the limit for moments like clip 9:** keep 60 s and accept a later start, or allow a longer evaluation limit. The production default stays 60 s until you decide.
3. **Approval for the next idle restart**, to put UIX-036, UIX-037 and RFM-010 live. No selector change is proposed.
