# Sprint 11 · Provider-independent intelligence

December 9, 2026 (evening) · MacBook Air M4, 16 GB · EDT-013, EDT-014, CAP-012, LNG-001, LNG-002, EVD-027, EVD-028, INF-011, INF-012, INF-013 · No Gemini request, no Oracle or Instabox change, no Studio restart.

The owner accepted sprint 10's results and approved the following:
- the 2.69 GB English selector experiment, after verification;
- Whisper Small for English on the Mac;
- switching the GitHub remote to SSH;
- continued research.

Automatic people framing stays opt-in. No other model was downloaded. Everything below is a development measurement. **No result here is an independent human rating.**

## Approved artifacts (outside Git, verified)

| Artifact | Pin | Size | Licence | Check |
| --- | --- | ---: | --- | --- |
| Ollama runtime `ollama-darwin.tgz` v0.40.21 | SHA-256 `f6eb3742…12ac` = GitHub release digest | 191,122,583 B (593 MB unpacked) | MIT | hash match; notarised Developer ID (team 3MU9H2V9Y9) |
| `qwen3:4b-instruct-2507-q4_K_M` | model layer `sha256:85e4a5b7…4b18b9`, 5 layers | 2,497,293,803 B | Apache-2.0 (licence layer read) | every layer SHA-256 checked by `local_selector.verify(check_hashes=True)` |
| `Systran/faster-whisper-small` | revision `536b0662`, `model.bin` SHA-256 `3e305921…d671` (as documented) | 486,212,371 B in 4 files | MIT | LFS SHA-256 and Git blob IDs match |

Getting them was slow:
- **Ollama runtime.** GitHub's asset host and PyPI timed out for about 20 minutes; the runtime tarball came on a later retry.
- **Model.** Cloudflare R2 stalled single connections, so the layer was fetched in 12 parallel byte ranges from the registry and verified afterwards.
- **What was not used.** No `ollama pull` and no Homebrew.

The GitHub remote is now `git@github.com:vsptpm/clipr.git`.

## Phase 1 · Local editorial selector

What was built:
- `engine/local_selector.py`: the private Ollama runtime, a schema closed to the offered candidate IDs, streamed progress and cancellation, token-measured windows, and model verification without any pull.
- `highlights.py` additions:
  - `window_rules`, a progress hook and an origin `kind`;
  - `narrativeFlags` on every recommendation;
  - `--local` and `--deterministic` options on `python -m engine highlights`.
- Setup and use: [LOCAL_SELECTOR.md](LOCAL_SELECTOR.md).

### Benchmark on NASA HWHAP 418

Setup: 499 rows, 65.6 min, music excluded. The local arm used 4,096 context, temperature 0 and seed 7. The Gemini arms are the saved December 6 answers.

| | Gemini arm A (saved) | Gemini arm B (saved) | No-model rule, 60 s | **Local Qwen3-4B, 60 s** | Local Qwen3-4B, 90 s |
| --- | --- | --- | --- | --- | --- |
| Windows read first time | 2 of 3 (one 503) | 3 of 3 | 9 of 9 | **9 of 9** | 11 of 11 |
| Valid candidates (accepted / nominated) | 8 / 8 | 0 of 9 inside 15–60 s | 36 / 36 | **36 / 36, 0 refused** | 44 / 44 |
| Recommendations | 5 (+3) | 0 usable | 5 | 5 | 5 |
| Lengths | 31–55 s | 80–150 s | 15–18 s | 15–59 s | 17–88 s |
| Flagged by the narrative rule | 1 of 8 | 1 of 8 | 0 of 5 | 3 of 5 | 2 of 5 |
| Developer-annotated moments touched / payoff held | 3 / 1 | 8 / 7 | 0 / 0 | 2 / 1 | 3 / 2 |
| Agrees with a Gemini pick (≥50% overlap) | — | — | 1 of 5 | 2 of 5 | 3 of 5 |
| Highest / mean word likeness between picks | 0.20 / 0.05 | 0.18 / 0.10 | 0.07 / 0.01 | 0.05 / 0.02 | 0.06 / 0.03 |
| Picks by third | 3, 3, 2 | 2, 3, 3 | 2, 2, 1 | 2, 0, 3 | 2, 2, 1 |
| Endings | six of eight "+4" | — | "+1"/"+2" | +0, +5, +5, +8, +10 | +1 to +8 |
| Time | 12.3 and 6.7 s per request (cloud) | 27.0, 2.2, 1.8 s | 0.1 s | **266 s total, median 29.4 s per window**, cold load 0.52 s | 352 s, median 32.4 s |
| Prompt / output tokens per window | 22,513 / 666 total | 27,811 / 884 | — | 2,733–3,316 / 330–397 | 2,554–3,335 / 336–410 |
| Duplicates removed | — | 1 | 2 | 7 | 11 |
| Resume (second run, same store) | — | — | 0 made, 9 reused | 0 made, 9 reused, same picks | 0 made, 11 reused |

