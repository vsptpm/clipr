# Visual-priority holdback

December 6, 2026 · EVD-022 and EVD-021 · Local verification-window selection

The scorer and shot index were frozen at `a49c3b21d604139b9527482129337b5642dc1ded` before generating footage or running rankings. The harness checks SHA-256 for [evidence coverage](../engine/evidence_coverage.py) (`8a969529…22e1fb`) and [shot indexing](../engine/shot_index.py) (`5e1b9dc4…fdbc91`). There was no fitting or change to either module after the holdback.

Run `python -m tests.visual_priority_holdback` from the Clipr root. The harness renders three new synthetic sources at 160 × 90 and 10 fps. The authored labels mark quiet signals in the opening, middle and late source sections. Programmed moving patterns are distractors. One late signal precedes a visually busy tail, another follows earlier distraction, and a third is quiet before another busy ending. The two rankers receive the same shot index and an empty saved-evidence report. Only the evaluator reads the annotation times. Equal budgets are two windows and 30 seconds, four and 60, and six and 90. Each arm reports actual selected seconds, event-start recall, complete-interval coverage and distractor seconds.

This is a new controlled fixture set. Its known event locations support a test of target coverage, while its synthetic visuals and empty evidence reports limit conclusions about real videos and mixed-quality analysis. No provider saw these clips. [Fixture and comparison code](../tests/visual_priority_holdback.py)

## Results

All event starts that were reached also received full coverage in this fixture set. The denominator is six authored events, including three late quiet events.

| Budget | Arm | Events fully covered | Late quiet events | Mean seconds selected per fixture | Mean distractor seconds per fixture |
| ---: | --- | ---: | ---: | ---: | ---: |
| 2 | Baseline | 3/6 | 3/3 | 19.33 | 0.33 |
| 2 | Enhanced | 0/6 | 0/3 | 22.00 | 19.67 |
| 4 | Baseline | 3/6 | 3/3 | 51.67 | 33.67 |
| 4 | Enhanced | 4/6 | 2/3 | 53.33 | 25.00 |
| 6 | Baseline | 5/6 | 3/3 | 78.67 | 45.33 |
| 6 | Enhanced | 5/6 | 3/3 | 82.00 | 50.67 |

The enhanced path reserved the final eligible window at two slots. On two fixtures that window was the busy tail. On the third it was a short static section after the late event. The reserved lead-in at four slots recovered two late events, but in `quiet-before-tail` it reserved a one-second remnant of the preceding shot, after the quiet event. The enhanced arm recovered two quiet events earlier in the source at four slots and lost one late quiet event. Six slots tied on total coverage and spent more time on distractors. Additional visual extraction took 0.33–0.51 s per synthetic source on Windows.

Keep the enhanced path opt-in. The strong two-window regression (EVD-025) warrants a follow-up comparison of the late-slot policy on separately labelled sources. The holdback cases are now known and cannot be reused as an independent check of any policy fitted to these failures. Neither scorer changed during this experiment.

## Diagnostic temporal-slot replay

The original two-window enhanced arm selected the terminal eligible window in every case. That rule used the last end time, so it had no obligation to inspect the interior of the closing third. The two busy tails and the short static post-event section consumed the reserved slot regardless of their motion score.

`python -m tests.visual_temporal_ablation` verifies the frozen source and scorer hashes. It replaces the enhanced terminal slot with a temporal grid point at five-sixths of source duration and retains other nonduplicate enhanced choices under the original count and seconds caps. This is a candidate policy built after learning the failures. The same fixtures are a diagnostic replay and no longer an independent benchmark for this candidate.

| Budget | Temporal replay full events | Late quiet events | Mean seconds selected | Mean distractor seconds |
| ---: | ---: | ---: | ---: | ---: |
| 2 | 2/6 | 2/3 | 17.33 | 5.00 |
| 4 | 4/6 | 2/3 | 41.67 | 14.67 |
| 6 | 5/6 | 3/3 | 70.33 | 40.33 |

At two slots the replay recovers two late events relative to the enhanced frozen arm, and the baseline still covers all three. The replay also uses fewer seconds than the enhanced arm, because it retains existing candidates without backfilling a duplicate or an over-budget candidate. These measurements isolate a useful failure mechanism, with different realised window lengths remaining a confounder. No ranking implementation or default changed. [Diagnostic code](../tests/visual_temporal_ablation.py)
