# Transcript-grounded highlights

December 6, 2026. Tasks EDT-006, EDT-007 and LFA-002. Baseline `188328d`, live run on `624534d`.

`engine/highlights.py` recommends highlights for a long source from its whole-source transcript. **It is opt-in.** It was verified offline first, and then one approved live run of five text requests was made on a court recording ([result](#first-live-run)). That run shows the machinery works with a real model and that the model does not keep the length limit. It is not an editorial validation and says nothing about podcasts. Analysis, Studio, export and the 60-minute limits are unchanged.

## How it works

1. **Rows.** The transcript (`transcript-v1`) becomes sentence rows. With measured word times a row is one sentence, from the measured start of its first word to the measured end of its last. Text without punctuation is cut at pauses. A row is never longer than 20 s. Each row has a stable identifier, `r00000` onwards, and the set of rows has a fingerprint.
2. **Windows.** The rows are read in overlapping windows: 30 minutes with 3 minutes of overlap by default, and at most 60,000 characters. Every row is in at least one window.
3. **Nomination.** For each window the model sees `id|time|text` lines and answers with row identifiers only: `startRow`, `endRow`, a title, a reason, a topic and a score.
4. **Resolution.** Times are taken from the rows. The model never writes a time, so it cannot invent or shift one.
5. **Global ranking.** Nominations from all windows are merged, made distinct and ranked for the whole source.
6. **Stages.** Each window is a stage in the persistent stage store. A run that stops continues at the first unread window and repeats no request.

```
python -m engine highlights --transcript talk.transcript.json --plan-only
python -m engine highlights --transcript talk.transcript.json --answers saved.json --output talk.highlights.json
```

`--plan-only` prints the windows and request sizes and contacts nobody. `--answers` replays saved answers. `--live` sends windows to the configured provider and refuses to run without `--confirm-provider-requests N`, the number of requests approved for that run. It was used once, for the approved run below.

## Rules for a model answer

A nomination is refused, with the reason recorded, when:

| Fault | Reason recorded |
| --- | --- |
| `startRow` or `endRow` absent | `startRow missing` |
| Not a row identifier: a number, a time, free text | `startRow is not a row id` |
| An identifier that no row has | `endRow does not exist` |
| A row outside the window the model was shown | `startRow is outside the part that was read` |
| End before start | `endRow is before startRow` |
| No title, or a score that is not a number from 0 to 100 | `title missing`, `score is not a number from 0 to 100` |
| Shorter or longer than the configured clip length | `shorter than 15 s`, `longer than 60 s` |
| More valid nominations than were asked for | `over the requested number` |

An answer that is not JSON, or has no list, fails its window. The window is reported with the interval it left unread and is asked again on the next run, twice at most.

## Clip boundaries

A clip is exactly the sentences the model chose. Nothing is added to reach a minimum length and nothing is cut to fit a maximum: a nomination outside the limits is refused. So a clip never holds content the model did not choose.

Its edges get a little air: up to 0.15 s before the first word and 0.25 s after the last, never reaching into the neighbouring sentence. A clip never starts before the middle of the gap to the sentence before (December 6, [measured](#boundaries)): the recogniser often ends a word early, and a cut on that end starts the clip on the word's tail. The clip length limits are the caller's, 15 to 60 s by default, the same values Studio uses.

## Ranking and distinctness

1. Nominations that overlap in source time by more than half the shorter one are merged. The better score stays, and it records every window that reported it.
2. Two nominations in different places that say the same thing are kept once. Likeness is the largest of: the cosine of their word weights (words that occur in most sentences of this transcript weigh almost nothing, and inflected forms such as *disqualified* and *disqualification* count as one word), shared title words, and an identical topic label **when the wording also overlaps a little** (0.15 or more). At 0.45 or more they are the same topic. A label alone decides nothing since the first live run.
3. The list is filled best first, with a penalty for likeness to what is already chosen. Equal scores from different windows are ordered by each nomination's standing in its own window.
4. Each window reports the lowest, highest and mean score it gave, refused nominations included, so a window that scores everything high is visible.

When fewer highlights are returned than asked for, the result says why: parts not read, nominations refused by reason, and repeats removed.

**Limits of this ranking.** Likeness is measured from words, so a paraphrase with different vocabulary is not caught. The stemming is crude and English only. Scores are the model's own and are compared across windows as given: the one live run gave every window nearly the same range (lowest 75 to 85, highest 90 to 95), which is no reason yet to rescale them. A better measure needs an embedding model or one more model request, and neither is approved. This is EDT-009.

## Coverage

Every window is read, including the last. The result reports the seconds read, any unread interval, and how many nominations and recommendations fall in each third of the source. Nothing forces a share per third: whether recommendations spread across a real podcast depends on the model and is unmeasured.

## Stages, cache and budgets

- A window's stage key covers the row fingerprint, the window's first and last row, the prompt version, the model name, the clip limits and the guidance. Change any of them and it is a new question. Otherwise the stored answer is reused.
- `max_requests` caps the requests of one run. Windows beyond it wait for the next run.
- A deferral from the quota ledger stops the run before the request is sent, keeps finished windows, and counts no failure.
- The provider caller reserves every request in the existing ledger before sending and records usage after. It makes no retry.

## Offline verification

213 of 213 backend tests pass, 22 of them new (`tests/test_highlights.py`).

`tests/highlights_offline_check.py` on the real English recording of 2 h 9 min (Whisper Small transcript, 22,095 measured words). The model was replaced by a rule: nominate what follows the first questions of each window, and also return six kinds of bad answer per window.

| Check | Result |
| --- | --- |
| Rows | 1,139 sentences from 2,474 segments in 0.04 s. All 22,095 words kept. Median 4.8 s |
| Rows ending on sentence punctuation | 94.1%. 67 rows were cut by the 20 s limit or lack a final mark |
| Windows | 5, of 1,277 to 1,798 s, overlapping by 171 to 180 s. Every row covered |
| Request size | 24,549 to 34,746 bytes of rows per window, 159,875 in all |
| Bad answers | 30 of 30 refused: reversed 5, no such row 5, not a row id 6, missing end 5, outside the window 4, too long 5 |
| Overlap duplicate | 1 produced by two windows, merged into one recommendation that names both |
| Recommendations | 5 of 5, 36.7 to 44.5 s, none overlapping |
| Starts on a measured sentence start | 5 of 5 |
| Ends on a measured sentence end | 5 of 5 |
| Spread | Nominations by third 7, 6, 7. Recommendations 1, 2, 2 |
| Editor format | The recommendations pass the existing timeline validator |
| Interrupted run | Budget of 2 requests: 2 windows read, 3 waiting, 3,408 to 7,744 s reported unread |
| Resumed run | Asked windows 2, 3 and 4 only. 0 repeated |
| Reuse | 0 requests, 0.04 s, identical result |
| Time and memory | 0.22 s for everything. 42 MiB |
| False likeness | 1,747 pairs of different 45 s passages of this single-subject recording: median 0.05, highest 0.32, none at the 0.45 threshold |

The spread row shows only that the pipeline does not favour the start. With a rule that fires in every window it could not show anything else.

## What is not verified

- **Editorial quality.** One model has chosen highlights once, on a court argument. No independent reviewer has judged them. Relevance, standalone sense and completeness are unmeasured.
- **Live provider behaviour beyond one run.** Five requests on one source. Row identifiers were kept in all of them and the length limit was not.
- **Distinctness against reviewer labels.** EDT-006 asks for that. No labels exist.
- **Podcasts.** The recording is a court argument. No podcast fixture exists (EVL-011).
- **Other languages.** Malayalam has no usable transcript yet (CAP-012). Text without punctuation falls back to pauses, tested on synthetic text only.
- **Studio.** The stage is reachable from the command line only (LFA-009).

## Reuse from AutoClip

Three ideas follow AutoClip at commit `be2b1bc` (MIT licence, [evaluation](AUTOCLIP_EVALUATION.md)): answers as row numbers, overlapping transcript windows with overlap merging, and clip edges on sentence boundaries. **No AutoClip code was copied**, so no licence notice is carried. The module's header credits the source. Clipr's version differs where Clipr has better data: rows are sentences cut from measured word times, so edges are measured instead of estimated inside a subtitle row, and a nomination outside the length limits is refused instead of stretched or merged.

AutoClip's speaker framing and two-line captions were not taken in this sprint. They belong to RFM-002 and CAP-003.

## First live run

December 6, 2026. Approved by the owner: at most five requests, one per window, text only, no retry.

**What this is.** A check of the machinery with a real model on a real long transcript. **What it is not.** The scores are the model's own and the notes on the clips are the developer's reading. Neither is an independent editorial review. The source is a court argument, so nothing here shows podcast readiness.

| Item | Measured |
| --- | --- |
| Source | US Supreme Court oral argument, 2 h 9 min, public domain. Whisper Small transcript, 1,139 rows, no speaker labels |
| Model | Gemini 3.1 Flash Lite on the `transcript` route |
| Requests | 5 sent, 5 answered, 0 retried, 0 failed. 0 YouTube seconds. No audio or video sent |
| Ledger | 79 calls, 377,062 input and 23,148 output tokens before. 84 calls, 427,500 and 25,113 after |
| Tokens | 50,438 input and 1,965 output in all. Per window 7,982 to 11,662 input and 376 to 401 output |
| Reservation | 167,060 bytes reserved against 50,438 tokens charged: 3.3 bytes per token, so the byte estimate reserves 3.3 times too much for English (LFA-004) |
| Latency | 2.4 to 5.0 s per request, 17.4 s in all |
| Pacing | The ledger's four requests a minute deferred the fifth window twice before it was sent. The deferred runs sent nothing and kept the four finished windows |
| Reuse | A second run made 0 requests, took 0.03 s and returned the same list |

### Row identifiers and refusals

| Check | Result |
| --- | --- |
| Nominations returned | 20, four per window as asked |
| Row references | 40 of 40 are existing rows inside the window shown, in order. No time, number or free text in place of an identifier |
| Refused | 13 of 20, every one for `longer than 60 s`: 64.7 to 185.6 s, median of all nominations 77.3 s |
| Accepted | 7 of 20, 34.6 to 59.2 s |
| Removed as a repeat | 1 of the 7, on an identical topic label |
| Recommended | 5 of 5 asked for, 35.0 to 57.8 s, none overlapping |

**The model does not keep the length limit.** The prompt states the limit and gives each row's start time, and 65% of nominations were still too long. In four of five windows the model's highest score went to a nomination that was refused, and one whole window (minutes 81 to 111) had nothing accepted. The refusal rule worked as designed: nothing was stretched or cut. The cost is that the recommended list is drawn from the model's shorter picks, not its best ones.

### Coverage and scores

- **Coverage.** All 7,744 s read, nothing unread. Nominations by third of the recording: accepted 3, 2, 2. Recommendations 2, 1, 2. The last recommended clip ends 6 s before the end of the recording.
- **Scores across windows.** Every score is between 75 and 95, and each window used nearly the same range, so the scores separate little. Refused nominations averaged 87.8 and accepted ones 85.4.
- **The one passage two windows both saw** (rows `r00716` to `r00731`, in the overlap) was scored 95 by one window and 90 by the other, with different titles and different topic labels. That is one pair, too few to call the scores consistent or not.

### Distinctness

- The one removal was a **false repeat in the developer's reading**. Two passages 30 minutes apart, one on which offices Section 3 covers and one on the balance of state and federal power, both got the label "Constitutional Law". An identical label counts as the same topic, so the lower-scored one was dropped. Their word likeness is low. Topic labels this broad should not decide alone. Recorded in EDT-009.
- Word likeness between the five recommended clips is 0.01 to 0.12, far below the 0.45 threshold. Clips 3 and 5 both concern whether the presidency falls under Section 3, argued by different speakers at different points. Whether that is a repeat is a reviewer's call.

### Boundaries

- All five recommended clips start at a measured sentence start and end at a measured sentence end.
- 66 of the 1,139 rows were cut by the 20 s limit. Two of the 20 nominations had an edge next to such a cut, and both were refused for length. No recommended clip starts or ends on a cut row. Two recommended clips contain a cut row in the middle, which changes nothing in the clip.
- **Measured against the sound** (`tests/cut_boundary_study.py`, no model run): none of the 10 cuts is inside a recognised word. Comparing the level in the 60 ms around each cut with the level of speech in the clip, all 5 ends and 3 of 5 starts are in quiet, at least 20 dB under the speech. Two starts are only 7 and 9 dB under it. One of them (clip 2) starts 0.10 s before its first word, on the tail of the previous speaker's last word: the lead of 0.15 s did not fit, the cut was put on the recogniser's end of that word, and the word in fact lasts about 80 ms longer. The other (clip 3, which the developer's reading called a crosstalk fragment) follows the previous speaker with no gap at all, so no quiet point exists. Five clips of one recording (AUD-002).
- **The start rule was then measured on every sentence start of the recording**, 1,138 of them (`python tests/cut_boundary_study.py --starts`). Never starting before the end of the sentence before, as until now: 585 starts in quiet, 302 within 10 dB of the speech level. Never starting before the middle of that gap: 625 in quiet, 268 within 10 dB. The second rule is adopted. Replayed on the saved live answers with no request: the same five clips and the same refusals, and clip 2 starts 50 ms later, at 11.8 dB under the speech instead of 6.8, which is better and still not quiet. Ends gained nothing from the same idea and are unchanged. Windows already stored keep the times they were given. One recording, one recogniser, a level threshold chosen by the developer.
- Sentence edges are not turn edges. The transcript has no speaker labels, and the developer's reading found one clip that starts on a fragment of crosstalk and one that ends before the answer to its questions. See the notes below.

### The five clips

Exported as audio (the source has no picture) to `storage/validation/highlights/review-pack/`, which is outside Git, with `review-pack.html` and `review-pack.md`: transcripts with a sentence of context either side, source times, durations, titles, the model's reasons and all 20 nominations with their outcomes.

| # | Source time | Length | Model score | Title | Developer's reading, not a review |
| --- | --- | --- | --- | --- | --- |
| 1 | 2:08:07 to 2:08:58 | 51.8 s | 90 | The chaos of retroactive disqualification | Strong ending. Opens in the middle of an argument and names cases and a counsel the listener has not met |
| 2 | 1:03:11 to 1:04:01 | 50.0 s | 88 | Defining Insurrection and Enforcement | A run of questions with a clear theme. Stops before the answer: the next sentence is "Your response to that?" |
| 3 | 29:44 to 30:36 | 52.0 s | 85 | Textualist Arguments for Presidential Disqualification | Opens on a crosstalk fragment. A long question and a one-line answer. The challenge that follows is left out |
| 4 | 1:51:55 to 1:52:52 | 57.8 s | 85 | What happens if the Supreme Court rules for Trump? | Question, answer and consequence. The most complete of the five |
| 5 | 0:28 to 1:03 | 35.0 s | 85 | Is the President an officer of the United States? | Self-contained statement of one argument. Opens with "The first reason is" |

Titles match their passages. Hook, context and payoff have not been rated by anyone independent.

**For the reviewer.** `review-pack/rating-sheet.json` is a blank form with the five clips in source order and no model score. Someone who did not build the clips listens to each one without the source and fills in, per clip: `worthPosting` and `firstThreeSeconds` from 1 to 5, `understoodAlone` and `finishedThought` as `yes` or `no`, and `sameTopicAs` with the number of another clip on the same topic or nothing. They put their name in `reviewer`. Then:

```
python -m engine.podcast_gates --result storage/validation/highlights/court-live.json --transcript storage/validation/transcription/results/court-argument-en.transcript.json --ratings storage/validation/highlights/review-pack/rating-sheet.json
```

reports each human gate of the release plan as met, not met or not measured. A gate stays not measured without a named reviewer or with any clip unanswered. Run on the blank sheet today it reports all five as not measured. Ratings on a court argument would test the method, not podcast readiness.

### What the run changes

1. **Length compliance is the first problem to solve** (new task EDT-010). Candidate fixes, none tried: show each row's duration and a running total, ask for a row count limit, or spend one more request asking the model to tighten an over-long pick. Each needs live requests to test, and those need approval.
2. **Topic labels are too coarse to remove a nomination alone** (EDT-009).
3. **Speaker turns matter for edges** (CAP-005). A sentence boundary inside a turn change still makes a ragged start.
4. **The byte reservation is 3.3 times the tokens charged** for English text (LFA-004).

### Replayed after the ranking changes

December 6, later the same day. The five saved answers were replayed through the changed ranking (EDT-009). **No request was made.**

| Check | First ranking | Changed ranking |
| --- | --- | --- |
| Removed as a repeat | 1, on the label "constitutional law" alone | 0 |
| Recommended | 5 | 5 |
| Change in the list | — | *The Purpose of the 14th Amendment* (59:54) is in. *Is the President an officer of the United States?* (0:28) is out: it shares the most wording with the other four, and the list prefers clips that differ |
| Word likeness between recommended clips | 0.01 to 0.12 | 0.01 to 0.11 |
| Different passages wrongly alike (1,747 pairs) | highest 0.32 | highest 0.36, none at the 0.45 threshold |
| Recommendations by third | 2, 1, 2 | 1, 2, 2 |

The review pack holds the first list. Both lists come from the same seven accepted nominations. Which is better is a reviewer's call and has not been judged.

## Second live run: length-aware wording

December 6, 2026, evening. Approved by the owner: at most five more text-only requests on the same transcript, model and windows, no retry, no YouTube time. Task EDT-010.

**What changed in the request.** Each row now carries its start and length in seconds and **the range of rows a moment starting there may end on**, worked out by the same arithmetic the resolver uses to accept or refuse (`end_range` and `edges` in `engine/highlights.py`). A line reads `r00023|412|9|r00024-r00027|text`. The instructions say an end row outside the range is thrown away, that the range is a limit and not a target, and that a row marked `none` cannot start a moment. Nothing else changed: answers are still row identifiers only, every time still comes from the rows, and a nomination outside the limits is still refused with its reason, never stretched or cut. `CLIPR_HIGHLIGHT_PROMPT=v2` selects it. The default wording is unchanged.

| Item | First wording | Length-aware wording |
| --- | --- | --- |
| Requests | 5 sent, 5 answered, 0 retried | 5 sent, 5 answered, 0 retried. 0 YouTube seconds |
| Ledger | 79 calls, 377,062 in, 23,148 out, to 84, 427,500, 25,113 | 84, 427,500, 25,113, to 89 calls, 495,198 in, 26,624 out |
| Tokens charged | 50,438 in, 1,965 out | 67,698 in, 1,511 out |
| Estimated before sending | about 50,000 in | about 56,000 in (bytes over 3.3). **Low by 17%**: lines of identifiers and numbers cost more tokens per byte than prose, 2.7 bytes per token here |
| Reserved | 167,060 | 76,308. Every window stayed under its reservation, the closest by 5% (15,798 of 16,644) |
| Latency | 2.4 to 5.0 s | 2.0 to 3.8 s |
| Nominations returned | 20 | 16 |
| Row references valid | 40 of 40 | 32 of 32 |
| **Accepted** | **7 of 20, 35%** | **9 of 16, 56%** |
| Refused | 13, all longer than 60 s (64.7 to 186.0 s) | 7: six longer than 60 s (65.1 to 93.9 s), one shorter than 15 s (9.7 s) |
| Median nominated length | 77.6 s | 55.9 s |
| Parts with nothing accepted | 1 of 5 (minutes 81 to 111) | 1 of 5, the same part |
| Parts whose highest score was refused | 4 of 5 | 3 of 5 |
| Recommended | 5, 49.9 to 57.8 s | 5, 35.0 to 59.5 s |
| Reuse | second run 0 requests | second run 0 requests, same list |

**The acceptance criterion of EDT-010 is not met.** It asks for at least 80% of nominations inside the limits; this run reached 56%. The wording helps and does not solve it: the model ended seven moments outside the range printed on the very row it started from. Over-long picks are now much closer to the limit, which suggests it reads the range as advice.

### Beyond the acceptance rate

These are mechanical measures and the developer's reading of the text. **Nobody independent has rated either list.**

- **Coverage.** Both runs read all 7,744 s. Accepted nominations by third of the recording: 3, 2, 2 before and 4, 2, 3 now. Recommended: 1, 2, 2 and 2, 1, 2. Minutes 81 to 111 gave nothing usable in either run: all three of its nominations were 80 to 94 s.
- **Diversity.** Word likeness between recommended clips is 0.01 to 0.11 before and 0.01 to 0.14 now, far under the 0.45 threshold in both. No nomination was removed as a repeat in either. Six of the 16 new nominations came back without a topic label, which the schema allows; ranking does not depend on it.
- **Sentence completeness.** All five clips of the first list end on sentence punctuation. Four of five of the new list do. The fifth (1:13:32 to 1:14:32, rows `r00654` to `r00656`) ends on "well certainly your honor the fact": that stretch of the transcript has no punctuation, so its rows are cut by the 20-second row limit and not at sentences, and the last row the range allowed ends mid-sentence. The model chose the longest end the range permitted, 59.5 s. **The range keeps a clip inside the length limit; it cannot make a row a sentence.** Both lists start every clip after sentence punctuation.
- **Relevance, in the developer's reading.** Two clips are in both lists (the closing warning at 2:08:07 and the "what happens next" exchange at 1:51:55, which the new run ends two sentences earlier, on the answer, leaving out a follow-up question). New in this list: a brisk exchange on whether the rule is "gerrymandered" (36:52, 40.9 s, question, denial and concession), and the long question about states disqualifying each other's candidates (1:13:32), which is a strong passage cut off before its answer. Gone: the run of rhetorical questions on defining insurrection, the textualist question that opened on crosstalk, and the passage on the purpose of the 14th Amendment. The first list's weakest opening is gone and the new list has one incomplete ending. Which list is better is a reviewer's call.
- **Fewer nominations.** The model returned 16 where it was asked for up to 20. One part returned two.

### Comparative review pack

`python -m engine.review_page` builds, in `storage/validation/highlights/review-v2/` (outside Git):

- `review.html`: the nine distinct clips recommended by either run, in source order, each with a player, source times, the transcript with a sentence of context, and rating controls. It shows no score, title, reason or rank and does not say which run chose a clip. Answers stay in the browser until "Download ratings" saves a sheet.
- `comparison.html` and `comparison.json`: for the developer and the owner. The table above, every nomination of both runs with its outcome, and the nine clips with the run that chose each.
- `rating-sheet.json`: the blank sheet.

A filled sheet is scored for one run at a time, since it holds clips of both:

```
python -m engine.podcast_gates --result storage/validation/highlights/court-live-v2.json --transcript storage/validation/transcription/results/court-argument-en.transcript.json --ratings rating-sheet-filled.json
```

The five clips exported after the first run are among the nine. The page was loaded in a headless browser and its script ran; the rating controls were not clicked through by a test.

### What this run changes

1. **Printing the allowed range is worth keeping but is not enough.** The untried next steps, each needing approval for live requests: ask for a start row and a number of rows instead of an end row; a second short request that asks the model to tighten each over-long pick; or a lower stated limit than the real one.
2. **Rows cut by the 20-second limit are not sentences** and can end a clip mid-thought when the transcript lacks punctuation. A range could leave out end rows that do not end a sentence. Not done: it changes what the model may choose and needs a live run to judge.
3. **The reservation of a token per 2.5 bytes held, narrowly.** Identifier-heavy rows cost a token per 2.7 bytes (LFA-004).

### Still open

A podcast source with reviewer labels (EVL-011). Independent ratings of the nine clips in the review pack. Length compliance of 80% (EDT-010). Malayalam.

## Constrained candidates

December 6, night. Built and measured offline. **No request was sent**, so nothing here says whether a model chooses well this way.

Both live runs asked the model to construct a range of rows, and it kept constructing ranges that were too long. With `CLIPR_HIGHLIGHT_PROMPT=v3` the model no longer constructs anything. Clipr builds the valid excerpts and the model picks one by name.

- **A candidate** is a run of whole rows lasting 15 to 60 s. It starts on a row that follows a sentence end (or opens the window) and ends on a row that ends a sentence. An ending on a question that is answered within one second is left out, so a clip does not stop on an unanswered question. A row that no such candidate would reach gets a fallback candidate, so every row stays in reach.
- **An identifier** is the start row and a count of following rows: `r00042+3` is rows 42 to 45. It is stable for a transcript, and the model can read its length off the line.
- **The request** prints each row once, `id|clock|+2 +4 +5|text`: the numbers are the endings on offer from that row, and `-` means no candidate starts there. The transcript text is not repeated per candidate.
- **The answer** names one `candidate` per nomination. Clipr checks the form, the window and that the candidate was offered, and takes the times from the rows. A candidate that was not offered is refused, never repaired.
- The v1 and v2 wordings and their answers are unchanged, and v1 stays the default.

### Measured on the court transcript

`python tests/highlight_candidate_study.py TRANSCRIPT.json [SAVED-ANSWERS.json ...]`. 1,139 rows, five windows.

| | Row range, v1 | Range printed, v2 | Candidates, v3 |
| --- | ---: | ---: | ---: |
| Choices open to the model | 9,213 valid ranges, unmarked | 9,213, as a first and last end row | 6,636 candidates from 1,080 start rows |
| Request size, five windows | 164,500 bytes | 184,364 bytes | 189,953 bytes |
| Input tokens | 50,438 charged | 67,698 charged | 70,400 to 82,600 estimated, not measured |
| Nominations inside the limits, live | 7 of 20 | 9 of 16 | not run |

- **Coverage:** no row and no second of speech is out of reach of a candidate.
- **Recall against what a model has already chosen:** all 16 valid nominations of the two live runs are offered exactly. Of the 20 refused ones, all 20 start on a row that has candidates and 19 contain a whole candidate.
- **Pruning was measured and rejected.** Keeping the three endings with the longest pause after them loses 6 of the 16 valid nominations. Keeping one ending loses 12 and leaves 356 s out of reach. So the only pruning is the sentence-end rules above. Without the open-question rule there would be 7,837 candidates with the same recall.
- **Cost:** 3% more bytes than the range wording. The token figure is a range because lines dense with numbers cost more tokens per byte: 2.7 bytes per token was charged for v2 and v3 may be nearer 2.3. At 2.3 the reservation of a token per 2.5 bytes would fall short, so a first live run should be watched for it (LFA-004).

### What is not known

Whether a model picks good moments from a list. Whether it favours the first or the longest ending. Whether rows that do not end in punctuation leave it too few endings on a transcript without punctuation. Each needs a live run.

## Proposed first live podcast experiment

Approved by the owner and run on December 6: [result](#first-live-podcast-experiment). The proposal as it stood:

| | |
| --- | --- |
| Source | NASA, Houston We Have a Podcast 418, the local transcript made on December 6 (`nasa-hwhap-418`), 65.6 min, 499 rows, three windows |
| Arm A | Constrained candidates (`v3`): three text requests. 72,023 bytes, 2,650 candidates from 478 start rows, every row in reach. Estimated 26,700 to 31,300 input tokens |
| Arm B, control | Range wording (`v2`) on the same windows: three text requests. 71,452 bytes. Estimated 26,500 input tokens |
| Total | Six text requests, no retry, no video, no audio and no YouTube time. Estimated 53,000 to 58,000 input tokens and under 4,000 output tokens (the earlier runs answered in about 300 tokens a request). Reservation in the ledger: 60,465 tokens |
| Provider cost | The free allowance of the configured Gemini text route. No paid service. Ledger before: 89 calls, 495,198 input and 26,624 output tokens |
| Measured afterwards | Share of nominations inside the limits (criterion 80%), valid identifiers, coverage of the three windows, clips ending mid-sentence against the draft sentence annotations, speaker-turn handling, and a blind review page of both arms for an independent reviewer |
| Excluded | The intro and outro music (89.7 to 112.6 s and 3,831.6 to 3,851.7 s). No recognised row overlaps either span |
| Not answered by it | Speaker framing: this is audio. Editorial quality, until someone independent rates the clips. Malayalam |

A cheaper form is Arm A alone: three requests and about 27,000 to 31,000 input tokens, at the price of no same-source control.

## First live podcast experiment

December 6, 2026, late. Approved by the owner: six text requests on the NASA episode 418 transcript, three per arm, no retry, no YouTube time. **Six were sent. Five were answered and one failed at the provider (503) and was not sent again.** Same model (`gemini-3.1-flash-lite`), transcript, three windows, instruction on what makes a moment, four nominations a window, and no output cap in either arm. The two music intervals were excluded in both arms (`--exclude`, or `excluded=` in `build`): no wording offers a moment that would run into one, and a nomination that does is refused.

Before sending: 5 of the day's 400 requests used, no cooldown, nothing in the last minute, and 75,336 tokens reserved against a minute budget of 200,000. Reservations are now set per wording: a token per 2.5 bytes for plain rows, 2.2 for the range wording and 1.8 for candidates.

### Technical compliance

| | Arm A · candidates (v3) | Arm B · row range (v2) |
| --- | ---: | ---: |
| Requests sent, answered | 3, 2 | 3, 3 |
| Nominations | 8 | 9 |
| Valid identifiers | 8 of 8, each one a candidate that was offered | 18 of 18 row ids |
| **Inside 15 to 60 s** | **8 of 8** | **0 of 9** |
| Nominated lengths | 31 to 55 s | 80 to 150 s |
| Usable recommendations | 5, with 3 more accepted | 0 |
| Start within 0.5 s of a sentence end of the official transcript | 7 of 8 | 7 of 9 |
| End within 0.5 s of one | 6 of 8 | 7 of 9 |
| Nominations by third of the recording | 3, 3, 2 | 2, 4, 3 |
| Unread | 3,415 to 3,923 s, the failed request | none |
| Word likeness between any two nominations, highest | 0.20 | 0.91: one passage nominated in both overlapping windows, merged by the ranking |
| Input and output tokens charged | 22,513 and 666 | 27,811 and 884 |
| Tokens reserved for the answered requests | 34,688 | 33,978 |
| Bytes per input token | 2.69 and 2.70 | 2.55, 2.53 and 2.72 |
| Seconds per request | 12.3, 6.7 (4.5 for the failed one) | 27.0, 2.2, 1.8 |

Ledger: 89 calls, 495,198 input and 26,624 output tokens before; 95 calls, 545,522 and 28,174 after. A second run of each arm from the store sent nothing.

- **Arm A meets the length criterion of EDT-010 on this source (100% against 80%), on two of three windows.** The third window is unread, so the arm is incomplete.
- **Arm B fails it completely.** With the allowed range printed on every row, the model still chose 8 to 17 rows where 4 to 7 fit.
- The candidate wording is not denser in tokens than the range wording, so its reservation of a token per 1.8 bytes held back half as much again as was charged. It is left as it is until more than two windows are measured.
- Every arm A ending was "+3" to "+6" and six of eight were "+4". The model did not pick the first or the shortest ending on offer (positions 2 of 5, 4 of 8, 4 of 5, 4 of 5, 3 of 3, 5 of 7, 6 of 7 and 5 of 5). Whether "+4" is a habit or a judgement cannot be told from eight picks.
- The sentence-end checks use the draft annotations, whose times are the recogniser's. The two arm A endings that miss are 7 and 11 s from a reference sentence end: the rows end on punctuation the recogniser wrote and the official transcript does not have.

### Editorial quality: not measured

**Nobody independent has heard these clips.** What follows is the developer's reading of the transcripts, kept apart from the measured table above, and it is not a rating.

- **The model's own unit of a complete thought on this recording is 80 to 150 s.** That is what arm B nominated nine times, each from the start of an answer to its conclusion. The guest speaks in long answers: 32 turns in 66 minutes.
- **Three arm A clips are the first 48 to 55 s of an arm B pick** (the purpose of the shuttle, the Challenger memory, the notes after Columbia). Arm A chose the same moments and had to stop early.
- **By the developer's reading five of the eight arm A clips stop before the payoff.** One ends on "And she told us what just happened", before the speaker says what had happened. One ends as a mechanism fails, before the three-person spacewalk that fixed it. One sets out three phases and ends inside the first. One is the host's scripted introduction. Three read as complete.
- So the candidate wording fixed compliance and may have moved the failure from "too long" to "cut short". Standalone comprehensibility, hook and payoff need the blind review below.
- Topics: the five arm A recommendations are on five different subjects by wording (likeness 0.02 to 0.10) and come from all three thirds.

Arm B's nominations replayed offline under other limits, with no request: 2 of 9 fit 90 s, 5 fit 120 s, 8 fit 150 s and 9 fit 180 s. **The limit was not changed.**

### Blind comparison pack

`storage/validation/highlights/review-nasa/review.html`, built by `python -m engine.review_page --shuffle 418` from the saved answers. 16 audio clips in a fixed random order: arm A's eight accepted nominations, and eight of arm B's nine with the limit lifted to 180 s **for this review only** (the ninth overlaps another). The page shows no run, wording, title, reason, rank or score. `arm-key.json` in the same folder says which arm chose each clip and is for the analysis afterwards. Click-tested: 16 players load and play, answers survive a reload, and the downloaded sheet is scored per arm by `engine.podcast_gates`. **No rating exists.**

The reviewer hears the lengths, so the comparison is not blind to length. It answers one question: whether listeners prefer the 31 to 55 s clips or the 80 to 150 s ones.

This is an audio benchmark. It says nothing about portrait framing or readiness for video podcasts.

### What this changes

1. Constrained candidates are the first wording to meet the length criterion. Keep it as the candidate for the default on the transcript route, after a complete run.
2. The open question has moved from compliance to **whether a 60 s limit suits long-answer podcasts**. That is for the reviewer and the owner, not for another wording.
3. Arm A's unread third needs one request to finish (11,084 bytes, about 4,100 input tokens). Not sent: it would have been a seventh request.
