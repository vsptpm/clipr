# Temporal localisation and evidence accuracy

December 4, 2026 · Offline investigation for EVD-015 and EVD-016 · Baseline `470ca71` · Zero provider requests

**Result.** The three travel rows that fell beyond the end of the source all land on the rock arch when their digits are read as a clock time: 144 as 1:44, which is 104 s. The arch enters the picture between 102.50 and 102.75 s. The same reading explains an accepted, in-range food candidate whose footage does not match its description. This is the leading explanation and it is not yet confirmed, because no saved response contains both forms of the same timestamp. One live request can confirm or refute it. That request needs approval and has not been made.

The finding changes the picture of the earlier travel runs. The provider did see the arch and did report it. The reports were lost to the way the time was written, and nothing so far shows that 0.25 fps sampling caused the miss.

## What was examined

- Every video-mode provider call in the local ledger: 18 records in `low` mode and 13 in `segment` mode, read from `storage/ai/router.sqlite3` in read-only mode. The ledger was not written to.
- The five saved live reports of the two temporal experiments, the V2 replay envelope and the saved Studio analyses in `storage/validation/analysis`.
- The authorised Commons copies of the travel, food and gaming sources, decoded locally into contact sheets whose labels come from the decoded frame index.
- The request code in `engine/youtube.py`, the validator in `engine/observation_contract.py` and the replay path.

Frame sheets and the script that made them are in `storage/validation/temporal-localisation`, which Git ignores.

## EVD-015 · Why the reveal fell outside the source

### The rows

| Run | Returned interval | Source length | Clock reading of the same digits | Decoded footage |
| --- | --- | ---: | --- | --- |
| Historical original, 10:03 | 143.5–115.897 s | 115.897 s | start 1:43.5 = 103.5 s | Arch from 102.50–102.75 s to the last frame |
| Temporal trial, 15:59 | 140–155.897 s | 115.897 s | 1:40–1:55.897 = 100–115.897 s | Same |
| V2 verification, 16:18 | 144–155 s | 115.897 s | 1:44–1:55 = 104–115 s | Same |

The first row was found in this audit. Its start exceeds its end, so earlier reports counted it as a malformed clip and did not connect it to the later two. Its end is the exact duration given in the prompt, while its start is 40 s beyond a time inside the arch shot.

Three details support the clock reading:

1. **115.897 s is 1 minute 55.897 s.** The trial ended its row at 155.897. That number is the source duration with its digits rearranged as a clock time. No offset or scale produces it by chance to three decimals.
2. **The mapping has no free parameter.** Reading the digits as M:SS puts the three starts at 103.5, 100 and 104 s. The arch starts between 102.50 and 102.75 s. The start errors are about +0.9, −2.6 and +1.4 s, each inside one 4-second sampling interval.
3. **The description matches.** The trial named a "natural stone arch reveal". The forest is still on screen at 102.50 s and the arch fills the frame from 102.75 s to the end.

### A second source

A Studio analysis of the food source at 13:30 accepted a candidate at 103–136 s, described as "the step-by-step stir-frying of beef and aromatic base seasonings". Both values are inside the 177.969 s source, so validation passed and the cut was exported.

| Reading | Interval | Decoded footage |
| --- | --- | --- |
| Plain seconds | 103–136 s | Seasoning powders at 104 s, tofu into the wok at 112 s, starch thickening at 120, 128 and 136 s. The beef is already cooked. |
| Clock digits, 1:03–1:36 | 63–96 s | Beef enters the wok between 63.5 and 64.5 s. Peppercorns at 68 s, bean paste at 80 s, ginger, garlic and chilli at 88 s. |

The description fits the clock reading and does not fit the interval that was accepted. The earlier developer review of the export had already noted that it "starts mid-recipe". This is one candidate judged by one reviewer, so it supports the explanation without proving it.

The same response returned a third candidate at 196–230 s, "The Art of Thickening Mapo Tofu". Thickening runs from about 120 to 146 s. The end, read as 2:30, is 150 s. The start cannot be a clock time because 96 is not a valid seconds value. **The clock reading does not explain this row.**

### Explanations tested

