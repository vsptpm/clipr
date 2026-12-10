# Sprint 21 · Local editorial intelligence

December 10, 2026. Tasks: EVL-018, EDT-025, EDT-026, EDT-022, EDT-024, EDT-027, UIX-036, UIX-037, RFM-010, EVL-019, EVL-020 (M0; EDT-027 and RFM-010 M1). [Roadmap](ROADMAP.md) · [Sprint 20](SPRINT_20.md)

## Summary

- **Owner evidence recorded (EVL-018).** The owner ran a fresh 49 m 52 s Malayalam fitness vlog on the live build `1c8d833`. Download took 53 s, transcription 54 s and rule-based selection 1 s. Of 5 clips, 3 were approved and 2 rejected; the reasons given were weak hooks and bad endings. All 5 clips came from the first 40 % of the source, and all 5 carried the "no explicit payoff" warning, including the 3 approved. The 60 % approval rate describes this one test only.
- **Cause found (EDT-025).** The source was read in full. The rule-based selector (density-v1) scores each window's candidates against that window's best, so every window's top moment scores 60. The global ranking then breaks the tie by start time, and the first windows win. Its word splitter also drops Malayalam vowel signs, so "distinctive words" were fragments.
- **New opt-in engine, offline verified, not active.** `deterministic:editorial-v1` (`engine/local_discovery.py`):
  - scores every candidate of the source on one scale;
  - keeps a larger internal pool before the final choice;
  - scores openings and endings (EDT-026);
  - cuts clips at measured pauses inside 12 s recogniser rows, with captions cut at the same place (EDT-022);
  - checks topic drift at the end (EDT-024).
  - On the fitness vlog its picks spread 2/2/1 by third. The default route is unchanged.
- **Local semantic check measured (EDT-027).** Gemma 3 4B answers five timestamp-grounded questions per candidate. It separates clips, but nothing shows it is right, and it is far too slow for the time target. Evaluation only; not wired into Studio.
- **Application fixes, sandbox verified, not live:**
  - a failed Gemini run no longer marks a project with clips as Failed (UIX-036);
  - decided clips show the payoff warning inside Checker's notes (UIX-037).
- **Automatic layout in the quick preview (RFM-010):** investigated, not implemented. It is not cheap without saving the plan.
- **Blind comparison ready (EVL-019).** The owner's 5 baseline clips and 5 new clips, shuffled without labels.
- **Constraints kept:**
  - no Gemini request and no model download;
  - production defaults unchanged;
  - no change to owner projects, clips, decisions or exports;
  - live Studio not restarted.

## Owner evidence (EVL-018)

| Fact | Value |
| --- | --- |
| Source | Malayalam fitness vlog, 2,992 s, project `e26c1d91` |
| Times | download 53 s, transcription 54 s, rule-based selection 1 s |
| Clips | 5 generated, 3 approved, 2 rejected |
| Rejection reasons | weak hooks, bad endings |
| Position | all 5 within the first 40 % (0–1,193 s) |
| Warnings | all 5 "No explicit payoff could be identified locally", including the 3 approved |

This is human evidence about one test. It is not a general approval rate. The project and its decisions were only read: originals preserved, no clip added.

## Investigation: why all five came from the first 40 % (EDT-025)

The stored job (`3541d0a1`, read-only) was checked stage by stage.

| Stage | Finding |
| --- | --- |
| Transcript coverage | 475 segments from 0 to 2,989.8 s; nothing unread |
| Windows | 32 windows over the whole source, all read |
| Enumeration | Nominations by third: 28 / 33 / 34 |
| Ranking | Every window's top nomination scores **60**. `local_selector.baseline` divides by the window's best (`score = 60 × value / top`). `highlights.rank` sorts by score, then window rank, then start time, so the five tied 60s from the earliest windows win. |
| Early termination | None |
| Words | `highlights.terms` splits "ഞാൻ ലിസ്റ്റ് കഴിച്ചത് …" into the single fragment "ഥഔസ". Malayalam density measured almost nothing. |

