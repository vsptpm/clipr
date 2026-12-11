# Editorial intelligence programme, December 11 (Sprints 33–37)

Autonomous session, 20:06–22:20 IST. Written for the owner. The live Studio (`dc15cbc`) was not touched, the v0.1.1 candidate stays `3e543f7`, and Discover stays off.

Nothing was sent to Gemini or YouTube. No model was downloaded, no dependency added, no media acquired, and no production algorithm or default changed.

Everything below is **evaluation only**, and every number comes from **development data**: each labelled clip was seen while the editorial rules were being built. None of it is a held-out result.

## Summary

1. **The binding constraint is evaluation data, not algorithms.** The owner has judged 34 clips with usable editorial labels:
   - 16 blind ratings, all from one Malayalam fitness vlog;
   - 18 approve or reject decisions, 7 approved and 11 rejected, mostly on one Malayalam travel vlog;
   - **one English clip**, which is a native caption check rather than an editorial judgement.

   At this size, a method needs a correlation of about 0.5 before it can be told apart from noise. No English clip has an owner editorial judgement at all. EVL-022's five English podcast clips are still undecided.
2. **Decisions on the same clip disagree across sessions.** The Paalukachal vlog has eight pairs of clips with identical bounds, decided once in the Sprint 18 acceptance check and once in the owner's own project. Only 3 of the 8 pairs got the same decision. The development-check approvals were functional acceptance, not editorial judgement, so the framework now leaves them out of the editorial labels by default.
3. **A local language model is not a usable hook or quality judge for Malayalam transcripts.**
   - Gemma 3 4B was asked for five 1–5 ratings per clip. Its ratings ran *against* the owner's: hook ρ −0.14 against "first three seconds", worth ρ −0.44 against "worth posting" (n = 16).
   - It rated 29 of 43 clips 1/5 for standalone context. It reads Malayalam speech-recognition text as nonsense.
   - It took 13.7 s per clip (median).
   - Qwen3 4B spread its ratings more but agreed with nothing: hook ρ 0.00, worth ρ 0.19. It took 19.6 s per clip.

   Together with Sprint 21 (flat answers from Gemma, "yes" to everything from Qwen 3.5), this closes the route of absolute ratings from a small local language model for Malayalam. Nothing is promoted.
4. **Existing rule and position signals are no better.**
   - The rule opening score (EDT-026) runs against the owner's hook ratings: ρ −0.24.
   - The prior explainable rank scored ρ 0.10 against worth, and the opening value ρ −0.01 against hook.
   - Clip length is the strongest signal measured, and it changes sign. Within 17–70 s, longer blind clips were rated higher (ρ 0.50 against worth), but this is inflated by three overlapping versions of the best clip. Among decisions, long clips were rejected (AUC 0.18 for "longer first"); every clip of 86–144 s on Paalukachal was rejected in the owner's project. This is consistent with a sweet spot around 45–70 s, but it is not proven.
5. **Visual change is cheap to measure but cannot be evaluated yet.**
   - The shot index (EVD-018) runs in 21 s and 39 MB for a 16-minute vlog.
   - Once development checks are left out, only one approved vlog clip has a shot index, so no visual result can be claimed.
6. **What was built and committed:**
   - a reproducible evaluation framework (`engine/editorial_eval.py`, EVL-025);
   - an experimental local judge (`engine/hook_judge.py`, EDT-043);
   - unit tests;
   - a visual-change reading for decided clips.

   None is wired into Studio.

## Sprint 36: evaluation framework (built first, because every other sprint depends on it)

`python -m engine.editorial_eval build` assembles one labelled set:
- **Blind rating sheets:** worth posting 1–5, first three seconds 1–5, understood alone, finished thought.
- **Decisions:** every approve or reject decision in the Studio database, read with `mode=ro`, plus any rejection reasons.
- **Transcripts:** the clip text, the first 10 s, and 15 s before and 10 s after the clip, all taken from the project's own saved transcript.

`score` reports how well each scorer agrees with each human label:
- Spearman for the 1–5 ratings, AUC for the yes/no labels and decisions;
- n and a bootstrap 95 % interval for each figure;
- results overall and per language;
- trivial baselines (length, position) shown next to each scorer, so noise is visible;
- a consistency section listing clips decided more than once.

