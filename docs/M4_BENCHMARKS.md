# Apple Silicon migration measurements

December 7, 2026 · Sprint 8 · PLT-001 / PLT-002 / PLT-003. Mac results below are measured locally unless marked otherwise. Windows figures are historical results from the repository, not a new matched run. No production encoder or recogniser default changed. [Setup and transfer inventory](MACOS_SETUP.md).

## Host and installed environment

| Item | Recorded value |
| --- | --- |
| Hardware | MacBook Air, Apple M4 / Mac16,12 verified by sysctl; 16 GiB unified memory verified by sysctl/psutil, ARM64 |
| OS | macOS 26.3.1 (a), build 25D771280a |
| Storage | APFS data volume 228 GiB; 63 GiB available at initial audit, about 76 GiB near completion. macOS background storage reclamation changed free space during setup; the increase is not attributed to Clipr cleanup. |
| Available RAM | About 4.3 GiB during initial runtime import, 4.5 GiB during later checks; other desktop applications remain running. Swap was already active. |
| Git / Homebrew | Apple Git 2.50.1; Homebrew 7.0.13 initially. FFmpeg installation triggered Homebrew's metadata/runtime auto-update. No broad package upgrade was run. |
| Python | Initial CPython 3.13.7 ARM64; final venv CPython 3.13.18 ARM64, refreshed after Homebrew auto-removal/restoration of the base interpreter. |
| Node / frontend | Node 22.16.0 ARM64; Next.js 16.5.0 from the existing package-lock. `npm ci`; no lockfile upgrade. |
| Media tools | FFmpeg/FFprobe 9.1 ARM64 from `/opt/homebrew/opt/ffmpeg-full/bin`; libass, libx264 and VideoToolbox available. |
| Speech / vision runtime | faster-whisper 1.2.1, CTranslate2 4.9.2, PyAV 18.1.1, ONNX Runtime 1.32.0, OpenCV headless 4.13.0.92. Exact resolution: `requirements-macos.lock.txt`. |
| Chrome | Existing Google Chrome 158.0.8127.108 universal binary with ARM64 slice; headless CDP regression uses a separate profile. |
| Local disk footprint | Venv about 405 MiB; frontend node_modules about 465 MiB; FFmpeg full keg about 59 MiB excluding its shared dependencies. Retained local regression/benchmark artifacts varied during tests. |

No Windows environment, database or model binary was copied. A fresh Mac Studio database had zero projects before the smoke check. The full planning schema and opt-in temporal evidence policy are unchanged.

**Installation exception:** Homebrew's ffmpeg-full dependency chain included Tesseract OCR model data without prior model approval. `eng.traineddata` (4,113,088 bytes), `osd.traineddata` (10,562,727 bytes), and their downloaded bottle (10,342,145 bytes) were removed unused. No ASR/face weights, MLX weights, paid service or Gemini request was acquired/used. Tesseract's dynamic library remains linked, with its OCR data absent. PLT-005 records the need for a smaller audited FFmpeg distribution before reproducing this under a strict no-model-download constraint.

## Regression and live verification

The baseline Windows checkpoint recorded 296 backend tests and 142 browser checks. Sprint 8 adds worker memory/disk refusal, live-child termination, SIGTERM/lock recovery and POSIX port-reuse coverage. Initial sandbox execution denied process enumeration and Turbopack sockets; real native runs used the permitted local process/socket access. An initial failed Turbopack cache was cleared before a successful production build.

