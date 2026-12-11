# Sprints 27 and 28: experimental ranking and story completion

December 11, 2026. Roadmap tasks: EDT-035, EDT-036, EDT-038 (story completion, M0), EDT-032 and EDT-033 (ranking, M1), groundwork only for EDT-037 (M3). State: **implemented and offline verified as an opt-in experiment. Not wired into Studio, not live verified, not independently evaluated.** No owner rating exists for any experimental clip.

## Summary

- **The production selectors are unchanged.** Fast offline (density-v1), editorial-v1 and Smart offline give the same bytes as before, apart from run IDs and timings. See [Proof that the defaults are unchanged](#proof-that-the-defaults-are-unchanged).
- **Story completion is stricter for English and does what the three roadmap defects ask**, on synthetic tests and on the two reporting-only sources. It is not validated: there are no owner decisions on English clips yet.
- **The experimental rank is not better than the baseline rank on the evidence we have.** On the 16 owner-rated clips it tracks the owner's ratings no better (Spearman 0.08 against 0.10; both are noise at n = 16). EDT-032 stays open.
- **Spreading picks over the source changed nothing where it mattered.** Where a third had no pick, it also had no story that passed the gates. The limit is the ending gate, not the ranking.
- **Subtitle-only input is now judged about as strictly as word-timed input, and labelled.** Fewer than half of the endings it still offers are confirmed by word times and audio, so the "uncertain" label is warranted.

## The flag

```python
candidate_fusion.fuse(transcript, baseline, editorial, audio=audio,
                      experimental=True,               # default False
                      subtitle_policy="provisional",   # or "strict"; read only with experimental=True
                      durations=True)                  # 15 to 90 s alternatives; default False
```

With `experimental=False` (the default) `engine/editorial_experimental.py` is never imported. Studio, the `--smart` command and `smart_result` do not set the flag. No file under `studio/` or `apps/` was changed.

## What was built

All new logic is in `engine/editorial_experimental.py`. `engine/candidate_fusion.py` gained three keyword arguments and a few hooks, each guarded by the flag.

### Story completion (Sprint 28, English only)

| Rule | Roadmap | What it does |
|---|---|---|
| Set-up endings | EDT-035 | A finished sentence is not a finished thought when it announces what follows ("here's the thing", "let me explain"), announces a list on the last sentence ("there are two different aspects"), leaves a question for the answer (tags such as "right?" excepted), or opens the next point ("Well, in 2003, …" followed by "And …"). The ending becomes incomplete, so boundary repair looks for the next complete one. |
| Single show passages | EDT-038 | One closing thanks, greeting, host or guest introduction, episode introduction, outro, promotion or credit refuses the clip when it is in the first two sentences, makes up a quarter of the words, or there are two such sentences. A single short passage inside a longer story is a concern, with a rank penalty. |
| Subtitle-only input | EDT-036 | With no word times and no audio, a cue gap is not counted as a settled pause. The ending is reported "uncertain" with the reason "subtitle timing only". With `subtitle_policy="provisional"` the clip can still be offered, labelled, when the text evidence is strict: a sentence end, a cue gap of 1.2 s or a long break, and a next cue that opens a new sentence. With `"strict"` it is never offered. |
| Dependent openings | EDT-029 | An opening on an answer word ("Yeah, …") shortly after other speech is a context concern, so the existing set-up recovery moves the start back. |
| Topic change before the end | EDT-024 | A spoken change of topic ("anyway", "moving on", "next question") in the last 40 % of a clip makes the ending incomplete. The clip is tried again ending before the change. |

Malayalam keeps the Sprint 22 phrases and rules under the flag: same verdicts, same number of passing stories (tested). Only the rank and selection differ.

### Ranking and selection (Sprint 27, any language)

One value from local evidence, with every part reported per clip:

| Part | Weight | Read from |
|---|---|---|
| Distinctive content | 0.30 | The baseline's percentile of distinctive words per second |
| Opening | 0.25 | The shared opening value plus English curiosity words, contrast or surprise words, a number or name, a generic introduction (−), filler-heavy speech (−) |
| Spoken payoff | 0.15 | The baseline's payoff cues in the last 40 % |
| Specifics | 0.10 | Numbers and names per 100 words |
| Turns | 0.10 | Contrast and surprise words per 100 words |
| Reactions | 0.10 | Reactions heard by the installed YAMNet inside the clip |

Penalties, in points: context concern 5, each structural flag from EDT-033 4 (two at most), filler share above a tenth, a short show passage 8. Most Replayed adds nothing (`REPLAY = 0.0`): the recorded decision (EVD-035) keeps it a nomination.

Selection keeps the baseline's order of tiers (a selector's final pick before a story neither chose), its repetition penalty and its same-story refusal. It adds two things. No two clips share source time. Each third holds at most ⌈count/3⌉ clips while another third offers a passing story of the same tier, unless the story from the full third leads by 15 points. Coverage is never forced.

