"""Isolated Studio environments (INF-020): releases, environments and their launcher.

    ~/Clipr/
      releases/<id>/            pinned code from `git archive`, its own .venv and node_modules, RELEASE.json;
                                engine/ and studio/ are read-only once built
      environments/<name>/      config.env (mode 600), storage/{studio,state} with environment markers,
                                storage/models -> ../../../models, logs/, run/, current -> ../../releases/<id>
      models/                   approved model files, shared read-only (APFS clones of the originals)
      bin/clipr                 the launcher: runs each environment's own release code

Commands (development checkout or a release's Python):

    python -m studio.environment build-release <git revision> [--label NAME]
    python -m studio.environment setup-models
    python -m studio.environment create <name> --release <id> --api-port N --web-port N [--from-studio DIR --from-state DIR]
    python -m studio.environment build-web <name>
    python -m studio.environment start|stop|verify <name>
    python -m studio.environment switch <name> --release <id>
    python -m studio.environment status
    python -m studio.environment install

Every service and subprocess gets an explicit working folder and a clean environment: the essentials (PATH with the
pinned FFmpeg and Node, HOME, USER, TMPDIR, locale) plus the environment's own configuration file. Nothing is
inherited from the shell that started it, and nothing is read from a repository `.env`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import signal
import socket
import stat
import subprocess
import sys
import tarfile
import time
import urllib.request
from pathlib import Path
from uuid import uuid4

from engine import runtime

HOME = Path(os.getenv("CLIPR_HOME") or Path.home()/"Clipr")
RELEASES, ENVIRONMENTS, MODELS, BIN = HOME/"releases", HOME/"environments", HOME/"models", HOME/"bin"
SITE = Path("lib")/f"python{sys.version_info.major}.{sys.version_info.minor}"/"site-packages"
# Approved model files shared read-only by every environment: (name under ~/Clipr/models, source in a checkout).
MODEL_SOURCES = (("faster-whisper-small", "storage/models/faster-whisper-small"), ("sherpa-ml", "storage/models/sherpa-ml"),
                 ("sherpa-runtime", "storage/models/sherpa-runtime"), ("yamnet", "storage/models/yamnet"),
                 ("tokenizers", "storage/models/tokenizers"), ("ollama-models", "storage/models/ollama/models"),
                 ("face_detection_yunet_2026may.onnx", "models/face_detection_yunet_2026may.onnx"))
# Off in every environment unless the owner changes its configuration: live Discover requests (DSC-010), render-first
# scheduling (INF-015), the local AI selector, Gemini. The experimental editorial ranking has no switch: Studio never
# calls it (engine/candidate_fusion.py).
SAFE_DEFAULTS = {"GEMINI_API_KEY": "", "CLIPR_GEMINI_FREE_PROJECT": "", "CLIPR_YOUTUBE_API_KEY": "", "CLIPR_YOUTUBE_MOCK": "1",
                 "CLIPR_DISCOVER_LIVE": "0", "CLIPR_STUDIO_RENDER_FIRST": "0", "CLIPR_LOCAL_SELECTOR_MODEL": ""}


class EnvironmentError_(RuntimeError):
    pass


def run(command, **options):
    """A subprocess with an explicit working folder; raises with its output when it fails."""
    if "cwd" not in options:
        raise ValueError("every subprocess needs an explicit working folder")
    done = subprocess.run(command, capture_output=True, text=True, stdin=subprocess.DEVNULL, **options)
    if done.returncode:
        raise EnvironmentError_(f"{command[0]} failed ({done.returncode}): {(done.stderr or done.stdout)[-1500:]}")
    return done.stdout


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def clone(source, target):
    """Copy a file or folder as an APFS clone (no extra space until changed); falls back to a plain copy elsewhere."""
    target.parent.mkdir(parents=True, exist_ok=True)
    flags = ["-c"] if sys.platform == "darwin" else []
    if Path(source).is_dir():
        target.mkdir(parents=True, exist_ok=True)
        run(["cp", *flags, "-pR", f"{source}/.", str(target)], cwd=target.parent)
    else:
        run(["cp", *flags, "-p", str(source), str(target)], cwd=target.parent)


def lock(path):
    """Remove write permission from a file or a whole folder."""
    path = Path(path)
    items = [path] if path.is_file() else [*path.rglob("*"), path]
    for item in items:
        if not item.is_symlink():
            item.chmod(stat.S_IMODE(item.stat().st_mode) & ~0o222)


def unlock(path):
    path = Path(path)
    for item in [path, *(path.rglob("*") if path.is_dir() else [])]:
        if not item.is_symlink():
            item.chmod(stat.S_IMODE(item.stat().st_mode) | 0o200)


# ---- releases ------------------------------------------------------------------------------------------------

def venv_python_record(python, cwd):
    return json.loads(run([str(python), "-I", "-c", "import json,sys,platform; print(json.dumps(dict(prefix=sys.prefix,"
                           "base=sys.base_prefix,executable=sys.executable,version=platform.python_version())))"], cwd=cwd))


def freeze(python, cwd):
    return run([str(python), "-I", "-m", "pip", "freeze", "--all", "--disable-pip-version-check"], cwd=cwd)


def audit_venv(venv, old_prefix):
    """Places in a cloned environment that still name the environment it was copied from."""
    needle = str(old_prefix).encode()
    hits = []
    for path in (Path(venv)/SITE).rglob("*"):
        if path.is_file() and not path.is_symlink() and path.suffix in (".pth", ".json", ".txt", ".cfg", ".py", ".so", ".dylib", "") \
                and path.stat().st_size < 64 << 20:
            try:
                if needle in path.read_bytes():
                    hits.append(str(path.relative_to(venv)))
            except OSError:
                continue
    return hits


def build_venv(target, source_venv, cwd):
    """A new Python environment with exactly the packages of `source_venv`, without downloading anything.

    The interpreter is the one `source_venv` was made from (checked by version). The package folder is cloned, not the
    whole environment: `bin/` scripts and `pyvenv.cfg` name their own location and are made fresh by `venv`. Afterwards
    the new interpreter must report its own prefix, every package must be the same version, and nothing in the package
    folder may still name the source environment."""
    config = dict(line.split(" = ", 1) for line in (Path(source_venv)/"pyvenv.cfg").read_text().splitlines() if " = " in line)
    base = Path(config["home"])/f"python{config['version'].rsplit('.', 1)[0]}"
    run([str(base), "-m", "venv", "--without-pip", str(target)], cwd=cwd)
    shutil.rmtree(Path(target)/SITE)
    clone(Path(source_venv)/SITE, Path(target)/SITE)
    record = venv_python_record(Path(target)/"bin"/"python", cwd)
    if Path(record["prefix"]).resolve() != Path(target).resolve() or record["version"] != config["version"]:
        raise EnvironmentError_(f"The new environment's interpreter is not its own: {record}")
    source_packages, packages = freeze(Path(source_venv)/"bin"/"python", cwd), freeze(Path(target)/"bin"/"python", cwd)
    if source_packages != packages:
        raise EnvironmentError_("Package versions differ from the source environment")
    hits = audit_venv(target, Path(source_venv).resolve())
    if hits:
        raise EnvironmentError_(f"The cloned packages still name {source_venv}: {hits[:10]}")
    return dict(python=record, packages=hashlib.sha256(packages.encode()).hexdigest(), packageCount=len(packages.splitlines()))


def build_release(revision, repo, label=None):
    """Build an immutable release directory from one Git revision of `repo`."""
    repo = Path(repo).resolve()
    full = run(["git", "rev-parse", "--verify", f"{revision}^{{commit}}"], cwd=repo).strip()
    short = full[:12]
    tree = run(["git", "rev-parse", f"{full}^{{tree}}"], cwd=repo).strip()
    name = f"{label}-{short}" if label else short
    final = RELEASES/name
    if final.exists():
        raise EnvironmentError_(f"Release {name} already exists")
    stage = RELEASES/f".staging-{name}-{uuid4().hex[:8]}"
    stage.mkdir(parents=True)
    try:
        archive = stage/"source.tar"
        run(["git", "archive", "--format=tar", "-o", str(archive), full], cwd=repo)
        with tarfile.open(archive) as tar:
            tar.extractall(stage, filter="data")
        archive.unlink()
        lock_file = "apps/web/package-lock.json"
        if sha256_file(stage/lock_file) != sha256_file(repo/lock_file) or not (repo/"apps/web/node_modules/.package-lock.json").is_file():
            raise EnvironmentError_("The checkout's installed Node packages are not the ones this revision locks")
        # The folder gets its final name before the Python environment is made, so the environment names its own
        # location. Until RELEASE.json is written the folder is not a release: nothing starts from it.
        stage.rename(final)
    except BaseException:
        shutil.rmtree(stage, ignore_errors=True)
        raise
    try:
        environment = build_venv(final/".venv", repo/".venv", final)
        clone(repo/"apps/web/node_modules", final/"apps/web/node_modules")
        record = dict(release=name, revision=full, short=short, tree=tree, label=label, code=runtime.code_hash(final),
                      built=time.strftime("%Y-%m-%dT%H:%M:%S%z"), source=str(repo), node=shutil.which("node"),
                      packageLock=sha256_file(final/lock_file), **environment)
        (final/runtime.RELEASE_FILE).write_text(json.dumps(record, indent=1)+"\n", encoding="utf-8")
        for part in ("engine", "studio", runtime.RELEASE_FILE):
            lock(final/part)
    except BaseException:
        unlock(final)
        shutil.rmtree(final, ignore_errors=True)
        raise
    return record


def remove_release(name):
    """Delete a release that no environment uses."""
    if not name or "/" in name or name.startswith("."):
        raise EnvironmentError_(f"Invalid release {name!r}")
    used = [path.parent.name for path in ENVIRONMENTS.glob("*/current") if path.resolve() == (RELEASES/name).resolve()] if ENVIRONMENTS.exists() else []
    if used:
        raise EnvironmentError_(f"Release {name} is used by {used}")
    unlock(RELEASES/name)
    shutil.rmtree(RELEASES/name)
    return name


def setup_models(repo):
    """Clone the approved model files into ~/Clipr/models once, verify them, and make them read-only."""
    repo = Path(repo).resolve()
    done = []
    for name, source in MODEL_SOURCES:
        origin, target = repo/source, MODELS/name
        if not origin.exists():
            continue
        if not target.exists():
            clone(origin, target)
        files = [origin] if origin.is_file() else sorted(p for p in origin.rglob("*") if p.is_file() and not p.is_symlink())
        size = 0
        for path in files:
            copy = target if origin.is_file() else target/path.relative_to(origin)
            if path.stat().st_size != copy.stat().st_size or (path.stat().st_size < 1 << 30 and sha256_file(path) != sha256_file(copy)):
                raise EnvironmentError_(f"{copy} differs from {path}")
            size += path.stat().st_size
        lock(target)
        done.append(dict(name=name, files=len(files), bytes=size))
    record = MODELS/"MODELS.json"
    if record.exists():
        unlock(record)
    record.write_text(json.dumps(dict(verified=time.strftime("%Y-%m-%dT%H:%M:%S%z"), models=done), indent=1)+"\n")
    lock(record)
    return done


# ---- environments --------------------------------------------------------------------------------------------

def environment_dir(name):
    if not name or not name.replace("-", "").isalnum():
        raise EnvironmentError_(f"Invalid environment name {name!r}")
    return ENVIRONMENTS/name


def read_config(name):
    path = environment_dir(name)/"config.env"
    values = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        key, sep, value = line.strip().partition("=")
        if sep and not key.startswith("#"):
            values[key.strip()] = value.strip()
    return values


def write_config(path, values):
    staged = path.with_name(path.name+".tmp")
    fd = os.open(staged, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write("# Private configuration of this environment only (INF-020). Mode 600; never copied to another environment.\n")
        for key, value in values.items():
            handle.write(f"{key}={value}\n")
    os.chmod(staged, 0o600)
    staged.replace(path)


def info(name):
    folder = environment_dir(name)
    return json.loads((folder/"environment.json").read_text(encoding="utf-8"))


def release_dir(name):
    folder = environment_dir(name)/"current"
    if not folder.exists():
        raise EnvironmentError_(f"The {name} environment has no release")
    return folder.resolve()


def copy_storage(source, target):
    """Copy a Studio or state folder, verified: SQLite databases through the backup API, files as clones."""
    import sqlite3
    source, target = Path(source), Path(target)
    for path in sorted(source.rglob("*")):
        relative = path.relative_to(source)
        if path.name.endswith(("-wal", "-shm", "-journal")) or path.name == runtime.MARKER or path.is_dir():
            if path.is_dir():
                (target/relative).mkdir(parents=True, exist_ok=True)
            continue
        if path.suffix == ".sqlite3":
            (target/relative).parent.mkdir(parents=True, exist_ok=True)
            with sqlite3.connect(f"file:{path}?mode=ro", uri=True) as old, sqlite3.connect(target/relative) as new:
                old.backup(new)
                if new.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                    raise EnvironmentError_(f"Copied database {relative} failed its integrity check")
                for (table,) in old.execute("SELECT name FROM sqlite_master WHERE type='table'"):
                    if old.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone() != new.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone():
                        raise EnvironmentError_(f"Copied database {relative} differs in table {table}")
        else:
            clone(path, target/relative)
            if sha256_file(path) != sha256_file(target/relative):
                raise EnvironmentError_(f"Copied file {relative} differs")


def create(name, release, api_port, web_port, from_studio=None, from_state=None):
    folder = environment_dir(name)
    if folder.exists():
        raise EnvironmentError_(f"The {name} environment already exists")
    if not (RELEASES/release/runtime.RELEASE_FILE).is_file():
        raise EnvironmentError_(f"No release {release}")
    for other in (ENVIRONMENTS.glob("*/environment.json") if ENVIRONMENTS.exists() else []):
        used = json.loads(other.read_text())
        if {api_port, web_port} & {used["apiPort"], used["webPort"]}:
            raise EnvironmentError_(f"Ports {api_port}/{web_port} overlap the {used['name']} environment")
    studio, state = folder/"storage"/"studio", folder/"storage"/"state"
    for part in (studio, state, folder/"logs", folder/"run"):
        part.mkdir(parents=True)
    if from_studio:
        copy_storage(from_studio, studio)
    if from_state:
        copy_storage(from_state, state)
    runtime.write_marker(studio, name)
    runtime.write_marker(state, name)
    (folder/"storage"/"models").symlink_to(Path("..")/".."/".."/"models")
    (folder/"current").symlink_to(Path("..")/".."/"releases"/release)
    values = dict(CLIPR_ENVIRONMENT=name, CLIPR_ENV_FILE=str(folder/"config.env"), CLIPR_STUDIO_DIR=str(studio), CLIPR_STATE_DIR=str(state),
                  NEXT_PUBLIC_CLIPR_API_PORT=str(api_port), CLIPR_WEB_DIST_DIR=f".next-{name}",
                  CLIPR_STUDIO_ORIGIN_REGEX=rf"http://(127\.0\.0\.1|localhost):{web_port}",
                  CLIPR_STUDIO_SHERPA_MODEL=str(MODELS/"sherpa-ml"), CLIPR_SHERPA_PYTHON=str(MODELS/"sherpa-runtime"/"bin"/"python"),
                  CLIPR_FACE_MODEL=str(MODELS/"face_detection_yunet_2026may.onnx"), CLIPR_YAMNET_DIR=str(MODELS/"yamnet"),
                  CLIPR_OLLAMA_MODELS=str(MODELS/"ollama-models"), CLIPR_LOCAL_SELECTOR_TOKENIZER=str(MODELS/"tokenizers"/"qwen3"/"tokenizer.json"),
                  **SAFE_DEFAULTS)
    write_config(folder/"config.env", values)
    record = dict(name=name, apiPort=api_port, webPort=web_port, created=time.strftime("%Y-%m-%dT%H:%M:%S%z"),
                  ffmpeg=str(Path(shutil.which("ffmpeg", path=pinned_path()) or "ffmpeg")), node=shutil.which("node"),
                  copiedFrom=dict(studio=str(from_studio) if from_studio else None, state=str(from_state) if from_state else None))
    (folder/"environment.json").write_text(json.dumps(record, indent=1)+"\n", encoding="utf-8")
    return record


def pinned_path():
    """PATH for services: the caption-capable FFmpeg and the Node that built the release, then the system."""
    folders = ["/opt/homebrew/opt/ffmpeg-full/bin", "/usr/local/opt/ffmpeg-full/bin"]
    node = shutil.which("node")
    if node:
        folders.append(str(Path(node).parent))
    folders += ["/opt/homebrew/bin", "/usr/bin", "/bin", "/usr/sbin", "/sbin"]
    return os.pathsep.join(folder for folder in folders if Path(folder).is_dir())


def clean_environment(name):
    """Essentials plus this environment's configuration. Nothing from the calling shell."""
    record = info(name)
    path = pinned_path()
    if record.get("node"):
        path = os.pathsep.join([str(Path(record["node"]).parent), path])
    base = dict(PATH=path, HOME=str(Path.home()), USER=os.getenv("USER", ""), TMPDIR=os.getenv("TMPDIR", "/tmp"),
                LANG="en_US.UTF-8", LC_ALL="en_US.UTF-8", PYTHONUNBUFFERED="1", PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1",
                NODE_ENV="production")
    return {**base, **read_config(name)}


