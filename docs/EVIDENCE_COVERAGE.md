# Evidence coverage map

December 4, 2026 · EVD-022 · Baseline `f7fbbfe` · Zero provider requests

The coverage map joins two saved things: the local shot index of a source and one saved analysis report for the same source. For every shot it records which reported observations overlap it, how reliable their timing is and whether a candidate or the selected cut includes it. It then lists the parts of the source that nobody has reported on and ranks a small number of them as places to check later.

**Coverage is not accuracy.** "Covered" means the provider reported something for that time. It does not mean the report is true. **A target is not a finding.** An uncovered shot is a place nobody looked, and nothing in Clipr treats it as interesting. The map is not used by analysis, planning or rendering.

## Use

```
python -m engine.evidence_coverage INDEX.json REPORT.json [--output FILE]
```

`INDEX.json` is written by `python -m engine.shot_index SOURCE --video-id ID --output INDEX.json`. In code, `evidence_coverage.build(index, report, settings)` returns the map and `evidence_coverage.load(...)` adds the cache. `targets(map, budget_targets, budget_seconds)` re-ranks under another budget.

## What it reads from a report

| Source in the report | Treated as | Why |
| --- | --- | --- |
| `timedObservations` that pass the saved-row checks | Reported evidence with its modality, timing label and origin | These passed the observation contract when they were saved |
| `editorialEvidence` from a reviewer or a reviewed transcript | Independent evidence | Its origin is not the model |
| A description attached to a whole candidate (`multimodalEvidence`) | A candidate-level claim, always uncertain | It has no location of its own inside the candidate |
| `clips`, story segments | Candidate inclusion | Recorded per shot. Never counted as evidence. |
| `directorTimeline` | Selected inclusion | Recorded per shot. Never counted as evidence. |
| Rejected candidates, rejected observation rows, saved rows that fail the checks | Disputed claims, kept with the exact values the provider wrote | A rejected claim still says the provider saw something |

Nothing is corrected. A time that lies beyond the source stays beyond the source. Each disputed claim carries a label per endpoint from `engine/clock_timestamps.py`, and an in-range time that also reads as clock digits (103 as 1:03) is labelled and, by default, makes the shots it touches uncertain. The label changes no value.

## One record per shot

Start and end from the shot index, the grade of the boundary that opens the shot, the black flag and the motion figure, the IDs of overlapping observations, their modalities (picture, speech, sound), provenance (`model:observation`, `model:candidate-claim`, `local-media-review:observation`), timing labels, overlap in seconds, seconds inside a candidate, seconds inside the selected cut, a classification and its reasons.

| Classification | Rule |
| --- | --- |
| Independently corroborated | Non-model evidence overlaps at least 60% of the shot |
| Uncertain or disputed | A disputed claim touches the shot, or a candidate with ambiguous clock digits does, or every observation on it is weak: uncertain timing, a candidate-level claim, ambiguous digits, or an observation that touches three or more shots |
| Covered by reported evidence | Credible model observations overlap at least 60% of the shot |
| Partially covered | They overlap less than that |
| No reported evidence | Nothing overlaps the shot |

The rules are tried in that order. An observation that touches three or more shots says something about a stretch of the video, not about any one shot, so it supports none of them on its own.

## Gaps

- contiguous runs of uncovered, partial or uncertain shots,
- the covered share of the opening, middle and closing thirds, flagged below 50%,
- every interval outside all candidates,
- observations that touch three or more shots,
- disputed claims, with those beyond the source listed separately,
- shots supported only by uncertain evidence,
- uncovered shots of two seconds or less, which a coarse sampling rate could step over.

## Verification targets

Open shots that are not black become windows. Neighbouring shots of the same class join until a window would pass 20 s. A longer shot is cut into consecutive 20 s windows, so no part of a long static scene is dropped.

Score = class weight × activity × boundary × candidate factor.

| Factor | Values |
| --- | --- |
| Class | No evidence 1.0, uncertain or disputed 0.8, partial 0.5 |
| Activity | 1.0 when the liveliest shot in the window reaches the source's median motion, otherwise 0.7 |
| Boundary | The best-located shot start inside the window: high 1.0, medium 0.8, low 0.6, none 0.7 |
| Candidate | 1.0 outside every candidate, 0.9 inside one |

