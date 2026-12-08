"""Isolated Sherpa-ONNX recogniser process for engine.sherpa_backend. Run as `python -I sherpa_worker.py MODEL_DIR`.

Standalone on purpose: it imports only the standard library and sherpa_onnx, verifies the pinned artifacts before
loading them, then reads one base64 line of 16 kHz mono int16 PCM per request and answers with one JSON line.
"""
import base64
import hashlib
import json
import struct
import sys
from pathlib import Path

RATE = 16000
VERSION = "1.12.38"
ARTIFACTS = {
    "model.int8.onnx": "dcbdfa9f773db910508b40b703cb76c5974e8d4c6f123ea81265b40853c3f0c2",
    "tokens.txt": "ee60967630213f31951817ac8b402b92ec18cce80718a24a49b388e56672dfb2",
}


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def say(**message):
    print(json.dumps(message), flush=True)


def main(folder):
    try:
        import importlib.metadata
        import sherpa_onnx
        if importlib.metadata.version("sherpa-onnx") != VERSION:
            raise ValueError(f"sherpa-onnx {VERSION} is required")
        for name, digest in ARTIFACTS.items():
            if sha256(folder/name) != digest:
                raise ValueError(f"{name} does not match its pinned SHA-256")
        recognizer = sherpa_onnx.OfflineRecognizer.from_nemo_ctc(
            model=str(folder/"model.int8.onnx"), tokens=str(folder/"tokens.txt"), num_threads=2,
            provider="cpu", sample_rate=RATE, feature_dim=80, debug=False)
    except Exception as exc:  # reported to the parent as a sentence, never a traceback
        say(ready=False, error=f"Sherpa could not start: {exc}")
        return 1
    say(ready=True)
    for line in sys.stdin:
        try:
            raw = base64.b64decode(line.strip(), validate=True)
            if not 0 < len(raw) <= 2*RATE*30 or len(raw) % 2:
                raise ValueError("PCM must contain at most 30 seconds of mono int16")
            stream = recognizer.create_stream()
            stream.accept_waveform(RATE, [sample/32768 for (sample,) in struct.iter_unpack("<h", raw)])
            recognizer.decode_stream(stream)
            result = stream.result
            say(text=result.text, tokens=list(result.tokens), timestamps=list(result.timestamps))
        except Exception as exc:
            say(error=f"Sherpa decode failed: {exc}")
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
