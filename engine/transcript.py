"""Whole-source timed transcript: one contract for every route, built in resumable stages.

Routes, in order: a supplied subtitle file, the owner's YouTube captions through the official API, and local
speech recognition over an authorised local file. All times are absolute source seconds. Word timings appear
only when the recogniser measured them; they are never spread across a cue by arithmetic.

Opt-in. Analysis, planning and rendering do not read this yet, and the production duration limits are
unchanged. Contract and lifecycle: docs/LONG_FORM_ANALYSIS.md.
"""
import argparse
import hashlib
import json
import math
import os
import re
import time
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path
from uuid import uuid4

from . import long_form, runtime
from .captions import language_tag, parse
from .media import INPUT
from .stages import Store
from .workspace import Cancelled, ResourceLimit, check_disk, check_memory, limits, run, workspace

VERSION = "transcript-v1"
SILENCE = dict(noiseDb=-35, minimumSeconds=0.35)
EDGE = 0.3          # a segment this close to a chunk edge may have been cut by the edge
LOW_CONFIDENCE = 0.5


# ---- pure helpers -------------------------------------------------------------------------------------

def scripts(text):
    """Share of letters per writing system, e.g. {"MALAYALAM": 0.8, "LATIN": 0.2}."""
    counts = {}
    for character in text:
        if character.isalpha():
            name = unicodedata.name(character, "").split(" ")[0] or "UNKNOWN"
            counts[name] = counts.get(name, 0)+1
    total = sum(counts.values())
    return {name: round(count/total, 3) for name, count in sorted(counts.items(), key=lambda item: -item[1])} if total else {}


def squash(text):
    return "".join(character for character in text.casefold() if character.isalnum())


def same_text(a, b):
    a, b = squash(a), squash(b)
    if not a or not b:
        return False
    return a == b or a in b or b in a or SequenceMatcher(None, a, b).ratio() >= 0.8


def clean(rows, duration):
    """Order segments and remove what cannot be placed on the source. Returns (segments, counts of what was dropped)."""
    dropped = dict(invalidTime=0, outsideSource=0, empty=0, duplicate=0, trimmedOverlaps=0)
    kept = []
    for row in rows:
        start, end, text = row.get("start"), row.get("end"), " ".join(str(row.get("text") or "").split())
        if not all(isinstance(value, (int, float)) and math.isfinite(value) for value in (start, end)) or start < 0 or end <= start:
            dropped["invalidTime"] += 1
        elif start >= duration:
            dropped["outsideSource"] += 1
        elif not any(character.isalnum() for character in text):
            dropped["empty"] += 1
        else:
            kept.append(dict(row, start=round(float(start), 3), end=round(min(float(end), duration), 3), text=text))
    kept.sort(key=lambda item: (item["start"], item["end"]))
    result = []
    for item in kept:
        if result and item["start"] < result[-1]["end"]:
            previous = result[-1]
            if squash(previous["text"]) == squash(item["text"]):
                previous["end"] = max(previous["end"], item["end"])
                dropped["duplicate"] += 1
                continue
            if item["start"] <= previous["start"]:
                if item["end"] <= previous["end"]:
                    dropped["duplicate"] += 1
                    continue
                result.pop()
            else:
                previous["end"] = item["start"]
                if "words" in previous:   # measured words that now fall outside the segment go with the trimmed part
                    previous["words"] = [word for word in previous["words"] if word["start"] < previous["end"]]
            dropped["trimmedOverlaps"] += 1
        result.append(item)
    return result, dropped


def stitch(chunks):
    """Join the segments of overlapping chunks into one list, each stretch of speech kept once.

    `chunks` is [((start, end), segments)] in source time. Inside an overlap the join is placed at the end of a
    sentence the earlier chunk heard whole, nearest the middle of the overlap. A segment that touches a chunk
    edge may have been cut there and is not trusted on that side. Deterministic.
    """
    chunks = sorted(chunks, key=lambda item: item[0])
    joined, removed, joins = [], 0, []
    for index, (span, segments) in enumerate(chunks):
        segments = sorted(segments, key=lambda item: (item["start"], item["end"]))
        if index:
            low, high = span[0], chunks[index-1][0][1]
            cut = None
            if high > low:
                middle = (low+high)/2
                ends = [item["end"] for item in joined if low+EDGE <= item["end"] <= high-EDGE]
                cut = min(ends, key=lambda value: (abs(value-middle), value)) if ends else middle
                before = len(joined)+len(segments)
                joined = [item for item in joined if (item["start"]+item["end"])/2 < cut]
                segments = [item for item in segments if (item["start"]+item["end"])/2 >= cut]
                while (joined and segments and long_form.overlap_ratio((joined[-1]["start"], joined[-1]["end"]),
                                                                       (segments[0]["start"], segments[0]["end"])) > 0.5
                       and same_text(joined[-1]["text"], segments[0]["text"])):
                    segments.pop(0)
                removed += before-len(joined)-len(segments)
            joins.append(dict(overlap=[round(low, 3), round(high, 3)], cut=None if cut is None else round(cut, 3)))
        joined.extend(segments)
    return joined, dict(joins=joins, duplicatesRemoved=removed)


