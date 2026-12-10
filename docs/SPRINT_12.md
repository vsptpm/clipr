# Sprint 12 · Multimodal editorial intelligence

December 10, 2026 · MacBook Air M4, 16 GB · EDT-013, EDT-006, EDT-009, EDT-010, EDT-012, EDT-015, EDT-016, EDT-017, EDT-018, EVD-027, EVD-028, EVD-029, EVD-030, EVD-031, EVD-032, EVD-033, LNG-003, TST-009 · No Gemini request, no Oracle or Instabox change, no production default changed.

The owner's brief called this "Sprint 11: Multimodal editorial intelligence". It is recorded as sprint 12 because sprint 11 already exists. Evidence is under `storage/validation/sprint12/`, outside Git.

**Approved by the owner:**
- an idle Studio restart, so EDT-015 is fully live;
- `gemma3:4b-it-q4_K_M` for a controlled Malayalam evaluation;
- `qwen3.5:2b-q4_K_M` for a controlled visual evaluation;
- YAMNet for local audio events;
- provenance, hash and licence checks first, and one model loaded at a time.

**Later instructions the same day:**
- Separate podcast and vlog editorial policies.
- Record the first Malayalam result as invalid.
- Compare vision budgets of 100, 50, 25 and 10%.
- Record the visual negative findings.
- Shorten the queue for the December 14 personal MVP release.
- Close the broad benchmarking phase and write a release-critical plan (see [RELEASE_CRITICAL_PLAN.md](RELEASE_CRITICAL_PLAN.md)).

**How to read the results.** Nothing here is an independent human rating. "AI reading" means the developer agent's own reading (Claude, the AI assistant doing this work). The full vision survey and the saved Gemini answers are comparison baselines, not ground truth. The Paalukachal boil-over (862–880 s) is a development diagnostic. It was never given to any discovery step and was read only for scoring afterwards.

## Approved artifacts (outside Git, verified before use)

| Artifact | Pin | Size | Licence |
| --- | --- | ---: | --- |
| `gemma3:4b-it-q4_K_M` (Ollama registry) | model `f06e91e1…`, projector `7a50f960…`, config needs Ollama ≥ 0.30.0 | 3,350,272,403 B | Gemma Terms of Use (layer `dd084c7d…` read) |
| `qwen3.5:2b-q4_K_M` (Ollama registry) | model `20cb277f…`, projector `5ddf560e…`; template `{{ .Prompt }}`, needs `think:false` | 1,945,781,358 B | Apache-2.0 (layer `50cbab8a…`) |
| YAMNet ONNX fp16 | `audiojs/yamnet` rev `32997c94…`, SHA-256 `0a1f3b05…5688`; class map from `tensorflow/models` `dfffd623…`, SHA-256 `cdf24d19…6df2` | 7.5 MB | Apache-2.0 |

Every layer was checked against its full SHA-256 with `local_selector.verify(check_hashes=True)` before each run.

Both new Ollama models are listed in `local_selector.EVALUATION_ONLY`, so they are blocked from production:
- Studio reports them "approved for evaluation only".
- The highlight route and the moments CLI refuse them.

## Activation (approved idle restart)

These steps ran in order:
1. Checked that the queue was idle.
2. Sent SIGTERM; Studio stopped in 2 s.
3. Took a snapshot while stopped: `activation/studio-before.sqlite3`, integrity ok.
4. Restarted Studio.

Health checks passed and all 8 tables matched the snapshot. A local job on the Malayalam Singapore project is now refused live with 409: "approved for English transcripts only; this project is set to Malayalam". EDT-015 is live verified.

## Phase 1 · English editorial pipeline v2 (EDT-013, EDT-006, EDT-009, EDT-010, EDT-012)

`engine/moments.py` (experimental, opt-in, CLI only) splits the work into four stages:

1. **Discovery.** Seeds from saved answers, widened by 30 s before and 45 s after, merged, up to 150 s. Not fitted to 60 s.
2. **Narrative construction.** The model gives each sentence a role and names the opening and the payoff. Clipr then builds one of three things: a continuous clip, a story of whole sentences, or a refusal ("cannot fit in 60 s without losing meaning").
3. **Editorial verification.** Closed-list properties: standalone opening, missing reference, hook, continuity, payoff, topic drift and unnecessary content. Rule checks run alongside and can veto the model.
4. **Ranking.** Deterministic, from the properties: no number from the model. Only complete clips are recommended. Near-duplicates are dropped by semantic likeness ≥ 0.45 or 50% overlap.

Every model call is a stage-store entry, so runs can be cancelled, resumed and reused.

