# Release-critical plan · December 14 personal MVP

Written December 10, 2026, at the end of sprint 12. This is a plan, not a result: nothing below is built unless it says so. The broad benchmarking phase is closed. [Sprint 12 findings](SPRINT_12.md) · [Roadmap](ROADMAP.md) · [MVP release plan](MVP_RELEASE_PLAN.md)

**Goal for December 14:** the owner can make good clips from their own podcasts and Malayalam vlogs in Studio, end to end. The aim is high quality at minimal cost, using local processing where it is reliable and Gemini where it adds real value. Replacing Gemini is not a goal.

**What sprint 12 established:**
- **Local discovery and construction work, with cheap, cached and resumable stages.**
  - The local narrative constructor and verifier produce valid, grounded clips with no fabricated references.
  - But only 1–2 complete clips per podcast.
- **Gemini's complete moments are long.** Arm B kept the payoff in 7 of 8 annotated moments, but at 80–150 s.
- **Local vision is not usable for autonomous discovery on the 16 GB Mac yet.**
  - Interest is saturated, and there is no state-change signal.
  - Nomination is biased to the earliest windows.
  - Verification passes trivial events.
  - It costs 80–218 s of compute per source minute.
- **Local audio adds little on these vlogs.** YAMNet found music almost everywhere and nothing else of use.
- **Malayalam needs the vlog policy and the punctuation fix.** Both are now built. Corrected, Gemma builds 12 grounded clips from 14 passages, but its transcript-only verifier passes none: it judges the raw Sherpa text incoherent and cannot see visual payoffs.

## Status after sprint 13 (December 10)

Sprint 13 built the integration, offline only. No provider request was made and the live Studio was not restarted. [SPRINT_13.md](SPRINT_13.md)

| Item | State | What remains |
| --- | --- | --- |
| 1 · Complete narratives | Checker calibrated: hard rejection only for invalid clips; doubts become labelled review items (EDT-018). Hybrid route built in Studio as opt-in `buildClips` (EDT-019). Cached English replay: 2 recommended, 10 for review, 0 invalid. Blind page built | Owner ratings (needs the NASA audio, EVL-016); one live Gemini run (below) |
| 2 · Speech-independent highlights | Not built in Studio (EVD-029) | Manual "make a clip here" or Gemini video events, checked locally |
| 3 · Temporal diversity | Completed offline (EVD-031): 4/4/4 across thirds on both cached surveys; boil-over still missed | Nothing for the release; local vision stays out |
| 4 · Malayalam | Offline route works: 8 review stories under the vlog policy on Paalukachal, labelled noisy transcript, none rejected for it. Transcription page for the three reference excerpts built | Owner references (CAP-012); a Gemini Malayalam run with `buildClips` |
| 5 · Hybrid analysis | Local first; Gemini only through the existing consent gate; construction adds no request | Live check of the request count against the ledger |
| 6 · Studio usability | Workflow controls present; offline rules action; review badges and concerns; review clips listed last | Approved idle restart; owner end-to-end session |

## Status after sprint 14 (December 10)

Live Studio was restarted with approval onto the sprint 13 build, and its data is unchanged. No Gemini request was made. [SPRINT_14.md](SPRINT_14.md)

| Item | State | What remains |
| --- | --- | --- |
| 1 · Complete narratives | Offline hybrid from saved Gemini nominations: 90 s stories give 2 recommended and 10 for review, all grounded; 60 s refuses 5 long moments rather than cutting them | Owner ratings on the two blind pages (both play audio now); the live Gemini run (PRV-012) |
| 2 · Speech-independent highlights | Manual visual moments built: marked in the full video, captionless one-cut stories with the source audio, exported in the browser suite | Live after the next restart; automatic discovery stays out |
| 4 · Malayalam | Live: 8 review stories on Paalukachal; two 1080 × 1920 samples exported with Malayalam captions | CAP-016 live after restart; RFM-008 framing; owner references |
| 6 · Studio usability | Browser 159/159 including the new visual suite; TST-010 did not recur | Owner end-to-end session |

## Status after sprint 15 (December 10)

Studio was restarted with approval onto `e642d28` (8/8 tables unchanged, Studio highlight request limit 3). [SPRINT_15.md](SPRINT_15.md)

