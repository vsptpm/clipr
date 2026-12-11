# Sprint 30: English transcription speed (LFA-014)

December 11. Measurement only. No production default, engine, Studio or test file changed. No model download, new dependency, network request or Gemini request. EVL-006 not touched.

## Result

**Batched decoding is about twice as fast and is not acceptable as run. Nothing is adopted.** No other installed setting gives a reliable gain without changing the text.

- Batched decoding (`BatchedInferencePipeline`, batch 8, 4 threads): 1.9 to 2.3 times faster on two full-length sources. It loses whole sentences at chunk joins, turns segments into 30 s blocks, changes words inside 3 of the 5 EVL-022 picks and doubles peak memory (1.8 GB to 3.3–3.6 GB).
- Batched decoding with segment timestamps (`without_timestamps=False`) is worse: it drops a phrase about every 30 s (741 of 8,669 NASA words missing).
- More threads alone (4, 8, 10) give identical text and no reliable speed gain. 10 threads is five times slower.
- Greedy decoding (beam 1, 4 threads, unbatched) is about 1.4 times faster with 2.1 % of words different. Without a reference, whether that is a loss cannot be measured.

## Reference limitation

There is no human reference on this machine. The official NASA transcript (`references/nasa-hwhap-418.json` and its raw page) is absent; `storage/validation/transcription` holds only the mp3. `nasa-check-3590.srt` is Clipr's own Whisper output. EVL-022 has no saved YouTube captions. **Every text figure below is a difference from the production transcript, not a word error rate.** A fresh production run reproduced both saved production transcripts exactly (0 differences), so production is deterministic.

On the excerpt, float32 alone differs from production by 2.1 % of words and moves 4.5 % of word starts by more than 250 ms. Differences of that size are therefore within what an equally valid decoding produces. The full-length losses below are not.

## Method

- Installed: faster-whisper 1.2.1, ctranslate2 4.9.2, model `storage/models/faster-whisper-small`. Apple M4 (4 performance and 6 efficiency cores), 16 GB.
- Production (`engine/providers.py`): `WhisperModel(device="cpu", compute_type="int8", cpu_threads=CLIPR_THREADS or 2)`; `transcribe(word_timestamps=True, vad_filter=True, vad_parameters=dict(min_silence_duration_ms=5000, speech_pad_ms=1000))`, beam 5.
- Batched candidate: `WhisperModel(model, device="cpu", compute_type="int8", local_files_only=True, cpu_threads=4)`, then `BatchedInferencePipeline(model).transcribe(audio, language="en", word_timestamps=True, batch_size=8)`. Beam 5. **The voice filter is not the production one:** the pipeline's defaults were used (speech cut into pieces of at most 30 s, `without_timestamps=True`, no conditioning on previous text).
- Excerpt: NASA HWHAP 418, 600–1140 s (9 min), each configuration in its own process, two rounds (second reversed), a third round for the main ones. Peak memory is the process's maximum resident size.
- Full length: both sources through `transcript.build` (production chunking, joining and caching), the candidate passed as `recogniser=`, each in its own process and store.
- Word times compared on words matched by the benchmark's aligner (`engine/transcript_eval.py`). A pause is a gap of 0.5 s or more between consecutive words.
- Scripts and raw results: `storage/validation/sprint30/` (outside Git).

## Excerpt (9 min)

| Configuration | Wall s (rounds) | Times real time (best) | Peak GB | Words different | Word times |
| --- | --- | ---: | ---: | ---: | --- |
| Production: int8, 2 threads, beam 5 | 71.4, 111.4*, 79.6 | 7.6 | 1.7 | 0 | yes |
| 4 threads | 62.5, 124.8*, 81.2 | 8.6 | 1.8 | 0 | yes |
| 8 threads | 69.1, 149.7* | 7.8 | 1.8 | 0 | yes |
| 10 threads | 334.5, 358.0* | 1.6 | 1.7 | 0 | yes |
| 4 threads, beam 1 | 44.6, 55.1, 53.2 | 12.1 | 1.65 | 2.1 % | yes |
| 4 threads, int8_float32 | 69.2, 82.3 | 7.8 | 1.8 | 0 | yes |
| 4 threads, float32 | 64.1, 80.5 | 8.4 | 2.2 | 2.1 % | yes |
| 4 threads, voice filter off | 69.4, 80.9 | 7.8 | 1.7 | 0 | yes |
| 4 threads, batched 8 | 38.9, 39.1, 50.2 | 13.9 | 3.3–3.5 | 2.4 % | yes |
| 4 threads, batched 8, beam 1 | 29.6, 29.8, 35.3 | 18.2 | 3.2–3.5 | 2.4 % | yes |
| 8 threads, batched 8 | 33.1, 35.0, 43.2 | 16.3 | 3.2–3.6 | 2.4 % | yes |
| 4 threads, batched 8, segment timestamps | 46.0 | 11.7 | 3.5 | 13.1 % | yes |

