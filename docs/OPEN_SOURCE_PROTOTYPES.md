# Open-source prototypes and benchmark

December 6, 2026 · RFM-002, RFM-005, EVL-011, CAP-012, CAP-005, CAP-003, EVD-021, EVD-022 and LFA-007

Follow-up measurements use the pinned Sherpa recognition pilot and a separate visual holdback with the scorer frozen at `a49c3b2`. [Sherpa pilot](SHERPA_MALAYALAM_PILOT.md) · [Frozen visual holdback](VISUAL_PRIORITY_HOLDBACK.md)

The investigations were scoped to a 45-minute speaker prototype, a 30-minute audio feasibility review and a 35-minute visual comparison. The speaker guard passes the invalid-region check. The visual prototype recovers all three reference events at four and six windows across seven saved reports, while the two-window budget still trades off Food preparation and payoff. Both code paths are opt-in. Malayalam quality and runtime require separate approval and independently timed speech.

## A · Local speaker selection

`CLIPR_ACTIVE_SPEAKER=1` enables the probe on automatic framing of local clips from 1.5 to 120 s. It uses the existing YuNet model, OpenCV, NumPy and FFmpeg. Nothing changes for existing projects at default settings. The existing renderer receives ordinary crop keyframes or follows the usual stable single-face, split or fallback path.

- Decode picture samples without synthesising a frame rate. FFmpeg supplies integer PTS in the decoded stream's rational timebase. Audio is timestamp-trimmed and anchored to clip start before conversion to mono PCM. Each half-second window starts on the measured picture clock and indexes the matching 16 kHz audio samples. A synthetic VFR source with audio starting at 2 s verified the timeline after a 1.25 s seek. The first selected bright frame was at 2.0625 s and the tone began at the expected 750 ms offset in the clip PCM.
- The probe requires exactly two well-separated YuNet detections, bounded and plausible mouth landmarks, and stable centres and face sizes across adjacent samples. It compares mouth-frame differences with upper-face differences. An absolute motion floor, a relative confidence margin and audible PCM are required. Conflicting motion, missing faces, silence and missing or incomplete audio abstain. Audio energy is a proxy: off-screen speech accompanying visible non-speech mouth movement can still be ambiguous, and overlap without motion from both faces can escape abstention.
- Thumbnail-detected cuts and discontinuities reset measurements and speaker state. Three consecutive confirmations are needed. Unknown windows break challenger confidence and can retain an existing stable crop. A shot without a credible selection returns to the existing layout. The prototype uses fixed per-shot centres and leaves the existing layout in place when a verified pair drifts far enough to make them unreliable.

**Negative control.** The first 60 s of the same rights-cleared single-speaker Wikitongues fixture was tested again. The harness supplied the same background-region geometry at the detector boundary with high confidence but no valid landmarks. The probe rejected all 478 injected invalid regions. There were zero accepted votes over 122 windows and zero false switches. The previous OpenShorts isolated scorer voted for that background in 58 windows under its fixture setup. Today's default and opt-in paths returned identical 61 keyframes. Normalised total crop travel was 0.6643 and the largest adjacent move was 0.0338 in both. There is no annotated two-speaker accuracy result. The rights-checked stage interview still needs approval to acquire, and a static two-shot is still missing. [Framing fixture plan](SPEAKER_FRAMING_EVALUATION.md)

In the serial benchmark, median of three framing runs, the baseline took 4.20 s wall time and 6.66 sampled CPU seconds. The opt-in path took 5.60 s wall and 8.86 sampled CPU seconds. Sampled CPU sums Python's process time and FFmpeg child CPU sampled every 10 ms, so short-lived child work may be undercounted. This is one fixture on the current Windows laptop, with no rendering measurement.

## B · Malayalam feasibility

