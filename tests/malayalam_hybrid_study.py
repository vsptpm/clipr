"""Local research harness. Uses only the approved Sherpa and existing Whisper assets."""
import argparse
import base64
import json
import os
from pathlib import Path
import queue
import struct
import subprocess
import sys
from threading import Event, Thread, Timer
import time
import wave

RATE = 16000
PILOT = Path("storage/validation/sherpa-pilot")
OUT = Path("storage/validation/malayalam-hybrid")
SMALL = Path("storage/models/faster-whisper-small")


def worker():
    import sherpa_onnx

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from sherpa_malayalam_pilot import ARTIFACTS, digest, peak_mib

    model = PILOT/"model/model.int8.onnx"
    tokens = model.with_name("tokens.txt")
    if (digest(model) != ARTIFACTS[model.name]
            or digest(tokens) != "ee60967630213f31951817ac8b402b92ec18cce80718a24a49b388e56672dfb2"):
        raise ValueError("Sherpa artifact mismatch")
    recognizer = sherpa_onnx.OfflineRecognizer.from_nemo_ctc(model=str(model), tokens=str(tokens), num_threads=2,
                                                           provider="cpu", sample_rate=RATE, feature_dim=80, debug=False)
    print(json.dumps(dict(ready=True, peakMiB=peak_mib())), flush=True)
    for line in sys.stdin:
        raw = base64.b64decode(line.strip(), validate=True)
        if not 0 < len(raw) <= 2*RATE*100 or len(raw)%2:
            raise ValueError("PCM must contain at most 100 seconds of mono int16")
        t = time.perf_counter()
        stream = recognizer.create_stream()
        stream.accept_waveform(RATE, [sample/32768 for (sample,) in struct.iter_unpack("<h", raw)])
        print(json.dumps(dict(decoding=True)), flush=True)
        recognizer.decode_stream(stream)
        result = stream.result
        print(json.dumps(dict(text=result.text, tokens=list(result.tokens), timestamps=list(result.timestamps),
                              seconds=time.perf_counter()-t, peakMiB=peak_mib())), flush=True)


class Cancelled(Exception):
    pass


class Sherpa:
    def __enter__(self):
        self.messages = queue.Queue()
        runtime = os.getenv("CLIPR_SHERPA_PYTHON") or (str(PILOT/"python/python.exe") if os.name=="nt" else sys.executable)
        self.process = subprocess.Popen([runtime, str(Path(__file__).resolve()), "--worker"],
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="ascii")

        def read():
            for line in self.process.stdout:
                self.messages.put(line)
            self.messages.put(None)

        self.reader = Thread(target=read, daemon=True)
        self.reader.start()
        try:
            self.receive()
        except BaseException:
            self.__exit__()
            raise
        return self

    def receive(self, cancelled=None):
        deadline = time.monotonic()+90
        while time.monotonic() < deadline:
            if cancelled is not None and cancelled.is_set():
                raise Cancelled
            try:
                line = self.messages.get(timeout=0.05)
            except queue.Empty:
                continue
            if line is None:
                raise ValueError("Sherpa worker exited without a result")
            return json.loads(line)
        raise TimeoutError("Sherpa window exceeded 90 seconds")

    def decode(self, pcm, cancelled=None, on_decode=None):
        if cancelled is not None and cancelled.is_set():
            raise Cancelled
        self.process.stdin.write(base64.b64encode(pcm).decode("ascii")+"\n")
        self.process.stdin.flush()
        if not self.receive(cancelled).get("decoding"):
            raise ValueError("Missing Sherpa decode acknowledgement")
        if on_decode:
            on_decode()
        return self.receive(cancelled)

    def __exit__(self, *_):
        self.process.stdin.close()
        try:
            self.process.wait(timeout=0.1)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait(timeout=10)
        self.reader.join(timeout=1)
        self.process.stdout.close()


