# Caption-first processing

Run from the project root using the local demo source or your own authorised MP4/MOV. The project command accepts either an existing timeline or permission to run Gemini selection.

```sh
python -m engine process --input storage/demo/source.mp4 --timeline examples/selected-clips.json --subtitles en examples/caption-first.srt --language en --reference examples/caption-reference.json --confirm-rights
```

## Source selection and quality

Supply repeated `--subtitles LANG FILE` for creator files and `--auto-subtitles LANG FILE` for machine captions. UTF-8 SRT and WebVTT are supported. Declare each file's actual language. For YouTube, supply the matching local original, `--youtube-id ID` and a current OAuth access token in `CLIPR_YOUTUBE_TOKEN`. Use an account permitted to edit that video with the youtube.force-ssl scope. The provider lists serving tracks and requests VTT through the official API. Missing tokens, denied access and unavailable downloads produce report warnings. [Authorised listing](https://developers.google.com/youtube/v3/docs/captions/list) · [Download permissions](https://developers.google.com/youtube/v3/docs/captions/download)

The pipeline selects at source level for analysis and again within each selected clip for export. It considers declared language, script compatibility for English/Hindi/Malayalam, valid nonempty text, overlap-free cue duration and coverage. It discards bracketed sound descriptions, replacement characters and cues longer than 45 seconds when selecting speech. Creator tracks take priority among qualifying tracks. The default minimum coverage is 60% of the interval. Adjust `--min-coverage` for material with long pauses. This heuristic can miss incorrect translations or penalise silence. Human reference data is needed to assess accuracy.

The private SQLite cache defaults to storage/transcripts/cache.sqlite3. File transcripts use subtitle-content hashes. YouTube entries include token fingerprint, track ID and last-update time. Each run lists accessible tracks before consulting download cache. Local inference keys include source and model path, size and modification time, clip range, and alignment text where applicable. Replacing model files inside an existing model directory may require a fresh `--cache` path. Keep this cache private because it contains transcripts.

## Inference and editing

