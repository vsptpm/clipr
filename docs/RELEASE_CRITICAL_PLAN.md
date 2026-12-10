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

## Next Gemini approval needed

One normal Studio transcript-highlight run with Gemini on the NASA 418 evaluation project (public domain, already imported in the live Studio), with "Build complete clips locally" on.
- **Requests:** 3 text requests, from the offline plan (`engine highlights --plan-only`: 3 windows, 59,788 bytes of transcript).
- **Estimated tokens:** about 20,000–25,000 input and up to 2,000 output, scaled from the measured December 6 run (5 requests, 50,438 input, 1,965 output).
- **YouTube seconds:** 0. Transcript text only; no video is sent.
- **After it:** local construction and the local English checker run offline with no further request. Usage before and after is recorded from the ledger.

It needs an approved idle restart first, so that the live Studio serves the sprint 13 code. A Malayalam run on Paalukachal would be a separate approval.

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
5. **Sprint 13 (added December 10).** The NASA 418 audio for the blind page (EVL-016); an idle restart to bring sprint 13 into the live Studio; the Gemini run above.
