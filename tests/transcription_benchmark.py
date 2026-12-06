"""Real speech through the whole-source transcript stage, scored against independent references.

Not a unit test: it needs the local speech model and the fixtures named in examples/transcription-fixtures.json,
which stay outside Git. `prepare` builds the media and the reference files, `run` recognises and scores one
fixture, `interrupt` exercises cancellation and a killed run on the long recording. No provider is contacted.

    python tests/transcription_benchmark.py prepare
    python tests/transcription_benchmark.py run fleurs-ml --language ml
"""
import argparse
import json
import os
import re
import subprocess
import sys
import threading
import time
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
HOME = ROOT/"storage"/"validation"/"transcription"
RAW, MEDIA, REFERENCES, RESULTS, TEMP = HOME/"raw", HOME/"media", HOME/"references", HOME/"results", HOME/"temp"
MODEL = ROOT/"storage"/"models"/os.getenv("CLIPR_BENCH_MODEL", "faster-whisper-small")    # a folder name under storage/models
os.environ.setdefault("CLIPR_TEMP_DIR", str(TEMP))
os.environ.pop("CLIPR_YOUTUBE_TOKEN", None)

import numpy as np
import psutil

from engine import stages, transcript, workspace
from engine import transcript_eval as ev

RATE = 16000
GAP = 1.0     # silence placed between read sentences


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", *map(str, args)], check=True, timeout=1800)


def to_mov(source, target):
    """Any authorised recording as 16 kHz mono PCM in a MOV, the container the pipeline reads. Lossless from here on."""
    ffmpeg("-i", source, "-vn", "-ac", "1", "-ar", RATE, "-c:a", "pcm_s16le", target)


def samples(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", str(path), "-f", "s16le", "-ac", "1", "-ar", str(RATE), "-"],
                         check=True, capture_output=True, timeout=600).stdout
    return np.frombuffer(raw, dtype=np.int16)


def speech_edges(audio):
    """First and last moment a clip is louder than a tenth of its own peak, from 10 ms frames. Measured from the sound alone."""
    frame = RATE//100
    count = len(audio)//frame
    level = np.abs(audio[:count*frame].astype(np.int32)).reshape(count, frame).max(axis=1)
    loud = np.nonzero(level > max(300, level.max()*0.1))[0]
    return (float(loud[0])/100, float(loud[-1]+1)/100) if len(loud) else (0.0, len(audio)/RATE)


# ---- preparation --------------------------------------------------------------------------------------

def prepare_fleurs(code, name):
    folder = RAW/"fleurs"/code
    rows = {row[1]: row for row in (line.split("\t") for line in (folder/"dev.tsv").read_text(encoding="utf-8").splitlines())}
    pieces, utterances, at = [], [], 0.0
    silence = np.zeros(int(GAP*RATE), dtype=np.int16)
    for path in sorted(folder.glob("*.wav")):
        audio = samples(path)
        first, last = speech_edges(audio)
        row = rows[path.name]
        utterances.append(dict(file=path.name, sentence=row[0], speaker=row[6], start=round(at, 3), end=round(at+len(audio)/RATE, 3),
                               speechStart=round(at+first, 3), speechEnd=round(at+last, 3), text=row[2].strip()))
        pieces += [audio, silence]
        at += (len(audio)+len(silence))/RATE
    pcm = HOME/f"{name}.pcm"
    np.concatenate(pieces).tofile(pcm)
    ffmpeg("-f", "s16le", "-ar", RATE, "-ac", "1", "-i", pcm, "-c:a", "pcm_s16le", MEDIA/f"{name}.mov")
    pcm.unlink()
    (REFERENCES/f"{name}.json").write_text(json.dumps(dict(kind="read-sentences", seconds=round(at, 3), utterances=utterances),
                                                      ensure_ascii=False, indent=1), encoding="utf-8")
    return len(utterances), round(at)