\* load average 14 to 20 when the run started.

## Full length, batched 8 with 4 threads against production

| | EVL-022 (28.3 min) | NASA 418 (65.6 min) |
| --- | --- | --- |
| Production wall | 320.3 s (5.3 times real time) | 686.4 s (5.7) |
| Batched wall | 171.3 s (9.9), 1.87 times faster | 300.8 s (13.1), 2.28 times faster |
| Peak memory, production / batched | 1.87 / 3.34 GB | 1.82 / 3.60 GB |
| Words different from production | 5.5 % (261 of 4,714) | 4.8 % (416 of 8,669) |
| Word start difference: median / p95 / over 100 ms / over 250 ms | 10 ms / 290 ms / 9.6 % / 5.5 % | 10 ms / 280 ms / 8.5 % / 5.3 % |
| Word end difference: median / p95 / over 100 ms / over 250 ms | 10 ms / 50 ms / 2.3 % / 1.3 % | 10 ms / 50 ms / 2.2 % / 1.3 % |
| Pauses of 0.5 s or more, production / batched | 135 / 141 | 462 / 521 |
| Production pauses still a pause in batched | 75 of 116 comparable | 334 of 396 |
| Sentence-end pauses kept | 49 of 64 | 251 of 258 |
| Segments, production / batched | 486 / 68 (median 2.6 s / 26.2 s) | 634 / 138 |

Other full-length runs: batched with beam 1 on EVL-022 took 142.4 s (11.9 times real time, 3.29 GB, 5.1 % different). Batched with segment timestamps took 174.4 s on EVL-022 (3.63 GB, 8.6 % different, 202 words missing) and 393.0 s on NASA (3.39 GB, 11.0 % different, 741 words missing).

## Differences that would change an editorial decision

- **Segment shape.** Batched segments are blocks of about 30 s. The editorial rules and captions read segments as rows.
- **Sentences lost at chunk joins (NASA).** At 596 s a 37-word passage is missing; at 2348 s the sentence with "30 frames per second"; at 2929 s two sentences; at 1766–1770 s the Hubble servicing sentence is replaced by different words. These sit at the 10-minute chunk edges, so the joiner is the likely cause with 30 s segments (not confirmed).
- **Inside the EVL-022 picks.** 10 differences in 3 of the 5 recommended clips. Pick 5 (240–256 s) loses "you're not doing it, you know,". Pick 1 (307–335 s) ends on "aspect many times" in place of "aspects.". Pick 4 has 5 small differences.
- **Pauses.** A third of EVL-022's production pauses are not pauses in the batched times, so the boundary rules would see different evidence. Unbatched beam 1 also moves pauses (53 of 68 kept on the excerpt), and no timed reference says which is right.

## Recommendation

Do not adopt. Coordinator decision recorded under the owner's rule: batched decoding is not integrated this session, not even as an opt-in.

If LFA-014 is taken further:

1. Restore the NASA reference (`tests/transcription_benchmark.py prepare-podcast` needs the raw episode page) so that accuracy is a real word error rate.
2. Try batched decoding with the production voice filter settings and a joiner check at chunk edges, or on the whole file without Clipr's chunking.
3. Have the owner listen to the changed clips before any opt-in.
4. Budget for 3.6 GB of peak memory.

Greedy decoding (beam 1, unbatched) is the cheaper candidate at about 1.4 times, with no memory cost. It needs the same reference before any decision.

## Limits

- Other jobs shared the CPU throughout. Load average was 2.5 to 12 in round 1, up to 20 in round 2, 5 to 15 in round 3 and 4 to 9 in the full-length runs. The full-length production timings are within 10 % of the earlier ones (664.7 s and 290.4 s), so the speed ratios are indicative, not exact.
- One 9-minute excerpt and two sources, one machine.
- The source of the join losses is inferred from their positions, not traced.
- `ru_maxrss` covers the Python process only, not the FFmpeg children.
- The roadmap, project status and work log are not updated here.