| Explanation | Evidence | Verdict |
| --- | --- | --- |
| The provider analysed a longer video than the local copy | The local container lasts 115.897 s and the YouTube player shows 116 s. Input tokens for the three sources sent with the same prompt fit a line of 41.0 tokens per second with residuals of 8 tokens or fewer. A 155.9 s video would have cost about 7,097 input tokens. The request cost 5,464. | Ruled out |
| A constant offset | The accepted rows at 0–15 s and 20–45 s match footage at those times. A 40 s offset would place them before the start of the video. | Ruled out |
| A constant scale | Against the arch onset the three starts need factors of about 1.36 to 1.40 and the ends about 1.34. One factor does not fit both. A scale also cannot produce 155.897 from 115.897. | Ruled out as a single factor |
| Segment offsets or relative time | The request carried no start or end offset. `videoSampling` in all three reports holds only the frame rate and resolution. | Ruled out |
| Local parsing or transformation | The replay envelope holds the values as received: 144 and 155. Local code performs no arithmetic on observation timestamps. The one adjustment in the clip path lowers an end of 116 to 115.897 and cannot raise a value. | Ruled out |
| Milliseconds or another unit | Values of 140 to 156 on a 116 s source do not fit any common unit. | Ruled out |
| Frames were not sampled at the arch | The provider named the arch in two responses and placed all three rows on it under the clock reading. At 0.25 fps the 13 s shot would hold about three sampled frames. | Not supported for this event |
| Clock digits written as a decimal number | Fits three of three out-of-source travel rows and the in-range food candidate. Fails on the food row at 196 s. | Leading explanation, unconfirmed |
| The model invented a late time | Cannot be excluded for any single row. It does not explain 155.897 or why three independent runs agree. | Unlikely for the travel rows, open in general |

### What the validator can and cannot catch

A clock time from 1:00 to 1:39 becomes a number from 100 to 139. On a source longer than that, the number is a valid time and nothing rejects it. The travel rows were caught only because the source is shorter than 144 s. On the food source the same slip passed.

Any value of 100 or more whose last two whole digits are below 60 has two readings. A value such as 166 or 80 has one. Earlier responses for long sources contain values such as 366, 371 and 776, so the model does write plain seconds at least some of the time. The saved data cannot say how often each form occurs.

**Structural validity does not establish temporal accuracy.** No correction was added. The prototype labels such values and leaves them unchanged.

### Confirmed, ruled out and unknown

- **Confirmed:** the durations, the request configuration, the absence of local transformation, the arch onset at 102.50–102.75 s, the token line, and that all three out-of-source rows coincide with the arch under the clock reading.
- **Ruled out:** duration mismatch, constant offset, single scale factor, segment offsets, local parsing, unit confusion.
- **Unknown:** whether the provider really wrote clock digits, how often it does so, what produced 196–230 s on the food source, and which frames the provider sampled. Sampling could still matter for events shorter than 4 s. Nothing here tests that.

The prompt already contains the sentence "For example, 02:15 means 135 seconds", so the conversion was a known risk when the prompt was written. The sentence did not prevent these rows.

## EVD-016 · Accuracy of accepted observations

Frames were decoded every second across each interval unless stated. A frame shows what is on screen at that instant. It does not show that an action continued between samples. All descriptions are provider claims. The judgements are one developer's and are not independent ratings. Sound was not reviewed because every row is a picture claim, apart from one sound claim marked below.

### Independent timed observations

Two rows were accepted across all saved live reports. Both come from the V2 travel response.

| Row | Claim | Reported | Decoded footage | Semantic | Boundaries | Reached planner | In selected cut |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Hook, picture. A hiker stands on a metal platform over a misty forest. | 0–15 s | Black until between 2 and 3 s. Platform shot from 3 to 10 s. The hiker at the railing in closer shots from 11 to 19 s. | Corroborated | Start 2 to 3 s early. End falls inside the viewpoint sequence, which runs to about 19.5 s. | Yes | Yes, 0–60 s |
| 2 | Action, picture. The hiker walks a winding forest path and ascends stone steps. | 20–45 s | Boots on bare rock at 20–21 s. Walking the path from 24 to 28 s. Trees at 29–32 s, a stream at 33–37 s, a tripod at 38–41 s, a camera at 42–45 s. Steps appear at 46–50 s. | Partly corroborated | Start within 1 s. Walking ends near 28 s, so the end is about 17 s late. The steps lie 1 to 5 s after the reported end. | Yes | Yes, 0–60 s |

**Counts.** Structurally valid: 2 of 3 returned rows. Semantically corroborated in full: 1 of 2. Partly: 1 of 2. Contradicted: 0 of 2. Both boundaries within one 4-second sampling interval: 0 of 2. Unsupported detail: the stone steps in row 2 at the stated time. The rejected third row is covered above.

