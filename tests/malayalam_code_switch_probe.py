"""LNG-001 / CAP-012: how much of an authorised Malayalam vlog is English, by the existing approved models. Research only.

    python tests/malayalam_code_switch_probe.py SOURCE.mp4 --output storage/validation/sprint11/code-switch.json

The speech gate cuts the audio into the same regions Sherpa decodes. Whisper Small (the approved multilingual model)
detects one language per region, and the router rule of the December 6 hybrid study applies: probability at least 0.65
and a margin of 0.20 for Malayalam or English, otherwise uncertain. Regions routed to English are also transcribed by
Whisper Small in English and set beside Sherpa's Malayalam-script text for the same region.

There is no reference, so nothing here is an accuracy figure: it measures how often English is detected, how confident
the detector is, and what each recogniser writes for those regions. One decision per region misses a switch inside it.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np                                        # noqa: E402

from engine import sherpa_backend                         # noqa: E402

RATE = 16000
LATIN = re.compile(r"[A-Za-z]")


def route(probabilities, threshold=0.65, margin=0.20):
    ranked = sorted(probabilities, key=lambda item: -item[1])
    (top, p), second = ranked[0], (ranked[1][1] if len(ranked) > 1 else 0.0)
    if top in ("ml", "en") and p >= threshold and p-second >= margin:
        return top
    return "uncertain"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", type=Path)
    parser.add_argument("--whisper", type=Path, default=Path("storage/models/faster-whisper-small"))
    parser.add_argument("--sherpa", type=Path, default=Path(os.getenv("CLIPR_STUDIO_SHERPA_MODEL") or "storage/models/sherpa-ml"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    from faster_whisper import WhisperModel
    with tempfile.TemporaryDirectory(prefix="clipr-code-switch-") as temp:
        wav = Path(temp)/"audio.wav"
        subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-i", str(args.source), "-vn", "-ac", "1",
                        "-ar", str(RATE), "-c:a", "pcm_s16le", str(wav)], check=True)
        raw = sherpa_backend.read_pcm(wav)
    samples = np.frombuffer(raw, dtype="<i2").astype(np.float32)/32768
    regions = sherpa_backend.speech_regions(samples)
    started = time.monotonic()
    model = WhisperModel(str(args.whisper), device="cpu", compute_type="int8", cpu_threads=4)
    rows = []
    for begin, end in regions:
        language, probability, ranked = model.detect_language(samples[begin:end])
        rows.append(dict(start=round(begin/RATE, 2), end=round(end/RATE, 2), detected=language, probability=round(probability, 3),
                         top=[(code, round(p, 3)) for code, p in sorted(ranked, key=lambda item: -item[1])[:3]],
                         route=route(ranked)))
    detect_seconds = time.monotonic()-started
    english = [row for row in rows if row["route"] == "en"]
    started = time.monotonic()
    with sherpa_backend.Session(args.sherpa) as session:
        for row in rows:
            begin, end = int(row["start"]*RATE), int(row["end"]*RATE)
            row["sherpa"] = " ".join(str(session.decode(raw[begin*2:end*2]).get("text", "")).split())
    for row in english:
        begin, end = int(row["start"]*RATE), int(row["end"]*RATE)
        segments, _ = model.transcribe(samples[begin:end], language="en", beam_size=1, vad_filter=False, condition_on_previous_text=False)
        row["whisperEnglish"] = " ".join(segment.text.strip() for segment in segments)
    recognise_seconds = time.monotonic()-started
    seconds = lambda items: round(sum(row["end"]-row["start"] for row in items), 1)
    by_route = Counter(row["route"] for row in rows)
    report = dict(source=args.source.name, regions=len(rows), speechSeconds=seconds(rows),
                  routes={name: dict(regions=count, seconds=seconds([row for row in rows if row["route"] == name])) for name, count in by_route.items()},
                  detectedTop=Counter(row["detected"] for row in rows).most_common(6),
                  englishProbability=sorted(row["probability"] for row in english),
                  sherpaLatinCharacters=sum(len(LATIN.findall(row["sherpa"])) for row in rows),
                  detectSeconds=round(detect_seconds, 1), recogniseSeconds=round(recognise_seconds, 1), rows=rows)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("regions", "speechSeconds", "routes", "detectedTop", "englishProbability",
                                                   "sherpaLatinCharacters", "detectSeconds", "recogniseSeconds")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