def build_web(name):
    """Build the web interface for this environment and release (its port is part of the build)."""
    record, code = info(name), release_dir(name)
    web = code/"apps"/"web"
    if port_open(record["webPort"]):
        raise EnvironmentError_(f"Stop the {name} web interface before rebuilding it")
    keep = {part: (web/part).read_bytes() for part in ("tsconfig.json", "next-env.d.ts") if (web/part).exists()}
    environment = clean_environment(name)
    try:
        run([shutil.which("node", path=environment["PATH"]), "node_modules/next/dist/bin/next", "build"], cwd=web, env=environment)
    finally:
        for part, data in keep.items():
            (web/part).write_bytes(data)
    dist = web/environment["CLIPR_WEB_DIST_DIR"]
    build = dict(release=code.name, distDir=str(dist), buildId=(dist/"BUILD_ID").read_text().strip(), built=time.strftime("%Y-%m-%dT%H:%M:%S%z"))
    (environment_dir(name)/"web-build.json").write_text(json.dumps(build, indent=1)+"\n", encoding="utf-8")
    return build


def port_open(port):
    with socket.socket() as probe:
        probe.settimeout(0.3)
        return probe.connect_ex(("127.0.0.1", port)) == 0


def verify(name):
    """Offline checks before a start: configuration, release code, web build and storage markers."""
    folder, record = environment_dir(name), info(name)
    problems = []
    config = folder/"config.env"
    if stat.S_IMODE(config.stat().st_mode) & 0o077:
        problems.append("config.env is readable by others")
    values = read_config(name)
    code = release_dir(name)
    release = runtime.release(code)
    if not release:
        problems.append(f"{code} is not a release")
    elif release["code"] != runtime.code_hash(code):
        problems.append(f"release {code.name} was modified after it was built")
    if values.get("CLIPR_ENVIRONMENT") != name or values.get("CLIPR_ENV_FILE") != str(config):
        problems.append("config.env names another environment")
    for key in ("CLIPR_STUDIO_DIR", "CLIPR_STATE_DIR"):
        where = Path(values.get(key, ""))
        if not where.is_absolute() or folder not in where.parents:
            problems.append(f"{key} is outside the environment")
        elif runtime.read_marker(where) != name:
            problems.append(f"{key} is not marked for {name}")
    try:
        build = json.loads((folder/"web-build.json").read_text())
        if build["release"] != code.name or not Path(build["distDir"], "BUILD_ID").is_file():
            problems.append("the web interface is not built for this release")
    except (OSError, ValueError, KeyError):
        problems.append("the web interface is not built")
    return dict(name=name, release=code.name, revision=(release or {}).get("revision"), code=(release or {}).get("code"),
                apiPort=record["apiPort"], webPort=record["webPort"], problems=problems)


