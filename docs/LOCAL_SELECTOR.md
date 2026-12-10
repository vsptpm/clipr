# Local editorial selector (experimental)

EDT-013 · December 9, 2026 · Opt-in. Off unless `CLIPR_LOCAL_SELECTOR_MODEL` is set. Gemini stays an optional provider, and nothing here contacts it.

## Sprint 12 (December 10)

An experimental editorial pipeline, `python -m engine.moments` (`--policy podcast|vlog`), builds clips from the local model's sentence roles and checks them with named properties before a deterministic ranking. It is opt-in and CLI only. `gemma3:4b-it-q4_K_M` and `qwen3.5:2b-q4_K_M` are evaluation-only: Studio and the highlight route refuse them. Results: [SPRINT_12.md](SPRINT_12.md).

## What it does

The local selector reads a transcript in windows and chooses highlight candidates with a language model running on this computer. It uses the same machinery as the Gemini path (`engine.highlights.build`):

- **Rows and candidates.** Rows have stable IDs (`r00042`). Candidates are made locally and are always 15 s to the story budget long (`r00042+3` means row 42 and the three rows after it). The model answers with candidate IDs only, so it never gives a time.
- **Structured output.** The JSON schema sent to Ollama closes the `candidate` field to an `enum` of the IDs offered in that window. It also caps the number of picks and the length of every text. `highlights.resolve` still checks each answer, because a grammar is not proof of correctness.
- **Window size by tokens.** Windows are cut by token count, using the model's own `tokenizer.json`, so a request never runs past the context. Ollama would otherwise truncate it without saying so. If a prompt would still exceed the context, it is refused before sending. If an answer hits the output limit, that window fails and is reported as unread.
- **Ranking.** Merging, duplicate removal (overlap or the same topic), diversity ranking and the shortfall report are the existing ones.
- **Incomplete-narrative flags.** Each recommendation carries `narrativeFlags`: a text rule that marks a clip ending without punctuation, ending on a question answered right after, ending on "…:", starting on a connective, or starting on a reference to something earlier. It is a rule, not a judgement. An empty list is not proof that a clip is complete.
- **Labels.** Every result says who made it: `origin.kind` and each recommendation's `source` are `local-ai`, `deterministic`, `gemini` or `saved-answers`.
- **Progress, cancellation and resume.** The answer is streamed. Each second it reports progress to the stage store, which raises `Cancelled` when the run is cancelled. Leaving the runtime context then kills the Ollama child. Finished windows are kept, so the same `--run` continues where it stopped.
- **Story budgets.** Use `--max-duration 60` (the default) or `--max-duration 90`.

## Runtime and model (approved December 9)

| Artifact | Pin | Size | Licence |
| --- | --- | ---: | --- |
| Ollama `ollama-darwin.tgz` v0.40.21 | SHA-256 `f6eb3742fafa6ed9bfe337ddcb8047a4fc369bb75f4eb4097761624e19c012ac` (GitHub release digest), notarised Developer ID 3MU9H2V9Y9 | 191,122,583 B (593 MB unpacked: the tarball also carries x86 CPU libraries) | MIT |
| `qwen3:4b-instruct-2507-q4_K_M` | model layer `sha256:85e4a5b7b8ef0e48af0e8658f5aaab9c2324c76c1641493f4d1e25fce54b18b9`, manifest read from registry.ollama.ai | 2,497,293,803 B in five layers | Apache-2.0 (licence layer read) |

- **Where they are.** Both live outside Git: the runtime in `storage/models/ollama/runtime/` and the model in Ollama's layout under `storage/models/ollama/models/`.
- **How the model was fetched.** The blobs were fetched straight from the registry and their SHA-256 was checked, so no `ollama pull` was used.
- **What Clipr checks.** `local_selector.verify` refuses a model that is missing, has incomplete layers, or is not the pinned build. Clipr never pulls a model.

## How it runs

Clipr starts `ollama serve` as its own child process, set up as follows:

- **Private address.** It gets a free loopback port.
- **Own folders.** It uses its own model folder and a private `HOME` under `storage/models/ollama/home/`, so `~/.ollama` is not touched.
- **Environment.**
  - `OLLAMA_NO_CLOUD=1`, `OLLAMA_NUM_PARALLEL=1` and `OLLAMA_MAX_LOADED_MODELS=1`.
  - No `GEMINI*`, `GOOGLE*` or other `OLLAMA_*` variables are passed in.

Each request pins:

- **Sampling.** Temperature 0, seed 7, `repeat_penalty` 1 and `presence_penalty` 0. The model package's own defaults (temperature 0.7) are overridden.
- **Sizes.** `num_ctx` 4096 and `num_predict` 640.

The stage identity names the runtime version, model, layer digest, context, output limit and seed. The child is stopped when the stage ends, fails or is cancelled.

## Use

```
CLIPR_LOCAL_SELECTOR_MODEL=qwen3:4b-instruct-2507-q4_K_M \
python -m engine highlights --transcript T.json --local --max-duration 60 --output out.json
python -m engine highlights --transcript T.json --deterministic        # the no-model rule, for comparison
```

Settings:

- `CLIPR_OLLAMA_BIN`, `CLIPR_OLLAMA_MODELS` and `CLIPR_LOCAL_SELECTOR_TOKENIZER` override the default locations.
- `CLIPR_LOCAL_SELECTOR_CONTEXT` sets the context (default 4096).
- `CLIPR_LOCAL_SELECTOR_OUTPUT_TOKENS` sets the output limit (default 640).

Larger contexts need their own memory measurement first.

## Studio

Since December 10 (EDT-014), Studio's transcript-highlight job takes a `selector` field: `gemini` (the default), `local` or `deterministic`.

- **Switch:** set `CLIPR_LOCAL_SELECTOR_MODEL=qwen3:4b-instruct-2507-q4_K_M` in `.env` and restart Studio. Without it, or if the pinned files fail verification, `/api/status` reports `localSelector.ready=false`, the editor hides the menu item and the API refuses a local job with 409.
- **No provider:** local and rule-based jobs skip the Gemini consent, key and readiness checks. The worker runs `python -m engine highlights --local` (or `--deterministic`), so the job uses the stage store for resume, the normal cancel button and the heavy-model slot.
- **Labels:** each clip stores `selectionSource` (`local`, `deterministic`, `gemini` or saved answers) and `transcriptGrounding.narrativeFlags`. The editor tags it "Local AI", "Rule, no model", "Gemini" or "Saved answers".
- **Editor:** "Highlights with local AI (experimental)" sits in the project menu next to the Gemini action and asks for confirmation first, since a run takes several minutes (266–366 s for the whole NASA 418 episode from the CLI).

- **Languages:** English only (EDT-015). The API refuses other project languages, the engine refuses a non-English transcript before the model starts, and the editor disables the item.

Live verified December 10 on the internal NASA 418 project: progress per window, cancel in 1.02 s, a retry that reused 3 windows, 286 s for 9 windows, peak 3.53 GB resident. See [SPRINT_11.md](SPRINT_11.md#december-10-live-local-selector-run).

## Benchmark

`python tests/local_selector_benchmark.py --output storage/validation/sprint11/selector.json --budgets 60,90 --cancel-check`

It compares four sets of picks on NASA HWHAP 418 (499 rows, music intervals excluded):

- Gemini's saved December 6 answers, arm A (candidate IDs) and arm B (row ranges);
- the no-model rule;
- the local model.

No provider is called. Results are in [BENCHMARKS.md](BENCHMARKS.md#local-editorial-selector).
