# Sprint 24 — English smart offline support

December 11, 2026. Tasks: EVL-020, EDT-034, UIX-038, UIX-039, UIX-040, UIX-041 (M0, UIX-041 M1). New: EVL-022, EDT-035, UIX-042.

No Gemini request, no new model, no new dependency, no restart of the live Studio (still on `52c19a7`). Provider usage before and after: none made by this sprint. Sandbox provider usage in the browser suite: `[]`, 0 YouTube seconds.

## EVL-020 closed: owner approvals on the unseen Kochi vlog

- **Decisions:** the owner approved both smart offline clips through normal Studio use. The database shows:
  - `15f774e4…`: 38.79–91.3 s, approved, bounds unchanged, not exported;
  - `570bbec5…`: 151.138–182.908 s, approved, bounds unchanged, not exported.
- **Excluded:** the earlier English-language analysis clip (`96ebfa84…`, 19.5–48 s, pending) is not counted.
- **Result: 2 of 2 approved.** Two clips on one 5-minute vlog is a small sample, so it supports no reliability claim about smart offline. It is one unseen-source observation, recorded as such.
- **Unmeasured:** no owner rating of hook, context or ending was collected, by design (no review pack). EDT-029 and EDT-033 still lack comparison with owner ratings on an unseen source.

## EDT-034: English rules for endings and context

### Design

- **Separate module:** the English rules live in `engine/editorial_english.py`. Shared candidate fusion and ranking are unchanged: hook scoring, payoff, boundary refinement, gates and ranking.
- **Language dispatch:**
  - `candidate_fusion.rules_for(transcript)` returns the English rules when the requested language is English; Malayalam and mixed get none.
  - The English phrase list carries its rules, and `editorial_refine.ending` and `editorial_refine.context` hand off to them.
  - Malayalam keeps a plain list and its original code path.
- **Phrases:** cut from Whisper's word timings, already produced by the existing English transcription, at pauses of 0.6 s or more and after `.`, `?` or `!`.
- **Endings:**
  - **Complete:** a sentence end followed by a settled pause (0.5 s or more), sound in the gap, a heard reaction or a long break. Answers and reactions also count as closing forms.
  - **Incomplete:** a comma, a dangling word ("and", "the", "because"…), or speech that runs on within 0.25 s of the full stop.
  - **Pause alone:** a pause without a sentence end never counts as finished, the same rule as Malayalam ("silence alone is never a completed thought").
- **Context:**
  - **Severe:** a dependent first word, a start mid-sentence, or two or more phrases about the show itself (credits, ratings, contact details, intro and outro, interview pleasantries; `show-housekeeping`).
  - **Mild:** connectives, references, an early pile-up of references, starting mid-flow, continuing the earlier topic.
- **Studio:** `SMART_LANGUAGES` now includes `en`. Captions for smart offline clips come from the same language-aware phrases. Hindi and other languages are still refused, with the language named (UIX-040). Smart offline stays opt-in; density-v1 stays the default.

### Validation on existing authorised English material

**Source:** NASA *Houston We Have a Podcast* 418 (public domain fixture, 65.6 min, host and guest; MP3 hash verified, unchanged).

**Preparation:**
- The probe only reads MOV containers, so the audio was copied into a MOV without re-encoding (`-c:a copy`).
- New local Whisper transcript: 634 segments, all with word timings, 90 % coverage, 664.7 s wall time, 1.78 GB peak.

**Results** (frozen run through `nasa_run.py`, 60 s maximum):

| Rules | Stories | Pass the gates | Recommended | By third |
| --- | ---: | ---: | ---: | --- |
| Malayalam (before) | 54 | 0 | 0 | 0 / 0 / 0 |
| English | 55 | 22 | 5 | 1 / 3 / 1 |

The five English picks:

| Rank | Span | Opening, ending | Context |
| --- | --- | --- | --- |
| 1 | 2242.6–2274.6 s | "What was I doing during the mission?" … "…that day's mission management team meeting." | pass |
| 2 | 2548.8–2570.4 s | "If you remember when, when I first got hired…" … "Well, in 2003, Rick was the division chief." | pass |
| 3 | 2337.7–2366.3 s | "And I remember having discussions…" … "…about 500 miles an hour relative to the orbiter." | concern: starts on a connective |
| 4 | 142.9–175.7 s | "Born and raised in Philadelphia…" … "That's what I do for fun now, since I can't mountain climb." | pass |
| 5 | 3567.7–3615.5 s | The host's last question and the guest's answer about lessons learned | pass |

- **Timing:** fusion with audio evidence took 14.6 s (audio reactions 12.2 s).
- **Development only:** the first English run picked the closing credits and the show intro, and then the greeting and closing thanks. The `show-housekeeping` cue and its phrase list were added in response. They were tuned on this episode, so this run is development evidence, not an unseen evaluation.
- **No human ratings:** nobody has rated these picks.
  - My reading of pick 2 is that it ends on a setup ("in 2003, Rick was the division chief" introduces what follows), so the sentence is finished but the thought is not. Recorded as EDT-035; it is not a rating.
  - Owner-rated English validation on an unseen podcast is EVL-022.
- **Fewer clips over forced ones:** 33 of 55 stories fail the gates, and fusion returns only what passes.

### Malayalam preserved

- **Kochi vlog:** re-running the frozen EVL-020 script after the change gives `density-v1`, `editorial-v1`, `fusion-60` and `fusion-90` identical to the saved run, apart from run IDs and timings. No `editorialRules` field is added for Malayalam, and the source hash is unchanged.
- **Unit tests:** a unit test checks that Malayalam fusion output has no English rules attached.

## Language usability (UIX-038 to UIX-041)

Built in commit `f93b6f9`; sandbox verified, not live.

- **UIX-038, suggestion:**
  - `/api/youtube/metadata` returns `languageSuggestion` (language, reasons) from language evidence already saved from an earlier download of the same video. It never reads the title and makes no new request.
  - The form shows the suggestion with a one-click Use button; an explicit choice is never replaced.
  - **Limit (UIX-042):** a video never downloaded before gets no suggestion at creation. It gets the conflict banner after download instead. Suggesting before download would need a new metadata request, which needs a decision.
- **UIX-039, conflict banner:** a prominent banner above the project tabs, on every tab, names the chosen language, the evidenced one and the evidence, and links to the language control. Nothing changes until the owner acts.
- **UIX-040, tooltip:** the disabled smart offline button and the API refusal both say "This project's spoken language is set to X", list the supported languages, and point to Source assets › Change language. The supported list comes from the API.
- **UIX-041, remembered language:** the creation form starts on the last language the owner chose, saved in the browser. On first use it starts on English. A per-project choice stays explicit.

## Verification

| Check | Result | Evidence |
| --- | --- | --- |
| Unit tests | 590 of 590 | `storage/validation/sprint24/unit.log` |
| TypeScript | clean | `npx tsc --noEmit` |
| Browser regression | 189 of 189; sandbox provider usage `[]`, 0 YouTube seconds | `storage/validation/sprint24/browser.log` |
| English rules | 14 new tests | `tests/test_editorial_english.py` |
| Studio English smart offline | new test: English project completes with smart-offline clips and captions; Hindi refused | `tests/test_studio_local_selector.py` |
| Browser | English offered, Hindi refused with the language named | `tests/browser/language.mjs` |
| Malayalam unchanged | Kochi frozen run identical apart from run IDs and timings | this document |

## Not done

- **Not live:** the live Studio still runs `52c19a7` and offers smart offline for Malayalam and mixed only. Activating English smart offline and UIX-038–041 needs an approved restart.
- **No owner-rated English clips yet** (EVL-022).

## Next

The rollout decision for this build. After that: EVL-022 (owner feedback on English smart offline through normal use, on an English podcast not used in development).