def start(name):
    checked = verify(name)
    if checked["problems"]:
        raise EnvironmentError_("; ".join(checked["problems"]))
    folder, record, code = environment_dir(name), info(name), release_dir(name)
    if (folder/"run"/"pids.json").exists() and any(alive(entry) for entry in json.loads((folder/"run"/"pids.json").read_text())["services"]):
        raise EnvironmentError_(f"The {name} environment is already running")
    busy = [port for port in (record["apiPort"], record["webPort"]) if port_open(port)]
    if busy:
        raise EnvironmentError_(f"Ports in use: {busy}")
    environment = clean_environment(name)
    python = code/".venv"/"bin"/"python"
    node = shutil.which("node", path=environment["PATH"])
    services = [("api", [str(python), "-m", "uvicorn", "studio.api:app", "--host", "127.0.0.1", "--port", str(record["apiPort"])], code),
                ("worker", [str(python), "-m", "studio.worker"], code),
                ("web", [node, "node_modules/next/dist/bin/next", "start", "--hostname", "127.0.0.1", "--port", str(record["webPort"])],
                 code/"apps"/"web")]
    started = []
    try:
        for service, command, cwd in services:
            log = (folder/"logs"/f"{service}.log").open("ab")
            log.write(f"\n--- {time.strftime('%Y-%m-%d %H:%M:%S')} {code.name} ---\n".encode())
            log.flush()
            process = subprocess.Popen(command, cwd=cwd, env=environment, stdout=log, stderr=subprocess.STDOUT,
                                       stdin=subprocess.DEVNULL, start_new_session=True)
            started.append(dict(service=service, pid=process.pid, cwd=str(cwd), command=command[:3], created=time.time()))
        (folder/"run"/"pids.json").write_text(json.dumps(dict(release=code.name, services=started), indent=1)+"\n")
        deadline = time.monotonic()+90
        identity = None
        while time.monotonic() < deadline:
            try:
                identity = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{record['apiPort']}/api/runtime", timeout=2).read())
                urllib.request.urlopen(f"http://127.0.0.1:{record['webPort']}/", timeout=5).read()
                break
            except OSError:
                if any(not alive(entry) for entry in started):
                    raise EnvironmentError_(f"A service of {name} exited during start; see {folder/'logs'}")
                time.sleep(0.5)
        else:
            raise EnvironmentError_(f"{name} did not answer within 90 s; see {folder/'logs'}")
        if identity.get("environment") != name or identity.get("code") != checked["code"] or identity.get("root") != str(code):
            raise EnvironmentError_(f"{name} started with an unexpected identity: {identity}")
        return dict(checked, services=started, identity=identity)
    except BaseException:
        for entry in started:
            terminate(entry)
        raise