All five recommendations also carried "ends without closing punctuation". The Malayalam recogniser writes no punctuation, so this flag says nothing on this source.

## The new engine (`engine/local_discovery.py`)

How to run it:
- offline: `python -m engine.local_discovery --transcript T.json [--source media.mp4 --reactions] --output R.json`;
- through the highlights command: `engine highlights --editorial`;
- in Studio: a transcript-highlights job with `selector: "editorial"`. The UI does not offer it.

The result has the same shape as the other selectors.

1. **Phrases (EDT-022).**
   - A row is cut at an internal silence of at least 0.6 s, read from word times or else from the recogniser's token points.
   - Token points only cut before a token that starts a word, so no word is split.
   - Fitness vlog: 229 internal silences of at least 0.6 s; 205 fall before a word start, so 475 rows became 680 phrases. One of the 5 new clips (2,453–2,505 s) starts and ends inside a row.
   - The caption track is cut at the same phrases. With the row-level track, a clip ending inside a row lost that row's caption completely, because it has no word times (test `test_caption_track_is_cut_at_the_same_phrases`).
2. **Candidates.** Every phrase-aligned span inside the duration limits that starts after at least 0.45 s of silence and ends before at least 0.45 s. Stretches with no such span still offer starts, at a penalty. Fitness vlog: 3,642 candidates; the last starts at 2,973 s.
3. **One scale.**
   - Content is the candidate's percentile of distinctive-word density among all candidates of the source, with whole-source word weights and script-aware words.
   - Equal densities share their average rank.
   - Ties are broken by a hash of the span, never by position. A test on uniform speech checks that the pool is not front-loaded.
4. **Openings (EDT-026), from the first 6 s:**
   - rewarded: questions (interrogatives, the Malayalam -ോ question suffix, "?"), surprising or intense words, concrete numbers and quantities, reaction words, YAMNet laughter or cheering, delivery louder than the source's speech level, a clean start after a long pause;
   - penalised: generic introductions ("welcome back", "subscribe"), a first word that is a connective ("but", "so") or a reference to something earlier ("he", "that"), a start while speech is running, a start after a word that continues the sentence, a lone filler.
5. **Endings (EDT-026, EDT-024):**
   - read: the measured silence after the last word, checked against the audio when it is given;
   - penalised: speech running on, a closing filler, a one-letter fragment, a last word that continues the sentence, a question answered right after, and a last phrase that matches the next 20 s better than the clip (topic drift);
   - kept: a short reaction that follows, plus up to 0.8 s of silence for one.
   - Continuation markers come from Malayalam grammar: conjunctive participles -ിട്ട്, -ത്ത്; "when" -ുമ്പോ; conditionals -ാൽ; relative participles -ുന്ന; genitives -ുടെ, -ന്റെ; determiners; subject pronouns.
6. **Score and choice.**
   - Score (0–100) = 0.30 content + 0.25 opening + 0.30 ending + 0.10 notable content inside + 0.05 length. These weights are hypotheses.
   - Pool: the best 40 candidates, no two overlapping by more than 30 %.
   - Final choice: best first, with a penalty for shared distinctive words and for sitting in the same scene as a chosen clip (8 × e^(−gap/120 s)).
   - **Coverage is reported, never forced:** a test checks that weak late clips are not chosen to fill a third.
7. **Limits.**
   - The word lists are hypotheses for Malayalam, English and transliterated English, uncalibrated.
   - A visual payoff is invisible to this engine (EDT-023).
   - Word likeness on noisy recognition is weak evidence of drift.

### Fitness vlog: baseline and new picks

