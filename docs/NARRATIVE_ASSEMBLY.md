# Narrative assembly: prototype

December 6, 2026 · EDT-012 · Offline prototype. No model was asked anything. Nothing here is wired into Studio.

## Why

The first live podcast experiment showed two failures that pull against each other ([TRANSCRIPT_HIGHLIGHTS.md](TRANSCRIPT_HIGHLIGHTS.md)). Asked for a row range, the model nominates whole thoughts and all nine ran 80 to 150 s, outside the 15 to 60 s limits. Asked to pick from candidates that fit, every pick fits, and by a developer's reading five of eight stop before the point lands. One request is being asked to do two jobs: find the moment, and fit it to a short.

The prototype separates them.

1. **Moment discovery.** A row range of whatever length the thought takes. The saved range-wording answers already are this. No length limit applies at this step.
2. **Story construction.** Given one moment and the part each sentence plays in it, keep the sentences the story cannot do without, in spoken order, as cuts of an ordinary multi-segment Story. If that does not fit, say so and stop.

Continuous highlights stay as they are, a separate output: constrained candidates (`CLIPR_HIGHLIGHT_PROMPT=v3`) still produce one unbroken clip inside the limits. A moment that is refused as a story can still be offered whole as a longer continuous clip.

## What is built

`engine/narrative.py`, with `tests/test_narrative.py` and one examples file.

- **Rows are the unit.** A story is described in the transcript's stable row identifiers (`r00128`). Rows are capped at 20 s, so a sentence can span two; such rows are kept or dropped together, and a moment whose range cuts a sentence is widened to whole sentences and says so.
- **Roles.** `hook`, `context`, `insight`, `payoff` belong to the story; `redundant` restates something kept; `aside` leaves the thread. A moment also names the rows that must stay (`core`) and which rows lean on which (`needs`).
- **Assembly.** Rows that must stay are kept with everything they lean on. Remaining story rows are added while they fit, payoff first, then insight, context and hook. Redundant rows and asides are never added. Nothing is reordered and nothing is cut inside a sentence. Kept neighbours with nothing dropped between them become one cut; cut edges come from `highlights.edges`, the same edges a continuous highlight uses.
- **Output.** A version 3 Story clip: segments with `startSeconds` and `endSeconds` in source time, validated by `timeline.story_mapping`. The existing Story editor and exporter take it unchanged.
- **Refusals.** Each with a reason:
  - *incomplete*: no hook, insight or payoff among the rows that must stay;
  - *does not fit*: the rows that must stay are longer than the budget. The story is not trimmed further. The reason gives the seconds it needs;
  - *misleading*: a dropped story sentence opens with a limiting word (but, however, unless, unfortunately and the like) straight after a kept one;
  - a cut shorter than 2 s, or more than the Story limit of eight cuts.
- **Review flags, not refusals.** A kept sentence that opens by pointing back (and, so, that, this) at a dropped one is listed for a person to look at.

The limiting-word and pointing-back checks are word lists. They catch a pattern, not a meaning. A story can pass both and still mislead.

## Examples and what they are

`tests/narrative_examples/nasa-hwhap-418.json` holds the nine range-wording nominations of the live experiment on NASA episode 418 with a role for every sentence, written by the developer from the transcript text, and the transcript's rows so the tests run without the recording.

**These roles are a developer's reading. They verify the mechanics. They are not a person's independent editorial judgement, not ratings, and not evidence that Clipr can find roles itself.** The file says so and a test checks that it does.

## Results

Budgets of 60 and 90 s. "Guess" is `guess_roles`, a mechanical baseline with no model: the first sentence opens, the last lands, a sentence close in wording to an earlier one is redundant, a very short one is an aside. The last column compares the constrained candidate the model picked in the same passage, where there was one. The third window of that arm failed, so the last two moments have none.

