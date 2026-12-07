# Native macOS setup

Sprint 8, December 7, 2026 · PLT-001, PLT-002 and PLT-003. The owner explicitly requested this platform work ahead of its M2/M3 milestone. Windows personal alpha remains the fallback; its database and environment are not migrated or changed.

## Prerequisites and installation

Use an ARM64 Terminal (`uname -m` must say `arm64`). Rosetta is unnecessary for the verified setup. Install Apple command-line tools and native Homebrew in `/opt/homebrew` if absent. Node 22.16.0 ARM64 was already installed through nvm; keep it. Next.js needs Node 20 or newer. Use the version in the lockfile, without `npm update`.

**Before a fresh FFmpeg installation:** review the bundled OCR-data exception below. A strict no-model-download reproduction needs an audited minimal build or explicit approval for that transitive payload. The current Mac already has the full runtime with unused OCR data removed.

```sh
# Check free space first; retain at least 40 GiB.
df -h .
HOMEBREW_NO_AUTO_UPDATE=1 HOMEBREW_NO_INSTALL_CLEANUP=1 brew install python@3.13 ffmpeg-full
/opt/homebrew/opt/python@3.13/bin/python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements-macos.lock.txt
(cd apps/web && npm ci --no-audit --no-fund)
export PATH="/opt/homebrew/opt/ffmpeg-full/bin:$PATH"
(cd apps/web && npm run build)
./start.sh --check
./start.sh --no-open
```

Open <http://127.0.0.1:3011>. The backend binds only to `127.0.0.1:8010`. `start.sh` works from any current directory, prefers the caption-capable Homebrew FFmpeg keg on Mac, uses `.venv/bin/python`, and forwards launcher options. `start.cmd` is unchanged. Ctrl+C in the launcher terminal shuts down its API, worker and frontend together; do not kill unrelated Python, Node or Windows processes. A port already listening prevents a second start. `--check` checks installed tools without a provider request; `--no-build` refuses a stale web build.

Homebrew's minimal `ffmpeg` 9.1 lacks `ass` and cannot render Clipr captions. `ffmpeg-full` 9.1 includes libass, libx264, FFprobe and VideoToolbox. Prefer its keg on PATH; no global relinking is required. Homebrew installs native codec/font libraries and may update their required dependencies. It also installs whisper.cpp/ggml libraries; no speech or face model weights were acquired. **Constraint exception:** its Tesseract dependency bundled `eng.traineddata` (4,113,088 bytes) and `osd.traineddata` (10,562,727 bytes). These arrived without model approval, were never used, and were removed together with the downloaded Tesseract bottle. FFmpeg rendering still passes. The Tesseract library remains a linked FFmpeg dependency, but its OCR language data is intentionally absent. Installing/reinstalling the full formula can restore those files: a future strict no-model setup must inspect the bottle or use a minimal libass-enabled build first (PLT-005). Do not run a broad `brew upgrade` or `pip --upgrade` for this setup.

The initial host had CPython 3.13.7 as an automatically installed Homebrew dependency. Removing the redundant minimal FFmpeg formula auto-removed that interpreter. It was restored as an explicitly installed `python@3.13` formula (3.13.18); see the final verification below. Avoid Homebrew auto-removal of the interpreter beneath an active venv. If its underlying interpreter changes, recreate or refresh the venv with the intended interpreter and verify dependencies again.

`requirements-macos.lock.txt` records the exact Python package resolution for this sprint, including optional speech and OpenCV runtimes. It does not change the Windows requirement files or download models. The frontend uses the existing `package-lock.json`. Models are not required for editing, supplied-subtitle transcripts or captioned export.

## Local settings and storage

The repository `.env` is ignored by Git. Do not copy the Windows `.env` wholesale or expose credentials. The launcher loads existing settings before applying defaults. To keep all provider access unconfigured for this migration, launch with:

```sh
GEMINI_API_KEY= CLIPR_GEMINI_FREE_PROJECT=0 ./start.sh --no-open
```

English personal alpha uses `CLIPR_LONG_FORM=1` in local configuration: English transcript projects and local media allow 14,400 seconds; native video and non-English Studio projects retain 3,600 seconds. Without that switch, the normal 60-minute policy remains. The running Mac smoke instance used the existing local alpha setting with provider access blanked in its environment. No paid service, new model or recognition/encoder default was enabled.

The fresh Mac database is `storage/studio/studio.sqlite3`, initially verified to contain zero projects. Do not copy the Windows database yet. Media uploads and exports stay under `storage/studio`; model files and caches remain ignored by Git. Startup on macOS defaults `CLIPR_LOCAL_MIN_FREE_BYTES` to 42,949,672,960 (40 GiB), unless explicitly configured. Upload admission reserves free space; monitored jobs and owned temporary workspaces also check it. Existing limits remain: two processing threads, 4 GiB sampled process-tree memory ceiling, 1 GiB estimated temporary step budget and one worker/render/analysis slot. These are admission and polling safeguards, not OS-enforced hard memory quotas; PLT-003 remains open.