def prepare_ami(meeting="ES2002a"):
    to_mov(RAW/f"{meeting}.Mix-Headset.wav", MEDIA/"ami-meeting.mov")
    words, sounds = [], []
    with zipfile.ZipFile(RAW/"ami_public_manual_1.6.2.zip") as archive:
        for speaker in "ABCD":
            root = ET.fromstring(archive.read(f"words/{meeting}.{speaker}.words.xml"))
            for item in root:
                if item.get("starttime") is None or item.get("endtime") is None:
                    continue
                span = dict(start=float(item.get("starttime")), end=float(item.get("endtime")), speaker=speaker)
                if item.tag == "w" and item.get("punc") != "true" and (item.text or "").strip():
                    words.append(dict(span, text=item.text.strip(), truncated=item.get("trunc") == "true"))
                elif item.tag == "vocalsound":
                    sounds.append(dict(span, type=item.get("type")))
    words.sort(key=lambda item: (item["start"], item["end"]))
    overlapped = sum(1 for a, b in zip(words, words[1:]) if b["start"] < a["end"] and a["speaker"] != b["speaker"])
    (REFERENCES/"ami-meeting.json").write_text(json.dumps(dict(
        kind="timed-words", words=words, sounds=sounds, speakers=4, overlappedWordPairs=overlapped), indent=1), encoding="utf-8")
    return len(words), sum(item["type"] == "laugh" for item in sounds)


def prepare_court():
    from pypdf import PdfReader
    to_mov(RAW/"scotus-23-719.mp3", MEDIA/"court-argument.mov")
    lines = []
    for page in PdfReader(RAW/"scotus-23-719.pdf").pages[3:]:
        text = page.extract_text()
        if "Official" not in text:
            continue
        body = text.split("Official", 1)[1]
        for line in body.splitlines():
            match = re.match(r"\s*(\d{1,2})\s+(\S.*)$", line)
            if match and 1 <= int(match.group(1)) <= 25:
                lines.append(match.group(2).strip())
        if any("Whereupon" in line for line in lines[-25:]):
            break
    speaker = re.compile(r"^((?:CHIEF )?JUSTICE [A-Z][A-Za-z']+|M[RS]\. [A-Z][A-Za-z']+|GENERAL [A-Z]+):\s*(.*)$")
    heading = re.compile(r"^(ORAL ARGUMENT OF|REBUTTAL ARGUMENT OF|ON BEHALF OF|P R O C E E D I N G S|\(\d+:\d+ [ap]\.m\.\))")
    turns, notes = [], []
    for line in lines:
        if heading.match(line) or re.fullmatch(r"[A-Z .,]+ESQ\.?|[A-Z ,.']+", line) and not speaker.match(line) and len(line.split()) <= 8 and turns and line.isupper():
            continue
        found = speaker.match(line)
        if found:
            turns.append(dict(speaker=found.group(1), text=found.group(2)))
        elif turns:
            turns[-1]["text"] += " "+line
    for turn in turns:
        notes += re.findall(r"\(([A-Z][a-z]+)\.\)", turn["text"])
        turn["text"] = re.sub(r"\((?:Laughter|Whereupon[^)]*)\.?\)", " ", turn["text"])
        turn["text"] = " ".join(turn["text"].split())
    turns = [turn for turn in turns if turn["text"]]
    (REFERENCES/"court-argument.json").write_text(json.dumps(dict(
        kind="turns", turns=turns, speakers=sorted({turn["speaker"] for turn in turns}), laughterNotes=notes.count("Laughter")),
        indent=1), encoding="utf-8")
    return len(turns), len({turn["speaker"] for turn in turns})


def prepare_narration():
    from engine.captions import parse
    to_mov(ROOT/"storage"/"validation"/"media"/"education.mp4", MEDIA/"narration.mov")
    cues = parse((ROOT/"storage"/"validation"/"media"/"education-en.srt").read_text(encoding="utf-8-sig"))
    (REFERENCES/"narration.json").write_text(json.dumps(dict(
        kind="timed-cues", cues=[dict(start=cue.start, end=cue.end, text=cue.text) for cue in cues]), indent=1), encoding="utf-8")
    return len(cues)


def prepare_quiet():
    to_mov(ROOT/"storage"/"validation"/"media"/"travel.mp4", MEDIA/"music-no-speech.mov")
    ffmpeg("-f", "lavfi", "-i", f"anullsrc=r={RATE}:cl=mono", "-t", "120", "-c:a", "pcm_s16le", MEDIA/"silence.mov")
    ffmpeg("-f", "lavfi", "-i", f"anoisesrc=r={RATE}:color=pink:amplitude=0.05", "-t", "120", "-c:a", "pcm_s16le", MEDIA/"noise.mov")
    for name in ("music-no-speech", "silence", "noise"):
        (REFERENCES/f"{name}.json").write_text(json.dumps(dict(kind="no-speech")), encoding="utf-8")


