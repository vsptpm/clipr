"""Local editorial selector (EDT-013). Experimental and opt-in: nothing here runs unless a local model is configured.

A transcript window is sent to a language model on this computer, which chooses among the candidate moments made by
`highlights.candidates` and answers with candidate ids (`r00042+3`: a start row and how many rows follow). It never gives
a time. The answer is constrained to a JSON schema whose candidate field is an enum of the ids offered in that window, so
the model cannot name an id it was not shown, and `highlights.resolve` still checks every one, because a grammar is not a
proof of correctness.

The runtime is Ollama, started by Clipr as its own child on a private loopback port, with its own model folder, no cloud
and one model loaded. It is stopped when the stage ends or is cancelled. Clipr never pulls a model: a model that is not
already on disk with the pinned digest is refused. Without `CLIPR_LOCAL_SELECTOR_MODEL` nothing changes and Gemini stays
the optional provider it was.

Windows are cut by tokens, measured with the model's own tokenizer file when one is configured, so a request never runs
past the context, which Ollama would otherwise truncate without saying so.
"""
import json
import os
import re
import socket
import subprocess
import time
import urllib.error
import urllib.request
from contextlib import contextmanager
from pathlib import Path

from . import highlights
from .workspace import Cancelled, stop_tree

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MODEL = "qwen3:4b-instruct-2507-q4_K_M"
# Model layers of the approved artifacts, read from the registry manifests at approval time.
# Only these may load. Approvals: Qwen3 (December 9, English selector); Gemma 3 4B (Malayalam editorial and vision evaluation)
# and Qwen3.5 2B (vision evaluation), December 10. Gemma 3 is under the Gemma Terms of Use; the Qwen models are Apache-2.0.
PINNED = {"qwen3:4b-instruct-2507-q4_K_M": "sha256:85e4a5b7b8ef0e48af0e8658f5aaab9c2324c76c1641493f4d1e25fce54b18b9",
          "gemma3:4b-it-q4_K_M": "sha256:f06e91e18fc74295d0c781bf91622508c75655e2c18ed869d52447ffe1e667e1",
          "qwen3.5:2b-q4_K_M": "sha256:20cb277f0967ace47b0b5d5658e5e494a88937f7378b74b5a266496400938f4c"}
# Models approved for evaluation only: never offered to Studio as the highlight selector.
EVALUATION_ONLY = frozenset({"gemma3:4b-it-q4_K_M", "qwen3.5:2b-q4_K_M"})
LINE = re.compile(r"^(r\d{5})\|[^|]*\|([^|]*)\|", re.M)


class LocalModelError(ValueError):
    """The local model is not configured, not on disk, or did not answer."""


# The approved model was chosen and measured for English (EDT-013 stage 0 and 1); other languages need their own approval.
LANGUAGES = ("en",)
LANGUAGE_NAMES = dict(en="English", ml="Malayalam", hi="Hindi", mixed="mixed Malayalam and English")


def language_refusal(language=None, document=None):
    """Why the local selector must not run on this project language or transcript document, or None when it may (EDT-015)."""
    from .language import base
    def named(tag):
        return LANGUAGE_NAMES.get(base(tag), tag)
    allowed = " or ".join(LANGUAGE_NAMES.get(tag, tag) for tag in LANGUAGES)
    if language is not None and base(language) not in LANGUAGES:
        return f"The local highlight model is approved for {allowed} transcripts only; this project is set to {named(language)}."
    found = (document or {}).get("language") or {}
    for key in ("requested", "declared", "detected"):
        if found.get(key) and base(found[key]) not in LANGUAGES:
            return f"The local highlight model is approved for {allowed} transcripts only; this transcript is {named(found[key])}."
    shares = found.get("scripts") or {}
    if shares and shares.get("LATIN", 0) < 0.5:
        return f"The local highlight model is approved for {allowed} transcripts only; most of this transcript is not in Latin script."
    return None