For an external SSD, configure **absolute paths before starting**. Use a local APFS volume for SQLite databases and locks; a disconnected drive, network filesystem or cloud-synced live database is unsuitable. Example `.env` entries (replace the volume and create directories):

```text
CLIPR_STUDIO_DIR=/Volumes/CliprSSD/Clipr/studio
CLIPR_STATE_DIR=/Volumes/CliprSSD/Clipr/ai
CLIPR_TEMP_DIR=/Volumes/CliprSSD/Clipr/tmp
CLIPR_RENDER_CACHE=/Volumes/CliprSSD/Clipr/transcripts/cache.sqlite3
CLIPR_STUDIO_WHISPER_MODEL=/Volumes/CliprSSD/Clipr/models/faster-whisper-small
CLIPR_LOCAL_MIN_FREE_BYTES=42949672960
CLIPR_LOCAL_MAX_MEMORY_BYTES=4294967296
CLIPR_THREADS=2
CLIPR_LONG_FORM=1
```

The transcript-stage store is under `CLIPR_STATE_DIR`; owned decoding temporaries use `CLIPR_TEMP_DIR`. Exports stage beside their destination for atomic publication. CLI `engine process` also accepts `--cache` and `--output`; some research scripts still use repository-relative fixture paths. Configure those explicitly or retain the documented tree. Disk headroom is checked on the filesystem being written, so a temp drive and project drive can have separate failures. Stop Studio before manually moving its data; such a restart requires owner approval. Do not delete live SQLite WAL/SHM or lock files.

Inspect sizes (`du -sh`, `df -h`) before any transfer or approved acquisition. Transfer model directories once, avoiding the Windows venv, wheel archives, raw dataset archives and duplicate proxies. Keep the originals immutable. The minimal FFmpeg package installed during the audit was removed once the full build worked; its shared libraries were retained. No global cache purge was performed.

## Files needed from Windows

No model or real evaluation media exists in this checkout. Copy existing approved artifacts, preserving their local-only rights restrictions. Generate a file-size/SHA-256 manifest on Windows and verify it after transfer. Do not transfer secrets, `.venv`, `node_modules`, Windows Python binaries, the Windows Studio database or whole Hugging Face caches.

| Transfer | Required files and purpose |
| --- | --- |
| English recogniser | Entire `storage/models/faster-whisper-small/` directory, including `model.bin`, `config.json`, `tokenizer.json` and any vocabulary/preprocessing files already present. About 464 MB. `model.bin`: 483,546,902 bytes; SHA-256 `3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671`. |
| Experimental Malayalam Whisper control | Entire `storage/models/vegam-whisper-medium-ml-int8/`, including the tokenizer previously copied from Small. `model.bin`: 784,900,980 bytes; SHA-256 `d0dec145f7d27254249397f7f07755ced015458efb261ddcb857fd89f601e857`. Unadopted research control. |
| Experimental Sherpa Malayalam | `storage/validation/sherpa-pilot/model/model.int8.onnx` (197,595,555 bytes, SHA-256 `dcbdfa9f773db910508b40b703cb76c5974e8d4c6f123ea81265b40853c3f0c2`), adjacent `tokens.txt` (67,605 bytes, SHA-256 `ee60967630213f31951817ac8b402b92ec18cce80718a24a49b388e56672dfb2`), and `artifacts.json`. Do not copy `python/python.exe` or Windows wheels. |
| Face detector | Existing `models/face_detection_yunet_2026may.onnx`, or the actual file configured as `CLIPR_FACE_MODEL` on Windows, with its hash and licence record. No replacement download is authorised. |
| Matched English accuracy fixtures | `storage/validation/transcription/media/{ami-meeting,fleurs-en,court-argument}.mov`, corresponding `references/*.json`, and the saved `storage/validation/alpha-profile/references/report.json`. Transfer the existing court transcript/results too when comparing long-source recognition and reuse. |
| Matched Malayalam study | `storage/validation/sherpa-pilot/audio/*.wav`, `fixtures.json`, `artifacts.json`, `sherpa-raw.json`, `vegam-raw.json`, saved score files, and `storage/validation/transcription/references/{fleurs-ml,fleurs-en}.json`. Paths in Windows manifests must be rebased to the copied Mac files without changing hashes or references. |
| Speaker/shot evaluation | `storage/validation/video/raw/cowen-abdul-jabbar-2016.webm` (1,406,466,954 bytes), `storage/validation/video/scout/manifest-unfilled.json`, and source attribution/clearance records. This source stays local-only, including transcripts and excerpts. Annotations are still blank. |
| Full English podcast | `storage/validation/transcription/raw/nasa-hwhap-418.mp3` (47,235,340 bytes, SHA-256 `ba5c3f64c63f46e83ca00bfa27413a16a06ee72ff54cfe01fbb39c39ead58e27`), adjacent `nasa-hwhap-418.html`, `media/nasa-hwhap-418.mov`, `references/nasa-hwhap-418.json`, and `annotations/nasa-hwhap-418.annotations.json`. Preserve existing result reports and rights records; do not substitute a new episode. |
| Matched render master | Copy the Mac-generated `storage/validation/m4/render/matched-source.mp4` **to Windows** and run the new platform benchmark on that identical file. Its hash is in [M4_BENCHMARKS.md](M4_BENCHMARKS.md). |

