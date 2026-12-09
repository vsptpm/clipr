# Local visual evidence on the MacBook Air M4: design proposal

December 9, 2026 · EDT-013 (M0, provider independence), EVD-009, EVD-021, LFA-007, AUD-001, BUG-002, BUG-003 · proposed new task **EVD-027** · Research only. No model, runtime or dataset was downloaded, installed or run. No provider was called. The held-out source of EVL-006 was not touched.

**Labels.** **[M]** measured by someone, with a link. Nothing marked [M] was measured on this Mac. **[R]** a registry, API or model-card fact read today. **[E]** my estimate, with the method.

## 1. Why, and which task

The owner's vlog (`Hd0DQzywopU`, 480p, 957.5 s) is a **development diagnostic only**. The provider nominated 2 clips of 5. It placed the milk boil-over at 1016–1076 s on a 958 s source, so local validation rejected it correctly (EVD-024). The saved report has **0 timed observations** because the default schema asks for none, and its summary did not match the footage (BUG-003). Local signals did not rank the event either. By boundary density it ranked 29th of 940 windows, by audio transients 1,630th of 1,916, and its motion was only slightly above average. The coverage map left 897.6 s without evidence, and no target covered 862–880 s ([SPRINT_9.md](SPRINT_9.md), [BENCHMARKS.md](BENCHMARKS.md)). The boil-over time was found by looking at the footage. It must not be used as a discovery input, a prompt example or a tuning target.

**Task fit.** Several tasks cover parts of this: EDT-013 (provider-independent discovery, currently transcript-led), EVD-021 (frame checks for uncovered intervals), LFA-007 (frame survey sampled by shot, with a reserved share for late intervals), AUD-001 (sound events as evidence), and BUG-002/BUG-003 (descriptions that do not match the footage). **None covers a local vision model.** Proposal: **EVD-027 · Opt-in local visual evidence. A local vision-language model and an audio-event model produce contract observations and verify descriptions, with no cloud. Milestone M1, pulled forward like EVD-009 because it affects current owner use.** It depends on EVD-018, EVD-022, the stage store, and approval of the artifacts in §7.

## 2. Runtime: MLX-VLM

