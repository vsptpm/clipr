"""Local audio-event hints with YAMNet (EVD-027 phase 5; experimental, opt-in, evaluation only).

An audio class is a nomination signal, never proof that a visual action happened: "Boiling" means the sound resembles
boiling, not that a pot boiled over on screen. YAMNet's scores are not calibrated across classes (TF Hub model card), so
thresholds are per class and every hint is reported with its raw score.

Model: `audiojs/yamnet` revision 32997c946aaca3ebca95148c657838b28fe0d794, `yamnet.fp16.onnx` (Apache-2.0), SHA-256
0a1f3b050ebfdfa651e78fb12714c3c1fe750ceebd58529818a1ddddec515688; class names from tensorflow/models
`research/audioset/yamnet/yamnet_class_map.csv` at dfffd623b6be8d1d9744b8e261fbac370d17c46d. Runs on onnxruntime's CPU
provider. The features follow upstream `features.py` and `params.py`: 16 kHz mono, frames of 400 samples every 160,
periodic Hann, |FFT 512|, 64 HTK mel bands from 125 to 7500 Hz, ln(mel + 0.001), patches of 96 frames every 48
(0.96 s every 0.48 s).

    python -m engine.audio_events SOURCE --output events.json [--classes Boiling,Sizzle,...]
"""
import argparse
import csv
import hashlib
import json
import os
import subprocess
import tempfile
import time
from pathlib import Path

import numpy

from .evidence import audio as audio_item

ROOT = Path(__file__).resolve().parents[1]
MODEL_SHA256 = "0a1f3b050ebfdfa651e78fb12714c3c1fe750ceebd58529818a1ddddec515688"
CLASS_MAP_SHA256 = "cdf24d193e196d9e95912a2667051ae203e92a2ba09449218ccb40ef787c6df2"
MODEL_ID = "yamnet-fp16@32997c94"
RATE = 16000
WINDOW, HOP, FFT = 400, 160, 512
PATCH, PATCH_HOP = 96, 48
PATCH_SECONDS, PATCH_HOP_SECONDS = 0.96, 0.48
FRAME_BLOCK = 4096        # frames of log-mel computed at a time (41 s): the working arrays stay near 40 MB
# Classes the vlog and podcast work asks about, with a first threshold each. Uncalibrated: reported, not trusted.
WATCH = {"Boiling": 0.10, "Sizzle": 0.10, "Frying (food)": 0.10, "Steam": 0.10, "Hiss": 0.15, "Liquid": 0.15,
         "Pour": 0.15, "Laughter": 0.25, "Baby laughter": 0.25, "Applause": 0.25, "Cheering": 0.25, "Crowd": 0.25,
         "Music": 0.40, "Dog": 0.25, "Bark": 0.25, "Cat": 0.25, "Animal": 0.30, "Bird": 0.30, "Crying, sobbing": 0.25,
         "Baby cry, infant cry": 0.25, "Gasp": 0.20, "Screaming": 0.25, "Glass": 0.20, "Shatter": 0.15, "Bang": 0.20,
         "Slam": 0.20, "Crash": 0.15, "Explosion": 0.15, "Alarm": 0.25, "Doorbell": 0.25, "Microwave oven": 0.20,
         "Dishes, pots, and pans": 0.20, "Cutlery, silverware": 0.20, "Water tap, faucet": 0.20}


def settings():
    folder = Path(os.getenv("CLIPR_YAMNET_DIR", ROOT/"storage"/"models"/"yamnet"))
    return dict(model=folder/"yamnet.fp16.onnx", classes=folder/"yamnet_class_map.csv")


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify(rules=None):
    rules = rules or settings()
    for key, expected in (("model", MODEL_SHA256), ("classes", CLASS_MAP_SHA256)):
        if not Path(rules[key]).is_file():
            raise ValueError(f"YAMNet {key} file is not installed at {rules[key]}; Clipr does not download models")
        if sha256(rules[key]) != expected:
            raise ValueError(f"YAMNet {key} file is not the approved one")
    return rules


def class_names(path):
    with open(path, newline="", encoding="utf-8") as handle:
        return [row["display_name"] for row in csv.DictReader(handle)]


# ---- features ---------------------------------------------------------------------------------------------------------

def hertz_to_mel(f):
    return 1127.0*numpy.log1p(numpy.asarray(f, dtype=numpy.float64)/700.0)


