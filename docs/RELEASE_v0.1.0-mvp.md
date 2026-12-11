# Clipr v0.1.0-mvp — personal MVP release report

December 11, 2026, for personal use from Monday, December 14.

- **Live application:** the build at commit `dc15cbc`, running on this Mac since the approved restart at 14:37.
- **Tag:** `v0.1.0-mvp` marks the release documentation commit. Its application code is identical to `dc15cbc`; only documents changed after it.
- **Release work:** no code change, no restart, no Gemini request, no model download.

Daily use, settings, limitations and recovery: [MVP_GUIDE.md](MVP_GUIDE.md).

## What this release does

- **Projects:** create a project from a YouTube URL, without Gemini, and download an authorised 480p copy.
- **Language:** choose the spoken language, with a suggestion from saved metadata, a conflict warning, the remembered last choice, and an explicit choice that is never overridden.
- **Smart offline highlights:** opt-in, on this Mac, with no model and no network. They are offered for English, Malayalam and mixed projects, and suggest only clips that pass the ending and context checks.
- **Review:** approve, reject with reasons, edit (trim, captions, Automatic layout) and export at 1080 × 1920.
- **Other finders:** density-v1 (Highlights without AI) stays the default offline picker, and the AI routes stay available behind their confirmations.

## Acceptance results

### English podcast (EVL-022): run done, owner decisions not recorded

**Source and permission:**
- The Linux Foundation, "Should Open Source Developers Worry About EU Cyber Resilience Act?"
- CC BY. Credit The Linux Foundation and link https://www.youtube.com/watch?v=6in8reiDPPg on any published clip.

**Run** (normal workflow, Smart offline, 5 clips, 60 s, Automatic layout, Minimal captions):
- **Times:** download 32.7 s; transcription 290.4 s (peak 1.69 GB); editorial 8.3 s (peak 1.07 GB).
- **Candidates:** 46 stories; 10 passed the checks; 5 recommended (4 / 0 / 1 by third of the source).

**Owner decisions:**
- At the release (15:24) **none were recorded**: all 5 clips are pending, with no rejection reason and no export. The project was opened once, and no decision request reached Studio.
- The owner chose to release with EVL-022 open.
- **English Smart offline is therefore released without owner acceptance evidence.** No rating has been inferred, and no reliability is claimed.

**Known editorial weaknesses seen on this run** (development readings, not ratings):
- the last clip slot can go to the closing thanks (EDT-038);
- a clip can end on a set-up sentence (EDT-035);
- nothing was picked from the middle third.

**Earlier:**
- On the development podcast (NASA HWHAP 418), the English rules gave 5 picks where the Malayalam rules gave none (EDT-034).
- Subtitle-file input is judged far too leniently (EDT-036).

### Malayalam vlog (EVL-020): counted as acceptance evidence (owner decision)

- **Source:** the Kochi vlog (unseen, 295 s).
- **Result:** Smart offline recommended 2 clips and the owner approved both, with bounds unchanged. That is 2 of 2 on one short vlog, which is not a reliability claim.
- **Not exported** in this cycle.

### Operations

| Check | Result |
| --- | --- |
| Startup and shutdown | Graceful stop and start shown at the two approved restarts on Dec 11 (database identical before and after, clips and files unchanged); the owner restart requirement was waived |
| Download | Live: Kochi vlog and EVL-022 (480p) |
| Analysis | Live: Smart offline on Malayalam (EVL-020), English (EVL-022) and a labelled English check project |
| Editing and decisions | Live decisions recorded on the Kochi clips; editor covered by the browser suite |
| Export | Browser `export` suite (1080 × 1920, one video and one audio stream, duration equals the cut). **Not exercised live in this release cycle**; earlier live exports date from Dec 10 |
| Tests at the live code | Unit 590 of 590; browser 189 of 189; sandbox provider usage none |
| Database | `integrity_check` ok, no foreign-key errors, queue idle |
| Provider usage | No call during the release work (ledger 20 calls before and after; the last is from 13:52, before the restart) |