Model readings live in their own files and are never mixed with human labels. Output goes to `storage/validation/sprint36/`, outside Git.

| Covered by the framework | Status |
|---|---|
| Hook quality, context independence, story completeness (finished thought), overall worth, owner approval | Measured against owner labels (development only) |
| Payoff, ending quality | Read by the judge. The only human label is "finished thought" |
| Visual significance | Readings exist for one vlog; too few decided clips to evaluate |
| Candidate diversity, full-video coverage | Not in this framework. Existing reports cover them (fusion manifests, EDT-039 per-third counts) |
| Processing time and memory | Recorded per run (judge: wall time and per-call seconds; shot index: time and peak memory) |
| Held-out evaluation | **None available.** Every judged clip is development data |

**Dataset (December 11):**
- 43 items; 9 development-check decisions are excluded by default, leaving 34.
- By language: 33 Malayalam, 1 English. The English item is the Mac native caption check, approved as a function check.
- Decisions: 7 approved, 11 rejected. Blind ratings: 16.

## Results

All results are on development data. Agreement with the owner's labels is Spearman ρ for ratings and AUC for yes/no labels. 0.5 AUC or 0 ρ is chance. Brackets give the bootstrap 95 % interval.

| Scorer | Hook (ρ, n=16) | Worth (ρ, n=16) | Understood (AUC, n=16) | Finished (AUC, n=16) | Decision (AUC, n=18) |
|---|---|---|---|---|---|
| Length (longer first) | −0.06 | 0.50 [0.06, 0.81] | 0.73 | 0.56 | 0.18 [0.01, 0.40] |
| Position (earlier first) | 0.03 | −0.28 | 0.35 | 0.79 | 0.65 |
| Rule opening (EDT-026) | −0.24 | −0.05 | 0.43 | 0.58 | 0.62 |
| Gemma 3 4B · hook | −0.14 | −0.44 [−0.73, −0.01] | 0.40 | 0.29 | 0.34 |
| Gemma 3 4B · standalone | 0.07 | −0.13 | 0.50 | 0.39 | 0.49 |
| Gemma 3 4B · ending | −0.32 | −0.18 | 0.57 | 0.47 | 0.51 |
| Gemma 3 4B · worth | −0.31 | −0.26 | 0.44 | 0.21 | 0.47 |
| Qwen3 4B · hook | 0.00 | −0.12 | 0.46 | 0.44 | 0.47 |
| Qwen3 4B · standalone | 0.09 | 0.08 | 0.52 | 0.33 | 0.42 |
| Qwen3 4B · payoff | 0.03 | 0.20 | 0.64 | 0.37 | 0.36 |
| Qwen3 4B · ending | 0.01 | 0.07 | 0.46 | 0.24 [0.05, 0.46] | 0.45 |
| Qwen3 4B · worth | 0.13 | 0.19 | 0.60 | 0.37 | 0.47 |

**Cost.**
- Gemma 3 4B: 575 s for 43 clips (median 13.7 s per call, maximum 19.5 s).
- Qwen3 4B: 915 s for 43 clips (median 19.6 s per call, maximum 43.6 s).
- Shot index: 21 s and 39 MB for 16 minutes of video.

**Readings.**
- Gemma gave most clips 2 for hook (29 of 43) and 1 for standalone context (29 of 43). It describes correct Malayalam recognition output as "repetitive, nonsensical", so its ratings measure how readable the speech-recognition text is, not the clip.
- None of the scorers, old or new, has an interval on the hook label that excludes zero in the right direction.

## Sprint 33: semantic hook detection

**Reviewed.**
- Rule opening cues (EDT-026, `engine/local_discovery.py`).
- The editorial dimensions and gates (EDT-029).
- The Sprint 21 five-question local check (EDT-027): its readings overlap 6 rated clips. Gemma gave 50 to almost all of them, and Qwen 3.5 gave 70–100 to all.
- The Sprint 27–28 explainable rank (ρ 0.08 against worth).
- The Most Replayed research (EVD-035, no separation on decisions).
- The Reel Runbook ideas (EDT-033).

