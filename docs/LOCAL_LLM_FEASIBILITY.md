# Local LLM highlight selector on the MacBook Air M4 (16 GB): feasibility proposal

December 8, 2026 · EDT-013 (M0) · Research only. No model, runtime or tokenizer was downloaded, installed or run. No provider was called. This extends `reports/Offline Clipr feasibility.md` and does not repeat what it already establishes (the candidate-ID contract, `keep_alive=0`, `OLLAMA_NO_CLOUD`, the 4 GiB tree ceiling, the Qwen3-4B KV formula, and serialised ASR then LLM then render).

**Labels.** **[M]** means measured by someone, with a link. **[R]** means a registry, API or model-card fact read today. **[E]** means my estimate, with how I got it. Nothing marked [M] was measured on this Mac.

## 1. Summary recommendation

1. **English podcasts: feasible within the current 4 GiB budget at a 4k context, using a 4B model.** Community runs on an M4 with a 10-core GPU and 16 GB show Qwen3-4B 4-bit (MLX) peaking at **3.1 GB at a 4k context, with about 350 tok/s prompt processing and about 31 tok/s generation** [M]. One 4k window should take about 20 s, and a 65-minute podcast about 4 to 5 minutes [E]. A 7–9B model needs about 6.5–7.5 GB at 8k [E], which is beyond today's ceiling and the roughly 4.5 GiB that was observed free. It needs a separate resource decision.
2. **First runtime: Ollama, run as a Clipr-supervised child (`ollama serve` on a private loopback port), not the shared desktop daemon.** The reason is the hard candidate-membership guarantee. Ollama turns a `format` JSON schema into a sampling grammar, and llama.cpp's schema-to-grammar converter handles `enum`. Clipr can therefore pass the offered candidate IDs of each window as an `enum`, and the model cannot emit an unoffered ID. MLX-LM is the faster, lighter-weight alternative, but it has no built-in schema option and needs Outlines or a custom logits processor. Note that **Ollama's MLX engine requires at least 32 GB of unified memory**, so on this 16 GB Mac Ollama runs its llama.cpp/Metal path ([Ollama blog](https://ollama.com/blog/mlx); a third-party write-up says v0.30 silently falls back below 32 GB).
3. **First English model: `qwen3:4b-instruct-2507-q4_K_M`, 2,497,293,316 bytes [R].** It is Apache-2.0 and non-thinking only, so no reasoning tokens are spent. It has the most M4-16 GB measurements of any candidate.
4. **Malayalam: do not choose a model yet. First measure tokenizers (stage 0, about 64 MB of tokenizer files, no weights).** The published fertility figures differ about fourfold. Gemma-3's tokenizer is reported at about 3.45 tokens per Malayalam word. The Llama-3 and older Qwen tokenizers are reported at about 13–16 tokens per word ([IndicSuperTokenizer](https://arxiv.org/html/2511.03237v2), [PARAM-1](https://arxiv.org/html/2507.13390v1), [Sarvam card](https://huggingface.co/sarvamai/sarvam-2b-v0.5)). A 4k window could hold several times less Malayalam speech on Qwen3 than on Gemma. Qwen3.5, with a new 248k vocabulary, and Gemma 3/4 are the plausible Malayalam candidates. **No source shows Malayalam editorial ability for any 3–9B model.**
5. Keep everything opt-in. With no configured local model, the behaviour stays exactly as it is now. Clipr never downloads anything implicitly and never falls back to the cloud.

## 2. Runtime comparison

| | Ollama (llama.cpp Metal path on 16 GB) | MLX-LM (Python, Apple MLX) |
| --- | --- | --- |
| Engine on this Mac | llama.cpp Metal. The MLX engine needs at least 32 GB ([Ollama MLX blog](https://ollama.com/blog/mlx)) [R] | MLX GPU via unified memory [R] |
| Runtime download | v0.40.21: `ollama-darwin.tgz` **191,122,583 B**, `Ollama.dmg` 234,932,411 B ([GitHub release API](https://github.com/ollama/ollama/releases), read Dec 8) [R] | `mlx-metal` 0.32.5 macOS 26 wheel **80,318,564 B**, `mlx` about 0.68 MB, `mlx-lm` 0.32.2 546,040 B, `transformers` 5.27.0 14,023,720 B, plus numpy/tokenizers/sentencepiece/protobuf ([PyPI](https://pypi.org/project/mlx-lm/)) [R]. Total installed size about 150–300 MB [E] |
| Model format | GGUF in Ollama blobs. Vision models ship a projector layer that is downloaded with them | MLX safetensors (Hugging Face). Not interchangeable with GGUF |
| Structured output | `format`: JSON or JSON Schema. The docs recommend also putting the schema in the prompt and using temperature 0 ([docs](https://docs.ollama.com/capabilities/structured-outputs)). llama.cpp's converter supports `enum`, `minItems`/`maxItems`, `maxLength` and `pattern`, and **skips unsupported features silently**. Optional repeats can be very slow ([grammar README](https://github.com/ggml-org/llama.cpp/blob/master/grammars/README.md), [converter source](https://github.com/ggml-org/llama.cpp/blob/master/common/json-schema-to-grammar.cpp)) [R] | `generate`/`stream_generate` accept `logits_processors` ([README](https://github.com/ml-explore/mlx-lm)). Outlines `from_mlxlm` supports Pydantic/JSON Schema, regex, CFG and `Literal` choice, but not with batch generation ([Outlines](https://dottxt-ai.github.io/outlines/latest/features/models/mlxlm/)). `mlx_lm.server` documents no `response_format` and calls itself basic-security only [R] |
| Measured M4 10-core speed | Llama-2-7B Q4_0: **PP512 221.3 tok/s, TG128 24.1 tok/s**. Q8_0: 223.6 / 13.5 ([llama.cpp #4167](https://github.com/ggml-org/llama.cpp/discussions/4167)) [M] | Qwen3-4B 4-bit: **346.5 / 30.7 tok/s at 4k, 3.1 GB peak**. Qwen3.5-4B 4-bit: **394.1 / 34.3 at 8k, 4.6 GB** (oMLX, which is built on MLX, community submissions, M4 10-core 16 GB) [M] |
| Memory controls | `num_ctx` (pin it), `OLLAMA_NUM_PARALLEL=1`, `OLLAMA_MAX_LOADED_MODELS=1`, `keep_alive=0`, optional quantised KV cache [R] | `--max-kv-size` (a rotating cache, which is unsafe for completeness), quantised KV, prompt cache. Wires model memory on macOS 15+, and `iogpu.wired_limit_mb` can raise the limit ([README](https://github.com/ml-explore/mlx-lm)). **Do not change sysctl** [R] |
| Telemetry | Response gives load, prompt and eval durations and counts [R] | `verbose` prints tok/s and peak memory [R] |
| Process shape | HTTP server. Can be spawned by Clipr as a child on its own port with its own `OLLAMA_MODELS` | A Python subprocess in its own venv, so it is naturally inside Clipr's supervised tree |
| Licence | MIT (Ollama), MIT (llama.cpp) | MIT (mlx, mlx-lm); Apache-2.0 (Outlines) |
| Main risk | A separate binary and daemon semantics. Grammar slowdowns with large enums are unmeasured | No first-party schema constraint. Adds Outlines (and its dependencies) or a custom ID-trie processor |

A third option is llama.cpp `llama-server` used directly: GBNF and `json_schema` in a single binary, run as a child. It gives the same grammar path as Ollama without the model-management layer, but artifacts would need manual hash management. I did not check its release asset size.

## 3. Memory

KV cache in FP16 per token is `2 × KV layers × KV heads × head_dim × 2 B`, computed from each model's config. These figures exclude compute buffers, logits (larger with 262k vocabularies) and runtime overhead. For sliding-window layers, the cost is capped at the window size, and only if the runtime implements an SWA cache. All values are **[E]** from configs.

| Model (config source) | KV/token | 4k | 8k | 16k |
| --- | ---: | ---: | ---: | ---: |
| Llama 3.2 3B: 28 L × 8 KV × 128 ([config mirror](https://huggingface.co/unsloth/Llama-3.2-3B-Instruct/blob/main/config.json)) | 112 KiB | 448 MiB | 896 MiB | 1.75 GiB |
| Qwen3-4B / 4B-2507 and Qwen3-8B: 36 L × 8 × 128 ([4B](https://huggingface.co/Qwen/Qwen3-4B/blob/main/config.json), [8B](https://huggingface.co/Qwen/Qwen3-8B/blob/main/config.json)) | 144 KiB | 576 MiB | 1.13 GiB | 2.25 GiB |
| Phi-4-mini: 32 L × 8 × 128 ([config](https://huggingface.co/microsoft/Phi-4-mini-instruct/blob/main/config.json)) | 128 KiB | 512 MiB | 1.0 GiB | 2.0 GiB |
| Llama 3.1 8B: 32 L × 8 × 128 | 128 KiB | 512 MiB | 1.0 GiB | 2.0 GiB |
| Qwen3.5-4B / 9B: only 8 of 32 layers are full attention, 4 KV × 256; the other 24 are linear attention with a fixed state of about 48 MiB ([4B](https://huggingface.co/Qwen/Qwen3.5-4B/blob/main/config.json), [9B](https://huggingface.co/Qwen/Qwen3.5-9B/blob/main/config.json)) | 32 KiB | 128 + 48 MiB | 256 + 48 MiB | 512 + 48 MiB |
| Gemma 3 4B: 34 L, 5:1 local:global, 1,024-token window, 4 KV × 256 (assumed from the Gemma 3 architecture; the original config is gated) | about 20 KiB global + 116 MiB local | about 200 MiB | about 280 MiB | about 440 MiB |
| Gemma 4 E4B: 42 L, of which 18 share KV; about 4 full layers (2 KV × 512) and 20 sliding layers (512-token window) hold KV ([config](https://huggingface.co/google/gemma-4-E4B-it/blob/main/config.json)) | about 16 KiB | about 85 MiB | about 150 MiB | about 280 MiB |

**Cross-check against measurements.** For Qwen3-4B 4-bit, oMLX reports 2.6 GB at 1k and 3.1 GB at 4k. The difference, 0.5 GB for 3k tokens, matches the 144 KiB/token estimate ([run](https://omlx.ai/benchmarks/6bw07j97)) [M]. For Qwen3.5-4B, oMLX reports 3.9 / 4.2 / 4.6 / 4.8 / 5.9 GB at 1k / 4k / 8k / 16k / 32k ([run](https://omlx.ai/benchmarks/z1bjgdkz)) [M]. Growth is small, as the hybrid architecture predicts, but the base is higher. The mlx-community 4-bit repo is 3.03 GB and includes vision weights [R].

**What fits beside Studio, Next.js and the worker.** Observed free memory was about 4.5 GiB, and Clipr's ceiling is `CLIPR_LOCAL_MAX_MEMORY_BYTES` = 4 GiB (`engine/workspace.py`).
- **4k context, 3–4B text model (Qwen3-4B-2507, Llama 3.2 3B, Phi-4-mini): fits.** About 3.1 GB measured for Qwen3-4B [M]. Others are 2.8–3.6 GB [E].
- **8k context, 3–4B: marginal.** Qwen3-4B is about 3.7 GB [E, extrapolated from the measured 1k and 4k peaks]. Qwen3.5-4B measured 4.6 GB on MLX [M], which exceeds the 4 GiB ceiling.
- **16k context, 4B: exceeds the ceiling** for Qwen3 (about 4.8 GB [E]). Qwen3.5-4B is 4.8 GB [M].
- **7–9B at any context: does not fit today's budget.** About 6.3–7.4 GB at 8k [E: Qwen3-8B GGUF 5.23 GB / MLX 4.62 GB, plus 1.1 GB KV, plus about 0.5 GB overhead. Qwen3.5-9B GGUF text 5.63 GB, plus 0.92 GB projector]. That would mean closing the browser and other apps and accepting swap risk. Not recommended on this Mac.
- **Gemma 4 E4B is not a small model in RAM.** Its Ollama Q4_K_M package is 6.58 GB, including a 5.49 GB model layer with per-layer embeddings, a projector and a draft model [R]. Despite its tiny KV cache, it is about 6–7 GB resident [E]. Excluded for 16 GB.

## 4. Speed on the base M4 (10-core GPU, 120 GB/s)

Measured figures [M], all from community submissions on M4 10-core 16 GB, with no thermal state stated. The Air is fanless, so sustained runs may be slower.
- Qwen3-4B 4-bit (oMLX 0.2.13): PP 381.9 / TG 37.7 tok/s at 1k. PP 346.5 / TG 30.7 at 4k. TTFT 11.8 s at 4k ([run](https://omlx.ai/benchmarks/6bw07j97)).
- Qwen3-4B-Instruct-2507 4-bit: 384.3 / 34.9 at 1k and 362.6 / 27.5 at 4k ([run](https://omlx.ai/benchmarks/3rh2qodv)).
- Qwen3.5-4B 4-bit: 406.7 / 38.0 at 1k, 394.1 / 34.3 at 8k, 369.6 / 29.8 at 16k. TTFT 44 s at 16k ([run](https://omlx.ai/benchmarks/z1bjgdkz), [repeat](https://omlx.ai/benchmarks/gttfrayj)).
- Qwen3.5-9B 4-bit: about 224 / 21 at 1k and 225 / 20 at 4k ([oMLX listing](https://omlx.ai/benchmarks), as reported by search; I did not open the individual run).
- llama.cpp, Llama-2-7B Q4_0: PP512 221.3, TG128 24.1 ([#4167](https://github.com/ggml-org/llama.cpp/discussions/4167)).

Estimates [E]:
- **Ollama/llama.cpp 4B Q4_K_M:** TG about 28–35 tok/s. The bandwidth bound is 120 GB/s ÷ 2.5 GB ≈ 48, and the measured 7B Q4_0 reached 24 of a 34 bound, about 70%. PP about 300–400 tok/s, scaled from the 7B figure by parameter count. Ollama's own MLX-vs-llama.cpp comparison is on M5 hardware and does not transfer.
- **Per window, 4k context, about 3.3k prompt and about 300 output tokens:** about 10 s prefill plus about 10 s decode, so **about 20 s** for a 4B model and about 35 s for 8B.
- **Whole episode:** English v3 rows cost about 400 tokens per minute. Clipr measured 72,023 B for 65.6 min and Gemini charged about 2.7 B/token. Local tokenizers differ, so the range is 350–500 tokens/min [E]. A 4k window leaves about 2.8k for rows, which is about 6–7 min of audio. A 65-minute episode needs about 11–12 overlapping windows, which is **about 4–5 min for 4B**.
- **Cold load:** about 2–6 s from SSD for 2.5 GB [E]. The 256 GB Air's SSD speed was not measured.

## 5. Multilingual and Malayalam evidence

**Tokenizer efficiency (published, mixed corpora, not Clipr transcripts).** Malayalam code points are 3 bytes in UTF-8.

| Tokenizer | Malayalam tokens/word | English tokens/word | Malayalam bytes/token, about code points/token | Source |
| --- | ---: | ---: | --- | --- |
| Gemma-3 (262k vocab) | 3.45 | 1.39 | 7.57 B, about 2.5 cp/token [E: ÷3] | [IndicSuperTokenizer Tables 3–4](https://arxiv.org/html/2511.03237v2) |
| LLaMA-4 | 4.95 | 1.34 | 5.26 B, about 1.75 cp/token | same |
| GPT-OSS (o200k_harmony) | 3.51 | 1.33 | 7.43 B | same |
| "Qwen" (version not stated; cites Qwen 2023) | 13.30 | 1.36 | not given | [PARAM-1 Table 1](https://arxiv.org/html/2507.13390v1) (a vendor paper) |
| "LLaMA" (cites Llama 3 paper) | 16.00 | 1.35 | not given | same |
| Llama-3.1 | 16.26 | n/a | not given | [sarvam-2b-v0.5 card](https://huggingface.co/sarvamai/sarvam-2b-v0.5) (a vendor table) |
| Gemma-2 / GPT-4o | 5.88 / 3.52 | n/a | not given | same |
| Qwen3.5 (248,320 vocab) | **no Malayalam figure found** | | Alibaba claims 10–60% better encoding "across most languages" | [Alibaba](https://www.alibabacloud.com/blog/602894) (vendor claim) |

Reading: the Llama-3 tokenizer and the Qwen tokenizer used through Qwen3 (151,936 vocab) are near byte-level on Malayalam. Gemma's tokenizer is about 4× more compact [E, across corpora]. In Qwen3-4B's 4k window, Malayalam rows might cover only about 1–3 minutes of speech [E: assuming about 80 words/min, which is not measured]. **This is why stage 0 measures tokenizers on Clipr's own approved transcripts before any weights are chosen.**

**Capability evidence. None of it is editorial, and none is Malayalam-only except where stated.**
- **Qwen3 4B:** Belebele Dravidian average (mal/kan/tel/tam multiple-choice reading comprehension): non-thinking **65.5**, thinking 74.3. Gemma-3-4B-IT 64.8 and Qwen2.5-3B 36.9 ([Qwen3 report Table 37](https://arxiv.org/html/2505.09388v1)) [M, vendor-run]. Qwen3-8B does not appear in that table. Qwen3 claims 119 languages, with Malayalam among the Dravidian codes ([Qwen3 blog](https://qwenlm.github.io/blog/qwen3/)).
- **Gemma 3 4B:** IndicGenBench average after pre-training **57.2**, against 61.7 for 12B. This is an aggregate over Indic languages, not Malayalam alone ([Gemma 3 report](https://arxiv.org/html/2503.19786)) [M, vendor-run]. 140+ languages claimed.
- **Qwen3.5 4B/9B:** 201 languages claimed. **No independent Malayalam result found.**
- **Gemma 4 E2B/E4B:** 140+ languages claimed ([Google](https://blog.google/innovation-and-ai/technology/developers-tools/gemma-4/)). **No Malayalam result found.**
- **Llama 3.2 3B:** officially supports English, German, French, Italian, Portuguese, Hindi, Spanish and Thai. Malayalam is not supported ([card](https://huggingface.co/meta-llama/Llama-3.2-3B-Instruct)), and the tokenizer is the least efficient of those listed.
- **Phi-4-mini:** 23 listed languages with no Indic language. The card warns of worse non-English performance ([card](https://huggingface.co/microsoft/Phi-4-mini-instruct)).
- **Sarvam-1 (2B, includes Malayalam):** non-commercial licence, base model, not chat ([card](https://huggingface.co/sarvamai/sarvam-1)). Excluded.
- **Code-mixed Malayalam-English and romanised Malayalam: no evidence found for any candidate.**

## 6. Candidate models

Sizes are exact Ollama manifest totals or Hugging Face tree totals read on Dec 8 [R]. Tags and repos can move, so pin the digest or commit at approval time. "RAM at 8k" is [E] unless marked otherwise. "tok/s" is PP/TG on M4 10-core.

| Model | Params | Quant | Disk: Ollama total (model layer) / MLX repo | RAM at 8k | tok/s on M4 | Malayalam evidence | Licence | Structured-output path |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Qwen3-4B-Instruct-2507** | 4.0B | Q4_K_M / MLX 4-bit | **2,497,293,316 B** / 2,278,972,236 B | about 3.7 GB (3.1 GB at 4k [M]) | 363 / 27.5 at 4k [M, MLX] | Belebele Dravidian 65.5 (Qwen3-4B non-thinking) [M]. Token-expensive tokenizer | Apache-2.0 | Ollama schema + enum; MLX via Outlines |
| Qwen3.5-4B | about 4.5B including vision | Q4_K_M / MLX 4-bit | 3,324,173,757 B (text 2,648,593,216 B plus projector) / 3,061,130,647 B | 4.6 GB [M, MLX] | 394 / 34.3 at 8k [M] | 201 languages claimed. New 248k vocab. No Malayalam data | Apache-2.0 | Same. Disable thinking (`think:false`) |
| Gemma 3 4B IT | 4.3B including vision | Q4_K_M / MLX 4-bit | 3,350,272,259 B / 3,439,897,526 B | about 3.6–4.2 GB | about 300–400 / 28–34 [E] | Most efficient measured tokenizer. IndicGenBench 57.2 (aggregate) | **Gemma Terms of Use** (commercial use allowed, with a prohibited-use policy) | Same |
| Llama 3.2 3B Instruct | 3.2B | Q4_K_M | 2,019,392,628 B | about 3.2 GB | about 400–500 / 35–40 [E] | Not supported. About 16 tokens per Malayalam word | Llama 3.2 Community (700M MAU clause, AUP) | Same |
| Phi-4-mini-instruct | 3.8B | Q4_K_M | 2,491,876,363 B | about 3.9 GB | about 300–400 / 28–34 [E] | Not listed | MIT | Same |
| Qwen3-8B | 8.2B | Q4_K_M / MLX 4-bit | 5,225,387,677 B / 4,623,784,971 B | about 6.3–7.0 GB | about 180–220 / 17–20 [E] | As for Qwen3, at larger size | Apache-2.0 | Same |
| Qwen3.5-9B | about 9B | Q4_K_M / MLX 4-bit | 6,550,825,373 B / 5,977,073,303 B | about 6.5–7.4 GB | 225 / 20 at 4k [M, listing] | Claimed only | Apache-2.0 | Same |
| Gemma 4 E4B IT | 4.5B effective, about 8B with embeddings | Q4_K_M / MLX 4-bit | 6,583,656,264 B / 5,179,241,512 B | about 6–7 GB | unmeasured | 140+ languages claimed. Gemma tokenizer | Apache-2.0 | Same |

Runtime footprint: about 0.2 GB for Ollama, or about 0.15–0.3 GB for the MLX venv [E]. Against about 73 GB free and Clipr's 40 GiB disk reserve, one 4B model plus a runtime (under 3 GB) is affordable. **Do not keep both GGUF and MLX copies.**

## 7. Integration shape for Clipr

- **Boundary.** A new caller is injected into `highlights.build(transcript, call, …)`. The request already carries `{system, text, schema, version, window}`. The local adapter rewrites `schema` so that `candidate` is an `enum` of that window's offered IDs, `maxItems` equals `perWindow`, and titles and reasons have `maxLength`. The existing resolver still validates every answer, because a grammar is not a proof of correctness.
- **Windows.** The defaults are cloud-sized: `CLIPR_HIGHLIGHT_WINDOW_SECONDS=1800` and `…WINDOW_CHARACTERS=60000`. The local caller needs a tokenizer-measured budget: total context 4,096, output allowance about 400, and the rest for rows. Windows are cut by token count, not characters, with the existing overlap and unread accounting.
- **Process.** Clipr spawns `ollama serve` itself, as a child with a list argv, `OLLAMA_HOST=127.0.0.1:<private port>`, `OLLAMA_MODELS=<Clipr-owned dir>`, `OLLAMA_NO_CLOUD=1`, `OLLAMA_NUM_PARALLEL=1`, `OLLAMA_MAX_LOADED_MODELS=1` and `OLLAMA_KEEP_ALIVE=0`. It refuses unresolved names, which would otherwise trigger a pull, and kills the child after the stage. This keeps the runtime inside the supervised tree for cancellation. The MLX alternative is `python -m clipr_local_select` in a separate venv over stdin/stdout JSON, which also stays in the tree. Use one runtime only.
- **Memory accounting gap.** `check_memory()` sums psutil `rss`. On macOS, Metal/IOGPU allocations may be under-counted by RSS, which is not established either way. The experiment must compare RSS with `phys_footprint` (`footprint`/`vmmap`) and `vm_stat` before trusting the 4 GiB check. Admission: refuse to start unless available memory exceeds the model's measured peak plus a margin. Never raise `iogpu.wired_limit_mb`.
- **Cold start.** Each run loads the model, which takes seconds [E]. With `keep_alive=0` per stage, a 12-window episode costs one load if the windows are sent sequentially within the stage, and the model is unloaded at the end.
- **Opt-in and zero-cost default.** The feature is off unless `CLIPR_LOCAL_SELECTOR_MODEL` points to a hash-verified local artifact. With that unset, behaviour is unchanged. No implicit download or cloud fallback, and no change to the Gemini default. Stage identity includes the model digest, quant, template, schema, `num_ctx`, sampling (temperature 0, fixed seed) and runtime version.

## 8. Proposed opt-in experiment (do not run; owner approval needed)

**Stage 0: tokenizer only, no weights. Download 63,581,623 B in total.** This is `tokenizer.json` for Qwen3 (11,422,654 B, [Qwen3-4B-Instruct-2507](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507)), Qwen3.5 (19,989,343 B, mlx-community/Qwen3.5-4B-4bit; 12,807,982 B in the original repo) and Gemma 4 (32,169,626 B, mlx-community/gemma-4-e4b-it-4bit; Gemma 3's is 33,384,568 B and gated in the original repo). Measure tokens per character and tokens per minute on the existing English transcripts (court, NASA 418) and on approved non-EVL-006 Malayalam text, such as the Sherpa/FLEURS pilot references. Rendered as v3 request text, the result decides the Malayalam candidate. Cost: zero, local only.

**Stage 1: English selector.** Download **2,688,415,899 B (about 2.69 GB)**: `ollama-darwin.tgz` v0.40.21 (191,122,583 B), unpacked in a Clipr-owned directory with no app install, plus `qwen3:4b-instruct-2507-q4_K_M` (2,497,293,316 B, model layer `sha256:85e4a5b7b8ef…`). Pin the full digests at approval. Then disable the network and remove provider credentials.
- Inputs: NASA HWHAP 418 (499 rows, the same exclusions as the Gemini arm A) and the court transcript, both cleared and both already used.
- Settings: 4,096 context, temperature 0, fixed seed, four nominations per window, schema with a per-window `enum`.

Acceptance criteria:
1. **Offline:** zero outbound connections (checked with the network disabled) and no provider ledger change.
2. **Contract:** at least 95% of windows return schema-valid JSON on the first attempt. Every failure is bounded: no repair loop, recorded as unread. 100% of accepted IDs were offered. Empty selections are accepted.
3. **Resources:** peak footprint of the tree including the runtime is 4 GiB or less at 4k, with both RSS and `phys_footprint` recorded. Swap-used delta is at most 256 MB and memory pressure does not reach critical. Studio and Next.js stay responsive.
4. **Latency:** median at most 30 s per window, the 65-minute episode in at most 10 minutes end to end, and cold load at most 15 s. Run once sustained for 15 minutes or more on battery and on AC, recording the throttling ratio.
5. **Robustness:** cancellation kills the runtime within 5 s, resume does not repeat finished windows, and source hashes are unchanged.
6. **Bias check:** report the ending-position distribution against the Gemini arm A finding that six of eight picks were "+4". Report coverage by third.
7. **Editorial:** add the clips to the existing blind review pack beside the Gemini arm A clips. **There is no adoption claim until an independent human rates them.** AI scores and the developer's reading are kept separate.

**Stage 2: Malayalam. Only after stage 0, CAP-012 and fluent references exist.** Expected candidates are Qwen3.5-4B (3,324,173,757 B Ollama) or Gemma 3 4B (3,350,272,259 B). Each needs its own size and licence approval. EVL-006 is excluded entirely.

Provider usage: none in any stage.

## 8a. Stage 0 result (run December 9, owner-approved)

Tokenizers only: no weights and no inference. Three pinned `tokenizer.json` files (63,581,623 B in total) are kept outside Git in `storage/models/tokenizers/`. Each is SHA-256 verified against its Git LFS object ID.

| Tokenizer | Revision | SHA-256 |
| --- | --- | --- |
| Qwen3 | `Qwen/Qwen3-4B-Instruct-2507@cdbee75f` | `aeb13307…dae4` |
| Qwen3.5 | `mlx-community/Qwen3.5-4B-4bit@0e7ffd5c` | `87a7830d…2de4` |
| Gemma 4 | `mlx-community/gemma-4-e4b-it-4bit@475b9088` | `cc8d3a0c…bfe0f` |

**How it was measured.** Script: `tests/tokenizer_fertility_study.py`, which runs in 0.7 s with a 0.5 GB peak. Rows are rendered as in the v3 request (`id|h:mm:ss|-|text`). The minutes-per-window column assumes that three quarters of a 4,096-token window carry rows.

**Inputs.**
- **English:** NASA HWHAP 418, 499 rows, 8,747 words, 65.4 min.
- **Malayalam:** the owner's vlog as transcribed by Sherpa, 110 segments, 1,445 words, 15.9 min. This is a development diagnostic. It is recogniser output with errors, not a reference, and it is not EVL-006.

| Tokenizer (vocabulary) | English tokens/word | English request tokens/min | Malayalam tokens/word | Malayalam tokens/character | Malayalam request tokens/min | Malayalam minutes per 4k window |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen3 (151,669) | 1.20 | 259 | 9.90 | 1.56 | 977 | 3.1 |
| Qwen3.5 (248,077) | 1.20 | 266 | 3.92 | 0.62 | 444 | 6.9 |
| Gemma 4 (262,144) | 1.21 | 267 | 2.43 | 0.38 | 312 | 9.8 |

**Reading.**
- English costs the same on all three, about 11.5–11.9 minutes of speech per 4k window, so `qwen3:4b-instruct-2507` remains the English candidate.
- For Malayalam, Qwen3 is about 4× less compact than Gemma 4. It agrees with the published 13–16 tokens per word for old-Qwen-family tokenizers, and with about 3.45 for Gemma 3.
- **Qwen3 is therefore not a Malayalam candidate.** Gemma 4 is the most compact; Qwen3.5 sits between the two.
- **Licences:** Gemma ships under Google's Gemma terms and Qwen3.5 under Apache-2.0. Either needs its own approval.
- **Not measured:** editorial ability in any language, and code-mixed speech.

## 9. Risks

- **Editorial quality is unknown.** No 3–9B model has evidence of choosing good podcast moments. Gemini itself cut five of eight arm A clips short (developer reading). A 4B model may be worse. Positional bias, such as always picking "+4" or the first window, is plausible.
- **Malayalam token cost and competence.** The Qwen3/Llama-3 tokenizers may inflate Malayalam about fourfold. Belebele and IndicGenBench are comprehension and aggregate measures, not Malayalam editorial judgement. Code-mixed and romanised input is untested.
- **Memory headroom is thin.** About 4.5 GiB was free. The 8k context and all 7–9B models exceed the ceiling. RSS may under-count Metal memory. Swap on a 256 GB SSD wears it and slows everything.
- **Thermals.** The MacBook Air is fanless. All community numbers are short bursts on unknown hosts, possibly a Mac mini, so sustained throughput may drop.
- **Grammar edge cases.** llama.cpp skips unsupported schema keywords silently. Large enums or optional repeats may slow sampling. The grammar guarantees form, not truthful reasons or finished thoughts.
- **Runtime churn.** Ollama is changing fast (MLX engine, llama-server runners, the 32 GB gate). Behaviour may change between versions, so pin the version and record it in stage identity. Ollama tags such as `qwen3:4b` have been re-pointed (today it shares its size with the 2507 build but has a different digest).
- **Vision baggage.** The Qwen3.5 and Gemma 3/4 packages download vision projectors (about 0.7–1.1 GB) that a transcript-only selector never uses.
- **Licences.** Gemma 3's Terms of Use and the Llama Community licence have use-policy obligations. The Qwen3, Qwen3.5, Gemma 4 and Phi-4-mini licences are permissive. Recheck the exact `license` layer of each pinned artifact.
- **Evidence quality.** The oMLX numbers are unverified community submissions. The tokenizer fertility figures come from different corpora, and two of them are vendor papers. Treat them as direction, not as Clipr measurements.
