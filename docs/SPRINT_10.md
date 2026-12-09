# Sprint 10: Malayalam captions and group framing go live

December 9, 2026, on the MacBook Air M4 (arm64, 16 GB, macOS 26.3.1). The owner approved three things after sprint 9: an idle Studio restart, the Sherpa Malayalam artifacts, and the YuNet face detector. Later the same day the owner approved continuing the work until 21:00.

Constraints held throughout:
- No Gemini request: Studio usage for the day stayed `[]`, with 0 YouTube seconds before and after.
- No Oracle contact, no paid service, and nothing done on the remote server.
- The held-out EVL-006 source was not touched.

The owner's vlog (`Hd0DQzywopU`) served again as a development diagnostic only.

## Downloads (approved, outside Git, each verified before use)

Each file was downloaded to a `.part` file. It was moved into place only after its size and SHA-256 matched.

| Artifact | Location | Bytes | SHA-256 | Source |
| --- | --- | ---: | --- | --- |
| `model.int8.onnx` (Malayalam) | `storage/models/sherpa-ml/` | 197,595,555 | `dcbdfa9f…3f0c2` (matches the pin) | `parismitaglobalsolutions/indicconformer-sherpa-onnx@9721eb71`, path `ml/model.int8.onnx` |
| `tokens.txt` | `storage/models/sherpa-ml/` | 67,605 | `ee609676…2dfb2` (matches the pin) | Same revision, path `tokens.txt` at the repository root. `ml/tokens.txt` does not exist |
| `sherpa_onnx-1.12.38-cp313-cp313-macosx_11_0_arm64.whl` | `storage/models/sherpa-wheels/` | 2,039,827 | `08e444a5a0add323921d3d56f431fe0ea6f69717667af06e47e9e71971ad4a91` | PyPI |
| `sherpa_onnx_core-1.12.38-py3-none-macosx_11_0_arm64.whl` | `storage/models/sherpa-wheels/` | 21,140,583 | `8dd1c9e7a7b2d6f54405e46adf6a0c26f75cbc0352c87a09600c9e8c3cb6421b` | PyPI |
| `face_detection_yunet_2026may.onnx` | `models/` | 229,738 | `ebafce4e3c118d6554634be5c27ab333b4c047a9a8c3faf1d7cf93101c22f0f0` | `opencv/opencv_zoo@26cc381e` (Git LFS), MIT licence |

**Sherpa runtime.** The wheels are installed offline (`--no-index --no-deps`) into an isolated environment, `storage/models/sherpa-runtime`, which is separate from Clipr's `.venv`.
- Neither wheel ships a startup `.pth` file.
- The only dependency is `sherpa-onnx-core` (licence Apache-2.0).
- `python -I -c "import sherpa_onnx"` reports 1.12.38.

**Configuration.** Three keys were appended to the Git-ignored `.env`; none was set before. Nothing else in `.env` changed.
- `CLIPR_STUDIO_SHERPA_MODEL`
- `CLIPR_SHERPA_PYTHON`
- `CLIPR_FACE_MODEL`

## Malayalam recognition on the Mac (CAP-012)

**Whole-file run.** The whole 957.5 s vlog was decoded from a 16 kHz copy of its audio. The source hash was unchanged afterwards.

| Measure | Result |
| --- | --- |
| Wall time | 15.9 s (0.017× real time) |
| Worker peak RSS | 1.1 GiB |
| Speech-region segments | 112 |
| Speech gated in | 828 s |

**What the text looks like.** These are developer observations, not an accuracy measure.
- The text is readable Malayalam, with visible misrecognitions and fragments at region edges.
- The milk-boiling talk at 865–877 s reads "ഇപ്പ തുളുമ്പും" ("it will overflow now").
- No reference transcript exists, so no error rate is claimed.

**Live in Studio, after the restart.**
- The owner's project was switched from English to Malayalam with `PUT /language`. The source and the clip were kept, and the recogniser now shows as `sherpa-int8`.
- A local-only transcript job then completed ("Local transcript ready.").
- Export captions now report "recognised on this computer".

