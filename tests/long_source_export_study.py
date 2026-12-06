"""Exports from late in a recording longer than an hour, checked against the source (LFA-005). No model, no provider.

    python tests/long_source_export_study.py SOURCE.mp4 [--transcript TRANSCRIPT.json] [--name NAME] [--at SECONDS ...]

SOURCE is an authorised local video longer than 60 minutes. The production limit refuses such a file, so the study
raises `CLIPR_MAX_SECONDS` for its own engine processes only; nothing in the code or in Studio changes.

It exports, through `python -m engine process` as Studio's worker does: a highlight from the last minutes with
captions and normalised sound, a highlight from late in the source at the source level, and a story of three cuts taken
from the start, the middle and the end. For every export it measures

- where the sound really comes from: the export's sound is lined up against the source's sound at the requested time,
- that audio and video start together and are equally long,
- that each caption carries the words the transcript has at that source time,
- wall time, processor time and peak memory of the engine and its encoders, and the most the job folder held.

It also saves one frame per cut, for a person to read a burned-in clock where the source has one.

Writes storage/validation/long/NAME-study.json and the exports beside it, outside Git.
"""
import argparse
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import numpy
import psutil
from faster_whisper.audio import decode_audio

LIMIT = "14400"


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", *map(str, args)], check=True, timeout=900)


def envelope(samples):
    size = len(samples)//16*16
    values = numpy.abs(samples[:size]).reshape(-1, 16).mean(axis=1)
    return values-values.mean()


def offset(export, source, at, seconds, skip=0.0, search=2.0):
    """Milliseconds by which the export's sound, from `skip` s in, trails the source's sound at `at`. With how alike they are."""
    work = export.with_suffix(".compare.wav")
    ffmpeg("-ss", max(0.0, at-search), "-t", seconds+2*search, "-i", source, "-vn", "-ac", "1", "-ar", "16000", work)
    wide = envelope(decode_audio(str(work), sampling_rate=16000))
    work.unlink()
    whole = decode_audio(str(export), sampling_rate=16000)
    mine = envelope(whole[int(skip*16000):int((skip+seconds)*16000)])
    lead = int(min(search, at)*1000)
    best, score = None, -1.0
    norm = float(numpy.sqrt(numpy.dot(mine, mine)))
    for shift in range(0, len(wide)-len(mine)+1):
        window = wide[shift:shift+len(mine)]
        power = norm*float(numpy.sqrt(numpy.dot(window, window)))
        value = float(numpy.dot(mine, window))/power if power > 1e-9 else 0.0
        if value > score:
            best, score = shift, value
    return (None, None) if best is None else (best-lead, round(score, 3))


def streams(path):
    data = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,start_time,duration,width,height", "-of", "json", str(path)],
                                     capture_output=True, text=True).stdout)["streams"]
    found = {item["codec_type"]: item for item in data}
    return dict(width=found["video"]["width"], height=found["video"]["height"], videoSeconds=round(float(found["video"]["duration"]), 3),
                audioSeconds=round(float(found["audio"]["duration"]), 3),
                audioMinusVideoStartMs=round(1000*(float(found["audio"]["start_time"])-float(found["video"]["start_time"])), 1))


def folder_bytes(folder):
    total = 0
    for path in folder.rglob("*"):
        try:
            total += path.stat().st_size if path.is_file() else 0
        except OSError:
            pass
    return total


