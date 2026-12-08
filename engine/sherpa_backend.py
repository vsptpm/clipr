"""Opt-in, experimental Malayalam recognition with the pinned Sherpa-ONNX IndicConformer INT8 model (CAP-012).

Nothing here is a default and nothing is downloaded. The owner opts in by placing the pinned artifacts in a folder
named by CLIPR_STUDIO_SHERPA_MODEL, with `sherpa-onnx==1.12.38` importable by the interpreter CLIPR_SHERPA_PYTHON (or
this one). Recognition runs in a separate isolated process (`python -I sherpa_worker.py`), so the runtime never enters
Clipr's own environment.

Timing provenance. Speech is first gated by the Silero voice detector bundled with faster-whisper, so silence and
music are never decoded (the cause of invented words in CAP-013). Each caption segment spans one detected speech
region: its start and end come from the voice detector, not from recognised words. The CTC model's token emission
points are kept as `native` evidence, labelled `recognised-token-point`, and are not turned into word times, because
a token point is not a word boundary (MALAYALAM_HYBRID_RESEARCH.md). Captions built from these segments therefore have
no word highlighting; any split inside a segment is an estimate shared out by text length.

Measured so far (Windows, read speech the model may have seen): 22.09% WER / 5.68% CER and 0.102x real time on the
matched FLEURS subset; every Latin-script word was missed on constructed Malayalam/English sequences. Conversational
accuracy and word alignment are not validated.
"""
import base64
import hashlib
import json
import os
import queue
import subprocess
import sys
import time
from pathlib import Path
from threading import Thread

RUNTIME_VERSION = "1.12.38"
RATE = 16000
ARTIFACTS = {
    "model.int8.onnx": (197_595_555, "dcbdfa9f773db910508b40b703cb76c5974e8d4c6f123ea81265b40853c3f0c2"),
    "tokens.txt": (67_605, "ee60967630213f31951817ac8b402b92ec18cce80718a24a49b388e56672dfb2"),
}
MODEL_PIN = "parismitaglobalsolutions/indicconformer-sherpa-onnx@9721eb71eea141fae0982cfcdb9dd2e3d4953c4a"
WORKER = Path(__file__).resolve().with_name("sherpa_worker.py")
# Voice gate: a region ends after 0.5 s without voice and keeps 0.2 s either side; regions longer than WINDOW
# seconds are decoded in WINDOW-second pieces so no single caption segment runs on.
GATE = dict(threshold=0.5, min_silence_duration_ms=500, speech_pad_ms=200, min_speech_duration_ms=250)
WINDOW = 12.0
REQUIREMENTS = (
    f"Experimental Malayalam captions need the pinned Sherpa model {MODEL_PIN}: "
    + "; ".join(f"{name} ({size:,} bytes, SHA-256 {digest})" for name, (size, digest) in ARTIFACTS.items())
    + f", in the folder named by CLIPR_STUDIO_SHERPA_MODEL, and sherpa-onnx=={RUNTIME_VERSION} with its matching "
    "sherpa-onnx-core wheel importable by CLIPR_SHERPA_PYTHON (or Clipr's Python). Both need owner approval before "
    "download (about 220 MB). Nothing is fetched automatically."
)
_runtime_cache = {}


def configured_model():
    value = os.getenv("CLIPR_STUDIO_SHERPA_MODEL")
    return Path(value) if value else None


def interpreter():
    return os.getenv("CLIPR_SHERPA_PYTHON") or sys.executable


def check_artifacts(folder, verify_hash=False):
    """Missing or mismatched artifacts, as sentences. Sizes are always checked; hashes when asked (the worker always does)."""
    problems = []
    if folder is None:
        return ["CLIPR_STUDIO_SHERPA_MODEL is not set"]
    folder = Path(folder)
    if not folder.is_dir():
        return [f"Model folder {folder.name or folder} does not exist"]
    for name, (size, digest) in ARTIFACTS.items():
        path = folder/name
        if not path.is_file():
            problems.append(f"{name} is missing")
        elif path.stat().st_size != size:
            problems.append(f"{name} has {path.stat().st_size:,} bytes, expected {size:,}")
        elif verify_hash and sha256(path) != digest:
            problems.append(f"{name} does not match its pinned SHA-256")
    return problems


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def runtime_version(python=None):
    """The sherpa-onnx version the configured interpreter can import, or None. Cached per interpreter."""
    python = python or interpreter()
    if python not in _runtime_cache:
        try:
            done = subprocess.run([python, "-I", "-c", "import importlib.metadata as m; print(m.version('sherpa-onnx'))"],
                                  capture_output=True, text=True, timeout=20)
            _runtime_cache[python] = done.stdout.strip() if done.returncode == 0 else None
        except (OSError, subprocess.SubprocessError):
            _runtime_cache[python] = None
    return _runtime_cache[python]


