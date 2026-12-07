# Speaker framing evaluation: proposal

December 6, 2026 · RFM-002 · Source verified, independent annotation pending

The opt-in prototype passed the invalid-region control. The acquisition workstream completed the Commons video in shared storage. Its 1,406,466,954 bytes matched Commons SHA-1 `a81ce33724d7374344d7af50b80330746b1df275`. The local SHA-256 is `9c31d8dd000aadc1844844c24b8a79299955eaf4465ef374c4fff35999056246`. FFprobe reported 1920 × 1080 VP8 video, Vorbis audio and a 4,896.998 s duration. One-second A/V decodes succeeded around 1, 2,448 and 4,895 s. The read-only integrity record is `storage/validation/malayalam-hybrid/speaker-source-integrity.json`. The other worktree supplied ten excerpt contact sheets and `storage/validation/video/scout/manifest-unfilled.json`. Its source hash matches. The manifest has no annotator, turns or face boxes. The acquisition and dry-run work was left with that session. Independent speaker scores remain pending. [Prototype results](OPEN_SOURCE_PROTOTYPES.md) · [Authorised Commons source](https://commons.wikimedia.org/wiki/File:Kareem_Abdul-Jabbar_with_Tyler_Cowen_at_the_Mercatus_Center,_February_2016.webm)

## What is to be shown

The release gate ([MVP_RELEASE_PLAN.md](MVP_RELEASE_PLAN.md)): the active speaker's face is fully in frame in at least 95% of sampled speaking frames, and framing follows a handoff within 1.0 s. RFM-002's own criterion: benchmarked on annotated speaker handoffs against the fixed crop, with face-loss and camera-change behaviour reported.

Default `engine/reframe.py` tracks one face, or holds a stable two-face split, from YuNet picture detections. The experimental CPU speaker selector is available through `CLIPR_ACTIVE_SPEAKER=1`.

## Sources

| Picture | What it tests | Source | State |
| --- | --- | --- | --- |
| Three-camera stage interview | Camera cuts, a face lost at a cut, two small faces in a wide shot | Kareem Abdul-Jabbar with Tyler Cowen, CC BY 3.0. [Preflight](PODCAST_VALIDATION_SOURCES.md#preflight-of-candidate-1-december-6) | Acquired, checksum and sampled decodes passed. Annotation pending |
| Static two-shot, both people in frame throughout | Choosing the speaker when nothing else changes. The main podcast case | None found | Still wanted |
| Split screen or video call | Choosing a tile | None found | Still wanted |

The NASA episode is audio and cannot be used here.

## Annotation

Made by a person, independent of any detector, on excerpts and not on the whole recording.

1. **Excerpts:** twelve of 60 to 90 s, chosen from the transcript before any framing is run: four with a handoff in a wide shot, four that cross a camera cut, four with one long speaker.
2. **Speaker turns:** start and end of each turn to 0.1 s by listening. The Mercatus transcript gives the order of speakers, not the times.
3. **Shots:** each camera cut, and the shot kind (wide, close on A, close on B, other). The existing shot index can propose cuts for the person to confirm.
4. **Faces:** on one frame a second, a box for each visible speaker, labelled A or B. About 1,000 frames in all.

Annotations stay outside Git with the media, as the transcription references do. No production code reads them.

### Acquisition handoff

Keep a canonical, read-only copy of the acquired video. Share its local path, SHA-256, rights and attribution record, media duration, stream timebase, and the source offset of any proxy or excerpt. Publish a separate human annotation manifest with `sourceSha256`, `sourceLicense`, `annotator` and `excerpts`. Each excerpt records `excerptStart`, `excerptEnd`, timed `turns`, `shotCuts`, and `faces`. Use absolute source seconds. A turn contains `start`, `end`, and `speaker` (`a`, `b`, `overlap`, `offscreen` or `unknown`). A face sample contains `seconds`, `speaker` and normalized `xywh`. Sample densely within one second of handoffs or cuts if timing is to be judged against the one-second gate. Mark speaker frames without a visible face explicitly. Fix the annotations before running either baseline and keep the unfilled and filled versions away from model outputs.

Run `python -m tests.speaker_framing_benchmark SOURCE.webm YUNET.onnx ANNOTATIONS.json`. It verifies the source hash and rights metadata, stages each excerpt in one owned temporary directory, and compares the fixed centre crop, existing auto crop and opt-in speaker crop. The report gives separate denominators for two-visible attribution, off-screen holds and face containment. It reports handoff delays from annotated samples, false switch samples, crop path movement and median framing time across three runs. The framing geometry and handoff accounting passed a synthetic regression.

The acquisition session's `storage/validation/video/scout/dry-run.json` recorded zero speaker votes across 1,791 windows and zero crop changes across 16 unlabelled runs. The two framing paths took 3.1–3.6 s and 8.1–11.2 s respectively for a 60 s excerpt. Accuracy, false-switch rate against reference, handoff delay and face containment still need independent labels. [Acquisition and dry-run record](PODCAST_VALIDATION_SOURCES.md#acquired-candidate-1-december-6)

## Methods compared, all local and with no new model

| | Method |
| --- | --- |
| Baseline 1 | The fixed centre crop |
| Baseline 2 | Today's reframing: single-face tracking, or the two-face split |
| Candidate | The face whose mouth region moves most in step with the loudness of the sound, among YuNet detections, with a hold time so the frame does not flicker |

A dedicated active-speaker model such as TalkNet is not part of this proposal. It would be a new model and needs a recorded decision first.

## Measures

| Measure | Target |
| --- | --- |
| Sampled speaking frames with the annotated speaker's face fully inside the 9:16 crop | at least 95% |
| Delay from an annotated handoff to the crop showing the new speaker | at most 1.0 s, median and worst reported |
| Crop changes with no handoff and no cut, per minute | reported |
| Behaviour at a camera cut: frames until the crop is right again | reported |
| Behaviour when the speaker is off screen: what the crop shows | reported, by kind |
| Wrong-speaker frames in the wide shot | reported apart from close shots |
| Processing time per minute of video | reported |

A reviewer then rates exported clips for distracting framing changes (the human half of the gate). That is separate and not part of the measured table.

## Cost

No provider request. No paid service. No new model. The download is 1.4 GB at 1080p, or the 480p version Commons serves, for annotation only.

## What it will not show

Framing on a static two-shot or a split screen, until such a source is found. Anything about three or more people. Anything about Malayalam.

## Order of work

1. Owner approves the download of the Commons file for local internal evaluation.
2. Choose the twelve excerpts from the transcript and annotate them.
3. Run the two baselines and report.
4. Run the opt-in mouth-motion candidate against the same annotations and report every scoring criterion, including abstentions and commands that fell back to ordinary framing.
