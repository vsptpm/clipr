# Proposed release v0.1.1 (candidate, not tagged)

Prepared December 11, 2026, at the end of the autonomous development programme. **This is a proposal.** The tag and the live rollout both need owner approval. The live Studio still runs `dc15cbc`, the code of `v0.1.0-mvp` (`7bc9cf8`).

## Release candidate

- **Code candidate:** `3e543f7` (the final review fixes on top of `4395fef`). The docs commit after it changes documentation only (see [WORK_LOG.md](WORK_LOG.md)).
- **Base:** `v0.1.0-mvp` (`7bc9cf8`).
- **Later work on main is not part of the candidate:** Sprint 32 Discover (DSC-001 to DSC-009) is committed after it. Roll out by commit hash, not by `main`.
- **Size:** 9 code and docs commits since the tag (`git diff --stat v0.1.0-mvp 3e543f7`).
- **Proposed tag:** `v0.1.1`. Create it only after the owner's visual acceptance.

## Changes since v0.1.0-mvp

| Commit | Change |
|---|---|
| `84b4e31` | Feedback summary from saved decisions (`python -m studio.feedback_summary`; read-only; command line only) (EVL-023) |
| `d5e0c22` | Experimental editorial variant: stricter English story completion and an explainable rank, behind `fuse(experimental=True)`. **Off, and not wired into Studio** |
| `1894b56` | UI/UX refinement (UIX-042 to UIX-051): Find clips panel with local or Gemini badges; fast review from the preview (A, R, E, ↑, ↓, Esc; filters; opt-in auto-advance); dashboard search, sort and filters; fill-height editor with resizable panels and timeline zoom; m:ss time fields; early language suggestion (UIX-042) |
| `8ddf478` | Orphaned stage processes ended at worker start-up (INF-014); poster 404 instead of 500 for a deleted project, the cause of the intermittent delete failure (TST-011); feedback summary separates decision-only saves (EVL-024); opt-in render-first queue (INF-015, **off**) |
| `63125d9` | Settings › System: read-only health, storage and job queue (UIX-054) |
| `153d0b6` | Sprint 30 report: batched transcription refused; the English default is kept (owner decision) |
| `4395fef` | A failed or cancelled export no longer marks a usable project Failed (UIX-053); Show in Finder for exports, with failed and cancelled exports labelled (UIX-055); backup registry, `studio.backup verify`, and the last verified backup in the System panel (INF-017) |
| `3e543f7` | Final review fixes (INF-018): start-up cleanup ends only orphaned `python -m engine` stage commands (and their children); cross-site GETs to the language lookup and System panel are refused; System refresh throttled to one walk per 10 s and the database check cached; backup snapshots staged and published only when complete; the panel keeps the last good backup and ages it from when it was taken; `compare` accepts a folder |

## Test results at the candidate