def alive(entry):
    try:
        import psutil
        process = psutil.Process(entry["pid"])
        return process.is_running() and abs(process.create_time()-entry["created"]) < 5 and process.cwd() == entry["cwd"]
    except Exception:
        return False


def terminate(entry, timeout=20):
    """Stop one service, only if the PID still belongs to it (same start time and working folder)."""
    if not alive(entry):
        return False
    os.killpg(entry["pid"], signal.SIGTERM)
    deadline = time.monotonic()+timeout
    while alive(entry) and time.monotonic() < deadline:
        time.sleep(0.2)
    if alive(entry):
        os.killpg(entry["pid"], signal.SIGKILL)
    return True


def stop(name):
    path = environment_dir(name)/"run"/"pids.json"
    if not path.exists():
        return []
    entries = json.loads(path.read_text())["services"]
    stopped = [entry["service"] for entry in [*entries[1:], entries[0]] if terminate(entry)]    # worker and web before the API
    path.unlink()
    return stopped


def switch(name, release):
    if (environment_dir(name)/"run"/"pids.json").exists():
        raise EnvironmentError_(f"Stop the {name} environment first")
    if not (RELEASES/release/runtime.RELEASE_FILE).is_file():
        raise EnvironmentError_(f"No release {release}")
    link = environment_dir(name)/"current"
    staged = link.with_name(f"current.{uuid4().hex[:6]}")
    staged.symlink_to(Path("..")/".."/"releases"/release)
    staged.replace(link)
    return build_web(name)