The exact optional saved-result inventory must be enumerated on Windows before transfer; no Windows filesystem was accessed. All model and fixture paths above follow the repository preparation scripts and rights records. No EVL-006 held-out vlog file is requested or permitted.

CTranslate2 `model.bin`/tokenizer artifacts and ONNX graphs are portable data; native Python packages must be installed for ARM64. Successful loading and recognition on transferred models remain unverified. Sherpa 1.12.38 needs a separate native environment/wheel check before replay; its runtime was not installed in the primary venv. `tests/sherpa_malayalam_pilot.py` now uses platform-correct peak-RSS accounting, and the hybrid helper accepts `CLIPR_SHERPA_PYTHON` for a native interpreter.

## Verification and known limits

See [M4_BENCHMARKS.md](M4_BENCHMARKS.md) for versions, measurements, final regression results and unmeasured comparisons. Reproduce checks with:

```sh
export PATH="/opt/homebrew/opt/ffmpeg-full/bin:$PATH"
.venv/bin/python -m unittest discover -s tests -v
(cd apps/web && npx tsc --noEmit)
.venv/bin/python tests/run_browser_regression.py
```

The browser runner starts its own API 8011, web 3012 and headless Chrome debugging port 9372, with generated media, separate databases and blank provider configuration. Set `CLIPR_TEST_CHROME` to another local Chrome executable when necessary. Chrome's ARM64 slice is native. Personal browsing profiles are untouched. Its storage is under `storage/regression`; passing runs clean up unless `--keep` is supplied. macOS horizontal-arrow behavior in collapsed native selects differs from Windows; the suite verifies that editor shortcuts leave those keys unclaimed, not native popup-menu selection. POSIX port probes allow `TIME_WAIT` reuse while still rejecting listeners; Windows bind semantics are unchanged.

The engine already passes subprocess arguments as lists, uses `Path`, discovers FFmpeg/FFprobe through PATH, accounts for macOS RSS units, and uses SQLite transactions for concurrency. Regression coverage exercises SQLite claim races, cancellation, resume, dead-owner cleanup, timeline timing and decoded exports. The new export workspace ownership markers let a later worker sweep interrupted render staging; unmarked legacy folders are deliberately left alone. Worker SIGTERM executes cleanup and removes its heartbeat. OS-hard resource isolation, Ubuntu validation, transferred-model inference, Malayalam visual shaping review and independent editorial evaluation remain outstanding. The Windows personal alpha was neither contacted nor interrupted.

## Git publication

The Mac's existing HTTPS credential in `osxkeychain` was rejected by GitHub. No credential was printed, copied or changed. Sprint 8 was published through the connected GitHub account instead: every blob SHA and the complete tree SHA were checked against the locally verified commit before updating `main` with an expected-head lease. Published code checkpoint `24c334a` has the same tree as local `d3cc533`, retained on `sprint8/local-verified`. Future CLI pushes need the owner to repair GitHub authentication (PLT-008); use an approved GitHub sign-in or SSH setup and never put tokens in repository files.

## Gemini model catalogue

A configured key and free-project flag do not populate a fresh router database. Before using Gemini analysis on a new machine, run `python -m engine.discovery list` with the intended local settings. This contacts the Gemini **model metadata listing API only**; it does not send a prompt/media, download weights, generate content or reserve YouTube input time. The running worker reads the resulting catalogue on its next job, so no Studio restart is needed. Do not automatically retry failed analysis jobs or run capability probes as part of this setup.

On December 7 the fresh Mac catalogue was empty and normal Studio analysis failed with `No configured IDs discovered`. Metadata discovery returned 28 available IDs; the existing native video route then resolved to `models/gemini-3.1-flash-lite`. No generation request was sent and the generation ledger remained zero. The user can retry one failed normal Studio job after this repair. Capability probes or additional experiments still require their separate approval/budget; catalogue availability is not a measured generation or quality result (PLT-009).
