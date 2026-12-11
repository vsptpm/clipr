# Runtime isolation plan: stable, development and experimental Studios (INF-020)

December 11, 2026.

**Status, later the same day.** The owner accepted the plan with these decisions:
- `~/Clipr` as the parent directory;
- phase 3 dropped: no files are replaced under the running live Studio, and no live processing is done until a controlled migration is approved;
- a Python environment per release from already installed packages, verified, with no new versions;
- shared read-only models.

Phases 1, 2 and 5 are done: the development Studio runs isolated, and the experiments passed. Phase 4 (live migration) waits for approval. Implementation, commands and results are in [RUNTIME_ENVIRONMENTS.md](RUNTIME_ENVIRONMENTS.md).

Original investigation and plan below.

## The problem

All three kinds of environment run from one folder, `/Users/vishnus/Projects/clipr`:

| | Stable (live) | Development | Experimental copies |
| --- | --- | --- | --- |
| Ports | 8010 / 3011 | 8020 / 3020 | 8030 / 3030, 8011 / 3012 (tests) |
| Started on | `dc15cbc`, Dec 11 14:37 | `9643640`, Dec 11 22:25 | varies |
| API and worker code in memory | as started | as started | as started |
| **Engine code used for exports, downloads and transcripts** | **whatever is in the folder now** | whatever is in the folder now | folder or worktree |
| Web build | `apps/web/.next` | `.next-dev26` | `.next-mannan`, `.next-regression` |
| Storage | `storage/studio`, `storage/ai` | `storage/dev/sprint26` | `storage/dev/mannan`, `storage/regression` |
| Configuration | `.env` in the folder | `.env` plus overrides in `serve.sh` | same |
| Python packages | shared `.venv` | shared `.venv` | shared `.venv` |
| Models | `storage/models`, `models/` | same | same |

The worker starts every export, download and transcript as `python -m engine` with the repository folder as its working folder (`studio/worker.py`). The API and worker keep the code they loaded at start, but each of those subprocesses loads the engine from the folder as it is at that moment. A commit to `main`, or even an uncommitted edit, therefore changes the next export of every Studio that runs from the folder.

Other couplings found:
- **Late imports.** The API and worker import some modules only when first needed (39 such imports in `studio/api.py` and `studio/worker.py`). A module first needed after the folder changed is loaded in its new version into an old process.
- **`.env`.** Engine subprocesses read the folder's `.env` each time they start. It was last modified at 18:56 today, after the live Studio started.
- **Default storage.** Command-line tools run without `CLIPR_STUDIO_DIR` open the live storage (`storage/studio`).
- **Shared machine resources.** The `.venv`, Homebrew FFmpeg, system fonts, the Ollama service and memory are shared by every environment.

## Has anything already affected live exports?

**No live export has been produced by changed code.** Evidence, read-only:

- **Live exports.** The newest live export file and the newest live render job are from December 10, 17:08, before any of today's engine changes. The live Studio has run three jobs since its 14:37 start (two English transcript-highlight runs and one download), the last ending at 15:16.
- **Those three jobs ran on unchanged code.** No file under `engine/`, `studio/` or `apps/` differs between `dc15cbc` and the commit made at 15:29. The first later code commit is at 16:08.
- **Live web build.** `apps/web/.next` was built at 14:37:23 and has not been written since. Development builds used their own folders.
- **Live database.** No table from newer code (`export_outdated`) exists in it, so newer Studio code has not opened it.
- **Packages.** The `.venv` was last changed on December 7.
- **Installed font.** Installing Noto Sans Malayalam left two reference renders hash-identical.

**But the next live export would not match the live revision.** Comparing the caption output of all 44 live clips between the engine at `dc15cbc` and the engine now in the folder:

| Live clips | Count | Caption output |
| --- | --- | --- |
| Without Malayalam captions | 21 | identical |
| With Malayalam captions | 23 (3 already exported, 8 more approved) | **different**: Bold Malayalam font and the dotted-circle repair (CAP-020) |

So a Malayalam clip exported from the live Studio today would get the accepted caption fixes, although the live Studio was never rolled forward. That is a change in live behaviour without a rollout decision, and the reason INF-020 is a release blocker.

Not verifiable after the fact: whether an uncommitted edit sat in the folder during a past live job. For today's three jobs the commit history rules it out; for earlier days it was not checked.

## Target

Each environment is a self-contained directory that nothing else writes to:

```
~/Clipr/
  releases/<revision>/        one per released revision, read-only after creation
      engine/ studio/ apps/web/ (with its own built .next and node_modules)
      .venv/                  its own Python environment, from the pinned lock file
      REVISION                the Git revision and a hash of the code
  environments/
      stable/   env (mode 600), storage/ (studio + ai state), logs/, current -> ../../releases/<revision>
      dev/      env, storage/, logs/, current -> a development checkout
  models/                     shared, read-only
~/Projects/clipr/             development only: main checkout and experimental worktrees
```

| Requirement | How |
| --- | --- |
| Pinned engine code | The worker already launches `python -m engine` from its own code's folder. Once each environment runs from its own directory, the engine is pinned with it. |
| Worker and API | Started from the environment's release directory by one launcher that takes the environment name. |
| Frontend build | Built once inside the release directory; never rebuilt in place. |
| Configuration | One env file per environment, outside Git, mode 600. The engine reads the file the launcher names instead of the repository's `.env` (small code change: `CLIPR_ENV_FILE`). |
| Storage | `CLIPR_STUDIO_DIR` and `CLIPR_STATE_DIR` set per environment, always absolute. |
| Models | Shared read-only folder, referenced by absolute path. Write permission removed. |
| Python packages | A `.venv` per release, created from `requirements-macos.lock.txt`. The same pinned packages, not new dependencies. |
| Ports | Stable 8010/3011, development 8020/3020, experiments 8030 and up, tests 8011/3012. |

Guards, so that drift is detected instead of assumed absent:
- **Start-up record.** Each process records its revision and a hash of `engine/` and `studio/` at start.
- **Job check.** Before starting an engine subprocess, the worker compares the folder with that hash. On a mismatch it refuses the job and says why. The System panel shows the revision and "code unchanged since start".
- **Storage marker.** Each storage folder names its environment. Code started for one environment refuses to open another's storage, and command-line tools refuse to default to stable storage from a development checkout.
- **Export stamp.** Each export records the engine revision and code hash that rendered it.

Still shared after this, by design or necessity: model files (read-only), Homebrew FFmpeg, system fonts, the Ollama service, CPU and memory. A caption font can be pinned per environment with the existing `CLIPR_FONT_DIR`.

## Phases

| Phase | What | Touches live? | Approval |
| --- | --- | --- | --- |
| 0 | Working rule from now: engine and Studio changes are made only in worktrees and reach `main` only when verified. Documented here and in the roadmap. | No | None |
| 1 | Build the launcher, `CLIPR_ENV_FILE`, the start-up record, job check, storage marker and export stamp, with tests. Developed in a worktree. | No | None to build |
| 2 | Move the development Studio to `~/Clipr/environments/dev` with its own checkout and storage (copy of `storage/dev/sprint26`, verified by hash). | No | Dev restart |
| 3 | **Interim pin for live, without restarting it:** once nothing else runs from `/Users/vishnus/Projects/clipr`, set that folder's `engine/` and `studio/` back to `dc15cbc`. Live exports then use the code live was started on. Verified by repeating the 44-clip comparison: all identical. | Files only, no restart | **Owner** |
| 4 | Create `releases/dc15cbc` (or the release the owner chooses) with its own `.venv` and build; copy live storage to `environments/stable/storage` after a verified backup; start live from there at an idle moment. | Yes: restart | **Owner** |
| 5 | Acceptance: change the engine in the development checkout and show that a stable export is byte-identical before and after; show the job check refusing a deliberately modified folder; run the full unit and browser suites per environment. | No | None |

Phase 3 can be skipped if the owner prefers to go straight to phase 4. Until phase 3 or 4, every export from the live Studio uses the engine code in the repository folder.

## Decisions for the owner

1. **Which revision should live exports use until the move?** Either accept that live Malayalam exports get the accepted caption fixes now, or approve phase 3 to pin them back to `dc15cbc`.
2. **Location.** `~/Clipr` as proposed, or another path.
3. **Python environments.** A separate `.venv` per release (downloads the already pinned packages again) or an APFS copy of the current one (no download).
4. **Which revision becomes the first isolated stable release:** `dc15cbc` as running, the v0.1.1 candidate `3e543f7`, or a later one.

## Evidence

- Process inspection of PIDs 7943 to 7945 (start time, working folder, environment names; secret values not read).
- `git diff --stat dc15cbc HEAD -- engine studio`: 22 files; caption path files `engine/media.py`, `caption_screens.py`, `caption_styles.py`, new `malayalam_text.py` and `caption_metrics.py`.
- Live database read-only: job kinds and times, clip counts, table list.
- Caption output comparison for 44 live clips, engine at `dc15cbc` against the folder: 21 identical, 23 different, all 23 with Malayalam captions.
