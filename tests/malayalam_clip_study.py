"""Per-clip study of the Malayalam fine-tune on the 60 FLEURS dev clips: whole clip against short windows."""
import json, sys, time
from pathlib import Path
import numpy as np
import psutil
from faster_whisper import WhisperModel
from faster_whisper.audio import decode_audio
sys.path.insert(0, ".")
from engine import transcript_eval as ev

HOME = Path("storage/validation/transcription")
OUT = HOME/"results"/"vegam-fleurs-ml-clips.json"
ref = json.loads((HOME/"references"/"fleurs-ml.json").read_text(encoding="utf-8"))["utterances"]
model = WhisperModel("storage/models/vegam-whisper-medium-ml-int8", device="cpu", compute_type="int8", cpu_threads=4, local_files_only=True)


def windows(audio, longest=9.0, shortest=5.0, rate=16000, frame=0.02):
    """Cut points at the quietest 20 ms frame between `shortest` and `longest` seconds after the previous cut."""
    step = int(rate*frame)
    energy = np.array([float(np.mean(audio[i:i+step]**2)) for i in range(0, len(audio)-step+1, step)])
    total, cuts, at = len(audio)/rate, [0.0], 0.0
    while total-at > longest:
        a, b = int((at+shortest)/frame), int((at+longest)/frame)
        at = (a+int(np.argmin(energy[a:b])))*frame+frame/2
        cuts.append(round(at, 3))
    cuts.append(round(total, 3))
    return [value for pair in zip(cuts, cuts[1:]) for value in pair]


rows, peak = [], 0
for n, unit in enumerate(ref):
    path = HOME/"raw"/"fleurs"/"ml_in"/unit["file"]
    audio = decode_audio(str(path))
    row = dict(file=unit["file"], seconds=round(len(audio)/16000, 2), reference=unit["text"])
    for name, extra in (("whole", {}), ("short", dict(clip_timestamps=windows(audio)))):
        clock = time.monotonic()
        segments, info = model.transcribe(audio, language="ml", word_timestamps=False, **extra)
        segments = list(segments)
        row[name] = dict(text=" ".join(s.text.strip() for s in segments), seconds=round(time.monotonic()-clock, 1),
                         segments=[[round(s.start, 2), round(s.end, 2), len(s.tokens), s.temperature] for s in segments])
    peak = max(peak, psutil.Process().memory_info().rss)
    rows.append(row)
    done = dict(clips=len(rows), peakMemoryBytes=peak, rows=rows)
    for name in ("whole", "short"):
        score = ev.score(" ".join(r["reference"] for r in rows), " ".join(r[name]["text"] for r in rows))
        done[name] = dict(wer=score["words"]["rate"], cer=score["characters"]["rate"], words=score["words"], characters=score["characters"],
                          recognitionSeconds=round(sum(r[name]["seconds"] for r in rows), 1), audioSeconds=round(sum(r["seconds"] for r in rows), 1))
    OUT.write_text(json.dumps(done, ensure_ascii=False, indent=1), encoding="utf-8")
    print(n+1, row["seconds"], "whole", row["whole"]["seconds"], "short", row["short"]["seconds"],
          "| WER", done["whole"]["wer"], done["short"]["wer"], "CER", done["whole"]["cer"], done["short"]["cer"], flush=True)
print("finished", flush=True)