The boundary factor uses the grade only. The size of the scene-change score is ignored, so a violent cut ranks no higher than any other well-located cut.

Selection takes one window at a time from the closing third, then the middle, then the opening, and repeats until the budget of windows or seconds is used. Late intervals therefore always get the first turn. Ties go to the longer and then the earlier window. Chosen windows never overlap. Every window lists its reasons, for example `no-reported-evidence`, `best-boundary-high`, `activity-at-or-above-typical`, `outside-every-candidate`. The default budget is 6 windows and 90 s.

Nothing in the code or the settings names a genre, a fixture or an event time.

## Compatibility and cache

`build` refuses a pair of inputs and names every reason: `source-mismatch` (different video IDs), `revision-mismatch`, `duration-mismatch` (more than 0.5 s apart) and `shot-index-incomplete-or-unsupported`. An index built without a video ID is refused.

The cache is `evidence-coverage.sqlite3` in the state folder, separate from the shot index, the provider ledger and Studio's database. The key combines three fingerprints and the map version:

- **shot index:** file hash and size, video ID, revision and the detection settings digest,
- **evidence:** everything read from the report, including disputed claims,
- **settings:** every coverage and budget setting.

A change to any of them misses. A hit on the food fixture returned in 0.8 ms.

Output is deterministic: two builds of the same inputs are byte-identical, and neither input is modified. Fractional times are kept as given. Overlaps are rounded to a microsecond.

## Offline validation

Nine saved reports against the four fixture indexes. The indexes were rebuilt with their video IDs in a separate state folder and are identical in shots and boundaries to those of EVD-018. Reference event times were used only by the evaluation script, which is not part of the module.

### Coverage

Seconds of indexed source per class. No shot in any report is "covered by reported evidence".

| Report | No evidence | Uncertain or disputed | Covered | In a candidate | Disputed claims |
| --- | ---: | ---: | ---: | ---: | ---: |
| Travel, Studio analysis | 115.8 | 0 | 0 | 33.5 | 1 |
| Travel, temporal control | 35.8 | 80.0 | 0 | 77.0 | 0 |
| Travel, temporal trial | 115.8 | 0 | 0 | 17.0 | 1 |
| Travel, V2 contract | 70.3 | 45.6 | 0 | 60.0 | 1 |
| Food, Studio analysis | 132.9 | 44.4 | 0 | 55.0 | 1 |
| Food, temporal control | 78.4 | 98.9 | 0 | 43.0 | 1 |
| Food, temporal trial | 117.4 | 59.9 | 0 | 49.0 | 0 |
| Gaming, Studio analysis | 53.8 | 49.6 | 0 | 49.0 | 0 |
| Education, Studio analysis | 80.8 | 0 | 0 | 50.6 | 0 |

**By modality.** Only the V2 travel report holds independent timed observations: two picture rows covering 40.0 s. Speech and sound have zero seconds of independently timed evidence in every report. Two reports carry candidate-level descriptions (three each), which count as uncertain.

**Why nothing is "covered".** The two V2 travel rows span 0–15 s and 20–45 s. The travel source cuts every 4.5 s on average, so each row touches three or more shots and is marked broad. This matches the manual review in [TEMPORAL_LOCALISATION.md](TEMPORAL_LOCALISATION.md), which found neither row had both ends within 4 s. With the broad rule switched off the same rows would cover their shots, so the result depends on that setting.

**Every third is flagged** as insufficiently supported in all nine reports.

### Disputed and incorrect evidence

| Claim | Recorded as | Effect |
| --- | --- | --- |
| Travel 143.5–115.897 s, 140–155.897 s and 144–155 s | Beyond the source, clock digits fit | Listed. They touch no shot, so no shot is marked. Not moved to 103–116 s. |
| Food 196–230 s | Beyond the source. The start has no clock reading, so the fit label is false. | Listed only |
| Food 51–139 s, rejected candidate inside the source | Disputed | 98.9 s of shots marked uncertain |
| Food 103–136 s, the accepted BUG-002 candidate | Ambiguous clock digits on both ends | Its five shots (102.32–146.68 s) marked uncertain. 102.32–105.80 s is a default target. |
| Gaming 54–103 s, accepted candidate | Ambiguous clock digits on the end | Its shots marked uncertain |