def summarise(segments, duration, unread=()):
    spoken = sum(item["end"]-item["start"] for item in segments)
    edges = [0.0, *(value for item in segments for value in (item["start"], item["end"])), float(duration)]
    gap = max((b-a for a, b in zip(edges[::2], edges[1::2])), default=float(duration))
    return dict(segments=len(segments), speechSeconds=round(spoken, 3), share=round(spoken/duration, 4) if duration else 0.0,
                firstSeconds=segments[0]["start"] if segments else None, lastSeconds=segments[-1]["end"] if segments else None,
                longestGapSeconds=round(gap, 3), unread=[list(span) for span in unread])


def describe_language(requested, segments, detected=None, by=None, chunks=()):
    """What is known about the language. Writing systems are measured from the text; the language is never guessed from them."""
    share = scripts(" ".join(item["text"] for item in segments))
    heard = sorted({item["language"] for item in chunks if item.get("language")})
    return dict(requested=requested, detected=detected, detectedBy=by, scripts=share,
                mixed=len([name for name, part in share.items() if part >= 0.1]) > 1 or len(heard) > 1,
                heard=heard)


def confidence(segments):
    scored = [(item["end"]-item["start"], item["confidence"]) for item in segments if item.get("confidence") is not None]
    if not scored:
        return None
    total = sum(length for length, _ in scored)
    return dict(mean=round(sum(length*value for length, value in scored)/total, 3),
                lowSeconds=round(sum(length for length, value in scored if value < LOW_CONFIDENCE), 3), threshold=LOW_CONFIDENCE)


def assemble(source, duration, requested, origin, segments, dropped, **extra):
    """The transcript contract."""
    for item in segments:
        share = scripts(item["text"])
        item["script"] = next(iter(share), None)
    words = any(item.get("words") for item in segments)
    return dict(version=VERSION, source=dict(source, durationSeconds=round(float(duration), 3)), origin=origin,
                language=describe_language(requested, segments, extra.pop("detected", None), extra.pop("detectedBy", None),
                                           extra.get("chunks", ())),
                timing=dict(unit="source-seconds", words="recognised" if words else "none"),
                confidence=confidence(segments), coverage=summarise(segments, duration, extra.pop("unread", ())),
                complete=not extra.pop("partial", False), dropped=dropped, segments=segments, **extra)


# ---- media --------------------------------------------------------------------------------------------

def file_sha(path):
    sha = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            sha.update(chunk)
    return sha.hexdigest()


def probe(source):
    """Duration of a local file and whether it has sound. Its own limit: the production analysis limit is not used here."""
    code, out, err = run(["ffprobe", "-v", "error", *INPUT, "-show_entries", "format=duration:stream=codec_type",
                          "-of", "json", str(source)], timeout=120)
    if code:
        raise ValueError("Could not read the media file")
    data = json.loads(out)
    duration = float(data.get("format", {}).get("duration") or 0)
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("Unsupported media duration")
    ceiling = limits()["maxSourceSeconds"]
    if ceiling and duration > ceiling:
        raise ResourceLimit(f"Source is {duration:.0f} s, over the local processing limit of {ceiling:.0f} s")
    return dict(durationSeconds=duration, hasAudio=any(item.get("codec_type") == "audio" for item in data.get("streams", [])))


def silences(source, cancelled=None):
    """Midpoints of quiet stretches in the whole file, from one audio-only pass. Used to place chunk edges between sentences."""
    code, _, err = run(["ffmpeg", "-v", "info", "-nostdin", "-hide_banner", *INPUT, "-i", str(source), "-vn", "-sn", "-dn",
                        "-af", f"silencedetect=noise={SILENCE['noiseDb']}dB:d={SILENCE['minimumSeconds']}", "-f", "null", "-"],
                       cancelled=cancelled)
    if code:
        raise ValueError("Audio could not be decoded")
    text = err.decode(errors="replace")
    starts = [float(value) for value in re.findall(r"silence_start: (-?[\d.]+)", text)]
    ends = [float(value) for value in re.findall(r"silence_end: (-?[\d.]+)", text)]
    return [round((a+b)/2, 3) for a, b in zip(starts, ends)]


