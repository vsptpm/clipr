# Multilingual transcription

December 5, 2026. Tasks LFA-010, LFA-001, CAP-004 and EVL-011. Baseline `250d34c`.

This is the first time real speech has gone through Clipr's whole-source transcript stage. One approved model, Whisper Small multilingual, was installed and measured against references written by people.

## Summary

- **English works.** A real recording of 2 h 9 min with twelve speakers came out as one timed transcript at 6.5% word error, in 14 resumable chunks, with no repeated or out-of-order text at the joins. Read English scored 13.4% and a four-person meeting with overlapping speech 38.6%.
- **Malayalam does not work with this model.** Word error is 99% and character error 99% on 60 read sentences. The output is not Malayalam script. The investigation below shows this is the model, not the pipeline. A Malayalam fine-tune of Whisper Medium, tried afterwards, reaches 13.6% character error and is too slow: see [step 1](#comparative-benchmark-step-1-result).
- **Hindi is poor.** 57.9% word error, in the right script.
- **Word timings are good on English.** Median start error 0.05 s on 1,858 words of meeting speech, with 83% within 250 ms.
- **Not measured:** code-switched Malayalam and English, two-person podcasts, conversational Malayalam, Malayalam word timings and long-form Malayalam. No rights-cleared recording with an independent reference was found for any of them. They are listed under [Missing fixtures](#missing-fixtures).
- **No provider request was made.** No other model was downloaded.

The recogniser's own confidence is not used anywhere below as a measure of accuracy. On the Malayalam fixture it reported a mean of 0.49 for text that was entirely wrong.

## Hardware and configuration

| Item | Value |
| --- | --- |
| Machine | Development laptop, Intel Core i5-1345U, 10 cores and 12 threads |
| Memory | 15.7 GB installed, about 3.7 GB free during the runs |
| Graphics | Intel integrated only. No CUDA device, so no GPU or VRAM is used |
| Disk | 133 GB free before installation |
| Python | 3.14.3 in the project's `.venv` |
| FFmpeg | 8.1.2 |
| Model | `Systran/faster-whisper-small`, revision `536b0662742c02347bc0e980a01041f333bce120` |
| Model check | `model.bin` is 483,546,902 bytes, SHA-256 `3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671`, equal to the hub's. Multilingual: 99 languages, 51,865 tokens, including the Malayalam language token |
| Identity in transcripts | `faster-whisper:faster-whisper-small:483546902:b55496ac7940:cpu-int8` |
| Compute | CPU, INT8 |
| Decoding | Task `transcribe`, never `translate`. Word timings on. Everything else is the library's default: beam 5, voice activity filter off, previous-text conditioning on, temperature fallback on |
| Threads | 4 for this benchmark (`CLIPR_THREADS=4`). The project default stays 2 |
| Chunking | At most 600 s with 15 s overlap, cut at quiet stretches |

## Installation and storage

```
pip install -r requirements-speech.txt
```

| Package | Version |
| --- | --- |
| faster-whisper | 1.2.1 |
| ctranslate2 | 4.9.2 |
| av (PyAV) | 18.1.1. Pinned below 19: version 19 removed an argument that faster-whisper passes when it opens a file |
| tokenizers | 0.23.3 |
| onnxruntime | 1.32.0 |
| huggingface_hub | 2.6.0 |
| numpy | 2.5.5 |
| pypdf | 7.2.0. Benchmark tooling only, to read the court transcript |

| Storage | Size |
| --- | --- |
| Virtual environment | 264 MB before, 505 MB after |
| Model, `storage/models/faster-whisper-small` | 464 MB |
| Benchmark downloads, `storage/validation/transcription/raw` | 252 MB |
| Prepared media, `storage/validation/transcription/media` | 366 MB |
| References, results and stage store | 8 MB |

Everything under `storage/` is ignored by Git. No weights, media or recordings are committed.

To transcribe a file:

```
python -m engine transcript --input talk.mp4 --confirm-rights --language en \
    --whisper-model storage/models/faster-whisper-small --run talk --output talk.transcript.json
```

`--language auto` detects the language per chunk. `--run` names the run so a later call resumes or cancels it. `--backend` chooses the recogniser and has one value today.

## Fixtures

Provenance, licences and references are in [`examples/transcription-fixtures.json`](../examples/transcription-fixtures.json). Rebuild with `python tests/transcription_benchmark.py prepare`. References are read only by the benchmark and by `engine/transcript_eval.py`. No production code reads them.

| Fixture | Speech | Length | Licence | Reference |
| --- | --- | ---: | --- | --- |
| Narration | English, one speaker over music | 81 s | CC BY 3.0, Wikimedia Commons | Subtitles written by a person, 9 cues with times |
| FLEURS English | English, read sentences | 607 s | CC BY 4.0 | Sentence text. Sentence edges measured from the sound |
| FLEURS Malayalam | Malayalam, read sentences | 958 s | CC BY 4.0 | As above |
| FLEURS Hindi | Hindi, read sentences | 723 s | CC BY 4.0 | As above |
| AMI meeting ES2002a | English, four people, laughter, interruptions, overlap | 1,273 s | CC BY 4.0 | 2,600 words with start and end times per speaker, 50 laughs |
| Court argument | English, twelve speakers | 7,744 s | Public domain, US government | The Court reporters' transcript: 710 turns. No times. Tidied, so not strictly verbatim |
| Travel music | Music and ambience, no speech | 116 s | CC BY 3.0, Wikimedia Commons | No speech |
| Silence, pink noise | Generated | 120 s each | — | No speech |
| Wikitongues Malayalam | Malayalam, one speaker, unscripted | 244 s | Creative Commons, Wikimedia Commons | None. Shown as an example only |

Each FLEURS fixture is the first 60 recordings of the dev split joined with one second of silence between them.

No third-party standard-licence YouTube video was downloaded. The held-out Malayalam vlog (EVL-006) was not opened, downloaded or analysed.

### Missing fixtures

| Needed | Why it is missing |
| --- | --- |
| Malayalam and English mixed in one conversation | No rights-cleared recording with a reference by a fluent person was found. **Code-switching accuracy is not measured** |
| Two-person podcast, Malayalam and English | No rights-cleared recording with a transcript and speaker turns |
| Conversational or noisy Malayalam | The only Malayalam reference is read speech, one sentence at a time |
| Malayalam word-timing reference | FLEURS gives sentence text only |
| Long-form Malayalam | The held-out vlog must not be used. No other authorised source over an hour exists |
| Podcasts as such | One English two-person podcast was added on December 6: NASA's Houston We Have a Podcast 418, 5.7% word error ([result](BENCHMARKS.md#podcast-transcription--nasa-episode-418--local)). It is audio only and the guest speaks 88% of the time. The other sources of P1 to P6 are still to be chosen by the owner |

The owner can close most of these by supplying or recording a few minutes of mixed speech and writing down what was said.

## Scoring rules

`engine/transcript_eval.py`, tested by `tests/test_transcript_eval.py`.

Both texts get the same normalisation before comparison:

1. Unicode NFC.
2. Malayalam chillu letters written as consonant, virama and joiner become the atomic chillu letter. Zero-width joiners and non-joiners are then removed.
3. Case is folded.
4. Apostrophes are removed. All other punctuation becomes a space.
5. Digits, spelling and script are left alone. A number written as digits against the same number in words counts as an error. Malayalam written in Latin letters counts as an error. Nothing is transliterated or translated.

Word error rate is substitutions, deletions and insertions over reference words, from an exact edit alignment. Character error rate is the same over characters without spaces. Long texts are aligned in pieces pinned on word sequences that occur once in both. Missing speech is a run of five or more deleted reference words. Invented speech is a run of five or more inserted words.

## Results by language

| Fixture | Language asked | WER | CER | Missing runs | Invented runs | Script of output |
| --- | --- | ---: | ---: | --- | --- | --- |
| Narration | en | 7.2% | 2.5% | 0 | 0 | Latin |
| FLEURS English | en | 13.4% | 8.5% | 1 (33 words) | 0 | Latin |
| AMI meeting | en | 38.6% | 30.6% | see below | 5 (213 words) | Latin |
| Court argument, 2 h 9 min | en | 6.5% | 4.4% | 23 (163 words) | 0 | Latin |
| FLEURS Hindi | hi | 57.9% | 30.5% | 6 (95 words) | 0 | Devanagari |
| FLEURS Malayalam | ml | 99.3% | 99.4% | most of the text | — | 99.6% Latin |
| FLEURS Malayalam | auto | 98.8% | 100.1% | 5 (343 words) | — | 98.8% Latin |

Notes:

- **Court argument.** 23,011 reference words: 403 substituted, 1,004 deleted, 79 inserted. Most deletions are single words. The reporters' transcript is tidied, so part of the error is the reference.
- **AMI meeting.** 581 deletions and 241 insertions. The five inserted runs are real speech before the annotations begin at 50 s, so they are not inventions. The reference orders words by start time across four speakers, and 310 word pairs overlap, so no single word order is correct. The figure is a ceiling on the error, not an estimate of it.
- **FLEURS English.** One sentence of 33 words was dropped whole.
- **Malayalam.** 0 of 879 reference words were recognised. Detail is in [the investigation](#malayalam-investigation).

### No speech

| Input | Language asked | Words produced |
| --- | --- | ---: |
| Digital silence, 120 s | auto | 1 ("you") |
| Digital silence, 120 s | ml | 0 |
| Pink noise, 120 s | auto | 0 |
| Pink noise, 120 s | ml | 0 |
| Travel music, 116 s | auto and en | 18 segments of one word ("You") |

The model invents short words over music. A podcast intro with music would get them as captions. This is CAP-013.

**Fixed on December 6 (CAP-013).** `tests/no_speech_study.py` compared settings of the same model, Whisper Small, on 120 s each of the music, silence and noise fixtures, asked for English and for automatic language, and on three English fixtures. Results: `storage/validation/transcription/results/no-speech-study.json`, outside Git.

| Setting | Invented words, six runs | Narration, word error | Read English, 120 s | Meeting, 300 s |
| --- | ---: | ---: | ---: | ---: |
| As before | 38 | 7.2% | 19.1% | 34.1%, 80 words lost |
| Library voice filter, default | 2 | 5.6% | 8.5% | 39.3%, 138 lost |
| Drop words beside two seconds of silence | 2 | 7.2% | 19.1% | not run |
| Drop short segments the model is unsure of | 14 | 7.2% | 19.1% | not run |
| Default voice filter and drop short unsure segments | 0 | 5.6% | 8.5% | 41.1%, 150 lost |
| Voice filter, lower threshold and three-second gaps | 3 on music | not run | not run | 38.2%, 98 lost |
| **Voice filter that skips only gaps of five seconds or more, one second kept each side** | **0** | 5.6% | 18.6% | 34.5%, 90 lost |

- The default filter looked best until the meeting was run: it cuts quiet and distant speakers, and the short-segment rule deleted real words such as "Okay" and "Very good".
- The adopted setting leaves no invented word and moves English word error by -1.6, -0.5 and +0.4 points, inside the one-point rule. It is `speech_options()` in `engine/providers.py`, used by caption recognition at export and by `engine transcript`. `CLIPR_SPEECH_FILTER=0` turns it off.
- The read-English figure of 19.1% is mostly 34 words the model skips at clip joins. The default filter recovers them and the adopted one does not.
- Transcript parts stored before the change are not reused, because the model identity now records the filter.
- **Limits.** One music track, one model, English and automatic language only. The Malayalam fine-tune was not run with the filter. Speech over music was not tested: no fixture.

### Code-switching

Not measured: there is no fixture. One thing is visible without one. With automatic detection on the unscripted Malayalam recording, the model heard Malayalam and wrote English sentences. It translates or invents instead of transcribing, which is the opposite of what mixed speech needs.

## Timestamp accuracy

| Measure | Fixture | Result |
| --- | --- | --- |
| Word start | AMI meeting, 1,858 matched words against hand-timed words | Median 0.05 s, 90th percentile 0.49 s. 68.1% within 100 ms, 83.2% within 250 ms, 90.3% within 500 ms |
| Word start, per chunk | AMI meeting | Mean signed error −0.11 s and +0.06 s. No drift between chunks |
| Cue start and end | Narration, 9 subtitle cues | Median 0.20 s and 0.21 s. Subtitle times are display times, not speech edges |
| Sentence start and end | FLEURS English, edges measured from the sound | Median 0.41 s and 1.07 s |
| Absolute mapping late in a long source | Court argument: 60 s excerpts recognised alone at 50, 90, 117 and 127 minutes, compared with the whole-source words | Median 0.00 s, 95.0 to 97.6% within 100 ms |

The last row uses the same recogniser on both sides. It shows that chunk offsets are mapped correctly at the end of a two-hour source. It does not measure accuracy. No hand-timed reference exists for the long recording or for any Malayalam or Hindi speech.

## Segmentation and readability

| Measure | Fixture | Result |
| --- | --- | --- |
| Segment ends at sentence ends | FLEURS English | Precision 0.85, recall 0.93. 1.1 segments per sentence |
| Segment ends at sentence ends | Court argument | Precision 0.32, recall 0.63 |
| Segment ends at speaker changes | Court argument | Recall 0.51 |
| Segment ends at speaker changes | AMI meeting | Recall 0.25 |
| Reading speed of segments | Court argument | Median 19.0 characters per second. 42.8% over 20. Median length 2.56 s |

Read sentences with pauses are segmented well. Continuous argument is cut mid-sentence two times in three, and nothing tracks who is speaking. Recogniser segments are not usable as captions or as clip boundaries without the cue work in CAP-003 and the dialogue-boundary tasks.

## Long-form validation

The court recording, 7,744 s, through `engine transcript` with real recognition.

| Check | Result |
| --- | --- |
| One transcript for the whole source | Yes. 2,474 segments, 22,095 words with measured timings, coverage 0.0 to 7,744.1 s, longest gap 6.2 s, nothing unread |
| Chunks and joins | 14 chunks, 13 joins |
| Duplicates at the joins | 77 removed. 0 repeated word runs left across any join |
| Order | 0 out-of-order or overlapping segments |
| Origin and coverage recorded | Yes: route, model identity, language asked and heard, script shares, coverage |
| Cancellation | 1.1 s from request to exit, exit code 4, finished chunks kept, no temporary folder left |
| Killed process | Killed with 4 chunks complete, leaving a 19.2 MB temporary folder. The next run reused the 4, recognised the other 10 and swept the folder |
| Reuse of the finished transcript | 0.35 s |
| Peak temporary storage | 18.3 MiB. 0 left |
| Resource safeguards | The run stayed inside the configured ceilings for source length, step time, temporary space, free disk and memory |

One defect was found here and fixed. Straight after the kill, one worker process was still exiting, so stage recovery released nothing on the first attempt. `stop_tree` now waits for the tree to exit. The unit tests cover it. The kill test on the real recording was not repeated after the fix.

A second defect was found by the silent fixtures: a recording with no speech raised an error. It now yields a valid empty transcript, and a partial run still raises.

## Performance

Four threads, CPU INT8. Real-time factor is recognition seconds per second of sound, so lower is faster.

| Fixture | Length | Real-time factor | Peak memory |
| --- | ---: | ---: | ---: |
| Narration, English | 81 s | 0.20 | 622 MiB |
| FLEURS English | 607 s | 0.27 | 801 MiB |
| AMI meeting | 1,273 s | 0.28 | 814 MiB |
| Court argument | 7,744 s | 0.34 | 929 MiB |
| FLEURS Hindi | 723 s | 1.33 | 1,110 MiB |
| FLEURS Malayalam, forced | 958 s | 0.85 | 1,044 MiB |
| Wikitongues Malayalam, forced | 244 s | 1.55 | 1,021 MiB |

- A two-hour English source takes about 43 minutes of recognition on this laptop.
- Thread scaling on five minutes of meeting audio: 0.30 at 2 threads, 0.24 at 4, 0.22 at 8.
- Languages the model handles badly are three to five times slower, because failed decoding is retried at higher temperatures.
- The Malayalam automatic run shared the processor with the investigation, so its time (1.57) is not a clean measurement.
- VRAM: none. Temporary storage never exceeded 18.3 MiB.

## Transcript examples

Output as produced, before any caption shaping.

Court argument, English:

```
0.00-5.42   We'll hear argument this morning in case 23719, Trump versus Anderson. Mr. Mitchell?
8.32-14.00  Mr. Chief Justice, may it please the Court. The Colorado Supreme Court held that President
```

AMI meeting, English:

```
4.50-7.56   It's like, gosh, you've already produced a PowerPoint presentation.
7.72-9.28   I think it's already on, actually.
```

Narration, English, with a typical error on an acronym:

```
19.02-22.24 Amorizes protons, which are abundant in the human body.
```

FLEURS Hindi, right script, many wrong words:

```
25.86-32.34 आरम्द वर्शास ने कहा मेंने अपनी बहन और उनकी डोस्त को खो दिया
```

FLEURS Malayalam, language forced to `ml`:

```
reference   പോയിന്റ് മരിയനും ഫെയർ‌മോണ്ടും തമ്മിലുള്ള ദൂരം ഒറ്റപ്പെട്ട ബാക്ക്‌വുഡ് ഭൂപ്രദേശങ്ങളിലൂടെ ...
37.22-48.94 какую ioni btil sanctioned the своей chуть
49.12-49.36 dale kala Juda ists
```

Wikitongues Malayalam, automatic detection. The model heard Malayalam and wrote English:

```
0.00-1.26   I'm Vikipatiya.
1.26-2.44   I recorded this video for vikkitungs project.
```

## Malayalam investigation

**Conclusion: a recognition failure of the model. No pipeline defect contributes.**

| Question | Finding |
| --- | --- |
| Is it the multilingual model? | Yes. The weight file's hash equals the hub's for `Systran/faster-whisper-small` at the revision above. The tokenizer has the Malayalam language token |
| Language and task settings | Language `ml` is passed through. Task is `transcribe`. Detection on its own gives `ml` at 0.975, and on 7 of 8 single clips |
| Decoded audio | The source clip is 16 kHz mono float. The chunk the pipeline hands to the recogniser is sample-for-sample equal to it: maximum difference 0 |
| Reference and normalisation | The reference is Malayalam script from the dataset. The chillu rule and NFC are tested. A scoring fault could not turn Malayalam into Latin letters |
| Forced Malayalam against automatic | Both fail: 99.3% and 98.8% word error |
| Raw recogniser output, no pipeline | One original clip given directly to the model produced Latin, Khmer, Sinhala, Kannada and Tibetan characters under four settings: forced, forced without word timings, automatic, and greedy at temperature 0. Eight single clips forced to `ml` all scored 100% character error |
| Voice activity filter | Off, so it removed nothing |
| The missing first 37 s | The raw model on the first 60 s of the joined file also starts at 30.0 s. The model drops the opening windows when its decoding fails. Chunking did not cause it: the fixture's first chunk starts at 0 |

Whisper Small recognises that the speech is Malayalam and cannot write it. This matches what others publish for stock Whisper on Malayalam at every size. It is a property of the model family's training data, not of its size alone, which matters for the choice below.

## Alternatives for Malayalam

Figures in this table are published by the model authors or third parties, or are estimates. **None was measured here.** Nothing was installed and no Gemini request was sent.

| Candidate | Expected Malayalam accuracy | CPU on this laptop | Memory | Licence | Timestamps | Code-switching | Integration |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Whisper Medium, stock | Poor. Stock Whisper is weak on Malayalam at every size | Runs. About three times slower than Small by size, so near real time for English | About 0.8 GB of weights at INT8, 1.5 to 2 GB in use (estimate) | MIT | Word level, as today | Trained on mixed data, but tends to translate. Unmeasured | None: same loader, another model directory |
| Whisper Large V3 Turbo, stock | Unknown. No Malayalam figure found. Expected to be weak like Large V3 | Runs. Large encoder with a small decoder | About 1.5 GB in use at INT8 (reported) | MIT | Word level | As above | None |
| Whisper Large V3, stock | Poor. One model card reports about 97 word error on FLEURS Malayalam without fine-tuning | Slower than real time, likely 1.5 to 2 times the sound's length for English | About 1.6 GB of weights at INT8, 3 GB or more in use (estimate). Tight against 3.7 GB free | MIT | Word level | As above | None |
| Whisper Medium fine-tuned for Malayalam: `thennal/whisper-medium-ml`, converted as `smcproject/vegam-whisper-medium-ml` | Published: word error 38.6 raw and 11.5 normalised on Common Voice 11 | Runs, as Whisper Medium | INT8 build about 785 MB | Apache-2.0 model, MIT conversion | Word level, same mechanism. Accuracy after fine-tuning unknown | Unknown. Fine-tuning on Malayalam may weaken English. One card shows Tamil detected on a Malayalam clip, so the language should be forced | None: a CTranslate2 model for the existing loader |
| Whisper Large V3 fine-tuned: BuzzASR Malayalam | Published: word error 53.8, character error 17.3 on FLEURS | As Large V3 | As Large V3 | Research use. Not suitable for a product without clearance | Word level | Unknown | Needs conversion to CTranslate2 |
| AI4Bharat IndicConformer 600M multilingual | Built for Indian languages. AI4Bharat's IndicWhisper reports about 22.6 on its FLEURS Malayalam benchmark. No directly comparable figure for the Conformer was verified | ONNX on CPU. The published INT8 build is reported to fail on CPU, so full precision is likely | About 2.4 GB of weights (estimate from 600 M parameters) | MIT | Not confirmed. CTC output can be aligned, but no word timings are documented | Weak by design: one script per language, so English words are likely to come out in Malayalam script | High: new runtime path, heavy dependencies whose support for Python 3.14 is unconfirmed, own long-audio handling, timings to be built |
| Gemini audio-only transcription | Unknown. No published Malayalam figure. Likely the strongest on mixed speech | Not applicable: a provider request | None locally | Provider terms. Audio leaves the machine | Segment times written by the model, no word timings. This project has measured provider timestamps going wrong on long sources (EVD-017) | Likely good | Medium: the router exists, but audio must be chunked, about 32 tokens per second makes two hours exceed the per-minute allowance, and timings need local alignment. Needs approval for every request |

Reading the table:

- Moving to a larger stock Whisper is unlikely to fix Malayalam. It would cost memory and time for no evidence of gain.
- The fine-tuned Whisper Medium is the cheapest serious candidate: a drop-in model directory, a permissive licence, published Malayalam results, and it keeps word timings.
- IndicConformer may be the most accurate on pure Malayalam and is the worst fit for mixed speech and for timings.
- Gemini may be the best on mixed speech and cannot supply the timings the editor needs on its own.

Sources: [BuzzASR Malayalam](https://huggingface.co/BuzzASR/malayalam), [thennal/whisper-medium-ml](https://huggingface.co/thennal/whisper-medium-ml), [vegam-whisper-medium-ml](https://huggingface.co/smcproject/vegam-whisper-medium-ml), [IndicConformer 600M](https://huggingface.co/ai4bharat/indic-conformer-600m-multilingual), [IndicConformerASR](https://github.com/AI4Bharat/IndicConformerASR), [Vistaar](https://github.com/AI4Bharat/vistaar), [faster-whisper issue 1030](https://github.com/SYSTRAN/faster-whisper/issues/1030), [Vividh benchmark](https://huggingface.co/blog/adalat-ai/vividh-benchmark).

## Proposed comparative benchmark

Not run. It needs the owner's approval for each download and for any Gemini request. This is CAP-012.

**Audio, identical for every candidate**

1. The 60 FLEURS Malayalam clips already on disk, 958 s, scored one clip at a time and as the joined file.
2. The Wikitongues recording, 244 s of unscripted Malayalam. It needs a reference written by a fluent reader. The owner can write it in under an hour.
3. Five to ten minutes of mixed Malayalam and English conversation, recorded or supplied by the owner with a written reference. Without it, code-switching stays unmeasured.
4. Controls already on disk: FLEURS English and five minutes of the AMI meeting, to see whether a Malayalam model damages English. Silence, noise and music, for invented words.

**Candidates, in order of cost**

| Step | Candidate | Download | Approval needed |
| --- | --- | --- | --- |
| 1 | `smcproject/vegam-whisper-medium-ml`, INT8 | About 0.8 GB | One model |
| 2 | Whisper Large V3 Turbo, INT8, as the stock control | About 0.8 to 1.6 GB | One model |
| 3 | IndicConformer 600M, in a separate environment | About 2.4 GB plus its dependencies | One model and new dependencies |
| 4 | Gemini audio-only on a five-minute subset | None | A stated number of provider requests |

Stop after step 1 if it passes. Steps 3 and 4 only run if steps 1 and 2 fail the rule below.

**Measures, from the existing scorer with the same normalisation:** word and character error, share of output in Malayalam script, missing and invented runs, words on silence, noise and music, real-time factor, peak memory, whether word timings exist, and sentence-edge error against the measured FLEURS edges.

**Proposed decision rule, for the owner to confirm**

- Character error at most 15% on FLEURS Malayalam, with at least 95% of output letters in Malayalam script.
- English words in mixed speech kept in Latin script, not transliterated.
- English control no more than 5 points worse than Whisper Small.
- Real-time factor at most 1.5 and peak memory at most 3 GB on this laptop.
- Word timings present, or a stated alignment plan.

If nothing passes, Malayalam captions rely on a supplied subtitle file or the owner's YouTube captions, and local recognition is offered for English only.

FLEURS is read speech, and fine-tuned models may have trained on its other splits. A pass on FLEURS alone is not enough. Items 2 and 3 decide.

Estimated effort: about half a day for steps 1 and 2 once the references exist. Recognition time is under an hour per candidate.

## Comparative benchmark, step 1 result

Run on December 5 after the owner approved step 1. One model was downloaded: `smcproject/vegam-whisper-medium-ml-int8`, revision `9f9d8e6b7e8e00302c5b579798f6348af335cbb8`, MIT. `model.bin` is 784,900,980 bytes, SHA-256 `d0dec145f7d27254249397f7f07755ced015458efb261ddcb857fd89f601e857`, equal to the hub's. It is in `storage/models`, outside Git. The repository has no tokenizer file, so the multilingual Whisper tokenizer was copied from the Small model's folder. No other model was downloaded and no provider request was made.

The same 60 FLEURS Malayalam clips, 898 s of sound, each recognised alone with the language forced to `ml`, four threads, CPU INT8, library defaults, no word timings. Script: `tests/malayalam_clip_study.py`.

| Measure | Whisper Small, stock | Fine-tune, whole clip | Fine-tune, windows of at most 9 s |
| --- | ---: | ---: | ---: |
| Word error | 99.3% | 51.2% | 38.1% |
| Character error | 99.4% | 36.7% | 13.6% |
| Character error per clip, median | 100% | 34.9% | 6.6% |
| Output in Malayalam script | 0.4% | 100% | 100% |
| Deleted words of 903 | nearly all | 269 | 28 |
| Inserted words | — | 18 | 100 |
| Real-time factor | 0.85 | 1.75 median per clip | 3.96 overall, 3.01 median per clip |
| Peak memory | 1,044 MiB | 914 MiB | 914 MiB |

The stock column is the joined-file run reported above. Per-clip stock runs gave 100% character error on all eight clips tried.

What this shows:

- **The fine-tune writes Malayalam.** Every output word is in Malayalam script, and with short windows the median clip has 6.6% character error.
- **Whole clips are cut short.** Malayalam costs about 21 Whisper tokens per second of speech. Whisper allows 224 tokens for a 30 s window, which is about 11 s of Malayalam. Stock Whisper continues from its last timestamp. This fine-tune emits no timestamps, so the rest of the window is lost: 47 of 60 clips hit the limit and 269 words were dropped.
- **Short windows fix the truncation.** Each clip was cut at its quietest point every 5 to 9 s and each piece recognised alone. Deletions fall from 269 to 28. Twenty pieces still hit the limit.
- **It is too slow here.** Every short piece still pays for a full 30 s encoder pass, and failed pieces are retried at higher temperatures. 3.96 times real time means about eight hours for a two-hour podcast on this laptop.
- **One whole-clip run took 9,960 s for a 13.8 s clip.** The cause was not established. The laptop may have been suspended. Without that clip the whole-clip mode ran at about 1.5 times real time.
- **Word timings are not established.** One trial with word timings on a 20 s clip took 204 s and returned nine words across a truncated segment.

Controls:

| Control | Fine-tune | Whisper Small |
| --- | --- | --- |
| English, first 10 FLEURS clips, 80 s, language `en`, single pass | 8.5% word error, 3.8% character error, 1.15 real-time factor | 9.1% and 3.1%, 0.39 |
| Music without speech, first 60 s, language `ml` | 35 invented words, one phrase repeated | 18 one-word segments in 116 s |

English is not damaged by the fine-tuning on this small sample. Invented words over music are worse.

Against the proposed rule:

| Rule | Result |
| --- | --- |
| Character error at most 15%, at least 95% Malayalam script | Met with short windows: 13.6% and 100%. Not met as a drop-in: 36.7% |
| English control no more than 5 points worse | Met on 10 clips |
| Peak memory at most 3 GB | Met: 0.9 GB |
| Real-time factor at most 1.5 | **Not met: 3.96** |
| Word timings, or an alignment plan | **Not met** |
| English kept in Latin script in mixed speech | Not measured: no fixture |

**Verdict: promising on accuracy, not adoptable yet.** Three cautions apply to the accuracy figure. The model card lists FLEURS among its training data, so these clips may not be unseen. The clips are read speech. And 38% word error is still high for captions: Malayalam words are long, so one wrong letter costs a whole word.

Next steps, none needing a download:

1. Speed, in the adapter: recognise the short pieces in batches, use a single greedy pass without retries, and try more threads. The target is the 1.5 limit.
2. An unseen check: the FLEURS test split, which fine-tuning events hold out, and the owner's reference for the unscripted recording.
3. Timings: align the recognised text to the sound per short piece, and measure against the sentence edges already on disk.
4. Mixed Malayalam and English speech, once the owner supplies a recording with a reference.

Steps 2 to 4 of the original plan (Large V3 Turbo, IndicConformer, Gemini) stay unapproved. They are worth running only if step 1 above cannot reach the speed limit.

## Optimisation sprint result

December 6, 2026. The follow-up to step 1, in a 90-minute box of which 60 were used. Existing models only: no download and no provider request. Script: `tests/malayalam_speed_study.py`. Results: `storage/validation/transcription/results/vegam-speed-study.json`, outside Git.

Every setting reads a clip in windows of at most 9 s cut at quiet points, as in step 1, on the same FLEURS Malayalam clips.

**Processor.** Two threads are fastest on this laptop, which has two fast cores and eight slow ones. One 30 s encoder pass costs about 5 s whatever the thread count, and every 5 to 9 s window pays for one, because Whisper pads each window to 30 s.

| Threads | Encoder pass for one window | Greedy, 3 clips, times real time |
| ---: | ---: | ---: |
| 2 | 4.78 s | 1.50 |
| 4 | 6.26 s | 1.76 |
| 6 | 6.17 s | 1.71 |
| 8 | 5.56 s | 1.66 |
| 12 | 5.52 s | 1.72 |

**Decoding, 8 clips, 125 s, two threads.** Step 1's setting (beam of five, retries at higher temperatures) ran at 3.96 on all 60 clips.

| Setting | Times real time | Slowest clip | Word error | Character error | Words lost | Retries | Peak memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Greedy, one pass | 1.60 | 1.85 | 36.2% | 12.4% | 1 | 0 | 916 MiB |
| Greedy, one retry allowed | 1.77 | 2.70 | 36.2% | 12.4% | 1 | 1 | 917 MiB |
| Greedy, no timestamp tokens | 1.78 | 2.64 | 30.7% | 5.3% | 2 | 0 | 916 MiB |
| Batches of 4, greedy, no timestamp tokens | 1.80 | 2.95 | 29.1% | 5.0% | 1 | 0 | 943 MiB |
| **Batches of 8, greedy, no timestamp tokens** | **1.49** | 1.84 | 29.1% | 5.0% | 1 | 0 | 945 MiB |
| Greedy with word times | 2.49 | 3.28 | 36.2% | 12.4% | 1 | 0 | 940 MiB |
| Batches of 8 with word times | 1.67 | 2.02 | 29.1% | 5.0% | 1 | 0 | 942 MiB |

- **Greedy decoding** more than halves the time and costs no accuracy on these clips.
- **A bounded retry** was used once in 8 clips, changed no word and cost time. It is not worth having.
- **Telling the model not to write timestamp tokens** is the accuracy gain: character error falls from 12.4% to 5.3%. This fine-tune was not trained to write them.
- **Batching** helps only at 8. The timings of the unbatched rows vary by clip with the processor's temperature, so differences under about 0.2 are not reliable.

**The best setting on all 60 clips** (898 s): batches of 8, greedy, no timestamp tokens, two threads.

| Measure | Step 1, short windows | Best setting |
| --- | ---: | ---: |
| Times real time, overall | 3.96 | **1.39** |
| Times real time, median clip | 3.01 | 1.38. 23 of 60 clips are over 1.5, the slowest 2.07 |
| Word error | 38.1% | 31.8% |
| Character error | 13.6% | 8.4% |
| Character error, median clip | 6.6% | 6.3% |
| Output in Malayalam script | 100% | 100% |
| Words lost of 903 | 28 | 27 |
| Words added | 100 | 48 |
| Retries | — | 0 |
| Peak memory | 914 MiB | 975 MiB |

English control, the same 10 FLEURS clips as step 1, same setting: 8.5% word error and 4.0% character error at 1.07 times real time, against 9.1% for Whisper Small.

**Word times.** The model's own alignment was tried on the 8 clips.

| Setting | Words timed | In order | Inside the clip | Zero length | Longer than 2 s | In silence | Times real time |
| --- | ---: | --- | --- | ---: | ---: | ---: | ---: |
| Greedy with word times | 143 of 142 words | yes | yes | 9 | 4 | 10 | 2.49 |
| Batches of 8 with word times | 133 of 133 | yes | **no** | 0 | 5 | 0 | 1.67 |

Word times are feasible and not good enough. The batched setting, the only one near the speed limit, puts some words outside the clip and still runs at 1.67. The unbatched one puts 10 of 143 words in silence and gives 9 no length. There is no Malayalam reference with word times, so their accuracy cannot be measured at all (EVL-011). What the best setting does give is a measured start and end for every window of 5 to 9 s, cut at a quiet point.

Against the rule:

| Rule | Best setting | Met |
| --- | --- | --- |
| Character error at most 15%, at least 95% Malayalam script | 8.4%, 100% | Yes, on data the model may have seen |
| English control no more than 5 points worse | 0.6 points better on 10 clips | Yes |
| Real-time factor at most 1.5 | 1.39 overall | Yes, with 23 of 60 clips above it |
| Peak memory at most 3 GB | 0.98 GB | Yes |
| Word timings, or an alignment plan | Window edges only. Word times cost 1.67 and are faulty | **No** |
| English kept in Latin script in mixed speech | No fixture | Not measured |

**Verdict: not adopted.** One setting now meets the accuracy, script, speed, memory and English rules together, which step 1 did not. It does not give usable word times, mixed speech is unmeasured, and no backend is registered. The model stays an opt-in experiment through `--whisper-model`.

**Limits of this evidence, stated plainly.**

- **The data is not independent.** The model card lists FLEURS among the training data, so every Malayalam figure here may be on speech the model has seen. No unseen Malayalam recording with a reference exists in the project. The 8.4% is an upper bound on how good the model can look, not an estimate for a podcast.
- **Read speech only.** One speaker per clip, reading a sentence. No conversation, no overlap, no code switching, no background music.
- **Short clips.** 6 to 48 s each. A long recording adds the chunk joins of `engine/transcript.py`, which were not exercised with this model.
- **Speed is close to the limit** and depends on the machine staying cool: the same setting measured 1.49 on 8 clips and 1.39 on 60. Short unit-test runs shared the processor during the 60-clip run, so 1.39 is not flattered.
- **31.8% word error is still high for captions.** A wrong letter costs a whole long Malayalam word.
- A two-hour podcast would take about 2 h 47 min at 1.39.

What would settle it, in order: an unseen Malayalam recording with a reference from the owner (conversation, with English mixed in); word times checked against a small hand-timed sample; then registration as a named backend that reads short windows in batches. Large V3 Turbo, IndicConformer and a provider route stay unapproved.

## Keeping the backend interchangeable

`engine/transcript.py` holds a registry, `BACKENDS`, of named recognisers. A recogniser is a function from an audio chunk, a language and a cancellation check to segments with times relative to the chunk, optionally with words. A second function names the model for cache keys and the transcript's origin. Chunking, absolute time mapping, joining, duplicate removal, caching, cancellation and recovery sit outside the recogniser and are the same for all of them.

- Another Whisper-family model needs no code: pass its directory with `--whisper-model`.
- Another engine is one adapter function and one registry entry, chosen with `--backend`.
- The model identity is part of the stage key, so transcripts from different models never mix in the cache.
- `tests/test_transcript.py` checks that the backend is chosen by name.

## Limitations

- Malayalam is unusable and Hindi is poor with the installed model. A Malayalam fine-tune reaches 8.4% character error at 1.39 times real time on read speech it may have seen, without usable word times, and is not adopted (CAP-012).
- Code-switching, two-person podcasts and conversational Malayalam are unmeasured.
- Word timings are verified on one English meeting only.
- Short invented words appeared over music and, once, over digital silence. A voice filter for long gaps removes them on the fixtures (CAP-013).
- Recogniser segments cut sentences mid-way on continuous speech and carry no speaker.
- A two-hour source takes about 43 minutes at four threads and holds about 0.9 GB. The project default of two threads is slower.
- The transcript stage is reachable from the command line only. Studio and analysis do not use it (LFA-009), and the 60-minute limits are unchanged.
- The court reference is tidied by the reporters and the meeting reference has no single word order, so both error figures include reference effects.

## Task status

| Task | Status | Against its acceptance criterion |
| --- | --- | --- |
| LFA-010 | Completed | Library and one approved multilingual model installed outside Git. A real recording over an hour transcribed through `engine transcript`, with time, peak memory and measured word timings recorded |
| LFA-001 | Completed | A source over two hours yields one timed transcript, built in pieces that survived a cancellation and a kill, with origin and coverage recorded and accuracy reported against the references. Shown for English. Malayalam recognition is CAP-012 and Studio use is LFA-009 |
| CAP-004 | In progress | English has a word list with timings and measured results. Malayalam and Hindi have sentence text only. Mixed speech has nothing |
| EVL-011 | In progress | Fixtures with rights and references exist for some classes. Sources P1 to P6 are not named, and six classes are missing |
| CAP-012 | In progress, new | Step 1 run: a Malayalam fine-tune reaches 13.6% character error with short windows and fails the speed and timing rules |
| CAP-013 | Completed December 6 | No words on the music, silence and noise fixtures. English word error within one point on three fixtures |
| CAP-005 | Pending | Unchanged. It now has a measured reason: Malayalam recognition fails |