The gaming row shows the cost of the clock-digit label: any time from 100 s upward whose last two digits are below 60 is ambiguous, whether or not it is wrong. Until EVD-017 settles the question the map cannot tell the food case from the gaming case.

### Reference events as targets

Candidate-only verification checks the intervals the provider already recommended. Across all nine reports the candidates overlap the three reference events by 0.0 s, so it cannot reach any of them.

| Event | Default budget, 6 windows and 90 s | 4 windows and 60 s | 3 windows and 45 s |
| --- | --- | --- | --- |
| Travel rock arch, 102.53–115.83 s, four reports | Start inside a target in 4 of 4. Whole event in 1, the first 4.4 of 13.3 s in 3. | Start in 0 of 4, no overlap | Start in 0 of 4. The last 8.9 s in 2. |
| Food plating, 152.40–163.72 s, three reports | Whole event in 3 of 3 | Whole event in 3 of 3 | Whole event in 3 of 3 |
| Food finished dish, 163.72–177.28 s, three reports | Whole event in 3 of 3 | 0 of 3 | 0 of 3 |

At the default budget every event start falls inside a target. At smaller budgets the arch and the finished dish drop out. The default budget is large for these short sources: the targets take 74–100% of each source, so recovery here is close to what any even spread of windows would give. The map's contribution is that it reaches the closing third at all, where candidate-only verification never does. Whether a ranked 90 s finds late events in a 20-minute source is not measured.

One scoring rule changed after the first run. A window was scored by the grade of the boundary that opens it, which pushed a window that begins on a weak dissolve below its neighbours although it contained a high-grade cut. The factor now uses the best boundary inside the window. The change is general, but it was prompted by a fixture result, and it moved the travel control report from missing the arch to containing it.

### Windows

| Report | Windows available | Seconds available | Chosen | Seconds chosen | Chosen seconds already inside a candidate |
| --- | ---: | ---: | ---: | ---: | ---: |
| Travel, Studio analysis | 7 | 113.7 | 5 | 85.2 | 31.3 |
| Travel, temporal control | 9 | 113.7 | 6 | 86.2 | 49.4 |
| Travel, temporal trial | 7 | 113.7 | 5 | 85.2 | 15.3 |
| Travel, V2 contract | 8 | 113.0 | 6 | 87.5 | 40.6 |
| Food, Studio analysis | 13 | 176.9 | 6 | 85.2 | 10.3 |
| Food, temporal control | 12 | 176.9 | 6 | 88.2 | 18.3 |
| Food, temporal trial | 14 | 176.4 | 6 | 89.1 | 17.2 |
| Gaming, Studio analysis | 8 | 101.5 | 6 | 79.2 | 42.9 |
| Education, Studio analysis | 6 | 80.8 | 6 | 80.8 | 50.6 |

The last column is the redundant part: time a candidate-only check would also have looked at. Chosen windows never overlap one another. Every report has two targets in the closing third.

**Gaming, gradual transitions.** The trailer has 15 gradual boundaries and 3 false flicker cuts. Windows form across them without trouble: 0–17.48 s, 17.48–21.44 s, 39.36–53.80 s and three windows over the uncertain candidate. Their boundary grades are medium or low, so they score 0.56–0.80, below a window on a clean cut. A missed dissolve only makes a window span two scenes. It cannot hide time.

**Education, long static scenes.** The 53.5 s shot from 5.11 s becomes three windows (5.11–25.11, 25.11–45.11, 45.11–58.59 s). All 80.8 s are covered by six windows. Motion in this source is near zero everywhere, so the activity factor carries no information here.

### Cost

| Measurement | Result |
| --- | --- |
| Build, each fixture report | 1 to 5 ms |
| Peak Python allocation, fixture reports | 12 to 44 KiB |
| Build, 59-minute index with 640 shots and 505 synthetic observations | 126 ms, 1.2 MiB peak, 423 KB of JSON |
| Cache hit | 0.8 ms |
| Provider requests, tokens, YouTube seconds | 0 |

## Limitations

