"""CAP-012 / LNG-001: uncached Malayalam recognition with Sherpa INT8, timed part by part, with silence and noise controls.

    python tests/sherpa_recognition_profile.py SOURCE.mp4 --output storage/validation/sprint11/sherpa-profile.json

Runs on a copy of the source's audio in a temporary folder; the source is only read. Nothing is sent anywhere.

1. Whole-source transcript stage (`engine.transcript.build`, backend sherpa-int8) with a new, empty stage store, so
   nothing is reused: the end-to-end wall time a Studio job sees. Then the same call again on that store, to show
   what a cache hit costs.
2. The same audio part by part: decoding to 16 kHz PCM, the speech gate, the worker start (model load), and recognition.
3. Controls: 60 s each of digital silence, pink noise, white noise and a 440 Hz tone, decoded both through the gate
   (the production path) and without it (every 9 s window forced through the recogniser), counting emitted characters.

Memory is sampled for this process and its children (the recogniser worker and FFmpeg): resident size every 0.5 s and
physical footprint every 2 s.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from engine import sherpa_backend, transcript             # noqa: E402
from engine.stages import Store                            # noqa: E402
from resource_probe import Sampler                         # noqa: E402

RATE = 16000
CONTROLS = {"digital silence": "anullsrc=r=16000:cl=mono", "pink noise": "anoisesrc=r=16000:c=pink:a=0.05",
            "white noise": "anoisesrc=r=16000:c=white:a=0.05", "440 Hz tone": "sine=f=440:r=16000"}


def ffmpeg(args):
    subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y", *args], check=True)


def windows(samples):
    step = int(sherpa_backend.WINDOW*RATE)
    return [(begin, min(begin+step, samples)) for begin in range(0, samples, step)]


def control(session, name, graph, folder):
    path = folder/f"{name.replace(' ', '-')}.wav"
    ffmpeg(["-f", "lavfi", "-i", graph, "-t", "60", "-ac", "1", "-ar", str(RATE), "-c:a", "pcm_s16le", str(path)])
    raw = sherpa_backend.read_pcm(path)
    gated = sherpa_backend.recognise_pcm(session, raw)
    forced = sherpa_backend.recognise_pcm(session, raw, regions=windows(len(raw)//2))
    return dict(gatedSegments=len(gated), gatedCharacters=sum(len(row["text"]) for row in gated),
                ungatedWindows=len(windows(len(raw)//2)), ungatedSegments=len(forced),
                ungatedCharacters=sum(len(row["text"]) for row in forced), ungatedText=[row["text"] for row in forced][:6])


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", type=Path)
    parser.add_argument("--model", type=Path, default=Path(os.getenv("CLIPR_STUDIO_SHERPA_MODEL") or "storage/models/sherpa-ml"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = dict(source=args.source.name, model=str(args.model), runtime=sherpa_backend.runtime_version(),
                  cpu=os.cpu_count(), started=time.strftime("%Y-%m-%dT%H:%M:%S"))
    with tempfile.TemporaryDirectory(prefix="clipr-sherpa-profile-") as temp:
        folder = Path(temp)
        # 1. End to end, nothing reused.
        store_path = folder/"stages.sqlite3"
        with Sampler(roots=[os.getpid()]) as sampler:
            started = time.monotonic()
            with Store(store_path) as store:
                result = transcript.build(args.source, language="ml", model=str(args.model), backend="sherpa-int8", store=store)
            cold = time.monotonic()-started
        duration = result["source"]["durationSeconds"]
        segments = result["segments"]
        report["endToEnd"] = dict(seconds=round(cold, 2), audioSeconds=duration, realTimeFactor=round(cold/duration, 4),
                                  cache=result["cache"]["status"], segments=len(segments),
                                  segmentSeconds=round(sum(s["end"]-s["start"] for s in segments), 1),
                                  characters=sum(len(s["text"]) for s in segments), complete=result["complete"],
                                  memory=sampler.report())
        started = time.monotonic()
        with Store(store_path) as store:
            again = transcript.build(args.source, language="ml", model=str(args.model), backend="sherpa-int8", store=store)
        report["cacheHit"] = dict(seconds=round(time.monotonic()-started, 3), cache=again["cache"]["status"],
                                  sameSegments=again["segments"] == segments,
                                  note="includes hashing the source file, which identifies it in the cache key")
        # 2. Part by part.
        wav = folder/"audio.wav"
        parts = {}
        with Sampler(roots=[os.getpid()]) as sampler:
            t = time.monotonic()
            ffmpeg(["-i", str(args.source), "-vn", "-ac", "1", "-ar", str(RATE), "-c:a", "pcm_s16le", str(wav)])
            parts["decodeSeconds"] = round(time.monotonic()-t, 2)
            raw = sherpa_backend.read_pcm(wav)
            import numpy as np
            t = time.monotonic()
            regions = sherpa_backend.speech_regions(np.frombuffer(raw, dtype="<i2").astype(np.float32)/32768)
            parts["gateSeconds"] = round(time.monotonic()-t, 2)
            t = time.monotonic()
            with sherpa_backend.Session(args.model) as session:
                parts["workerStartSeconds"] = round(time.monotonic()-t, 2)
                t = time.monotonic()
                rows = sherpa_backend.recognise_pcm(session, raw, regions=regions)
                parts["recogniseSeconds"] = round(time.monotonic()-t, 2)
                report["controls"] = {name: control(session, name, graph, folder) for name, graph in CONTROLS.items()}
        audio = len(raw)/2/RATE
        speech = sum(end-begin for begin, end in regions)/RATE
        parts.update(audioSeconds=round(audio, 2), regions=len(regions), speechSeconds=round(speech, 1),
                     speechShare=round(speech/audio, 3), regionsWithText=len(rows),
                     emptyRegions=len(regions)-len(rows), recogniseRealTimeFactor=round(parts["recogniseSeconds"]/audio, 4),
                     memory=sampler.report())
        report["parts"] = parts
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("endToEnd", "cacheHit")}, ensure_ascii=False, default=str)[:1500])
    print(json.dumps({k: v for k, v in report["parts"].items() if k != "memory"}))
    print(json.dumps({k: {x: v[x] for x in ("gatedCharacters", "ungatedCharacters")} for k, v in report["controls"].items()}, ensure_ascii=False))


if __name__ == "__main__":
    main()
