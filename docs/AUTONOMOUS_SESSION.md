# Autonomous session · December 6, 2026

The owner is away until 16:30 IST. This file is the running record of the session, updated after each task. New work stops at 15:40 and the session ends at 16:00.

Scope and limits for the session: no paid service, no new model download, no Gemini request beyond the five already approved and sent, no change to production duration limits, the held-out Malayalam vlog untouched, the live Studio left running.

## Current task

Session closed after the final regression. Nothing is running except the live Studio.

## Completed in this session

| Task | Result | Commit |
| --- | --- | --- |
| EDT-007, LFA-002 · first live highlight run | 5 of 5 approved requests sent and answered. Row identifiers kept in 40 of 40 references. 13 of 20 nominations refused for length. 5 clips exported with a review pack. [TRANSCRIPT_HIGHLIGHTS.md](TRANSCRIPT_HIGHLIGHTS.md#first-live-run) | `966190b` |
| CAP-012 · optimisation sprint | Finished in 60 of 90 minutes. Batches of 8, greedy, no timestamp tokens, two threads: 1.39 times real time (was 3.96), 8.4% character error (was 13.6%), English control unharmed. Word times faulty or too slow. **Not adopted.** The clips may be training data. [MULTILINGUAL_TRANSCRIPTION.md](MULTILINGUAL_TRANSCRIPTION.md#optimisation-sprint-result) | `9a4de47` |
| CAP-013 · invented words where nobody speaks | A voice filter that skips only gaps of five seconds or more: 38 invented words before on the music, silence and noise fixtures, 0 after. English word error 7.2% to 5.6% (narration), 19.1% to 18.6% (read), 34.1% to 34.5% (meeting). The library's default filter and a short-segment rule were measured and rejected: they lost real words in the meeting. [MULTILINGUAL_TRANSCRIPTION.md](MULTILINGUAL_TRANSCRIPTION.md#no-speech) | `b00b544` |
| CAP-008 · exports without captions | Studio is told where export captions will come from and says in the preview and the export confirmation when there will be none, and why. English uses the installed model by default. Checked in the browser suite | `b00b544` |

## Partly completed: built and verified offline, acceptance criteria not fully met

| Task | What is done | What is not |
| --- | --- | --- |
| LFA-009 · Studio integration | Opt-in job from the project menu. Transcript and highlight stages through the worker and the stage store, stage progress, cancel, resume after a worker restart, deferral, reuse. Recommendations become ordinary candidates and were edited and exported in the sandbox. [STUDIO.md](STUDIO.md#highlights-from-the-transcript) | No live request from Studio. The running Studio does not have it until an approved restart. Sources over 60 minutes cannot be created in Studio |
| CAP-003 · caption screens | Generated cues cut into screens of at most two lines at clause boundaries, every word kept, user-edited captions untouched. 0 of 4,219 screens over two lines on the two-hour transcript, from 1,439 of 2,474 cues. [CAPTION_PIPELINE.md](CAPTION_PIPELINE.md#caption-screens) | Word error and cue offset against references. Width is an estimate. Malayalam checked by eye on one sentence. Later: recognised word times kept and split sentences rejoined, checked on one real export (`b00b544`). Then a 0.7 s minimum hold and two fixes for degenerate word times: 78 screens end on a dangling word against 257 as recognised, no overlap (`60e718c`) |
| EDT-009 · ranking | A topic label alone no longer removes a nomination. Inflected words count as one. Window score ranges reported. Saved live answers replayed with no request: no false repeat | No reviewer labels, so distinctness is unjudged |
| EDT-010 · length limit (new) | Opt-in request wording that gives row lengths, `CLIPR_HIGHLIGHT_PROMPT=v2` | Not tried with a model: needs approval |
| EVL-011 · validation framework | `engine/podcast_gates.py`: measured gates from a result and transcript, a blank reviewer sheet without model scores, and (later, `abe6dca`) the human gates reported from a sheet a named reviewer filled in | Sources P1 to P6 not chosen |
| LFA-004 · reservation | The highlight request reserves tokens from the measured 3.3 bytes per token, with margin | Not a token count. Malayalam and video windows unmeasured |
| AUD-002 · cuts between words | Measured on the five live clips against the sound: no cut inside a recognised word, all 5 ends and 3 of 5 starts in quiet | Two starts are not in quiet. Then on all 1,138 sentence starts: a clip now never starts before the middle of the gap to the sentence before, 625 starts in quiet against 585 (`e0b654f`). One recording, recogniser word times, no hand-aligned transcript |
| AUD-003 · loudness and peaks | Measured: an engine export is -13.6 LUFS and -0.3 dBFS true peak without normalising, and -16.7 LUFS and -2.1 dBFS with the engine's existing option, inside the release gate | Studio does not normalise, and turning it on changes every export: left for the owner. Two joins of one story measured with no click-sized step; no listening review |

Commits: `9a4de47` for the first five rows, `b00b544` for LFA-004 and the later caption work, `60e718c` for the caption hold, `abe6dca` for the reviewer sheet, `a2bf19f` and `e0b654f` for AUD-002, `9eab5f9` and `ff026a1` for AUD-003. All pushed to `main`.

## Test results

| When | Suite | Result |
| --- | --- | --- |
| 13:28 | Backend, `python -m unittest discover -s tests` | 233 of 233 (213 before the session) |
| 13:32 | Browser regression, isolated sandbox, 8 suites | 136 of 136, with the new `transcript` suite of 6. Sandbox provider usage: none |
| 12:54 | TypeScript | no errors |
| 14:14 | Backend, after CAP-013, CAP-008, LFA-004 and word times | 239 of 239 |
| 14:19 | Backend, after the caption hold and the two screen-time fixes | 241 of 241 |
| 14:12 | Browser regression, isolated sandbox, 8 suites, on the final code | 137 of 137, with a new check of the no-caption notice. Sandbox provider usage: none |
| 13:43 | TypeScript | no errors |
| 14:03 | Real export of one 38 s English clip with locally recognised captions, fresh cache | 11 screens of at most two lines, 66 words with measured times. The first attempt failed on NumPy times from the voice filter; fixed |
| 14:45 | Regression on the committed code: backend, TypeScript, browser suite, and the same real export on a fresh cache | 241 of 241. No errors. 137 of 137, sandbox provider usage none. 11 screens of at most two lines, no overlap, every word timed |
| 14:48 | Backend, after the reviewer-sheet scoring (no engine, Studio or web code touched) | 242 of 242 |
| 14:58 | Backend and browser regression after the start rule | 243 of 243. 137 of 137, sandbox provider usage none |

## Provider usage

| Point | Calls | Input tokens | Output tokens |
| --- | ---: | ---: | ---: |
| Before the live run | 79 | 377,062 | 23,148 |
| After the live run | 84 | 427,500 | 25,113 |

Read again at 14:44: 84 calls, 427,500 input and 25,113 output tokens. No request was made after the five approved ones.

## Blockers

| Blocker | Affects |
| --- | --- |
| No podcast source with reviewer labels or independent ratings | Every editorial criterion of EDT-006, EDT-007, EDT-009, LFA-002 |
| A live test of the length-aware wording needs approval | EDT-010 |
| Whether Studio should normalise loudness on every export is the owner's decision | AUD-003 |
| The live Studio must be restarted to carry the transcript route, the no-caption notice and the default English speech model (API, worker and web changes), and a restart needs approval. Engine changes (caption screens, voice filter, recognised word times) are on disk and each job starts a fresh engine process, so they should apply to the next live export; this follows from the design and was not tried on the live Studio | LFA-009, CAP-008 in daily use |
| The Malayalam fine-tune was not measured with the voice filter: a check on six clips was stopped after 19 minutes without a result | CAP-012, CAP-013 limits |
| No unseen Malayalam recording with a reference, and no hand-timed Malayalam words | CAP-012 |
| No authorised video with two speakers on screen | RFM-002. Not started |

## Next action

For the owner, in order: approve a live test of the length-aware wording (EDT-010, five text requests); approve a restart of the live Studio so it carries the transcript route, the no-caption notice and the default English speech model; decide whether Studio normalises loudness on every export (AUD-003); name a reviewer for the five exported clips and fill `review-pack/rating-sheet.json`; supply a podcast with reviewer labels (EVL-011) and an unseen Malayalam recording with a reference (CAP-012).

## After this session

The owner approved the first three items the same evening. The results are in [WORK_LOG.md](WORK_LOG.md) under "Evening sprint" and in [PROJECT_STATUS.md](PROJECT_STATUS.md).
