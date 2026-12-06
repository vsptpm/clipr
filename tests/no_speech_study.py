"""Words invented where nobody speaks (CAP-013): settings of the installed recogniser compared on the same audio.

Not a unit test. The existing Whisper Small model only, no download and no provider. Each setting is run on the
no-speech fixtures (music, digital silence, pink noise), where the right answer is no words, and on English
speech, where it must not lose words.

    python tests/no_speech_study.py
"""
import json
import sys
import time
from pathlib import Path

from faster_whisper import WhisperModel
from faster_whisper.audio import decode_audio

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import transcript_eval as ev          # noqa: E402

HOME = Path("storage/validation/transcription")
OUT = HOME/"results"/"no-speech-study.json"
RATE = 16000


def doubtful(segment):
    """A short segment the model itself is unsure of: the shape of the invented words seen on music."""
    words = segment.words or []
    if len(words) > 3:
        return False
    sure = sum(word.probability for word in words)/len(words) if words else 0.0
    return segment.no_speech_prob > 0.5 or sure < 0.6


SETTINGS = {
    "baseline": (dict(), None),
    "voice-filter": (dict(vad_filter=True), None),
    "silence-threshold": (dict(hallucination_silence_threshold=2.0), None),
    "doubtful-short-segments-dropped": (dict(), doubtful),
    "voice-filter+doubtful-dropped": (dict(vad_filter=True), doubtful),
    "voice-filter+silence-threshold": (dict(vad_filter=True, hallucination_silence_threshold=2.0), None),
    # Only gaps of five seconds or more are skipped, and a second is kept on each side of speech.
    "voice-filter-long-gaps": (dict(vad_filter=True, vad_parameters=dict(min_silence_duration_ms=5000, speech_pad_ms=1000)), None),
}


def main():
    model = WhisperModel("storage/models/faster-whisper-small", device="cpu", compute_type="int8", cpu_threads=4, local_files_only=True)
    load = lambda name, seconds: decode_audio(str(HOME/"media"/f"{name}.mov"))[:int(seconds*RATE)]
    quiet = {name: load(name, 120) for name in ("music-no-speech", "silence", "noise")}
    reference = lambda name: json.loads((HOME/"references"/f"{name}.json").read_text(encoding="utf-8"))
    read = [unit for unit in reference("fleurs-en")["utterances"] if unit["end"] <= 120]
    speech = {
        "narration": (load("narration", 81), " ".join(cue["text"] for cue in reference("narration")["cues"])),
        "fleurs-en": (load("fleurs-en", read[-1]["end"]), " ".join(unit["text"] for unit in read)),
    }
    chosen = sys.argv[1:] or list(SETTINGS)    # name settings to run only those; earlier results are kept
    out = json.loads(OUT.read_text(encoding="utf-8")) if sys.argv[1:] and OUT.is_file() else {}
    for name, (options, drop) in ((name, SETTINGS[name]) for name in chosen):
        row = dict(noSpeech={}, speech={})
        for key, audio in quiet.items():
            for language in ("en", None):
                clock = time.monotonic()
                segments = [s for s in model.transcribe(audio, language=language, word_timestamps=True, **options)[0] if not (drop and drop(s))]
                row["noSpeech"][f"{key}:{language or 'auto'}"] = dict(words=sum(len(s.text.split()) for s in segments), segments=len(segments),
                                                                    text=" ".join(s.text.strip() for s in segments)[:120], seconds=round(time.monotonic()-clock, 1))
        for key, (audio, text) in speech.items():
            clock = time.monotonic()
            kept, dropped = [], []
            for s in model.transcribe(audio, language="en", word_timestamps=True, **options)[0]:
                (dropped if drop and drop(s) else kept).append(s.text.strip())
            score = ev.score(text, " ".join(kept))
            row["speech"][key] = dict(wer=score["words"]["rate"], deleted=score["words"]["delete"], inserted=score["words"]["insert"],
                                      droppedSegments=dropped, seconds=round(time.monotonic()-clock, 1))
        row["inventedWords"] = sum(item["words"] for item in row["noSpeech"].values())
        out[name] = row
        OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        print(name, "invented", row["inventedWords"], {k: v["words"] for k, v in row["noSpeech"].items()},
              {k: (v["wer"], v["deleted"], len(v["droppedSegments"])) for k, v in row["speech"].items()}, flush=True)
    print("finished", flush=True)


if __name__ == "__main__":
    main()