- Backend on restored CPython 3.13.18: **300 tests passed** (final command `PATH=/opt/homebrew/opt/ffmpeg-full/bin:$PATH .venv/bin/python -m unittest discover -s tests -v`; see final work-log checkpoint). The preceding 299-test run also passed on that interpreter before the port-reuse test was added.
- TypeScript: `npx tsc --noEmit` passed. Production `npm run build` passed with the existing Next.js lockfile.
- Browser: **142/142 checks passed across all eight suites** in one post-interpreter-repair run (`python tests/run_browser_regression.py --keep`). The first complete run passed seven suites and failed two Windows-specific select expectations. macOS uses native select behavior; those assertions were adapted without changing the editor. The corrected shortcuts suite reached 29/29. A run overlapping the interpreter removal was invalidated and is not counted as final evidence.
- Live Mac: frontend 3011 and API 8010 responded, worker heartbeat active, SQLite `integrity_check=ok`, foreign-key check empty. One saved synthetic project (`Mac native verification`) has a completed local transcript and captioned five-second export. Source byte-range preview returned 206. A queued local-transcript job was cancelled and retried to completion. This checks local workflow, not recognition or editorial quality.
- Policy: English 14,400 s project accepted, 14,401 s rejected; Malayalam 3,601 s rejected; four-hour native analysis rejected. External transcript processing without consent returned 403; the restricted publication's native route returned 403. Backend/browser checks also cover worker-side source/transcript restrictions and changed-asset consent.
- Provider usage: fresh Mac ledger before/after live smoke: **0 calls, 0 reserved YouTube seconds**. Browser sandboxes use blank keys and separate state; no provider calls are allowed. The Windows historical ledger remains last reported at 105 calls, 676,400 input / 35,277 output tokens and 27,679.981 video seconds; this sprint did not access Windows to resnapshot it.

Live artifacts: `storage/validation/m4/live/{checks.json,live-export.mp4}`. Test logs are local under `/tmp/clipr-*.log`; retained browser artifacts are under `storage/regression/`. Credentials and media stay outside Git. After the owner continued the proposed Mac-only restart, the idle queue was locked, all application tables snapshotted and the launcher shut down gracefully with no surviving children. Startup on 3.13.18 preserved every table hash; API/frontend, heartbeat, integrity, foreign keys and zero provider usage passed. The generated smoke project remains available. Final worker lock/heartbeat admission checks pass in the 300-test backend run; they do not change frontend behavior.

## Repeated software versus VideoToolbox encode

Helper: `tests/platform_benchmark.py`. No model is loaded. The master is generated 640×360, 30 fps, eight seconds of moving test patterns and changing tone/amplitude, H.264 lossless source plus AAC. Its SHA-256 is **`4993f7c8cf5d8539859043e2262dea02c6a73bc67465c627f3e33311c0392516`**. Transfer that actual file to Windows rather than regenerating it with a different FFmpeg build.

The short study ran under CPython 3.13.7 before interpreter restoration; final backend/browser verification ran under 3.13.18. Both arms use Clipr's centre-crop/scale filter at 1080×1920 / 30 fps, YUV420P, AAC, fast-start MP4. CPU arm: libx264, two threads, veryfast, CRF 21. Hardware arm: h264_videotoolbox, software fallback disabled (`-allow_sw 0`), realtime off, requested 6 Mbit/s. These rate-control settings are not quality-equivalent; output quality and achieved bitrate are reported rather than equating CRF and bitrate. Three runs alternate arm order. SSIM compares every decoded frame with the same lossless FFV1 filtered reference. CPU/RSS are sampled every 50 ms for the Python process and its descendants, so short-lived activity can be missed, and summed RSS is not unique physical unified memory.

| Metric | Software | VideoToolbox |
| --- | ---: | ---: |
| Wall times, seconds | 1.0662, 1.0983, 1.0431 | 1.2419, 1.2200, 1.2122 |
| Median wall time | 1.0662 s | 1.2200 s |
| Median sampled tree CPU | 3.5125 CPU s | 1.2455 CPU s |
| Maximum sampled tree RSS | 318 MiB | 193 MiB |
| Per-frame SSIM, mean | 0.984668 | 0.985100 |
| Output bytes | 1,392,521 | 3,377,615 |
| Video bitrate achieved | 1.314 Mbit/s | 3.301 Mbit/s |
| Container bitrate | 1.393 Mbit/s | 3.378 Mbit/s |
| Video / audio duration | 8.000 / 8.000 s | 8.000 / 8.000 s |
| Stream start offset | 0 ms | 0 ms |
| Audio-envelope lag from source | 0 ms | 0 ms |
| Audio-envelope correlation | 1.00000 | 1.00000 |

VideoToolbox used about 65% less sampled CPU but was about 14% slower, with 2.43× the file size for slightly higher SSIM on this synthetic clip. Keep libx264 as the production default. SSIM is not independent perceptual review; real faces, gradients, text and motion remain needed. Raw local report: `storage/validation/m4/render/report.json`.