PODCAST = "nasa-hwhap-418"
PODCAST_SPEAKERS = ("Leah Cheshier", "Steven Hirshorn")


def prepare_podcast():
    """NASA, Houston We Have a Podcast, episode 418: the audio as published and the transcript on its page as speaker turns.

    The raw files are fetched by hand after the rights check recorded in examples/transcription-fixtures.json:
    raw/nasa-hwhap-418.mp3 and raw/nasa-hwhap-418.html. The page marks intro and outro music, which is third-party
    material: the markers are kept as positions so that the music can be left out of any clip.
    """
    import html
    for folder in (MEDIA, REFERENCES, RESULTS, TEMP):
        folder.mkdir(parents=True, exist_ok=True)
    to_mov(RAW/f"{PODCAST}.mp3", MEDIA/f"{PODCAST}.mov")
    page = (RAW/f"{PODCAST}.html").read_text(encoding="utf-8")
    page = re.sub(r"<script.*?</script>|<style.*?</style>", " ", page, flags=re.S)
    lines = [line.strip() for line in html.unescape(re.sub(r"<[^>]+>", "\n", page)).split("\n") if line.strip()]
    first = max(i for i, line in enumerate(lines) if line == "Transcript")+1
    last = next(i for i in range(first, len(lines)) if lines[i] == "National Aeronautics and Space Administration")
    turns, music = [], []
    for line in lines[first:last]:
        if line in PODCAST_SPEAKERS:
            turns.append(dict(speaker=line, text=""))
        elif re.fullmatch(r"<[^<>]*Music[^<>]*>", line):
            music.append(dict(marker=line.strip("<>"), afterTurn=len(turns)-1))
        elif turns:
            joiner = "" if re.match(r"[.,;:!?]", line) else " "
            turns[-1]["text"] = (turns[-1]["text"]+joiner+line).strip()
    turns = [turn for turn in turns if turn["text"]]
    (REFERENCES/f"{PODCAST}.json").write_text(json.dumps(dict(
        kind="turns", turns=turns, speakers=sorted({turn["speaker"] for turn in turns}), music=music,
        note="The official transcript on the episode page. It is edited for reading, so fillers and false starts that are spoken may be absent."),
        indent=1, ensure_ascii=False), encoding="utf-8")
    return len(turns), len({turn["speaker"] for turn in turns}), sum(len(turn["text"].split()) for turn in turns), music


def prepare():
    for folder in (MEDIA, REFERENCES, RESULTS, TEMP):
        folder.mkdir(parents=True, exist_ok=True)
    out = dict(fleursMalayalam=prepare_fleurs("ml_in", "fleurs-ml"), fleursEnglish=prepare_fleurs("en_us", "fleurs-en"),
               fleursHindi=prepare_fleurs("hi_in", "fleurs-hi"), amiWordsLaughs=prepare_ami(), courtTurnsSpeakers=prepare_court(),
               narrationCues=prepare_narration())
    prepare_quiet()
    wikitongues = ROOT/"storage"/"phase2-bench"/"wikitongues-ml.mp4"
    if wikitongues.exists():
        to_mov(wikitongues, MEDIA/"wikitongues-ml.mov")
        (REFERENCES/"wikitongues-ml.json").write_text(json.dumps(dict(kind="none")), encoding="utf-8")
    print(json.dumps(out))


# ---- measurement --------------------------------------------------------------------------------------

class Sampler:
    """Peak memory of this process and its children and peak size of the temporary folder, sampled ten times a second."""
    def __enter__(self):
        self.memory = self.temporary = 0
        self.done = threading.Event()
        self.thread = threading.Thread(target=self.loop)
        self.thread.start()
        return self

    def loop(self):
        me = psutil.Process()
        while not self.done.wait(0.1):
            used = 0
            for process in [me, *me.children(recursive=True)]:
                try:
                    used += process.memory_info().rss
                except psutil.Error:
                    pass
            self.memory = max(self.memory, used)
            try:
                self.temporary = max(self.temporary, workspace.folder_bytes(TEMP))
            except OSError:
                pass

    def __exit__(self, *exc):
        self.done.set()
        self.thread.join()