**Setup:** NASA 418 transcript, 28 passages built from the 36 saved local candidates plus the Gemini nominations. Qwen3-4B-2507, context 4,096, temperature 0.

| Arm | Clips | Complete (AI reading) | Notes |
| --- | ---: | --- | --- |
| Before: live Studio local selector (sprint 11) | 5 | 1 of 5 | every score 98; 3 flagged openings |
| Gemini arm A (saved Dec 6) | 8 | not re-read | 31–55 s |
| Gemini arm B (saved Dec 6) | 8 | payoff held in 7 of 8 annotated moments | 80–150 s, over the limit |
| No model, v1 | 5 | 0 complete, 1 partial, 4 incomplete | rule flags 0, so rules alone miss the faults |
| Local model, v1 | 1 | 1 of 1 | 18 of 28 refused, 9 held back |
| Local model, v2 | 2 | 1 complete, 1 nearly complete | 6 refused, 20 held back |

- **v1 run:** 522 s, 38 calls, 24,030 prompt and 9,632 output tokens. Peak 3.29 GB resident and 0.80 GB footprint, min. available 3.78 GB, no swap added (2.8 GB already in use), pressure normal.
- **v2 run:** 103 s, because the 28 construction answers were reused. 16 new verification calls, 7,671 prompt and 2,475 output tokens. Peak 3.27 GB resident and 0.77 GB footprint, no swap added.
- **v2 changes:**
  - **Story core:** opening, payoff and the one insight nearest before the payoff. Only core sentences that lean back pull in one earlier sentence.
  - **Disclosure:** this change was made after seeing v1 refuse 18 of 28 on NASA, so it is tuned on this source.
- **v2 picks (AI reading):**
  - **1248–1296 s, continuous, 48 s, "the hidden danger of the shuttle's design":** complete.
  - **1378–1466 s, a 3-cut story of 58 s, "turnaround: vision against reality":** the payoff lands. But the second cut opens "It is surrounded by scaffolding" without saying what "it" is (an image described earlier).
- **Against the target:** short of "at least 3 of 5 complete", and only a small improvement over 1 of 5. Every reference and timestamp is valid. No clip was fabricated.
- **Why so few:** the verifier now holds back most clips: 20 of 22 constructed, mostly "payoff partial" and "does not read as one thread". Whether it is too strict or right is unknown without a human reviewer (EDT-018).

## Phase 2 · Malayalam editorial models (EDT-013 stage 2, LNG-002, LNG-003)

**Source:** the owner's Paalukachal vlog, its raw Sherpa transcript, 14 passages of about 75 s. The production English-only guard is unchanged: the evaluation calls the stages directly.

### First run: the clip results are invalid

Both models refused every passage, but the cause was the pipeline, not the models. **This zero-clip result is invalid for comparing editorial models.**
- **No punctuation (EDT-017).** Sherpa writes none, so the sentence helpers treated the whole transcript as one sentence. Every clip was widened past its passage and refused.
- **Podcast policy (EDT-016).** The story assembler required a spoken "insight", which vlog passages rarely have.

The comprehension, hallucination and resource measurements are still valid and kept (`malayalam/paalukachal-eval.json`):

| | Qwen3-4B-2507 | Gemma 3 4B |
| --- | --- | --- |
| Time for 14 passages (gloss + construct + verify) | 616 s | 415 s |
| Calls; prompt / output tokens; largest prompt | 28; 35,123 / 7,770; 1,656 | 26; 13,200 / 7,213; 654 |
| Median gloss call | 25.2 s | 20.8 s |
| Peak resident / footprint; min. available | 3.33 / 0.80 GB; 3.88 GB | 4.10 / 1.61 GB; 3.78 GB |
| Swap added; pressure | none; normal | none; normal |
| Gloss failures | 0 | 2 of 14, "token repeat limit reached" (LNG-003) |
| Comprehension (AI reading) | gist right; invents details | gist right; more accurate |
| Hallucinations seen (AI reading) | "19th floor" for ninth; sugar (പഞ്ചസാര) as "a spice mixture"; milk (പാൽ) as "palm"; Dani as "Danish" | twice listed Malayalam words as English words; "grandfather" uncertain |

- **Construction on raw text.** Asked to build a clip from the raw Malayalam, Gemma called 11 of 14 passages "fragmented and nonsensical", twice saying it did not recognise the language. Yet it glossed the same text reasonably.
- **Corrected transcripts.** The comparison of raw against corrected Sherpa transcripts is blocked: the owner's reference excerpts are still blank (CAP-012).

### Corrected rerun: Gemma, vlog policy, no summaries