def settings():
    """Configuration from the environment. `model` is None when the selector is off."""
    def number(name, default):
        value = int(os.getenv(name, default))
        if value <= 0:
            raise ValueError(f"{name} must be positive")
        return value
    base = ROOT/"storage"/"models"/"ollama"
    return dict(model=os.getenv("CLIPR_LOCAL_SELECTOR_MODEL", "").strip() or None,
                binary=Path(os.getenv("CLIPR_OLLAMA_BIN") or base/"runtime"/"ollama"),
                models=Path(os.getenv("CLIPR_OLLAMA_MODELS") or base/"models"),
                tokenizer=Path(os.getenv("CLIPR_LOCAL_SELECTOR_TOKENIZER") or ROOT/"storage"/"models"/"tokenizers"/"qwen3"/"tokenizer.json"),
                context=number("CLIPR_LOCAL_SELECTOR_CONTEXT", 4096), output=number("CLIPR_LOCAL_SELECTOR_OUTPUT_TOKENS", 640),
                seed=number("CLIPR_LOCAL_SELECTOR_SEED", 7), timeout=number("CLIPR_LOCAL_SELECTOR_TIMEOUT_SECONDS", 300))


# ---- model artifacts ---------------------------------------------------------------------------------------

def manifest_path(models, name):
    repository, _, tag = name.partition(":")
    namespace, _, repository = repository.rpartition("/")
    return Path(models)/"manifests"/"registry.ollama.ai"/(namespace or "library")/repository/(tag or "latest")


def verify(models, name, check_hashes=False):
    """The model's layers on disk: {digest, sizeBytes, layers}. Refuses a model that is missing, incomplete or not the pinned one.

    `check_hashes` recomputes every blob's SHA-256 (seconds for a 2.5 GB model); otherwise sizes are compared.
    """
    import hashlib
    if name not in PINNED:
        raise LocalModelError(f"Local model {name} is not an approved model")
    path = manifest_path(models, name)
    if not path.is_file():
        raise LocalModelError(f"Local model {name} is not on disk. Clipr does not download models; see docs/LOCAL_SELECTOR.md")
    manifest = json.loads(path.read_text(encoding="utf-8"))
    layers = [manifest["config"], *manifest["layers"]]
    model = next((layer["digest"] for layer in manifest["layers"] if layer["mediaType"].endswith(".model")), None)
    if model != PINNED[name]:
        raise LocalModelError(f"Local model {name} is not the approved build")
    for layer in layers:
        blob = Path(models)/"blobs"/layer["digest"].replace(":", "-")
        if not blob.is_file() or blob.stat().st_size != layer["size"]:
            raise LocalModelError(f"Local model {name} is incomplete on disk")
        if check_hashes:
            digest = hashlib.sha256()
            with blob.open("rb") as handle:
                for chunk in iter(lambda: handle.read(1 << 20), b""):
                    digest.update(chunk)
            if "sha256:"+digest.hexdigest() != layer["digest"]:
                raise LocalModelError(f"Local model {name} has a damaged layer")
    return dict(digest=model, sizeBytes=sum(layer["size"] for layer in layers), layers=len(layers))


# ---- token budget ------------------------------------------------------------------------------------------

def token_counter(path):
    """A function counting tokens of text with the model's tokenizer, or a deliberately high estimate without one."""
    try:
        from tokenizers import Tokenizer
        tokenizer = Tokenizer.from_file(str(path))
        return lambda text: len(tokenizer.encode(text, add_special_tokens=False).ids), "tokenizer:"+Path(path).parent.name
    except Exception:
        # ASCII at 2.5 bytes a token and a token per byte otherwise, as in highlights.reserve_estimate.
        def estimate(text):
            data = text.encode()
            plain = sum(byte < 128 for byte in data)
            return int(plain/2.5)+(len(data)-plain)+1
        return estimate, "estimate"