### Accepted candidate claims

Candidates are editorial proposals. They carry descriptions, so they were checked the same way. Gaming frames were sampled every 3 s.

| Report | Candidate | Decoded footage | Verdict |
| --- | --- | --- | --- |
| Travel control | 0–28 s. Platform, then a "panoramic shot of the rock arch". | Platform and distant cliffs. No arch before 102.5 s. | Partly. The arch is unsupported. |
| Travel control | 30–54 s. Dense trees and a small stream. | Trees at 29–32 s, stream at 33–37 s, then tripod, camera and steps. | Corroborated, with 17 s of other content |
| Travel control | 55–80 s. Close-ups of a camera focus ring. | Boots, a river crossing, steps and hikers. The camera close-up is at 42–45 s. | Contradicted |
| Travel trial | 20–37 s. Forest trail, trees, a stream. | Walk at 24–28 s, trees at 29–32 s, stream at 33–37 s. | Corroborated. End within 1 s. |
| Travel V2 | 0–60 s. Forest walk to "the final reveal of the iconic rock formation". | No reveal inside 0–60 s. | Partly. The guard scoped the cut and removed its score. |
| Food control | 4.5–47.5 s. Cubing tofu and salt-water soaking. | Tofu from 6 to 26 s, then beef and ingredients. | Corroborated, with 21 s of other content |
| Food trial | 4–53 s. Preparation, then "executing the stir-fry and cooking process". Sound: sizzling. | Preparation to 45 s. An empty wok from 48 s. Beef enters at about 64 s. Sound was not reviewed. | Partly. The stir-fry is unsupported. |
| Food, Studio 13:30 | 103–136 s. Stir-frying beef and aromatics. | Tofu and thickening. The described action is at 63–96 s. | Contradicted at the stated time |
| Food, Studio 13:30 | 4.5–26.5 s. Soaking tofu in salted water. | Tofu from 6 to 26 s. | Corroborated. Both ends within 1.5 s. |
| Food, Studio 13:37 | 0–60 s. "The entire process" of the dish. | Preparation only. | Partly. Completion is unsupported. |
| Gaming, Studio 13:30 | 54–103 s. Fly-over of new maps. | Map montage from 54 s, end card from about 97 s. | Corroborated |

**Counts.** 11 accepted candidates. Corroborated: 5. Partly: 4. Contradicted: 2. All 11 reached the planner and each was the selected cut or one of the selected cuts in its run. The two contradicted candidates were both structurally valid.

**Limits.** Two independent rows and eleven candidates from three sources are too few for a rate. One reviewer made every judgement. Fine boundaries were measured only where a visible cut marks them. The provider reads the YouTube copy and the frames come from the Commons copy, which can differ by a fraction of a second.

## Evidence acquisition strategies

No strategy was run against the provider. Costs come from the ledger where a matching call exists.

| | A. Full-video native | B. Bounded windows | C. Labelled frames | D. Local shot detection | E. Coarse to fine |
| --- | --- | --- | --- | --- | --- |
| Timestamp reliability | Unreliable above 60 s in the observed runs | Unmeasured. A window under 60 s cannot hold a clock-digit error if times are window-relative. | Unmeasured. The time is printed on the frame, so no conversion is needed. | Exact to the frame for hard cuts | As good as its verification step |
| Short and late events | Late event seen and reported. Events under 4 s are untested. | The window can use a higher frame rate | Depends on which frames are chosen | Finds hard cuts. Blind to meaning. | Gaps between shots become targets |
| Long video | One request. About 41 input tokens per second, so about 148,000 for an hour. | Tokens scale with the window. The local guard reserves the full source length per window: twelve 5-minute windows of a one-hour source reserve 43,200 s against a 23,040 s daily limit. | Grows with the number of frames | Linear in decode time | One broad request plus a bounded number of checks |
| Provider requests | 1 | One per window, or several windows in one request | 1 or more, images only | 0 | 1 plus the checks |
| YouTube quota | Source length once | Source length per window under the current guard | None | None | Source length once, plus the checks |
| Local cost | None | None | Decoding. A 14-tile sheet is about 160 KB. | 11.3 s for the 1080p travel source, 3.0 s for the 480p food source, on this machine | D plus sheet decoding |
| Fit with the cache | Current path | `segment` mode and its cache identity exist | New input type. Frames would pass through Clipr to the provider, which needs local media and explicit consent. | New local artefact keyed by the source revision | Reuses A, B and D |
| Failure modes | In-range clock-digit errors pass validation | 9 of 13 past `segment` calls failed with HTTP 503. Events split by window edges. Duplicates in overlaps. | No sound. Burnt-in labels may be misread. Token cost unknown. | Dissolves: 0 cuts on the gaming trailer at threshold 0.30 and 79 at 0.10. Dark footage: at least 6 visible cuts missed in the first minute of travel. | The most moving parts |
| Complexity | None | Medium | Medium to high | Low | High |

