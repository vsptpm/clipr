# Compact local model for Malayalam highlight selection: comparison and proposal

December 9, 2026 · EDT-013 (stage 2) and LNG-001 (M0) · Research only. No model, runtime or dataset was downloaded or run. Only registry manifests, small config, template, params and licence blobs (each under 12 KB) and web pages were read. No provider was called. The held-out EVL-006 source was not fetched or analysed. This follows [LOCAL_LLM_FEASIBILITY.md](LOCAL_LLM_FEASIBILITY.md) (sections 3, 5, 6 and 8a) and does not repeat it.

**Labels.** **[M]** means measured by someone, with a link, and says whether the model's vendor ran it. **[R]** means a registry, API or model-card fact read today. **[E]** means my estimate, with the method. Nothing marked [M] was measured on this Mac. As the owner asked, tokenizer efficiency is one input among several, not the deciding one.

## 1. Recommendation (for owner approval)

**Recommended: `gemma3:4b-it-q4_K_M`** (the same artifact as `gemma3:4b`).
- **Quantisation:** Q4_K_M, model type 3.9B, runner `llamacpp`, GGUF [R].
- **Model layer:** `sha256:f06e91e18fc74295d0c781bf91622508c75655e2c18ed869d52447ffe1e667e1`, 2,499,012,288 B [R].
- **Manifest total:** **3,350,272,259 B** of layers, plus a 144 B config. This includes an 851,251,104 B vision projector [R].
- **Licence:** the Gemma Terms of Use, last modified February 21, 2024. The licence layer is `sha256:dd084c7d…3d2dbc`. I downloaded its 8,432 B and checked the hash [R].
  - Commercial use is allowed.
  - §3.2 binds use to the Gemma Prohibited Use Policy.
  - §3.1 requires anyone who redistributes the weights to pass those restrictions on.
  - §3.2 also says Google may "restrict (remotely or otherwise)" use it believes violates the terms.
  - §3.3: Google claims no rights in outputs.
  - §4.1: you must make "reasonable efforts" to use the latest version.
  - This is not an open-source licence, and it needs a recorded decision.

Why this model:
1. It is the only candidate with an **independent, Malayalam-specific** instruction-following score. It also beats Qwen3-4B on that score.
2. It has no thinking mode, so no reasoning tokens are spent and it avoids the think/format interaction in Ollama.
3. Its KV cache is very small (sliding window). It fits the 4 GiB ceiling at 8k only if the projector stays out of memory (§4).
4. Its 262k-vocabulary tokenizer is in the compact Gemma family.
5. Sarvam chose this exact base for its 22-language translator.

**Runner-up: `qwen3.5:4b-q4_K_M`** (the same artifact as `qwen3.5:4b`).
- **Model layer:** `sha256:a9d0a3e1d8c91732a3812becd31f8d4a8ff57414903f226306069f0437e2ac50`, 2,648,593,216 B [R].
- **Manifest total:** **3,324,173,757 B**, including a 675,569,120 B projector [R].
- **Licence:** Apache-2.0 [R].
- **Why:** it is newer and stronger on the vendor's multilingual aggregates, with a more permissive licence. But there is no Malayalam-specific score, it thinks by default, and it measured 4.2–4.6 GB on MLX [M].

**Small-footprint fallback (not recommended for quality): `qwen3.5:2b-q4_K_M`.** Total 1,945,781,181 B, model layer `sha256:20cb277f…938f4c`, Apache-2.0 [R]. The bare tag `qwen3.5:2b` is **Q8_0** (2,683,396,637 B), not Q4, so pin the explicit tag.

## 2. Comparison

Sizes are layer totals from `registry.ollama.ai/v2/library/<name>/manifests/<tag>`, read today [R]. RAM is [E]: the weights, plus the projector (assumed loaded, because the Ollama package bundles it; unverified), plus KV from feasibility §3, plus about 0.3–0.5 GB of compute and logit buffers. "Text-only" is the same figure without the projector.

