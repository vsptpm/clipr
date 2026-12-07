# Malayalam token timing and recognition routing

Measured December 6, 2026 · Reviewed December 7, 2026 · CAP-012, CAP-005 and CAP-003

Sherpa INT8 is the preferred experimental Malayalam recogniser. The production recogniser and caption pipeline retain their existing defaults. The study used the approved Sherpa runtime, the existing multilingual Whisper Small model and the saved matched Vegam pilot outputs. No new model or alignment package was acquired.

## Native time semantics

The pinned Sherpa `v1.12.38` source (`aacfe96ff74d98d2b442e1aa45f3fba62151cd4a`) records the encoder-frame index on a greedy CTC emission. Blank frames are skipped, and consecutive repeated argmax tokens collapse. The CTC recogniser multiplies the remaining frame indices by its 10 ms feature hop and the model's subsampling factor. This is a decoder emission position relative to the supplied PCM. It does not describe the acoustic start or end of a grapheme, token or word. The pinned Malayalam output uses a 40 ms grid. [Greedy decoder](https://github.com/k2-fsa/sherpa-onnx/blob/aacfe96ff74d98d2b442e1aa45f3fba62151cd4a/sherpa-onnx/csrc/offline-ctc-greedy-search-decoder.cc#L34-L48) · [Time conversion](https://github.com/k2-fsa/sherpa-onnx/blob/aacfe96ff74d98d2b442e1aa45f3fba62151cd4a/sherpa-onnx/csrc/offline-recognizer-ctc-impl.h#L24-L76)

The prototype joins display pieces, expands SentencePiece's word marker, groups at whitespace and then applies NFC. Malayalam combining marks, joiners and chillus stay in their word. Punctuation and numerals remain as displayed. The first and last token emissions are carried as absolute source anchors with `recognised-token-point` provenance. Every derived group has `inferred-token-group` provenance. A group may have a midpoint `endEstimate` if the next group begins at a later disjoint token. A shared token or final group leaves the estimate unset. None of these groups is marked `audio-aligned` or enters animated captions. The timing validator rejects out-of-source, non-finite and non-monotonic token arrays instead of clamping them.

There are no independently timed Malayalam words in the available FLEURS references, and the local Wikitongues fixture has no word reference. Word-error scoring is possible on FLEURS, while acoustic word-start and word-end error remain unmeasured. Constructed transition intervals give known language membership at the utterance level only.

All 1,247 native points across the 16 pilot items fell on the 40 ms grid within float tolerance. The model metadata has subsampling factor 4. Word grouping reproduced the recogniser's normalized output in all 16 items. On the 12 Malayalam items it assigned a token anchor to 177 output tokens under the scoring tokenizer and an inferred end to 165. On the three mixed items the corresponding counts were 72 and 69. The emitted vowel on silence also had a native token point, illustrating why a valid point is not evidence that speech occurred.

## Offline router and comparison

The bundled Silero speech gate proposes spans with a 180 ms minimum silence and a nine-second maximum. Whisper Small detects one language per span. The router requires probability at least 0.65 and a 0.20 margin for Malayalam or English. Confident Malayalam goes to Sherpa, confident English to Whisper Small, and uncertain spans to Whisper Small with automatic language detection. Each request can read 200 ms across each edge. Core ownership is half-open and divides overlaps at the midpoint between adjacent speech spans. The merger suppresses near-identical, equal-text edge anchors across owned windows, while keeping later repeated words. A language change inside a voiced span can be missed because one decision is made per span. Alternate text and fallback language disagreement are recorded for inspection. The study does not fuse output using model confidence as if it were comparable across recognisers.

The four arms share the exact PCM for 12 Malayalam read-speech items, three concatenated Malayalam/English items and a silence control. Sherpa-only and Vegam results are reused from the pinned pilot on these same items. The Whisper-only arm uses whole-item automatic language detection and recogniser-provided word timings. The router arm records both processes. Its memory figure is the sum of independent process peaks, an upper bound on simultaneously resident memory. RTF includes speech gating, language detection, Sherpa IPC and recognition for the routed arm. The saved baselines measured recognition only in the earlier session. Wall times are observations from the Windows development machine, with other local work possible. Reference text scoring is summed per item, so deleting a word from one clip cannot be hidden by an insertion in another.

English spelling and Malayalam transliteration are scored separately. Latin-script exact match uses all 69 Latin-script reference words. A fixed list of common phonetic spellings covers a smaller set of reference occurrences from the English passages. This second score accepts a listed Malayalam transliteration or correct Latin spelling and reports phonetic-only matches as well. Unlisted transliterations are out of scope. The constructed clips join read-speech utterances across deliberate language transitions, so the results do not establish natural code-switching accuracy.