**End-to-end export.** The clip at 595–653 s went through `python -m engine process` with Studio's arguments. The output went to `storage/validation/sprint10/e2e/`; the saved clip was not changed.
- Result: 17 Malayalam caption cues, no warnings, a valid 1080×1920, 58.0 s file.
- A copy is at `~/Downloads/clipr-vlog-auto-malayalam-test.mp4` for the owner to review.

## Group framing (RFM-006)

`engine/group_framing.py` replaces the whole-clip `fit` fallback of **Automatic layout**. It runs only after the existing single-face tracking and the two-person split both decline the clip, so their results are unchanged.

**How each shot is decided.**
- **Shots:** the clip is split at the cached shot index's cuts, falling back to a thumbnail difference if the index is unavailable. The 18 cuts in this clip took 9.3 s to index once, for the 16-minute source.
- **Cropped:** a shot is cropped only when faces appear in at least half of its samples, and in at least 80% of those every face, plus 0.35 face widths either side, fits one 9:16 window.
- **Crop position:** the crop is centred on the group. It moves at most 0.25 source widths per second within a shot and jumps only at cuts.
- **Kept whole:** every other shot keeps the whole picture over the blurred surround.
- **Rendering:** both layouts are rendered from the same frames, and an overlay switches between them at the planned times (`fitRanges`, validated as ordered and clip-relative).

**Opt-in for new analyses.** With `CLIPR_PEOPLE_AUTO_FRAMING=1`, a provider `fit` recommendation for `presenter` or `two-people` subjects that have visual evidence becomes Automatic layout. It is off by default. Manual layouts are unchanged.

**Measured on the vlog clip** (595–653 s, YuNet, 4 fps, against `fit`):

| Measure | `fit` | Group framing |
| --- | ---: | ---: |
| Shots cropped | 0 of 19 | 5 of 19 (16.5 of 58 s) |
| Face samples with every face visible | 136 of 136 | 135 of 136 |
| Median face height (share of 1920 px output) | 8.5% | 9.2% (about 27% inside cropped shots) |
| Maximum crop movement within a shot | n/a | 0.058 source widths/s |
| Planning time | n/a | 1.0–2.3 s |
| Render time / peak child memory | 13.2 s / 256 MiB | 14.8 s / 289 MiB |

Most people shots in this clip are two-shots wider than a portrait crop, so they keep the whole picture. That is why the overall median rises only slightly.

**Frame strips** are in `storage/validation/sprint10/compare.png` and `e2e-strip.png`. Developer observations, not ratings:
- In cropped shots the people fill the frame.
- At 31 s a man at the left edge was half cut off (new RFM-007). Fixed the same evening; see below.
- At 24.5 s the crop sits tight on the top of a dark shot.

## Follow-up: edge faces (RFM-007)

**Cause.** Lowering YuNet's score threshold to 0.5 or 0.3 changed nothing: the man at 626.0 s was already detected, at 0.81. His box started 2 px outside the picture, and the sampler discarded any box not wholly inside the picture, so the crop centred on the woman alone.

**Fix.** Boxes are now clamped to the picture and kept when at least half of the box is inside. A face cut by the frame edge therefore still holds the crop open.

**Re-measured on the clip.**

| Measure | Result |
| --- | --- |
| Shots cropped | 6 of 19 (18.3 s) |
| Face samples counted | 147 (up from 136, because edge faces now count) |
| Face samples contained | 145 |
| Median face height | 9.3% |
| Maximum crop movement | 0.127 source widths/s, within the 0.25 limit |

**The two samples still not contained:**
- 11.25 s, a sample right at a cut.
- 48.75 s, where smoothing lags a face at the frame edge.

**Export.** The re-export (17 cues, no warnings) replaced the copy in `~/Downloads`. The strip is `e2e-strip-v2.png`.