This run is reduced to Gemma on Paalukachal, as the owner asked: `malayalam/paalukachal-vlog-gemma.json`.

**Cost:** 427 s, 38 calls, 21,750 prompt and 9,103 output tokens (largest prompt 798). Peak 4.16 GB resident and 1.69 GB footprint, min. available 3.27 GB, no swap added, pressure normal.

**Construction now works:** 12 of 14 passages became clips, 7 stories and 5 continuous, all 31–60 s, every one grounded on real rows. Two were refused:
- p13 was "under the 15 s minimum". This passage holds the boil-over, which the model read as a 12 s "New House Reveal".
- p14 was "no complete moment".

**None passes verification: 0 complete.** Gemma's verifier, seeing only the raw Sherpa text, flagged:

| Fault | Clips (of 12) |
| --- | ---: |
| "Does not read as one thread" | 12 |
| Payoff missing | 10 |
| Payoff partial | 2 |
| Leans on something never introduced | 1 |

Its reasons name the transcript itself: "riddled with recognition errors", "jumps abruptly".

**Reading (AI):**
- The bottleneck has moved from construction to verification.
- A vlog payoff is often visual, and a transcript-only verifier cannot see it.
- Raw Sherpa text is too broken for a 4B model to judge continuity.

**Summary-assisted arm not run.**
- **What it is:** `--arms aided` is implemented and smoke-tested. Generated summaries are labelled UNVERIFIED in the request, never stored as evidence, and every reference stays a transcript row ID.
- **Why not run:** it changes only construction, and construction is no longer the bottleneck, so the plain result shows no need it could meet.
- **What would help:** verification with visual evidence, or with a corrected transcript.

**Repetition aborts (LNG-003).** They recurred on the same two glosses, p02 and p09. The new diagnostics show the pattern: after a closing curly quote, Gemma emits a long run of non-breaking spaces (U+00A0) until Ollama's repeat limit stops it. This is a lead for the deferred probe, not a fix.

## Phase 3 · Common evidence and speech-independent candidates (EVD-029)

`engine/evidence.py` holds every kind of evidence in one form:
- **Kinds:** `row`, `shot`, `frame`, `visual` and `audio`.
- **Stable IDs:** for example `frame:000012.500`, `audio:boiling:000612.346-000615.000`, `row:r00012`, `shot:0042`.
- **Origin:** every item records where it came from, and `reviewed` is false unless a person reviewed it.

`evidence.to_clip` builds a clip with `transcriptRows=None`, the evidence list and the event time.

- **Unit tests:** Studio's `record_candidates` accepts such a clip, with no captions invented.
- **Unified plan:** `engine/unified.py` adds visual clips that do not overlap speech, and attaches audio hints only to clips they overlap.
- **Where the clips go:** the existing timeline, validation, editing and export code.

**Status:**
- A speech-independent candidate is generated end to end in unit tests, from evidence objects.
- On real footage no visual event was confirmed in a usable place (Phase 4), so no real silent highlight came out of autonomous discovery.

## Phase 4 · Local vision (EVD-027)

**Image input.** It works on the installed Ollama 0.40.21. A 2×2 grid of labelled frames costs 655 prompt tokens, against 319 for a blank image.

**Setup.** Paalukachal, 958 s, 240 windows of 4 s:
1. **Survey:** a 2×2 grid per window, asked for activity, objects, people, change, event, interest and a state question with its opposite.
2. **Nomination:** up to 12 windows.
3. **Verification:** 5 frames around each nominated window, each frame asked both polarities.

| | Qwen 3.5 2B | Gemma 3 4B |
| --- | --- | --- |
| Total time | 1,281 s (survey 1,195, verify 86) | 3,474 s (survey 2,809, verify 665) |
| Per source minute | ≈ 80 s | ≈ 218 s |
| Median survey call | 4.6 s | 11.0 s |
| Calls; prompt / output tokens | 360; 185,730 / 31,678 | 360; 161,075 / 29,524 |
| Peak resident / footprint | 2.38 / 1.11 GB (min. available 4.56 GB) | 3.80 / 1.47 GB (min. available 2.75 GB) |
| Swap added; pressure | none; normal | none; normal |
| Change none / minor / notable | 240 / 0 / 0 | 1 / 146 / 93 |
| Interest high | 236 of 240 | 181 of 240 |
| Nominated | 12, all in 0–106 s | 12, all in 4–76 s |
| "Confirmed" by verification | 5: posing, greeting, waving, talking | 0: mostly "unclear" |
| Boil-over found autonomously | no | no |