**Contract.** Every acceptance criterion for the contract was met:
- 100% of windows answered schema-valid JSON on the first attempt, and every accepted ID had been offered.
- Prompts are counted before sending; the estimate is within 27 tokens of Ollama's own count.
- Cancellation 20 s into a run stopped it within **0.51 s**, and the runtime process was gone.
- No socket other than loopback was opened by the runtime during any run.

**Selection quality.** Developer reading only:
- Two of the five local picks read as complete (the Columbia debris cause, the search line).
- "The Apollo 11 Alarms That Changed History" carries a title that the clip does not match: after one sentence on the alarms it becomes a job-interview story.
- "The Threat of Hubris" stops after Apollo 1, before Challenger and Columbia.
- "Intuition in Crisis" starts in the middle of a reason and ends inside the host's next question.
- **Every local recommendation was scored 98 (one 97), so the model's own score does not rank anything.** Order then falls to window rank and position.
- Gemini arm A read 3 of 8 complete on December 6.

None of this is an adoption claim. The clips have not been rated by anyone independent.

**Memory: the first run failed the resource criterion. The cause was found and fixed.**
- With Ollama's defaults, the `llama-server` footprint reached **4.9 GB** (60 s run) and **5.7 GB** (90 s run). Swap grew by 3.1 GB and 1.2 GB, and memory pressure reached *warning*. Resident size read only 3.6 GB, which confirms that RSS misses Metal memory.
- Ollama's own log accounts for about 3.4 GB: weights 2.68 GB, KV 576 MiB, compute buffers 106 MiB.
- The rest is llama-server's host-memory **prompt cache** (8 GiB limit by default), which keeps every finished window.
- `LLAMA_ARG_CACHE_RAM=0` turns it off; Ollama passes it through to the runner, and its log confirmed "prompt cache is disabled".
- With the cache off, both runs gave identical picks, all windows read and 100% valid. Results:
  - **Peak resident 3.18 GB**, mostly the memory-mapped weights. Peak footprint 0.75 GB.
  - Lowest available memory 4.6–4.8 GB, no swap growth, pressure normal, no remote socket.
  - Cancellation stopped the run in 0.97 s.
- **Speed in that rerun:**
  - 60 s budget: 327 s, median 40.6 s per window. The first run took 266 s (median 29.4 s).
  - 90 s budget: 366 s, median 30.9 s.
  - The slowdown came after about 25 minutes of continuous inference on the fanless Air. Thermal throttling is plausible but was not measured.
  - The 65-minute episode stays under the 10-minute end-to-end criterion (4.4–6.1 min). The 30 s median per window was met in one of four runs and missed narrowly or clearly in the others.

## Phase 2 · Malayalam recognition

All runs used the owner's authorised vlog (not EVL-006). Details are in [BENCHMARKS.md](BENCHMARKS.md#sprint-11--malayalam-recognition-idle-writes-and-concurrent-memory--december-9-2026).