**Local shot detection, measured.** FFmpeg's scene score at threshold 0.30 on 320-pixel frames found 14 cuts in travel and 14 in food. It placed a cut at 102.533 s, inside the 102.50–102.75 s arch onset. On food it placed cuts at 152.40 s and 163.72 s. The plating shot begins between 150 and 153 s and the finished-dish close-up between 162 and 165 s. All three reference events start at a detected cut. Detection says where the picture changes and nothing about what the change means.

## Offline prototype

`tests/temporal_grounding_prototype.py` is isolated from the engine and makes no request. `tests/test_temporal_grounding_prototype.py` holds 15 tests, all passing.

| Check | Result |
| --- | --- |
| Deterministic mapping | The same duration, window and overlap always give the same windows. Travel at 45 s with 5 s overlap gives 0–45, 40–85 and 80–115.897 s. |
| Fractions | A local time of 22.533 s in the last window maps to 102.533 s exactly. Decimal arithmetic avoids binary drift. |
| Events crossing an edge | 38–45 s in one window and 40–49 s in the next merge to 38–49 s and keep both row IDs. |
| Duplicates | A reveal seen twice inside an overlap is kept once. Different kinds and distant rows stay apart. |
| Frame labels | A synthetic clip whose brightness encodes its second shows each label matching the decoded frame. |
| Source revision | Mapped rows pass through the existing `validate_rows` with the window as the bound. Rows from another revision are refused at merge. |
| Invalid timing | A time outside its window is rejected. An absolute time sent for a relative window is refused and not shifted. Clock strings such as `144`, `1:60` and `1:4` are rejected. |
| Ambiguous timing | The five out-of-source travel values are labelled `outside-source-clock-digits-fit`. Food 103 and 136 are labelled `ambiguous-clock-digits`. The accepted travel values are `plain-seconds`. No value is altered. |
| Two-field check | With mocked rows, a seconds value of 144 beside a clock of `1:44` is reported as `clock-digits-copied`. 144 beside `2:24` agrees. |

## Recommended architecture

Keep the full-video native pass as the broad first stage. Add nothing to production until the experiment below has run. If it confirms the clock-digit explanation, the smallest change is to take timestamps as clock strings, parse them locally with a strict parser and reject anything that does not parse. That is a change of contract. It is not a correction applied to a number.

After that, in order of value for cost:

1. A local shot index per source revision (strategy D). It costs no provider request and gives exact boundaries for hard cuts.
2. A coverage map: shots that no accepted observation touches. These are targets for checking, so that verification is not limited to existing candidates and a missed payoff can still be found.
3. Targeted checks of uncovered or ambiguous intervals, by short windows or labelled frames. Choose between them only after measuring one of each.

Bounded windows as the main pass are not recommended now. The quota reservation makes them expensive on long sources and `segment` calls have failed often.

## Proposed live experiment · not approved, not run

**Hypothesis.** When the provider reports a time above 60 s as a JSON number, it sometimes writes clock digits. If it reports the same instant as a clock string in the same row, the two fields will disagree in the way the prototype detects.

| Item | Plan |
| --- | --- |
| Sources | Travel `GvVR1SV95UU`, 115.897 s. Optionally food `RU-0vjjvSiI`, 177.969 s, which tests the in-range case that validation cannot catch. |
| Change | One variable: each observation and candidate also carries `startClock` and `endClock` as `M:SS` strings. The numeric fields stay. |
| Held fixed | `models/gemini-3.1-flash-lite`, low resolution, static 0.25 fps, no offsets, official title, Auto Director, 15–60 s bounds, full schema, temporal evidence v2 wording apart from one added sentence. |
| Kept out | Reviewed event times, earlier responses and annotations. |
| Requests | 1 for travel. 2 if food is approved. One attempt each, no retry. |
| Input tokens | About 5,750 for travel and about 8,300 for food, from the matching earlier calls of 5,637 and 8,139. About 14,050 in total. The local guard will reserve more than it uses. |
| Output cap | 4,096 tokens per request, unchanged. Earlier responses used 734 to 1,004. |
| YouTube seconds | 115.897 for travel, 177.969 for food, 293.866 in total. |
| Local processing | Parsing, the existing validator, replay and a frame comparison. No rendering. |