| Item | State | What remains |
| --- | --- | --- |
| 1 · Complete narratives | Unchanged: the live Gemini run was not made, because the capability check got a provider 503 (0 tokens, no retry) | A fresh approval for one check plus the 3 NASA requests; owner ratings on the blind pages |
| 2 · Speech-independent highlights | Manual visual moment created, edited and exported live (16 s, captionless, blurred whole picture) | Automatic discovery stays post-MVP |
| 4 · Malayalam | Both samples re-exported live: two-line captions rebuilt from the cached transcript (18 and 15 screens, estimated timing), blurred whole picture, faces 100% contained | Owner references (CAP-012); small subjects and split-caption placement (RFM-008) |
| 6 · Studio usability | Rebuild captions, estimated-timing hint, crop-position slider; UI backlog UIX-016–024 scoped | The UI polish sprint |

## Status after sprint 20 (December 10)

The approved restart put sprint 19 live (`b0428c1`). The owner-approved rebuild fixed the six legacy Paalukachal caption sequences. The owner's usability requests are committed in `92a1a1d` and verified offline and in the sandbox, but not live. The Paalukachal 1-of-10 result describes clips built before these fixes, not the current engine. [SPRINT_20.md](SPRINT_20.md)

| Check | State |
| --- | --- |
| Owner decisions, exports and approved clip `141de907` preserved | **Live verified:** tables, decisions, media links and 14 file hashes unchanged; `141de907` byte-identical |
| Legacy caption walls (CAP-017) | **Live:** 6 rebuilt, 0 skipped, 0 walls left |
| Endings (EDT-021), rejection reasons and clip list (UIX-031) | **Live** in `b0428c1`. The list was seen live; no new clip has been built live yet |
| At most two drawn lines for every cue (CAP-018) | Offline and sandbox verified: exact Python/TS parity; real renders ≤ two lines. Not live |
| Automatic layout for new clips (UIX-033) | Offline and sandbox verified; existing clips unchanged. Not live |
| CC switch in the preview (UIX-034) | Sandbox verified: nothing saved. Not live |
| New / Earlier version / Development check labels (UIX-032) | Sandbox verified. Not live |
| Readability against the approved clip (CAP-019) | Reviewed: preview matches the export; no change |
| Gemini, models, benchmarks | None |
| Live | **`a4b32c5` live** after an approved restart: database, clips, files and decisions preserved; CC, labels and wall notice checked live; Automatic default checked on a database copy |
| Next | Fresh owner acceptance testing |

## Status after sprint 19 (December 10)

The owner's first acceptance review: Paalukachal, 1 clip approved and 9 rejected, for caption placement and endings (EVL-017). Fixes are built and verified in the sandbox and offline. They are not live: the live Studio is still `262a032` and needs an approved restart. [SPRINT_19.md](SPRINT_19.md)

**Release checklist.** These are the items that stand between this build and the owner's next acceptance pass.

| Check | State |
| --- | --- |
| Owner decisions preserved | Yes: 1 approved and 9 rejected, unchanged; the approved export is untouched |
| Captions at most two lines, in preview and export, for new or rebuilt captions (CAP-017) | Sandbox verified: 116/116 screens; preview parity 0/116 differ |
| Old caption walls can be fixed without overwriting edits (CAP-017) | Sandbox verified: 6 rebuilt, decisions kept |
| Endings stop at pauses or say why not (EDT-021) | Offline verified on the cached analysis; 2 flagged mid-sentence (EDT-022 pending) |
| Rejection reasons and clip list (UIX-031) | Sandbox verified; browser suite `decisions` |
| Live | **Not yet:** needs an approved idle restart |
| Gemini | Unchanged, no request (PRV-012) |

## Status after sprint 18 (December 10)

The approved restart put `262a032` live (8/8 tables unchanged, owner asset hashes unchanged). The live acceptance workflow passed. The Studio is ready for owner acceptance testing. [SPRINT_18.md](SPRINT_18.md) · [Acceptance guide](OWNER_ACCEPTANCE_GUIDE.md)

| Item | State | What remains |
| --- | --- | --- |
| 1 · Complete narratives | Unchanged: no Gemini request | A fresh PRV-012 approval, or accepting local-only; owner blind ratings (EDT-018) |
| 4 · Malayalam | Automatic layout's split is now previewed (UIX-029); captions rebuilt live | References (CAP-012) |
| 6 · Studio usability | Live: download and export percentages, split preview, Rebuild in the editor, one marking form, Automatic plan, decimal MB | UIX-022 tab names, owner's choice; anything found in acceptance (needs an approved restart) |

## Status after sprint 17 (December 10)

The approved restart put the sprint 16 build `fa008eb` live (8/8 tables unchanged). Sprint 17's UI changes are sandbox verified and need another restart. [SPRINT_17.md](SPRINT_17.md)

