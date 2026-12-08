# Offline runtimes and recognition on M4

## Can a local editorial model fit and remain offline?

### Takeaway
A small quantized text model is technically plausible on the 16 GiB M4, but is not available in the current installation or verified for Clipr's editorial task. Prototype a single 3–4B quantized text model in an explicit, separately approved runtime; retain a no-LLM candidate baseline and do not treat small-model language support as proven Malayalam editorial competence.

### Cited Findings
- MLX LM provides local text generation on Apple Silicon, quantization, streaming, prompt caching, bounded rotating KV cache and configurable prefill steps. Its examples accept a model repository identifier; use an existing absolute local artifact path for a no-download adapter. Small KV limits trade quality for memory, so an arbitrarily truncated cache is unsafe for editorial completeness. [MLX LM upstream](https://github.com/ml-explore/mlx-lm)
- MLX shares CPU/GPU arrays through unified memory; this is not a separate 16 GiB GPU allocation in addition to system RAM. [MLX unified-memory documentation](https://ml-explore.github.io/mlx/build/html/usage/unified_memory.html)
- Ollama supports Apple GPU acceleration through Metal. macOS Docker does not provide its GPU path; use the native runtime. No Apple Neural Engine benefit is established by these claims. [Ollama hardware](https://docs.ollama.com/gpu), [Ollama local FAQ](https://docs.ollama.com/faq)
- Ollama accepts a JSON schema in `format` and recommends independently validating returned JSON. Schema validity does not establish factual truth or valid candidate membership. [Ollama structured output](https://docs.ollama.com/capabilities/structured-outputs)
- Ollama's API exposes bounded generation options, explicit thinking selection and `keep_alive=0` for immediate unloading. Its generation response includes load/prompt/decode durations and token counts, enabling a real benchmark without invented throughput. [Ollama generate API](https://docs.ollama.com/api/generate)
- Ollama has local-only mode (`OLLAMA_NO_CLOUD=1`), loopback binding by default, configurable `OLLAMA_MODELS`, and explicit concurrency controls; parallel requests multiply cache memory. Keep one model and one request, disable cloud and web tools, and reject remote endpoints/cloud model names. A local daemon is not automatically a child of Clipr's supervised process tree. [Ollama local FAQ](https://docs.ollama.com/faq)
- Current Ollama documentation chooses 4k context below 24 GiB VRAM and warns larger contexts use more memory. Context length must be explicitly pinned by the adapter rather than inherited from user configuration. [Ollama context length](https://docs.ollama.com/context-length)
- An illustrative candidate, Qwen3-4B, is Apache-2.0, has 4B parameters, supports a non-thinking mode and claims broad multilingual coverage; the card does not demonstrate Malayalam Clipr highlight selection. Its advertised large native context is not a feasible RAM allocation guarantee. [Original model card](https://huggingface.co/Qwen/Qwen3-4B)
- The current Ollama `qwen3:4b` Q4_K_M tag is displayed as **2.5 GB** with short manifest ID `359d7dd4bcda`; `qwen3:8b` is **5.2 GB**, ID `500a1f067a9f`. These are registry-reported artifact sizes as viewed December 8, not a download or measured resident memory. Before any approved acquisition resolve full immutable digests, license, total exact byte count and all required files; tags can move. [4B registry](https://ollama.com/library/qwen3:4b), [8B registry](https://ollama.com/library/qwen3:8b)
- Gemma 3 4B IT is another possible comparison, but has a distinct Gemma license and vision components; it is not needed for the first transcript-only prototype and is not selected. [Original Gemma card](https://huggingface.co/google/gemma-3-4b-it)

### Inferences
- Prefer an Ollama prototype first if fast schema-constrained experimentation is the goal; prefer a supervised MLX child if integrating memory/cancellation into existing Clipr worker limits is more important. Either adapter must return the same candidate selection contract. Neither runtime is installed here, and neither was invoked.
- Do not install both formats/caches for the same trial. Choose exactly one reviewed model artifact and runtime after approval. MLX weights and Ollama/GGUF packages are distinct; one is not a direct substitute for the other.
- First trial should cap total tokenizer-measured context at 4,096 tokens, including schema/output allowance, and use bounded transcript windows with overlap. Consider 8k only after memory and recall measurements. Local tokenization of Malayalam can differ greatly from English; never approximate capacity by transcript bytes or source minutes alone.
- Explicitly disable thinking when the selected model supports it, allow a small output, and reject invalid/truncated output without unbounded repair loops. This proposal is a trial setting, not a production default change.
- Fully offline must be verified with network disabled after local files are provisioned. A local service may still expose cloud options or attempt downloads if a name is unresolved. Resolve only pre-existing hash-verified files and fail closed on missing models.

### Gaps
- No local LLM was run; no tokens/s, editorial accuracy, Malayalam comprehension, stable-schema success rate, thermal performance or measured memory figure exists. Broad multilingual model-card claims cannot close those gaps.
- A precise immutable MLX artifact size has not been selected. Any future proposal needs an artifact manifest and download approval first.

## Which recognition and vision artifacts can Clipr reuse?

### Takeaway
Reuse the approved Windows artifacts before acquiring another recognizer. English has a production CPU INT8 path; Malayalam remains experimental and has unresolved conversational/code-switch and timing quality. MLX Whisper is a distinct future experiment, not a way to load the existing CT2 file unchanged.

### Cited Findings
- Clipr's actual loader uses `WhisperModel(..., device="cpu", compute_type="int8", local_files_only=True, cpu_threads=2 by default)`. Transcript backends are extensible through `(make, identify)` adapters, with shared chunking/caching/recovery. The current public registry contains only `faster-whisper`. [Local loader](../../engine/providers.py), [Transcript architecture](../../engine/transcript.py)
- Studio uses the configured local model directory when present, or defaults to Small for English only. It intentionally does not use Small as an automatic Malayalam default. Supplied subtitle files work without ASR model weights. [Studio model selection](../../studio/store.py)
- Approved direct transfers: full `storage/models/faster-whisper-small/` with model.bin **483,546,902 bytes** and config/tokenizer files; full `storage/models/vegam-whisper-medium-ml-int8/` with model.bin **784,900,980 bytes**; Sherpa `model.int8.onnx` **197,595,555 bytes**, `tokens.txt` **67,605 bytes** and artifact manifest; configured YuNet ONNX file and its license/hash record. Do not transfer Windows runtimes/venvs or database. [Exact hashes and transfer inventory](../../docs/MACOS_SETUP.md)
- M4 native imports were verified for faster-whisper 1.2.1 / CT2 4.9.2. Actual ASR/face inference awaits model transfers. Native Sherpa runtime/wheel replay remains unverified; ONNX data portability does not establish backend loading. [M4 assessment](../../docs/M4_BENCHMARKS.md)
- Current CT2 upstream explicitly documents an **experimental** MPS backend, selected with `device="mps"`; auto still chooses CPU. FP16 is recommended, and some INT8 requests map to FP16 while explicit native INT8 variants remain experimental. This does not prove Faster Whisper plus every needed operator works on this host or preserve existing decode decisions. [CT2 hardware support](https://opennmt.net/CTranslate2/hardware_support.html)
- MLX Whisper accepts local MLX models or repository IDs (the latter automatically download); supports word timestamps; conversion expects original OpenAI/PyTorch checkpoints and writes MLX weights/config. Existing CT2 INT8 model.bin is not its documented conversion input. [MLX Whisper upstream](https://raw.githubusercontent.com/ml-explore/mlx-examples/main/whisper/README.md)
- Historical **Windows** English: Small scored 6.5% WER on the court source; personal-alpha recognition cost 18.6 minutes/source-hour. These are not matched M4 figures. [M4 cross-host table](../../docs/M4_BENCHMARKS.md), [Alpha results](../../docs/PERSONAL_ALPHA.md)
- Historical **Windows** Malayalam read-speech pilot: Sherpa 5.68% CER / 22.09% WER, 0.102 RTF, 513 MiB peak; Vegam 7.88% / 32.56%, 1.671 RTF, 1,932 MiB. The sample was 12 FLEURS clips, with possible training overlap. Neither recognizer recovered the 69 exact Latin-script reference words on constructed mixed clips. [Pilot](../../docs/SHERPA_MALAYALAM_PILOT.md)
- The experimental hybrid recovered 56/69 Latin words on constructed transitions but was slower/worse than Sherpa on monolingual Malayalam; natural code-switching remains unmeasured. Sherpa CTC token emissions are anchors, not acoustically verified word starts/ends. Inferred group ends must not become animated-caption timing without independent alignment evidence. [Follow-up study](../../docs/MALAYALAM_HYBRID_RESEARCH.md)
- YuNet remains an optional CPU face detector in Clipr. ONNX Runtime exposing CoreML does not imply the Sherpa/OpenCV path automatically uses GPU or Neural Engine. [M4 model assessment](../../docs/M4_BENCHMARKS.md)

### Inferences
- Stage offline English discovery first using imported transcript/SRT or transferred Small model. Malayalam feasibility is conditional on an approved Sherpa adapter plus unseen, independently timed conversational references. Do not silently route the user's Malayalam vlog through Small.
- Retain local source identity, recognizer model/settings hashes and timing provenance in transcript cache keys. A change to MLX, CT2 MPS, language routing or compute type must invalidate incompatible recognition caches and be measured separately.
- A provider outage need not block ASR, manual cuts or export. Missing local weights is a separate local configuration constraint and should be stated honestly instead of silently downloading a model.

### Gaps
- No approved recognizer or face artifact is present in the Mac paths checked today. No new model was downloaded or transferred during this research. Mac Malayalam speed/accuracy, CPU-vs-MPS ASR and MLX transcription remain unknown.

## What resource envelope is credible on this Mac?

### Takeaway
Use serialized stages and small transcript windows; “16 GiB Mac” does not mean 16 GiB is free for a model. A 3–4B 4-bit trial is plausible under careful admission, while 7–8B requires a larger explicit resource decision and is unsuitable under the current 4 GiB job limit.

### Cited Findings
- Read-only snapshot on December 8: available memory **4.47 GiB**, free project-volume storage **74.51 GiB**; `ollama` executable, `mlx`, `mlx_lm`, Small/Vegam/Sherpa model paths and `models/` are absent. Measured with psutil/importlib/path existence and shutil; this is a momentary snapshot, not a sustained guarantee. Earlier M4 audit also found 4.3–4.5 GiB available while desktop apps were running. [Prior environment record](../../docs/M4_BENCHMARKS.md)
- Clipr currently monitors a **4 GiB process-tree memory ceiling**, has two processing threads and a 1 GiB estimated temp-step budget. macOS launcher reserves **40 GiB disk**. These are polling/admission safeguards, not OS-hard quotas, and a separately running Ollama daemon is outside child-tree RSS monitoring unless explicitly accounted for. [Resource implementation](../../engine/workspace.py), [Setup](../../docs/MACOS_SETUP.md)
- Qwen3-4B configuration has 36 layers, 8 KV heads and head dimension128. [Original configuration](https://huggingface.co/Qwen/Qwen3-4B/blob/main/config.json)

### Inferences
- Raw 4-bit weight lower bounds, not artifact/RSS measurements: 3B=1.40 GiB; 4B=1.86 GiB; 8B=3.73 GiB. Quantization scales, mixed-precision tensors, tokenizer/runtime, activations, prefill and cache add overhead. Registry examples are 2.5/5.2 decimal GB for Qwen3 4B/8B Q4_K_M. A plausible planning budget is 3–5 GiB for a bounded 4B run, 6–9 GiB for 8B; these **must be measured**, not asserted as guaranteed fit.
- For the cited Qwen3-4B architecture, ordinary fp16 KV storage estimate is `2 × 36 × 8 × 128 × 2 × tokens` bytes: 576 MiB at4,096 tokens, 1.125 GiB at8,192. This excludes cache metadata, padding, activations and prefill peaks; it is model-specific, not a universal LLM formula. Quantized cache can reduce it but adds a separate quality variable.
- Since available RAM is only4.47 GiB now, do not execute ASR and editorial LLM concurrently. Run transcript chunking, unload ASR, admit one LLM, unload it, then render. Keep browser/API small and respect memory pressure/swap deltas; reject or pause on insufficient headroom rather than using swap as capacity.
- A fresh 2.5 GB model could fit the observed disk headroom while keeping40 GiB free, but conversion can retain full-precision input plus quantized output and multiple caches. Prefer one approved prequantized immutable artifact, configurable SSD location, no duplicated Hub/Ollama/MLX packages, inspect exact byte sizes before approval, and bound/clean owned prompt caches.
- No local LLM needs video frames for the first editorial stage. Existing FFmpeg shot boundaries, silence/activity measurements and sparse face evidence can remain lightweight local signals, avoiding a concurrent vision-language model on this16 GiB machine.
- Future acceptance study: identical authorized transcripts/fixtures; 3B/4B (and8B only after budget review); cold/warm latency, tokenizer-measured prompt tokens, peak tree RSS plus runtime GPU accounting, macOS memory pressure/swap, free disk, 15–30minute sustained AC workload; schema validity, offered-ID membership, boundary/length validity and independent standalone/payoff/non-misleading ratings. Preserve unknown results; no current token/s or thermal advantage is established.

### Gaps
- No memory allocation or LLM benchmark was run; the host is currently not ready for autonomous offline highlights. Current4GiB ceiling may exclude even4B peaks and must not be raised silently. Exact Metal allocation accounting, cancellation semantics for daemon inference and Mac memory-pressure admission need implementation decisions.