def extract(source, span, path, cancelled=None):
    """One chunk of sound as 16 kHz mono. Bounded: only the chunk is ever on disk."""
    code, _, err = run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-ss", f"{span[0]:.3f}", *INPUT, "-i", str(source),
                        "-t", f"{span[1]-span[0]:.3f}", "-vn", "-sn", "-dn", "-ac", "1", "-ar", "16000", str(path)],
                       cancelled=cancelled)
    if code or not path.exists():
        raise ValueError("Audio could not be decoded: "+err.decode(errors="replace")[-300:])


def model_identity(model):
    """Names a local model by its folder name, weight size and configuration, not by where it sits on this machine."""
    weights, config = model/"model.bin", model/"config.json"
    if not weights.is_file():
        raise ValueError("Whisper needs a local model directory")
    digest = hashlib.sha256(config.read_bytes()).hexdigest()[:12] if config.is_file() else "none"
    from .providers import speech_options
    listening = ":voice-filter" if speech_options().get("vad_filter") else ""    # stored chunks heard another way are not reused
    return f"faster-whisper:{model.name}:{weights.stat().st_size}:{digest}:cpu-int8{listening}"


def whisper_recogniser(model):
    """The existing local recogniser (faster-whisper with a local model directory), asked for measured word times."""
    from .providers import load_whisper, speech_options
    loaded = []

    def recognise(audio, language, span, cancelled):
        if not loaded:
            loaded.append(load_whisper(model))
        segments, info = loaded[0].transcribe(str(audio), language=None if language == "auto" else language.split("-")[0],
                                              **speech_options())
        rows = []
        for item in segments:    # recognition happens as this is read, so cancellation is noticed between segments
            if cancelled():
                raise Cancelled()
            words = [dict(start=round(float(word.start), 3), end=round(float(word.end), 3), text=word.word.strip(),
                          probability=round(float(word.probability), 3)) for word in item.words or []]
            row = dict(start=float(item.start), end=float(item.end), text=item.text.strip(), confidence=round(math.exp(item.avg_logprob), 3))
            rows.append(dict(row, words=words) if words else row)
        return dict(language=info.language, probability=round(info.language_probability, 3), segments=rows)
    return recognise


# Speech backends. Each entry is (make, identify): `make(model)` returns a recogniser, a callable
# (audio path, language, chunk span, cancelled) -> {"language", "probability", "segments": [{"start", "end", "text",
# optional "confidence", optional "words": [{"start", "end", "text", "probability"}]}]} with times relative to the
# chunk, and `identify(model)` returns the text that names the model in cache keys and in the transcript's origin.
# Another recogniser is added here, or passed to `build(recogniser=..., model_id=...)`. Chunking, time mapping,
# joining, caching and recovery are the same for all of them.
def sherpa_recogniser(model):
    from .sherpa_backend import recogniser
    return recogniser(model)


def sherpa_identity(model):
    from .sherpa_backend import identity
    return identity(model)


# `sherpa-int8` is the opt-in experimental Malayalam backend (CAP-012): speech-gated, segment-level times, no word times.
BACKENDS = {"faster-whisper": (whisper_recogniser, model_identity), "sherpa-int8": (sherpa_recogniser, sherpa_identity)}


# ---- routes -------------------------------------------------------------------------------------------

def from_cues(cues):
    return [dict(start=item.start, end=item.end, text=item.text) for item in cues]


def subtitle_route(path, language, automatic):
    path = Path(path)
    if path.suffix.lower() not in {".srt", ".vtt"} or path.stat().st_size > 8_000_000:
        raise ValueError("Supply a UTF-8 SRT or WebVTT under 8 MB")
    data = path.read_bytes()
    rows = from_cues(parse(data.decode("utf-8-sig")))
    return rows, dict(kind="subtitle-file", automatic=bool(automatic), file=path.name, sha256=hashlib.sha256(data).hexdigest(),
                      declaredLanguage=language)


