# Sprint 25 — final MVP acceptance

December 11, 2026. Target: personal MVP release on Monday, December 14, 2026. Tasks: EVL-022, EVL-013 (readiness review). New: EDT-037, EDT-038.

- **Live build:** `dc15cbc` (sprint 24 rollout accepted by the owner). No restart.
- **Constraints kept:** no code change, no Gemini request, no model, no dependency.
- **Owner-facing guide:** [MVP_GUIDE.md](MVP_GUIDE.md) holds daily use, recommended settings, known limitations, backup, recovery and rollback.

## 1. EVL-022: English podcast (source approved by the owner; run below)

**Recommended source:**
- **Video:** https://www.youtube.com/watch?v=6in8reiDPPg, "Should Open Source Developers Worry About EU Cyber Resilience Act?", from The Linux Foundation's own channel.
- **Length:** 28:19 (1699 s). Published May 16, 2025.
- **Format:** a two-person interview, an interviewer with Michael Lieberman (CTO, Kusari).
- **Permission:** the watch page's metadata reads "Creative Commons Attribution license (reuse allowed)". I checked it on December 11 with one read of the public page; nothing was downloaded. Reuse is allowed with attribution, so published clips should credit "The Linux Foundation" and link the original.
- **Suitability:**
  - English, with automatic English captions on YouTube;
  - not NASA HWHAP 418, not EVL-006, and not used in development;
  - the description lists no sponsor or third-party clips.
  - Not checked: how much of the length is intro and music, and whether both speakers are on camera all the time. Worth a one-minute look before downloading.

**Alternatives** (found by a research agent and shown as CC BY on their watch pages; not re-checked by me):
- https://www.youtube.com/watch?v=5xpd9GzEGrA, The Daily Ketchup Podcast (22:32, five-person panel, Singapore English, sponsor reads): a harder multi-speaker test.
- https://www.youtube.com/watch?v=song8i98KQs, a founder interview (20:00, 35-second cold open).

**Run after approval:**

| Step | Setting |
| --- | --- |
| Create | URL; spoken language English; content category Podcast; 5 clips; 15–60 s; **Create project** (not Create & analyse, which uses Gemini) |
| Source | 480p download with the permission box |
| Transcript | Local Whisper Small with word timings, built by the Smart offline job |
| Finder | Smart offline highlights (opt-in), rules frozen at `dc15cbc` |
| Layout | Automatic (the default for new clips) |
| Owner | Approve, reject with reasons, edit, export in Studio; no rating sheet |

**Measured afterwards, read-only:**
- wall time per stage and peak memory;
- transcript coverage;
- stories, gate results and recommendations by third of the source;
- per-clip decisions and edits;
- exports.

I can run the Studio steps on the owner's behalf once the source is approved. That is an approved download, not a provider request.

## EVL-022 run, December 11 (owner approved): clips ready for review

**Source and permission**
- **Video:** https://www.youtube.com/watch?v=6in8reiDPPg, The Linux Foundation, "Should Open Source Developers Worry About EU Cyber Resilience Act?".
- **Licence:** "Creative Commons Attribution license (reuse allowed)" on the public watch page.
- **Attribution required on any published clip:** credit "The Linux Foundation", link the original, and say the clip was edited.
- **Evidence:** `storage/validation/evl022/licence.txt`. The source hash is in `source.sha256`; the source is unchanged.

**Opening, music and speakers** (15 frames: `opening-and-speakers.jpg`; audio levels; transcript)
- **Opening:**
  - silent until 2.3 s, and the first words come at 1.3 s ("In today's episode, we will dive deep into how the CRA…");
  - no music intro;
  - the first frame is blank grey, and the host is alone on camera from about 3 s, with a name caption from about 8 s.
- **Speakers:**
  - from about 60 s it is a remote interview: host and guest side by side, or the guest alone in a framed window on a purple background;
  - both speakers are visible throughout.
  - The framed and split pictures are a harder case for Automatic vertical framing, and it is not checked until preview or export.
- **Ending:** speech ends at 1696.6 s on "Thank you very much."

