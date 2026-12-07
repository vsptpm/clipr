"""Offline comparison for the approved Sherpa pilot. This script cannot fetch models."""
import argparse
import ctypes
import hashlib
import json
import os
import statistics
import struct
import subprocess
import time
import wave
from pathlib import Path

FIXTURES = Path("storage/validation/transcription")
PILOT = Path("storage/validation/sherpa-pilot")
MALAYALAM = (0, 3, 4, 11, 19, 24, 32, 39, 48, 54, 55, 58)
MIXED = ((3, 0), (48, 1), (54, 2))
ARTIFACTS = {
    "model.int8.onnx": "dcbdfa9f773db910508b40b703cb76c5974e8d4c6f123ea81265b40853c3f0c2",
    "model.bin": "d0dec145f7d27254249397f7f07755ced015458efb261ddcb857fd89f601e857",
}


def digest(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def dump(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def prepare():
    audio = PILOT/"audio"
    audio.mkdir(parents=True, exist_ok=True)
    refs = {code: json.loads((FIXTURES/"references"/f"fleurs-{code}.json").read_text(encoding="utf-8"))["utterances"]
            for code in ("ml", "en")}

    def pcm(code, index):
        row = refs[code][index]
        source = FIXTURES/"raw/fleurs"/({"ml": "ml_in", "en": "en_us"}[code])/row["file"]
        data = subprocess.check_output(["ffmpeg", "-nostdin", "-v", "error", "-i", str(source), "-ac", "1", "-ar", "16000",
                                        "-f", "s16le", "-"])
        return data, dict(text=row["text"], language=code, original=row["file"], sentence=row["sentence"])

    def fixture(key, parts):
        rows, frames = [], bytearray()
        for code, index in parts:
            data, reference = pcm(code, index)
            if frames:
                frames.extend(bytes(8000))  # a 250 ms pause at the language boundary
            reference.update(start=len(frames)/32000, end=(len(frames)+len(data))/32000)
            rows.append(reference)
            frames.extend(data)
        if not parts:
            frames.extend(bytes(32000*5))
        path = audio/f"{key}.wav"
        with wave.open(str(path), "wb") as wav:
            wav.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
            wav.writeframes(frames)
        return dict(id=key, path=str(path.resolve()), sha256=digest(path), duration=len(frames)/32000, reference=rows,
                    features={"names": ["ജോർജ്ജ്", "ബുഷ്"] if key == "ml-3" else [],
                              "numerals": ["2010", "1400", "2008", "8"] if key == "ml-58" else []})

    rows = [fixture(f"ml-{i}", [("ml", i)]) for i in MALAYALAM]
    for i, (ml, en) in enumerate(MIXED):
        parts = [("ml", ml), ("en", en)]
        rows.append(fixture(f"mixed-{i}", parts if i != 1 else parts[::-1]))
    rows.append(fixture("silence", []))
    dump(PILOT/"fixtures.json", rows)


def peak_mib():
    if os.name != "nt":
        from engine.metrics import peak_memory
        return round(peak_memory()/2**20, 2)
    # Windows OS high-water mark, including allocations inside native inference libraries.
    class Counters(ctypes.Structure):
        _fields_ = [("cb", ctypes.c_ulong), ("faults", ctypes.c_ulong),
                    *[(key, ctypes.c_size_t) for key in ("peak", "working", "peak_paged", "paged",
                                                       "peak_nonpaged", "nonpaged", "pagefile", "peak_pagefile")]]

    values = Counters(cb=ctypes.sizeof(Counters))
    ctypes.windll.kernel32.GetCurrentProcess.restype = ctypes.c_void_p
    handle = ctypes.windll.kernel32.GetCurrentProcess()
    if not ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(handle), ctypes.byref(values), values.cb):
        raise OSError("Could not read process peak working set")
    return round(values.peak/2**20, 2)


def benchmark(backend, model, smoke=False):
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_DATASETS_OFFLINE="1")
    rows = json.loads((PILOT/"fixtures.json").read_text(encoding="utf-8"))
    start = time.perf_counter()
    if backend == "sherpa":
        import importlib.metadata
        import sherpa_onnx

        assert importlib.metadata.version("sherpa-onnx") == "1.12.38"
        assert struct.calcsize("P") == 8
    else:
        import numpy as np
        from malayalam_speed_study import load, read, SETTINGS

    import_seconds = time.perf_counter()-start
    model_file = model/("model.int8.onnx" if backend == "sherpa" else "model.bin")
    if digest(model_file) != ARTIFACTS[model_file.name]:
        raise ValueError("Unexpected model hash")
    start = time.perf_counter()
    if backend == "sherpa":
        tokens = next(item for item in json.loads((PILOT/"artifacts.json").read_text()) if item["file"] == "tokens.txt")
        if digest(model/"tokens.txt") != tokens["sha256"]:
            raise ValueError("Unexpected tokenizer hash")
        recognizer = sherpa_onnx.OfflineRecognizer.from_nemo_ctc(
            model=str(model_file), tokens=str(model/"tokens.txt"), num_threads=2, sample_rate=16000,
            feature_dim=80, provider="cpu", debug=False)
    else:
        recognizer = load(2, str(model))
    load_seconds = time.perf_counter()-start

    def infer(fixture, word_mode=False):
        path = Path(fixture["path"])
        if digest(path) != fixture["sha256"]:
            raise ValueError("Benchmark PCM has changed")
        start = time.perf_counter()
        with wave.open(str(path), "rb") as wav:
            assert (wav.getframerate(), wav.getnchannels(), wav.getsampwidth()) == (16000, 1, 2)
            raw = wav.readframes(wav.getnframes())
        pcm = [value/32768 for (value,) in struct.iter_unpack("<h", raw)] if backend == "sherpa" else (
            np.frombuffer(raw, dtype="<i2").astype(np.float32)/32768)
        decode_seconds = time.perf_counter()-start
        start = time.perf_counter()
        if backend == "sherpa":
            stream = recognizer.create_stream()
            stream.accept_waveform(16000, pcm)
            recognizer.decode_stream(stream)
            result = stream.result
            native = dict(tokens=list(result.tokens), timestamps=list(result.timestamps), provenance="recognised-token-point")
            text = result.text.strip()
        else:
            result = read(recognizer, pcm, SETTINGS["batch8-words" if word_mode else "batch8"])
            native = dict(words=result.get("words", {}).get("list", []), provenance="recognised-word")
            text = result["text"]
        return dict(id=fixture["id"], text=text, native=native, duration=fixture["duration"],
                    recognitionSeconds=time.perf_counter()-start, pcmReadSeconds=decode_seconds, peakMiB=peak_mib())

    fixture = next(row for row in rows if row["id"] == "ml-3")
    cold = infer(fixture)
    if not cold["text"]:
        raise ValueError("No text in the speech smoke fixture")
    if smoke:
        print(json.dumps(dict(backend=backend, importSeconds=import_seconds, modelLoadSeconds=load_seconds, smoke=cold)))
        return
    warm = [infer(fixture) for _ in range(3)]
    results = [infer(row) for row in rows]
    timing = infer(fixture, word_mode=True) if backend == "vegam" else cold
    dump(PILOT/f"{backend}-raw.json", dict(importSeconds=import_seconds, modelLoadSeconds=load_seconds, first=cold,
                                         warm=[row["recognitionSeconds"] for row in warm], rows=results, timingProbe=timing,
                                         peakMiB=peak_mib()))


