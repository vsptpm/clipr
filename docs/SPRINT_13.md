# Sprint 13 · MVP integration

December 10, 2026. Release target: Monday, December 14. The owner accepted the sprint 12 results and closed broad benchmarking. They approved the architecture in which Gemini nominates complete moments and local processing constructs valid clips. That approval does not authorise live Gemini experiments, and **no provider request was made in this sprint.** [Release-critical plan](RELEASE_CRITICAL_PLAN.md) · [Sprint 12](SPRINT_12.md) · [Roadmap](ROADMAP.md)

Every result below is offline verified, from unit tests, cached model answers or local runs. None is live verified or independently evaluated. Readings of clip quality are AI readings by the developer agent, not human ratings.

## Phase 1 · Checker calibration (EDT-018)

**Hard rejection.** `engine/moments.hard_checks` now rejects a clip only when it is invalid:
- no transcript rows;
- a row outside the transcript;
- impossible timestamps;
- overlapping or out-of-order cuts;
- a duration outside the limits;
- a source interval that was never read.

These checks run before any model verdict.

**Editorial review.** `moments.concerns` turns doubts into labelled concerns instead of rejections:
- uncertain standalone context;
- an unintroduced reference;
- a weak opening;
- a questionable (partial) payoff;
- possible topic drift;
- uncertain narrative completeness;
- a noisy, unpunctuated transcript;
- "not checked by a language model".

**Three outcomes.** `rank` returns three outcomes:
- **Recommended:** ranked.
- **Review:** valid but uncertain, at most twice the requested count, never ranked or scored.
- **Held back:** duplicates, or beyond the review limit.

The output also lists `rejected` (with reasons) and `refused` (could not be built). The shortfall sentence names all four groups.

**No invented verdicts.** Without a model, a clip gets no verdict. A clip that keeps a whole moment nominated by a language model is marked as such ("not re-checked"). Anything else is "not checked by a language model". Both go to review.

**Cached replay, English v2 (NASA 418).** 0 new calls, 50 reused. `storage/validation/sprint13/benchmark-calibrated.json`

| Arm | Recommended | Review | Rejected | Held back | Refused |
| --- | ---: | ---: | ---: | ---: | ---: |
| Local model | 2 | 10 | 0 | 10 | 6 |
| No model | 0 | 10 (all "not checked by a language model") | 0 | 13 | 5 |

None of the 22 constructed clips was invalid. The 20 held back in sprint 12 were editorial doubts. Ten of them now reach the owner, labelled, instead of disappearing.

**Blind review page.** `engine/moments_review.py` writes `review.html`, `rating-sheet.json` and `key.json` for the 22 candidates. They are in shuffled order with no title, rank, model or checker decision. Each candidate shows two sentences of greyed context on either side.
- **Ratings:** worth posting 1–5, understandable yes/no, finished thought yes/no, and a note.
- **Submit:** downloads `ratings.json`, then reveals the decisions.
- **Blindness:** honour-system only. The key is base64 inside the page.
- **Location:** `storage/validation/sprint13/blind-review/`, outside Git.
- **Audio:** none. The NASA 418 audio is not on this Mac (EVL-016). The submit flow has not been clicked through in a browser.

## Phase 2 · Nominations across the whole timeline (EVD-031, completed offline)

`engine/visual_events.nominate` was rewritten:
- It divides the source into `limit` equal stretches and takes the best window from each, filling from the least-covered stretches.
- Fields that 70% or more of the windows share (saturated interest, saturated "no change") no longer score.
- Novelty is measured from named objects and activity against both neighbours.
- A window needs an event or a real change to be nominated.

On the cached Paalukachal surveys, both models now nominate 4, 4 and 4 windows across the thirds of the source. Before the rewrite it was 12, 0 and 0. The boil-over window is still not nominated, and nothing was tuned to it. Gemma's picks include "pouring milk" at 664 s, and a hallucination, "Horse gets haircut". Local vision stays out of production (EVD-030).

Speech-independent clips in Studio (EVD-029) were not wired up this sprint. `evidence.to_clip` exists, but neither Studio route (Gemini video events checked locally, or owner marking) is built.