| Model · exact tag | Ollama total (model layer) | Est. RAM 4k / 8k | Malayalam evidence (best available) | Thinking | Licence |
| --- | --- | --- | --- | --- | --- |
| **Gemma 3 4B IT** · `gemma3:4b-it-q4_K_M` | 3,350,272,259 (2,499,012,288) | 3.9 / 4.0 GB; text-only 3.1 / 3.2 | IndicIFEval ml **56.7** [M, independent]; Belebele Dravidian 64.8 [M, Qwen-run]; IndicGenBench 57.2 (aggregate, PT) [M, vendor] | None | Gemma ToU |
| Gemma 3 1B IT · `gemma3:1b-it-q4_K_M` (floor) | 806,067,267 (806,058,400) | 1.1 / 1.2 GB | IndicIFEval ml **18.7**; Belebele Dravidian **28.8** (chance is 25) [M] | None | Gemma ToU |
| Gemma 3 4B QAT · `gemma3:4b-it-qat` | 4,006,302,868 (3,155,051,328) | 4.5 / 4.6 GB | Same weights family | None | Gemma ToU (no licence layer in the manifest) |
| Gemma 4 E2B · `gemma4:e2b` = `e2b-it-q4_K_M` | 4,587,156,264 (3,502,493,472, plus a 986,833,664 projector and a 97,817,696 draft) | 5.0–5.3 GB | MMMLU 67.4 (no Indic breakdown) [M, vendor] | `<\|think\|>` toggle | Apache-2.0 |
| Gemma 4 E2B QAT · `gemma4:e2b-it-qat` | 4,336,357,640 (3,349,514,112) | 4.8–5.0 GB | as above | as above | Apache-2.0 |
| Gemma 4 E4B · `gemma4:e4b` / `e4b-it-qat` | 6,583,656,264 / 6,146,501,256 | 6.5–7.2 GB | MMMLU 76.6 [M, vendor] | as above | Apache-2.0 |
| **Qwen3.5-4B** · `qwen3.5:4b-q4_K_M` | 3,324,173,757 (2,648,593,216) | 4.2 / 4.6 GB [M, MLX]; text-only about 3.3 / 3.5 | MMMLU 76.1, INCLUDE 71.0, Global PIQA 78.9 (aggregates) [M, vendor] | Default on; `think:false` | Apache-2.0 |
| Qwen3.5-2B · `qwen3.5:2b-q4_K_M` | 1,945,781,181 (1,274,396,992) | 2.4 / 2.5 GB; text-only 1.7 / 1.8 | MMMLU 63.1 thinking / 56.9 non-thinking; INCLUDE 55.4 [M, vendor]. English IFEval 61.2 non-thinking | Default off (per card) | Apache-2.0 |
| Qwen3-4B-2507 · `qwen3:4b-instruct-2507-q4_K_M` (English baseline) | 2,497,293,316 (2,497,280,480) | 3.1 [M, MLX] / 3.7 GB | IndicIFEval ml 48.0 (Qwen3-4B, mode not stated); Belebele Dravidian 65.5 non-thinking [M]. 9.90 tokens/word on our transcript | None (instruct) | Apache-2.0 |
| Sarvam-1 (2.5B) | HF only, community GGUF | about 2 GB | Trained on Malayalam | Base model, not chat | **Sarvam non-commercial**. Excluded |
| Sarvam-Translate (Gemma 3 4B fine-tune) | HF only | as Gemma 3 4B | en↔ml chrF++ 53.8 [M, NVIDIA/AI4Bharat] | None | **GPL-3.0**, translation only. Excluded |
| Navarasa 2.0 2B (Gemma 1 fine-tune) | HF GGUF | about 2 GB | Malayalam in its SFT data; no score found | None | Gemma ToU. Old base. Excluded |
| Krutrim-2 (12B), Sarvam-30B/105B, Param-1 | — | over 7 GB, or Hindi/English only | — | — | Krutrim community licence / Apache / mixed. Excluded on size or language |

Model-layer digests not already given: `gemma3:1b` `2f8c3d13…afeeef`, `gemma4:e2b` `6dd7ac24…f5937d`, `gemma4:e2b-it-qat` `3646b4c1…55e6fd`, `gemma4:e4b` `370c2879…d56d39c`, `gemma3:4b-it-qat` `76aed0a8…56e2` [R]. The Gemma 4 E2B config reports `file_type` Q4_K_M. Its build tag reads `imatrix-attention-q6-q8-draft2`, so attention is kept at Q6/Q8 and the package bundles a speculative draft model [R].

