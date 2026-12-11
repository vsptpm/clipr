# Sprint 24 — English smart offline support

December 11, 2026. Tasks: EVL-020, EDT-034, UIX-038, UIX-039, UIX-040, UIX-041 (M0, UIX-041 M1). New: EVL-022, EDT-035, UIX-042, and at the rollout EDT-036 and LFA-014.

No Gemini request, no new model, no new dependency. The live Studio was restarted onto `dc15cbc` only after the owner approved it (see Rollout). Provider usage before and after: none made by this sprint. Sandbox provider usage in the browser suite: `[]`, 0 YouTube seconds.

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

## Rollout, December 11 (owner approved): the live Studio runs `dc15cbc`

The owner accepted the sprint 24 results and approved one idle restart. Evidence: `storage/validation/sprint24/restart-dc15cbc/`.

**Preservation:**
- **Queue:** idle before the stop (`studio.backup check`).
- **Snapshots:**
  - database snapshot before the stop (integrity ok);
  - SHA-256 list of every Studio file (133);
  - all 34 clip rows saved.
- **Stop:** graceful ("Clipr Studio stopped"), no process left, ports free.
- **Backup after shutdown:** `studio-after-shutdown.sqlite3`, integrity ok, identical to the pre-stop snapshot (10 tables).
- **After the start on `dc15cbc`:**
  - the database is unchanged against the snapshot (10 tables) and the integrity check is ok;
  - the 34 clip rows are identical;
  - 129 of 133 files are identical, and the 4 that changed are Studio's own logs (api, build, web, worker).
- **Provider usage:** none since the restart. The ledger has 20 calls before and after; the last one is from 13:52, before the 14:37 stop.

**Live checks** (`live-check.mjs`, `live-check-2.mjs`; screenshots alongside):

| Check | Result |
| --- | --- |
| English smart offline (EDT-034) | Labelled check project `792ad1c8…` "[Sprint 24 live check] English smart offline (NASA HWHAP 418 subtitles, first 3590 s)", made from a copy of the NASA subtitle file (first 3590 s, 455 cues; the original is untouched). The run went from the menu through the confirmation and **completed: 5 of 5 recommended, 53 stories, 50 pass**. Every clip is labelled `smart-offline`, has captions and lasts 60 s or less. No provider. |
| Hindi refused, language named (UIX-040) | The same project, created as Hindi: button disabled; the tooltip and the API's 409 both say "This project's spoken language is set to Hindi … Source assets › Change language". Corrected to English through the existing control, after which it was offered. |
| Existing projects | Kochi (Malayalam) offered; NASA internal evaluation (English) now offered; nothing run on them. |
| Smart offline stays opt-in | Separate menu item behind a confirmation; density-v1 is still the default offline picker. |
| Remembered language (UIX-041) | Fresh browser profile: the form starts on English; after choosing Malayalam it starts on Malayalam with "Starts on your last chosen language". |
| Suggestion (UIX-038) | Entering the Kochi URL in the form (the page's existing oEmbed preflight, one lookup) shows "Suggested: Malayalam, from YouTube metadata saved by an earlier download of this video: uploader declared ml; YouTube original-language captions in ml. The title is not used." The choice stayed on English: no override. |
| Conflict banner (UIX-039) | Live in the build, but **not exercised on live data**: no live project currently has a language conflict, and one can only appear from a downloaded source. No data was edited to stage one. Sandbox verified (browser `language`). |

**Finding: subtitle files are judged far more leniently (EDT-036, new).**
- **The gap:** with the uploaded subtitle file, 50 of 53 stories pass. With the word-timed Whisper transcript of the same podcast, 22 of 55 pass.
- **Introductions picked:** two of the five live picks are the episode introduction (19.7–51.3 s) and the guest introduction (51.2–70.5 s). They are adjacent and overlap by 0.1 s.
- **Cause not established.** What I observed:
  - 441 of 455 cues end on `.`, `?` or `!`, so nearly every cue boundary is a sentence end;
  - a subtitles-only project has no audio evidence.
- **Not tuned:** following the owner's decision, there will be no further tuning against NASA HWHAP 418.
- **Owner path unaffected:** EVL-022 should use the normal download-and-transcribe path (word timings), which the sandbox measured.
- **Check project:** its 5 clips are pending. It is a check, not an evaluation, and can be deleted.

## Owner decisions, December 11

- **Results:** sprint 24 results accepted; restart approved and done.
- **UIX-042 approved, not yet built:** one metadata lookup per new URL for an early language suggestion, cached, debounced and deduplicated, and reused during download where possible. An explicit language choice is never overridden. To be built after acceptance testing.
- **English transcription speed** is a post-MVP optimisation priority (LFA-014, new, M2). For reference, local Whisper took 664.7 s for 65.6 min (about 5.9 times faster than real time) with 1.78 GB.
- **EDT-035** stays pending.
- **No further tuning against NASA HWHAP 418.**

## EVL-022 preparation: a fresh English podcast through normal Studio use

- **Source:** an authorised English podcast the owner chooses that has not been used in development (not NASA HWHAP 418, not EVL-006). English projects can run up to 4 hours.
- **Create:** paste the URL, set the spoken language to English, and download as usual. Use the downloaded source, not an uploaded subtitle file (EDT-036).
- **Smart offline:** choose Smart offline highlights (opt-in) from the highlights menu and confirm. It builds a local Whisper transcript with word timings first; on this Mac that took about 11 minutes for 66 minutes of audio.
- **Decide clips normally:** approve, reject with a reason, edit or export. No review pack.
- **What I record afterwards** from Studio's own database and logs, read-only:
  - the decisions per clip;
  - time and memory;
  - stories and gate results;
  - the feedback summary per method.
- **Frozen rules:** the English rules are frozen at `dc15cbc` until then. No rule changes before the owner's decisions are in, and EDT-035 and EDT-036 are not tuned on NASA.

## Next

Owner acceptance testing of the live build. EVL-022 when the owner adds a fresh English podcast. After acceptance: UIX-042.