## Release backup

`~/CliprBackups/v0.1.0-mvp-20261211/`: outside Git, folder mode 700, 9.9 GB.

| Part | Contents | Check |
| --- | --- | --- |
| `studio.sqlite3` (+ `.json` manifest) | Studio database: projects, clips, decisions, jobs | Consistent snapshot at 15:25; `integrity_check` ok; `compare` against live: same, 10 tables |
| `studio-files/` | Sources, uploads, timelines, exports, logs | Byte-identical to live (logs excepted, as they keep growing) |
| `ai/` | Provider ledger, caches and stage store (8 SQLite copies made with `.backup`) | Each `integrity_check` ok |
| `models/` | Whisper Small, Sherpa Malayalam and runtime, YuNet, YAMNet, tokenizers, Ollama files (8.8 GB) | Byte-identical |
| `transcripts/` | Saved transcripts | Byte-identical |
| `config/.env` (mode 600), `config/.env.example` | Settings, including the Gemini key | `.env` identical; **private: never put it in Git, cloud sync or a shared folder** |
| `MANIFEST.sha256` | SHA-256 of every file above | 1,184 files and 10.57 GB compared, 0 mismatches |

**Not included:**
- the code, which is in Git at tag `v0.1.0-mvp`;
- `.venv` and the web build, which reinstall from the requirements;
- `storage/regression` (5.5 GB of test fixtures) and `storage/validation` (4.5 GB of evidence). Copy them separately if wanted.

**The backup is on the same disk.** Copy the folder to an external drive.

**Check it later:**
```sh
cd ~/CliprBackups/v0.1.0-mvp-20261211 && shasum -a 256 -c MANIFEST.sha256 | grep -v ': OK$'   # no output means intact
```

**Restore:** see [MVP_GUIDE.md › Recovery](MVP_GUIDE.md#recovery).

## Task status at the release

**Completed** (17):
- **Implemented, with sufficient evidence:** SRC-001, INF-012, EDT-022, EDT-024, RFM-006, RFM-008, CAP-018, UIX-031, UIX-032, UIX-033, UIX-034, UIX-036, UIX-037, UIX-038, UIX-040, UIX-041.
- **Release decision:** EVL-013.

**In the release, acceptance still open (6):**
- **Need owner acceptance or a live export:** CAP-016, CAP-017, RFM-010, UIX-015, UIX-035.
- **Needs EVL-022:** EDT-034.

**In the release, criteria not met (16, post-MVP):**
- **Need owner ratings or comparisons:** EDT-030, EDT-028, EDT-029, EDT-025, EDT-026, EDT-021, EDT-016, EDT-017, EVD-035, EDT-033.
- **Need a live check or an agreed rule:** LNG-001 (language conflict not yet seen live), CAP-012 (accuracy rule not agreed).
- **Parts not built:** UIX-022 (editor renaming), BUG-003 (engine-side grounding).
- **Review or integration missing:** AUD-003 (no listening review), INF-013 (transcription and renders not yet serialised).

**Recorded limitations, not built:**
- EVL-022 decisions;
- EDT-035, EDT-036, EDT-038;
- UIX-039 (live check), UIX-042 (approved);
- LFA-014;
- EDT-037 (hook and virality prediction).

**Roadmap counts:** 247 tasks, 100 completed, 147 open.

## Rollback

The previous build is `52c19a7`, and the database schema is the same, so data stays readable. Steps: [MVP_GUIDE.md › Rollback](MVP_GUIDE.md#rollback-to-the-previous-build). To return to this release, run `git switch --detach v0.1.0-mvp` (or `git switch main`).

## Next

1. Decide the 5 EVL-022 clips in Studio (approve, or reject with a reason) and export one. Then record the decisions and close EVL-022.
2. Use EDT-034, EDT-035 and EDT-038 to decide any English rule change.
3. UIX-042.