def hypothesis(result):
    """Scored tokens of a transcript, each with the times of the measured word it came from, and the index that ends each segment."""
    words, ends = [], []
    for segment in result["segments"]:
        source = segment.get("words") or [dict(text=segment["text"], start=None, end=None)]
        for word in source:
            for token in ev.tokens(word["text"]):
                words.append(dict(text=token, start=word["start"], end=word["end"]))
        if words:
            ends.append(len(words)-1)
    return words, sorted(set(ends))


def sentence_ends(text):
    """Token indices that end a sentence in punctuated reference text. Common abbreviations do not end one."""
    ends, count = [], 0
    for raw in text.split():
        size = len(ev.tokens(raw))
        if not size:
            continue
        count += size
        bare = raw.rstrip("\"')”")
        if bare.endswith(("?", "!", "।")) or bare.endswith(".") and bare.rstrip(".").casefold() not in {
                "mr", "ms", "mrs", "dr", "v", "no", "u.s", "st", "jr", "sr", "e.g", "i.e", "sec", "art"} and not re.fullmatch(r"[A-Z]\.", bare):
            ends.append(count-1)
    return ends


def edge_errors(units, operations, words):
    """Start and end error of each reference unit that has timed edges, from the first and last recognised word aligned to it."""
    partner = {i: j for kind, i, j in operations if kind == "match"}
    starts, ends = [], []
    for first, last, begin, finish in units:
        hits = [partner[i] for i in range(first, last+1) if i in partner and words[partner[i]]["start"] is not None]
        if len(hits) < max(1, (last-first+1)//2):
            continue
        if first in partner and words[partner[first]]["start"] is not None:
            starts.append(words[partner[first]]["start"]-begin)
        if last in partner and words[partner[last]]["end"] is not None:
            ends.append(words[partner[last]]["end"]-finish)
    return dict(start=ev.spread(starts), end=ev.spread(ends))


def evaluate(name, result):
    reference = json.loads((REFERENCES/f"{name}.json").read_text(encoding="utf-8"))
    words, segment_ends = hypothesis(result)
    hyp = [word["text"] for word in words]
    text = " ".join(segment["text"] for segment in result["segments"])
    out = dict(referenceKind=reference["kind"], hypothesisWords=len(hyp), segments=len(result["segments"]),
               scripts=transcript.scripts(text),
               readability=ev.readability(result["segments"]), measuredWords=result["timing"]["words"],
               recogniserConfidence=result["confidence"])
    if reference["kind"] in ("no-speech", "none"):
        return out

    def scored(ref):
        operations = ev.align(ref, hyp)
        missed, invented = ev.runs(operations, "delete"), ev.runs(operations, "insert")
        ref_text = " ".join(ref)
        out.update(words=ev.error_rate(operations, len(ref)),
                   characters=ev.error_rate(ev.align(list(ref_text.replace(" ", "")), list(" ".join(hyp).replace(" ", ""))), len(ref_text.replace(" ", ""))),
                   missedRuns=dict(count=len(missed), words=sum(len(run) for run in missed)),
                   inventedRuns=dict(count=len(invented), words=sum(len(run) for run in invented),
                                     examples=[" ".join(hyp[j] for _, _, j in run)[:120] for run in invented[:5]]),
                   byScript=ev.by_script(operations, ref))
        return operations

    if reference["kind"] == "read-sentences":
        ref, units, ends, sentences = [], [], [], 0
        for item in reference["utterances"]:
            piece = ev.tokens(item["text"])
            units.append((len(ref), len(ref)+len(piece)-1, item["speechStart"], item["speechEnd"]))
            ref += piece
            ends.append(len(ref)-1)
            sentences += len(sentence_ends(item["text"])) or 1
        operations = scored(ref)
        out.update(utteranceEdges=edge_errors(units, operations, words),
                   utteranceBoundaries=ev.boundary_agreement(operations, set(ends), set(segment_ends)),
                   segmentsPerUtterance=round(len(result["segments"])/len(units), 2), referenceSentences=sentences)
    elif reference["kind"] == "timed-words":
        ref_words = []
        for item in reference["words"]:
            ref_words += [dict(text=token, start=item["start"], end=item["end"], speaker=item["speaker"]) for token in ev.tokens(item["text"])]
        operations = scored([word["text"] for word in ref_words])
        changes = {index for index, (a, b) in enumerate(zip(ref_words, ref_words[1:])) if a["speaker"] != b["speaker"]}
        timing = ev.word_timing(operations, ref_words, words)
        chunks = [tuple(chunk["span"]) for chunk in result.get("chunks", [])]
        per_chunk = []
        for a, b in chunks:
            picked = [(kind, i, j) for kind, i, j in operations if kind == "match" and a <= ref_words[i]["start"] < b]
            per_chunk.append(dict(span=[a, b], start=ev.word_timing(picked, ref_words, words)["start"]))
        laughs = [item for item in reference["sounds"] if item["type"] == "laugh"]
        out.update(wordTiming=timing, wordTimingByChunk=per_chunk, speakerChanges=ev.boundary_agreement(operations, changes, set(segment_ends)),
                   laughs=len(laughs), overlappedWordPairs=reference["overlappedWordPairs"])
    elif reference["kind"] == "turns":
        ref, ends, changes = [], [], []
        for turn in reference["turns"]:
            base = len(ref)
            ends += [base+index for index in sentence_ends(turn["text"])]
            ref += ev.tokens(turn["text"])
            if len(ref) > base:
                changes.append(len(ref)-1)
        operations = scored(ref)
        out.update(sentenceBoundaries=ev.boundary_agreement(operations, set(ends), set(segment_ends)),
                   speakerChanges=ev.boundary_agreement(operations, set(changes[:-1]), set(segment_ends)),
                   referenceTurns=len(reference["turns"]), referenceSpeakers=len(reference["speakers"]))
    elif reference["kind"] == "timed-cues":
        ref, units, ends = [], [], []
        for cue in reference["cues"]:
            piece = ev.tokens(cue["text"])
            units.append((len(ref), len(ref)+len(piece)-1, cue["start"], cue["end"]))
            ref += piece
            ends.append(len(ref)-1)
        operations = scored(ref)
        out.update(cueEdges=edge_errors(units, operations, words))
    return out


def continuity(result):
    """Checks that hold for any transcript: times rise, nothing overlaps, and no words repeat across a chunk join."""
    segments = result["segments"]
    disorder = sum(1 for a, b in zip(segments, segments[1:]) if b["start"] < a["start"])
    overlap = sum(1 for a, b in zip(segments, segments[1:]) if b["start"] < a["end"]-1e-6)
    words = [word for segment in segments for word in segment.get("words", [])]
    word_disorder = sum(1 for a, b in zip(words, words[1:]) if b["start"] < a["start"]-1e-6)
    outside = sum(1 for word in words if word["start"] < 0 or word["end"] > result["source"]["durationSeconds"]+0.5)
    repeats = []
    for join in result.get("stitching", {}).get("joins", []):
        cut = join["cut"]
        if cut is None:
            continue
        before = [ev.normalise(word["text"]) for word in words if cut-6 <= word["start"] < cut][-6:]
        after = [ev.normalise(word["text"]) for word in words if cut <= word["start"] < cut+6][:6]
        size = next((n for n in range(min(len(before), len(after)), 2, -1) if before[-n:] == after[:n]), 0)
        if size:
            repeats.append(dict(cut=cut, words=" ".join(after[:size])))
    return dict(segmentsOutOfOrder=disorder, segmentsOverlapping=overlap, wordsOutOfOrder=word_disorder, wordsOutsideSource=outside,
                joins=len(result.get("stitching", {}).get("joins", [])), duplicatesRemoved=result.get("stitching", {}).get("duplicatesRemoved"),
                repeatedAcrossJoin=repeats, measuredWords=len(words))


def run(name, language, store_path=None, label=None):
    label = label or f"{name}-{language}"
    source = MEDIA/f"{name}.mov"
    with stages.Store(store_path or HOME/"stages.sqlite3") as store, Sampler() as sample:
        clock, cpu = time.monotonic(), time.process_time()
        result = transcript.build(source, language=language, model=MODEL, store=store, run_id=label)
        wall, cpu = time.monotonic()-clock, time.process_time()-cpu
        chunk_seconds = store.db.execute(
            "SELECT SUM(seconds) FROM stages WHERE kind='transcript-chunk' AND key IN (SELECT key FROM run_stages WHERE run=?)", (label,)).fetchone()[0]
        clock = time.monotonic()
        again = transcript.build(source, language=language, model=MODEL, store=store)
        reuse = time.monotonic()-clock
    duration = result["source"]["durationSeconds"]
    out = dict(fixture=name, language=result["language"], origin=result["origin"], durationSeconds=duration,
               performance=dict(cache=result["cache"]["status"], wallSeconds=round(wall, 1), cpuSeconds=round(cpu, 1),
                                realTimeFactor=round(wall/duration, 3), chunkSecondsRecorded=chunk_seconds,
                                recognitionRealTimeFactor=round(chunk_seconds/duration, 3) if chunk_seconds else None,
                                peakMemoryBytes=sample.memory, peakTemporaryBytes=sample.temporary, vram="not used: no supported GPU",
                                threads=int(os.getenv("CLIPR_THREADS", "2")), reuseSeconds=round(reuse, 3), reuse=again["cache"]["status"],
                                temporaryLeft=sorted(path.name for path in TEMP.iterdir())),
               chunks=result.get("chunks"), coverage=result["coverage"], dropped=result["dropped"], continuity=continuity(result),
               accuracy=evaluate(name, result),
               sample=[dict(start=s["start"], end=s["end"], text=s["text"]) for s in result["segments"][:6]])
    (RESULTS/f"{label}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    (RESULTS/f"{label}.transcript.json").write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    brief = dict(out, chunks=len(out["chunks"] or []), sample=None)
    print(json.dumps(brief, ensure_ascii=True)[:6000])


def interrupt(name, language):
    """Cancel a real run, resume it, kill it, resume it again. Run before `run` on the same fixture and store."""
    store_path, label, source = HOME/"stages.sqlite3", f"{name}-{language}", MEDIA/f"{name}.mov"
    command = [sys.executable, "-m", "engine", "transcript", "--confirm-rights", "--input", str(source), "--language", language,
               "--whisper-model", str(MODEL), "--store", str(store_path), "--run", label]
    out = {}

    def chunks_done(store):
        return store.db.execute("SELECT COUNT(*) FROM stages WHERE kind='transcript-chunk' AND state='completed' AND key IN "
                                "(SELECT key FROM run_stages WHERE run=?)", (label,)).fetchone()[0]

    def wait_for(store, count, process):
        while process.poll() is None:
            try:
                if chunks_done(store) >= count:
                    return True
            except Exception:
                pass
            time.sleep(0.5)
        return False

    with stages.Store(store_path) as store:
        process = subprocess.Popen(command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        wait_for(store, 2, process)
        time.sleep(20)                                           # well inside the third chunk's recognition
        asked = time.monotonic()
        subprocess.run([*command, "--cancel"], cwd=ROOT, capture_output=True, timeout=60)
        requested = time.monotonic()-asked
        process.wait(timeout=120)
        out["cancellation"] = dict(secondsFromRequestToExit=round(time.monotonic()-asked, 2), cancelCommandSeconds=round(requested, 2),
                                   exitCode=process.returncode, message=process.stdout.read().strip()[-200:], chunksKept=chunks_done(store),
                                   stages=store.status(label)["counts"], temporaryLeft=sorted(path.name for path in TEMP.iterdir()))
        process = subprocess.Popen(command, cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        wait_for(store, 4, process)
        time.sleep(20)
        tree = [child.pid for child in psutil.Process(process.pid).children(recursive=True)]+[process.pid]
        left = {path.name: workspace.folder_bytes(path) for path in TEMP.iterdir()}
        workspace.stop_tree(process)
        process.wait()
        out["killed"] = dict(chunksCompleteWhenKilled=chunks_done(store), stagesWhenKilled=store.status(label)["counts"], temporaryLeft=left,
                             processesLeft=[pid for pid in tree if psutil.pid_exists(pid)])
        clock = time.monotonic()
        out["killed"]["stagesRecovered"] = len(store.recover())
        out["killed"]["recoverSeconds"] = round(time.monotonic()-clock, 4)
    (RESULTS/f"{label}.interrupt.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "prepare-podcast", "run", "interrupt"))
    parser.add_argument("fixture", nargs="?")
    parser.add_argument("--language", default="auto")
    parser.add_argument("--label")
    parser.add_argument("--store", type=Path)
    args = parser.parse_args()
    if args.action == "prepare":
        prepare()
    elif args.action == "prepare-podcast":
        print(json.dumps(prepare_podcast(), ensure_ascii=False))
    elif args.action == "run":
        run(args.fixture, args.language, args.store, args.label)
    else:
        interrupt(args.fixture, args.language)
