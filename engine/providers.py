"""Local file, OAuth YouTube, selected-clip ASR and audio alignment providers."""
import hashlib
import json
import os
import re
import sqlite3
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .captions import Track, cue, language_tag, parse
from .media import INPUT, run


class Cache:
    def __init__(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.execute("CREATE TABLE IF NOT EXISTS cache (key TEXT PRIMARY KEY, value TEXT)")

    def get(self, key, loader):
        key = hashlib.sha256(json.dumps(key, sort_keys=True).encode()).hexdigest()
        row = self.db.execute("SELECT value FROM cache WHERE key=?", (key,)).fetchone()
        if row:
            return json.loads(row[0])
        value = loader()
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO cache VALUES (?,?)", (key, json.dumps(value)))
        return value


class SubtitleFileProvider:
    def __init__(self, path, language, automatic, cache):
        self.path, self.language, self.automatic, self.cache = path, language_tag(language), automatic, cache

    def tracks(self, start, end):
        if self.path.suffix.lower() not in {".srt", ".vtt"} or self.path.stat().st_size > 8_000_000:
            raise ValueError("Supply a UTF-8 SRT or WebVTT under 8 MB")
        data = self.path.read_bytes()
        rows = self.cache.get(["file-v1", hashlib.sha256(data).hexdigest()],
                              lambda: [[c.start, c.end, c.text] for c in parse(data.decode("utf-8-sig"))])
        from .captions import Cue
        yield Track("subtitle-file", self.language, self.automatic, [Cue(a,b,t,a,b) for a,b,t in rows])


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class YouTubeCaptionProvider:
    def __init__(self, video, language, cache, warnings):
        if not re.fullmatch(r"[A-Za-z0-9_-]{11}", video):
            raise ValueError("Expected an 11-character YouTube video ID")
        self.video, self.language, self.cache, self.warnings = video, language, cache, warnings

    def fetch(self, path, query, token):
        url = "https://www.googleapis.com/youtube/v3/captions" + path + "?" + urlencode(query)
        request = Request(url, headers={"Authorization": "Bearer " + token})
        try:
            with build_opener(NoRedirect()).open(request, timeout=20) as response:
                data = response.read(8_000_001)
        except HTTPError as exc:
            exc.close()
            raise
        if len(data) > 8_000_000:
            raise ValueError("Caption response exceeds size limit")
        return data.decode("utf-8-sig")

    def tracks(self, start, end):
        token = os.getenv("CLIPR_YOUTUBE_TOKEN")
        if not token:
            self.warnings.append("YouTube OAuth access token unavailable")
            return
        try:
            items = json.loads(self.fetch("", {"part":"snippet","videoId":self.video}, token))["items"]
        except (URLError, OSError, ValueError, KeyError):
            self.warnings.append("YouTube track list unavailable or permission denied")
            return
        for item in items:
            sn = item["snippet"]
            if (sn.get("status") != "serving" or sn.get("isDraft") or sn.get("trackKind") == "forced"
                    or sn["language"].lower().split("-")[0] != self.language.split("-")[0]):
                continue
            try:
                key = ["youtube-v1", hashlib.sha256(token.encode()).hexdigest(), item["id"], sn.get("lastUpdated")]
                data = self.cache.get(key, lambda: self.fetch("/"+quote(item["id"],safe=""), {"tfmt":"vtt"}, token))
                yield Track("youtube", sn["language"], sn.get("trackKind") == "ASR", parse(data))
            except (ValueError, URLError, OSError):
                self.warnings.append("YouTube caption download unavailable or invalid")


def speech_options():
    """How the local recogniser is asked to listen. Words come with measured times. A voice filter skips stretches
    of five seconds or more with no voice, where the model invents words, and keeps a second on each side of speech
    (CAP-013). A stricter filter lost real words in a meeting. CLIPR_SPEECH_FILTER=0 turns the filter off."""
    options = dict(word_timestamps=True)
    if os.environ.get("CLIPR_SPEECH_FILTER", "1") != "0":
        options.update(vad_filter=True, vad_parameters=dict(min_silence_duration_ms=5000, speech_pad_ms=1000))
    return options


def load_whisper(model):
    """The local faster-whisper model. Nothing is downloaded: the directory must already exist."""
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise ValueError("Local ASR requires faster-whisper and a local CTranslate2 model directory") from exc
    if not Path(model).is_dir():
        raise ValueError("Whisper needs a local model directory")
    return WhisperModel(str(Path(model).resolve()), device="cpu", compute_type="int8",
                        local_files_only=True, cpu_threads=int(os.getenv("CLIPR_THREADS","2")))


def extract_audio(source, start, end, path):
    run(["ffmpeg","-v","error","-nostdin","-y","-ss",str(start),*INPUT,"-i",str(source),
         "-t",str(end-start),"-vn","-ac","1","-ar","16000",str(path)])


class WhisperCaptionProvider:
    def __init__(self, source, model, language, work, cache, stats):
        self.source, self.model, self.language = source, model, language
        self.work, self.cache, self.stats = work, cache, stats
        self.loaded = None

    def tracks(self, start, end):
        def transcribe():
            clock = time.monotonic()
            if self.loaded is None:
                self.loaded = load_whisper(self.model)
            audio = self.work / "selected.wav"
            extract_audio(self.source, start, end, audio)
            segments, info = self.loaded.transcribe(str(audio), **speech_options())
            rows = []
            for s in segments:
                measured = s.words if isinstance(getattr(s, "words", None), list) else []
                # float(): with the voice filter the recogniser returns NumPy numbers, which are not plain seconds
                rows.append([float(start+s.start), float(min(end,start+s.end)), s.text,
                             [[float(start+w.start), float(min(end,start+w.end)), w.word.strip()] for w in measured if w.word.strip()]])
            self.stats["localTranscribedSeconds"] += end-start
            self.stats["transcriptionWallSeconds"] += time.monotonic()-clock
            return [info.language, rows]

        if not self.model.is_dir():
            raise ValueError("Whisper needs a local model directory")
        key = ["asr-v4", json.dumps(speech_options(), sort_keys=True), file_id(self.source), file_id(self.model), start, end]
        lang, rows = self.cache.get(key, transcribe)
        if rows and lang == self.language.split("-")[0]:
            yield Track("whisper", lang, True, [cue(*row) for row in rows])


class SherpaCaptionProvider:
    """Experimental Malayalam captions from the opt-in Sherpa INT8 backend (CAP-012). Speech-gated; each cue spans one
    detected speech region, carries no word times, and is labelled with the `sherpa-int8` provider."""
    def __init__(self, source, model, work, cache, stats, session=None):
        self.source, self.model, self.work, self.cache, self.stats = source, Path(model), work, cache, stats
        self.session = session

    def tracks(self, start, end):
        from .sherpa_backend import Session, identity, read_pcm, recognise_pcm

        def transcribe():
            clock = time.monotonic()
            audio = self.work / "selected-sherpa.wav"
            extract_audio(self.source, start, end, audio)
            raw = read_pcm(audio)
            if self.session is not None:
                rows = recognise_pcm(self.session, raw)
            else:
                with Session(self.model) as session:
                    rows = recognise_pcm(session, raw)
            self.stats["localTranscribedSeconds"] += end-start
            self.stats["transcriptionWallSeconds"] += time.monotonic()-clock
            return [[float(start+row["start"]), float(min(end, start+row["end"])), row["text"]] for row in rows]

        key = ["sherpa-v1", identity(self.model), file_id(self.source), start, end]
        rows = self.cache.get(key, transcribe)
        if rows:
            yield Track("sherpa-int8", "ml", True, [cue(*row) for row in rows])


def file_id(path):
    stat = path.stat()
    return [str(path.resolve()), stat.st_size, stat.st_mtime_ns]


class WordAlignmentProvider:
    """Force-align known text against cue audio with a local stable-ts checkpoint."""
    def __init__(self, source, model, work, cache):
        self.source, self.model, self.work, self.cache = source, model, work, cache
        self.loaded = None

    def align(self, caption, offset, language):
        a, b = offset+caption["start"], offset+caption["end"]
        def infer():
            if self.loaded is None:
                try:
                    import stable_whisper
                except ImportError as exc:
                    raise ValueError("Word alignment requires stable-ts and a local Whisper .pt checkpoint") from exc
                self.loaded = stable_whisper.load_model(str(self.model.resolve()), device="cpu")
            path = self.work / "align.wav"
            extract_audio(self.source, a, b, path)
            result = self.loaded.align(str(path), caption["text"], language=language.split("-")[0])
            if result is None:
                return []
            return [[w.start,w.end,w.word.strip()] for s in result.segments for w in s.words or []]
        if not self.model.is_file():
            raise ValueError("Alignment needs a local .pt checkpoint")
        rows = self.cache.get(["align-v1", file_id(self.source), file_id(self.model), a,b,language,caption["text"]], infer)
        words = []
        previous = 0
        for start,end,text in rows:
            if not text or not previous <= start < end <= b-a+0.001:
                return []
            words.append(dict(text=text,start=caption["start"]+start,end=min(caption["end"],caption["start"]+end),
                              timing="audio-aligned"))
            previous = end
        if "".join(w["text"] for w in words).casefold() != "".join(caption["text"].split()).casefold():
            return []
        return words
