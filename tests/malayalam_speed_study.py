"""Speed study of the Malayalam fine-tune on FLEURS dev clips: threads, greedy decoding, bounded retries, batching, word times.

Not a unit test. Existing models only, no provider. Every setting reads the clip in short windows cut at quiet points,
because the fine-tune loses text on longer windows (see docs/MULTILINGUAL_TRANSCRIPTION.md).

    python tests/malayalam_speed_study.py probe            # encoder cost and thread counts on 3 clips
    python tests/malayalam_speed_study.py sweep            # decoding settings on 8 clips
    python tests/malayalam_speed_study.py full NAME        # one setting on all 60 clips
    python tests/malayalam_speed_study.py english NAME     # one setting on the 10 English control clips
"""
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import psutil
from faster_whisper import BatchedInferencePipeline, WhisperModel
from faster_whisper.audio import decode_audio

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import transcript_eval as ev          # noqa: E402

HOME = Path("storage/validation/transcription")
OUT = HOME/"results"/"vegam-speed-study.json"
MODEL = "storage/models/vegam-whisper-medium-ml-int8"
GREEDY = dict(beam_size=1, temperature=0.0, condition_on_previous_text=False)
SETTINGS = {
    "beam5": dict(),                                                    # the step 1 setting
    "greedy": dict(GREEDY),
    "greedy-retry": dict(GREEDY, temperature=[0.0, 0.4]),               # one retry at most
    "greedy-notime": dict(GREEDY, without_timestamps=True),
    "batch4": dict(GREEDY, batch_size=4),
    "batch8": dict(GREEDY, batch_size=8),
    "greedy-words": dict(GREEDY, word_timestamps=True),
    "batch8-words": dict(GREEDY, batch_size=8, word_timestamps=True),
}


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
    return list(zip(cuts, cuts[1:]))


def load(threads, model=MODEL):
    return WhisperModel(model, device="cpu", compute_type="int8", cpu_threads=threads, local_files_only=True)


def read(model, audio, options, language="ml"):
    spans = windows(audio)
    options = dict(options)
    clock = time.monotonic()
    if "batch_size" in options:
        segments, _ = BatchedInferencePipeline(model).transcribe(audio, language=language, clip_timestamps=[dict(start=a, end=b) for a, b in spans], **options)
    else:
        segments, _ = model.transcribe(audio, language=language, clip_timestamps=[value for pair in spans for value in pair], **options)
    segments = sorted(segments, key=lambda s: s.start)
    out = dict(text=" ".join(s.text.strip() for s in segments), seconds=round(time.monotonic()-clock, 2), windows=len(spans),
               retries=sum(bool(s.temperature) for s in segments))
    if options.get("word_timestamps"):
        words = [w for s in segments for w in (s.words or [])]
        lengths = [w.end-w.start for w in words]
        out["words"] = dict(count=len(words), textWords=len(out["text"].split()),
                            inOrder=all(a.start <= b.start and a.end <= b.end+1e-6 for a, b in zip(words, words[1:])),
                            insideClip=all(-0.01 <= w.start and w.end <= len(audio)/16000+0.05 for w in words),
                            zeroLength=int(sum(length < 0.02 for length in lengths)), overTwoSeconds=int(sum(length > 2 for length in lengths)),
                            medianSeconds=round(float(np.median(lengths)), 3) if lengths else None,
                            # A word placed where the audio is silent is a sign of a bad alignment.
                            inSilence=int(sum(float(np.sqrt(np.mean(audio[int(w.start*16000):max(int(w.start*16000)+1, int(w.end*16000))]**2))) < 0.003 for w in words)),
                            list=[[w.word.strip(), round(w.start, 2), round(w.end, 2)] for w in words])
    return out


def script(text):
    """Share of the letters that are Malayalam script."""
    letters = [c for c in text if c.isalpha() or "ഀ" <= c <= "ൿ"]
    return round(sum("ഀ" <= c <= "ൿ" for c in letters)/len(letters), 3) if letters else None