**These values order candidates. They are not calibrated confidence and not a prediction of views, retention or virality.** Nothing here is the hook or virality predictor of EDT-037.

### Flexible duration (if time allowed: built, lightly tested)

`durations=True` adds, for each chosen single-cut clip, the longest complete ending in each of 15–30, 30–45, 45–60 and 60–90 s from the same start. One continuous span, so chronology is kept. The production limit stays 60 s. These alternatives are listed, never chosen automatically, and none has been watched.

## Evaluation

Script and results: `storage/validation/sprint27/evaluate.py`, `results.json`, one JSON per source and variant, `kochi-frozen-rerun.json` (local, outside Git). Each run is its own process. No manual review pack was made.

**There is no non-NASA English development transcript in `storage/`.** The only English transcripts are NASA HWHAP 418 (word-timed and subtitle file), EVL-022, and the synthetic regression fixture. The English rules were therefore written from general English usage and the three roadmap defects, tested on synthetic transcripts, and only reported on NASA and EVL-022. One exception is disclosed under [Limitations](#limitations).

### Comparison

Baseline is Smart offline as Studio runs it (one cut, structure diagnostics), except the fitness vlog, which uses the frozen Sprint 22 options.

| Source | Use | Variant | Stories | Pass | Pass by third | Picks | Picks by third | Max time overlap | Lengths 15–60 s | Endings of picks | Context of picks |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Kochi vlog (ml) | Validation, owner approved 2 of 2 | Baseline | 7 | 3 | 1/2/0 | 2 | 1/1/0 | 0 | Yes | 2 complete | 1 pass, 1 concern |
| | | Experimental | 7 | 3 | 1/2/0 | 2 (same two) | 1/1/0 | 0 | Yes | 2 complete | 1 pass, 1 concern |
| Fitness vlog (ml) | Development, rated, diagnostic | Baseline | 69 | 23 | 10/5/8 | 5 | 3/1/1 | 0 | Yes | 5 complete | 4 pass, 1 concern |
| | | Experimental | 69 | 23 | 10/5/8 | 5 (same five, reordered) | 3/1/1 | 0 | Yes | 5 complete | 4 pass, 1 concern |
| NASA, word-timed (en) | Reporting only | Baseline | 55 | 22 | 4/7/11 | 5 | 1/3/1 | 0 | Yes | 5 complete | 4 pass, 1 concern |
| | | Experimental | 55 | 22 | 4/7/11 | 5 (3 same, 1 extended, 1 new) | 1/3/1 | 0 | Yes | 5 complete | 3 pass, 2 concern |
| NASA, subtitle file, no audio (en) | Reporting only | Baseline | 52 | 46 | 16/19/11 | 5 | 2/2/1 | 0 | Yes | 5 complete | 4 pass, 1 concern |
| | | Experimental, provisional | 52 | 24 | 8/11/5 | 5 | 2/2/1 | 0 | Yes | 5 uncertain, labelled | 3 pass, 2 concern |
| | | Experimental, strict | 52 | 0 | 0/0/0 | 0 | — | — | — | — | — |
| EVL-022, word-timed (en) | **Pending owner review, not used for tuning** | Baseline | 46 | 10 | 8/0/2 | 5 | 4/0/1 | 0 | Yes | 5 complete | 3 pass, 2 concern |
| | | Experimental | 46 | 7 | 7/0/0 | 4 | 4/0/0 | 0 | Yes | 4 complete | 2 pass, 2 concern |
| EVL-022, word times removed, no audio (en) | **Pending owner review, not used for tuning** | Baseline | 40 | 37 | 10/18/9 | 5 | 1/2/2 | 0 | Yes | 5 complete | 3 pass, 2 concern |
| | | Experimental, provisional | 40 | 3 | 2/0/1 | 2 | 1/0/1 | 0 | Yes | 2 uncertain, labelled | 2 concern |
| | | Experimental, strict | 40 | 0 | 0/0/0 | 0 | — | — | — | — | — |

Word likeness between any two picks stayed at or below 0.125 in every run (the same-story refusal is at 0.35).

### What changed on each source

- **Kochi.** The same two clips the owner approved, in the same order.
- **Fitness vlog.** The same five clips. The order inside the selectors' tier changed. All five match clips the owner rated 4 or 5 in earlier sprints (two with edges a fraction of a second apart), so nothing was lost and nothing was gained.
- **NASA, word-timed (reporting only).** The pick that ended "Well, in 2003, Rick was the division chief." (the EDT-035 example) now runs one sentence further, to "And I was his technical assistant …". One baseline pick (the closing question, 3567.7 s) was replaced by a 17 s clip at 2630.0 s that starts after an edit, mid-sentence (a concern). That replacement is not obviously better.
- **EVL-022, word-timed (pending owner review, not used for tuning).** The closing thanks (baseline pick 2, the EDT-038 example) is refused. The pick ending "So there are two different aspects." is replaced by an overlapping one ending "I have the whole website.", which is not clearly a better ending. Four clips are returned instead of five, all from the first third. The middle third has no passing story in either variant, and the last third's only passing stories were the closing thanks.
- **Subtitle files.** See the next section.

### Subtitle-only against word-timed, same material

Each story the subtitle route passes was checked against the word-timed route's evidence for the same end point (word times and heard silence, default English rules). The word-timed reading is a stricter instrument, not ground truth.

| Material | Subtitle route | Stories passed | Ending complete on word-timed evidence | Uncertain | Incomplete | No sentence end there |
|---|---|---|---|---|---|---|
| NASA (reporting only) | Baseline | 46 | 15 (33 %) | 25 | 4 | 2 |
| | Experimental, provisional | 24 | 11 (46 %) | 12 | 1 | 0 |
| EVL-022 (pending owner review, not used for tuning) | Baseline | 37 | 8 (22 %) | 29 | 0 | 0 |
| | Experimental, provisional | 3 | 2 | 1 | 0 | 0 |

For scale, the word-timed route itself passes 22 NASA stories and 7 EVL-022 stories. The EVL-022 cue rows are the recogniser's own rows with word times removed, not an authored subtitle file.

Reading: the baseline's subtitle route passes two to four times as many stories as the word-timed route, and most of those endings are not confirmed. The experimental route passes a similar number to the word-timed route on NASA and fewer on EVL-022. It removes the episode introduction from the NASA picks. Even so, about half of what it passes is unconfirmed, so those clips stay labelled "uncertain".

### Agreement with owner ratings (diagnostic only)

The 16 rated fitness-vlog clips, scored as they were cut. This is development footage, not unseen validation, and three of the clips are versions of one passage.

| Measure | Baseline | Experimental |
|---|---|---|
| Rank value against "worth posting" (Spearman) | 0.10 | 0.08 |
| Opening value against "first three seconds" (Spearman) | −0.01 | −0.07 |
| Ending verdict agrees with "finished thought" | 10 of 16 | 10 of 16 (same rules) |
| Context verdict agrees with "understood alone" | 11 of 16 | 11 of 16 (same rules) |

Neither rank tracks the owner. The added opening cues are English word lists, so they barely touch Malayalam clips. Nothing was tuned towards these ratings.

### Malayalam investigation (report only, no rule changed)

| | Kochi | Fitness vlog |
|---|---|---|
| Phrases (all token-timed) | 32 | 680 |
| Phrase ends at a pause of 0.45 s or more | 9 | 483 |
| … ending on a word that continues | 2 | 59 |
| … ending on a recognised finite form | 2 | 71 |
| … neither | 5 | 353 (73 %) |
| Next phrase starts on a connective | 2 | 32 (5 after a finite form) |
| Recogniser row ends with no such pause | 15 of 22 | 116 of 474 |

Two findings. The closing-form lists recognise about one pause-bounded end in seven, which is why "ending not established from the transcript" is the most common reason a story is held (11 of the 15 held on the fitness vlog). And recogniser rows are cut at 12 s windows: a quarter of the fitness vlog's row ends, and most of Kochi's, are not pauses. Dangling connectives are rarer than either. No Malayalam rule was implemented behind the flag.

### Time and memory

| Step | Time | Peak memory |
|---|---|---|
| Audio evidence, once per source (loudness and YAMNet; unchanged) | 1.3 s Kochi, 7.3 s EVL-022, 15.4 s NASA | 0.73 to 1.04 GB |
| Fusion, baseline | 0.07 to 0.63 s | 38 to 173 MB |
| Fusion, experimental with duration alternatives | 0.10 to 0.64 s | 38 to 182 MB |

The experimental variant adds at most 0.26 s per source. Memory above 160 MB is the two selectors running in the same process, in both variants.

## Proof that the defaults are unchanged

1. **Kochi frozen run.** `storage/validation/evl020/frozen_run.py` was rerun on the working tree. density-v1, editorial-v1, fusion-60, fusion-90 and the summary are identical to the saved JSONs once the run ID and timings are removed (`storage/validation/sprint27/kochi-frozen-rerun.json`, with SHA-256 of each). Source SHA-256 unchanged (`d2538570…`).
2. **Fitness vlog frozen run.** The default fusion reproduces `storage/validation/sprint22/fusion-60.json` byte for byte, timings apart. This is also a unit test, skipped where the local evidence is absent.
3. **NASA frozen run.** The default fusion reproduces `storage/validation/sprint24/nasa-fusion-english-rules.json` the same way.
4. **Isolation test.** In a fresh interpreter where importing `engine.editorial_experimental` is an error, density-v1, editorial-v1, fusion and `smart_result` run and give the same JSON as a normal process. Asking for `experimental=True` there fails with `ImportError`.

## Tests

`tests/test_editorial_experimental.py`: 29 tests, all passing. Run with the existing editorial suites (`test_editorial_english`, `test_editorial_refine`, `test_local_discovery`, `test_replay_structure`, `test_editorial_fidelity`): 104 of 104. The full suite, `tsc` and the browser regression were not run in this sprint.

Provider usage: none. No Gemini call, no network request, no model download, no new dependency. The installed YAMNet was used as before for reaction events. EVL-006 was not touched.

## What improved, and what did not

**Improved (on synthetic tests and reporting-only sources, no human judgement yet):**
- The closing-thanks clip is refused, and so are single introductions, greetings, promotions and credits.
- Set-up endings are extended or refused.
- Subtitle-only endings are no longer treated as measured, and say so.
- No two returned clips overlap in time.

**Did not improve:**
- Rank agreement with owner ratings. No evidence the experimental rank is better.
- Coverage by third. Unchanged on four sources and worse on EVL-022 (two thirds to one), because refusing the closing thanks removed the only late clip.
- Number of clips on EVL-022: four instead of five.
- Two replacements (NASA 2630.0 s, EVL-022 287.7 s) are not clearly better than what they replaced.

**Verdict: not clearly better overall.** The show-passage rule and the subtitle label are the parts most worth carrying forward, once the owner's EVL-022 decisions exist to check them against. The rank should not replace the baseline's.

## Limitations

- **No human evaluation.** Every English result is a rule reading. The owner's EVL-022 decisions are pending and were not used.
- **No independent English development source.** The rules come from general usage and three recorded defects. Catching those three defects is therefore not evidence.
- **One rule fix came after seeing an EVL-022 result.** The list pattern first read "there are two …" and missed "there's two other … special cases". The contraction was added. It is a fix to the rule as specified, but it was prompted by that source and is disclosed as such.
- **A known miss, left alone.** On the NASA subtitle file a pick ends "So what do you think are some of the pros and cons of Shuttle? Well, let's see." A question followed by a short hedge is not caught. It was not fixed, because NASA is closed to tuning.
- **"Two different aspects" may be a recap, not a set-up.** The rule cannot tell from text and treats it as unfinished. The owner's decision on EVL-022 clip 1 will say which.
- **Cue lists are English only and hand-written.** They will miss paraphrases and can refuse a real story that opens with "welcome to …" as reported speech.
- **The third cap and the 15-point margin are untested on real picks.** They never fired on a word-timed source; they fired once on the NASA subtitle file.
- **Duration alternatives are untested by eye.** 60–90 s endings exist for most NASA picks but nobody has watched one.
- **Visual payoff is still not read** (EDT-023).

## Proposed roadmap entries (not written: `docs/ROADMAP.md` has another session's uncommitted changes)

- EDT-035, EDT-036, EDT-038: experimental rules built and offline verified behind `experimental=True`; acceptance still waits for EVL-022 owner decisions.
- EDT-032: an explainable rank was tried; it does not track owner ratings better (0.08 against 0.10, n = 16). Stays pending.
- New, limitation (M0): the English ending gate leaves whole thirds without a passing story (EVL-022 middle third: 0 of 15 stories in both variants), so no ranking change can spread picks there.
- New, defect (M0): a question followed by a short hedge passes the experimental set-up check (seen on NASA, not tuned).
- New, limitation (M0): Malayalam closing-form lists recognise about one pause-bounded end in seven; 12 s recogniser windows end rows where no pause is.
- New, technical debt (M1): flexible-duration alternatives need an owner viewing before any use.

## Files

- Added: `engine/editorial_experimental.py`, `tests/test_editorial_experimental.py`, `docs/SPRINT_27_28.md`.
- Changed: `engine/candidate_fusion.py` (opt-in hooks only).
- Local, outside Git: `storage/validation/sprint27/` (`evaluate.py`, `results.json`, 18 run JSONs, `kochi-frozen-rerun.json`, `cache/`).
- Not changed: `docs/ROADMAP.md`, `docs/PROJECT_STATUS.md`, `docs/WORK_LOG.md` (left for integration), anything under `studio/` or `apps/`.

Nothing was committed or pushed.