def window_rules(rules=None, count=None, row_list=None, minimum=15, maximum=60, excluded=()):
    """`highlights.build` window rules that keep each request inside the context, with room for the instruction and answer.

    With `row_list` each row costs the tokens of its rendered candidate line (id, clock, the endings allowed from it and
    the text), with endings worked out over the whole transcript: never fewer than a window offers, so an upper bound.
    Without it, a flat allowance is used. The instruction is measured, not assumed.
    """
    rules = rules or settings()
    count, name = count or token_counter(rules["tokenizer"])
    template = 60                                                # chat template and role markers
    if row_list:
        os.environ.setdefault("CLIPR_HIGHLIGHT_PROMPT", "v3")
        instruction = count(highlights.prompt(row_list, (0, 0), minimum, maximum, highlights.settings()["perWindow"],
                                              excluded=excluded)["system"])+template
        ends = highlights.candidates(row_list, (0, len(row_list)-1), minimum, maximum, excluded=excluded)
        line = {row["id"]: count(f"{row['id']}|{highlights.clock(row['start'])}|"
                                 f"{' '.join(f'+{end-index}' for end in ends.get(index, ())) or '-'}|{row['text']}")+1
                for index, row in enumerate(row_list)}
        cost, label = (lambda row: line[row["id"]]), "lines"
    else:
        instruction = 520+template
        cost, label = (lambda row: count(row["text"])+30), "text+30"
    budget = rules["context"]-rules["output"]-instruction
    if budget < 500:
        raise ValueError("The local context is too small for a transcript window")
    return dict(seconds=1800, overlap=60, characters=budget, cost=cost, costName=f"{name}:{label}/{budget}")


# ---- the runtime --------------------------------------------------------------------------------------------

def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


@contextmanager
def runtime(rules=None, cancelled=None, start_timeout=60):
    """A private Ollama server for one stage: its own port, model folder and home, no cloud, one model. Stopped on exit."""
    rules = rules or settings()
    binary = Path(rules["binary"])
    if not binary.is_file():
        raise LocalModelError(f"The local runtime is not installed at {binary}")
    with heavy_slot(cancelled):
        admit(rules)
        with _serve(rules, binary, cancelled, start_timeout) as server:
            yield server


def admit(rules):
    """Refuse to start the model when available memory is below its measured need plus a margin (INF-013)."""
    import psutil
    need = int(os.getenv("CLIPR_LOCAL_SELECTOR_MIN_AVAILABLE_MB", "3800")) << 20
    available = psutil.virtual_memory().available
    if need and available < need:
        from .workspace import ResourceLimit
        raise ResourceLimit(f"The local model needs about {need >> 20} MB of available memory; {available >> 20} MB is available. "
                            "Close other heavy work and try again.")


@contextmanager
def heavy_slot(cancelled=None):
    """One heavy local model at a time across processes (INF-013): waits for any other holder, checking for cancellation."""
    import sqlite3
    from .routing import state_dir
    db = sqlite3.connect(state_dir()/"heavy-model.lock.sqlite3", timeout=0.5)
    try:
        while True:
            try:
                db.execute("BEGIN IMMEDIATE")
                break
            except sqlite3.OperationalError:
                if cancelled and cancelled():
                    raise Cancelled() from None
        yield
    finally:
        db.close()


