# Intelligent caption placement

CAP-002 · December 5, 2026 · `engine/caption_placement.py` · version `caption-placement-v1`

Captions can now choose their own position. The choice comes from local measurements of the picture, with no provider request and no new model. It is opt-in per clip or story segment. A named position stays a manual choice and is never changed.

## What it measures, and what it does not

The module measures pixels. It does not recognise objects, diagrams, text, HUDs or scenery.

| Signal | How it is measured | What it stands in for |
| --- | --- | --- |
| Detail | Mean luma gradient under the caption box | Diagrams, slides, text, textured subjects |
| Movement | Frame difference, counted only where there is detail nearby | Activity, hands, gameplay |
| Faces | Rectangles from the YuNet detector, with head room above, when `CLIPR_FACE_MODEL` is configured | Faces and hair |
| Backdrop | Geometry of the layout: the blur or padding around a fitted picture | Area known to carry nothing |

Skin and hair are smooth, so detail and movement cannot see a face. Burnt-in text looks like any other detail. Both limits were measured and are reported below.

## How a position is chosen

1. The clip is decoded through the export's own layout filters (crop, blurred fit, full frame, split, baked-in bar removal) at 270 × 480, grey, two frames per output second. A tracked or automatic layout that has no keyframes yet is analysed as blurred fit and marked approximate.
2. The size of every cue is measured by rendering the caption track alone on a black canvas with libass, so wrapping and line count are exact for the template, font and size in use. If that fails the size is estimated on the large side.
3. Seven positions are scored for every cue: the three named ones (lower, middle, upper) and four finer ones that only automatic placement uses (lower edge, upper edge, raised, dropped). The score is the mean importance under the caption box over the cue's frames.
4. One position is picked for the whole clip or segment, weighted by cue duration. The lower safe area is kept unless another position is better by 0.03 or halves the obstruction.
5. A single cue leaves that position only when the picture under it scores 0.10 or more and another position is at most half as obstructive and at least 0.10 better. Neighbouring moved cues share a position.

Confidence-aware fallbacks:

| Situation | Result |
| --- | --- |
| Positions differ by less than 0.004 over the clip | Template position, confidence `low` |
| No face detector and the picture fills the canvas (centre crop, split, tracked) | Upper and middle positions are not used, because a face there could not be seen |
| No face detector and the picture is surrounded by backdrop that starts below the upper positions | All positions are used |
| Even the chosen position scores 0.10 or more | Chosen anyway and flagged `obstructed`: no clear area exists |
| Frames cannot be decoded, NumPy is missing, or the measurement times out | Template position for every cue, status `fallback`, with the reason |

The result is deterministic for a given source, cut, layout and caption list.

## Manual control and compatibility

- `captionAppearance.position` accepts `auto` beside `lower`, `middle` and `upper`. The editor lists it as **Automatic, avoid the picture** in the Position menu of the Captions tab. The story editor gained the same menu per segment.
- A named position is rendered exactly as before. Placement is not computed for it.
- A timeline without a position keeps the template's own position, so saved projects render as they did. No saved timeline is rewritten.
- Cue wording, timing, word timings and overlays are not touched. A placed cue differs from an unplaced one only by a margin and an alignment tag on its subtitle line.
- All four templates work with it. Undo, redo and timeline editing treat it as any other appearance change.

## Preview and export agree

Export calls `for_clip` while rendering and records the result as `captionPlacement` in the render report. The editor asks `POST /api/projects/{id}/caption-placement` for a draft timeline, which runs the same function on the same source, and shows each cue at the returned position. Nothing is saved by that request. The answer is cached per source file and draft.

## Measured results

Exports were rendered at 720 × 1280, decoded, and compared with the same export without captions. A cue counts as on a region when more than three of its burned pixels at analysis scale fall inside a hand-labelled rectangle. The labels were drawn from contact sheets and are used by the evaluation scripts only. The engine never reads them.

The education clip uses the nine caption cues saved in Studio. The other clips have no speech captions, so six evaluation sentences of one to three lines were used. Each cell gives cues on the region with the template position → with automatic placement.

### Education, diagram regions, 9 cues (19.3–69.9 s)

| Layout | Minimal | Karaoke | Bold | Dynamic |
| --- | --- | --- | --- | --- |
| Full frame | 0 → 0 | 0 → 0 | 9 → 0 | 0 → 0 |
| Blurred fit | 0 → 0 | 0 → 0 | 9 → 0 | 0 → 0 |
| Centre crop | 9 → 9 | 9 → 9 | 9 → 9 | 9 → 9 |

Bold moves from the middle to the lower edge. In a centre crop the diagram fills the canvas for most of the clip, so every position is on it.

### Other genres, 6 cues each

