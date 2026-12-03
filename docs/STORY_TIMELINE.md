# Story timelines

Choose **Auto**, **Continuous highlight**, or **Story** in Studio. Auto asks the Editing Director to select the format supported by the source. Set pacing and a preferred duration to guide the edit. A story falls back to a continuous highlight when only the highlight validates. Use **Convert to story** to start manually from a highlight. Add or duplicate cuts, select a cut to trim or edit it, and use **Move earlier** or **Move later** to change the order. Undo and redo are available in the current edit session. Save, approve and export through the existing job queue. Manual edits and re-exports use the approved local source.

## Version 3 format

Version 1 and 2 highlights still use a single source interval and clip-relative annotations. Version 3 accepts the same highlight format and ordered stories. Each story has one source video, one output raster and frame rate, and one to eight cuts.

```json
{
  "version": 3,
  "youtubeId": "iZtwPJCZzws",
  "sourceDurationSeconds": 762,
  "clips": [
    {
      "title": "Two-cut technical example",
      "output": {"width": 1080, "height": 1920, "fps": 30},
      "segments": [
        {
          "id": "setup",
          "sourceVideoId": "iZtwPJCZzws",
          "startSeconds": 131,
          "endSeconds": 141,
          "playbackSpeed": 1,
          "framing": {"mode": "full-frame"},
          "captionsEnabled": true,
          "captionAppearance": {"template": "minimal"},
          "normaliseAudio": false,
          "transition": "cut",
          "purpose": "Setup",
          "rationale": "Establish the topic."
        },
        {
          "id": "follow-up",
          "sourceVideoId": "iZtwPJCZzws",
          "startSeconds": 157,
          "endSeconds": 169,
          "framing": {"mode": "center"},
          "captionsEnabled": false
        }
      ]
    }
  ]
}
```

Array order is the edit order. The segment ID identifies each occurrence of a source range. The timeline may include repeated or overlapping source ranges for intentional edits. AI proposals have stricter overlap checks and need editorial approval. Segment IDs and source times remain unchanged when a cut moves.

The engine uses rational source seconds and integer output frames. Each cut rounds to the nearest output frame, with half a frame rounding up. Its effective speed maps the full source interval onto that integer frame duration. The server recomputes the saved `mapping` report, which includes output frame and second bounds, order, duration, and effective speed. At a cut boundary, output-to-source lookup selects the following segment. Rendering and Studio preview use the same mapping. Studio's source preview uses the matching local file and displays edited captions at source time. The exported MP4 shows the final framing and caption style.

Captions and crop keyframes in segment definitions are absolute source times. Trimming projects only the intersecting annotations into the cut. Corrected text survives trim and reorder. A partial cue keeps its text and loses animated word timing. Fully contained cues animate only when there is matching audio-aligned evidence. Omitting `captions` lets the processing pipeline reuse authorised captions or transcribe that cut when a local model is configured. An empty list is an explicit edit, and `captionsEnabled: false` hides captions and bypasses caption lookup for that cut.

The `process` command resolves per-segment caption and tracking options before a single FFmpeg filtergraph concatenates framed pictures and sample-trimmed audio. The optional `audioFadeMs` setting applies a short fade at a discontinuous boundary for that segment. It defaults to zero and preserves the timeline duration. Director speed changes require visual evidence and a reason, and are discarded for cuts with speech evidence or overlapping permitted captions. Export verifies frame count and stream timing before publication. The A/V verification tolerance is one output frame. For sources without audio, export contains video only. Local source files stay immutable.

```powershell
python -m engine process --input storage/phase2-bench/eduwiki.mp4 --timeline story.json --language en --confirm-rights --output exports
```

## Verification and limits

Both Gemini schemas have successfully compiled a live story from saved scenic evidence. The compact plan was played, approved, exported and reordered through Studio. The [benchmark record](BENCHMARKS.md) also covers the deterministic two-cut test and separate speech-driven renders. Story recommendations still need independent assessment for source meaning and continuity and a broader provider comparison across food, gaming and education. Use [project status](PROJECT_STATUS.md) and the [work log](WORK_LOG.md) to resume.