@contextmanager
def _serve(rules, binary, cancelled, start_timeout):
    port = free_port()
    home = Path(rules["models"]).parent/"home"
    home.mkdir(parents=True, exist_ok=True)
    env = {key: value for key, value in os.environ.items() if not key.startswith(("OLLAMA_", "GEMINI", "GOOGLE"))}
    env.update(HOME=str(home), USERPROFILE=str(home), OLLAMA_HOST=f"127.0.0.1:{port}", OLLAMA_MODELS=str(rules["models"]),
               OLLAMA_NO_CLOUD="1", OLLAMA_NUM_PARALLEL="1", OLLAMA_MAX_LOADED_MODELS="1", OLLAMA_KEEP_ALIVE="10m",
               OLLAMA_NOPRUNE="1",
               # llama-server otherwise keeps every finished window's state in a host-memory prompt cache of up to 8 GiB:
               # measured 4.9-5.7 GB footprint over a 9-11 window run against about 3.4 GB of weights, KV and buffers.
               LLAMA_ARG_CACHE_RAM="0")
    log = (home/"serve.log").open("ab")
    process = subprocess.Popen([str(binary), "serve"], env=env, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
    url = f"http://127.0.0.1:{port}"
    try:
        deadline = time.monotonic()+start_timeout
        while True:
            if process.poll() is not None:
                raise LocalModelError(f"The local runtime stopped on start (exit {process.returncode}); see {home/'serve.log'}")
            if cancelled and cancelled():
                raise Cancelled()
            try:
                with urllib.request.urlopen(url+"/api/version", timeout=2) as response:
                    version = json.loads(response.read())["version"]
                break
            except (OSError, ValueError):
                if time.monotonic() > deadline:
                    raise LocalModelError("The local runtime did not start in time") from None
                time.sleep(0.25)
        yield dict(url=url, pid=process.pid, version=version, process=process)
    finally:
        if process.poll() is None:
            stop_tree(process)
        process.wait()
        log.close()


# ---- the caller ---------------------------------------------------------------------------------------------

def offered(request):
    """Candidate ids printed in a v3 request, in order."""
    ids = []
    for row, ends in LINE.findall(request["text"]):
        ids += [f"{row}{end}" for end in ends.split() if end.startswith("+")]
    return ids


def schema(request, count):
    """The request's schema with the candidate field closed to the offered ids and every text bounded."""
    ids = offered(request)
    item = {"type": "object", "required": ["candidate", "title", "reason", "topic", "score"], "additionalProperties": False,
            "properties": {"candidate": {"type": "string", "enum": ids}, "title": {"type": "string", "maxLength": 80},
                           "reason": {"type": "string", "maxLength": 220}, "topic": {"type": "string", "maxLength": 40},
                           "score": {"type": "integer", "minimum": 0, "maximum": 100}}}
    return {"type": "object", "required": ["highlights"], "additionalProperties": False,
            "properties": {"highlights": {"type": "array", "items": item, "maxItems": count}}}


def chat(server, model, system, user, schema=None, rules=None, images=(), report=None, label="request", think=None, output=None,
         sampling=None):
    """One streamed, schema-constrained chat request to a running local server. Returns (answer, usage).

    `images` are base64 strings attached to the user message (vision models only). `sampling` overrides sampling options
    for research probes only (EDT-013 stage 2: Gemma's repetition aborts). `report(progress, detail)` is called
    about once a second while tokens arrive and may raise Cancelled. Raises LocalModelError on any failure or a cut answer.
    """
    rules = rules or settings()
    report = report or (lambda progress=None, detail=None: None)
    message = dict(role="user", content=user)
    if images:
        message["images"] = list(images)
    body = dict(model=model, stream=True, keep_alive="10m",
                messages=([dict(role="system", content=system)] if system else [])+[message],
                options=dict(temperature=0, seed=rules["seed"], num_ctx=rules["context"], num_predict=output or rules["output"],
                             repeat_penalty=1, presence_penalty=0) | dict(sampling or {}))   # packages ship their own sampling defaults
    if schema is not None:
        body["format"] = schema
    if think is not None:
        body["think"] = think
    post = urllib.request.Request(server["url"]+"/api/chat", data=json.dumps(body).encode(), method="POST",
                                  headers={"Content-Type": "application/json"})
    started, text, final, tokens, beat = time.monotonic(), [], None, 0, 0.0
    try:
        with urllib.request.urlopen(post, timeout=rules["timeout"]) as response:
            for line in response:
                if not line.strip():
                    continue
                chunk = json.loads(line)
                if "error" in chunk:
                    tail = "".join(text)[-160:]
                    raise LocalModelError(f"Local model error: {str(chunk['error'])[:200]}" +
                                          (f" after {tokens} tokens, ending {tail!r}" if tail else ""))
                text.append((chunk.get("message") or {}).get("content", ""))
                tokens += 1
                if time.monotonic()-beat >= 1:
                    beat = time.monotonic()
                    report(None, f"{label}: {tokens} tokens written")    # raises Cancelled on request
                if chunk.get("done"):
                    final = chunk
                    break
    except urllib.error.HTTPError as exc:
        raise LocalModelError(f"Local model refused the request (HTTP {exc.code}): {exc.read()[:200]!r}") from None
    except (urllib.error.URLError, socket.timeout, TimeoutError) as exc:
        raise LocalModelError(f"Local model did not answer: {exc}") from None
    if final is None:
        raise LocalModelError("Local model stopped before finishing its answer")
    usage = dict(model=model, local=True, promptTokens=final.get("prompt_eval_count"), outputTokens=final.get("eval_count"),
                 doneReason=final.get("done_reason"), seconds=round(time.monotonic()-started, 3),
                 **{key: round(final[name]/1e9, 3) for key, name in (("loadSeconds", "load_duration"), ("promptSeconds", "prompt_eval_duration"),
                                                                   ("outputSeconds", "eval_duration")) if final.get(name)})
    if final.get("done_reason") == "length":
        raise LocalModelError(f"Local answer for {label} ran past {output or rules['output']} tokens")
    # Ollama drops the start of a prompt that does not fit the context, silently, system instructions first.
    if (usage["promptTokens"] or 0)+(output or rules["output"]) > rules["context"]:
        raise LocalModelError(f"The prompt for {label} took {usage['promptTokens']} tokens and may have been cut to fit the "
                              f"{rules['context']}-token context")
    raw = "".join(text)
    if schema is None:
        return raw, usage
    try:
        answer = json.loads(raw)
    except ValueError:
        raise LocalModelError("Local answer is not JSON") from None
    if not isinstance(answer, dict):
        raise LocalModelError("Local answer is not an object")
    return answer, usage


def caller(server, model, rules=None, count_tokens=None, per_window=None):
    """A `highlights.build` caller for one running local server. Streams the answer so progress and cancellation are seen."""
    rules = rules or settings()
    count_tokens = count_tokens or token_counter(rules["tokenizer"])[0]
    per_window = per_window or highlights.settings()["perWindow"]

    def call(request):
        if request.get("version") != highlights.PROMPT_VERSION_3:
            raise LocalModelError("The local selector answers only the candidate wording (CLIPR_HIGHLIGHT_PROMPT=v3)")
        ids = offered(request)
        if not ids:
            return dict(highlights=[], usage=dict(model=model, local=True, skipped="no candidates in this part"))
        size = count_tokens(request["system"])+count_tokens(request["text"])+40
        if size+rules["output"] > rules["context"]:
            raise LocalModelError(f"Part {request['window']} needs {size} prompt tokens, over the local context")
        answer, usage = chat(server, model, request["system"], request["text"], schema(request, per_window), rules,
                             report=request.get("report"), label=f"part {request['window']}")
        usage.update(estimatedPromptTokens=size, candidatesOffered=len(ids))
        answer["usage"] = usage
        return answer
    return call


def model_id(rules, server, verified):
    """Stage identity: runtime version, model, pinned layer, context, sampling and token budget."""
    return (f"local-ai:ollama-{server['version']}:{rules['model']}@{verified['digest'].split(':')[-1][:12]}"
            f":ctx{rules['context']}:out{rules['output']}:t0:s{rules['seed']}")


# ---- deterministic baseline ---------------------------------------------------------------------------------

def baseline(transcript):
    """A no-model caller for comparison: in each part, the offered candidates densest in distinctive words, not overlapping.

    A rule, not a judgement. It shows what the candidate machinery gives with no model at all.
    """
    row_list = highlights.rows(transcript)
    weight = highlights.weigher(row_list)
    per_window = highlights.settings()["perWindow"]

    def call(request):
        scored = []
        for candidate in offered(request):
            start, extra = candidate[1:].split("+")
            start, end = int(start), int(start)+int(extra)
            words = [term for row in row_list[start:end+1] for term in highlights.terms(row["text"])]
            if not words:
                continue
            seconds = max(row_list[end]["end"]-row_list[start]["start"], 1.0)
            density = sum(weight(term) for term in set(words))/seconds
            question = row_list[start]["text"].rstrip().endswith("?")
            flags = highlights.narrative_flags(row_list, start, end)
            scored.append((density*(1.15 if question else 1.0)*(0.7 if flags else 1.0), start, end, candidate))
        chosen = []
        for value, start, end, candidate in sorted(scored, reverse=True):
            if all(end < a or start > b for _, a, b in chosen):
                chosen.append((candidate, start, end))
            if len(chosen) == per_window:
                break
        top = max((item[0] for item in scored), default=1.0) or 1.0
        values = {item[3]: item[0] for item in scored}
        return dict(highlights=[dict(candidate=candidate, title=" ".join(row_list[start]["text"].split()[:8]),
                                     reason="densest in distinctive words (rule)", topic="",
                                     score=round(60*values[candidate]/top)) for candidate, start, end in chosen])
    return call
