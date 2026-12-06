"""Do highlight cuts land between words? Measured two ways on audio already on disk (AUD-002). No model is run.

1. Against the recogniser's word times: is a cut inside a word?
2. Against the sound itself, which does not depend on the recogniser: the level in the 60 ms around each cut,
   compared with the level of speech in that clip (the 90th percentile of its 20 ms frames).

    python tests/cut_boundary_study.py RESULT.json TRANSCRIPT.json AUDIO [more RESULT.json ...]
    python tests/cut_boundary_study.py --starts TRANSCRIPT.json AUDIO

The second form measures where a clip would start for every sentence row of the transcript, under the old rule
(never before the end of the sentence before) and the present one (never before the middle of that gap).

Writes storage/validation/highlights/cut-boundaries.json, outside Git.
"""
import json
import math
import sys
from pathlib import Path

import numpy
from faster_whisper.audio import decode_audio

RATE = 16000
QUIET_DB = 20.0        # a cut counts as in quiet when the level around it is this far under the clip's speech level


def level(samples):
    return 20*math.log10(max(1e-6, float(numpy.sqrt(numpy.mean(numpy.square(samples, dtype=numpy.float64)))))) if len(samples) else -120.0


def around(audio, at, half=0.03):
    return level(audio[max(0, int((at-half)*RATE)):int((at+half)*RATE)])


def speech_level(audio, start, end):
    clip = audio[int(start*RATE):int(end*RATE)]
    frame = RATE//50
    frames = [level(clip[i:i+frame]) for i in range(0, len(clip)-frame, frame)]
    return float(numpy.percentile(frames, 90)) if frames else -120.0


def inside_word(words, at, margin=0.02):
    return next((word for word in words if word["start"]+margin < at < word["end"]-margin), None)


def starts(transcript, audio_path, lead=0.15):
    """Sound level at the start cut of every sentence row, under two rules for a gap too small for the lead."""
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from engine import highlights
    rows = highlights.rows(json.loads(Path(transcript).read_text(encoding="utf-8")))
    audio = decode_audio(audio_path, sampling_rate=RATE)
    under = dict(previousEnd=[], middleOfGap=[])
    for before, row in zip(rows, rows[1:]):
        if row["start"] < before["end"]:
            continue
        speech = speech_level(audio, row["start"], min(row["end"], row["start"]+10))
        under["previousEnd"].append(speech-around(audio, max(row["start"]-lead, before["end"])))
        under["middleOfGap"].append(speech-around(audio, max(row["start"]-lead, (before["end"]+row["start"])/2)))
    out = {name: dict(starts=len(values), inQuiet=sum(value >= QUIET_DB for value in values), within10DbOfSpeech=sum(value < 10 for value in values),
                      medianDbUnderSpeech=round(float(numpy.median(values)), 1)) for name, values in under.items()}
    print(out)
    return out


def main():
    if sys.argv[1] == "--starts":
        home = Path("storage/validation/highlights")
        saved = json.loads((home/"cut-boundaries.json").read_text(encoding="utf-8")) if (home/"cut-boundaries.json").is_file() else {}
        saved["startRule"] = starts(sys.argv[2], sys.argv[3])
        (home/"cut-boundaries.json").write_text(json.dumps(saved, ensure_ascii=False, indent=1), encoding="utf-8")
        return
    result_paths, transcript, audio_path = [Path(sys.argv[1])]+[Path(p) for p in sys.argv[4:]], Path(sys.argv[2]), sys.argv[3]
    words = [word for row in json.loads(transcript.read_text(encoding="utf-8"))["segments"] for word in row.get("words") or []]
    audio = decode_audio(audio_path, sampling_rate=RATE)
    out = {}
    for path in result_paths:
        rows = []
        for clip in json.loads(path.read_text(encoding="utf-8"))["recommendations"]:
            speech = speech_level(audio, clip["startSeconds"], clip["endSeconds"])
            row = dict(startSeconds=clip["startSeconds"], endSeconds=clip["endSeconds"], speechLevelDb=round(speech, 1))
            for edge in ("start", "end"):
                at = clip[edge+"Seconds"]
                hit = inside_word(words, at)
                under = speech-around(audio, at)
                row[edge] = dict(insideRecognisedWord=hit["text"] if hit else None, levelUnderSpeechDb=round(under, 1), inQuiet=under >= QUIET_DB)
            rows.append(row)
        edges = [row[edge] for row in rows for edge in ("start", "end")]
        out[path.name] = dict(clips=len(rows), cuts=len(edges), insideRecognisedWord=sum(bool(edge["insideRecognisedWord"]) for edge in edges),
                              inQuiet=sum(edge["inQuiet"] for edge in edges), quietMeansDbUnderSpeech=QUIET_DB, rows=rows)
        print(path.name, {key: value for key, value in out[path.name].items() if key != "rows"})
        for row in rows:
            print("  ", row["startSeconds"], row["endSeconds"], row["start"], row["end"])
    home = Path("storage/validation/highlights")
    saved = json.loads((home/"cut-boundaries.json").read_text(encoding="utf-8")) if (home/"cut-boundaries.json").is_file() else {}
    (home/"cut-boundaries.json").write_text(json.dumps(dict(saved, **out), ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