- **The 16 s figure holds.** With nothing reused, the run took 17.6 s end to end (0.018× real time). That includes probe, hash, decode (0.48 s), speech gate (1.43 s), worker start (0.30 s) and recognition (13.1 s).
- **Memory and speech share.** Peak footprint was 1.55 GB, with no swap growth. Speech is 86.5% of the audio. A cache hit takes 0.086 s.
- **Silence hallucinations.** Through the gate, 0 characters were emitted on 60 s each of silence, pink noise, white noise and a tone. With the gate bypassed, every window yields a short invented fragment.
- **Code switching.**
  - Whisper Small language ID routed only 3 regions (4.9 s) to English. 24 regions (46 s) were uncertain, mostly shorter than 1.5 s.
  - English mainly appears as loanwords inside Malayalam sentences, and Sherpa writes all of it in Malayalam script (0 Latin characters).
  - A span-level router would gain little on this vlog. Language ID costs 97.8 s, about 5× the recognition time.
  - The caption convention for loanwords is LNG-002, an owner decision.
- **Reference workflow.** `tests/reference_transcript.py prepare` cut three one-minute excerpts at 20%, 50% and 80% (by position, not content) with audio, into `storage/validation/reference/vlog-730ee996/`.
  - The owner types what is said under each `@` line.
  - `score` then reports CER, WER and per-script counts. The default blank mode avoids anchoring to the recogniser's text.
  - Scoring was tested on a synthetic edit only; **no reference exists yet.**
- **Captions stay segment-level.** No word timing is claimed.

## Phase 3 · Malayalam editorial model (research)

Full report: [MALAYALAM_EDITORIAL_MODELS.md](MALAYALAM_EDITORIAL_MODELS.md).

**Recommended for approval: `gemma3:4b-it-q4_K_M`.**
- Model layer `sha256:f06e91e1…e667e1`, 3,350,272,259 B including an 851 MB vision projector.
- Licence: Gemma Terms of Use, which is not open source and needs a recorded decision.
- It is the only compact candidate with an independent Malayalam-specific instruction-following score (IndicIFEval 56.7 against Qwen3-4B 48.0).
- It has no thinking mode.

**Runner-up: `qwen3.5:4b-q4_K_M`.** 3,324,173,757 B, Apache-2.0, thinks by default.

**What no source shows:**
- Malayalam editorial ability for any compact model;
- any code-mixed or romanised result.

Tokenizer efficiency was one input, not the decision. Two cautions apply to the run that follows:
- Gemma at 8k is marginal against the 4 GiB ceiling unless the projector stays unloaded.
- Today's prompt-cache finding means it must run with the cache off.

## Phase 4 · Local visual evidence (design)

Full design: [LOCAL_VISUAL_EVIDENCE.md](LOCAL_VISUAL_EVIDENCE.md), recorded as EVD-027.

The pipeline:
- shot-index windows, with frames labelled with source times;
- YAMNet audio-event hints that order the work but never skip a window;
- a survey of every window, including the last third and quiet stretches;
- paired yes/no action checks with control windows;
- splitting each description into claims and verifying each.

Proposed first approval:
- `mlx-community/Qwen3.5-2B-4bit` (1,749,081,927 B, Apache-2.0) with `mlx-vlm` 0.8.4 (MIT);
- `audiojs/yamnet` fp16 ONNX (7,495,175 B, Apache-2.0 weights) on the existing `onnxruntime`.

Other findings and limits:
- A latent defect was found: EVD-028, where non-`model` origins count as reviewed.
- Nothing was downloaded, and no speed was measured.
- Independent evaluation needs EVL-014's vlog fixtures.

## Phase 5 · Resources and restarts

- **Killed render (December 9, 20:04:31, 13 s into a group-framing render).**
  - No JetsamEvent report was written. macOS wrote one for a memory kill on December 7, so this was most likely not a system memory kill.
  - The unified log is not readable from this shell, so the cause is still unexplained.
  - The same render alone peaks at 282 MB footprint.