- Use [YouTube analysis](YOUTUBE_ANALYSIS.md) to create recommendations from qualifying captions or a public YouTube URL. Supply the reviewed timeline to `process` for captions and rendering.
- For insufficient clip captions, enable local CPU transcription with `--whisper-model PATH` and faster-whisper. Supply an existing CTranslate2 multilingual model directory. Only selected intervals are decoded to mono 16 kHz audio. Without a suitable track or enabled fallback, review the warning and remaining partial cues. [Local ASR](https://github.com/SYSTRAN/faster-whisper)
- For highlighted captions, install stable-ts and supply `--align-model PATH` pointing to an existing multilingual Whisper .pt checkpoint. The aligner matches known cue text to the cue audio. Complete ordered matches produce audio-aligned word intervals. A failed match keeps sentence-level display. Alignment output is a model measurement with unverified accuracy. [Local forced alignment](https://github.com/jianfch/stable-ts#alignment)
- Edit captions in the generated timeline.json. Cue start/end are clip-relative seconds. SourceStart and sourceEnd (stored as `sourceStart` and `sourceEnd`) record the original track interval, including any parts cut by a trim. An explicit caption list, including an empty one, takes precedence when reprocessing. Remove a clip's captions field to repopulate it. After a timing or text edit remove stale words, or run alignment again. The render command also accepts the edited timeline directly.

## Caption screens

Added December 6, 2026 (CAP-003). `engine/caption_screens.py` cuts a generated cue that would not fit two lines into screens that do. It runs at export, after word alignment, on cues Clipr generated. **Captions a user wrote or corrected are left exactly as saved**, and so are overlay and condensed cues. `CLIPR_CAPTION_SCREENS=0` turns it off.

- **Two lines.** The width of a line is estimated from the template's font size and the 795 px between the caption margins: about 23 characters at 66 px and 19 at 80 px. Combining marks take no room and Indic letters count wider.
- **Where it cuts**, best first: after a sentence end, after a comma or other clause mark, at a pause of 0.3 s or more, before a conjunction such as *because* or *which*, and last in the middle of a phrase. It avoids ending a screen on a word like *the*, *of* or *to*, a sentence ending in the middle of a screen, and a lone word.
- **Every word is kept**, in order. Nothing is rewritten.
- **Times.** With aligned word times a screen starts at its first word and ends when the next begins, held no more than 0.6 s into a pause. Without them the cue's time is shared out by length. Word pieces such as `237` and `19,` are grouped back into the written word, and each screen keeps its own word times, so word highlighting still works.
- **Brief screens.** A screen shorter than 0.7 s is held to 0.7 s when nothing else is due, never past the start of the next screen. Word times do not move.
- **Preview and export agree.** The screens are written into the rendered timeline, which is what Studio shows and edits after an export.
- **Recognised word times.** Captions recognised locally keep the recogniser's own word times, marked `recognised`. They are used when no aligner is configured; aligned times, marked `audio-aligned`, replace them when one is. A real 38 s English clip exported this way gave 11 screens of at most two lines with a measured time on each of 66 words.
- **No invented captions over music.** The recogniser skips gaps of five seconds or more with no voice (CAP-013, [measured](MULTILINGUAL_TRANSCRIPTION.md#no-speech)).

Measured on existing recogniser output at the 66 px template size, with no model run (`storage/validation/transcription/results/caption-screens.json`, outside Git):

| Transcript | Cues before | Over two lines before | Screens after | Over two lines after | Words kept | New cuts | After a sentence end or clause mark | After a dangling word |
| --- | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: |
| Court argument, English, 2 h 9 min | 2,474 | 1,439 | 4,219 | 0 | all 22,024 | 1,745 | 373 | 21 |
| Meeting, English, four people | 288 | 113 | 430 | 0 | all | 142 | 35 | 1 |
| Narration, English | 10 | 9 | 25 | 0 | all | 15 | 6 | 0 |
| Read Malayalam (stock model output, mostly not Malayalam) | 236 | 39 | 291 | 0 | all | 55 | 13 | 0 |
| Read Hindi | 82 | 70 | 191 | 0 | all | 109 | 17 | 0 |

**Measured again with rejoining and holding** (`python tests/caption_screen_study.py`, no model run). The table above is cutting alone. With sentences rejoined across cues first, and a screen shorter than 0.7 s held until 0.7 s or the next screen, whichever comes first:

| Transcript | Screens | Over two lines | End on a dangling word | Shorter than 0.7 s | Faster than 20 characters per second | Words kept | Overlapping screens |
| --- | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| Court argument, as recognised | 2,474 | 1,439 | 257 | 109 | 1,059 | | 0 |
| Court argument, cut only | 4,219 | 0 | 278 | 247 | 1,767 | all 22,024 | 0 |
| Court argument, rejoined, cut and held | 3,885 | 0 | 78 | 124 | 1,550 | all 22,024 | 0 |
| Meeting, as recognised | 288 | 113 | 2 | 50 | 103 | | 0 |
| Meeting, cut only | 430 | 0 | 3 | 60 | 166 | all | 0 |
| Meeting, rejoined, cut and held | 422 | 0 | 1 | 35 | 146 | all | 0 |

- Rejoining removes most screens that ended on a word like *the* or *of*: the recogniser had ended its own cues there 257 times, and cutting alone could not move those edges.
- Holding helps only where the next screen does not follow at once. 124 screens on the court recording stay under 0.7 s because the speaker is already on the next words.
- Two faults found by this measurement and fixed: where the recogniser stacked the last words of a cue on one instant, two screens got the same time (one case in the meeting), so such word times are no longer used for cutting; and a cue of 0.02 s holding ten words (one case, in stock-model output on Malayalam) is now left uncut, since it has no time to share.

What this shows and does not:

- No screen is over two lines by the width estimate, and no word is lost.
- Most new cuts are not at punctuation: unscripted speech has long stretches without any, so the cut falls at a pause, before a conjunction or, failing those, mid-phrase. Only 21 of 1,745 cuts on the court recording follow a dangling word.
- **Reading speed is unchanged, because it is the speaker's.** 42% of screens on the court recording are faster than 20 characters per second, as 43% of cues were before.
- The width is an estimate. Proportional fonts and Malayalam conjuncts vary, so the renderer can still wrap a line the estimate thought would fit. One Malayalam sentence was rendered through the real renderer and checked by eye: conjuncts are shaped correctly and each screen is two lines, where the uncut cue was seven (`storage/validation/captions/`). That is one sentence in one font.
- A sentence that the recogniser split across two cues is rejoined before cutting when both cues have word times and less than 0.5 s lies between them. Cues from a subtitle file have no word times and are still cut one by one, so a screen can end mid-sentence at a cue edge there.
- Cue offset and word error against annotated references are the other half of CAP-003 and are not addressed here.

The two-line screen and clause-first cutting follow AutoClip's subtitle layout (MIT, [evaluation](AUTOCLIP_EVALUATION.md)). No AutoClip code is used.

## Benchmarking

Each process run writes report.json. Caption reuse rate counts fully qualifying reused tracks over clips needing caption discovery. Explicit manual caption lists are excluded. Local transcription reports both audio seconds processed and elapsed inference-path time. Gemini counts come from SDK response metadata, with zero usage for local selection or cache hits. Missing provider usage fields are null.

Pass `--reference PATH` with one ordered word list per selected clip. Each reference word has text and clip-relative start/end seconds. The report includes case-folded whitespace-token word error rate, matched aligned-word count and mean absolute start/end timing error among matched words. It leaves timing error null when there are no timed matches. Compare the match count alongside the error. Reference text and timings should be transcribed independently by a reviewer for quality evaluation.

Python CPU seconds and process peak RSS are reported. Installing psutil also enables sampled process-tree CPU time and peak summed RSS, including FFmpeg. Short-lived processes between samples can be missed and shared pages can be counted more than once. Project elapsed time covers probing through encoding and quality evaluation. Compare cold and warm runs on identical media and use paired speech fixtures before drawing conclusions about recognition quality.