Captioned production-path exports of the same eight seconds took 1.3324, 1.2734 and 1.3043 s (median **1.3043 s**), with about **299 MiB** maximum sampled tree RSS. This uses the actual libass caption and software export path. Shot indexing without cache took 0.1912, 0.1751 and 0.1742 s (median **0.1751 s**), maximum sampled tree RSS about **68 MiB**. This is a speed check on a synthetic fixture, not a shot-boundary accuracy score.

### Decode assessment

The helper's decode requests took 0.1554 s in software and 0.3067 s with `-hwaccel videotoolbox` on the lossless master, once per arm. Their framemd5 reports differ; do not claim pixel equivalence or a decoder speed advantage. A separate forced hardware-surface decode of the ordinary software-arm H.264 export (`-hwaccel_output_format videotoolbox_vld`, followed by `hwdownload,format=nv12`) successfully decoded all 240 frames with zero errors; the verbose graph reports `videotoolbox_vld`. This proves the hardware decode path is usable for that file, not that all source codecs/profiles are supported. No hardware decoding was enabled in production.

## Long-source and sustained-load checks

A generated 160×90, 1 fps, four-hour MP4 with mono sine audio occupies about 28 MiB. Engine export from **14,390–14,395 s**, with a supplied caption, took **1.6193 s**, sampled tree CPU **2.8489 s**, peak sampled RSS **382 MiB**. The result has 150 frames, 1080×1920, exactly five seconds of video and audio, zero duration difference and zero start offset. This verifies late seek/export arithmetic and caption mechanics, not four hours of real recognition, conversational cuts, or content-relative synchronisation. `storage/validation/m4/long/report.json`.

A separate five-minute alternating encode workload completed **104 eight-second software encodes and 104 VideoToolbox encodes**. It ran alongside browser regressions and briefly overlapped environment repair, so it is deliberately classified as a **mixed-workload contention observation**, not an isolated thermal benchmark. Software median 1.46455 s; first ten median 1.079 s, last ten 1.8095 s. VideoToolbox median 1.2797 s; first ten median 1.1971 s, last ten 1.30015 s. Peak sampled tree RSS was 311.4 MiB software and 186.2 MiB hardware. CPU work, concurrent load and thermal effects are not separated. `storage/validation/m4/sustained/report.json`.

`pmset -g therm` snapshots around the latter portion reported no recorded thermal or performance warning and no recorded CPU power status. Those messages are not temperature measurements and cannot rule out throttling. No privileged power/temperature probe was run. An isolated 15–30-minute matched workload, AC/battery state, room temperature, background load and available thermal telemetry must be recorded before claiming a sustained M4 advantage. Repeat the current helper only after other suites finish.

## Model and acceleration compatibility