- **Idle worker writes (INF-011, found this sprint).**
  - macOS raised a disk-writes diagnostic against the Studio worker: 110 KB/s of logical writes while idle.
  - Cause: a new SQLite connection twice a second, which recreated the WAL files at about 48 KB per poll.
  - Fix: a kept read connection checks the queue (246 B per poll), and the worker claims only when a job is ready. It goes live at the next approved restart.
- **Restart tool (INF-012).**
  - `python -m studio.backup check|snapshot|compare` reads only and never takes the write lock.
  - Tested while another connection held the lock and while writers ran.
  - On the live database: integrity ok, 8 of 8 tables matched.
- **Scheduling (INF-013).** The local selector now:
  - takes a cross-process heavy-model slot, so two local model stages never overlap;
  - refuses to start below 3,800 MB of available memory (`CLIPR_LOCAL_SELECTOR_MIN_AVAILABLE_MB`).
  - Sherpa and renders are not yet in the slot.
- **Memory, with the prompt cache off.** Each workload on its own stage store, so nothing was reused.

| Scenario | Wall | Peak resident | Peak footprint | Lowest available | Swap | Pressure |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Sherpa transcript alone | 17.5 s | 1,413 MB | 1,485 MB | 4,467 MB | 0 | normal |
| Render alone | 14.0 s | 312 MB | 282 MB | 4,997 MB | 0 | normal |
| Local selector alone (NASA, 9 windows) | 233.1 s | 3,343 MB | 828 MB | 4,888 MB | 0 | normal |
| **All three at once** | 266.4 s | 4,904 MB | 2,616 MB | 4,717 MB | 0 | normal |

- **What concurrency costs.** All three together fit without swap. Contention more than doubles the time of the others: Sherpa 17.5 → 39.2 s, render 14.0 → 28.7 s.
- **Why the slot is still right.** Serialising heavy model stages is justified by time and by the thin margin with Studio, browsers and an editor open, not by an observed failure.
- **How the combined test ran.** The admission floor was set to 0 for this test, and the watchdog never had to act.

## Tests

- **Backend:** 382 of 382 tests pass (December 9, 23:50). New: 18 in `test_local_selector`, 6 in `test_worker_idle` and 4 in `test_studio_backup`.
- **Browser export suite:** not run in this sprint. The worker loop changed (INF-011), so it runs first when work resumes.
- **TypeScript:** unchanged.
- **Provider usage:** none. No Gemini call was made, and Studio's provider ledger was not touched.

## Next

Owner decisions:
1. Gemma 3 4B download and licence.
2. The vision and audio-event models for EVD-027.
3. An idle Studio restart, so that INF-011 goes live.
4. Writing the three reference excerpts.

Next unblocked engineering task: EDT-014 (the selector in Studio jobs), behind the heavy-model slot. Done December 10, see below.

## December 10: EDT-014

- **Browser export suite** on the sprint 11 tree: 13 of 13 pass, sandbox provider usage none.
- **Built:** a `selector` field on Studio's transcript-highlight job (`gemini` default, `local`, `deterministic`); `localSelector` in `/api/status`; a 409 refusal when the local model is not configured or fails verification; worker command `--local`/`--deterministic` ahead of saved answers, with provider gates skipped; `selectionSource` and narrative flags on each clip; the editor menu item (shown only when ready), job titles, retry gating and the clip source tag.
- **Tests:** 386 of 386 backend tests (4 new in `test_studio_local_selector`: status, refusal when unavailable, a real rule-based job end to end with labels, and the local route using `--local` and never `--live`). Browser transcript 11 of 11, including a new check that locally chosen highlights are labelled; export 13 of 13. `npx tsc --noEmit` clean.
- **Not done:** a Studio run with the real model. Progress, cancel within 5 s and resume are measured from the CLI only (cancel 0.51–0.97 s, resume 0 requests). It needs the approved restart and `CLIPR_LOCAL_SELECTOR_MODEL` in `.env`.
- **Provider usage:** none before or after. Studio was not restarted.