def status():
    out = []
    for path in sorted(ENVIRONMENTS.glob("*/environment.json")) if ENVIRONMENTS.exists() else []:
        name = path.parent.name
        record, entry = info(name), dict(name=name)
        entry.update(release=release_dir(name).name if (path.parent/"current").exists() else None, ports=[record["apiPort"], record["webPort"]])
        pids = path.parent/"run"/"pids.json"
        entry["running"] = [e["service"] for e in json.loads(pids.read_text())["services"] if alive(e)] if pids.exists() else []
        try:
            identity = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{record['apiPort']}/api/runtime", timeout=2).read())
            entry.update(environment=identity.get("environment"), code=(identity.get("code") or "")[:12], unchanged=identity.get("unchanged"))
        except OSError:
            pass
        out.append(entry)
    return out


WRAPPER = """#!/bin/sh
# Clipr environment launcher (INF-020). Runs each environment's own release code with its own Python.
#   clipr start|stop|verify|build-web <environment>     clipr switch <environment> --release <id>     clipr status
set -eu
HOME_DIR="${CLIPR_HOME:-$HOME/Clipr}"
command="${1:-status}"
case "$command" in
  start|stop|verify|build-web|switch)
    [ $# -ge 2 ] || { echo "usage: clipr $command <environment>" >&2; exit 2; }
    release="$HOME_DIR/environments/$2/current"
    [ -d "$release" ] || { echo "No environment $2" >&2; exit 2; }
    cd "$release" && exec env -i HOME="$HOME" USER="${USER:-}" TMPDIR="${TMPDIR:-/tmp}" PATH="/usr/bin:/bin" CLIPR_HOME="$HOME_DIR" \\
      ./.venv/bin/python -E -s -m studio.environment "$@";;
  status)
    release=$(ls -d "$HOME_DIR"/environments/*/current 2>/dev/null | head -1)
    [ -n "$release" ] || { echo "No environments"; exit 0; }
    cd "$release" && exec env -i HOME="$HOME" USER="${USER:-}" TMPDIR="${TMPDIR:-/tmp}" PATH="/usr/bin:/bin" CLIPR_HOME="$HOME_DIR" \\
      ./.venv/bin/python -E -s -m studio.environment status;;
  *) echo "usage: clipr start|stop|verify|build-web|switch|status [environment]" >&2; exit 2;;
esac
"""


