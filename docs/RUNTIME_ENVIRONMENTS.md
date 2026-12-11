# Isolated Studio environments (INF-020)

How Clipr's stable, development and experimental Studios are kept apart: each runs its own pinned code, Python environment, web build, private configuration and storage. Model files are shared read-only.

Status, December 11, 2026:
- The **development Studio** runs isolated: `~/Clipr/environments/dev`, ports 8020/3020.
- A **stable environment** exists with its own empty storage on temporary ports 8040/3040, for test renders.
- An **experimental environment** exists on 8050/3050.
- **The live Studio (8010/3011, `dc15cbc`) has not been migrated or restarted.** It still runs from `~/Projects/clipr` as before; its migration needs the owner's approval (see [Migrating the live Studio](#migrating-the-live-studio)).

## Directory structure

```
~/Clipr/
  bin/clipr                         the launcher (runs each environment's own release code)
  releases/<label>-<revision>/      one immutable release per built revision
      engine/ studio/               read-only once built
      RELEASE.json                  revision, Git tree, code hash, packages, interpreter (read-only)
      .venv/                        its own Python environment (packages cloned and verified, see below)
      apps/web/node_modules/        its own Node packages (clone, checked against package-lock.json)
      apps/web/.next-<environment>/ one web build per environment (its API port is part of the build)
  environments/<name>/
      config.env                    private configuration, mode 600, this environment only
      environment.json              ports, pinned FFmpeg and Node, where its storage was copied from
      web-build.json                which release and build the web interface serves
      current -> ../../releases/<id>
      storage/studio/               Studio database, assets, exports (marked .clipr-environment)
      storage/state/                engine state: stage store, shot index, router (marked)
      storage/models -> ../../../models
      logs/                         api.log, worker.log, web.log
      run/pids.json                 running services: PID, start time, working folder
  models/                           approved model files, read-only (APFS clones of storage/models)
```

| Environment | Ports | Storage | Release |
| --- | --- | --- | --- |
| dev | 8020 / 3020 | copied from `storage/dev/sprint26` (verified) | the candidate |
| stable | 8040 / 3040 until the live migration, then 8010 / 3011 | own, empty until the migration copies live data | the candidate |
| experimental | 8050 / 3050 | own | any experimental release |
| browser tests | 8011 / 3012 | `storage/regression/run-*` in the checkout under test | the checkout |

## Launch commands

```sh
~/Clipr/bin/clipr status                  # every environment: release, ports, running services, code identity
~/Clipr/bin/clipr verify dev              # offline checks: config mode, release code, web build, storage markers
~/Clipr/bin/clipr start dev               # starts API, worker and web from the release; refuses if any check fails
~/Clipr/bin/clipr stop dev                # stops only processes that are still the ones it started
curl -s http://127.0.0.1:8020/api/runtime # what the running Studio says it is (no setting values)
```

`clipr start` refuses to start when:
- `config.env` is readable by others;
- the release's `engine/` or `studio/` differ from `RELEASE.json`;
- storage is not marked for this environment;
- the web interface was built for another release;
- a port is in use.

After starting, it checks that the API reports the expected environment, release folder and code hash.

## What each guard does

| Guard | Where | Effect |
| --- | --- | --- |
| Code identity | `engine/runtime.py` | API and worker hash `engine/` and `studio/` at start. The worker hashes again before each job and **fails the job** with an explanation if the files changed. `/api/runtime` reports `unchanged`. |
| Engine identity | `engine/__main__.py`, `engine/moments.py` | Every engine subprocess gets the worker's hash (`CLIPR_EXPECTED_CODE`) and exits without doing anything if its own files differ. It logs its root, interpreter, code, release, environment and configuration file as the first line of the job log. |
| Working folders | `studio/worker.py`, `studio/environment.py` | Engine subprocesses run with `cwd` set to the worker's code root; services run from their release folder. |
| Storage | `engine/runtime.py` | A named environment needs absolute, marked storage. Storage marked for one environment is refused by every other, and by launches without a name. The live storage is unmarked and refused by every named environment. |
| Configuration | `engine/routing.py`, `studio/environment.py` | A named environment reads only `CLIPR_ENV_FILE` (mode 600), never a repository `.env`. Services start with a clean environment: PATH with the pinned FFmpeg and Node, HOME, USER, TMPDIR, locale, plus `config.env`. Nothing comes from the calling shell. |
| Export record | `studio/worker.py`, table `export_identity` | Each export records the environment, release, revision, code hash, code root and interpreter that made it. Shown as `exportEngine` on the clip. |
| Read-only code and models | `studio/environment.py` | Release `engine/`, `studio/` and `RELEASE.json`, and everything in `~/Clipr/models`, have no write permission. |

Off in every environment's configuration: live Discover requests (`CLIPR_DISCOVER_LIVE=0`), render-first scheduling (`CLIPR_STUDIO_RENDER_FIRST=0`), the local AI selector (`CLIPR_LOCAL_SELECTOR_MODEL=` empty) and Gemini (no key). The experimental editorial ranking has no switch: Studio never calls it.

Limits:
- Code from before this change (`dc15cbc`, the live Studio) does not check markers. Do not point an old launcher at environment storage. Old launchers default to the repository's own `storage/`, so they do not reach it by accident.
- Homebrew FFmpeg, system fonts, the Ollama service, CPU and memory are shared by every environment.

## Release procedure