**Workflow:**
- Same as the form:
  - the metadata preflight (oEmbed);
  - **Create project**: English, Podcast, 5 clips, 15–60 s, Minimal captions, normalised audio;
  - 480p download with the permission box;
  - Smart offline (`selector: smart`, `buildClips: false`, the confirmation's payload).
- Project `e2757cdf647d49cdb29845bb4799b791`.
- No Gemini request: the provider ledger has 20 calls before and after.

| Measure | Result |
| --- | --- |
| Download (480p, 854 × 480, 114.4 MiB, 1698.9 s) | 32.7 s; peak 172 MB |
| Local Whisper transcript (English, word timings, 5 parts) | 290.4 s (about 5.9 times faster than real time); peak 1,687 MB (worker tree; the recogniser alone 1,641 MB) |
| Editorial processing (both selectors, audio evidence, refinement, gates, ranking) | 8.3 s job stage (7.96 s inside the engine; audio reactions 6.4 s, loudness 0.9 s); peak 1,074 MB |
| Whole Smart offline job | 298.7 s |
| Transcript coverage | 486 segments, all with word timings; speech in 1,573.5 of 1,699 s (93 %); detected English |
| Stories by third | 18 / 15 / 13 (46 refined) |
| Passed ending and context gates | 10 (8 / 0 / 2 by third) |
| Filtered | 36 stories failed a gate; 5 that passed were not needed for 5 clips |
| Recommended | 5 of 5 (4 / 0 / 1 by third) |
| Most Replayed | none supplied by YouTube for this video |

Peak memory comes from one-second samples of the Studio worker and its children (`memory.csv`, `memory_sampler.sh`).

**Why the 15 held-back stories failed:**
- ending not established from the transcript: 12;
- starts mid-sentence: 5;
- ends mid-sentence: 3;
- starts on a connective: 2;
- one each: last phrase belongs to the next topic, starts on a continuing word, starts on a reference, starts after an edit, several early references.

**The five clips** (all pending, labelled `smart-offline`, Automatic layout, Minimal captions):

| # | Span | Opening | Ending | Warnings |
| --- | --- | --- | --- | --- |
| 1 | 307.2–335.3 s (28.1 s) | "At the same time, somebody may donate some money…"; setup recovered | "So there are two different aspects." complete (sentence end, sound in the gap) | Sound after the last word is not transcribed |
| 2 | 1671.7–1697.4 s (25.6 s) | "Michael, thank you so much for joining me today…" (mid-flow) | "Thank you very much." complete (end of source) | None from the checks |
| 3 | 461.5–480.9 s (19.5 s) | "Now there's still some things about, hey, are there worries…" | "…close up some of those loopholes." complete | Context concern: several early references |
| 4 | 351.2–407.6 s (56.4 s) | "You offer a commercial offering to a company…"; a question | "…That's on the open source." complete | None |
| 5 | 240.2–255.9 s (15.7 s) | "So they obviously saw…" | "…you're off the hook for this." complete | Starts on a connective; several early references |

No structural diagnostic (late first word, dead tail, flat stretch) flagged any clip.

**Development readings, not ratings:** the owner's decisions are the evaluation.
- **Clip 2 is the show's closing thanks.** The housekeeping check needs two such phrases, so one closing passage is not caught. Recorded as EDT-038, not tuned.
- **Clip 1 ends on a set-up** ("So there are two different aspects."), the EDT-035 pattern.
- **Nothing came from the middle third:** none of its 15 stories passed.
- **Fewer would have been better:** all five slots filled because 10 stories passed. If the owner rejects clips 1 and 2, that shows fewer should have been offered.

**Next:** the owner reviews in Studio (approve, reject with reasons, edit, export with attribution). No rating sheet, and no rule change before those decisions.

## 2. Release readiness

### Workflow verification at `dc15cbc`

| Check | Result | Evidence |
| --- | --- | --- |
| Unit tests | 590 of 590 | `storage/validation/sprint25/unit.log` |
| Browser regression (sandbox: create, language, highlights, editor, captions, export, decisions) | 189 of 189; sandbox provider usage `[]`, 0 YouTube seconds | `storage/validation/sprint25/browser.log` |
| Live history | Downloads, transcripts, Smart offline and renders have all completed on the live Studio in the last two days | Live job table (read-only) |
| Malayalam vlog path (live) | Kochi: language corrected, local transcript, Smart offline 2 clips, owner approved both (EVL-020) | [SPRINT_24.md](SPRINT_24.md) |
| English podcast path (live) | English Smart offline completed in the labelled check project (subtitle file); the download-and-transcribe path is measured in the sandbox only | [SPRINT_24.md](SPRINT_24.md#rollout-december-11-owner-approved-the-live-studio-runs-dc15cbc) |
| Live logs since the restart | No error from API or worker. The web log's connection-refused lines came from the web interface starting a moment before the API at 14:37. The one worker "database is locked" traceback dates from December 9, before INF-012 | `storage/studio/logs/` |
| Storage | 59 GB free; Studio data 0.9 GB; models 8.8 GB | — |
| Export | Covered by the browser `export` suite. Not run live, so no file is added to owner projects. The owner's first export is the live check | — |

### Critical defects for regular personal use from December 14

**None found that blocks regular use.** Issues that need care, each with a workaround:
- **EDT-036:** subtitle-file input is judged too leniently. Workaround: use the downloaded source.
- **Create & analyse uses Gemini.** It asks before sending, and the transcript route is blocked (PRV-012). Workaround: use Create project and the offline finders.
- **UIX-039:** the conflict banner is not yet seen on a live project. Workaround: check the language when creating a project; the language control and the Smart offline tooltip are live verified.
- **No automatic backup.** Workaround: the daily procedure in the guide.

### Classification of the open tasks

There are 162 open tasks. M2 (40) and M3 (21) are post-MVP and deferred research by definition. The 101 open M0 and M1 tasks, sorted for the personal release:

**MVP blockers (2):** must close before sign-off.
- **EVL-022:** English podcast validation through normal use. The source is waiting for owner approval.
- **EVL-013:** readiness review. This document is the review; it closes with the owner's sign-off of the checklist below.

**In the live build, to accept at sign-off (38):** implemented and running in `dc15cbc`. They move to Completed when the owner accepts the checklist; acceptance is not assumed.
- **Smart offline and editorial engine:** EDT-030 (fusion), EDT-034 (English rules), EDT-028, EDT-029, EDT-025, EDT-026, EDT-022, EDT-024, EDT-021, EDT-016, EDT-017, EVD-035 (Most Replayed nominations), EDT-033 (report-only diagnostics).
- **Language:** LNG-001, UIX-038, UIX-040, UIX-041, CAP-012 (Malayalam Sherpa).
- **Captions:** CAP-017, CAP-018, CAP-016.
- **Framing:** RFM-006, RFM-008, RFM-010.
- **Studio interface:** UIX-015, UIX-022, UIX-031, UIX-032, UIX-033, UIX-034, UIX-035, UIX-036, UIX-037, BUG-003.
- **Source and operation:** SRC-001, AUD-003, INF-012, INF-013.

**Post-MVP improvements (28, plus LFA-014 from M2):**
- **Recorded pending issues:** EDT-035 (completed sentence against completed story), EDT-036 (permissive subtitle-only checks), UIX-039 (live verification of the conflict banner), UIX-042 (early language suggestion, approved).
- **Editorial:** EDT-006, EDT-008, EDT-020, EDT-023, EDT-031, EDT-032.
- **Captions and language:** CAP-002, CAP-003, CAP-004, CAP-005, CAP-006, CAP-011, LNG-002.
- **Framing and audio:** RFM-002, RFM-007, AUD-002.
- **Limits and quota:** LFA-005, PRV-006.
- **Validation:** EVL-007, EVL-011, EVL-012, EVL-014, EVL-015.
- **Licensing:** INF-009.
- LFA-014 (English transcription speed) is M2 and also in this group.

**Deferred research (33):**
- **Gemini and transcript-route work:** PRV-012 (blocked), PRV-002, EDT-007, EDT-009, EDT-010, EDT-012, EDT-013, EDT-018, EDT-019, EVL-016, LFA-002, LFA-003, LFA-004, LFA-009, LFA-006.
- **Temporal grounding and visual evidence:** EVD-009, EVD-019, EVD-020, EVD-021, EVD-024, BUG-002, EVD-027, EVD-029, EVD-030, EVD-032, LFA-007.
- **Autonomous storytelling:** EDT-001, EDT-002, EDT-003, EDT-005, AUD-001, EDT-027.
- **Held-out:** EVL-006, held out and run last.
- **Advanced hook and virality prediction:** EDT-037 (new, M3), with EDT-032 as its post-MVP precursor.

**Completed:** 83 tasks, as in the roadmap.

This sorting is for the personal release. The roadmap's milestone labels stay as they are, and nothing is marked completed without the owner's sign-off.

### Pending issues kept recorded, not implemented

- EDT-035 and EDT-036: no rule change before EVL-022.
- UIX-039.
- UIX-042: approved; build after acceptance testing.
- LFA-014.
- EDT-037.

None is an MVP blocker, so none is implemented in this sprint.

## 3. Final MVP acceptance checklist

The owner ticks each item through normal use. An unticked item stays open, and nothing is assumed.

**English podcast**
- [x] EVL-022 source approved (owner, December 11).
- [x] Project created with **Create project** (English, Podcast, 5 clips, 60 s); 480p download completed (run by Claude on the owner's instruction).
- [x] Smart offline completed: 5 of 5, 46 stories, 10 pass.
- [ ] Clips decided: **not done at the release** (all 5 pending; the owner chose to release with EVL-022 open).
- [ ] At least one clip exported: **not done at the release**.

**Malayalam vlog**
- [x] Waived by the owner: the Kochi vlog (EVL-020, 2 of 2 approved, not exported) counts as the Malayalam evidence.
- [ ] Malayalam captions on an export: not checked in this cycle (no export).

**Language safety**
- [x] The language the owner chooses is kept, and no suggestion or banner changes it (live check, sprint 24).
- [x] A disabled Smart offline button explains why (live check, sprint 24).

**Operations**
- [x] Release backup taken; `compare` reports `"same": true`; 1,184 files hash-verified.
- [x] `.env` (mode 600) and `storage/models/` copied into the release backup, outside Git.
- [x] Waived by the owner: graceful stop and start shown at the two approved restarts.
- [x] Rollback documented (previous build `52c19a7`, schema unchanged).

**Sign-off**
- [x] Owner decided to release with the known limitations and EVL-022 open.
- [x] Release `v0.1.0-mvp`: 16 tasks with sufficient evidence closed and EVL-013 closed; 6 with acceptance still open and 16 incomplete kept. [RELEASE_v0.1.0-mvp.md](RELEASE_v0.1.0-mvp.md)

## Next

Released as `v0.1.0-mvp` on December 11; see [RELEASE_v0.1.0-mvp.md](RELEASE_v0.1.0-mvp.md). Open: the EVL-022 owner decisions and one export.