- Coverage counts reports, not truth. A wrong observation covers a shot as well as a right one. BUG-002 remains open.
- No saved report holds speech or sound observations with their own times, so those modalities are untested beyond unit tests.
- Only one saved report holds independent timed observations, and it has two.
- The shot index has false and missed boundaries (EVD-023). A false boundary splits a window. A missed one merges two scenes. Neither removes time from the map.
- An observation is called broad by counting the shots it touches. The map cannot tell whether those shots are related.
- The activity factor is relative to the source's own median, so it says nothing on a static source and little on a uniformly busy one.
- Ties inside a third go to the earlier window, a mild bias against the very end of the closing third. The arch result at tight budgets shows it.
- The thresholds (60%, three shots, 20 s, the weights) are first choices checked on four fixtures. One was revised after seeing a fixture result, as stated above.
- Reference events exist for two fixtures only, three events in total, reviewed by one developer.

## Proposed targeted verification

Not run. Any provider request needs explicit approval.

**The idea.** Build the map from the broad analysis that already exists, then spend a small, fixed budget on its targets instead of only on the candidates.

| | A · Native video windows | B · Timestamp-labelled local frames |
| --- | --- | --- |
| What is sent | The YouTube URL with a start and end offset, one request per target | Frames decoded locally with the decoded time burnt in, one request for all targets |
| Sound and speech | Yes | No |
| Timestamps | Relative to the window. A window of 20 s or less keeps every value under 60, where the clock-digit reading and the plain reading are the same number. | Read from the label, measured locally |
| Needs | The mapping and merging prototype moved into the engine (EVD-020) | Local authorised media and consent to send frames (EVD-021) |
| Input tokens | About 712 per request plus 41 per second of video, from the line fitted in [TEMPORAL_LOCALISATION.md](TEMPORAL_LOCALISATION.md). Assumes a window is charged for its own length, which is not yet verified. | Not measured. The provider documents 258 tokens for a small image. One frame per two seconds would then cost about 129 tokens per second, three times a video window. Contact sheets may cost less. |
| YouTube seconds | The local guard reserves the full source length for every window | None |
| Known risk | 9 of 13 earlier bounded requests failed with HTTP 503 | Burnt-in labels may be misread. Token cost unknown. |
| Local cost | None beyond the map | Decoding a few dozen frames, well under a second per target |

**Estimates for the default targets.**

| Source | Targets | A requests | A input tokens | A reserved YouTube seconds | For comparison, one full pass |
| --- | --- | ---: | ---: | ---: | --- |
| Travel, V2 report | 6 windows, 87.5 s | 6 | about 7,900 | 695.4 | 5,464 tokens, 115.9 s |
| Food, Studio report | 6 windows, 85.2 s | 6 | about 7,800 | 1,067.8 | about 8,100 tokens, 178.0 s |

On sources this short, checking six windows costs as much as analysing the whole video again. Targeted windows pay off on long sources, where six windows totalling 90 s are about 8,000 tokens against roughly 148,000 for a full hour. The per-window quota reservation would need to change before that is practical.

**Suggested first experiment, if approved later.** The two closing-third targets of travel and of food, strategy A against strategy B on the same four intervals.

| | A | B |
| --- | --- | --- |
| Requests | 4 | 2 |
| Video sent | 30.6 s of travel and 30.6 s of food | 16 frames per source at one per two seconds |
| Input tokens | About 5,400 | About 8,300 at 258 per frame plus prompts, unverified |
| Output cap | 4,096 per request | 4,096 per request |
| YouTube seconds reserved | 587.7 | 0 |

It would answer three things: whether a short window returns the arch, the plating and the dish with usable times, what a labelled frame really costs, and whether the two methods agree. It depends on EVD-020 for A and EVD-021 for B. EVD-017 remains the cheaper first question, because it tests whether the full pass already sees these events and only writes their times badly.

## Verification

- `tests/test_evidence_coverage.py`: 15 tests. Every classification, candidate inclusion never counting as evidence, candidate-level and broad observations, disputed claims kept exactly, clock-digit labels changing nothing, invalid saved rows, each incompatibility reason, determinism and untouched inputs, fingerprints, gaps and sections, budgets, late windows, long shots, black shots, no ranking by cut strength, and the cache.
- Backend suite: 114 of 114.
- Provider ledger before and after: 77 calls, 363,183 input and 20,297 output tokens, 24,359.115 reserved YouTube seconds. Unchanged.
- All measurements used a separate state folder. Studio and its worker were not touched.
- No frontend file and no existing engine file changed, so the browser suite was not rerun.

The fixture indexes with video IDs and the evaluation output are in `storage/validation/evidence-coverage`, which Git ignores.