## 3. Evidence by criterion

**Malayalam comprehension.**
- **IndicIFEval** (AI4Bharat, IIT Madras and Microsoft; [arXiv 2602.22125](https://arxiv.org/html/2602.22125), Table 1, prompt-level loose accuracy, translated set) [M, independent]. It is instruction following *in Malayalam*, the nearest public proxy for "obey a Malayalam prompt".

  | Model | Malayalam | English | Indic average |
  | --- | ---: | ---: | ---: |
  | Gemma-3-4B-it | 56.7 | 81.9 | 60.1 |
  | Qwen3-4B | 48.0 | 85.0 | 54.3 |
  | Qwen3-8B | 61.7 | not read | not read |
  | Qwen3-1.7B | 35.5 | not read | not read |
  | Gemma-3-1B-it | 18.7 | not read | not read |
  | Llama-3.2-3B | 17.8 | not read | not read |

- **Belebele** (Qwen3 report [Table 37](https://arxiv.org/html/2505.09388v1)) [M]. Run by Qwen, a competitor to Gemma. The paper gives only a Dravidian average over mal/kan/tel/tam and no per-language Malayalam score. Gemma-3-4B-IT scored 64.8, Qwen3-4B 65.5 non-thinking and 74.3 thinking, and Gemma-3-1B-IT 28.8.
- **Gemma 3 4B:** IndicGenBench 57.2 and FloRes 39.2, on the pre-trained model. Indic aggregate only ([Gemma 3 card](https://gemma.ai/models/gemma-3/)) [M, vendor].
- **Qwen3.5:** MMMLU, INCLUDE, NOVA-63, Global PIQA and WMT24++ ([4B card](https://huggingface.co/Qwen/Qwen3.5-4B), [2B card](https://huggingface.co/Qwen/Qwen3.5-2B)) [M, vendor]. Aggregates over many languages. I did not find or read a per-language Malayalam breakdown.
- **Gemma 4 E2B/E4B:** MMMLU only, plus "140+ languages" ([card](https://huggingface.co/google/gemma-4-E4B-it)) [M, vendor]. No Indic or Malayalam figure.
- **Supporting signals:**
  - Sarvam built its 22-language translator on Gemma3-4B-IT ([card](https://huggingface.co/sarvamai/sarvam-translate)). Gemma-family models do well on Malayalam grammar correction ([IndicGEC](https://arxiv.org/pdf/2511.15260), as summarised by search, not opened).
  - IndicParam ([arXiv 2512.00333](https://arxiv.org/html/2512.00333v2)) puts Qwen3-4B slightly ahead of Gemma-3-4B, but it has **no Malayalam**.

**Colloquial, code-mixed and romanised Malayalam.**
- **No compact candidate has any published result.** The DravidianLangTech 2025 systems are fine-tuned encoders ([example](https://aclanthology.org/2025.dravidianlangtech-1.98/)).
- The only LLM figure found is GPT-4 zero-shot on Malayalam-English sentiment, F1 0.524, below fine-tuned baselines ([arXiv 2411.00691](https://arxiv.org/pdf/2411.00691)) [M, independent].
- NVIDIA and AI4Bharat show a large native-versus-romanised Malayalam gap for a 26B Gemma 4 model: MILU 63.76 native, 56.84 romanised ([arXiv 2610.26006](https://arxiv.org/html/2610.26006v1), Tables 5.5–5.6) [M]. Expect a larger gap at 4B [E].
- Sherpa writes English loanwords in Malayalam script (CAP-012), so the model sees "transliterated English" more often than romanised text.

**Structured output.**
- Ollama's `format` grammar guarantees form and `enum` membership (feasibility §2). It does not guarantee judgement.
- The Ollama bug where `format` was ignored with `think:false` on Qwen3.5 ([#14645](https://github.com/ollama/ollama/issues/14645)) was closed as fixed in **0.31.2**. v0.40.21 contains the fix [R].
- Gemma 3 has no thinking channel, which removes that class of bug.
- The package params need overriding [R]. Every candidate ships `temperature: 1`, and **Qwen3.5 ships `presence_penalty: 1.5`**, which penalises repeated tokens inside JSON. Clipr must send `temperature 0`, `presence_penalty 0` and a fixed seed.
- **Positional bias under constraint is a real risk.** In a small independent Belebele-Malayalam study with logit-constrained answers, Gemma-2-2B chose "A" for 199 of 200 items ([repo](https://github.com/JOEL7034/malayalam-llm-reading-comprehension-evaluation)) [M, n=200, old model]. A grammar turns non-comprehension into a valid but positional answer.
- No published JSON-validity rate exists for any candidate in Malayalam.

**Narrative and long context.**
- Gemma 4 E2B/E4B score MRCR v2 8-needle 128k: 19.1 and 25.4 [M, vendor].
- Gemma 3 4B and Qwen3.5 publish no comparable small-model narrative score.
- At Gemma-family density (312 request tokens per minute on our transcript with the Gemma 4 tokenizer, feasibility §8a), a 4k window holds about 9.8 minutes. The owner's 15.9-minute vlog fits in **two 4k windows or one 8k window** [E]. Qwen3.5 would need three 4k windows.
- The Gemma 3 tokenizer was **not** measured on our transcript. Its published 3.45 tokens per word comes from another corpus.

**Resources.**
- KV: Gemma 3 4B is about 200 / 280 MiB at 4k / 8k, and Qwen3.5-4B about 176 / 304 MiB (feasibility §3) [E].
- **What decides the fit is the bundled projector (0.68–0.99 GB) and Gemma 4's per-layer embeddings.** One Linux report shows `gemma4:e2b` at 7.8 GB in `ollama ps` at 4k, for an older 7.2 GB build ([dev.to](https://dev.to/mrviduus/i-put-ollama-on-a-4-gb-mobile-gpu-and-got-25-heres-the-vram-math-3mhk)) [M, not a Mac]. **Gemma 4 E2B and E4B therefore do not fit 4 GiB** [E].
- Speed: an oMLX run on an M4 with 16 GB lists gemma-3-4b-it at 38.3 tok/s generation at 1k ([run](https://omlx.ai/benchmarks/qi03e1ud); search snippet only, the page returned 429). For Qwen3.5-4B see feasibility §4. No Ollama measurement on an M4 Air was found for any candidate.
- **Text-only option [E, unverified].** Gemma 3's Ollama template is a plain Go template (358 B) [R]. A Clipr-owned `ollama create` from the pinned model layer, with no projector, should therefore load text-only and save about 0.85 GB.
  - Qwen3.5 and Gemma 4 use built-in `renderer`/`parser` names instead of a template [R], so a text-only re-wrap is less certain.
  - This must be verified with `ollama ps` and `phys_footprint` before it is relied on. A re-wrapped artifact needs its own digest in the stage identity.

**Thinking control.**
- Gemma 3: none.
- Gemma 4: `<|think|>` at the start of the system prompt. Remove it to disable thinking. E2B/E4B emit no empty thought block when thinking is off ([card](https://huggingface.co/google/gemma-4-E4B-it)) [R].
- Qwen3.5-4B: thinks by default. Qwen3.5-2B: non-thinking by default, and "more prone to thinking loops" ([card](https://huggingface.co/Qwen/Qwen3.5-2B)) [R]. In Ollama, send `"think": false` on `/api/chat`. `/think` and `/nothink` are not supported in Qwen3.5.
- Qwen3-4B-2507 instruct: non-thinking only.

## 4. Fit against the 4 GiB ceiling (about 4.29 GB)

| Candidate | 4k | 8k | Notes |
| --- | --- | --- | --- |
| Gemma 3 4B, projector loaded | marginal (3.9) | marginal (4.0) | Must be measured. Text-only about 3.1–3.2 fits |
| Qwen3.5-4B | over (4.2 [M, MLX]) | over (4.6 [M]) | Text-only about 3.3–3.5 [E] might fit |
| Qwen3.5-2B Q4 | fits (2.4) | fits (2.5) | Weakest English instruction following |
| Gemma 4 E2B / E4B | over | over | Excluded on this Mac at this ceiling |
| Gemma 3 1B | fits | fits | Malayalam scores near chance. Floor control only |

## 5. What no source shows

- Any Malayalam *editorial* or highlight-selection ability, for any compact model.
- A per-language Malayalam score for Qwen3.5 (any size) or Gemma 4 (any size). Belebele `mal_Mlym` alone for any candidate.
- Any result on code-mixed or romanised Malayalam, or on ASR-noisy Malayalam transcripts, for any candidate.
- JSON-schema validity or enum-choice quality in Malayalam prompts for any candidate.
- Ollama memory or speed on an M4 Air for Gemma 3 4B or Qwen3.5. Whether Ollama v0.40.21 keeps the projector resident for text-only requests.
- The Gemma 3 tokenizer on Clipr's own transcript.
- Sustained (fanless) throughput for any candidate.

## 6. Proposed bounded evaluation (stage 2; do not run without approval)

**Approvals needed:**
1. The model download: `gemma3:4b-it-q4_K_M`, 3,350,272,259 B. Pin the model-layer digest above.
2. The Gemma Terms of Use as a recorded licence decision.
3. Optionally, the runner-up (3,324,173,757 B) as a separate approval.

No provider is called and no new runtime is needed beyond the pinned Ollama v0.40.21. A runtime directory already exists under `storage/models/ollama/runtime`; its approval state was not checked here.

**Input:** only the owner's authorised vlog Sherpa transcript (110 segments, 15.9 min). It is a development diagnostic, not a reference. **EVL-006 (https://youtu.be/r2nlcsUDopQ) is excluded entirely:** not fetched, not transcribed, not used for prompts.

**Steps:**
1. **Blind reference first.** Before any model output exists, the owner, a fluent speaker, marks the 3–6 best candidate IDs from the same `highlights.candidates` list, with one line on why. The list is frozen and hashed.
2. **Arms:**
   - (a) the no-model EDT-013 baseline;
   - (b) Gemma 3 4B as packaged;
   - (c) Gemma 3 4B text-only, if the re-wrap is approved;
   - (d) optionally Qwen3.5-4B with `think:false`.
   - Qwen3-4B-2507 runs only if its stage-1 download was already approved, as a token-cost control.
3. **Settings:** `num_ctx` 4,096 and then 8,192; temperature 0; seed 7; `presence_penalty` 0; per-window enum schema; four nominations per window.
4. **Bias and comprehension controls**, each one run:
   - Three candidate-order permutations per window.
   - One run with the row text shuffled across IDs. If the picks follow position rather than text, the model is not reading.
   - Results reported separately for rows that contain transliterated English.
5. **Size:** at most 2 models × 2 contexts × 4 conditions × 2 windows, which is 32 requests. That is about 15 minutes at the feasibility §4 rate [E].

**Acceptance criteria (each recorded as met or not met, with no averaging across criteria):**
1. **Offline:** zero outbound connections and no ledger change.
2. **Contract:** at least 95% schema-valid on the first attempt, and 100% of IDs offered.
3. **Resources:** peak `phys_footprint` and RSS of the tree at or below 4 GiB at 4k, with 8k reported. Swap-used delta at most 256 MB.
4. **Order stability:** at least half of the picks survive the permutations.
5. **Shuffle control:** fewer picks are kept than with the true text.
6. **Overlap with the owner's blind picks** is reported as hits out of k against the no-model baseline. It is a development signal on a single source with n≈5, **not** an adoption claim.
7. **Free-text reasons:** reasons limited to 80 characters are shown to the owner as an "AI description, not checked" label. AI scores stay separate from the owner's reading.

**Adoption:** only after EVL-014 rights-cleared vlogs and an independent fluent rater.

**New pending work:**
- Measure the Gemma 3 tokenizer on the same transcript, using `prompt_eval_count` from a dry request, which needs no extra download.
- Verify whether the projector stays resident.
- Get a rights-cleared code-mixed Malayalam-English test transcript (shared with CAP-012).

Provider usage: none, before or after.