Three comparison paths are specified, with exact model revisions, licensing, artifact sizes, separate Windows Python 3.12 environments and a reusable scorer for independent words. The pilot should start with the roughly 200 MB Sherpa model-and-wheel request. CTC and stable-ts have separate larger budgets. The existing Vegam baseline is unchanged. A vocabulary-only probe found that the proposed Malayalam CTC model has no ASCII letters or digits, so English words and numerals cannot be treated as reliably aligned by its wildcard path. Recognition, alignment, estimated timings and independently word-timed coverage are separate outputs. [Approval amounts and scoring format](MALAYALAM_ALIGNMENT_FEASIBILITY.md)

## C · Visual priority for the shot coverage map

Run `python -m engine.evidence_coverage INDEX.json REPORT.json --visual-source SOURCE.mp4 --target-count 4` with the same bytes as the saved shot index. The candidate windows and all evidentiary classifications still come from the coverage map. The opt-in path verifies source hash, completeness and timing. It reads low-resolution half-second luma differences and local scene-change scores from the existing FFmpeg measurement path. Windows join scores by real source PTS. Cut-spanning motion is excluded and residual motion is measured against a local median. Coverage gap and evidence class supply most of the score. Motion and scene change contribute at most 0.16 combined. One closing slot is reserved for the last eligible window at every budget. A four- or six-window budget also reserves its closing lead-in. Remaining slots rotate across source thirds.

**Evaluation.** Four archived Travel reports and three archived Food reports from EVD-022. The six-window baseline reproduced the frozen window lists exactly. The same ranking function supplied the two- and four-window baselines. Each arm had the same count and a 15-seconds-per-slot total budget, capped at 90 s. Reviewed intervals were read only by the benchmark after features and windows were generated. The scope is verification-target recall, with no implication that a candidate or a rendered story contains a payoff.

| Window budget | Arm | Mean seconds per report | Arch full, of 4 | Plating full, of 3 | Finished dish full, of 3 | Event starts reached, of 10 |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 2 | Frozen baseline | 24.63 | 0 | 3 | 0 | 3 |
| 2 | Visual | 23.08 | 1 | 0 | 3 | 4 |
| 4 | Frozen baseline | 55.70 | 0 | 3 | 0 | 3 |
| 4 | Visual | 57.38 | 4 | 3 | 3 | 10 |
| 6 | Frozen baseline | 86.63 | 1 | 3 | 3 | 10 |
| 6 | Visual | 84.83 | 4 | 3 | 3 | 10 |

At two windows, average arch coverage rose from 33.6% to 75.4%, while mean plating coverage fell from 100% to 0% and finished-dish coverage rose from 0% to 100%. At six windows, the baseline reached all event starts but averaged 49.6% arch coverage. The visual path covered all evaluated intervals. The seven reports represent only two videos and contain correlated evidence. The rule was evaluated on known failures, so these results warrant a held-back source comparison before a default change. The full local decode is extra work and is reused across all reports for a source in the benchmark.

The added extraction took 14.44 s wall and 34.09 sampled CPU seconds on Travel, and 3.99 s wall and 11.00 sampled CPU seconds on Food. Ranking took at most 1.1 ms per report, budget and arm in this run. The measurements compare the combined ranking policy, including reserved slots, against the frozen baseline. They do not isolate a gain from visual features alone.

## Reproduction and upstream notices

Run `python -m tests.oss_prototype_study` in the existing environment. Results include per-request target windows, event hit/coverage, wall time and sampled lower-bound CPU seconds for Python and FFmpeg. The raw JSON and regression log stay in ignored `storage/validation/oss-prototypes/`.

The implementation was written independently from the audited concepts. OpenShorts core is MIT, copyright 2024 OpenShorts. Chopify is MIT, copyright 2026 Mehbul Islam. Source pins and upstream licence files are retained by reference. The upstream application, code files and model weights are not bundled. [OpenShorts notice](https://github.com/mutonby/openshorts/blob/896a0bf6ab4e3dfaab64c1f1b0533fae9b8dac72/LICENSE) · [Chopify notice](https://github.com/mehbul/chopify/blob/9363aa42b447f098eb1be8fa46b80a3c9d8c7285/LICENSE)