def clips(language="ml"):
    name = "fleurs-ml.json" if language == "ml" else "fleurs-en.json"
    folder = "ml_in" if language == "ml" else "en_us"
    for unit in json.loads((HOME/"references"/name).read_text(encoding="utf-8"))["utterances"]:
        yield unit, decode_audio(str(HOME/"raw"/"fleurs"/folder/unit["file"]))


def run(model, name, units, language="ml", report=None):
    rows, peak = [], 0
    for n, (unit, audio) in enumerate(units):
        row = dict(read(model, audio, SETTINGS[name], language), file=unit["file"], audioSeconds=round(len(audio)/16000, 2), reference=unit["text"])
        rows.append(row)
        peak = max(peak, psutil.Process().memory_info().rss)
        score = ev.score(" ".join(r["reference"] for r in rows), " ".join(r["text"] for r in rows))
        total, audio_total = sum(r["seconds"] for r in rows), sum(r["audioSeconds"] for r in rows)
        summary = dict(setting=name, clips=len(rows), audioSeconds=round(audio_total, 1), recognitionSeconds=round(total, 1), rtf=round(total/audio_total, 2),
                       slowestClipRtf=round(max(r["seconds"]/r["audioSeconds"] for r in rows), 2),
                       wer=score["words"]["rate"], cer=score["characters"]["rate"], wordsLost=score["words"]["delete"],
                       malayalamScript=script(" ".join(r["text"] for r in rows)) if language == "ml" else None,
                       retries=sum(r["retries"] for r in rows), peakMemoryMiB=round(peak/2**20))
        if any("words" in r for r in rows):
            keys = ("count", "textWords", "zeroLength", "overTwoSeconds", "inSilence")
            summary["wordTimes"] = dict({k: sum(r["words"][k] for r in rows) for k in keys}, inOrder=all(r["words"]["inOrder"] for r in rows),
                                        insideClip=all(r["words"]["insideClip"] for r in rows))
        print(n+1, row["audioSeconds"], row["seconds"], json.dumps({k: v for k, v in summary.items() if k != "setting"}), flush=True)
        if report:
            report(dict(summary, rows=rows))
    return dict(summary, rows=rows)


def save(key, value):
    done = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    done[key] = value
    OUT.write_text(json.dumps(done, ensure_ascii=False, indent=1), encoding="utf-8")


def main():
    stage = sys.argv[1]
    if stage == "probe":
        units = [pair for i, pair in zip(range(5), clips()) if i in (0, 3, 4)]
        out = dict(logicalCpus=os.cpu_count(), physicalCpus=psutil.cpu_count(logical=False), threads={})
        for threads in (2, 4, 6, 8, 12):
            model = load(threads)
            features = model.feature_extractor(units[0][1])[:, :3000]
            features = np.pad(features, ((0, 0), (0, 3000-features.shape[1])))
            model.encode(features)
            clock = time.monotonic()
            for _ in range(3):
                model.encode(features)
            encode = round((time.monotonic()-clock)/3, 2)
            result = run(model, "greedy", units)
            out["threads"][threads] = dict(encodeSecondsPer30sWindow=encode, greedyRtf=result["rtf"], windows=sum(r["windows"] for r in result["rows"]),
                                           recognitionSeconds=result["recognitionSeconds"], audioSeconds=result["audioSeconds"])
            print("threads", threads, out["threads"][threads], flush=True)
            save("probe", out)
            del model
    elif stage == "sweep":
        threads = int(sys.argv[2])
        model = load(threads)
        for name in sys.argv[3:] or [n for n in SETTINGS if n != "beam5"]:
            print("==", name, flush=True)
            save(f"sweep:{name}:t{threads}", run(model, name, [pair for _, pair in zip(range(8), clips())]))
    elif stage in ("full", "english"):
        name, threads = sys.argv[2], int(sys.argv[3])
        language = "ml" if stage == "full" else "en"
        key = f"{stage}:{name}:t{threads}"
        units = clips(language) if stage == "full" else (pair for _, pair in zip(range(10), clips(language)))
        save(key, run(load(threads), name, units, language, report=lambda value: save(key, value)))
    print("finished", flush=True)


if __name__ == "__main__":
    main()