### Approved activation, December 10

Approved restart, December 10: queue idle, graceful stop, snapshot, restart; API, web and worker healthy, `localSelector.ready=true`, 8 of 8 tables unchanged. INF-011 live: idle worker 956 B/s logical writes, from about 110 KB/s. No local job run: Studio has no English project, and the selector does not yet refuse other languages (EDT-015). Evidence: `storage/validation/sprint11/activation/`.

## December 10: live local selector run

Approved by the owner: the EDT-015 fix first, the Singapore vlog's language correction, importing NASA 418 as an internal evaluation project, and one complete local highlight job in the live Studio. No model was downloaded and no Gemini request was made.

**EDT-015.** `engine.local_selector.language_refusal` refuses a project language other than English (API, on start and on retry). It also refuses a transcript whose requested, declared or detected language is not English, or whose text is under half Latin script (engine, before the model starts). The editor disables the menu item and says why. The engine check is live already, because each run is a new process; the API and editor checks need the next restart. Tests: `LanguageRefusalTests` and a Studio refusal test.

**Singapore vlog.** Corrected from the legacy `en` to Malayalam through Studio's own language endpoint. Only that project's `config` changed (row-level diff against a snapshot taken first). The source hash is identical, and it has no clips. Language-keyed transcripts and caches are retired, not deleted.

**Import.** Project `34b750b5…`, titled "[Internal evaluation] NASA HWHAP 418 (public-domain transcript, not an owner project)", created with no URL (local-only, so Gemini is refused for it). The 499 fixture rows went in as an SRT file, and Studio's transcript has the same 499 rows with identical text. Tool: `tests/studio_local_run.py`.

**The run** (`tests/studio_local_run.py`, then `tests/studio_local_compare.py`; evidence in `storage/validation/sprint11/studio-local/`):

| Measure | Result |
| --- | --- |
| Total processing | 286 s: first run 77 s (start, transcript, 3 windows), retry 209 s (6 windows, including a model reload); 288 s wall clock |
| Per window | 22.9–38.7 s, rising through the run (26.3 s for the first, 35–38.7 s for the last four) |
| Progress | "Highlights: n of 9 parts done", updated after each window |
| Cancellation | asked at 3 of 9: `cancelled` in 1.02 s, model server gone in 1.03 s |
| Resume | the retry is a new job (attempt 2) on the same stage run: 3 windows reused, 6 made, 0 failed |
| Peak memory | 3.53 GB resident (worker tree), 0.92 GB physical footprint (llama-server 0.79 GB); at least 4.24 GB still available; no swap; pressure normal |
| GPU memory | Ollama `/api/ps`: model 3,181,631,242 B, all of it GPU-resident (unified memory), context 4096 |
| Tokens | 29,144 prompt (2,858–3,316 a window, under the 4,096 context) and 3,341 output (351–396 a window) |
| Valid candidates | 36 of 36 (100%); no window refused or failed |
| Clips | 5 requested, 5 returned; 7 duplicates merged |
| Coverage | 99.7% of the 3,936 s source inside a window that was read |
| Grounding | 5 of 5 picks name existing rows; times are the row edges with fixed pads (−0.15 s, +0.25 s); text identical to the fixture |
| Late source | 3 of 5 picks start in the last third (after 2,624 s) |
| Duplication | wording likeness max 0.057, mean 0.018 (Gemini arm A 0.196/0.051, arm B 0.178/0.097) |
| Scores | all 98 (no spread) |
| Remote connections | none |

**Beside the saved Gemini answers** (December 6, `gemini-3.1-flash-lite`). These are another model's picks, not ground truth. Arm A answered 8 candidate IDs; arm B gave 8 row ranges of 80–150 s, past the 60 s budget.