def youtube_route(video, language, cache):
    """Owner-authorised captions through the official API. Needs CLIPR_YOUTUBE_TOKEN; a third-party video has none."""
    from .captions import choose
    from .providers import Cache, YouTubeCaptionProvider
    if language == "auto":
        raise ValueError("YouTube captions need a named language")
    warnings = []
    store = Cache(Path(cache))
    try:
        tracks = list(YouTubeCaptionProvider(video, language, store, warnings).tracks(0, math.inf))
    finally:
        store.db.close()
    if not tracks:
        raise ValueError("; ".join(warnings) or "No YouTube caption track in this language")
    track = min(tracks, key=lambda item: (item.automatic, item.language.lower() != language.lower()))
    return from_cues(track.cues), dict(kind="youtube-captions", automatic=track.automatic, video=video, trackLanguage=track.language)


def recognise_route(source, sha, duration, language, model_id, recogniser, store, run_id, attempts, allow_partial, outer=None,
                    retry_failed=False):
    """Local recognition in overlapping chunks. Each chunk is a stage, so an interrupted transcript resumes at the first unfinished chunk."""
    rules = limits()
    def watch(key=None):
        # Called several times a second by the media process and the recogniser. Keeps the leases of the chunk
        # and of the enclosing transcript stage alive, and reports a cancellation request.
        seen = [0.0, False]

        def check():
            now = time.monotonic()
            if now-seen[0] >= 0.5:
                for held in (outer, key):
                    if held:
                        store.beat(held)
                seen[:] = now, store.cancelled(run_id)
            return seen[1]
        return check

    cancelled = watch()
    [quiet] = store.declare(run_id, [dict(source=sha, kind="silence", settings=SILENCE)])
    if retry_failed:
        store.reopen([quiet], "retry authorised for run "+run_id)
    with workspace("transcript") as work:
        state, marks = store.execute(run_id, quiet, lambda report: silences(source, cancelled), attempts)
        while state == "busy":
            time.sleep(0.2)
            state, marks = store.execute(run_id, quiet, lambda report: silences(source, cancelled), attempts)
        if marks is None:
            raise ValueError("Audio could not be read: "+(store.get(quiet)["detail"] or state))
        size, overlap = rules["chunkSeconds"], min(rules["overlapSeconds"], rules["chunkSeconds"]/2)
        spans = long_form.windows(duration, size, overlap, boundaries=marks, tolerance=min(20.0, size/10))
        settings = dict(version=VERSION, model=model_id, language=language)
        keys = store.declare(run_id, [dict(source=sha, kind="transcript-chunk", settings=settings, span=span, needs=[quiet])
                                      for span in spans])
        if retry_failed:       # an explicit decision of this run: chunks that used up their attempts are tried again
            store.reopen(keys, "retry authorised for run "+run_id)

        key_of = {}

        def chunk(span):
            def work_chunk(report):
                cancelled = watch(key_of[span])
                check_memory()
                check_disk(work, (span[1]-span[0])*32_000)
                audio = work/f"chunk-{uuid4().hex}.wav"
                try:
                    extract(source, span, audio, cancelled)
                    report(0.2, "recognising")
                    heard = recogniser(audio, language, span, cancelled)
                finally:
                    audio.unlink(missing_ok=True)
                rows, outside = [], 0
                for item in heard["segments"]:
                    a, b = long_form.to_source(span, item["start"], slack=0.5), long_form.to_source(span, item["end"], slack=0.5)
                    if a is None or b is None:
                        outside += 1
                        continue
                    row = dict(item, start=a, end=b)
                    if item.get("words"):
                        row["words"] = [dict(word, start=round(span[0]+word["start"], 3), end=round(span[0]+word["end"], 3))
                                        for word in item["words"]]
                    rows.append(row)
                return dict(span=list(span), language=heard.get("language"), probability=heard.get("probability"),
                            segments=rows, outsideChunk=outside)
            return work_chunk

        key_of.update(zip(spans, keys))
        if outer:
            store.depend(outer, [quiet, *keys])      # so a change to any chunk invalidates the transcript built from it
        results, states = {}, {}
        while True:
            waiting = False
            for key, span in zip(keys, spans):
                cancelled()
                if states.get(key) in ("completed", "reused", "failed", "abandoned"):
                    continue
                states[key], value = store.execute(run_id, key, chunk(span), attempts)
                if value is not None:
                    results[key] = value
                waiting = waiting or states[key] in ("busy", "blocked")
            if not waiting:
                break
            time.sleep(0.2)    # another process holds a chunk; take its result when it finishes, or the chunk if it dies
    unread = [list(span) for key, span in zip(keys, spans) if key not in results]
    if unread and not allow_partial:
        where = ", ".join(f"{start:.0f} to {end:.0f} s" for start, end in unread[:6])+(" and more" if len(unread) > 6 else "")
        raise ValueError(f"Recognition failed on {len(unread)} of {len(spans)} chunks ({where}): "
                         + "; ".join(store.get(key)["detail"] or "" for key in keys if key not in results)[:300]
                         + ". Finished chunks are kept. Retry tries the failed ones again; a partial transcript must be asked for")
    done = [results[key] for key in keys if key in results]
    rows, joins = stitch([(tuple(item["span"]), item["segments"]) for item in done])
    languages = [item["language"] for item in done if item.get("language")]
    detected = max(set(languages), key=lambda name: (languages.count(name), name)) if languages else None
    origin = dict(kind="local-recognition", automatic=True, model=model_id)
    extra = dict(chunks=[dict(span=item["span"], language=item.get("language"), probability=item.get("probability"),
                              segments=len(item["segments"]), outsideChunk=item["outsideChunk"]) for item in done],
                 stitching=joins, unread=unread, partial=bool(unread), detected=detected, detectedBy="recogniser" if detected else None,
                 stages=dict(reused=sum(states[key] == "reused" for key in keys), recognised=sum(states[key] == "completed" for key in keys),
                             failed=len(unread), chunkKeys=keys))
    return rows, origin, extra