## Phase 3 · Hybrid Studio workflow (EDT-019)

**The option.** The transcript-highlight job takes a new opt-in option, `buildClips`, which is off by default. After the selector (Gemini with consent, the local selector, or the rules) finishes, the worker runs `engine.moments` on that job's nominations:
- **Policy:** podcast or vlog, from the content category, otherwise from the language.
- **Duration:** the job's limits, with 90 s podcast stories when the 90 s story budget is chosen.
- **Model:** the local model checks clips only for English when it is ready. Otherwise construction runs with no model and labels its output.
- **Job handling:** it runs as a stage-store run with progress ("Clip building"), and cancel is honoured.

**Results in Studio.** Recommended and review clips are stored as candidates and stories. They carry `editorialStatus`, `editorialConcerns`, `generationOrigin` = local construction, and transcript grounding.

**Interface.** Studio adds three things:
- a "Build complete clips locally" checkbox;
- a "Highlights without AI (offline)" action, which uses the rules selector in any language;
- "Needs review" and "Built locally" badges with an "Uncertain: …" line. Review clips sort last.

**Provider consent.** Nothing switches to an external provider silently. The Gemini consent and readiness gates are unchanged, and the local and rule routes never call Gemini.

**Tests.** `tests/test_studio_local_selector.py` StudioConstructionTests: rule nominations are built locally and listed with their status, and construction is off unless asked.

## Phase 4 · Malayalam on Paalukachal

Paalukachal went through the offline route: the rules selector, then local construction under the vlog policy with no model. `storage/validation/sprint13/malayalam/`
- **Built:** 8 stories of 50–59 s, all in **review**. Each is labelled "not checked by a language model", "questionable payoff (partial)" and "noisy transcript".
- **Rejected:** none. A noisy transcript alone does not reject a moment.
- **Refused:** 2 nominations that could not fit 60 s without cuts shorter than a sentence.

This is what an offline Malayalam run can honestly give: grounded, captionable candidates the owner must judge (EDT-020). The Gemini route for Malayalam is unchanged and was not run.

**Reference transcription page.** `python tests/reference_transcript.py page` writes `transcribe.html` beside the three excerpts. It has three audio players and Malayalam text boxes, and the owner can start from the recogniser's draft. It saves `reference.txt` in the format the scorer reads. Written to `storage/validation/reference/vlog-730ee996/` (CAP-012).

## Phase 5 · Studio usability

All the workflow steps exist in Studio:
- paste a URL;
- spoken language;
- content category;
- resolution (480, 720 or 1080p, with the owner's 480p kept);
- clip count and duration;
- analysis mode (Gemini, local, or the new offline rules action);
- build clips;
- progress per stage, cancel and retry;
- provider-failure messages (PRV-010);
- a fewer-clips summary.

Nothing else was redesigned.

## Verification

| Check | Result |
| --- | --- |
| Backend unit tests | 436 of 436 pass |
| `npx tsc --noEmit` | clean |
| Browser regression (sandbox) | 156 of 156 checks: provider 6, download 3, language 4, smoke 6, timeline 14, shortcuts 29, captions 11, workspace 26, export 13, transcript 11, history 33 (history hung once in its caption-edits test with no step timeout, was stopped after 921 s and passed 33/33 alone in 49.6 s; TST-010) |
| Provider usage | none; no Gemini request, no YouTube seconds |
| Live Studio | not restarted. Sprint 13 code is not live |

## Release blockers

1. **EVL-016.** Owner ratings of the 22 candidates (EDT-018) need the NASA 418 audio on this Mac, or approval to fetch the public-domain episode.
2. **EDT-019 live.** The hybrid route has not run with Gemini. One normal Studio run needs owner approval. See the [release-critical plan](RELEASE_CRITICAL_PLAN.md#next-gemini-approval-needed).
3. **Studio restart.** Sprint 13 code reaches the live Studio only after an approved idle restart.
4. **Defaults.** Making `buildClips` the default is the owner's decision.
5. **CAP-012.** The owner's three Malayalam reference excerpts are still needed.
6. **EVD-029.** Silent visual clips in Studio are not built.
