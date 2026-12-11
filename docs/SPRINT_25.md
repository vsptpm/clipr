# Sprint 25 — final MVP acceptance

December 11, 2026. Target: personal MVP release on Monday, December 14, 2026. Tasks: EVL-022, EVL-013 (readiness review). New: EDT-037.

- **Live build:** `dc15cbc` (sprint 24 rollout accepted by the owner). No restart.
- **Constraints kept:** no code change, no Gemini request, no model, no dependency.
- **Owner-facing guide:** [MVP_GUIDE.md](MVP_GUIDE.md) holds daily use, recommended settings, known limitations, backup, recovery and rollback.

## 1. EVL-022: proposed English podcast (awaiting owner approval)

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
- [ ] EVL-022 source approved.
- [ ] Project created with **Create project** (English, Podcast, 5 clips, 60 s); 480p download completed.
- [ ] Smart offline completed. The job detail shows stories, passes and recommendations.
- [ ] Clips decided: at least one approved, or rejections recorded with reasons.
- [ ] At least one clip exported: 1080 × 1920, captions readable (two lines at most), audio normal, Automatic layout acceptable.

**Malayalam vlog**
- [ ] A new vlog through the same steps (Malayalam, Daily vlog): Smart offline, decisions, one export.
- [ ] Malayalam captions acceptable on the export.

**Language safety**
- [ ] The language the owner chooses is kept, and no suggestion or banner changes it.
- [ ] A disabled Smart offline button explains why.

**Operations**
- [ ] One backup taken with the guide's commands, and `compare` reports `"same": true`.
- [ ] `.env` and `storage/models/` copied once to private storage.
- [ ] Studio stopped and started once by the owner (Ctrl+C, `./start.sh`), with projects intact.
- [ ] Rollback steps read; the previous build `52c19a7` is noted.

**Sign-off**
- [ ] Known limitations in [MVP_GUIDE.md](MVP_GUIDE.md#known-limitations) accepted for personal use.
- [ ] Owner signs off; the in-live-build tasks above move to Completed, and EVL-013 closes.

## Next

Owner review. Then the EVL-022 run on the approved source, and the checklist through normal use. No restart is needed: `dc15cbc` stays live.