1. **Make the change in a worktree.** Code and Studio changes are made in a worktree and reach `main` only when verified. Nothing running uses the checkout.
2. **Build the release**, from the development checkout (whose `.venv` and `node_modules` are the package source):
   ```sh
   .venv/bin/python -m studio.environment build-release <revision> --label <label>
   ```
   This:
   - exports the revision with `git archive` into a staging folder;
   - checks that the installed Node packages match the revision's `package-lock.json`;
   - renames the folder to its final name;
   - creates `.venv` with the same interpreter the checkout's `.venv` was made from (version checked) and clones its `site-packages`, so no package is downloaded;
   - verifies that the interpreter reports the release's own prefix, that `pip freeze --all` is identical to the source's, and that nothing in `site-packages` still names the source environment;
   - clones `node_modules`, writes `RELEASE.json` and removes write permission from the code.

   A failed build deletes the folder. A folder without `RELEASE.json` is never started.
3. **Test the exact candidate:** unit, TypeScript, production build, browser regression and a real-browser check. They run against a pristine `git archive` of the same revision whose code hash equals the release's, using the release's own interpreter.
4. **Switch an environment:** `clipr stop <env>`, then `clipr switch <env> --release <id>` (rebuilds that environment's web interface for the release), then `clipr start <env>`, then `clipr status`.
5. Before switching an environment with data, take its snapshot (`python -m studio.backup snapshot` or the dev snapshot script), as for every restart.

## Rollback procedure

- **To the previous release:**
  1. `clipr stop <env>`;
  2. `clipr switch <env> --release <previous id>`;
  3. `clipr start <env>`.

  Releases are never modified, so the previous one is exactly what ran before. Verified: the experimental environment, switched back from an experimental release to the candidate, rendered byte-identically to the dev baseline.
- **Database compatibility.** The new code only adds tables (`export_outdated`, `export_identity`) and never changes existing ones. Verified: the live revision's code (`dc15cbc`) opens a database the new code has written, and lists its projects and exports.
- **Back to the pre-isolation development Studio:** stop `dev`, then start the old launcher `storage/dev/sprint26/serve.sh` (api, worker, web) from the checkout. Its storage was copied, not moved, and is unchanged: the snapshot check still matches `pre-isolation-20261211-224836`.
- **Removing a release:** `python -m studio.environment remove-release <id>` refuses a release any environment still uses.

## Migrating the live Studio

Not done; needs the owner's approval. Planned steps:
1. Wait for an idle queue. Take a verified backup with `python -m studio.backup snapshot`, keeping `~/CliprBackups/v0.1.0-mvp-20261211`.
2. Stop the live Studio.
3. Build the release the owner chooses.
4. Copy `storage/studio` and `storage/ai` into the stable environment's storage. `clipr create stable … --from-studio --from-state` does this with SQLite backups and file clones, and checks integrity and every table's row count. The existing test environment is recreated for this.
5. Write the live keys into `environments/stable/config.env` (mode 600), from the current `.env`.
6. Run `clipr switch stable` to ports 8010/3011, build the web interface and start it.
7. Repeat the 44-clip caption comparison and an export check.

The repository's `storage/studio` stays as the fallback, unchanged.

## Disk usage

Measured December 11, 2026, with 47–49 GB free on the internal volume (228 GB, APFS).

| Item | Logical size | Space actually used |
| --- | --- | --- |
| One release: code, `.venv` clone (444 MB), `node_modules` clone (463 MB) | about 0.95 GB | about 20 MB |
| One web build per environment | about 35 MB | about 35 MB |
| Shared models (Whisper, Sherpa model and runtime, YAMNet, tokenizers, Ollama models, YuNet) | 8.6 GB | about 11 MB |
| dev storage (copied from `storage/dev/sprint26`) | about 2 MB | about 2 MB |
| Live storage, when migrated (`storage/studio` 1.0 GB, `storage/ai` 4 MB) | 1.0 GB | near zero as clones; grows only as files change |

APFS clones share blocks with the original until one side changes, which is why logical sizes far exceed what is used. The "used" column comes from free space measured before and after each step:
- building a release: 19 MB;
- setting up the models: 11 MB;
- creating dev with its web build: 60 MB.

Over the whole hour, including two releases, three environments, ten test renders and the rest of the machine's activity, free space fell by 0.8 GB. That total includes other activity, so it is an upper bound.

## Verification, December 11, 2026

Exact commands and outputs are in [WORK_LOG.md](WORK_LOG.md) (runtime isolation entry). Evidence images are in `storage/dev/isolation-evidence/` (outside Git).

| Check | Result |
| --- | --- |
| Experimental change (red caption outline, disposable worktree) | Rendered only in the experimental environment: video fingerprint `b9d4eb90…` against `e64961ab…`; audio identical |
| Dev and stable test renders before and after the experiment | Byte-identical: same decoded frames, same audio, same file hash `2034c3ca…` |
| Worker and subprocess paths | Services run from the release folder; each job log's first line names the release root, the release's `.venv` interpreter, its code hash, environment and configuration file |
| Code change under a running worker | Refused: "The code in … changed after this worker started … the job was not run". `/api/runtime` reports `unchanged: false`; `clipr start` refuses the modified release |
| Database isolation | dev configuration on stable storage, stable on dev storage, a launch without a name on dev storage, and dev on the live storage: all refused. Live database unchanged, no new tables, no marker |
| Configuration isolation | All `config.env` mode 600. No live-only setting (remote host, YouTube token, Gemini quota and so on) in any environment's processes. Gemini and YouTube keys empty, Discover live and render-first off |
| Model sharing | Both environments find Sherpa, Whisper and the face model in `~/Clipr/models`. A Sherpa transcription ran from the read-only folder; writes there are refused |
| Rollback compatibility | Release rollback reproduces the baseline render exactly; `dc15cbc` code opens the new database; old dev storage unchanged |
