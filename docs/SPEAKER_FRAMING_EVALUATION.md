# Speaker framing evaluation: proposal

December 6, 2026. Task RFM-002. **A proposal. Nothing here is built, no video is downloaded and no model is chosen.**

## What is to be shown

The release gate ([MVP_RELEASE_PLAN.md](MVP_RELEASE_PLAN.md)): the active speaker's face is fully in frame in at least 95% of sampled speaking frames, and framing follows a handoff within 1.0 s. RFM-002's own criterion: benchmarked on annotated speaker handoffs against the fixed crop, with face-loss and camera-change behaviour reported.

Today `engine/reframe.py` tracks one face, or holds a stable two-face split, from YuNet picture detections. Nothing chooses who is speaking.

## Sources

| Picture | What it tests | Source | State |
| --- | --- | --- | --- |
| Three-camera stage interview | Camera cuts, a face lost at a cut, two small faces in a wide shot | Kareem Abdul-Jabbar with Tyler Cowen, CC BY 3.0. [Preflight](PODCAST_VALIDATION_SOURCES.md#preflight-of-candidate-1-december-6) | Rights and layout checked. Not downloaded: needs approval |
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

## Order of work, each step needing approval of the one before

1. Owner approves the download of the Commons file for local internal evaluation.
2. Choose the twelve excerpts from the transcript and annotate them.
3. Run the two baselines and report.
4. Build the mouth-motion candidate and report against the same annotations.