| Fixture and region | Layout | Minimal | Karaoke | Bold | Dynamic |
| --- | --- | --- | --- | --- | --- |
| Talking head, face | Centre crop | 0 → 0 | 0 → 0 | 6 → 0 | 0 → 0 |
| | Blurred fit | 0 → 0 | 0 → 0 | 2 → 0 | 0 → 0 |
| | Full frame | 0 → 0 | 0 → 0 | 2 → 0 | 0 → 0 |
| Travel, rock arch | Centre crop | 6 → 6 | 6 → 6 | 6 → 6 | 6 → 6 |
| | Blurred fit | 0 → 0 | 0 → 0 | 3 → 0 | 0 → 0 |
| | Full frame | 0 → 0 | 0 → 0 | 3 → 0 | 0 → 0 |
| Food, burnt-in subtitles | Centre crop | 0 → 0 | 0 → 0 | 0 → 0 | 0 → 0 |
| | Blurred fit | 0 → 0 | 0 → 0 | 6 → 0 | 0 → 0 |
| | Full frame | 0 → 0 | 0 → 0 | 6 → 0 | 0 → 0 |
| Food, wok | Centre crop | 0 → 0 | 0 → 0 | 6 → 2 | 2 → 2 |
| | Blurred fit | 0 → 0 | 0 → 0 | 2 → 0 | 0 → 0 |
| | Full frame | 0 → 0 | 0 → 0 | 2 → 0 | 0 → 0 |
| Gaming, burnt-in map titles | Centre crop | 6 → 6 | 6 → 6 | **0 → 6** | 6 → 6 |
| | Blurred fit | 0 → 0 | 0 → 0 | 6 → 0 | 0 → 0 |
| | Full frame | 0 → 0 | 0 → 0 | 6 → 0 | 0 → 0 |

The talking-head rows are the same with and without the YuNet model. With it, Bold and Dynamic in the centre crop use the lower edge. The gaming source is a trailer with burnt-in titles and no HUD.

### Stability, readability and cost

- **Position changes between consecutive cues:** 0 in all 72 automatic exports above.
- **Low-confidence results:** 0 in those exports. All were measured.
- **Predicted box:** at least 98.9% of each cue's burned pixels lie inside the box the module predicted, so the preview position and the burned position agree.
- **Readability:** captions keep their template size, outline and safe-area margins. In fitted layouts the chosen positions put them on the backdrop. Decoded frames were inspected for each genre. No contrast measurement was made.
- **Overhead per export:** 2.8–3.4 s on the 50.6 s education clip, 2.2–2.4 s on the 17.5 s travel clip, 1.5–1.8 s on gaming, 0.8–1.0 s on food and 0.5–0.9 s on the talking head, on the development laptop.
- **Other checks:** in a two-cut story an automatic segment was placed on its own and its manual neighbour was left alone, and the draft plan equalled the export. Named upper, middle and lower positions rendered inside their usual rows over the talking head.

Rendered files, measurements and comparison sheets are in `storage/validation/caption-placement/`, which Git ignores.

## Criteria that are not met

1. **Education in a centre crop.** No overlap with the diagram is met in full frame and blurred fit for all four templates, and not in a centre crop, where no free area exists. Full frame is the layout Clipr suggests for this clip.
2. **Burnt-in text is not recognised.** In the gaming centre crop automatic placement leaves captions on the map titles, and for Bold it is worse than the template position (0 → 6), because foliage and titles score alike. A cue that separates still text from a moving picture was tried and changed no decision, so it was left out.
3. **Canvas-filling pictures.** Travel in a centre crop and a two-face split have no clear area. The result is flagged `obstructed`, and the editor does not yet show that flag or suggest another layout.
4. **Faces need the optional model.** No face detector is installed by default. Without one a first version moved captions onto the speaker's hair in a centre crop. The rule that withholds the upper and middle positions fixed that on this fixture, and it also gives up real gains: the travel sky and the area above the wok are no longer used in a centre crop.
5. **Split layout.** With the model configured, both faces of a close two-way split are found and every position is costly. The least costly one still sits near a face.
6. **Live Studio.** The running Studio serves the build of its last start and was not restarted, so the menu appears there after the next approved restart.
7. **Evaluation breadth.** One clip per genre, labels by one person, evaluation sentences on four of five clips, and no viewer rating.

## Verification

- `tests/test_caption_placement.py`: 16 tests. Style validation, unchanged subtitle lines for unplaced cues, choice rules, stability, face and head-room cost, fallbacks, a real export decoded and compared, plan and export equality, a story segment, the no-detector rule and the Studio endpoint.
- Browser suite: one new captions check covers the menu, the preview position, manual override, undo and redo, the saved timeline, the endpoint and the export report.
- No provider request was made. The ledger is unchanged at 79 calls.