| Check | Result |
|---|---|
| Unit (`python -m unittest discover -s tests`) | 651 / 651 OK |
| TypeScript (`npx tsc --noEmit`) | Clean |
| Production build (dev copy, `.next-dev26`) | OK |
| Browser regression (14 suites) | 194/194 checks, sandbox provider usage none, 0 YouTube seconds |
| Accessibility (axe, WCAG 2 A/AA) | No violations on the dashboard, project page with preview, source assets, processing list, both editors, and the System panel (light and dark) |
| End to end, dev copy | Local video → project → Smart offline (Malayalam, 2 recommended) → approve → MP4 58.67 s matching the cut, 1080×1920, both streams start at 0, captions. English and Malayalam exports, cancel, retry, and crash recovery for export and transcription also verified |
| Independent code review | 6 defects confirmed, all fixed in `3e543f7` with regression tests. See [AUTONOMOUS_DEVELOPMENT_2026-12-11.md](AUTONOMOUS_DEVELOPMENT_2026-12-11.md#final-independent-review) |

Evidence: `storage/validation/autonomous/` (outside Git).

## Experimental features and their defaults

| Feature | Default | How to enable |
|---|---|---|
| Experimental editorial variant (EDT-035, EDT-036, EDT-038, EDT-032) | Off; not reachable from Studio | Code only: `fuse(experimental=True)` |
| Render-first queue order (INF-015) | Off | `CLIPR_STUDIO_RENDER_FIRST=1` |
| Smart offline | Opt-in per run (unchanged) | Choose it in Find clips |
| Experimental local AI selector | Not set up (unchanged) | `CLIPR_LOCAL_SELECTOR_MODEL` |
| Early language suggestion (UIX-042) | **On**: one YouTube metadata lookup per new URL, about 6 HTTP requests, no media | `CLIPR_LANGUAGE_LOOKUP=0` turns it off |
| Batched transcription (LFA-014) | Not included | — |

## Known limitations

- **Rebuilding the web build while it is served breaks the page (INF-019):** stop the web server before any build. The rollout below already stops Studio first; the dev script now refuses to build while 3020 is running.

- **No owner review yet:** the owner has not visually reviewed or accepted any part of this candidate. Nothing has run live.
- **UIX-042 not checked live (UIX-052):** it has never been run against YouTube, and the download does not reuse its answer.
- **Backup registry:** it records database snapshots only. Media, models and configuration still need the full backup procedure in [MVP_GUIDE.md](MVP_GUIDE.md). The release backup predates the registry, so the panel shows "Not recorded" until the first snapshot.
- **Whisper status in the dev copy:** the System panel shows Whisper as "Missing", which is correct there (no models folder beside the dev Studio folder).
- **Story completion (EDT-039 to EDT-042):** the limits stand. They are development readings only, and EVL-022 has no owner decisions.
- **TST-011:** the cause is fixed, but the failure was intermittent (1 in 18 runs), so clean runs since are consistent with the fix, not proof of it.

## Database and configuration compatibility

- **No schema change.** After the new code had written to the dev copy, its schema was identical to the live database's (tables, indexes and SQL).
- **Rollback tested:** the `v0.1.0-mvp` API, extracted from the tag, served a copy of the post-change dev database normally (projects, status and project detail all answered 200; 9 projects and 44 clips).
- **New file:** `backups.jsonl` in the Studio folder, written only by `studio.backup snapshot` or `verify`. The old build ignores it.
- **Configuration:** `.env` is unchanged. The new environment variables are optional (`CLIPR_LANGUAGE_LOOKUP`, `CLIPR_STUDIO_RENDER_FIRST`), and no new secret is required.

## Rollout (owner approval required at the time)

```sh
# 1. While Studio is idle: confirm, snapshot and verify (outside the repo)
.venv/bin/python -m studio.backup check
.venv/bin/python -m studio.backup snapshot ~/CliprBackups/pre-v0.1.1-$(date +%Y%m%d)
.venv/bin/python -m studio.backup verify ~/CliprBackups/pre-v0.1.1-$(date +%Y%m%d)

# 2. Graceful stop of the running Studio (Ctrl+C in its terminal, or stop the start.sh task); no job running

# 3. Move to the candidate and start
git fetch origin && git checkout 3e543f7   # or the docs commit after it; same code
CLIPR_STUDIO_HIGHLIGHT_REQUESTS=3 ./start.sh --no-open
#    optional for the first run: CLIPR_LANGUAGE_LOOKUP=0 CLIPR_STUDIO_HIGHLIGHT_REQUESTS=3 ./start.sh --no-open

# 4. After acceptance only
git tag -a v0.1.1 -m "Clipr v0.1.1" 3e543f7 && git push origin v0.1.1
```

## Rollback

```sh
# Graceful stop, then:
git checkout v0.1.0-mvp
CLIPR_STUDIO_HIGHLIGHT_REQUESTS=3 ./start.sh --no-open
# The database needs no change. Only if it were damaged: restore studio.sqlite3 from the pre-v0.1.1 snapshot
# or from ~/CliprBackups/v0.1.0-mvp-20261211 (steps in MVP_GUIDE.md).
```

## Owner visual acceptance checklist

Use the dev Studio at http://127.0.0.1:3020 before rollout, then repeat briefly on the live Studio afterwards.

- [ ] **Dashboard:** search finds a project, sort and filters work, development checks are marked, and the totals look right.
- [ ] **New project:** Create project is the primary action, Gemini is clearly secondary, and the language choice is never changed by the suggestion.
- [ ] **Find clips:** each mode says whether it runs on this Mac or sends data to Google, and Gemini asks for consent.
- [ ] **Fast review:** open a preview, then:
  - [ ] ↑ and ↓ move between clips;
  - [ ] A approves and R rejects;
  - [ ] E opens the editor;
  - [ ] Esc closes the preview;
  - [ ] typing in the rejection note decides nothing;
  - [ ] auto-advance is off until you turn it on.
- [ ] **Editor:**
  - [ ] it fills the window;
  - [ ] the side panels resize and keep their width;
  - [ ] timeline zoom works;
  - [ ] typing 5:07.5 in a time field works;
  - [ ] unsaved changes ask before leaving.
- [ ] **Captions:** cue times can be set from the playhead, and Malayalam and English captions read correctly in an export.
- [ ] **Export:**
  - [ ] the MP4 plays with the right duration, captions and framing;
  - [ ] Show in Finder selects the file;
  - [ ] a cancelled export says the earlier MP4 is kept.
- [ ] **Project status:** a failed or cancelled export does not mark the project Failed.
- [ ] **Settings › System:** health is OK (worker, FFmpeg, database, disk), storage figures look plausible, jobs are shown, and after one snapshot the last verified backup reads OK.
- [ ] **Both themes, light and dark,** at your usual window size.
- [ ] **EVL-022:** decide the 5 English clips through normal use (this also closes EVL-022).
