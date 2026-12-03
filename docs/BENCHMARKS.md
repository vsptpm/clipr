# Benchmark record

## Phase 3 · Studio export

The approved bridge scene in Blender Foundation's CC BY *Tears of Steel* used cached YouTube-native candidates and the publisher's 720p archive version. Clipr measured 734.17 seconds against the 734-second project. The cut ran from 30.8 to 45.0 seconds. The Studio worker rendered a manually positioned two-person split with the Dynamic emphasis template and reused six published caption cues. No new Gemini requests or local transcription ran. [Blender source release](https://mango.blender.org/production/tears-of-steel-download-watch/) · [YouTube version](https://www.youtube.com/watch?v=OHOpb2fS-cM) · [Subtitle archive](https://mirror.freedif.org/blender/demo/movies/ToS/subtitles/)

| Measurement | Windows result |
| --- | ---: |
| Export | 1080 × 1920 H.264/AAC MP4 |
| Video and audio duration | 14.2 s each |
| Container start offset | 0.0 s |
| Integrated audio loudness | −16.1 LUFS |
| Audio true peak | −1.5 dBFS |
| FFmpeg wall time | 11.12 s |
| Sampled process-tree CPU time | 35.94 CPU-s |
| Sampled peak RAM | 385,343,488 bytes |
| Output size | 7,450,992 bytes |

A decoded frame confirmed that the re-used English cue overlays the split screen within the lower safe area. A separate mixed-script synthetic video rendered Malayalam, Hindi and English glyphs through complex libass shaping with the local Windows font. These checks cover shaping, caption projection and container timing. Independent caption and editorial accuracy, word-alignment quality, visual lip-sync assessment and platform-specific safe-area overlays remain unmeasured.

Headless Chrome played the native preview, loaded the six rendered cues into the editor, and saved an English spelling correction. The worker re-rendered the edited revision from local media. The frontend proxy served the corrected MP4 with HTTP 206 for a byte-range request.

For the same 15-second Wikitongues single-speaker interval, 4 fps tracking took 1.27 s and 2 fps tracking took 0.58 s. Both selected the tracked layout. Sampled peak RAM was approximately 398 MB in both full processing runs. Maximum normalised crop velocity was 0.050 and 0.023 source widths per second respectively. The timings are single runs and do not establish equivalent crop quality. A one-frame Intel QSV H.264 smoke command returned exit code zero on this machine. Studio still uses libx264 for the CPU baseline. macOS, Ubuntu and Oracle measurements remain pending.

## Phase 2 · selective verification and rendering

The [rights-labelled fixture manifest](../examples/phase2-benchmark.json) adds an educational talk, a 31-minute tutorial, a 41-minute Kerala podcast, a 59-minute interview, a Malayalam talking-head video and a French/English sample. URLs link to public YouTube uploads and the manifest identifies each reuse record. Treat the exact YouTube duration as a separate check when the Commons copy is rounded. Run `python -m engine.youtube_benchmark examples/phase2-benchmark.json --output storage/phase2-live --resume --pause 6 --confirm-analysis` to keep completed rows and retry incomplete ones.

| Fixture and mode | Requests | Known input | Known total | Outcome |
| --- | ---: | ---: | ---: | --- |
| EduWiki, three-minute segment | 1 | 7,607 | 8,301 | Two numerically valid cuts |
| EduWiki, full low resolution | 1 | 31,725 | 32,339 | Two numerically valid cuts |
| Tears of Steel, automatic hybrid | 1 | 1,864 | 2,512 | Three cuts and no visual questions flagged |
| Tears of Steel, hybrid with one forced check | 1 fresh + 1 cached stage | 1,117 fresh | 1,322 fresh | One 18.2-second visual window reviewed, two transcript cuts retained |
| Tears of Steel, forced two-window batch trial | 3 | 1,850 | 2,529 | Transcript cuts preserved through two visual HTTP 503s with unreported tokens |
| Become a Wikipedian, three-minute segment | 2 | — | — | Both attempts returned HTTP 503 |
| Become a Wikipedian, full 31-minute low resolution | 1 | 78,852 | 79,263 | Two numerically valid cuts and one rejected candidate |
| Wikipedia Weekly, 59-minute low resolution | 1 | — | — | HTTP 503, subsequent attempt constrained by the minute budget |
| Wikitongues Malayalam, three-minute segment | 1 | — | — | HTTP 503 |
| Wikitongues Malayalam, full low resolution | 1 | 10,255 | 10,746 | Two numerically valid cuts. The response used English editorial copy despite the Malayalam locale request. |
| Wikitongues Louisiana French/English, three-minute segment | 1 | 7,607 | 8,209 | Two numerically valid cuts and one rejected candidate |

On EduWiki the bounded request used 76% fewer input tokens than full low resolution. This comparison covers different amounts of the source and has no matched human quality scores. The forced hybrid trial reserved 2,936 source seconds across its two visual requests and requested 160 seconds of offsets in total. Clipr retains failed-call reservations and records missing meter fields. The benchmark runner and review command can record independent assessments. No human-rated scores or mean cut errors have been entered. See [review rubric](EDITORIAL_QUALITY.md).

The successful single-window hybrid composed the cached 1,864-input-token transcript stage and a fresh 1,117-input-token visual stage. Those two stages used 2,981 input tokens and 3,834 total tokens combined when each was originally computed. The fully cached replay used zero provider requests. The visual stage supplied editorial evidence for review and does not establish independent timing accuracy.

On Windows, the 38-second EduWiki test extract used YuNet and fell back to fit-with-blur because a single face was visible too inconsistently. Tracking took 2.09 s and FFmpeg encoding took 8.94 s. Sampled process-tree RSS peaked at 367,058,944 bytes and sampled CPU was 39.58 CPU-seconds over 11.34 wall seconds. The MP4 was 1,358,324 bytes. Container A/V streams both started at 0 and lasted 38.0 s. No subtitles or local ASR were used in that sample. [EduWiki source and licence](https://commons.wikimedia.org/wiki/File:EduWiki_2023_Wikipedia_as_a_learning_tool.webm)

The two-second synthetic captioned test encoded both blurred fit and interpolated crop keyframes. The interpolated test reused both cues, reported 0.21 normalised crop widths per second at maximum, and exported matching 2.0 s audio and video stream durations. This verifies the crop filter and rendering path. Caption accuracy, speaker framing quality, perceived sync and macOS/Ubuntu resource measurements require separate review.

A 15-second local Wikitongues Malayalam fixture used live YuNet tracking. Maximum crop velocity was 0.050 normalised source widths per second. Tracking took 1.38 s, rendering took 15.71 s, sampled peak process-tree RSS was 398,680,064 bytes, and CPU usage was 48.81 CPU-seconds over 17.46 wall seconds. Output was 10,626,287 bytes with a 33 ms container A/V start offset and 33 ms stream-duration difference. This was a local tracking fixture. Clipr rejected the original export attempt when the Commons copy's duration differed from the YouTube duration recorded in the test timeline. [Wikitongues source and licence](https://commons.wikimedia.org/wiki/File:WIKITONGUES-_Netha_speaking_Malayalam.webm)

The 59-minute segment comparison was deferred by Clipr's configured daily duration reservation cap. The 41-minute podcast has a deferred attempt during provider cooldown and needs a later run. Reservations include unsuccessful native requests. Consumed provider-side duration is still unknown.

## Native YouTube comparison · December 3, 2026

The fixture was Blender Foundation's CC BY *Tears of Steel* 4K release, approximately 12 minutes 14 seconds. Each row used one Gemini request. Clipr reserved 734 seconds on each native video request. The SDK did not report actual duration-quota consumption. [Publisher's release](https://www.youtube.com/watch?v=OHOpb2fS-cM)

| Mode | Model | Input | Output | Thinking | Tool use | Total | Seconds | Result |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Static | 3.1 Flash Lite | 62,499 | 688 | 0 | 0 | 63,187 | 21.91 | Original clip validation failed |
| Low resolution, 0.25 fps | 3.1 Flash Lite | 29,499 | 490 | 0 | 0 | 29,989 | 89.72 | Original clip validation failed |
| Low resolution, 0.25 fps | 3.1 Flash Lite | 29,527 | 592 | 0 | 0 | 30,119 | 17.48 | Three candidates passed numeric bounds checks on retry |
| Agentic | 4 Hydrogen | — | — | — | — | — | 1.43 | HTTP 503 |
| Agentic | 3.8 Flash | — | — | — | — | — | 20.11 | HTTP 503 |
| Bounded segment, 120–300 s | 3.1 Flash Lite | — | — | — | — | — | 17.37 | Initial HTTP 503 |
| Bounded segment, 120–300 s | 3.1 Flash Lite | 7,338 | 393 | 0 | 0 | 7,731 | 9.03 | One accepted clip, one rejected candidate |
| Transcript only | 3.1 Flash Lite | — | — | — | — | — | 6.61 | Initial HTTP 503 |
| Transcript only | 3.1 Flash Lite | 1,814 | 599 | 0 | 0 | 2,413 | 44.18 | Three candidates passed numeric bounds checks on retry |

Low resolution used about 53% fewer input tokens on this fixture. The published English subtitles used about 97% fewer input tokens than the initial static request and reserved zero YouTube video seconds. Both original full-video responses failed local validation. The successful bounded and transcript runs used revised validation and a shorter minimum clip duration. Repeating the bounded request used zero Gemini requests and generated a review sheet. Editorial usefulness, exact timestamp error and transcript accuracy await independent review. Agentic token savings remain unmeasured. [Published subtitle archive](https://mirror.freedif.org/blender/demo/movies/ToS/subtitles/)

The caption-first smoke run projected two SRT cues onto one two-second clip. One of one eligible clips reused captions, zero seconds went to ASR and zero Gemini tokens were consumed. The synthetic four-word text reference matched the exported text (WER 0). Word timing error was unavailable because this run used cue-level captions. Elapsed time was 2.112 s, sampled tree CPU was 2.219 s, and sampled peak tree RSS was 314,068,992 bytes. The fixture contains a tone and tests data handling. Speech recognition quality and real word alignment require annotated speech. Reproduce using the [caption pipeline example](CAPTION_PIPELINE.md).

On 2026-12-03 the Windows Intel x64 host reported 12 logical processors. Python 3.14.3 and FFmpeg/FFprobe 8.1.2 ran the test suite. Three timeline tests and one CLI integration smoke test passed in 2.952 seconds. The smoke export measured 1.655 seconds and 24,292 bytes for a 1.5-second clip from a three-second 320 × 180 black frame and tone source. These numbers describe that fixture only.

The test probes H.264 and AAC streams at 1080 × 1920, checks both durations within 50 ms, decodes the captioned frame and compares the source hash before and after rendering. Reproduce with `python -m unittest discover -s tests -v`.

For speech evaluation, record permitted footage, language mix, expected word timings and editor-selected moments. Compare WER, cue offset, speaker framing, visible cuts, perceived A/V sync, peak RSS, render speed and editorial usefulness. No ASR, face tracking or long-form performance measurements are available yet.