**Why promising clips were missed, and weak ones chosen.** The causes, all from earlier sprints' records:
- *Endings:* the owner's best find (blind clip 9, 5/5) ended mid-dialogue. The ending gate and boundary refinement (EDT-028) address this, and the refined versions were rated 5/5.
- *Context:* 3 of 5 editorial-v1 clips were not understood alone.
- *Position bias:* every early density-v1 pick came from the first 40 % (EDT-025).
- *Length:* the Paalukachal deterministic picks of 86–144 s were rejected in the owner's project.
- *Opening cues:* a word-list hook score cannot tell a strong Malayalam opening from a weak one. The owner rated hook 4–5 on openings the rules scored at −0.6.

**Experiment (EDT-043).**
- A schema-constrained five-dimension judge on installed models, with order-independent single-item prompts.
- Result: negative for both Gemma 3 4B and Qwen3 4B.
- Not promoted.
- Pairwise comparison was not run. The pointwise readings showed no signal to sharpen, and pairwise prompts multiply the calls (120 pairs for 16 clips).

## Sprint 34: story and context understanding

**Measured today.**
- **Context independence** ("understood alone", 12 yes and 4 no). No scorer separates the two groups reliably. Gemma's standalone rating scored AUC 0.50.
- **Natural completion** ("finished thought", 9 yes and 7 no). Position scores 0.79, because early clips in this vlog happen to finish. That is a property of this source, not a method.

**Not measurable with today's labels.** Curiosity gaps, question and answer, personal experience, emotional revelation, unexpected statements, setup and payoff, ending before or after a reaction, filler, and pronoun dependency. The owner's labels do not separate these. Rejection reasons were recorded for only some clips.

**Language separation.**
- Malayalam: 33 items, results above.
- English: no editorial owner label. EVL-022 is the only unseen English set, and its five clips are undecided.
- Mixed language: no item.

Do not rely only on punctuation, silence or keywords. The rule cues that do exactly this are the ones that fail here (rule opening ρ −0.24). Any replacement needs an independent signal and a label to test it on.

## Sprint 35: visual intelligence research

**Earlier, unsuccessful work that should not be repeated:**
- Local vision models' absolute interest ratings did not discriminate (EVD-030: Qwen 3.5 rated 236 of 240 windows high interest).
- Ties were broken by time, which pushed every pick early (EVD-031).
- A yes/no frame check confirmed poses and greetings as events (EVD-032).
- YAMNet labels the vlogs as Music.

**New, model-free and cheap:**
- The shot index (cuts per minute, mean shot length, motion) was computed for each decided Paalukachal clip: `storage/validation/sprint35/`.
- With development checks included (19 clips, 6 approved), cuts per minute scores AUC 0.58 [0.24, 0.89]: noise. Without them, there is 1 approved clip, so it cannot be evaluated.

**Practical next steps, none run:**
- Relative measures within one video rather than absolute ratings: change against the clip's neighbourhood, a face appearing or disappearing (YuNet is installed), and a loudness or laughter onset aligned with a cut.
- These need decided vlog clips to test against.
- A Colab notebook for larger vision-language models is **not justified yet**: there is no label set that could show it beat the cheap signals. No notebook was prepared, run or uploaded.

## Sprint 37: research and roadmap

**Caveat:** the survey below was compiled by a research agent **from model knowledge, without web verification**. Treat every licence, size and number as **unverified** until checked against the repository. No model was downloaded.