| | Local (Studio) | Gemini arm A | Gemini arm B |
| --- | --- | --- | --- |
| Clips | 5 | 8 | 8 |
| Lengths | 15–59 s | 31–55 s | 80–150 s |
| Narrative flags (rule) | 3 of 5 | 1 of 8 | 1 of 8 |
| Developer-annotated moments touched / payoff held | 2 / 1 | 3 / 1 | 8 / 7 |
| By third of the source | 2, 0, 3 | 3, 3, 2 | 2, 3, 3 |
| Overlaps a Gemini pick (≥50%) | 2 of 5 | — | — |

**Developer reading of the 5 picks** (one developer, not an independent rating; hook and payoff judged from the text alone):
1. "Apollo 11 Alarms & a Bold Call" (488–547 s). The setup sits in the row before, and after one sentence the clip turns into the speaker's job-interview story. The title does not match most of the clip. Incomplete.
2. "The Columbia Disaster Cause" (1,297–1,313 s). One sentence that opens on "That piece of debris", which refers back. A fact with no hook. Incomplete.
3. "The Threat of Hubris" (3,690–3,728 s). A self-contained thesis with a clear payoff; it opens on "But", which does not hurt. Complete.
4. "Searching in the Wilds" (3,246–3,306 s). Vivid, but it never says what is being searched for (Columbia debris). Partial.
5. "Intuition in Crisis" (2,676–2,733 s). Opens on an unexplained reference ("Rick… the phone") and runs into the interviewer's next question. Incomplete.

So 1 complete, 1 partial and 3 incomplete. The sprint 11 CLI run read 2 of 5 complete. The rule-based flags caught 3 of the 4 weak picks, and the model's 98s caught none. Contract and speed hold; choice quality is the open problem (EDT-013).

## December 10: research (agents, reviewed)

- **Malayalam editorial model** ([MALAYALAM_EDITORIAL_MODELS.md](MALAYALAM_EDITORIAL_MODELS.md) §7). The recommendation is still `gemma3:4b-it-q4_K_M` (model layer `f06e91e1…`, 3,350,272,259 B, Gemma Terms of Use), the only fitting model with independent Malayalam-specific scores. Its lead over Qwen3-4B on natively written Malayalam instructions is only 2.1 points (IndicIFEval). The runner-up is `qwen3.5:4b-q4_K_M` (Apache-2.0; send `think:false`). No compact model has a published result for colloquial or code-mixed Malayalam, or for narrative judgement. Gemma 3n is out on size (7.8 GB and up). Gemma 4 E2B may be stronger but is over budget (about 5 GB loaded, estimated). Suggested first step: an offline evaluation with the installed Qwen3 as control.
- **Local visual and audio evidence** ([LOCAL_VISUAL_EVIDENCE.md](LOCAL_VISUAL_EVIDENCE.md) §8). Vision: Ollama `qwen3.5:2b-q4_K_M` (1,945,781,181 B, Apache-2.0) on the existing pinned runtime, heavy slot and admission check, so no new runtime. That Ollama 0.40.21 loads its vision part is not verified. Audio: YAMNet fp16 ONNX (7,495,175 B) on the installed onnxruntime; the class map has Boiling, Sizzle, Hiss, Steam, Laughter and Applause, but no "boiling over". The budget is fixed regardless of length (at most 240 survey calls). Small models are near chance at comparing frames, so Clipr derives changes from per-frame state answers. The research added EVD-029 (visual pseudo-rows).

## December 10: verification

- Backend: 388 of 388 tests pass.
- Browser: export 13 of 13. Transcript 9 of 11 on the first run: two long-source editor checks showed a black preview after a deep seek. An immediate rerun with no change passed 11 of 11. Recorded as TST-009.
- TypeScript: `npx tsc --noEmit` clean.
- Provider usage: sandbox `[]`, 0 YouTube seconds; no Gemini request from the live Studio.
