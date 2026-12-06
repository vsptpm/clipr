# Transcript-grounded highlights

December 6, 2026. Tasks EDT-006, EDT-007 and LFA-002. Baseline `188328d`.

`engine/highlights.py` recommends highlights for a long source from its whole-source transcript. **It is opt-in and verified offline only.** No model has been asked anything through it: every answer in the checks below came from saved or rule-made answers, which test the machinery and are not evidence of editorial quality. Analysis, Studio, export and the 60-minute limits are unchanged.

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

`--plan-only` prints the windows and request sizes and contacts nobody. `--answers` replays saved answers. `--live` sends windows to the configured provider and refuses to run without `--confirm-provider-requests N`, the number of requests approved for that run. It has not been used.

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

Its edges get a little air: up to 0.15 s before the first word and 0.25 s after the last, never reaching into the neighbouring sentence. The clip length limits are the caller's, 15 to 60 s by default, the same values Studio uses.

## Ranking and distinctness

1. Nominations that overlap in source time by more than half the shorter one are merged. The better score stays, and it records every window that reported it.
2. Two nominations in different places that say the same thing are kept once. Likeness is the largest of: the cosine of their word weights (words that occur in most sentences of this transcript weigh almost nothing), an identical topic label from the model, and shared title words. At 0.45 or more they are the same topic.
3. The list is filled best first, with a penalty for likeness to what is already chosen.

When fewer highlights are returned than asked for, the result says why: parts not read, nominations refused by reason, and repeats removed.

**Limits of this ranking.** Likeness is measured from words, so a paraphrase with different vocabulary is not caught. The model's topic label helps when it is consistent. Scores are the model's own and are compared across windows as given. A better measure needs an embedding model or one more model request, and neither is approved. This is EDT-009.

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

- **Editorial quality.** No model has chosen a highlight. Relevance, standalone sense and completeness are unmeasured.
- **Live provider behaviour.** Whether the model keeps to row identifiers, the limits and the requested number.
- **Distinctness against reviewer labels.** EDT-006 asks for that. No labels exist.
- **Podcasts.** The recording is a court argument. No podcast fixture exists (EVL-011).
- **Other languages.** Malayalam has no usable transcript yet (CAP-012). Text without punctuation falls back to pauses, tested on synthetic text only.
- **Studio.** The stage is reachable from the command line only (LFA-009).

## Reuse from AutoClip

Three ideas follow AutoClip at commit `be2b1bc` (MIT licence, [evaluation](AUTOCLIP_EVALUATION.md)): answers as row numbers, overlapping transcript windows with overlap merging, and clip edges on sentence boundaries. **No AutoClip code was copied**, so no licence notice is carried. The module's header credits the source. Clipr's version differs where Clipr has better data: rows are sentences cut from measured word times, so edges are measured instead of estimated inside a subtitle row, and a nomination outside the length limits is refused instead of stretched or merged.

AutoClip's speaker framing and two-line captions were not taken in this sprint. They belong to RFM-002 and CAP-003.

## Proposed first live experiment

**Not run. Needs approval.**

| Item | Proposal |
| --- | --- |
| Source | The 2 h 9 min court argument, public domain, already transcribed. No media is sent: text only |
| Requests | 5, one per window, on the `transcript` route (Gemini 3.1 Flash Lite passed the JSON probe) |
| Estimated input | About 170,000 bytes reserved, roughly 40,000 to 45,000 tokens (an estimate: bytes over four) |
| Estimated output | Under 3,000 tokens |
| YouTube seconds | 0 |
| Time | About two minutes: the project allowance admits four requests a minute |
| Stop rule | `--confirm-provider-requests 5`. No retry. A failed window is reported, not repeated |

What it would measure:

1. Whether every answer keeps to row identifiers, and how many nominations are refused by reason.
2. Whether recommendations come from the whole recording or cluster early.
3. Length compliance, and any shortfall with its causes.
4. Tokens charged against the byte reservation, which also informs LFA-004.
5. A first look at relevance, by the owner reading five titles and transcripts. That is one person's reading, not a release gate.

It is a weak editorial test: a court argument is not a podcast and has no reviewer labels. Its value is in the mechanics. A real podcast source from the owner would make the fifth point meaningful.