def mel_matrix(bins=64, spectrum=FFT//2+1, rate=RATE, low=125.0, high=7500.0):
    """`tf.signal.linear_to_mel_weight_matrix`: triangles in HTK mel, the DC bin set to zero."""
    linear = numpy.linspace(0.0, rate/2, spectrum)[1:]
    mel = hertz_to_mel(linear)[:, None]
    edges = numpy.linspace(hertz_to_mel(low), hertz_to_mel(high), bins+2)
    lower, center, upper = edges[:-2], edges[1:-1], edges[2:]
    weights = numpy.maximum(0.0, numpy.minimum((mel-lower)/(center-lower), (upper-mel)/(upper-center)))
    return numpy.vstack([numpy.zeros((1, bins)), weights])


def log_mel(chunks, block=FRAME_BLOCK):
    """Log-mel frames [n, 64] as float32 and the sample count, from 16 kHz mono float samples given in pieces.

    EVD-034: the arithmetic is the float64 arithmetic it always was, done FRAME_BLOCK frames at a time, so the
    working arrays stay a few megabytes whatever the source lasts and the whole waveform is never held or copied.
    The end is padded with zeros to a whole number of patches, as before.
    """
    window = 0.5-0.5*numpy.cos(2*numpy.pi*numpy.arange(WINDOW)/WINDOW)    # periodic Hann
    mel = mel_matrix()
    rows, samples, pending = [], 0, numpy.zeros(0, dtype=numpy.float32)

    def emit(buffer):
        """Every whole frame in the buffer; returns the samples the next frame still needs."""
        count = 1+(len(buffer)-WINDOW)//HOP if len(buffer) >= WINDOW else 0
        for first in range(0, count, block):
            size = min(block, count-first)
            piece = numpy.ascontiguousarray(buffer[first*HOP:(first+size-1)*HOP+WINDOW], dtype=numpy.float64)
            frames = numpy.lib.stride_tricks.as_strided(piece, shape=(size, WINDOW), strides=(piece.strides[0]*HOP, piece.strides[0]),
                                                        writeable=False)
            spectrum = numpy.abs(numpy.fft.rfft(frames*window, n=FFT))
            rows.append(numpy.log(spectrum@mel+0.001).astype(numpy.float32))
        return buffer[count*HOP:]

    for chunk in chunks:
        chunk = numpy.asarray(chunk)
        if not numpy.issubdtype(chunk.dtype, numpy.floating):
            chunk = chunk.astype(numpy.float64)
        samples += len(chunk)
        pending = emit(numpy.concatenate([pending, chunk]) if len(pending) else chunk)
    minimum = int(round((PATCH_SECONDS+WINDOW/RATE-HOP/RATE)*RATE))       # 15,600 samples
    hop = int(PATCH_HOP_SECONDS*RATE)
    size = minimum+int(numpy.ceil((max(samples, minimum)-minimum)/hop))*hop
    emit(numpy.concatenate([pending, numpy.zeros(size-samples, dtype=pending.dtype)]))
    return (numpy.concatenate(rows) if rows else numpy.zeros((0, 64), dtype=numpy.float32)), samples


def patch_count(frames):
    return 1+(frames-PATCH)//PATCH_HOP if frames >= PATCH else 0


def patch_starts(total):
    return [round(i*PATCH_HOP_SECONDS, 3) for i in range(total)]


def patch_batch(features, first, last):
    """Patches first..last-1 of the log-mel frames as one [n, 96, 64] float32 array."""
    return numpy.stack([features[i*PATCH_HOP:i*PATCH_HOP+PATCH] for i in range(first, last)])


def patches(wave):
    """Log-mel patches [n, 96, 64] and each patch's start in seconds, from 16 kHz mono float samples."""
    features, _ = log_mel([wave])
    total = patch_count(len(features))
    out = patch_batch(features, 0, total) if total else numpy.zeros((0, PATCH, 64), dtype=numpy.float32)
    return out, patch_starts(total)


def decode(source, start=None, duration=None, ffmpeg="ffmpeg"):
    command = [ffmpeg, "-nostdin", "-v", "error"]
    if start is not None:
        command += ["-ss", f"{start:.3f}"]
    command += ["-i", str(source)]
    if duration is not None:
        command += ["-t", f"{duration:.3f}"]
    command += ["-vn", "-ac", "1", "-ar", str(RATE), "-f", "f32le", "-"]
    data = subprocess.run(command, capture_output=True, check=True).stdout
    return numpy.frombuffer(data, dtype=numpy.float32)


def decode_chunks(source, start=None, duration=None, ffmpeg="ffmpeg", seconds=30.0, spent=None):
    """The samples `decode` returns, in float32 pieces of `seconds`, so a long source is never held whole (EVD-034).

    `spent`, if given, is a dict whose "decode" entry grows by the time spent waiting for FFmpeg.
    """
    command = [ffmpeg, "-nostdin", "-v", "error"]
    if start is not None:
        command += ["-ss", f"{start:.3f}"]
    command += ["-i", str(source)]
    if duration is not None:
        command += ["-t", f"{duration:.3f}"]
    command += ["-vn", "-ac", "1", "-ar", str(RATE), "-f", "f32le", "-"]
    size = max(1, int(seconds*RATE))*4
    with tempfile.TemporaryFile() as errors:
        process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=errors)
        try:
            while True:
                began = time.monotonic()
                data = process.stdout.read(size)
                if spent is not None:
                    spent["decode"] = spent.get("decode", 0.0)+time.monotonic()-began
                if not data:
                    break
                yield numpy.frombuffer(data, dtype=numpy.float32)
            code = process.wait()
            if code:
                errors.seek(0)
                raise subprocess.CalledProcessError(code, command, stderr=errors.read())
        finally:
            if process.poll() is None:
                process.kill()
            process.stdout.close()
            process.wait()