# ---- entry --------------------------------------------------------------------------------------------

def build(source=None, *, language="auto", subtitles=None, automatic=False, video=None, model=None, recogniser=None,
          backend="faster-whisper", model_id=None, duration=None, store=None, run_id=None, attempts=3, allow_partial=False, refresh=False,
          retry_failed=False,
          caption_cache=None):
    """Return the whole-source transcript, reusing a compatible one. Raises ValueError naming every route that failed."""
    from .duration import check
    language = "auto" if language == "auto" else language_tag(language)
    source = Path(source).resolve() if source else None
    own = store is None
    store = store or Store()
    run_id = run_id or uuid4().hex
    started = time.monotonic()
    try:
        if source:
            meta = probe(source)
            duration = meta["durationSeconds"]
            identity = dict(sha256=file_sha(source), bytes=source.stat().st_size, videoId=video)
            revision = identity["sha256"]
        else:
            if not duration or not (subtitles or video):
                raise ValueError("Without a local file, give the source duration and a subtitle file or a YouTube video")
            meta = dict(durationSeconds=float(duration), hasAudio=False)
            identity = dict(sha256=None, bytes=None, videoId=video)
            revision = "video:"+str(video or file_sha(subtitles))
        # Standalone subtitle imports keep their existing local ceiling, regardless of the language.
        # Studio applies the narrower route and recognition language policy before this stage.
        check(duration,limits()["maxSourceSeconds"],"Transcript processing")
        if recogniser is None and model:
            if backend not in BACKENDS:
                raise ValueError(f"Unknown speech backend. Available: {', '.join(sorted(BACKENDS))}")
            make, identify = BACKENDS[backend]
            recogniser, model_id = make(Path(model)), model_id or identify(Path(model))
        routes = []
        if subtitles:
            routes.append(("subtitle-file", dict(sha256=file_sha(subtitles), automatic=bool(automatic))))
        if video and os.getenv("CLIPR_YOUTUBE_TOKEN"):
            routes.append(("youtube-captions", dict(video=video)))
        if recogniser and source and meta["hasAudio"]:
            rules = limits()
            routes.append(("local-recognition", dict(model=model_id, chunk=rules["chunkSeconds"], overlap=rules["overlapSeconds"])))
        reasons = []
        if not subtitles:
            reasons.append("no subtitle file supplied")
        if not (video and os.getenv("CLIPR_YOUTUBE_TOKEN")):
            reasons.append("no owner-authorised YouTube captions" if video else "no YouTube video named")
        if not (recogniser and source and meta["hasAudio"]):
            reasons.append("no local recogniser" if not recogniser else "no local file with sound")
        for route, detail in routes:
            settings = dict(version=VERSION, route=route, language=language, **detail)
            [key] = store.declare(run_id, [dict(source=revision, kind="transcript", settings=settings)])
            if refresh:
                store.invalidate(key, "refresh requested", cascade=False)

            def work(report, route=route, key=key):
                extra = {}
                if route == "subtitle-file":
                    rows, origin = subtitle_route(subtitles, language, automatic)
                    extra = dict(detected=None if language == "auto" else language, detectedBy=None if language == "auto" else "declared")
                elif route == "youtube-captions":
                    rows, origin = youtube_route(video, language, caption_cache or runtime.caption_cache())
                    extra = dict(detected=origin["trackLanguage"], detectedBy="declared")
                else:
                    rows, origin, extra = recognise_route(source, revision, duration, language, model_id, recogniser,
                                                          store, run_id, attempts, allow_partial, key, retry_failed)
                segments, dropped = clean(rows, duration)
                # A recording with no speech is a valid result of listening to it. A caption file with no usable
                # cue is not: it says nothing about the source, so the next route is tried.
                if not segments and (route != "local-recognition" or extra.get("partial")):
                    raise ValueError("The route produced no usable timed text")
                return assemble(identity, duration, language, origin, segments, dropped, **extra)

            try:
                state, value = store.execute(run_id, key, work, attempts=10**9)
                while state == "busy":
                    time.sleep(0.2)
                    state, value = store.execute(run_id, key, work, attempts=10**9)
            except Cancelled:
                store.finish(run_id, "cancelled")
                raise
            if value is not None:
                if not value["complete"]:      # a partial transcript is returned but never kept as the finished stage
                    store.invalidate(key, "partial: "+json.dumps(value["coverage"]["unread"]), cascade=False)
                store.finish(run_id, "completed" if value["complete"] else "partial")
                return dict(value, cache=dict(status="hit" if state == "reused" else "miss", key=key, run=run_id,
                                              elapsedSeconds=round(time.monotonic()-started, 3)))
            reasons.append(f"{route}: {store.get(key)['detail'] or state}")
        store.finish(run_id, "failed", "; ".join(reasons)[:500])
        raise ValueError("No transcript could be built: "+"; ".join(reasons))
    finally:
        if own:
            store.close()