| Moment | Rows | Whole, s | Annotated, 60 s | Annotated, 90 s | Guess, 60 s | Guess finds must-stay rows | Constrained candidate in the same passage |
| --- | --- | ---: | --- | --- | --- | ---: | --- |
| The Purpose of the Space Shuttle | r00128–r00139 | 114 | 59 s, 3 cuts | 78 s, 3 cuts | 60 s, 4 cuts | 2 of 4 | r00128+4 holds hook and context; lacks insight and payoff |
| Design Flaws of the Shuttle | r00166–r00177 | 135 | 54 s, 3 cuts | 88 s, 2 cuts | 58 s, 4 cuts | 0 of 5 | none |
| The Reality of Turnaround Time | r00180–r00191 | 129 | 56 s, 2 cuts | 87 s, 3 cuts | 60 s, 2 cuts | 0 of 4 | none |
| Solving the Unexpected in Mission Control | r00216–r00225 | 112 | refused: misleading | 68 s, 3 cuts | 58 s, 3 cuts | 1 of 5 | none |
| A Spacewalk of Last Resort | r00216–r00223 | 84 | 54 s, 3 cuts | 54 s, 3 cuts | 51 s, 2 cuts | 3 of 5 | none |
| Experiencing the Challenger Tragedy | r00244–r00259 | 142 | refused: needs 86 s | 86 s, 3 cuts | refused: misleading | 2 of 7 | r00244+4 holds hook, context and insight; lacks payoff |
| The Importance of Information Flow | r00378–r00394 | 150 | refused: needs 64 s | 90 s, 5 cuts | 58 s, 4 cuts | 3 of 6 | r00388+6 holds payoff; lacks hook, context and insight |
| The Dangers of Organizational Hubris | r00458–r00465 | 110 | refused: needs 76 s | 76 s, 2 cuts | refused: needs 81 s | 4 of 6 | none |
| Normalization of Deviance | r00467–r00474 | 80 | 59 s, 1 cut | 81 s, 1 cut | 51 s, 3 cuts | 1 of 6 | none |

- With the annotated roles, 5 of 9 moments become a story inside 60 s and all 9 inside 90 s. Four are refused at 60 s and not forced.
- None of the three constrained candidates holds every role of its moment. This agrees with the earlier reading that they stop early or start late, and it is the same reader, so it is not independent support.
- The mechanical guess finds a third of the rows the annotation says must stay (mean 0.33). It produces more "fitting" stories at 60 s than the annotation does (7 against 5) because it keeps the wrong sentences. It is a floor to measure against and nothing more.
- Two nominations cut a sentence at an edge (r00458 starts mid-sentence, r00474 ends mid-sentence). Both were widened.
- One moment as nominated never says what was being captured: the satellite is introduced two rows before the nomination starts. The annotation notes it. Nothing in the prototype can detect it.

### Export check

Four assembled stories were exported through the existing Story mode from a timecoded picture laid over the NASA audio (`tests/long_source_export_study.py --cases`).

| Story | Cuts | Exported, s | Planned, s | Sound against source, ms per cut | Wall, s | Peak memory, MB |
| --- | ---: | ---: | ---: | --- | ---: | ---: |
| Design Flaws of the Shuttle, 60 s | 3 | 53.83 | 53.83 | 0, 0, 2 | 9.8 | 290 |
| A Spacewalk of Last Resort, 60 s | 3 | 53.50 | 53.48 | 3, -10, -20 | 10.8 | 292 |
| The Importance of Information Flow, 90 s | 5 | 89.70 | 89.69 | 11, 10, 2, 11, 4 | 19.5 | 393 |
| Experiencing the Challenger Tragedy, 90 s | 3 | 86.07 | 86.05 | 1, -17, -17 | 17.9 | 295 |

Every cut starts within 20 ms of its planned source time by sound, under one output frame. One frame was read by eye: the second cut of the first story shows 00:20:49.400, its planned source time plus the one second into the cut at which the frame was taken, with the caption of row r00170. One story measured a true peak of -1.0 dBFS after normalisation, outside the gate (AUD-005).

## Not shown

- That a model can assign roles. No request was made. This is the next experiment and needs approval.
- That the stories are good. Nobody has watched or rated one.
- Anything about a second speaker, a question and its answer across speakers, or a language other than English.
- Cuts inside a sentence. Several refusals at 60 s would fit if a long opening sentence could be trimmed; rows are the smallest unit here.
- How a hard cut between two kept sentences sounds or looks. On video every cut is a jump cut.

## Next step, needing approval

One text request per moment that asks a model for roles on the moment's rows, answered in row identifiers, checked by the same assembly and refusal rules, and compared with the annotation. Nine moments are about nine small requests. Before that, a person's reading of the nine annotations would make them usable as a reference.
