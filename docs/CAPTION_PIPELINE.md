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

## Benchmarking

Each process run writes report.json. Caption reuse rate counts fully qualifying reused tracks over clips needing caption discovery. Explicit manual caption lists are excluded. Local transcription reports both audio seconds processed and elapsed inference-path time. Gemini counts come from SDK response metadata, with zero usage for local selection or cache hits. Missing provider usage fields are null.

Pass `--reference PATH` with one ordered word list per selected clip. Each reference word has text and clip-relative start/end seconds. The report includes case-folded whitespace-token word error rate, matched aligned-word count and mean absolute start/end timing error among matched words. It leaves timing error null when there are no timed matches. Compare the match count alongside the error. Reference text and timings should be transcribed independently by a reviewer for quality evaluation.

Python CPU seconds and process peak RSS are reported. Installing psutil also enables sampled process-tree CPU time and peak summed RSS, including FFmpeg. Short-lived processes between samples can be missed and shared pages can be counted more than once. Project elapsed time covers probing through encoding and quality evaluation. Compare cold and warm runs on identical media and use paired speech fixtures before drawing conclusions about recognition quality.