| Arm | Clips (source seconds) | By third |
| --- | --- | --- |
| Baseline density-v1 (owner-reviewed) | 0–18 ✓, 174–199 ✗, 361–412 ✓, 831–851 ✓, 1,161–1,193 ✗ | 4 / 1 / 0 |
| editorial-v1, text only | 512–534, 2,453–2,505, 1,258–1,292, 1,750–1,772, 35–60 | 2 / 2 / 1 |
| editorial-v1, with audio (the Studio route) | 512–543, 2,453–2,505, 1,750–1,772, 35–69, 1,383–1,402 | 2 / 2 / 1 |

✓ approved, ✗ rejected by the owner. The new clips are unrated.

**The rule readings are not validated.**
- The engine's own opening and ending readings do not separate the owner's decisions:
  - rejected 174–199 gets no concern;
  - approved 361–412 gets two (starts while speech runs, ends on a filler).
- The engine reads its own picks favourably by construction (`storage/validation/sprint21/rule-readings.json`).
- Only the blind ratings can say whether the new picks are better.

### Processing time and memory

Measured on the M4 MacBook Air with the machine otherwise idle (live Studio idle), 2,992 s source. The audio run gave the same five clips as the earlier run.

| Step | Wall time | Peak memory |
| --- | --- | --- |
| editorial-v1, text only | 0.30 s | 37 MB |
| editorial-v1 with audio: loudness 1.6 s, YAMNet reactions in 5-minute chunks 16.1 s, selection 0.3 s | 18.1 s | 1.03 GB |
| YAMNet over the whole file at once (first version, replaced) | — | 3.75 GB |

Estimated end to end for a 50-minute vlog: about 2 minutes, inside the 5-minute target. This adds the owner's measured 53 s download and 54 s transcription to the 18 s above; it is a sum of parts, not one measured run. The semantic check would add about 27 s per candidate (EDT-027).

## Local semantic check (EDT-027, evaluation only)

What `engine/semantic_check.py` does:
- One call per candidate to an installed evaluation-only model, through `local_selector` (verified layers, memory admission, private Ollama process).
- Five questions, each answered yes, no or unsure: is the opening engaging, is the context understandable, is there a meaningful payoff, is the ending complete, is it worth sharing.
- Each answer must cite rows inside the clip and a quote, which code checks. An ungrounded answer counts as unsure.
- `rerank` keeps the rule score and adds at most ±10 points.
- Outputs are labelled "local model reading (not a human rating)".

| | Gemma 3 4B, engine pool | Gemma 3 4B, stand-in pool | Qwen 3.5 2B, stand-in pool |
| --- | --- | --- | --- |
| Wall time, 25 candidates | 754 s | 546 s | 325 s |
| Seconds per call, median / max | 27.3 / 49.6 | 19.7 / 47.2 | 12.2 / 29.5 |
| Peak model memory | 3.78 GB | 3.87 GB | 2.30 GB |
| Share of yes | 0.10 | 0.06 | 1.00 |
| Grounded share | 0.93 | 0.87 | 0.91 |
| Rule vs reranked order (Kendall tau) | 0.51, 24 of 25 moved | 0.84 | 0.96 |

**Rule-only and rule + rerank, top 5 of the engine pool:**
- Rule only: 512, 2,453, 429, 473 and 1,258 s.
- Rule + Gemma rerank: 512, 429, 35, 2,074 and 473 s.

**Findings:**
- **Qwen:** said yes to everything, as sprint 12 found.
- **Gemma:** cautious, with almost no yes for payoff and none for share.
  - It separates clips (6 distinct scores), but with no human ratings its accuracy is unknown.
  - Some quotes were invented English sentences or used the wrong script. The quote check caught them.
- **Weight:** the rule scores sit between 75 and 88, so ±10 points re-ranks the pool rather than breaking ties. A weight near 0.05 would be needed for tie-breaking.
- **Speed:** at ~27 s per candidate, reading a 40-candidate pool would take ~18 minutes, far over the 5-minute target.
- **Timings:** measured while other work was running, so they may be inflated.
- **Decision:** not recommended for activation. Revisit only with human ratings.