| Item | State | What remains |
| --- | --- | --- |
| 1 · Complete narratives | Unchanged: no Gemini request (none approved in sprint 17) | A fresh PRV-012 approval; owner ratings |
| 4 · Malayalam | Split captions sit on the seam in a render of the owner's sample; the editor previews the split as exported | Automatic layout's split is not previewed (UIX-029); references (CAP-012) |
| 6 · Studio usability | Live: source player, measured progress, project and clip cards. Sandbox: download and export percentages, split preview, Rebuild in the editor, one marking form, skeleton, compact review cards, 768/1024 px layouts. Workflow with cancel and recovery passed | Restart approval; UIX-022 tab regrouping, UIX-029, UIX-030 |

## Status after sprint 16 (December 10)

Frontend polish built and verified in a sandbox Studio; the live Studio still runs `e642d28` until an approved restart. [SPRINT_16.md](SPRINT_16.md)

| Item | State | What remains |
| --- | --- | --- |
| 1 · Complete narratives | Unchanged: the re-approved capability check answered 503 again (0 tokens, no retry); NASA requests not sent | A fresh approval when Gemini recovers; owner ratings |
| 4 · Malayalam | Split-screen captions now sit on the seam between the panels unless a position is chosen (engine and preview) | Re-render the owner's split sample after the restart; references (CAP-012) |
| 6 · Studio usability | Full-source player with facts, Show file and marking; measured progress for every job; dashboard cards with counts; clip cards with posters and no AI score; a Needs review section; plain layout choices; browser workflow URL → export passed | Restart approval; UIX-022/023/024 remainder, UIX-025–028 |

## Next Gemini approval needed

**After sprint 16:** the re-approved check (15:23 IST) also answered 503, 0 tokens; the NASA requests were not sent. The same approval is needed again when the provider recovers.