| Item | Finding |
| --- | --- |
| Version | **0.8.4**, released 2026-12-07. Requires Python ≥3.10, `mlx>=0.32.4`, `transformers>=5.14.0`, plus opencv, fastapi, mlx-audio and llguidance ([PyPI](https://pypi.org/project/mlx-vlm/)) [R] |
| Repository, licence | **MIT**. GitHub now redirects `Blaizzy/mlx-vlm` to `Neywa-Labs/mlx-vlm`, last pushed 2026-12-08 [R] |
| Model families (source directories) | `qwen3_vl`, `qwen3_5`, `smolvlm`, `gemma3`, `gemma4`, `fastvlm`, `internvl_chat`, `moondream2`, `moondream3`, `minicpmv4_6`, `siglip` and many more ([models dir](https://github.com/Blaizzy/mlx-vlm/tree/main/mlx_vlm/models)) [R] |
| Video, multiple images | `--video file --fps 1.0`. The README lists video for Qwen2/2.5-VL, Idefics3, LLaVA and LLaVA-OneVision. **Qwen3-VL and Qwen3.5 video is not stated.** Multiple images: repeated `--image`, or a list with `num_images` ([README](https://github.com/Blaizzy/mlx-vlm)) [R] |
| Memory controls | `--max-kv-size`, `--kv-bits`, `--kv-group-size`, `--min-pixels`/`--max-pixels`, `resize_shape`, `--prefill-step-size` (default 2048), vision feature cache, server `/unload` [R] |
| Structured output | `json_schema` through `response_format` on the OpenAI-compatible server [R] |
| Dependency weight | Heavy: transformers 5, opencv, fastapi, an audio stack. Install it in an **isolated runtime outside Clipr's `.venv`**, as sprint 10 did for Sherpa. Size not measured, about 0.5–1 GB [E: typical wheel sizes] |

Measured Apple-silicon speeds:

| Model | Hardware | Result | Source |
| --- | --- | --- | --- |
| Qwen3-VL-4B-Instruct 4-bit, text prompt | **M4 10-core GPU, 16 GB**, oMLX 0.2.8 | 1k context: PP 411 / TG 37 tok/s, **3.6 GB peak**. 4k: 377 / 29.7, **4.0 GB** | [run](https://omlx.ai/benchmarks/wzpmndv0), [4k](https://omlx.ai/benchmarks/rv5oytkd) [M] |
| Qwen3-VL-Embedding-2B 4-bit (proxy for the 2B decoder) | M4 10c, 16 GB | 1k: PP 889 / TG 63, 2.5 GB | [run](https://omlx.ai/benchmarks/sjydkyes) [M] |
| Qwen3-VL-4B, images | M4 Max, 128 GB | Cold request 0.8 s at 224², 1.2 s at 448², 2.1 s at 1024² | [vllm-mlx paper](https://arxiv.org/html/2601.19139v1) [M] |
| Qwen3-VL-4B, 10 s video | M4 Max | 4 frames: 2.4 s, 3.8 GB. 8 frames: 3.6 s, **4.6 GB**. 16 frames: 5.8 s, 6.2 GB | same [M] |
| Mage-VL 4-bit (Qwen3-4B text backbone), image | M4 16 GB | 30.6 tok/s decode, **4.65 GB image peak** | [card](https://huggingface.co/sr29/Mage-VL-mlx-4bit) [M, vendor] |

Reading: the oMLX runs are text-only, so they exclude the vision encoder. A 4B vision model with images reaches about 4.6 GB, above Clipr's 4 GiB child ceiling (`CLIPR_LOCAL_MAX_MEMORY_BYTES`). **A 2B model is the realistic first size.** Its peak with about 1k tokens of images is about 2.6–3.2 GB [E: 2.5 GB text proxy, plus vision activations].

## 3. Compact vision models that fit beside the app

Sizes are exact repository byte totals from the Hugging Face API, read today [R].

| Model | Params | Artifact (bytes) | Licence | Video / time | Grounding | Apple speed | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **Qwen3.5-2B** (native vision) | 2B | `mlx-community/Qwen3.5-2B-4bit` **1,749,081,927** (sha `674aaa7240`; 297 vision tensors confirmed). Ollama `qwen3.5:2b` 2.7 GB | **Apache-2.0** | Video on the card. VideoMME 69.0 and MVBench 64.9, both thinking mode only [R, vendor] | Not stated | Unmeasured; 2B class ≈ Embedding-2B row [E] | **HallusionBench 51.3 non-thinking**, 58.0 thinking [R, vendor]. Non-thinking by default. The same tokenizer family was measured for Malayalam in EDT-013 (3.92 tokens per word) |
| Qwen3-VL-2B-Instruct | 2B | MLX 4-bit **1,798,023,774** (sha `9c4f5209e5`). GGUF Q4_K_M 1,107,409,952 + mmproj Q8 445,053,216. Ollama `qwen3-vl:2b` 1.9 GB | Apache-2.0 | Text–timestamp alignment, "second-level indexing" (card claim) | "Stronger 2D grounding" (claim) | Unmeasured [E as above] | [card](https://huggingface.co/Qwen/Qwen3-VL-2B-Instruct). The strongest alternative |
| Qwen3-VL-4B-Instruct | 4B | MLX 4-bit 3,109,732,071. Ollama 3.3 GB | Apache-2.0 | As 2B | As 2B | 3.6–4.0 GB text, about 4.6 GB with 8 frames [M] | **Over budget** with images |
| Gemma 4 E2B-it | 2.3B effective, 5.1B with embeddings | MLX 4-bit 3,583,088,661 (includes an audio tower). Ollama 4.6 GB | Card: Apache-2.0 (MLX registry tag says "gemma"; check) | Video ≤60 s at 1 fps; also takes audio | — | Unmeasured | Weights alone near the ceiling. Best measured Malayalam tokenizer |
| Gemma 3 4B-it | 4.3B | MLX 4-bit 3,439,897,526. Ollama 3.3 GB | Gemma Terms | Images only | — | Unmeasured | Over budget with images; restrictive terms |
| SmolVLM2 2.2B / 500M / 256M | 2.2B / 0.5B / 0.26B | MLX bf16 4,498,568,233 / 1,019,926,804 / 517,928,208 | Apache-2.0 | Video. 2.2B: Video-MME 52.1, MLVU 55.2. Card: "5.2GB of GPU RAM for video" | — | Unmeasured | 2.2B too large in bf16. 500M is a fallback. The card warns of fluent but inaccurate content |
| Moondream 2 / 3 preview | 1.9B / 9B MoE | 3,858,029,923 (repo holds several revisions) / 47.6 GB | Apache-2.0 / other | No video | `detect`, `point` | Unmeasured | 2 is useful for object presence. 3 is far too large |
| Apple FastVLM 0.5B / 1.5B | 0.8B / 1.5B | 1,529,997,227 / 3,830,897,355 | **apple-amlr: "exclusively for Research Purposes"** | No | — | Claims 85× faster TTFT than LLaVA-OV-0.5B | **Excluded on licence.** MobileCLIP is excluded for the same reason |
| InternVL3 1B / 2B | 1B / 2B | MLX 4-bit 975,566,831 / 1,622,999,703 | MIT plus Qwen2.5 Apache-2.0 (card) | Video code on the card | — | Unmeasured | Older (April 2025) |
| MiniCPM-V 4.6 | about 1B (SigLIP2-400M + Qwen3.5-0.8B) | MLX 4-bit 2,177,912,787 | Apache-2.0 | Video (`max_num_frames`) | — | Card claims about 1.5× Qwen3.5-0.8B throughput | Hallucination figures only in charts |

**Hallucination on action verification.** No published result covers "is the milk boiling over?" with these small models. Event-hallucination benchmarks show open video models leaning on language priors. 7–8B models score only 60–65% on EventHallusion before debiasing ([EventHallusion](https://arxiv.org/abs/2409.16597), [VADER](https://arxiv.org/pdf/2608.08622)) [M]. A 2B model will be worse [E]. The design therefore assumes a **yes-bias**. It requires frame-indexed answers, contrastive questions and negative controls (§4e), and it never treats one yes as evidence.

## 4. Audio-event hints

| Model | Formats and exact artifact | Size | Licence | Cost and accuracy |
| --- | --- | --- | --- | --- |
| **YAMNet** (MobileNetV1, 3.7M weights, 521 AudioSet classes) | Keras `yamnet.h5` ([upstream](https://github.com/tensorflow/models/tree/master/research/audioset/yamnet)). LiteRT `litert-community/MediaPipe-AudioClassifier-YAMNet/yamnet.tflite` **4,126,810 B**, first party. ONNX fp16 `audiojs/yamnet/yamnet.fp16.onnx` **7,495,175 B**, third-party conversion: top-1 matched on 49 of 49 patches, maximum difference 3.6e-3 against Keras | 4–8 MB | Apache-2.0 for weights. Class names CC BY-SA 4.0. AudioSet labels CC BY 4.0 [R] | 69.2M multiplies per 0.96 s patch at a 0.48 s hop: about 7,500 patches, about 5×10¹¹ multiplies per hour, so **under about 30 s of CPU per audio hour** [E]. Balanced mAP **0.306** [R]. Trained on weak, clip-level AudioSet labels, so placement is coarse (about 0.5–1 s) and rare classes are weak [E] |
| PANNs CNN14 | PyTorch `Cnn14_mAP=0.431.pth` 327,428,481 B. A `DecisionLevelAtt` variant gives frame-level output ([Zenodo](https://zenodo.org/records/3987831)) | 327 MB | Weights **CC-BY-4.0**; code MIT | mAP 0.431. About 80M params, roughly 20× YAMNet's compute [E]. Needs PyTorch |
| BEATs | PyTorch checkpoints on OneDrive ([repo](https://github.com/microsoft/unilm/tree/master/beats)) | About 90M params; size unverified | Repo licence file (MIT, not re-read) | Stronger tagger. Hosting is not pinnable; mAP published only as images |
| LAION-CLAP (zero-shot, text-queried) | `laion/clap-htsat-unfused/pytorch_model.bin` 614,525,833 B; `larger_clap_general` 776,444,665 B | 0.6–0.8 GB | Apache-2.0 [R] | Free-text queries such as "milk boiling over, hissing". Needs PyTorch. Zero-shot accuracy on rare kitchen sounds unmeasured |
| Microsoft CLAP | `CLAP_weights_2023.pth` 689,950,036 B | 690 MB | Registry says MS-PL | As above |

YAMNet classes relevant here, verified in the class map: Boiling (450), Sizzle (484), Frying (361), Pour (443), Fill with liquid (446), Liquid (438), Splash (439), Steam (290), Hiss (79), Water (282), Clapping (58), Applause (62), Cheering (61), Laughter (13), Chant (27), Bell (195), Music (132), Speech (0). **`onnxruntime` 1.32.0 is already installed in `.venv`**, so the ONNX file adds no runtime. It takes log-mel patches of shape [n, 96, 64], which Clipr computes with numpy. The LiteRT file is first party but needs a new runtime (`ai-edge-litert`).

## 5. Pipeline design (opt-in, local only, `CLIPR_LOCAL_VISUAL=1`)

Each step is a stage in `engine/stages.py`. The key covers source revision, kind, span, settings (model ID and sha, prompt version, frame size) and `needs`. The worker's `Cancelled` stops a stage between windows. A rerun reuses completed windows and invalidates only stages whose inputs changed. Source media stays read-only, frames are decoded to staging, and every subprocess takes a list of arguments.

| Step | What it does | Bound |
| --- | --- | --- |
| a. Shot index | Reuse `shot_index.load` (cached per file revision). Merge shots into **windows of 2–10 s**, never across a gradual change mid-window | Vlog: 9.2 s once [M, BENCHMARKS] |
| b. Frames | Decode **timestamp-labelled frames** with FFmpeg at 448×252 (from 854×480, about 112 vision tokens each [E: 32 px per token after a 2×2 merge]). Survey: 4 per window (start, middle, ¾, end). Verification: 2 fps over ±6 s. Times come from the shot-index PTS clock, never from the model | Tens of seconds of decode per source [E] |
| c. Hints | YAMNet over the whole track: per-window maxima for the classes in §4. Local transcript cues (Sherpa or Whisper) as text, e.g. words for overflow, boiling, clapping. Motion and scene scores from `evidence_coverage.visual_priority`. **Hints only order work and pick verification candidates. They never skip a window and never become findings** (AUD-001: loudness never selects) | Under 1 min [E] |
| d. Full survey | **Every window gets one model call**, whatever its score. Order: first and last 10% first, then the closing third, then the rest by hint priority. If the time budget stops early, the coverage report says which windows were not surveyed. Quiet windows (no speech, below −40 dB) are never dropped. Output per window: ≤40-word description, objects, actions, and `state_change: yes/no/unsure` with frame indices | About 120 windows for the vlog [E: 958 s at about 8 s each] |
| e. Action verification | Candidates come from survey state changes, hint peaks (boiling, sizzle, applause, cheering, laughter) and transcript cues, at most **K = 16 per source**, with a quota of ≥4 from the last third. Per candidate: one yes/no question naming the event, its **contrastive** (e.g. "is the pot's contents still below the rim in every frame?"), and a per-frame index question. Accept only if both answers agree, the frame indices are consistent and the event is absent in a control window from elsewhere in the source | 3 calls per candidate |
| f. Description check | Split each generated description (scene, clip summary, provider copy) into **atomic claims**: objects, actions, places. Ask the verifier each claim on the claimed interval and on one control interval. **Kept** = yes in the interval and no in the control. **Unverified** = everything else, shown labelled as BUG-003 already does. A claim that is never visible is removed from active copy (as `temporal_evidence.ground` already does). A CLIP-style similarity check (SigLIP2-base, 1.5 GB, Apache-2.0) is phase 2 and is not part of the first approval | ≤5 claims per clip |

**Outputs.** Verified events become `timedObservations` rows through `observation_contract.validate_rows`, with real source seconds from frame PTS, kind (`state-change`, `completion`, `reaction`, `audio-event`), modality `picture` or `sound`, and timing `approximate` (or `uncertain` if only the survey saw it). **Contract change needed:** add an origin such as `local-model`. Today `temporal_evidence.ground` treats every origin other than `model` as reviewed, and `editorial_quality.REVIEWED` names the human origins. A local-model row must count as **unreviewed** model evidence (new defect to record: EVD-028). Survey descriptions go to a separate cached artifact, not into the contract. The coverage map (EVD-022) then reports surveyed against unsurveyed seconds per third.

**Resource rules.**
- **Strictly serialised:** ASR finishes and unloads (Sherpa peak 1.1 GiB), then YAMNet, then the vision model. Nothing heavy runs alongside it.
- One supervised child process per run. Its memory is capped through MLX's memory and cache limits and an RSS watchdog at `CLIPR_LOCAL_MAX_MEMORY_BYTES`. Kill and mark failed, never fall back to the cloud.
- At most 8 images per request and a 4k-token request cap.
- **Time estimate (2B, 4-bit):** survey ≈ 3–4 s per window. That is about 760 prompt tokens at about 800 tok/s plus 1–2 s of vision encoding plus about 60 output tokens at about 55 tok/s [E from the rows in §2]. Total ≈ **25–40 s per minute of 480p video**. Add verification ≈ 3 min per source and a 1.3× allowance for the fanless Air throttling. The 16-minute vlog would take about **10–14 min**, at a **peak of about 3 GB** [E]. A 1-hour source would take about 35–50 min, so it runs as a background job with resume.

## 6. Controlled comparison plan

**Baseline.** No new Gemini calls. Use only saved provider reports:
- the food and travel fixtures, with known events: plating 154–160 s, dish 166 s, arch 104–114 s (EVD-009), with frame-checked rows from EVD-016;
- the owner's vlog report: 0 timed observations, 2 nominations. **This is a diagnostic, not independent evidence.**

Release evidence needs the rights-cleared EVL-014 V1–V3 fixtures. These are not yet chosen, which blocks independent evaluation. Annotations must be made **before** the local run, and by someone other than the person tuning prompts, where possible.

| Metric | Definition | Kind of evidence |
| --- | --- | --- |
| Event recall | Annotated payoffs with an accepted local observation overlapping by ≥1 s, against the saved baseline | Measured against annotations. Developer judgement if the developer annotated |
| Timestamp error | Median absolute start and end error in seconds | Measured |
| Description precision | Share of atomic claims a reviewer confirms on decoded frames (sample ≥50 claims per arm, blind to arm) | **Independent human rating** only if the reviewer did not build or tune it; otherwise developer judgement |
| False-yes rate | Share of "yes" answers on negative-control windows | Measured |
| Quiet and late coverage | Share of seconds surveyed in the last third and in speech-free or below −40 dB windows | Measured (the target is 100%) |
| Cost | Wall time per source minute, peak RSS, thermal state, 0 provider calls | Measured on this Mac |

AI scores are recorded beside these and never count towards a gate. Results from the autonomous route stay separate from human-assisted ones. Prompts are frozen before the fixture run. The held-out source of EVL-006 is never used.

## 7. Recommended first approval

| Artifact | Exact item | Size | Licence |
| --- | --- | --- | --- |
| Vision model | `mlx-community/Qwen3.5-2B-4bit` at commit `674aaa7240…` (pin the full sha at download) | **1,749,081,927 B** (1.63 GiB) | Apache-2.0 |
| Runtime | `mlx-vlm==0.8.4` and its dependencies, in an isolated venv outside `.venv` | About 0.5–1 GB [E] | MIT (dependencies to be listed at install) |
| Audio-event model | `audiojs/yamnet` `yamnet.fp16.onnx` at commit `32997c946a…`, plus upstream `yamnet_class_map.csv` | **7,495,175 B** + about 14 KB | Apache-2.0 weights; class names CC BY-SA 4.0 |

Alternatives if the owner prefers:
- Vision: `mlx-community/Qwen3-VL-2B-Instruct-4bit`, 1,798,023,774 B, Apache-2.0, which has native timestamp alignment.
- Audio: the first-party LiteRT YAMNet, 4,126,810 B, Apache-2.0. It needs `ai-edge-litert`.

Not recommended now: 4B vision models (over the memory ceiling with images), FastVLM and MobileCLIP (research-only licence), Gemma 4 E2B (3.58 GB of weights).

**Not verified:** any speed or memory of a 2B vision model with images on an M4 Air; Qwen3.5 video support in MLX-VLM; small-model accuracy on action yes/no questions; YAMNet recall for "Boiling" on real kitchen audio; the dependency size of MLX-VLM; BEATs parameters and licence text; the Gemma 4 E2B licence conflict between the card and the registry tag.