**Success.** Either outcome is a result. The explanation is confirmed if a row's numeric value is the digit form of its own clock value. It is refuted if both fields agree on a time outside the source or away from the described footage. For travel, a usable reveal is a clock value that parses inside the source and starts within 4 s of 102.5 s. For food, the beef stir-fry should fall between 60 and 100 s.

**Stop.** Stop without retrying if the provider rejects the schema, returns HTTP 429 or 503, or returns no observation rows. Record whatever came back. Do not change the wording and try again. If both fields agree and are wrong, the cause is recognition or invention, and the next proposal would be a labelled-frame or sampling test under EVD-010, with its own approval.

## First attempt · provider failure

December 4, 2026 · 16:48 IST · Approved as EVD-017

The travel request was sent once and the provider answered HTTP 503 after 43.876 s. No response body with observations exists, so **the experiment produced no evidence for or against the clock-digit explanation.** The approval said to stop on a provider failure. The request was not retried and the food request was not sent.

| Item | Result |
| --- | --- |
| Requests | 1 sent, 1 failed, 0 retries |
| Tokens | None reported by the provider |
| Local admission estimate | 16,869 input tokens |
| YouTube seconds reserved | 115.897. The guard does not refund a failed request. Quota-day total 1,266.527 → 1,382.424 of 23,040 s. |
| Ledger | 76 → 77 calls. Token totals unchanged at 363,183 input and 20,297 output. |
| After-effects | The router set its usual cooldown of about one minute on the model. Studio stayed active with 19 completed and 3 failed jobs, as before. |

Before sending, the runner checked offline that the unchanged V2 request still produces the V2 schema and prompt digests and still hits its saved result with zero calls. The dual-format request used the same video fingerprint, model, resolution and 0.25 fps, with a 4,907-byte schema against 4,739 for V2.

**What was built for it.** `--dual-clock-timestamps` is a hidden, opt-in option of the analysis command, valid only together with temporal evidence. It adds `startClock` and `endClock` to candidates and observations, adds one sentence to the prompt and takes its own cache identity. `engine/clock_timestamps.py` compares the two forms and records both exactly as received. A row whose forms dispute each other is rejected with a named diagnostic and a disputed candidate is withheld from planning. Nothing is repaired. Stories carry no clock fields yet. Studio never sets the option. Five tests in `tests/test_dual_clock.py` cover the comparison, rejection, redacted replay, a mocked request and the cache.

The experiment remained open after this attempt. A fresh approval was given on December 5.

## Second attempt · result

December 5, 2026 · 10:06 and 10:07 IST · Approved as EVD-017 · Two requests, no retries

The configuration was unchanged: the same model, low resolution at 0.25 fps, the V2 prompt with the dual-clock sentence, a 4,096-token output cap. The runner again confirmed offline that the plain V2 request still hits its saved result. The first food start was stopped by the runner's own one-minute spacing check before any request was made, and was started again 26 s later. It was sent once.

**Travel answers the question. The provider copied clock digits into the numeric field.**

| Row | Numeric | Clock | Comparison | Footage, decoded locally |
| --- | --- | --- | --- | --- |
| Introduction, on a bridge over the landscape | 4.144–9.5 | 0:04–0:09 | Agree | The hiker walks along the railed walkway from before 3 s until about 10 s. Corroborated. |
| Action, hiking through the forest | 23.5–28.0 | 0:23–0:28 | Agree | The hiker is in the forest from 22 s and walks away from the camera from 24 s to 28 s. Corroborated. |
| Reveal | 143.6–115.897 | 1:43–1:55 | Start: clock digits copied. End: agree. | The rock arch is on screen from 102.53 s to the end at 115.83 s. The clock reading of 103–115 s is on it at both ends, within one second. |
| Candidate "The Stone Arch Reveal" | 143.619–115.897 | 1:43–1:55 | Start: clock digits copied. End: agree. | As above |
| Candidate 4.144–20.353 | | 0:04–0:20 | Agree | The viewpoint, with close-ups from 11 s. The forest path begins at 20 s. Corroborated. |
| Candidate 27.674–44.474 | | 0:27–0:44 | Agree | Sun through the trees at 29–32 s and a creek at 36 s, then a dark shot and a photographer. Partly. |