**Negative findings, recorded as the owner asked:**
1. **Saturated interest (EVD-030).** Qwen rated 236 of 240 windows high and Gemma 181. Interest separates nothing.
2. **No state-change discrimination (EVD-030).** Qwen reported "no change" in all 240 windows. Gemma reported a change in 239 of 240 windows, so its answers carry no signal either.
3. **Earliest-window nomination bias (EVD-031).** When the survey does not separate windows, nomination takes the earliest flagged ones. All 24 nominations fell in the first 106 s, so no late window was ever verified.
4. **Trivial verification false positives (EVD-032).** Qwen's 5 confirmations are posing, greeting and waving: a pose is a "change" between frames. Gemma confirmed nothing.
5. **Missed milk boil-over.** Neither model nominated or confirmed it.
   - What the survey said inside 862–880 s (AI reading against the frames): Qwen said "cooking" and "pot on stove", and "clapping" at 876 s. That was right, but it never mentioned the milk rising. Gemma said "white liquid" being poured, "water boiling" at 868 s and "applause" at 876 s, and flagged 864, 872 and 876 s as notable.
   - The frames at 876 s show the milk foaming over the rim, then people clapping.
6. **Hallucinations (AI reading).** Qwen listed "car" 77 times across the survey and gave its blank probe image high interest. Gemma reported "prayer gesture" for the clapping, "wine bottles" for green vases and "hair styling" at 880 s.

**Cost:** a full local survey of a 16-minute vlog takes 21 minutes with Qwen 3.5 and 58 minutes with Gemma 3.

**Singapore (unseen source):** cancelled at 13:11 for the release, by stopping its private model server so the script saved what it had.
- **Saved:** 55 answered windows, covering 0–220 s of 841 s (347 s, 38,225 prompt tokens). The other windows are recorded as failures, and grids up to the stop are on disk.
- **Same pattern:** change "none" in 54 of 55 windows, interest high in 52.
- **Limit:** the benchmark has no resume mode, so finishing it later needs one that skips answered windows (EVD-033).

Cached for offline ranking experiments, so the 720 Paalukachal calls need not be repeated:
- every survey answer and verification state, in `visual/paalukachal-qwen35.json` and `visual/paalukachal-gemma3.json`;
- Qwen's 240 grids, in `visual/frames-paalukachal/`.

## Phase 5 · Local audio events (YAMNet, EVD-030)

| | Paalukachal (958 s) | Singapore (841 s) |
| --- | --- | --- |
| Time | 3.2 s (decode 0.5, inference 2.5) | 3.0 s |
| Peak resident / footprint | 1.38 / 1.30 GB | 1.24 / 1.16 GB |
| Events (gap 0) | 87: Music 82, Baby cry 2, Crying 2, Alarm 1 | 173: Music 171, Liquid 1, Pour 1 |

- **No boiling, sizzle or steam** above threshold anywhere. Inside 860–880 s those classes score 0.000. Clapping peaks at 0.009, which ranks 3rd of the 1,994 patches: a hindsight observation, not used to tune anything.
- **Music dominates both vlogs** (background music), so audio nominates almost nothing else.
- **Memory:** the whole waveform is held in float64, so the peak is 1.3 GB for 16 minutes. That is technical debt.

**Verdict:** a nomination signal at best on these sources. It missed the quiet event.

## Phase 4–5 · Reduced vision budgets (cached replay, no model call)

`tests/vision_budget_eval.py` replays the saved surveys. Each window is an independent request at temperature 0, so a smaller plan gets the same answers for the windows it asks about.
- **Events:** the full survey's own flagged windows (an event plus notable change or high interest), with consecutive ones joined. They are a baseline, not ground truth. Quiet means no non-speech audio event nearby; late means the last third.
- **Strategies:**
  - **uniform:** evenly spaced windows.
  - **cues:** windows ranked by shot boundaries and non-speech YAMNet events, with ties spread evenly.
  - **hybrid:** half uniform, half cues.
- **A bug in my first version.** It broke ties by time and so re-created the earliest-window bias, with 0 late events kept. That output is kept as `*-budget-tiebyorder.json`.

Event recall (Qwen 3.5: 44 events, 42 quiet, 13 late · Gemma 3: 42 events, 39 quiet, 15 late):

| Budget | Calls | Qwen uniform / cues / hybrid | Qwen late (uniform) | Gemma uniform / cues / hybrid | Gemma late (uniform) | Est. survey time Qwen / Gemma |
| ---: | ---: | --- | --- | --- | --- | --- |
| 100% | 240 | 44 | 13/13 | 42 | 15/15 | 1,117 / 2,729 s |
| 50% | 120 | 31 / 27 / 27 | 7/13 | 40 / 33 / 38 | 14/15 | 559 / 1,365 s |
| 25% | 60 | 17 / 16 / 13 | 5/13 | 24 / 26 / 25 | 9/15 | 279 / 682 s |
| 10% | 24 | 6 / 6 / 7 | 1/13 | 20 / 13 / 11 | 7/15 | 112 / 273 s |