## Application fixes

- **UIX-036 (`studio/api.py`, `studio.tsx`):**
  - When the latest job is a failed provider job (analysis, or Gemini transcript highlights) and clips exist, the project status is the latest completed job.
  - The failure appears as a quiet note on the card and the project page: "Gemini analysis unavailable. Existing clips are unaffected."
  - A project whose only job failed, or whose local job failed, still reads Failed.
- **UIX-037:** on approved or rejected clips the payoff warning is a collapsed "Checker's notes" entry. Undecided clips keep the prominent warning.
- **RFM-010 (investigated):**
  - The Automatic plan comes from face tracking, run on request (2.8 s for a 4-cut story in sprint 18).
  - It is cached only in memory.
  - Exported clips already play their real layout; the badge only appears on unexported clips, for which nothing has been computed.
  - Recommendation: save the plan with cut times, source time and engine revision when the owner previews or exports, and show it while it matches.
  - Not implemented: it would be a UI addition, not a targeted fix.

## Validation

- **Development diagnostic:** the fitness vlog only.
- **Data handling:**
  - its transcript and the baseline result were copied to `storage/validation/sprint21/`;
  - the source file was read in place and its SHA-256 is unchanged (`source-before.sha256`);
  - the original 5 clips and decisions were only read.
- **Isolated evaluation:** new candidates exist only in `storage/validation/sprint21/` (results, pool, blind pack). No evaluation project was created in the owner's Studio.
- **Blind pack (EVL-019):** `storage/validation/sprint21/blind-review/review.html`.
  - 10 clips, shuffled (seed 21); no scores, titles or arm labels.
  - Rating sheet and developer-only `arm-key.json` alongside.
  - The owner has seen the 5 baseline clips, so their ratings may be anchored. An independent reviewer would remove that bias.
- **Unseen video (EVL-020):** reserved, not chosen. It will be the next fresh owner vlog, run once after the blind comparison. EVL-006 is untouched.
- **Owner approval rate for the new engine:** not available until ratings exist.

## Verification

| Check | Result | Evidence |
| --- | --- | --- |
| Backend | 523/523 (5 skipped), after the last engine change | `storage/validation/sprint21/unit-tests.log` |
| New tests | `test_local_discovery` 14, `test_semantic_check` 12, studio editorial route 1 (×2 classes), UI backend 3 | |
| TypeScript | `npx tsc --noEmit` clean | |
| Browser regression | 185/185 in 14 suites; sandbox provider usage none, 0 YouTube seconds | `storage/validation/sprint21/browser-regression.log` |
| Source immutability | SHA-256 unchanged after every run | `storage/validation/sprint21/source-before.sha256` |

- **End-to-end test, first run:** the worker test of the editorial route failed. A clip ended 0.3 s past the source end (tail and reaction room), and `record_candidates` refused it. Clip ends are now clamped to the source duration, with a test.
- **Synthetic tests:** these exposed two more position biases, both fixed before commit:
  - the content percentile ranked equal densities by position;
  - the pool sort broke ties by earliest start.

## Commits

- `a415661`: provider failure apart from project status; Checker's notes on decided clips (UIX-036, UIX-037).
- `31e8ab0`: local editorial discovery, opt-in (EDT-025, EDT-026, EDT-022, EDT-024).
- `0ec8c0e`: local semantic check, evaluation only (EDT-027).

## What is live and what is not

| Change | State |
| --- | --- |
| Live Studio | still `1c8d833`; not restarted |
| editorial-v1 engine | committed, opt-in, **not active**; the default remains density-v1 |
| UIX-036, UIX-037 | committed, sandbox verified, **not live**; need an approved idle restart |
| Semantic check | evaluation only, not wired into Studio |

**Stop for owner review.** Activating the new engine needs the owner's decision, ideally after the blind ratings (EVL-019).
