# Autonomous session · December 6, 2026

The owner is away until 16:30 IST. This file is the running record of the session, updated after each task. New work stops at 15:40 and the session ends at 16:00.

Scope and limits for the session: no paid service, no new model download, no Gemini request beyond the five already approved and sent, no change to production duration limits, the held-out Malayalam vlog untouched, the live Studio left running.

## Current task

CAP-013: comparing recogniser settings on the music, silence and noise fixtures.

## Completed in this session

| Task | Result | Commit |
| --- | --- | --- |
| EDT-007, LFA-002 · first live highlight run | 5 of 5 approved requests sent and answered. Row identifiers kept in 40 of 40 references. 13 of 20 nominations refused for length. 5 clips exported with a review pack. [TRANSCRIPT_HIGHLIGHTS.md](TRANSCRIPT_HIGHLIGHTS.md#first-live-run) | `966190b` |
| CAP-012 · optimisation sprint | Finished in 60 of 90 minutes. Batches of 8, greedy, no timestamp tokens, two threads: 1.39 times real time (was 3.96), 8.4% character error (was 13.6%), English control unharmed. Word times faulty or too slow. **Not adopted.** The clips may be training data. [MULTILINGUAL_TRANSCRIPTION.md](MULTILINGUAL_TRANSCRIPTION.md#optimisation-sprint-result) | COMMIT2 |

## Partly completed: built and verified offline, acceptance criteria not fully met

| Task | What is done | What is not |
| --- | --- | --- |
| LFA-009 · Studio integration | Opt-in job from the project menu. Transcript and highlight stages through the worker and the stage store, stage progress, cancel, resume after a worker restart, deferral, reuse. Recommendations become ordinary candidates and were edited and exported in the sandbox. [STUDIO.md](STUDIO.md#highlights-from-the-transcript) | No live request from Studio. The running Studio does not have it until an approved restart. Sources over 60 minutes cannot be created in Studio |
| CAP-003 · caption screens | Generated cues cut into screens of at most two lines at clause boundaries, every word kept, user-edited captions untouched. 0 of 4,219 screens over two lines on the two-hour transcript, from 1,439 of 2,474 cues. [CAPTION_PIPELINE.md](CAPTION_PIPELINE.md#caption-screens) | Word error and cue offset against references. Width is an estimate. Malayalam checked by eye on one sentence |
| EDT-009 · ranking | A topic label alone no longer removes a nomination. Inflected words count as one. Window score ranges reported. Saved live answers replayed with no request: no false repeat | No reviewer labels, so distinctness is unjudged |
| EDT-010 · length limit (new) | Opt-in request wording that gives row lengths, `CLIPR_HIGHLIGHT_PROMPT=v2` | Not tried with a model: needs approval |
| EVL-011 · validation framework | `engine/podcast_gates.py`: measured gates from a result and transcript, and a blank reviewer sheet without model scores | Sources P1 to P6 not chosen |

Commit for all of the above: COMMIT2.

## Test results

| When | Suite | Result |
| --- | --- | --- |
| 13:28 | Backend, `python -m unittest discover -s tests` | 233 of 233 (213 before the session) |
| 13:32 | Browser regression, isolated sandbox, 8 suites | 136 of 136, with the new `transcript` suite of 6. Sandbox provider usage: none |
| 12:54 | TypeScript | no errors |

## Provider usage

| Point | Calls | Input tokens | Output tokens |
| --- | ---: | ---: | ---: |
| Before the live run | 79 | 377,062 | 23,148 |
| After the live run | 84 | 427,500 | 25,113 |

No request is planned for the rest of the session.

## Blockers

| Blocker | Affects |
| --- | --- |
| No podcast source with reviewer labels or independent ratings | Every editorial criterion of EDT-006, EDT-007, EDT-009, LFA-002 |
| A live test of the length-aware wording needs approval | EDT-010 |
| The live Studio must be restarted to carry the new route and caption screens, and a restart needs approval | LFA-009, CAP-003 in daily use |
| No unseen Malayalam recording with a reference, and no hand-timed Malayalam words | CAP-012 |
| No authorised video with two speakers on screen | RFM-002. Not started |

## Next action

Finish CAP-013, then final regression and report by 16:00.