def status(check_runtime=True):
    """Whether the experimental backend can run here, and if not, exactly what is missing."""
    folder = configured_model()
    missing = check_artifacts(folder)
    gate = gate_available()
    if not gate:
        missing.append("faster-whisper's bundled voice detector is not importable, so speech cannot be gated")
    version = runtime_version() if check_runtime and folder is not None else None
    if check_runtime and folder is not None and version != RUNTIME_VERSION:
        missing.append(f"sherpa-onnx {RUNTIME_VERSION} is not importable by {Path(interpreter()).name}"
                       + (f" (found {version})" if version else ""))
    return dict(backend="sherpa-int8", experimental=True, available=not missing, missing=missing,
                requirements=REQUIREMENTS if missing else None, wordTiming="none", segmentTiming="speech-region")


def identity(folder):
    """Names the model by its pinned digest and the gate settings, never by its path on this machine."""
    folder = Path(folder)
    problems = check_artifacts(folder)
    if problems:
        raise ValueError("Sherpa model unavailable: " + "; ".join(problems))
    gate = ",".join(f"{key}={value}" for key, value in sorted(GATE.items()))
    return f"sherpa-onnx:indicconformer-int8:{ARTIFACTS['model.int8.onnx'][1][:12]}:cpu:gate[{gate}]:window{WINDOW:g}"


def gate_available():
    try:
        from faster_whisper.vad import VadOptions, get_speech_timestamps  # noqa: F401
        return True
    except ImportError:
        return False


def speech_regions(samples):
    """(start, end) sample indices of detected voice. Fails closed: without the gate nothing is decoded."""
    from faster_whisper.vad import VadOptions, get_speech_timestamps
    regions = get_speech_timestamps(samples, VadOptions(**GATE), sampling_rate=RATE)
    out = []
    for row in regions:
        begin, end = int(row["start"]), int(row["end"])
        while end-begin > WINDOW*RATE:
            out.append((begin, begin+int(WINDOW*RATE)))
            begin += int(WINDOW*RATE)
        if end > begin:
            out.append((begin, end))
    return out


class Cancelled(Exception):
    pass


class Session:
    """One isolated recogniser process. `command` may replace the worker for tests."""
    def __init__(self, folder, command=None, timeout=90):
        self.folder, self.timeout = Path(folder), timeout
        self.command = command or [interpreter(), "-I", str(WORKER), str(self.folder.resolve())]

    def __enter__(self):
        self.messages = queue.Queue()
        self.process = subprocess.Popen(self.command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.DEVNULL, text=True, encoding="ascii")

        def read():
            for line in self.process.stdout:
                self.messages.put(line)
            self.messages.put(None)

        self.reader = Thread(target=read, daemon=True)
        self.reader.start()
        try:
            ready = self.receive()
            if not ready.get("ready"):
                raise ValueError(ready.get("error") or "Sherpa worker did not start")
        except BaseException:
            self.__exit__()
            raise
        return self

    def receive(self, cancelled=None):
        deadline = time.monotonic()+self.timeout
        while time.monotonic() < deadline:
            if cancelled is not None and cancelled():
                raise Cancelled()
            try:
                line = self.messages.get(timeout=0.05)
            except queue.Empty:
                continue
            if line is None:
                raise ValueError("Sherpa worker exited without a result")
            return json.loads(line)
        raise TimeoutError(f"Sherpa window exceeded {self.timeout} seconds")

    def decode(self, pcm, cancelled=None):
        self.process.stdin.write(base64.b64encode(pcm).decode("ascii")+"\n")
        self.process.stdin.flush()
        result = self.receive(cancelled)
        if "error" in result:
            raise ValueError(result["error"])
        return result

    def __exit__(self, *_):
        try:
            self.process.stdin.close()
        except OSError:
            pass
        try:
            self.process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait(timeout=10)
        self.reader.join(timeout=1)
        self.process.stdout.close()


def read_pcm(path):
    import wave
    with wave.open(str(path), "rb") as wav:
        if (wav.getframerate(), wav.getnchannels(), wav.getsampwidth()) != (RATE, 1, 2):
            raise ValueError("Sherpa expects 16 kHz mono 16-bit PCM")
        return wav.readframes(wav.getnframes())


def recognise_pcm(session, raw, cancelled=lambda: False, regions=None):
    """Segments with times in seconds relative to `raw`. Only gated speech is decoded."""
    import numpy as np
    samples = np.frombuffer(raw, dtype="<i2").astype(np.float32)/32768
    rows = []
    for begin, end in (speech_regions(samples) if regions is None else regions):
        if cancelled():
            raise Cancelled()
        native = session.decode(raw[begin*2:end*2], cancelled)
        text = " ".join(str(native.get("text", "")).split())
        if not text:
            continue
        rows.append(dict(start=round(begin/RATE, 3), end=round(end/RATE, 3), text=text, timing="speech-region",
                         native=dict(tokens=list(native.get("tokens") or []),
                                     timestamps=[round(float(value), 3) for value in native.get("timestamps") or []],
                                     relativeTo="segment-start", provenance="recognised-token-point")))
    return rows


def recogniser(folder):
    """A transcript-stage recogniser: (audio path, language, chunk span, cancelled) -> language and segments."""
    folder = Path(folder)

    def recognise(audio, language, span, cancelled):
        with Session(folder) as session:
            rows = recognise_pcm(session, read_pcm(audio), cancelled)
        # Sherpa transcribes as Malayalam whatever it hears; it does not detect a language, so it reports none.
        return dict(language=None, probability=None, segments=rows)
    return recognise