**Still open:** people seen from behind or turned fully away, whom YuNet cannot detect (22.5 s shows one man's back). No annotated check has been done.

## EDT-013 stage 0: tokenizer fertility

**What was done.** Three pinned tokenizer files (63.6 MB, verified) were measured on the NASA 418 English transcript and the vlog's Sherpa transcript. No weights and no inference.

**Results.**

| Tokenizer | Tokens per word, English | Tokens per word, Malayalam | Minutes of Malayalam per 4k window |
| --- | ---: | ---: | ---: |
| Qwen3 | 1.2 | 9.90 | 3.1 |
| Qwen3.5 | 1.2 | 3.92 | 6.9 |
| Gemma 4 | 1.2 | 2.43 | 9.8 |

**What it means.**
- Qwen3 stays the English candidate and is ruled out for Malayalam.
- The Malayalam text is recogniser output from one vlog.
- Details: [LOCAL_LLM_FEASIBILITY.md](LOCAL_LLM_FEASIBILITY.md#8a-stage-0-result-run-december-9-owner-approved).

## Licences recorded (INF-009)

This is a factual record, not legal advice.

| Component | Licence and terms | Source of the record |
| --- | --- | --- |
| YuNet 2026may | MIT (Copyright (c) 2020 Shiqi Yu) | Upstream `LICENSE` at the pinned commit |
| Homebrew `ffmpeg-full` 9.1 | GPL v3, from `--enable-gpl --enable-version3`, with libx264, libx265 and libass. No `--enable-nonfree` | Build configuration |
| `sherpa-onnx` wheels | Apache-2.0 | Wheel metadata |
| Tokenizers | Qwen3 Apache-2.0; Gemma 4 under Google's Gemma terms | Model cards |

Clipr runs FFmpeg as a separate process and does not ship it. The redistribution rights of the Sherpa IndicConformer artifacts are not yet reviewed.

## Studio restart (approved)

**An incident first.** The first pre-flight script called SQLite's backup while its own connection held `BEGIN IMMEDIATE`, and it waited on itself.
- For about two minutes the worker could not claim the queue. It exited with "database is locked", and the launcher then stopped the API and web interface together.
- The queue was idle, so no job was interrupted.
- The script was stopped, which released the lock.
- **Lesson:** take the backup after Studio stops, never inside the write lock.

**The procedure that followed:**
1. Queue idle (0 active jobs) under a write lock.
2. Table hashes, source hashes, integrity and foreign keys recorded.
3. Backup taken with nothing writing to the database.
4. Started `./start.sh --no-open`, detached. The new frontend was built on start.

**Results.**
- API 8010 and web 3011 answered 200, and the worker heartbeat was current.
- All 8 tables and all 3 source files were identical before and after. Integrity OK, no foreign-key errors.
- Evidence: `storage/validation/sprint10/activation/`, outside Git.

## Verification

- 354 of 354 backend tests: 341 before, plus 13 new in `tests/test_group_framing.py` (11 for group framing, 2 for edge faces).
  - One existing test (`test_a_project_says_where_export_captions_will_come_from`) failed at first because the app loads the machine's `.env`, which now opts in to Sherpa. The test now clears that key, as it already did for Whisper (TST-008).
- Browser `export` suite: 13 of 13, with sandbox usage `[]`. The frontend is unchanged, so TypeScript was not rerun.
- One Python render process was killed (exit 137) during an early comparison render and left an incomplete file. Rerunning the same render alone completed at 289 MiB peak; the bare FFmpeg graph peaks at 326 MiB. The kill did not reproduce and is unexplained. Memory pressure from other processes is the likely cause.

## Not verified

- Malayalam recognition accuracy on conversational speech, code-switching and caption timing quality.
- Whether group framing reads better to a viewer: there is no independent rating, and one clip is not a benchmark.
- The language conflict display, which needs a fresh download that records metadata.
- English local captions on the Mac: no Whisper model is installed.