| Approach | Example (licence, size) | Malayalam | M4 cost (est.) | Integration | Evidence | Fit for the M4 |
|---|---|---|---|---|---|---|
| Open clipping pipelines | ClipsAI (MIT: topic segmentation, no scoring); FunClip (MIT: language model over a timed transcript) | no | low besides speech recognition | medium | none published against human picks | Borrow only the topic-boundary idea. Clipr already does language model over transcript |
| Multilingual sentence embeddings | multilingual-e5-small (MIT, 118M, about 470 MB); BGE-M3 (MIT, 568M, about 2.2 GB); LaBSE (Apache-2.0, 471M) | yes (claimed) | seconds per video | low (needs sentence-transformers or an ONNX export: a dependency decision) | public retrieval benchmarks only | **Best next experiment:** topic boundaries, setup and payoff similarity, features for a ranker |
| Speech emotion | emotion2vec+ base (MIT code, weights licence unverified, about 90M); SenseVoice-Small (emotion and event tags, about 234M) | language-light, untested | 2–5 min per 30 min | medium (FunASR or ONNX) | IEMOCAP-type benchmarks | Arousal signal the transcript lacks. Check the licence first |
| Moment retrieval / highlight detection | UniVTG, Moment-DETR (query-based, English CLIP) | no | 10–20 min of features | high | QVHighlights | Poor fit: needs a query, English only |
| Small vision-language models | SmolVLM2 (Apache-2.0, 0.5–2.2B); Qwen2.5-VL-3B (research licence) | weak | 5–30 min | medium–high | Video-MME | Only after the audio and text signals; repeats EVD-030 if used for absolute ratings |
| Engagement prediction | Mr.HiSum (Most Replayed-derived dataset); Clipworthy (rejected) | no | n/a | n/a | weak for podcasts or Malayalam | No credible open model; do not claim virality prediction |
| Learning from feedback | Logistic or Bradley-Terry ranker on embeddings plus audio features; SetFit-style few-shot | via embeddings | negligible | low | SetFit: about 8 labels per class on text tasks | Adapts to the owner's taste. Needs about 50 or more consistent labels and cross-validation |

## Successful and unsuccessful

| Experiment | Outcome |
|---|---|
| Evaluation framework (EVL-025) | **Built and tested**: 5 unit tests, reproducible, read-only on Studio data |
| Label consistency check (EVL-026) | **Finding:** 3 of 8 repeated decisions agree; development checks excluded |
| Local judge, Gemma 3 4B (EDT-043) | **Unsuccessful:** ratings run against the owner's, 13.7 s per clip |
| Local judge, Qwen3 4B (EDT-043) | **Unsuccessful:** no agreement with any owner label (hook ρ 0.00, worth ρ 0.19); its ending rating is worse than chance on "finished" (AUC 0.24); 19.6 s per clip |
| Visual change from the shot index (EVD-036) | **Inconclusive:** cheap (21 s), not evaluable with 1 approved clip |
| Research survey (EDT-044) | Compiled, unverified; shortlist recorded |

## Commits

- `0a5a03e`: evaluation framework, experimental judge, tests.
- The docs commit that follows it: this report, the roadmap, status and work log.

Earlier the same evening: `221fc05` (Sprint 32 closed).

**Tests:** unit 694/694. The browser suite was not run, because no editor or frontend changed.

**Artefacts** (outside Git):
- `storage/validation/sprint36/`: dataset, baselines, judge readings, scores;
- `storage/validation/sprint35/`: shot index and visual readings.

## Known limitations

- Development data only; no held-out evaluation exists.
- Small n: 16 rated clips, 18 decisions.
- Almost no English labels, and no mixed-language items.
- The 16 blind clips include overlapping versions of the same moment (clip 9 appears four times), which inflates length and worth agreement.
- Decisions across sessions are inconsistent (3 of 8 repeated pairs agree).
- Malayalam transcripts are 12 s speech-region rows, so "first 10 s" is coarse.
- The research table is unverified.

## Recommended next priorities

1. **Collect labels, not algorithms (EVL-022, EVL-026).** Owner decisions with rejection reasons on the five English EVL-022 clips, and on one fresh Malayalam vlog, through normal Studio use. Aim for 50 or more consistent editorial decisions per language before any ranker is trained. Re-run `engine.editorial_eval score` after each batch: it is the regression check for every future experiment.
2. **One embedding model, with an approval decision (EDT-044).** multilingual-e5-small, about 470 MB and MIT-licensed, for topic boundaries and setup/payoff similarity. It needs a recorded model and dependency decision first.
3. **Length guidance as a hypothesis to test, not a rule (EDT-045).** The owner rejected every clip of 86–144 s and rated 45–70 s clips highest. Check this on the next decisions before changing any default.
4. **Do not repeat** absolute ratings from small local language or vision models, or keyword hook scores, without a new signal.
