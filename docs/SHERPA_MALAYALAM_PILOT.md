# Sherpa INT8 Malayalam pilot

December 6, 2026 · CAP-012, CAP-005, CAP-003 · Recognition only

Sherpa is now the preferred experimental Malayalam recogniser. The follow-up tests decoder timing, long audio and mixed-language routing in isolation. [Malayalam research](MALAYALAM_HYBRID_RESEARCH.md)

## Isolated Windows runtime

The pilot uses the official CPython 3.12.10 x64 embeddable distribution in `storage/validation/sherpa-pilot/python/`. Its isolated `python312._pth` contains only the standard library, runtime directory and adjacent private wheel contents. Wheel metadata was examined before use and neither wheel injected startup `.pth` code. No Python registration, global launcher or Clipr package changed. The model and vocabulary are local files. The benchmark sets offline Hugging Face and Transformers flags and uses no model loader that executes remote code. The pinned root Sherpa wheel has one dependency, `sherpa-onnx-core==1.12.38`; the core wheel has no declared dependencies. [CPython artifacts](https://www.python.org/downloads/release/python-31210/) · [Sherpa runtime](https://pypi.org/project/sherpa-onnx/1.12.38/) · [Sherpa core](https://pypi.org/project/sherpa-onnx-core/1.12.38/)

| Artifact | Size, bytes | Verified SHA-256 and licence |
| --- | ---: | --- |
| CPython 3.12.10 x64 embedded ZIP | 11,133,606 | `4acbed6dd1c744b0376e3b1cf57ce906f9dc9e95e68824584c8099a63025a3c3`, matched the digest published in Python's Sigstore bundle. The bundle signature itself was not verified. PSF licence. |
| `sherpa_onnx-1.12.38-cp312-cp312-win_amd64.whl` | 2,174,478 | `43a5d947872fa84db60f426acfd62b4d6124a02f7165e07c682e5eae8caefd4c`, matched PyPI. Apache-2.0. |
| `sherpa_onnx_core-1.12.38-py3-none-win_amd64.whl` | 15,635,506 | `f90fb6a963e819b4405204a5850636e3b32ad25873a1b536e4d3ff44597458c8`, matched PyPI. Apache-2.0. |
| `ml/model.int8.onnx` | 197,595,555 | `dcbdfa9f773db910508b40b703cb76c5974e8d4c6f123ea81265b40853c3f0c2`, matched the pinned Hub LFS digest. Converter's declared licence Apache-2.0, with AI4Bharat attribution. |
| `tokens.txt` | 67,605 | `ee60967630213f31951817ac8b402b92ec18cce80718a24a49b388e56672dfb2`, recorded locally after verifying Git blob `4fd63ec413c32fcc5d5c035762decc5180363283` at the same model revision. Same model release. |

The model pin is `9721eb71eea141fae0982cfcdb9dd2e3d4953c4a`. Total downloaded artifact size was 226,606,750 bytes, including the required core wheel and isolated interpreter. The model, tokens and requested Python wrapper alone total 199,837,638 bytes. The extracted and archived environment and model occupied 296,912,400 bytes before benchmark media. No dependency expansion into CTC alignment, stable-ts or Torch occurred. This is internal evaluation. Redistribution still needs an artifact-specific rights review. [Pinned model tree](https://huggingface.co/parismitaglobalsolutions/indicconformer-sherpa-onnx/tree/9721eb71eea141fae0982cfcdb9dd2e3d4953c4a)

## Method

Both recognisers read identical, hash-checked 16 kHz mono PCM, with two CPU threads. Sherpa uses whole-utterance CTC, and Vegam uses Clipr's existing short-window, batch-8 greedy recognition configuration. The comparison includes 12 preselected FLEURS Malayalam utterances, three constructed Malayalam/English sequences with a 250 ms gap at the language boundary, and a five-second silence control. The constructed sequences exercise language transitions between read utterances. Natural code-switching and conversational Malayalam remain outside this sample. FLEURS can overlap model training, so the results establish preliminary behaviour only. [Existing FLEURS fixture provenance](../examples/transcription-fixtures.json)

Cold times measure import, model load and first decode separately in a fresh process, after the earlier smoke or other filesystem access may have warmed the Windows cache. Warm time is the median of three recognitions of that same 7.44 s utterance with the model loaded. Real-time factors divide measured recognition by media duration. Peak RSS is the process's Windows peak working set, including native allocations. Transport, PCM staging and separate forced alignment are excluded from recognition time. Names and numerals use exact normalized reference-word controls. Numeric forms emitted as words are recorded separately from exact digit matches.

## Results

| Measure | Sherpa INT8 | Existing Vegam |
| --- | ---: | ---: |
| Malayalam CER / WER, 12 clips, 166.80 s | 5.68% / 22.09% | 7.88% / 32.56% |
| Malayalam recognition wall time / RTF | 16.97 s / 0.102× | 278.67 s / 1.671× |
| Malayalam word deletions / insertions / substitutions | 2 / 7 / 29 | 1 / 15 / 40 |
| Malayalam letters among output letters | 924/924 | 901/901 |
| Constructed mixed CER / WER, 3 clips, 54.33 s | 65.67% / 77.42% | 65.14% / 78.49% |
| Constructed mixed recognition wall time / RTF | 5.59 s / 0.103× | 73.70 s / 1.357× |
| Correct Latin-script reference words on mixed runs | 0/69 | 0/69 |
| Import / model load / first recognition | 0.19 / 1.14 / 0.84 s | 0.44 / 2.23 / 24.94 s |
| Warm median recognition on 7.44 s clip | 0.65 s | 12.39 s |
| Peak working set during recognition | 513.30 MiB | 1,931.57 MiB |

The isolated pilot including PCM and reports occupied about 304 MB on disk before the regression log. Sherpa met the 1 GB disk and peak working-set budgets. The read-speech result qualifies it for an unseen-speaker comparison. CER and WER are sensitive to the exact subset and text representation. Conversational caption quality remains unmeasured.

- **Names and numerals.** Sherpa matched one of two exact names and emitted an alternate spelling for George. Vegam matched both on the same item. Sherpa matched zero of four exact digit tokens and wrote all four values as Malayalam number words. Vegam kept one digit token and wrote the other three as words. The scoring rules intentionally charge these representation differences as errors.
- **Missing and extra output.** Word counts above come from edit scoring. Insertions on real speech are unmatched output, which can include tokenisation variants. On five seconds of generated silence, Sherpa returned one Malayalam vowel and Vegam one Malayalam word. Both runs can emit spurious text in silence, so neither should bypass Clipr's existing speech gate.
- **Native timestamps.** Sherpa returned 1,247 recognised token time points across the 16 inputs, with one time per token. Within each clip they were monotonic and within bounds. The points have no word end or independent accuracy reference. Vegam's recommended fast pass emitted no word timestamps. A separate word-timestamp run on the 7.44 s smoke item produced eight in-range recogniser word spans in 12.67 s. Neither set is a forced-alignment result. Alignment runtime, independently measured start/end error and timed-word coverage remain unmeasured.

No recogniser was adopted. Use unseen conversational Malayalam with independently timed references and natural code-switches before deciding whether Sherpa can become an opt-in backend. Keep CTC and stable-ts checkpoints outside this approval.

Run the harness from the Clipr root. It expects the pinned artifacts to be present before launch and refuses unexpected model or fixture hashes.

```powershell
.\.venv\Scripts\python.exe -m tests.sherpa_malayalam_pilot prepare
.\storage\validation\sherpa-pilot\python\python.exe -X utf8 tests/sherpa_malayalam_pilot.py sherpa --model storage/validation/sherpa-pilot/model --smoke
.\storage\validation\sherpa-pilot\python\python.exe -X utf8 tests/sherpa_malayalam_pilot.py sherpa --model storage/validation/sherpa-pilot/model
.\.venv\Scripts\python.exe -X utf8 tests/sherpa_malayalam_pilot.py vegam --model storage/models/vegam-whisper-medium-ml-int8
.\.venv\Scripts\python.exe -m tests.sherpa_malayalam_pilot score
```