## Reproduction

Run `python tests/malayalam_hybrid_study.py`, `python tests/malayalam_hybrid_study.py --long`, `python tests/malayalam_hybrid_study.py --boundary-study` and `python -m tests.malayalam_hybrid_score` from the Clipr root with the existing environment. The worker uses its separate embedded Sherpa interpreter, explicit local model/token hashes and a private child process. Raw outputs and experiment results remain in ignored `storage/validation/malayalam-hybrid/`.

## Recognition results

| Arm | Malayalam CER / WER | Mixed CER / WER | Latin exact, of 69 | Phonetic-only / exact-or-phonetic, of 19 | Malayalam / mixed RTF | Peak working set, MiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Sherpa INT8 | 5.68% / 22.09% | 65.67% / 77.42% | 0 | 4 / 4 | 0.102× / 0.103× | 513 |
| Whisper Small | 101.23% / 112.21% | 94.01% / 93.55% | 6 | 0 / 1 | 2.004× / 1.246× | 696 |
| Vegam | 7.88% / 32.56% | 65.14% / 78.49% | 0 | 2 / 2 | 1.671× / 1.357× | 1,932 |
| Hybrid | 32.04% / 49.42% | 15.85% / 26.88% | 56 | 0 / 12 | 2.061× / 2.391× | 1,042 upper bound |

The hybrid emitted nothing on the silence control. Each single-recogniser arm emitted one scored token. Malayalam timing coverage in the hybrid was 161 token-group anchors and 26 recognised word intervals across 187 output tokens. On mixed speech it was 16 anchors and 72 recognised word intervals across 88 output tokens. Thirteen of the mixed token groups had inferred ends. Whisper Small emitted recognised word intervals for all 103 Malayalam output tokens and all 15 mixed output tokens, with poor recognition accuracy. Vegam's fast baseline emitted text only. There are zero independently verified word intervals in these tests.

The router chose Malayalam 28 times, English six times and the uncertain fallback nine times. It discarded eight out-of-core words and no additional seam duplicates in the matched set. In `mixed-0`, the Malayalam portion was called Hindi at 0.41 confidence and took the uncertain path, which also returned Hindi. In `mixed-1`, whole-item Whisper produced no text while the routed arm emitted 42 scored tokens. These disagreements are a reason to retain the raw decisions. They do not prove one fallback is systematically best.

The gap-removal probe classified the English shoulder as English at 0.94 and the Malayalam shoulder as English at 0.39, which abstained. The crossing window was called English at 0.61 and also abstained. One detection over an uninterrupted language boundary did not recover both languages. The constructed mixed advantage establishes the usefulness of segmentation on this fixture set. On monolingual Malayalam the hybrid was slower and had higher WER than Sherpa. It also exceeded the Sherpa-only memory target. Keep Sherpa as the preferred experimental Malayalam path, and assess the router on independent conversational references before relying on it.

## Continuous speech and cancellation

Used the existing rights-cleared Wikitongues Malayalam speech fixture, separate from the held-out vlog. One 90 s decode took 24.56 s and peaked at 2,074 MiB in the Sherpa worker. A fresh worker decoded 180 s in twelve 15 s cores with 0.5 s context in 13.84 s, including IPC, and peaked at 459 MiB. The parent peaked at 74 MiB. All 368 retained group anchors were monotonic and within source bounds. Core ownership excluded 23 padding groups and the seam rule suppressed two near-repeat groups. Across the shared first 90 s, the chunked and whole hypotheses differed by 35 edits over 169 whole-run words, including four deletions and two insertions. This is disagreement between runs. No reference exists to identify which words were correct or how many actual words were lost at joins.

Sprint 6 replayed the continuous recording with `python tests/malayalam_hybrid_study.py --join-diagnostic`. It reproduced the 35 edits. Within 0.5, 1 and 2 seconds of the five internal joins, there were respectively 1 of 7, 3 of 18 and 7 of 40 edits among the corresponding alignment operations. The other 28 edits fell outside every two-second band. Both hypotheses contribute their native-token-derived anchors to those bands, so this is localisation of disagreement rather than an independent measure of word timing or recognised content. No decoder or overlap settings changed.

The cancellation timer started after the child acknowledged native decoding. The next 90 s decode was cancelled and the child reaped in 0.76 s from submission, including IPC and the deliberate 0.30 s wait. The test affected only its own inference process.