def install():
    BIN.mkdir(parents=True, exist_ok=True)
    path = BIN/"clipr"
    path.write_text(WRAPPER, encoding="utf-8")
    path.chmod(0o755)
    return str(path)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    built = commands.add_parser("build-release")
    built.add_argument("revision")
    built.add_argument("--label")
    built.add_argument("--repo", default=str(runtime.ROOT))
    models = commands.add_parser("setup-models")
    models.add_argument("--repo", default=str(runtime.ROOT))
    made = commands.add_parser("create")
    made.add_argument("name")
    made.add_argument("--release", required=True)
    made.add_argument("--api-port", type=int, required=True)
    made.add_argument("--web-port", type=int, required=True)
    made.add_argument("--from-studio")
    made.add_argument("--from-state")
    for command in ("build-web", "start", "stop", "verify"):
        commands.add_parser(command).add_argument("name")
    moved = commands.add_parser("switch")
    moved.add_argument("name")
    moved.add_argument("--release", required=True)
    commands.add_parser("remove-release").add_argument("release")
    commands.add_parser("status")
    commands.add_parser("install")
    args = parser.parse_args(argv)
    try:
        if args.command == "build-release":
            result = build_release(args.revision, args.repo, args.label)
        elif args.command == "setup-models":
            result = setup_models(args.repo)
        elif args.command == "create":
            result = create(args.name, args.release, args.api_port, args.web_port, args.from_studio, args.from_state)
        elif args.command == "build-web":
            result = build_web(args.name)
        elif args.command == "start":
            result = start(args.name)
        elif args.command == "stop":
            result = stop(args.name)
        elif args.command == "verify":
            result = verify(args.name)
        elif args.command == "switch":
            result = switch(args.name, args.release)
        elif args.command == "install":
            result = install()
        elif args.command == "remove-release":
            result = remove_release(args.release)
        else:
            result = status()
    except EnvironmentError_ as exc:
        raise SystemExit(f"clipr: {exc}")
    print(json.dumps(result, indent=1, default=str))
    return result


if __name__ == "__main__":
    main()