def caption_track(document, language):
    """Reuse measured transcript timings for edits on the same immutable source."""
    from .captions import Track, cue
    return Track("whole-source-transcript",language,True,[
        cue(row["start"],row["end"],row["text"],[(w["start"],w["end"],w["text"]) for w in row.get("words",[])])
        for row in document["segments"]
    ])


def arguments(cmd):
    cmd.add_argument("--input", type=Path, help="Authorised local MP4 or MOV")
    cmd.add_argument("--confirm-rights", action="store_true", required=True)
    cmd.add_argument("--language", default="auto", help="A language tag, or auto for mixed or unknown speech")
    cmd.add_argument("--subtitles", type=Path, help="Authorised SRT or WebVTT with source times")
    cmd.add_argument("--automatic", action="store_true", help="The subtitle file was machine generated")
    cmd.add_argument("--youtube-id")
    cmd.add_argument("--duration", type=float, help="Source duration when no local file is given")
    cmd.add_argument("--whisper-model", type=Path, help="Local model directory for the speech backend")
    cmd.add_argument("--backend", default="faster-whisper", help="Speech backend: "+", ".join(sorted(BACKENDS)))
    cmd.add_argument("--run", help="Name of the run, so a later call can resume or cancel it")
    cmd.add_argument("--cancel", action="store_true", help="Ask the named run to stop")
    cmd.add_argument("--allow-partial", action="store_true")
    cmd.add_argument("--retry-failed", action="store_true", help="Try again the chunks that failed in earlier runs. Finished chunks are reused")
    cmd.add_argument("--refresh", action="store_true")
    cmd.add_argument("--store", type=Path)
    cmd.add_argument("--output", type=Path)


def execute(args):
    with Store(args.store) as store:
        if args.cancel:
            if not args.run:
                raise ValueError("Name the run to cancel")
            store.cancel(args.run)
            print(json.dumps(store.status(args.run)["counts"]))
            return 0
        try:
            result = build(args.input, language=args.language, subtitles=args.subtitles, automatic=args.automatic,
                           video=args.youtube_id, model=args.whisper_model, backend=args.backend, duration=args.duration, store=store,
                           run_id=args.run, allow_partial=args.allow_partial, refresh=args.refresh, retry_failed=args.retry_failed)
        except Cancelled:
            print("Transcript cancelled. Finished chunks are kept.")
            return 4
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(dict(origin=result["origin"], language=result["language"], timing=result["timing"],
                          coverage=result["coverage"], complete=result["complete"], cache=result["cache"]), ensure_ascii=False))
    return 0 if result["complete"] else 3