- **Quiet-event recall:** follows overall recall closely, because almost every event is quiet. Audio found nothing but music.
- **Missed events:** listed by ID, time, description, quiet and late in `visual/paalukachal-*-budget.json`.
- **False positives:** among nominations, the ones the full run's verification did not confirm are reported per plan. Against human truth they are unknown.
- **The reviewed boil-over** is reported as one line only: no plan nominates it at any budget except Gemma at 10% uniform, where its nominations happen to land inside it.

**Conclusion:**
- **Cheap cues do not reduce vision cost here without losing events.** In handheld footage, 173 of 240 windows contain a shot boundary, and the audio is background music.
- **Uniform sampling is as good or better.** Recall falls roughly in step with the budget, except where events span several windows.
- **Cutting windows does not fix the real fault.** Ranking and nomination are, and they cost nothing to replay.

## Phase 6 · Unified pipeline (experimental)

`engine/unified.plan` puts speech stories and clips, visual-only clips and audio hints into one Studio-shaped plan. It records each clip's route and counts. A unit test shows Studio accepting the plan.

It is opt-in and not wired into Studio jobs. The pieces it would rely on already exist in the stage store and the local runtime: progress, cancellation, resume and caching.

## Policy separation (EDT-016) and punctuation (EDT-017)

**Policies.** `engine/moments.POLICIES` keeps two editorial policies over the same evidence, assembly and rendering code:
- **`podcast`:** the original. Its requests are byte-for-byte unchanged, so saved answers stay valid, and a story still needs a hook, an insight and a payoff.
- **`vlog`:**
  - roles hook, context, action, state change, reaction, humour, reveal, emotion, visual payoff, payoff, redundant, aside and outside;
  - a story only needs an opening and a payoff, with no spoken insight required;
  - a vlog-specific construction prompt and verification prompt;
  - no "new question after the payoff" rule.

`narrative.assemble` takes an optional `required` list. `--policy vlog` is available on the moments CLI and the Malayalam evaluation.

**Punctuation.** `narrative.punctuated(rows)` is false when fewer than 20% of rows end a sentence. Then each row, one speech-gated Sherpa segment, is the smallest unit. Punctuated English transcripts behave as before (unit tests). In the moments pipeline only, the "ends without closing punctuation" flag is ignored for unpunctuated transcripts. The production highlights code is unchanged.

## Deferred (owner, December 10, to focus on the December 14 release)

- The rest of the Singapore vision survey (needs a resume mode, EVD-033).
- The Gemma repetition probe (`tests/gemma_repeat_probe.py`, written, not run).
  - What exists: `local_selector.chat` now records the text the model was repeating when it aborts, and accepts sampling overrides for research only.
- The Qwen Malayalam rerun under the vlog policy, both vlogs on Singapore, and the summary-assisted arm unless needed.
- Remaining model and source comparisons, and the raw against corrected transcript comparison (blocked on the owner's references).

**Future investigation, recorded and not built** (owner, after the Qwen vision results):
- concrete observable facts instead of subjective interest scores;
- explicit comparison of before and after frames;
- action descriptions backed by evidence;
- temporal diversity in nominations;
- audio-assisted discovery;
- pairwise candidate comparison;
- stronger editorial verification.

## Tests

- **Backend:** 417 of 417 pass (`python -m unittest discover -s tests`, 54 s).
  - New tests: moments 12, evidence 5, local evidence 8, unified 2, policy and punctuation 5 of the moments total, approved-model and language-refusal tests in `test_local_selector`, and the reviewed-origin test.
  - The first attempt ran without FFmpeg on the shell's PATH and 18 media tests failed to start. With `/opt/homebrew/opt/ffmpeg-full/bin` on PATH, as Studio's launcher sets it, all pass. That is an environment fact, not a regression.
- **Browser:** 156 of 156 checks across 11 suites (provider 6, download 3, language 4, smoke 6, timeline 14, history 33, shortcuts 29, captions 11, workspace 26, export 13, transcript 11).
  - Captions, framing paths and export show no regression.
  - TST-009 did not recur in this run. Its new diagnostics will capture the media state if it does.
- **Frontend:** unchanged this sprint, so TypeScript was not rerun.

## Provider usage

No Gemini request. No remote model call. Every model ran on the private local Ollama child, with no remote socket.