def run_engine(source, timeline, output, subtitles):
    """One export through the engine's command, with what it cost."""
    command = [sys.executable, "-m", "engine", "process", "--input", str(source), "--timeline", str(timeline), "--confirm-rights", "--language", "en",
               "--max-duration", "180", "--output", str(output), "--cache", str(output/"captions.sqlite3")]
    if subtitles:
        command += ["--subtitles", "en", str(subtitles)]
    env = dict(os.environ, CLIPR_MAX_SECONDS=LIMIT, CLIPR_STATE_DIR=str(output/"state"), PYTHONIOENCODING="utf-8")
    (output/"state").mkdir(parents=True, exist_ok=True)
    peak = dict(rss=0, disk=0)
    cpu = {}
    started = time.monotonic()
    process = subprocess.Popen(command, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    parent = psutil.Process(process.pid)

    def watch():
        while process.poll() is None:
            rss = 0
            try:
                family = [parent, *parent.children(recursive=True)]
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                break
            for item in family:
                try:
                    rss += item.memory_info().rss
                    cpu[(item.pid, item.create_time())] = sum(item.cpu_times()[:2])
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
            peak["rss"] = max(peak["rss"], rss)
            peak["disk"] = max(peak["disk"], folder_bytes(output))
            time.sleep(0.1)

    thread = threading.Thread(target=watch, daemon=True)
    thread.start()
    text = process.communicate(timeout=1800)[0]
    thread.join(5)
    if process.returncode:
        raise RuntimeError(text[-1500:])
    run = sorted(output.glob("run-*"))[-1]
    return run, dict(wallSeconds=round(time.monotonic()-started, 2), cpuSeconds=round(sum(cpu.values()), 2), peakMemoryMb=round(peak["rss"]/2**20),
                     peakJobFolderMb=round(peak["disk"]/2**20, 1), leftInJobFolderMb=round(folder_bytes(output)/2**20, 1))


def srt(transcript, path):
    stamp = lambda t: f"{int(t)//3600:02d}:{int(t)%3600//60:02d}:{int(t)%60:02d},{int(round(t*1000))%1000:03d}"
    lines = []
    for number, row in enumerate(transcript["segments"], 1):
        lines.append(f"{number}\n{stamp(row['start'])} --> {stamp(row['end'])}\n{' '.join(row['text'].split())}\n")
    path.write_text("\n".join(lines), encoding="utf-8")


def words_at(transcript, start, end):
    return " ".join(word["text"] for row in transcript["segments"] for word in row.get("words") or [] if start <= (word["start"]+word["end"])/2 <= end).lower()


def check_captions(captions, transcript, start, rate=1.0):
    """How many cues hold only words the transcript has within a second of the cue's source time."""
    strip = lambda text: "".join(ch for ch in text.lower() if ch.isalnum() or ch == " ").split()
    good = 0
    for cue in captions:
        a, b = start+cue["start"]*rate, start+cue["end"]*rate
        there = set(strip(words_at(transcript, a-1.0, b+1.0)))
        mine = strip(cue["text"])
        good += bool(mine) and all(word in there for word in mine)
    return dict(cues=len(captions), cuesMatchingTheTranscriptAtThatSourceTime=good,
                first=dict(text=captions[0]["text"], sourceSeconds=round(start+captions[0]["start"]*rate, 2)) if captions else None)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", type=Path)
    parser.add_argument("--transcript", type=Path)
    parser.add_argument("--name", default=None)
    parser.add_argument("--at", type=float, nargs="*", help="Three source times for the story: early, middle, late")
    parser.add_argument("--cases", type=Path, help="JSON of {label: clip} to export instead of the built-in cases; a story's segments get this study's defaults")
    args = parser.parse_args()
    source = args.source.resolve()
    name = args.name or source.stem
    home = (source.parent if "validation" in source.parts else ROOT/"storage"/"validation"/"long")/f"{name}-study"
    home.mkdir(parents=True, exist_ok=True)
    duration = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(source)], capture_output=True, text=True).stdout)
    transcript = json.loads(args.transcript.read_text(encoding="utf-8")) if args.transcript else None
    subtitles = None
    if transcript:
        subtitles = home/"source.srt"
        srt(transcript, subtitles)
    early, middle, late = args.at or (300.0, round(duration/2), round(duration-240))
    output = {"width": 720, "height": 1280}
    segment = lambda number, start, seconds: dict(id=f"s{number}", sourceVideoId="local", startSeconds=start, endSeconds=start+seconds, framing={"mode": "fit"},
                                                  captionsEnabled=bool(transcript), normaliseAudio=True)
    cases = {
        "highlight in the last minutes": dict(title="late", startSeconds=round(duration-150), endSeconds=round(duration-150)+30, framing={"mode": "fit"},
                                              normaliseAudio=True, captionsEnabled=bool(transcript), output=output),
        "highlight late, source level": dict(title="late original", startSeconds=round(duration*0.8), endSeconds=round(duration*0.8)+20, framing={"mode": "fit"},
                                             normaliseAudio=False, captionsEnabled=False, output=output),
        "story from start, middle and end": dict(title="story", output=output, segments=[segment(1, early, 8), segment(2, middle, 8), segment(3, late, 8)]),
    }
    if args.cases:
        cases = json.loads(args.cases.read_text(encoding="utf-8"))
        for clip in cases.values():
            clip.setdefault("output", output)
            for part in clip.get("segments", []):
                for key, value in dict(framing={"mode": "fit"}, captionsEnabled=bool(transcript), normaliseAudio=True).items():
                    part.setdefault(key, value)
    report = dict(source=dict(file=source.name, seconds=round(duration, 3), megabytes=round(source.stat().st_size/2**20)), productionLimitSeconds=3600,
                  limitForThisStudyOnly=int(LIMIT), cases={})
    for label, clip in cases.items():
        folder = home/label.replace(" ", "-").replace(",", "")
        if folder.exists():
            import shutil
            shutil.rmtree(folder)
        folder.mkdir()
        story = "segments" in clip
        timeline = folder/"timeline.json"
        timeline.write_text(json.dumps(dict(version=3 if story else 1, clips=[clip])), encoding="utf-8")
        run, cost = run_engine(source, timeline, folder, subtitles)
        export = next(run.glob("*.mp4"))
        made = json.loads((run/"timeline.json").read_text(encoding="utf-8"))["clips"][0]
        stats = json.loads((run/"report.json").read_text(encoding="utf-8"))
        entry = dict(cost=cost, streams=streams(export), warnings=stats.get("warnings"), megabytes=round(export.stat().st_size/2**20, 2))
        parts = clip["segments"] if story else [clip]
        made_parts = made["segments"] if story else [made]
        entry["cuts"], at = [], 0.0
        for index, (part, done) in enumerate(zip(parts, made_parts)):
            seconds = part["endSeconds"]-part["startSeconds"]
            shift, alike = offset(export, source, part["startSeconds"], seconds-1.0, skip=at+0.5)
            frame = folder/f"frame-{index+1}.jpg"
            ffmpeg("-ss", at+1.0, "-i", export, "-frames:v", "1", frame)
            cut = dict(sourceStartSeconds=part["startSeconds"], sourceEndSeconds=part["endSeconds"], exportStartSeconds=round(at, 3),
                       soundOffsetAgainstSourceMs=None if shift is None else shift-500, soundLikeness=alike, frameAtOneSecondIn=frame.name,
                       frameShouldShowSourceSeconds=part["startSeconds"]+1.0)
            if transcript and done.get("captions"):
                cut["captions"] = check_captions(done["captions"], transcript, 0.0 if story else part["startSeconds"])  # a story keeps its cues in source time
            entry["cuts"].append(cut)
            at += seconds
        entry["expectedSeconds"] = round(at, 3)
        report["cases"][label] = entry
        print(label, json.dumps(entry, ensure_ascii=False), flush=True)
    (home.parent/f"{name}-study.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
