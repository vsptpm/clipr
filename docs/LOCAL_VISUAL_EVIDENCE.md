# Local visual evidence on the MacBook Air M4: design proposal

December 9, 2026 · EDT-013 (M0, provider independence), EVD-009, EVD-021, LFA-007, AUD-001, BUG-002, BUG-003 · proposed new task **EVD-027** · Research only. No model, runtime or dataset was downloaded, installed or run. No provider was called. The held-out source of EVL-006 was not touched.

## Sprint 12 result (December 10)

Built and measured on the Mac with Qwen 3.5 2B and Gemma 3 4B and YAMNet. Neither vision model found the Paalukachal boil-over: interest is saturated, the change field does not discriminate, nominations fall in the earliest windows, and verification passes trivial poses (EVD-030 to EVD-032). YAMNet labels the vlogs as music. Shot and audio cues do not beat uniform sampling at reduced budgets. Not usable for autonomous discovery yet. Measurements: [SPRINT_12.md](SPRINT_12.md#phase-4--local-vision-evd-027).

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

---

## 8. December 10 follow-up

December 10, 2026 · EVD-027 (design), EVD-028 (prerequisite), AUD-001, LFA-007, EVD-021, EDT-013/EDT-014 (selector flow) · Research only. **No weights, packages or datasets were downloaded, nothing was installed and no model was run** (performance measurements were running on this Mac). No Gemini or Google AI request. Studio, the database and `storage/` were not touched. The held-out source of EVL-006 was not looked up or touched. The labels from the top of this document apply: [M] measured by someone else, with a link; [R] read today from a registry, API or card; [E] my estimate. **Uncertain** marks a fact I could not confirm.

### 8.1 What changed since December 9

1. **Clipr already ships a runtime that can run the recommended vision model.** The local selector (EDT-014) starts its own Ollama 0.40.21 child on a loopback port, with pinned layer digests, the cross-process `heavy_slot` lock and the `admit` memory check (`engine/local_selector.py`). Ollama lists `qwen3.5:2b` and `qwen3-vl:2b` with **Text and Image** input ([qwen3.5 tags](https://ollama.com/library/qwen3.5/tags), [qwen3-vl tags](https://ollama.com/library/qwen3-vl/tags)) [R]. Using it removes the 0.5–1 GB mlx-vlm/transformers 5 runtime from the first approval. MLX-VLM stays the fallback for its finer memory controls.
2. **A measured 2B row on the same chip class.** Qwen3.5-2B 4-bit on an **M4, 10-core GPU, 16 GB** (oMLX 0.2.6, macOS 26.3, text only): 1k context PP **1,044** / TG **85.1** tok/s, **2.5 GB** peak; 16k: 962 / 67.9 tok/s, 3.0 GB ([run](https://omlx.ai/benchmarks/zsqc1avv)) [M]. It excludes the vision encoder. The machine may be a Mac mini rather than a fanless Air (**uncertain**).
3. **MLX-VLM video.** The README still lists video only for Qwen2/2.5-VL, Idefics3, LLaVA, LLaVA-OneVision, Mage-VL and a few others. **Qwen3-VL, Qwen3.5, SmolVLM2, MiniCPM-V and Gemma 3n are not listed** ([README](https://github.com/Blaizzy/mlx-vlm)) [R]. The design therefore never relies on a runtime's video path. Clipr decodes frames itself and sends them as labelled images. This also keeps timestamps on Clipr's PTS clock.
4. **A stronger small audio tagger with ONNX files exists (CED), but its licence conflicts** (§8.3).
5. **Small models are poor at "what changed between frames".** On Vinoground, a temporal counterfactual benchmark of 1,000 short natural video–caption pairs, open-source models score mostly at random chance on the video score ([paper](https://arxiv.org/abs/2410.02763)) [R]. With the EventHallusion result in §3, this changes the verification design in §8.5. Clipr asks a separate **single-frame state question for each frame** and derives the change itself. It never trusts the model's own claim that something changed.

### 8.2 Compact vision models (refreshed)

Sizes are byte totals from the Hugging Face API or Ollama registry manifests, read today [R]. "Event" means whether the model can support detecting that something happens between frames. For every model here that is **unmeasured** for this use. The ratings are [E] from published training scope.

| Model | Exact artifact (bytes) | Licence | Apple-silicon evidence | Video / multi-frame | Structured output | Event vs caption |
| --- | --- | --- | --- | --- | --- | --- |
| **Qwen3.5-2B** | Ollama `qwen3.5:2b-q4_K_M` **1,945,781,181** (model `sha256:20cb277f0967…` 1,274,396,992 + BF16 projector `sha256:5ddf560e3404…` 671,372,768). MLX `mlx-community/Qwen3.5-2B-4bit` 1,749,081,927 (`674aaa7240`). GGUF `unsloth/Qwen3.5-2B-GGUF` Q4_K_M 1,280,835,840 + `mmproj-F16` 668,227,264 | Apache-2.0 | Text: 1,044 / 85 tok/s, 2.5 GB on M4 16 GB [M]. With images: none published | Card reports video (VideoMME 69.0, thinking mode). Multi-image in Ollama and MLX-VLM. Video path not in MLX-VLM's list | Ollama `format` (JSON schema), as the selector already uses. MLX-VLM `json_schema` | Best available: trained on video. Use per-frame states plus contrastive questions. HallusionBench 51.3 non-thinking [R, vendor] |
| Qwen3.5-0.8B | Ollama `qwen3.5:0.8b` 1,322,069,043 (includes a 302,867,776 B draft layer). MLX 4-bit 652,029,391 (`da28692b5f`) | Apache-2.0 | None for images | As above | As above | Survey tier only if 2B is too slow. Weaker [E] |
| Qwen3-VL-2B-Instruct | Ollama `qwen3-vl:2b-instruct-q4_K_M` **1,930,568,325** (model 1,108,016,576 + projector 822,540,352). MLX 4-bit 1,798,023,774 (`9c4f5209e5`) | Apache-2.0 | None for 2B images. 4B: 8 frames 3.6 s, 4.6 GB on M4 Max [M] | Video with "text–timestamp alignment" (card claim) | As above | Strong alternative. Its timestamp alignment is irrelevant here because Clipr supplies the times |
| MiniCPM-V 4.7 1B (new, October 2026) | `mlx-community/MiniCPM-V-4.7-1B-4bit` 2,686,013,834 (`13caa569f7`). Source `openbmb/MiniCPM-V-4.7-1B` 3,129,085,465 | Apache-2.0 | None. Card names llama.cpp and Ollama, not MLX | Multi-image, video `max_num_frames` default 128 | Not stated | SigLIP2 plus a Qwen3.5 backbone. Card claims it beats Qwen3.5-0.8B, with no numbers in text (**uncertain**). Too new to rely on |
| MiniCPM-V 4.6 | MLX 4-bit 2,177,912,787 | Apache-2.0 | None | Video | Not stated | As December 9 |
| SmolVLM2 2.2B / 500M / 256M | GGUF `ggml-org/SmolVLM2-2.2B-Instruct-GGUF` Q4_K_M 1,112,602,656 + mmproj Q8 592,523,200. MLX: bf16 only on mlx-community (2.2B 4,498,568,233; 500M 1,019,926,804; 256M 517,928,208) | Apache-2.0 | None measured. Third-party guide: about 4.5 GB on disk for MLX, unverified | Video-trained. Video-MME 52.1 (2.2B), 42.2 (500M) [R] | Through the runtime's JSON grammar only | Weaker than Qwen3.5-2B on video benchmarks. The card warns of fluent but inaccurate output |
| Moondream 2 (rev `2025-06-21`) | `vikhyatk/moondream2` `model.safetensors` 3,854,538,968 (BF16) | Apache-2.0 | MPS supported. No figures | Single image | No (prompted) | Caption, query, **detect, point**. Useful for "is there a pot / spill" per frame. Cannot compare frames. Its repo calls it the previous generation; Moondream 3 is 47.6 GB, licence "other" |
| Florence-2 base / large | `microsoft/Florence-2-base` 463,221,266 (safetensors); MLX `mlx-community/Florence-2-base-ft-4bit` 169,374,837; large-ft-4bit 509,506,445 | MIT | None | Single image | Fixed task tokens | **Caption, detection, OCR and grounding only. No free-form yes/no questions**, so it cannot verify an event [R: task list on card, from memory, **uncertain**]. A cheap object tagger at most |
| InternVL3.5 1B / 2B | MLX 4-bit 1B 1,097,327,669 (`f9d179a8be`). 2B: source 4,712,778,144; only third-party MLX (`Dadm-n/InternVL3_5-2B-mlx`) or GGUF (`lmstudio-community`, `bartowski`) | Apache-2.0 | None | Multi-image and video code on the card | Runtime grammar | Plausible, but superseded by Qwen3.5 on the same backbone family [E] |
| Gemma 3n E2B-it | `mlx-community/gemma-3n-E2B-it-4bit` 4,502,729,693 (vision and audio); source 10,922,539,343 (gated) | **Gemma Terms** | None. Card: "memory footprint comparable to a traditional 2B model" through offloading | Images at 256 tokens each, "image and video", audio 6.25 tok/s [R] | Runtime grammar | Over the size budget and restrictive terms. Ollama vision support for `gemma3n` is **uncertain** |
| LFM2.5-VL 1.6B / 450M (Liquid) | `mlx-community/LFM2.5-VL-1.6B-4bit` 1,496,383,379; 450M 8-bit 562,161,334 | **"other"** (LFM Open License; revenue-threshold terms, **uncertain**) | None | Multi-image | Runtime grammar | Excluded until the licence is read |
| Apple FastVLM; MobileCLIP2 | 1,529,997,227 (0.5B); `apple/MobileCLIP2-S0` 299,864,852 | **apple-amlr (research only)** | Vendor TTFT claims | — | — | **Excluded on licence** (confirmed again today for both) |

**Conclusion for vision.** Qwen3.5-2B remains first choice: Apache-2.0, video-trained, a measured 2.5 GB text peak on an M4 16 GB, and it now runs on Clipr's existing runtime. Qwen3-VL-2B is the alternative. Moondream 2 is a possible phase-2 **per-frame object checker** (detect/point), not an event model. Florence-2 cannot answer questions.

### 8.3 Audio-event models (refreshed)

All AudioSet-trained taggers share the AudioSet ontology. The relevant classes were verified today in the YAMNet class map ([csv](https://raw.githubusercontent.com/tensorflow/models/master/research/audioset/yamnet/yamnet_class_map.csv)) [R]: Boiling 450, Sizzle 484, Frying 361, Pour 443, Steam 290, Hiss 79, Gurgling 291, Splash 439, Dishes/pots/pans 358, Cutlery 359, Chopping 360, Microwave 362, Blender 363, Laughter 13, Baby laughter 14, Giggle 15, Belly laugh 17, Chuckle 18, Crying/sobbing 19, Baby cry 20, Gasp 39, Sigh 23, Screaming 11, Shout 6, Clapping 58, Cheering 61, Applause 62, Crowd 64, Dog 69, Bark 70, Cat 76, Music 132, Glass 435, Shatter 437, Breaking 464, Door 348, Slam 352, Knock 353, Ding 477, Explosion 420, Fireworks 426, Silence 494, Speech 0. **No class exists for "boiling over" as such.** Boiling, Hiss, Steam, Sizzle and Splash are proxies.

| Model | Exact artifact (bytes) | Licence | AudioSet mAP | Runtime and CPU cost | Notes |
| --- | --- | --- | --- | --- | --- |
| **YAMNet** (first choice, unchanged) | `audiojs/yamnet` `yamnet.fp16.onnx` 7,495,175 (`32997c946a`) | Apache-2.0; class names CC BY-SA 4.0 | 0.306 | onnxruntime 1.32.0, **already in `.venv`**. Under about 30 s per audio hour [E, §4] | Weakest tagger, but no new runtime |
| **CED-Mini / CED-Tiny** | `mispeech/ced-mini` `model.onnx` **10,890,069** (`26c3ebcae8`); `mispeech/ced-tiny` `model.onnx` **6,681,767** (`ace276d29d`) | **Conflict:** HF card says Apache-2.0; the [GitHub repo](https://github.com/RicherMans/CED) LICENSE is **GPL-3.0** (read today) | 49.0 / 48.1 (AS-2M) [R] | ONNX, so it runs on the installed onnxruntime. The HF example feeds a raw 16 kHz waveform `(1, 16000)`, which suggests the mel front end is inside the graph (**uncertain**). Card: Tiny "as fast as a comparable MobileNetV3" on CPU | Best accuracy per byte found. **Needs the licence conflict resolved before approval** ([card](https://huggingface.co/mispeech/ced-tiny), [paper](https://arxiv.org/abs/2308.11957)) |
| EfficientAT mn10_as / mn04_as / dymn10_as | GitHub release weights, auto-downloaded. Sizes not stated (about 20 MB for mn10 [E: 4.88M params fp32]) | MIT (repo) | 47.1 / 43.2 / 47.7 [R] | PyTorch. No ONNX export documented. 0.54 / 0.11 / 0.58 GMACs per 10 s clip | Very cheap, but needs torch or a one-off export, which is an install ([repo](https://github.com/fschmid56/EfficientAT)) |
| PANNs CNN14 family | Zenodo [3987831](https://zenodo.org/records/3987831): `Cnn14_mAP=0.431.pth` 327,428,481; **`Cnn14_DecisionLevelAtt_mAP=0.425.pth` 331,757,477 (frame-level)**; `Cnn14_16k_mAP=0.438.pth` 358,668,570; `MobileNetV1_mAP=0.389.pth` 23,639,473 | CC-BY-4.0 weights (Zenodo API), MIT code | 0.431 / 0.425 / 0.438 / 0.389 [R] | PyTorch. About 80M params [E] | The DecisionLevel variants give **frame-wise** probabilities, which helps timestamps. Heavy for its accuracy |
| AST | `MIT/ast-finetuned-audioset-10-10-0.4593` `model.safetensors` 346,404,948 | BSD-3-Clause (HF tag) | 0.459 [R] | transformers/PyTorch. 1,212 patches per 10 s (CED card), so expensive | No advantage over CED |
| BEATs iter3+ AS2M | OneDrive links only ([repo](https://github.com/microsoft/unilm/tree/master/beats)) | Repo LICENSE file, not re-read (**uncertain**) | About 0.48 in the paper (**uncertain**: shown only as images) | PyTorch, 16 kHz | Not pinnable (no hash-stable host) |
| PretrainedSED frame_mn10 / frame_mn06 | GitHub release v0.0.1 ([repo](https://github.com/fschmid56/PretrainedSED)); sizes not stated | MIT (repo); external checkpoints not stated | Strong-label PSDS1 for transformers about 45–47; none for the MobileNets [R] | PyTorch. 3.83M / 1.62M params. **40 ms resolution over 447 AudioSet-Strong classes** | The only true frame-level option found. Whether "Boiling" is among the 447 strong classes is **uncertain**. Phase 3 |
| LAION-CLAP (zero-shot) | `laion/clap-htsat-unfused` 617,901,754 total; `larger_clap_general` 776,444,665; `clap-htsat-fused` safetensors 614,496,152 | Apache-2.0 (HF); repo CC0-1.0 | Zero-shot ESC-50 89–90% (larger checkpoints) [R] | PyTorch, **48 kHz**, under 10 s per input (non-fusion) | Free-text queries ("liquid boiling over, hissing on a hob"). Too heavy for phase 1 |
| MS-CLAP 2023 | `microsoft/msclap` `CLAP_weights_2023.pth` 689,950,036 | **MS-PL** (HF tag) | Zero-shot ESC-50 about 94% in the paper (**uncertain**, not re-read) | PyTorch | As LAION-CLAP |

**Conclusion for audio.** Keep YAMNet fp16 ONNX for the first approval. It adds no runtime, covers every class in the brief, and the hints only order work (AUD-001), so tagger accuracy matters less than for a detector. If the owner wants better recall, **CED-Mini ONNX (10.9 MB)** is the upgrade, but only after the Apache-2.0 vs GPL-3.0 conflict is settled in writing. Audio placement stays coarse (about 0.5–1 s, clip-level training). Exact times come from frames, not audio.

### 8.4 Pre-filter stage: cheap scores that order work but never drop it

The milk boil-over shows why a pre-filter must not decide on its own. It happened **inside one static shot**, its frame-to-frame motion was only slightly above average, its audio transients ranked 1,630th of 1,916 (§1), and it develops over seconds. Consecutive-frame differencing barely sees a slow change like this. Two cheap signals do see it: **long-lag difference** (frame *t* against *t − 5 s* in the same shot) and **within-shot drift** from the shot's first frame. The pre-filter therefore has three jobs: choose *which frames* represent each window, *order* the windows, and nominate verification candidates. It never removes a window from the survey.

| Signal | How | Cost | New artifact |
| --- | --- | --- | --- |
| Cuts, fades, motion, lag scores | Existing `shot_index.measure(..., visual=True)` and `evidence_coverage.visual_priority` | 9.2 s once for the 16-minute vlog [M, BENCHMARKS], about 35 s per hour [E, linear] | None |
| Long-lag and drift difference | In the same decode pass, at 1 fps: 64×36 grey thumbnails (FFmpeg `scale`, rawvideo pipe, list arguments), then mean absolute difference at lags of 1 s and 5 s, plus distance from the shot's first thumbnail. Also an HSV histogram (colour change: foam, steam, flame) and a 64-bit dHash | Under 10 s per hour of numpy [E: 3,600 × 2,304 pixels] | None |
| Audio hints | YAMNet per-window maxima for the classes in §8.3 | Under 30 s per hour [E] | YAMNet (§7) |
| Transcript cues | Local transcript words (e.g. "boil", "overflow", "oh no", laughter tokens) | Negligible | None |
| Embedding novelty (phase 2, optional) | SigLIP2 vision tower on 0.5 fps frames: cosine distance to the previous frame and to the shot centroid. With the text tower it can also score free-text queries | About 1–2 min per hour on CPU [E: about 30–60 ms per 224² ViT-B/16 image on onnxruntime] and about 0.5 GB peak [E] | `onnx-community/siglip2-base-patch16-224-ONNX` `onnx/vision_model_fp16.onnx` 186,039,516 (+ `text_model_fp16.onnx` 564,862,230 for text queries), `dedd1e3500`, Apache-2.0, on the installed onnxruntime |

Related work supports combining relevance with coverage when frames are capped. AKS optimises prompt relevance plus temporal coverage under a fixed frame budget ([arXiv 2502.21271](https://arxiv.org/abs/2502.21271)). BOLT turns relevance scores into a sampling distribution, so low-scoring regions are still sampled ([arXiv 2503.21483](https://arxiv.org/abs/2503.21483)). AdaRD-Key adds diversity ([arXiv 2510.02778](https://arxiv.org/abs/2510.02778)). These were tested on large models and QA benchmarks, not on payoff finding [R]. Clipr takes the same principle in a stricter form: **every window has guaranteed coverage**, and the scores only choose frames within windows and set the order.

**Frame choice inside a window** (4 frames per survey call): the first frame after the window start, the frame with the highest long-lag difference, the frame with the highest drift, and the last frame before the window end. Ties fall back to the ¼ and ¾ positions. Every frame keeps its PTS.

### 8.5 Refined bounded pipeline

**Fixed budget, independent of source length.** Survey calls (4 frames each) are capped at **S = 240**. Verification is capped at **V = 320 single-image questions** (16 candidates × 20, see step e), each about 250 tokens. A run therefore makes at most 560 short model calls, **under 30 min of model time with the throttling allowance, whatever the source length** [E]. Window length follows from S: `window = clamp(duration / S, 4 s, 20 s)`, snapped to shot boundaries (§5a). A 16-minute vlog gets about 8 s windows. A 60-minute source gets about 15 s windows, which is still at least one frame every 5 s. This keeps the "every window surveyed" rule from §5d without letting run time grow with length.

| Source | Windows (survey calls) | Frames to model | Model time [E] | Peak RSS [E] |
| --- | --- | --- | --- | --- |
| 15 min | about 113 at 8 s | about 450 survey + up to 160 verification | 6–8 min survey + 5–6 min verification; **×1.3 throttling allowance: about 14–18 min** | About 2.8–3.3 GB in the model child; the app and worker separately |
| 30 min | 225 at 8 s | about 900 + 160 | about 22–28 min | Same |
| 60 min | 240 at 15 s | 960 + 160 | about 23–29 min (capped) | Same |

Per-call estimate: 4 frames at 448×252 is about 4 × 112 = 448 image tokens, plus about 300 prompt tokens, so about 750 tokens. Prefill at about 1,000 tok/s [M, text] is about 0.75 s, vision encoding about 0.5–1.5 s [E, unmeasured], and about 60 output tokens at about 80 tok/s is about 0.75 s. That gives **2–3 s nominal and 3.5 s budgeted** per call. Unique frames sent to the model per source: **≤ 1,120** at the cap (960 survey + 160 verification). Decoded frame staging is about 30 MB per run [E: about 25 KB per JPEG], deleted after the stage. **All rows for 30 and 60 minutes are extrapolations. Nothing here was run.**

**Resource rules (unchanged in substance, now concrete).**
- The vision stage takes the existing `local_selector.heavy_slot` lock, so the selector, Sherpa (INF-013) and the vision model never overlap. `admit` refuses the stage below a measured threshold. The proposed starting value is 3.5 GB available, to be replaced after the first measurement.
- The Ollama child runs with `OLLAMA_NUM_PARALLEL=1`, `OLLAMA_MAX_LOADED_MODELS=1`, `LLAMA_ARG_CACHE_RAM=0` (as measured for the selector), a 4,096-token context, `think: false` and a fixed seed. Frames are resized by Clipr **before** sending, so image token counts do not depend on runtime defaults (Ollama exposes no pixel limits; **uncertain**).
- YAMNet and the pre-filter run before the slot is taken, in the worker, on CPU, at well under 1 GB [E]. SigLIP2 (phase 2) also runs before the vision model, never alongside it.
- The stage can be cancelled between calls and resumes from per-window cache rows keyed on source revision, window span, model digest, prompt version and frame size (§5).

**Step changes from §5.**
- **d. Survey** returns, per window, a schema-constrained JSON: `description` (≤40 words), `objects[]`, `actions[]`, and `per_frame[]` of `{frame: "A"|"B"|"C"|"D", visible_state: short text}`. **The model is not asked whether something changed.** Clipr marks a survey state change when two frames' `visible_state` texts differ (token overlap below a threshold) and the pixel drift between those frames is above the window median. The change is labelled `uncertain` until it is verified.
- **e. Verification**, per candidate (same K = 16, ≥4 from the last third):
  1. A **state question per single frame** over ±6 s at 2 fps (≤8 frames, one image per question, batched as separate prompts on the cached model), asked in both polarities ("Is liquid spilling over the rim of the pot? yes/no/unsure" and "Is all liquid inside the pot? yes/no/unsure").
  2. Clipr accepts an event only if the polarities agree on each frame, the answer sequence has a clean **no→yes** (or yes→no) transition with at most one inconsistent frame, and the same questions give **no** on two control windows (one from the same shot type elsewhere, one random).
  3. **Start** is the PTS of the first stable yes frame. **Uncertainty** is ± half the frame spacing (±0.25 s at 2 fps). **End** is the last yes frame. Model text never supplies a time.
  
  Cost: 8 frames × 2 polarities = 16 questions, plus 2 control frames × 2 polarities = 4, so **up to 20 single-image questions per candidate** at about 1 s each [E: about 112 image tokens + 130 prompt tokens, 3 output tokens]. That is about 5–6 min for 16 candidates. It replaces the "3 calls per candidate" in §5e.
- **f. Description check**: unchanged.

**How evidence reaches the candidate and selector flow.**
1. **Contract rows.** Accepted events become `timedObservations` through `observation_contract.validate_rows` with `origin: "local-model"`, kind `state-change`/`completion`/`reaction`/`audio-event`, modality `picture` or `sound`, timing `approximate`, and the model digest plus prompt version in the record. **EVD-028 must be fixed first**, so `temporal_evidence.ground` treats this origin as **unreviewed**.
2. **Coverage.** Surveyed seconds count as "looked at" in the EVD-022 coverage map. Accepted events count as evidence, but as model evidence, not reviewed evidence.
3. **Candidates.** `highlights.candidates` builds clips from transcript rows (`r00042+3`), so a silent payoff with no row cannot be an endpoint unless the rows around it allow it. Proposal (**new task, suggested ID EVD-029**): add **visual pseudo-rows** (`v0003`, start/end from the frame PTS, text `[picture, local, unreviewed] liquid boils over the pot rim`) merged into the row list by time. The existing enum-constrained selector can then choose them, and `highlights.resolve` keeps checking every id. Pseudo-rows count as closing rows, so a clip may end on the payoff, and their text costs tokens in `window_rules`.
4. **Ranking.** Nothing in this stage changes scores directly. The selector sees the pseudo-rows and decides. Reports show how many chosen clips contain a local-model event, separately from transcript-only choices.

### 8.6 Offline evaluation plan (owner's vlog: development use only)

**Status of the source.** The owner's vlog `Hd0DQzywopU` is authorised development footage. It **already contaminates the design**, because the boil-over time was found by looking at the footage (§1). Every result on it is therefore a **development diagnostic** and must never be reported as independent evaluation, a release gate or a human rating. Independent evidence still needs EVL-014's rights-cleared V1–V3 fixtures, annotated before any run by someone who did not build or tune the pipeline. The held-out source of EVL-006 is never used.

**Steps on the vlog (after the approvals in §8.7, one heavy model at a time, never while measurements or Studio jobs hold the slot):**
1. **Freeze first.** Commit the prompts, schema, thresholds, S/V budgets and frame size before the run. Record the model digest.
2. **Developer annotation file, made before the run** and labelled `developer-judgement`: the boil-over interval plus every other moment the developer considers a payoff, with start/end read from decoded frames. It must also include **at least 10 negative intervals** (no event) taken from the closing third and from quiet windows. This file is developer judgement, never a human rating, and is stored apart from any owner rating.
3. **Pre-filter only (no model):** report the rank of the boil-over window under each signal (motion, long-lag, drift, YAMNet Boiling/Hiss/Steam, combined order). This is cheap and shows whether ordering alone would have reached it early.
4. **Full run**, measured: wall time per source minute, peak child RSS, `admit` decisions, thermal state (`pmset -g therm`), calls made against S and V, provider calls = **0** (provider usage checked before and after).
5. **Measured outputs:** whether the boil-over window was surveyed (expected: yes, by construction); whether its survey produced a state change; whether verification accepted it; start error against the developer interval; false-yes rate on the negative intervals and controls; claims kept versus unverified in step f; share of last-third and quiet seconds surveyed (target 100%).
6. **Reporting** keeps four labels apart: *measured* (times, memory, counts, false-yes on controls), *developer judgement* (the annotation file and any reading of descriptions by the developer), *AI score* (any model self-rating, recorded but never counted), and *human rating* (only the owner's own blind rating of clips, if the owner chooses to give one, recorded as owner-assisted, **not** autonomous). Autonomous results (no human input after the source is chosen) are reported separately from human-assisted ones.
7. **No tuning loop on the vlog.** If thresholds change after seeing the vlog result, the vlog result is marked "tuned on" and cannot support any later claim. The next evidence must come from EVL-014.

### 8.7 Final recommendation and approvals needed

**Recommended first approval (replaces §7 if the owner agrees):**

| Artifact | Exact item | Size | Licence |
| --- | --- | --- | --- |
| Vision model | Ollama `qwen3.5:2b-q4_K_M`: model layer `sha256:20cb277f0967…` (1,274,396,992 B), projector `sha256:5ddf560e3404…` (671,372,768 B), plus template, licence and params layers. Pin the full digests at download, as for the selector | **1,945,781,181 B** (1.81 GiB) | Apache-2.0 |
| Runtime | **None new.** The installed Ollama 0.40.21 child (already approved and hash-verified for EDT-014). Compatibility of 0.40.21 with the `qwen3.5` vision architecture is expected but **unverified** | 0 | MIT (Ollama) |
| Audio-event model | `audiojs/yamnet` `yamnet.fp16.onnx` at `32997c946a…`, plus upstream `yamnet_class_map.csv` | 7,495,175 B + about 14 KB | Apache-2.0; class names CC BY-SA 4.0 |
| Pre-filter | No artifact: FFmpeg and numpy on the existing shot-index pass | 0 | — |

**Alternatives, in order.**
- **Vision on MLX** (the December 9 proposal): `mlx-community/Qwen3.5-2B-4bit` (1,749,081,927 B, Apache-2.0) with `mlx-vlm==0.8.4` in an isolated venv (about 0.5–1 GB [E], MIT). Choose this if Ollama 0.40.21 cannot load Qwen3.5 vision, or if finer memory controls are needed.
- **Vision, other family:** `qwen3-vl:2b-instruct-q4_K_M` (1,930,568,325 B) or `mlx-community/Qwen3-VL-2B-Instruct-4bit` (1,798,023,774 B), both Apache-2.0.
- **Faster survey tier:** `qwen3.5:0.8b` (1,322,069,043 B) or MLX `Qwen3.5-0.8B-4bit` (652,029,391 B), Apache-2.0, for the survey only, with 2B kept for verification. It is not loaded at the same time.
- **Audio upgrade:** `mispeech/ced-mini` `model.onnx` 10,890,069 B (mAP 49.0). **Blocked on the HF Apache-2.0 vs GitHub GPL-3.0 conflict.**
- **Phase 2 novelty:** `onnx-community/siglip2-base-patch16-224-ONNX` vision fp16 186,039,516 B (+ text fp16 564,862,230 B), Apache-2.0.
- **Phase 2 per-frame object check:** Moondream 2 rev `2025-06-21` (3,854,538,968 B, Apache-2.0). It needs PyTorch/transformers, so it is not in phase 1.

**Not recommended:** FastVLM and MobileCLIP2 (research-only licence); Gemma 3n and Gemma 3 4B (size and Gemma Terms); 4B vision models (over the 4 GiB ceiling with images); LFM2.5-VL (licence not read); Florence-2 for verification (no free-form questions); PANNs, AST, BEATs and CLAP for phase 1 (PyTorch runtime, 0.3–0.8 GB, and BEATs has no pinnable host).

**Owner approvals needed before any implementation run:**
1. The vision model download (Ollama `qwen3.5:2b-q4_K_M`, 1.81 GiB, Apache-2.0) into Clipr's private Ollama model folder, or the MLX alternative with its runtime.
2. The YAMNet fp16 ONNX download (7.5 MB) and class map.
3. Running the frozen pipeline on the owner's vlog as a **development diagnostic**, at a time when no measurement or Studio job holds the heavy slot. No Studio restart is needed for an offline run. Wiring it into Studio later needs the usual idle-restart approval.
4. Optional, later: the CED licence question, SigLIP2 (phase 2) and Moondream 2 (phase 2).

**Prerequisites in code before the run:** EVD-028 fixed and tested; the stage, cache key and heavy-slot integration for EVD-027; the pseudo-row proposal recorded as a task (suggested **EVD-029**, M1) if the owner wants silent payoffs to be selectable.

**Still not verified (adds to the December 9 list):** any image speed or memory for a 2B model on an M4 Air; Ollama 0.40.21 support for Qwen3.5 vision; how Ollama tokenises images for Qwen3.5 (pixel limits); whether per-frame two-polarity questions reduce the false-yes rate on small models (the design assumes so, with no published evidence for 2B models); YAMNet or CED recall on real boiling audio; the CED licence; whether PretrainedSED's 447 strong classes include Boiling; the MiniCPM-V 4.7 benchmark numbers.

**Key sources read today:** [mlx-vlm README](https://github.com/Blaizzy/mlx-vlm) · [oMLX Qwen3.5-2B on M4 16 GB](https://omlx.ai/benchmarks/zsqc1avv) · [Ollama qwen3.5 tags](https://ollama.com/library/qwen3.5/tags) · [Ollama qwen3-vl tags](https://ollama.com/library/qwen3-vl/tags) · [MiniCPM-V 4.7 1B](https://huggingface.co/openbmb/MiniCPM-V-4.7-1B) · [Moondream 2](https://huggingface.co/vikhyatk/moondream2) · [Gemma 3n E2B](https://huggingface.co/google/gemma-3n-E2B-it) · [Vinoground](https://arxiv.org/abs/2410.02763) · [CED card](https://huggingface.co/mispeech/ced-tiny) and [repo](https://github.com/RicherMans/CED) · [EfficientAT](https://github.com/fschmid56/EfficientAT) · [PANNs Zenodo](https://zenodo.org/records/3987831) · [BEATs](https://github.com/microsoft/unilm/tree/master/beats) · [PretrainedSED](https://github.com/fschmid56/PretrainedSED) · [LAION-CLAP](https://github.com/LAION-AI/CLAP) · [YAMNet class map](https://raw.githubusercontent.com/tensorflow/models/master/research/audioset/yamnet/yamnet_class_map.csv) · [AKS](https://arxiv.org/abs/2502.21271) · [BOLT](https://arxiv.org/abs/2503.21483) · [AdaRD-Key](https://arxiv.org/abs/2510.02778) · Hugging Face model API and the Ollama registry manifests, for every byte count.