def score():
    from engine import transcript_eval as ev

    fixtures = {row["id"]: row for row in json.loads((PILOT/"fixtures.json").read_text(encoding="utf-8"))}
    summary = {}
    for backend in ("sherpa", "vegam"):
        raw = json.loads((PILOT/f"{backend}-raw.json").read_text(encoding="utf-8"))
        recognition_peak = max(row["peakMiB"] for row in raw["rows"])
        result = dict(importSeconds=raw["importSeconds"], loadSeconds=raw["modelLoadSeconds"],
                      firstSeconds=raw["first"]["recognitionSeconds"], warmMedianSeconds=statistics.median(raw["warm"]),
                      peakMiB=recognition_peak, timingProbe=raw["timingProbe"], groups={}, features={})
        for group in ("ml", "mixed", "silence"):
            totals, scripts = {}, {}
            for row in (r for r in raw["rows"] if r["id"].split("-")[0] == group):
                fixture = fixtures[row["id"]]
                ref = " ".join(p["text"] for p in fixture["reference"])
                measures = ev.score(ref, row["text"])
                counts = {f"{unit}{key.title()}": measures[unit][key] for unit in ("words", "characters")
                          for key in ("reference", "errors", "insert", "substitute", "delete")}
                for key, value in dict(**counts, clips=1, audioSeconds=row["duration"], seconds=row["recognitionSeconds"]).items():
                    totals[key] = totals.get(key, 0)+value
                for script, counts in ev.by_script(measures["operations"], ev.tokens(ref)).items():
                    entry = scripts.setdefault(script, {"words": 0, "correct": 0})
                    for key, count in counts.items():
                        entry[key] += count
                letters = [ch for ch in row["text"] if ch.isalpha()]
                totals["letters"] = totals.get("letters", 0)+len(letters)
                totals["mlLetters"] = totals.get("mlLetters", 0)+sum("\u0d00" <= ch <= "\u0d7f" for ch in letters)
                for name, terms in fixture["features"].items():
                    if terms:
                        wanted = [term for value in terms for term in ev.tokens(value)]
                        result["features"][name] = dict(matches=[term for term in wanted if term in ev.tokens(row["text"])],
                                                        reference=wanted, hypothesis=row["text"])
            for unit, label in (("words", "WER"), ("characters", "CER")):
                totals[label] = totals[unit+"Errors"]/totals[unit+"Reference"] if totals[unit+"Reference"] else None
            totals.update(rtf=totals["seconds"]/totals["audioSeconds"], scripts=scripts)
            result["groups"][group] = totals
        summary[backend] = result
    dump(PILOT/"comparison.json", summary)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "sherpa", "vegam", "score"))
    parser.add_argument("--model", type=Path)
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    if args.action == "prepare":
        prepare()
    elif args.action == "score":
        score()
    else:
        benchmark(args.action, args.model, args.smoke)
