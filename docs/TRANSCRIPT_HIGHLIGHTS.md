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

### Still open

A podcast source with reviewer labels (EVL-011). Independent ratings of these five clips. Any second run. Malayalam.
