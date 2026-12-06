"""Two-pass loudness normalisation measured on exported files (AUD-004). No model and no provider.

    python tests/loudness_study.py SPEECH.mp4 MUSIC.mp4

SPEECH is an authorised recording of someone talking and MUSIC one without speech. From them the study makes quiet
speech, loud speech, music, silence and a source whose level jumps, exports each through `engine.media.render` with
normalisation on and off, and measures every exported file: integrated loudness and true peak (EBU R128), where the
audio and video streams start and how long they are, how far the normalised sound is shifted against the same export
at the source level, and what the two passes cost. One clip is also exported with the earlier one-pass filter.

Writes storage/validation/audio/loudness-study.json and leaves the exports beside it, outside Git.
"""
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
HOME = ROOT/"storage"/"validation"/"audio"
os.environ["CLIPR_STATE_DIR"] = str(HOME/"state")        # its own render lock: a live Studio export is not held up
(HOME/"state").mkdir(parents=True, exist_ok=True)

import numpy
from faster_whisper.audio import decode_audio

from engine import media


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", *map(str, args)], check=True, timeout=900)


def sources(speech, music):
    """Twenty-second test sources: the picture is kept small, the sound is what is under test."""
    made = HOME/"sources"
    made.mkdir(parents=True, exist_ok=True)
    picture = ["-vf", "scale=320:180", "-c:v", "libx264", "-preset", "veryfast", "-crf", "30", "-c:a", "aac", "-b:a", "160k"]
    out = {}
    for name, origin, start, sound in (("quiet speech", speech, 10, "volume=-8dB"), ("loud speech", speech, 10, "volume=14dB,alimiter=limit=0.97:level=false"),
                                       ("speech as recorded", speech, 40, "anull"), ("music", music, 20, "anull"),
                                       ("level jumps", speech, 10, "volume='if(lt(t,10),0.25,3)':eval=frame,alimiter=limit=0.97:level=false")):
        out[name] = made/(name.replace(" ", "-")+".mp4")
        ffmpeg("-ss", start, "-t", 30, "-i", origin, "-af", sound, *picture, out[name])
    out["silence"] = made/"silence.mp4"
    ffmpeg("-f", "lavfi", "-i", "testsrc2=s=320x180:r=30", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", 30, "-c:v", "libx264", "-preset", "veryfast",
           "-c:a", "aac", out["silence"])
    return out


def streams(path):
    data = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,start_time,duration", "-of", "json", str(path)],
                                     capture_output=True, text=True).stdout)["streams"]
    found = {item["codec_type"]: (float(item["start_time"]), float(item["duration"])) for item in data}
    return dict(audioMinusVideoStartMs=round(1000*(found["audio"][0]-found["video"][0]), 1), audioMinusVideoDurationMs=round(1000*(found["audio"][1]-found["video"][1]), 1))


def lag(one, two):
    """Milliseconds by which the sound of `one` trails the sound of `two`, from their 1 ms loudness envelopes. None for silence."""
    a, b = decode_audio(str(one), sampling_rate=16000), decode_audio(str(two), sampling_rate=16000)
    size = min(len(a), len(b))//16*16
    first, second = (numpy.abs(x[:size]).reshape(-1, 16).mean(axis=1) for x in (a, b))
    first, second = first-first.mean(), second-second.mean()
    power = float(numpy.sqrt(numpy.dot(first, first)*numpy.dot(second, second)))
    if power < 1e-9:
        return None, None
    shifts = range(-200, 201)
    scores = [float(numpy.dot(first[max(0, k):len(first)+min(0, k)], second[max(0, -k):len(second)+min(0, -k)])) for k in shifts]
    best = int(numpy.argmax(scores))
    return shifts[best], round(scores[best]/power, 3)


def export(source, clip, name, work):
    output = HOME/"exports"/f"{name}.mp4"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.unlink(missing_ok=True)
    folder = Path(tempfile.mkdtemp(dir=work))
    started = time.monotonic()
    details = media.render(source, media.probe(source), clip, output, folder) or {}
    return output, round(time.monotonic()-started, 2), details.get("loudness")


def main():
    made = sources(Path(sys.argv[1]), Path(sys.argv[2]))
    frame = dict(framing={"mode": "fit"}, output={"width": 720, "height": 1280})
    cases = {name: (path, dict(frame, title=name, startSeconds=2.0, endSeconds=22.0)) for name, path in made.items()}
    segment = lambda number, start, end: dict(frame, id=f"s{number}", sourceVideoId="study", startSeconds=start, endSeconds=end)
    cases["story of three cuts"] = (made["speech as recorded"], dict(title="story", output={"width": 720, "height": 1280}, segments=[segment(1, 1.0, 7.0), segment(2, 12.0, 19.0), segment(3, 22.0, 29.0)]))
    cases["story across a level jump"] = (made["level jumps"], dict(title="story", output={"width": 720, "height": 1280}, segments=[segment(1, 2.0, 9.0), segment(2, 11.0, 18.0), segment(3, 20.0, 27.0)]))
    result = {}
    with tempfile.TemporaryDirectory() as work:
        for name, (source, clip) in cases.items():
            def flagged(value):
                if "segments" in clip:
                    return dict(clip, segments=[dict(part, normaliseAudio=value) for part in clip["segments"]])
                return dict(clip, normaliseAudio=value)
            slug = name.replace(" ", "-")
            plain, plain_seconds, _ = export(source, flagged(False), slug+"-original", work)
            levelled, seconds, report = export(source, flagged(True), slug+"-normalised", work)
            shift, alike = lag(levelled, plain)
            before, after = media.rendered_loudness(plain), media.rendered_loudness(levelled)
            entry = dict(original=dict(integratedLufs=before["integratedLufs"], truePeakDbfs=before["truePeakDbfs"], renderSeconds=plain_seconds, **streams(plain)),
                         normalised=dict(integratedLufs=after["integratedLufs"], truePeakDbfs=after["truePeakDbfs"], withinGate=after["withinGate"], renderSeconds=seconds,
                                         **streams(levelled), lagAgainstOriginalMs=shift, envelopeCorrelation=alike),
                         engineReport=report, overheadSeconds=round(seconds-plain_seconds, 2),
                         overheadShare=round((seconds-plain_seconds)/plain_seconds, 3))
            result[name] = entry
            print(name, json.dumps({key: entry[key] for key in ("original", "normalised", "overheadSeconds")}), flush=True)
        # The earlier one-pass filter on the case that showed the fault, for comparison.
        source, clip = cases["quiet speech"]
        once = HOME/"exports"/"quiet-speech-one-pass.mp4"
        ffmpeg("-ss", clip["startSeconds"], "-t", clip["endSeconds"]-clip["startSeconds"], "-i", source, "-vf", "scale=320:180", "-c:v", "libx264", "-preset", "veryfast",
               "-af", "loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000", "-c:a", "aac", once)
        result["quiet speech, earlier one-pass filter"] = media.rendered_loudness(once)
        print("one pass", result["quiet speech, earlier one-pass filter"])
    (HOME/"loudness-study.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