def run(long_only=False, boundary_only=False, join_diagnostic=False):
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_DATASETS_OFFLINE="1")
    import numpy as np
    from faster_whisper import WhisperModel
    from faster_whisper.vad import VadOptions, get_speech_timestamps
    from engine import transcript_eval as ev
    from malayalam_word_probe import route, stitch, token_words
    from sherpa_malayalam_pilot import digest, peak_mib

    OUT.mkdir(parents=True, exist_ok=True)
    vad_options = VadOptions(min_silence_duration_ms=180, min_speech_duration_ms=200,
                             speech_pad_ms=0, max_speech_duration_s=9)
    if not long_only:
        whisper = WhisperModel(str(SMALL), device="cpu", compute_type="int8", cpu_threads=2, local_files_only=True)

    def floats(pcm):
        return np.frombuffer(pcm, dtype="<i2").astype(np.float32)/32768

    if boundary_only:
        fixtures = json.loads((PILOT/"fixtures.json").read_text(encoding="utf-8"))
        fixture = next(row for row in fixtures if row["id"] == "mixed-0")
        a, b = fixture["reference"]
        with wave.open(fixture["path"], "rb") as wav:
            raw = floats(wav.readframes(wav.getnframes()))
        end, start = round(a["end"]*RATE), round(b["start"]*RATE)
        left, right = raw[end-4*RATE:end], raw[start:start+4*RATE]
        # Remove the engineered gap and compare one crossing decision with its shoulders.
        report = {}
        for name, audio in (("Malayalam shoulder", left), ("English shoulder", right), ("mixed window", np.r_[left, right])):
            language, p, scores = whisper.detect_language(audio)
            report[name] = dict(predicted=language, probability=p, route=route(language, p, scores))
        (OUT/"boundary.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        return

    def ctc(sherpa, pcm, offset=0):
        native = sherpa.decode(pcm)
        return token_words(native["tokens"], native["timestamps"], len(pcm)/(2*RATE), offset), native

    def recognize_whisper(audio, offset=0, language=None):
        segments, info = whisper.transcribe(audio, language=language, beam_size=1, temperature=0,
                                           condition_on_previous_text=False, word_timestamps=True)
        words, text = [], []
        for segment in segments:
            text.append(segment.text.strip())
            for word in segment.words or []:
                if 0 <= word.start < word.end <= len(audio)/RATE:
                    words.append(dict(text=word.word.strip(), anchor=offset+word.start, end=offset+word.end,
                                      timing="recognised-word"))
        return dict(text=" ".join(text), words=words, language=info.language, peakMiB=peak_mib())

    def utterance(sherpa, pcm):
        audio = floats(pcm)
        started = time.perf_counter()
        bounds = get_speech_timestamps(audio, vad_options)
        chunks, decisions, sherpa_peak = [], [], 0
        for i, row in enumerate(bounds):
            begin, end = row["start"], row["end"]
            left, right = max(0, begin-3200), min(len(audio), end+3200)
            core_left = max(left, (bounds[i-1]["end"]+begin)//2) if i else left
            core_right = min(right, (end+bounds[i+1]["start"])//2) if i+1 < len(bounds) else right
            language, p, scores = whisper.detect_language(audio[begin:end])
            policy = route(language, p, scores)
            if policy == "ml":
                words, native = ctc(sherpa, pcm[left*2:right*2], left/RATE)
                sherpa_peak = max(sherpa_peak, native["peakMiB"])
                disagreement = None
                actual = "ml"
            else:
                result = recognize_whisper(audio[left:right], left/RATE, "en" if policy == "en" else None)
                words, actual = result["words"], result["language"]
                disagreement = actual != language if policy == "uncertain" else None
            chunks.append((core_left/RATE, core_right/RATE, words))
            decisions.append(dict(start=begin/RATE, end=end/RATE, classified=language, probability=p,
                                  route=policy, decodedLanguage=actual, disagreement=disagreement))
        words, joins = stitch(chunks, ev.normalise)
        return dict(text=" ".join(row["text"] for row in words), words=words, decisions=decisions, joins=joins,
                    seconds=time.perf_counter()-started, parentPeakMiB=peak_mib(), sherpaPeakMiB=sherpa_peak)

    def long_probe():
        source = Path("storage/validation/transcription/media/wikitongues-ml.mov")
        pcm = subprocess.check_output(["ffmpeg", "-nostdin", "-v", "error", "-i", str(source), "-t", "180",
                                       "-ac", "1", "-ar", str(RATE), "-f", "s16le", "-"])
        with Sherpa() as sherpa:
            whole, native = ctc(sherpa, pcm[:90*RATE*2])
        whole_text = " ".join(w["text"] for w in whole)
        chunks = []
        with Sherpa() as sherpa:
            started = time.perf_counter()
            for begin in range(0, len(pcm)//2, 15*RATE):
                end = min(len(pcm)//2, begin+15*RATE)
                left, right = max(0, begin-RATE//2), min(len(pcm)//2, end+RATE//2)
                words, part = ctc(sherpa, pcm[left*2:right*2], left/RATE)
                chunks.append((begin/RATE, end/RATE, words))
            elapsed = time.perf_counter()-started
        words, joins = stitch(chunks, ev.normalise)
        timed_half = [w for w in words if w["anchor"] < 90]
        first_half = " ".join(w["text"] for w in timed_half)
        if join_diagnostic:
            timed = lambda sequence: [(word,w["anchor"]) for w in sequence for word in ev.tokens(w["text"])]
            ref, hyp = timed(whole), timed(timed_half)
            operations = ev.align([word for word,_ in ref],[word for word,_ in hyp])
            seams = [15,30,45,60,75]
            def near(seconds, left, right):
                anchors = [table[index][1] for table,index in ((ref,left),(hyp,right)) if index is not None]
                return any(abs(at-seam)<=seconds for at in anchors for seam in seams)
            return dict(seams=seams, comparison=ev.error_rate(operations,len(ref)),
                        bands=[dict(seconds=seconds, operations=sum(near(seconds,a,b) for _,a,b in operations),
                                    disagreements=sum(near(seconds,a,b) for kind,a,b in operations if kind!="match"))
                               for seconds in (.5,1,2)],
                        provenance="Sherpa token-derived word anchors in both hypotheses. No reference alignment.")
        return dict(wholeSeconds=native["seconds"], wholePeakMiB=native["peakMiB"], wholeWords=len(whole),
                    chunkSeconds=elapsed, chunkPeakMiB=part["peakMiB"], chunkCount=len(chunks),
                    audioSeconds=len(pcm)/(RATE*2), chunkWords=len(words), joins=joins, parentPeakMiB=peak_mib(),
                    monotonic=all(a["anchor"] <= b["anchor"] for a, b in zip(words, words[1:])),
                    inSource=all(0 <= w["anchor"] < len(pcm)/(RATE*2) for w in words),
                    wholeVersusChunk=ev.score(whole_text, first_half)["words"], sample=pcm[:90*RATE*2])

    if join_diagnostic:
        (OUT/"join-diagnostic.json").write_text(json.dumps(long_probe(),indent=2),encoding="utf-8")
        return
    if long_only:
        long = long_probe()
        sample = long.pop("sample")
        stop = Event()
        with Sherpa() as sherpa:
            clock = time.perf_counter()
            trigger = Timer(0.30, stop.set)
            try:
                sherpa.decode(sample, stop, on_decode=trigger.start)
            except Cancelled:
                long["cancelObserved"] = True
            finally:
                trigger.cancel()
        long["cancelAndReapSeconds"] = time.perf_counter()-clock
        long["workerReaped"] = sherpa.process.poll() is not None
        (OUT/"long.json").write_text(json.dumps(long, indent=2), encoding="utf-8")
        return

    fixtures = json.loads((PILOT/"fixtures.json").read_text(encoding="utf-8"))
    results = []
    with Sherpa() as sherpa:
        for fixture in fixtures:
            path = Path(fixture["path"])
            if digest(path) != fixture["sha256"]:
                raise ValueError("Fixture hash mismatch")
            with wave.open(str(path), "rb") as wav:
                assert (wav.getframerate(), wav.getnchannels(), wav.getsampwidth()) == (RATE, 1, 2)
                pcm = wav.readframes(wav.getnframes())
            start = time.perf_counter()
            baseline = recognize_whisper(floats(pcm))
            baseline["seconds"] = time.perf_counter()-start
            hybrid = utterance(sherpa, pcm)
            results.append(dict(id=fixture["id"], sha256=fixture["sha256"], whisper=baseline, hybrid=hybrid))
            print(fixture["id"], round(baseline["seconds"], 2), round(hybrid["seconds"], 2), flush=True)
    (OUT/"comparison-raw.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker", action="store_true")
    parser.add_argument("--long", action="store_true")
    parser.add_argument("--boundary-study", action="store_true")
    parser.add_argument("--join-diagnostic", action="store_true")
    args = parser.parse_args()
    if args.worker:
        worker()
    else:
        # Direct launch also works with the embedded worker's restricted module path.
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        run(args.long, args.boundary_study, args.join_diagnostic)