# ---- inference and events ----------------------------------------------------------------------------------------------

def session(rules):
    import onnxruntime
    options = onnxruntime.SessionOptions()
    options.intra_op_num_threads = 2
    options.inter_op_num_threads = 1
    return onnxruntime.InferenceSession(str(rules["model"]), options, providers=["CPUExecutionProvider"])


def score(model, batch, size=256):
    name = model.get_inputs()[0].name
    out = [model.run(None, {name: batch[i:i+size]})[0] for i in range(0, len(batch), size)]
    return numpy.concatenate(out) if out else numpy.zeros((0, 521), dtype=numpy.float32)


def score_features(model, features, size=256):
    """`score` over every patch of the log-mel frames, building one batch of patches at a time (EVD-034)."""
    name = model.get_inputs()[0].name
    total = patch_count(len(features))
    out = [model.run(None, {name: patch_batch(features, i, min(i+size, total))})[0] for i in range(0, total, size)]
    return numpy.concatenate(out) if out else numpy.zeros((0, 521), dtype=numpy.float32)


def events(scores, starts, names, watch=None, offset=0.0, gap=0.0):
    """Intervals where a watched class stays over its threshold; overlapping or touching patches merge (gap 0)."""
    watch = WATCH if watch is None else watch
    found = []
    for label, threshold in watch.items():
        if label not in names:
            continue
        column = names.index(label)
        current = None
        for start, value in zip(starts, scores[:, column]):
            if value >= threshold:
                begin, end = offset+start, offset+start+PATCH_SECONDS
                if current and begin-current["end"] <= gap:
                    current.update(end=end, peak=max(current["peak"], float(value)), patches=current["patches"]+1)
                else:
                    current = dict(label=label, start=begin, end=end, peak=float(value), patches=1, threshold=threshold, column=column)
                    found.append(current)
    return sorted(found, key=lambda e: (e["start"], e["label"]))


def analyse(source, watch=None, rules=None, ffmpeg="ffmpeg", top=3):
    """Audio events over a whole source, as evidence items, plus a coarse timeline of top classes every 0.48 s."""
    rules = verify(rules)
    names = class_names(rules["classes"])
    started = time.monotonic()
    spent = dict(decode=0.0)
    # EVD-034: decoded and turned into log-mel frames piece by piece; the waveform is never held whole.
    features, samples = log_mel(decode_chunks(source, ffmpeg=ffmpeg, spent=spent))
    starts = patch_starts(patch_count(len(features)))
    model = session(rules)
    values = score_features(model, features)
    finished = time.monotonic()
    found = events(values, starts, names, watch)
    items = [audio_item(e["label"], e["start"], min(e["end"], samples/RATE), e["peak"], MODEL_ID, e["column"]) | dict(patches=e["patches"], threshold=e["threshold"])
             for e in found]
    timeline = [dict(t=s, top=[[names[i], round(float(values[n, i]), 3)] for i in numpy.argsort(values[n])[::-1][:top]]) for n, s in enumerate(starts)]
    return dict(model=MODEL_ID, sourceSeconds=round(samples/RATE, 3), patches=len(starts), events=items, timeline=timeline,
                seconds=dict(decode=round(spent["decode"], 3), features_and_inference=round(finished-started-spent["decode"], 3)))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--classes", help="Comma-separated class names to watch (default: the built-in list)")
    parser.add_argument("--threshold", type=float, help="One threshold for every class given in --classes")
    args = parser.parse_args(argv)
    watch = None
    if args.classes:
        watch = {name.strip(): (args.threshold if args.threshold is not None else WATCH.get(name.strip(), 0.2)) for name in args.classes.split(",")}
    result = analyse(args.source, watch)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(json.dumps(dict(sourceSeconds=result["sourceSeconds"], patches=result["patches"], events=len(result["events"]), seconds=result["seconds"])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