**After sprint 15:** the probe now runs on this Mac (text and JSON probes no longer need FFmpeg's flite). The approved check was sent once and answered 503 (provider unavailable, not a refusal). The same approval is needed again: 1 check and 3 NASA requests, at most 29,500 reserved input and 2,000 output tokens, 0 YouTube seconds, no retries. Studio already runs with the request limit at 3, so no restart is needed.

The sprint 14 approval (3 requests, 25,000 reserved input tokens) could not be used, for two reasons found offline (PRV-012):
1. **Capability check.** This Mac's router has no passed structured-output check for any transcript model, so neither Studio nor the engine will send a highlight request. One check is needed first: `python -m engine.discovery probe --model models/gemini-3.1-flash-lite --feature json`. It is one text request: a one-line fixture ("Transcript [0,2]: Blue." and an instruction) with a 325-byte schema. It reserves 2,000 tokens; the real input is likely under 300 tokens. No media, 0 YouTube seconds.
2. **Reservation.** The 3 NASA 418 requests reserve 26,562 input tokens (11,103 + 10,975 + 4,484) at the ledger's 2.5 bytes per token. The charge measured on December 6 suggests about 19,000–21,000 real input tokens.

**Proposed approval:**
- 1 capability check, then the 3 highlight requests: 4 requests in all;
- reservations of 2,000 tokens for the check and up to 27,500 input tokens for the highlight run (29,500 in all);
- up to 2,000 output tokens;
- 0 YouTube seconds, transcript text only, no retries;
- Studio's request limit set to 3 for the run (`CLIPR_STUDIO_HIGHLIGHT_REQUESTS=3`, which needs a restart);
- "Build complete clips locally" on. Construction and local checking then run offline.

## Priorities and the work for each

Order is by release value. Each item names its roadmap task, its acceptance check and what it needs from the owner.

### 1 · Complete editorial narratives (EDT-018, EDT-012, EDT-013) · highest

- **Hybrid route (cheapest path to complete clips).** Gemini nominates complete moments, then the local constructor fits them into 60 s or refuses.
  - The transcript-highlight route already exists. Its long, complete moments become seeds for `engine.moments` under the podcast policy, offline and with no extra request.
  - It needs a Studio option to run the moments stages on a finished Gemini or local highlight job's nominations.
- **Verifier calibration.** The verifier held back 20 of 22 constructed English clips.
  - The owner reads a blind page of those 22 (about 15 minutes).
  - That decides whether "payoff partial" and "does not read as one thread" are right or too strict.
  - If too strict, relax the rule for the one most common fault and measure it again on the cached answers, with no new model calls.
- **Accept:** at least 3 of 5 complete on NASA 418 by the owner's rating, every reference valid, no new Gemini request beyond normal Studio use.

### 2 · Speech-independent highlights (EVD-029) · high

- **Studio wiring.** Wire `evidence.to_clip` into Studio as a source of candidates. Local vision cannot yet find silent payoffs, so take the visual event candidates from two places:
  1. Gemini's normal video analysis, when the owner runs it and consents. Its times are then checked against the shot index and frames, which is local and costs nothing.
  2. The owner marking a moment in the full-source player: "make a clip here", built from frames and shots, with no transcript.
- **Accept:** a clip with no transcript rows, created in Studio, edited, captions off (no invented captions), and exported at 1080 × 1920.

### 3 · Temporal diversity in visual nominations (EVD-031) · high, cheap

- **Rule.** Nominations are spread across the source. For example, at most a quarter from any one quarter of the source, with the remainder filled from where nothing has been nominated yet.
- **Ranking.** By concrete observable facts (objects or state named in two frames that differ), not by interest.
- **Measure.** Offline on the 720 cached Paalukachal answers, then on a source with an unseen reference before any claim (Singapore needs EVD-033's resume mode).
- **Accept:** nominations in every third of the source, measured offline, and no model call to measure it.

### 4 · Malayalam highlight generation (EDT-016, EDT-017, CAP-012) · high

- **Route for the release.** The Gemini transcript route on the Sherpa transcript (normal Studio use, with consent), plus local construction under the vlog policy, which keeps clips grounded on rows.
- **Local only.** Local Gemma stays evaluation-only. It is not turned on in production before the owner reviews it.
- **Needs from the owner:**
  - the three reference excerpts (CAP-012), to check Sherpa's accuracy;
  - a decision on whether the local vlog-policy result is worth pursuing.
- **Accept:** on Paalukachal, every clip grounded on real rows, at least two judged complete by the owner, Malayalam captions correct in the export.

### 5 · Practical hybrid local and Gemini analysis (EDT-013, PRV-010) · medium

- **One rule.** Local first for transcripts, shots, candidates, construction, verification and caching. At most one Gemini text request per source, after consent, to nominate moments. No automatic retries.
- **Labels.** Studio already labels the origin of every clip. Add the route used (local, Gemini plus local construction, or manual) to each recommendation.
- **Accept:** a podcast and a vlog each processed with at most one Gemini request, and the ledger matches the request count.

### 6 · End-to-end Studio usability (UIX, LFA-009, TST-009) · medium

- A moments-pipeline job in Studio behind an experimental flag, with progress, cancel, resume and the reason for every refused or held-back moment shown.
- Run the browser transcript and export suites three times. Record any TST-009 flake with its diagnostics.
- **Accept:** the owner makes and exports three clips from each of their two vlogs without the command line.

## Schedule

| Day | Work |
| --- | --- |
| Dec 11 | 3 (nomination diversity, offline). 1 (Studio option to construct from finished nominations). Owner: blind page of 22 English clips. |
| Dec 12 | 1 (verifier change from the owner's ratings, replayed on cache). 2 (evidence clips in Studio, manual marking). |
| Dec 13 | 4 (Malayalam through the hybrid route, export with captions). 5 (route labels). 6 (Studio job). |
| Dec 14 | Full regression, browser suites ×3, owner end-to-end session, release notes. Freeze. |

## Not in this release

- Autonomous local visual discovery.
- Local Malayalam selection in production.
- The YAMNet audio route.
- Gemma repetition fixes.
- More vision models.
- Instabox and Oracle.
- Any new model download.

## Decisions the owner must make

1. **Hybrid route (item 1).** Is "Gemini nominates, local constructs" acceptable as the default for the personal release? It uses normal Studio Gemini consent, with no experiment budget.
2. **Verifier calibration (item 1).** The blind review of the 22 held-back English clips.
3. **Malayalam references (item 4).** The three reference excerpts, and whether the local Gemma vlog route is worth pursuing after the release.
4. **Production defaults.** Any change to a production default, such as enabling the moments pipeline or EVD-029 candidates. None has been changed: `buildClips` is off by default.
5. **Sprint 19 (added December 10).** A restart to put sprint 19 live; whether to run Rebuild old captions on Paalukachal; the default layout for new local clips (RFM-009); per-clip rejection reasons.
6. **Sprint 18 (added December 10).** UIX-022 tab names; approval for any further restart after acceptance testing.
7. **Sprint 13 (added December 10).** The NASA 418 audio for the blind page (EVL-016); an idle restart to bring sprint 13 into the live Studio; the Gemini run above.