Ten of twelve fields agree and two are the digit form of their own clock value. Inside one row the start was written as digits (143.6 for 1:43) and the end as true seconds (115.897 for 1:55). The fault is therefore per field, not per response. This is the fourth travel response with a reveal beyond the source and the first in which the provider's own clock string shows what it meant.

**Food shows a different fault. The two forms agree and the times are still wrong.**

| Row | Numeric | Clock | Comparison | Footage, decoded locally |
| --- | --- | --- | --- | --- |
| Introduction, speech | 0–4 | 0:00–0:04 | Agree | The chef speaks to camera until about 4.5 s. Corroborated. |
| Demonstration, slicing tofu and beef | 8–35 | 0:08–0:35 | Agree | Tofu is cut at 8–12 s, soaked until about 27 s, and beef is cut from 30 s to 38 s. Partly. |
| Action, stir-frying in the wok | 100–135 | 1:40–2:15 | Agree | The beef and seasonings are fried at 64–100 s. From 100 s the sauce simmers and the tofu goes in at 112 s. Partly: a wok, but the later step. |
| State change | 150–225 | 2:30–3:45 | Agree | Ends 47 s beyond the source |
| Completion | 230–245 | 3:50–4:05 | Agree | Wholly beyond the source. The finished dish is on screen at 163.7–169 s. |
| Candidates 50–140 and 150–240 | | 0:50–2:20, 2:30–4:00 | Agree | Rejected for length and for running beyond the source |

All sixteen fields agree. The source lasts 177.969 s, 2:58. The provider placed the completion at 3:50–4:05 in both forms, so it was not miscopying a clock value. Its own timeline for this video runs long. The early rows are close and the late rows are far out, which is the pattern of the earlier food rows at 196–230 s and of the BUG-002 candidate at 103–136 s. Input tokens were 8,208, in line with 41 per second for 178 s, so the provider was not given a longer video. The cause is not established. It is recorded as EVD-024. No scale or offset was fitted or applied.

**What the experiment settles.**

- Confirmed on travel: a numeric time can be the digits of a clock time. A clock string beside it exposes the error, and here the clock string was right.
- Not general: the clock-digit explanation does not account for food. Clock strings would not have caught any of the food errors.
- The comparison works as built. The disputed travel row was rejected with a named diagnostic and its candidate was withheld. Nothing was repaired, so neither cut reached the arch or the dish.
- BUG-002 stays open. Its example is a food candidate.
- No contract change was made. Whether clock strings should replace the numeric fields is a separate decision.

| Item | Travel | Food |
| --- | --- | --- |
| Requests | 1, completed in 13.1 s | 1, completed in 12.0 s |
| Input tokens | 5,671 | 8,208 |
| Output tokens | 1,439 | 1,412 |
| Local admission estimate | 16,869 | 20,137 |
| YouTube seconds reserved | 115.897 | 177.969 |
| Rows returned, kept | 3, 2 | 5, 3 |
| Offline replay matches the live diagnostics | Yes | Yes |
| Identical repeat served from cache with zero requests | Yes | Yes |

Totals for this attempt: 2 requests, 13,879 input and 2,851 output tokens, 293.866 YouTube seconds, 0 retries. Ledger 77 → 79 calls, 363,183 → 377,062 input and 20,297 → 23,148 output tokens. Quota day 1,382.424 → 1,676.290 of 23,040 s. One reviewer compared the rows with frames decoded every one to four seconds. Reports are in `storage/validation/dual-clock`, which Git ignores.

## Verification

- Backend suite: 83 of 83 on Windows at the offline checkpoint, the earlier 68 plus the 15 prototype tests. 87 of 87 after the dual-format option was added.
- Offline replay of the saved V2 envelope: 2 rows kept, 1 rejected, both field diagnostics reproduced, no normalisation.
- Provider ledger before and after the offline investigation: 76 calls, 363,183 input tokens, 20,297 output tokens, 34 YouTube reservations totalling 24,243.218 s since the ledger began. Unchanged.
- The offline investigation changed no engine or frontend file. The dual-format option changed engine files only and is off by default, so the browser suite, TypeScript check and production build were not rerun. Studio and its worker were not restarted or interrupted.