| Engine/artifact | Assessment and evidence | Current decision |
| --- | --- | --- |
| Faster Whisper / CTranslate2 | Native cp313 ARM64 wheel installed; CPU reports `int8`, `int8_float32`, `float32`. Clipr explicitly selects CPU INT8 with two threads and local-only model loading. Existing Windows CT2 weights/tokenizers can be transferred directly; actual load/decode awaits the transfer. | Keep existing settings. No inference speed/accuracy result on Mac. |
| CTranslate2 Metal | Upstream 4.9 docs describe experimental explicit `device="mps"`; `auto` still selects CPU. The installed API query reports only `float32` for MPS on this host. No actual MPS model was loaded; capability queries do not establish kernel support, accuracy or speed. | Research only. Do not silently switch device/compute type or reuse CPU cache identities for a changed engine. [Upstream hardware support](https://opennmt.net/CTranslate2/hardware_support.html). |
| Sherpa Malayalam INT8 | Existing ONNX graph and tokens are portable. Official PyPI metadata lists `sherpa_onnx-1.12.38-cp313-cp313-macosx_11_0_arm64.whl` (2,039,827 bytes) and matching core ARM64 wheel (21,140,583 bytes). Metadata inspected only; no install or model fetch. Original pilot explicitly selects CPU; CoreML is not automatic. | Separate native environment and transferred files needed. No Mac Malayalam accuracy/speed claim. [Sherpa macOS](https://k2-fsa.github.io/sherpa/onnx/install/macos) · [Pinned PyPI release](https://pypi.org/project/sherpa-onnx/1.12.38/). |
| YuNet | Native OpenCV imports and exposes FaceDetectorYN. Existing ONNX data can be copied directly. Clipr uses the default OpenCV CPU detector; no Metal/CoreML/Neural Engine path is configured. The actual detector cannot be loaded until its approved weights arrive. | Keep optional CPU behavior and fallback. [OpenCV YuNet](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet). |
| ONNX Runtime | Installed providers report CoreML, Azure and CPU. Availability alone does not mean Sherpa or OpenCV uses those providers or that an INT8 graph runs on the Neural Engine. | No provider switch. |
| MLX Whisper | Upstream provides an Apple Silicon implementation. It uses MLX-format weights; the existing CT2 INT8 binary is not a direct MLX artifact. A conversion from original weights or a different artifact/runtime requires a separate decision and model acquisition approval. | Not installed, no download, no acceleration/accuracy claim. [MLX Whisper](https://github.com/ml-explore/mlx-examples/tree/main/whisper). |
| FFmpeg VideoToolbox | H.264 hardware encoding works with software fallback disabled; forced VideoToolbox-surface decode works on one normal H.264 export. Caption composition/filters still execute in the existing CPU path. | Benchmark only; no default changed. [FFmpeg documentation](https://www.ffmpeg.org/ffmpeg.html). |

Neither the Apple GPU nor Neural Engine is assumed to accelerate the present ASR or face code. No Rosetta was used.

## Matched Windows/Mac plan and remaining blockers

| Study | Windows evidence available in repository | Mac evidence / remaining work |
| --- | --- | --- |
| English recognition | Personal alpha 18.6 min per source hour; AMI and FLEURS setting/accuracy tables in PERSONAL_ALPHA.md | Native runtime imports only. Transfer exact Small model, PCM/media and independent references; run `python -m tests.english_recognition_profile --output storage/validation/m4/english` on both hosts with the same hash-checked files. No speedup ratio yet. |
| Malayalam recognition | Sherpa pilot 0.102× real time, 22.09% WER / 5.68% CER on its matched read-speech subset, 513 MiB Windows peak | Transfer the pinned pilot and prepared audio/reference files. Use a fresh native process for each cold run, two CPU threads, three warm repeats. Preserve the training-overlap caveat and do not conflate token emissions with word boundaries. |
| Rendering / captions | Historical Windows exports use other media/settings | Three repeated synthetic Mac arms and caption exports above. Copy the actual master to Windows and run the same helper; equalise FFmpeg version, filters, threads, encoder settings and duration. |
| Shot index | Windows historical four-fixture accuracy and one-hour resource study | Three synthetic speed runs only. Transfer original authorised shot fixtures/annotations for matched accuracy and long-source cost. |
| Face tracking | Windows acquired-video dry run; no independent speaker labels | Missing approved YuNet weights and source. Run the unchanged dry-run helper with the copied manifest/model on both hosts. No score until independent annotations exist. |
| Long sources | Court/NASA full-source and generated four-hour workflow evidence | Four-hour policy, browser workflow, late synthetic export verified. Real long recognition and peak-memory comparison await the exact files. |
| Sustained / thermal | No matched sustained Windows study | Mixed five-minute result only. Isolated matched sustained test and thermal attribution remain open. |

Reproduce the render study on either host with the same source (activate the appropriate venv and use native FFmpeg):

```sh
python tests/platform_benchmark.py --source PATH_TO_COPIED_MASTER.mp4 --output storage/validation/platform-short --repeats 3
python tests/platform_benchmark.py --source PATH_TO_COPIED_MASTER.mp4 --output storage/validation/platform-sustained --repeats 3 --sustain-seconds 900
```

Keep AC/battery state, foreground work, OS/software versions, fixture hashes, decoded SSIM, achieved bitrate, stream durations/start offsets and sound-envelope alignment with each report. Reverse order between repeats; report individual runs and medians. The helper cannot establish recognition accuracy or human quality. The Windows comparison, transferred-model load, independent real-media review, strict minimal FFmpeg packaging (PLT-005), Ubuntu, and OS-hard resource ceilings remain unverified. Stop for owner review before any new model acquisition or production acceleration decision.
