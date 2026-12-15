"""Publishing package: one exported clip with its thumbnail, captions and upload text, under one file name.

Pure functions: no database, no web framework, no provider. The caller supplies the finished MP4, an optional
thumbnail JPEG, the caption text and the metadata document; `build` writes them side by side as `<stem>.mp4`,
`<stem>.jpg`, `<stem>.srt`, `<stem>.json` and `<stem>.txt`, in a ZIP or in a new folder. The MP4 is copied byte for
byte and never re-encoded. An existing package is never overwritten: a second export of the same title becomes
`<stem>-v2`, then `<stem>-v3`.
"""
import copy
import json
import os
import re
import shutil
import unicodedata
import zipfile
from pathlib import Path
from urllib.parse import quote
from uuid import uuid4

ILLEGAL = frozenset('<>:"/\\|?*')
JOINERS = "‌‍"          # ZWNJ and ZWJ: Malayalam spelling needs them (chillus in older text, ര്‍, ന്‍)
SUPERSCRIPTS = "¹²³"   # Windows also reserves COM¹ COM² COM³ and LPT¹ LPT² LPT³
RESERVED = frozenset(["CON", "PRN", "AUX", "NUL", *(f"{port}{n}" for port in ("COM", "LPT") for n in (*"123456789", *SUPERSCRIPTS))])
MAX_BYTES = 200                   # of UTF-8, so the name with "-v12.json" still fits a 255-byte file name
EXTENSIONS = (".zip", ".mp4", ".jpg", ".srt", ".json", ".txt")
ATTRIBUTION_NOTICE = "Attribution credits the source. It is not permission to use the material."
SEARCH_NOTICE = "Suggestions only. These are not verified search volume."


def _virama(char):
    return unicodedata.combining(char) == 9


def _boundary(text, index):
    """Whether cutting `text` before `index` keeps every letter with its marks and every conjunct whole."""
    before, after = text[index-1], text[index]
    if after in JOINERS or unicodedata.category(after)[0] == "M" or before in JOINERS:
        return False
    return not (_virama(before) and unicodedata.category(after)[0] == "L")


def _cut(text, limit, max_bytes):
    """`text` within `limit` characters and `max_bytes` of UTF-8, ended on a whole cluster and, where one is near, a whole
    word. Empty when not even the first cluster fits."""
    end = min(len(text), max(1, limit))
    while end and len(text[:end].encode("utf-8")) > max_bytes:
        end -= 1
    if end >= len(text):
        return text
    while end and not _boundary(text, end):
        end -= 1
    if not end:
        return ""
    if text[end] != " ":                       # mid-word: go back to the last word break unless that loses too much
        space = text.rfind(" ", 0, end)
        if space >= end*0.6:
            end = space
    kept = text[:end].rstrip(" ."+JOINERS)
    if kept and _virama(kept[-1]) and " " in kept:   # a shortened name never ends on a virama, even a word-final one
        kept = kept[:kept.rfind(" ")].rstrip(" ."+JOINERS)
    return kept


def _reserved(stem):
    return stem.split(".", 1)[0].strip().upper() in RESERVED


def _tidy(text, limit):
    out = []
    for char in unicodedata.normalize("NFC", text):
        category = unicodedata.category(char)
        if char in ILLEGAL or category[0] == "Z" or char in "\t\n\r\f\v":
            out.append(" ")
        elif char in JOINERS:
            if out and out[-1] != " ":         # a joiner with nothing to join is dropped
                out.append(char)
        elif category[0] != "C":               # control, bidirectional and other format characters, private use, unassigned
            out.append(char)
    stem = re.sub(r"\.{2,}", ".", re.sub(r" +", " ", "".join(out))).strip(" ."+JOINERS)
    stem = _cut(stem, limit, MAX_BYTES).strip(" ."+JOINERS) if stem else stem
    if stem and _reserved(stem):
        base, dot, rest = stem.partition(".")
        stem = base.strip()+"_"+dot+rest
    return stem


def safe_stem(text, fallback="clip", limit=120):
    """A file name stem that is valid on Windows, macOS and Linux, from any title. Letters, digits and marks of every
    script are kept; only what a file system refuses is removed."""
    stem = _tidy(text, limit) if isinstance(text, str) else ""
    return stem or (_tidy(fallback, limit) if isinstance(fallback, str) else "") or "clip"


def _key(name):
    return unicodedata.normalize("NFC", str(name)).casefold()


def unique_stem(stem, taken):
    """`stem`, or `stem-v2`, `stem-v3`, ... : the first that none of `taken` uses. `taken` holds stems or file names;
    case and Unicode normalisation are ignored, as a Windows or macOS folder ignores them."""
    used = set()
    for name in taken:
        key = _key(name)
        used.add(key)
        for extension in EXTENSIONS:
            if key.endswith(extension):
                used.add(key[:-len(extension)])
    candidate, version = stem, 1
    while _key(candidate) in used:
        version += 1
        candidate = f"{stem}-v{version}"
    return candidate


def unique_path(folder, stem, suffix=""):
    """The first of `stem`, `stem-v2`, ... for which `folder/(stem+suffix)` does not exist. No file is created."""
    folder, version = Path(folder), 1
    while True:
        path = folder/((stem if version == 1 else f"{stem}-v{version}")+suffix)
        if not (path.exists() or path.is_symlink()):
            return path
        version += 1


def content_disposition(filename):
    """The Content-Disposition value for a download named `filename` (RFC 6266): a plain ASCII name for old clients
    and the real name percent-encoded as UTF-8 (RFC 5987). Nothing in the name can start a new header."""
    name = "".join(" " if char in "/\\" else char for char in unicodedata.normalize("NFC", str(filename))
                   if unicodedata.category(char)[0] != "C" or char in JOINERS).strip(" .") or "download"
    stem, dot, extension = name.rpartition(".")
    if not dot or not re.fullmatch(r"[A-Za-z0-9]{1,8}", extension):
        stem, extension = name, ""
    plain = unicodedata.normalize("NFKD", stem).encode("ascii", "ignore").decode("ascii")
    plain = re.sub(r" +", " ", re.sub(r"[^A-Za-z0-9 ._()\[\]+,=@~-]", "", plain)).strip(" .") or "download"
    plain += "."+extension if extension else ""
    return f"attachment; filename=\"{plain}\"; filename*=UTF-8''{quote(name, safe='')}"


def _stamp(seconds):
    milliseconds = max(0, round(seconds*1000))
    return "%02d:%02d:%02d,%03d" % (milliseconds//3600000, milliseconds//60000 % 60, milliseconds//1000 % 60, milliseconds % 1000)


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and value == value and abs(value) != float("inf")


def _cues(captions, low, high, overlays):
    """Cues with usable times and text, clipped to `low`..`high` when both are known."""
    for cue in captions if isinstance(captions, list) else []:
        if not isinstance(cue, dict) or not _number(cue.get("start")) or not _number(cue.get("end")):
            continue
        text = cue.get("text")
        if not isinstance(text, str) or not text.strip() or (cue.get("textMode") == "overlay" and not overlays):
            continue
        start, end = cue["start"], cue["end"]
        if low is not None and high is not None:
            start, end = max(low, start), min(high, end)
        if end > start:
            yield start, end, text


def _story_cuts(timeline):
    """Per segment: (segment, source start, output start, effective speed). From the render's own mapping when the
    plan carries it; otherwise from the same frame rounding the renderer uses (engine.story.TimelineMap)."""
    segments = [segment for segment in timeline.get("segments") or [] if isinstance(segment, dict)]
    described = (timeline.get("mapping") or {}).get("segments") if isinstance(timeline.get("mapping"), dict) else None
    described = [cut for cut in described or [] if isinstance(cut, dict)]
    by_id = {cut["id"]: cut for cut in described if "id" in cut}
    fps = (timeline.get("output") or {}).get("fps", 30) if isinstance(timeline.get("output"), dict) else 30
    fps = fps if _number(fps) and fps > 0 else 30
    frame = 0
    for index, segment in enumerate(segments):
        start, end = segment.get("startSeconds"), segment.get("endSeconds")
        if not _number(start) or not _number(end) or end <= start:
            continue
        speed = segment.get("playbackSpeed", 1)
        speed = speed if _number(speed) and speed > 0 else 1
        frames = max(1, int((end-start)*fps/speed+0.5))
        cut = by_id.get(segment.get("id")) or (described[index] if len(described) == len(segments) and not by_id else None)
        if cut and _number(cut.get("outputStartSeconds")):
            source = cut["sourceStartSeconds"] if _number(cut.get("sourceStartSeconds")) else start
            rate = cut.get("effectiveSpeed")
            if not _number(rate) or rate <= 0:
                span = cut.get("outputEndSeconds")
                rate = (end-start)/(span-cut["outputStartSeconds"]) if _number(span) and span > cut["outputStartSeconds"] else speed
            yield segment, source, cut["outputStartSeconds"], rate
        else:
            yield segment, start, frame/fps, (end-start)/(frames/fps)
        frame += frames


def srt(timeline, overlays=True):
    """SubRip captions in the exported clip's own time, or None when the plan has no cue to write.

    A highlight (`startSeconds`, `endSeconds`, `captions`) holds cue times relative to the clip start, which is output
    time already. A story (`segments`, optional `mapping`) holds cue times in source seconds: each is mapped through
    its segment, `output = outputStart + (source - sourceStart) / effectiveSpeed`. `overlays=False` leaves out
    on-screen title cues (`textMode` "overlay"), which are not speech.
    """
    if not isinstance(timeline, dict):
        return None
    rows = []
    if isinstance(timeline.get("segments"), list):
        for segment, source, output, speed in _story_cuts(timeline):
            if segment.get("captionsEnabled", True) is False:
                continue
            for start, end, text in _cues(segment.get("captions"), segment["startSeconds"], segment["endSeconds"], overlays):
                rows.append((output+(start-source)/speed, output+(end-source)/speed, text))
    else:
        start, end = timeline.get("startSeconds"), timeline.get("endSeconds")
        span = end-start if _number(start) and _number(end) and end > start else None
        rows = list(_cues(timeline.get("captions"), 0 if span else None, span, overlays))
    blocks = []
    for start, end, text in rows:
        lines = [line.strip() for line in text.replace("\r", "\n").split("\n") if line.strip()]   # a blank line would end the cue
        first = max(0, round(start*1000))
        last = max(first+1, round(end*1000))
        blocks.append(f"{len(blocks)+1}\n{_stamp(first/1000)} --> {_stamp(last/1000)}\n"+"\n".join(lines)+"\n")
    return "\n".join(blocks) if blocks else None


def _text(value):
    return value.strip() if isinstance(value, str) else ""


def _items(value):
    return [item.strip() for item in value if isinstance(item, str) and item.strip()] if isinstance(value, list) else []


def publishing_text(document):
    """The package's text file: every field under a plain heading, ready to copy into YouTube. Empty sections are left out."""
    document = document if isinstance(document, dict) else {}
    part = lambda key: document.get(key) if isinstance(document.get(key), dict) else {}
    fields, clip, source, brand, files = part("fields"), part("clip"), part("source"), part("brand"), part("files")
    titles = _items(fields.get("titles"))
    chosen = fields.get("selectedTitle")
    chosen = chosen if type(chosen) is int and 0 <= chosen < len(titles) else 0
    title = titles[chosen] if titles else _text(clip.get("title"))
    sections = []

    def section(heading, *lines):
        lines = [line for line in lines if line]
        if lines:
            sections.append(heading.upper()+"\n"+"\n".join(lines))

    section("Title", title)
    section("Alternative titles", *(f"- {other}" for index, other in enumerate(titles) if index != chosen))
    section("Description", _text(fields.get("description")))
    section("Hashtags", " ".join(tag if tag.startswith("#") else "#"+tag for tag in _items(fields.get("hashtags"))))
    section("Tags", ", ".join(_items(fields.get("tags"))))
    phrases = _items(fields.get("keywords"))
    section("Suggested search phrases", *([SEARCH_NOTICE, *(f"- {phrase}" for phrase in phrases)] if phrases else []))
    section("Pinned comment", _text(fields.get("pinnedComment")))
    headlines = _items(fields.get("thumbnailHeadlines"))
    section("Thumbnail headline" if len(headlines) < 2 else "Thumbnail headlines", *(headlines if len(headlines) < 2 else [f"- {line}" for line in headlines]))
    credit = [_text(fields.get("attribution")),
              *(f"{label}: {_text(source.get(key))}" for label, key in (("Source", "title"), ("Channel", "channel"), ("Link", "url")) if _text(source.get(key)))]
    credit = [line for line in credit if line]
    section("Source attribution", *([*credit, ATTRIBUTION_NOTICE] if credit else []))
    details = [f"{label}: {value}" for label, value in (("Platform", _text(document.get("platform"))), ("Language", _text(document.get("language"))),
                                                        ("Channel", _text(brand.get("channelName")))) if value]
    duration = clip.get("durationSeconds")
    if _number(duration) and duration > 0:
        details.append("Length: %d:%02d" % divmod(round(duration), 60))
    section("Details", *details)
    section("Files", *(f"- {label}: {_text(files.get(key))}" for label, key in (("Video", "video"), ("Thumbnail", "thumbnail"), ("Captions", "captions"),
                                                                              ("Metadata", "metadata"), ("Text", "text")) if _text(files.get(key))))
    warnings = document.get("warnings") if isinstance(document.get("warnings"), list) else []
    notes = [_text(item.get("message")) if isinstance(item, dict) else _text(item) for item in warnings]
    section("Warnings", *(f"- {note}" for note in notes if note))
    return "\n\n".join(sections)+"\n" if sections else ""


def _publish(temporary, folder, stem, suffix):
    """Give a finished temporary file or folder the first free package name. A name taken meanwhile is never replaced."""
    for _ in range(1000):
        target = unique_path(folder, stem, suffix)
        try:
            if temporary.is_dir():
                if os.name != "nt" and target.exists():
                    continue
                os.rename(temporary, target)       # on Windows this refuses an existing name
            else:
                try:
                    os.link(temporary, target)     # refuses an existing name on every system
                    temporary.unlink()
                except FileExistsError:
                    raise
                except OSError:                    # a file system without hard links
                    if target.exists():
                        continue
                    temporary.replace(target)
            return target
        except FileExistsError:
            continue
    raise ValueError("Could not find a free name for the package")


def build(destination, stem, *, video, thumbnail=None, captions=None, document, archive=True):
    """Write the package into the folder `destination` and return what was written.

    `archive=True` writes `<stem>.zip` holding one folder `<stem>/`; `archive=False` writes the folder `<stem>` itself.
    Every file inside carries the final stem, including its `-v2` when the name was taken.
    """
    video = Path(video)
    if not video.is_file():
        raise ValueError("The exported video is missing. Export the clip again before packaging it.")
    thumbnail = Path(thumbnail) if thumbnail else None
    if thumbnail and not thumbnail.is_file():
        raise ValueError("The thumbnail image is missing. Make the thumbnail again before packaging.")
    if not isinstance(document, dict):
        raise ValueError("The publishing details are missing.")
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    stem = safe_stem(stem)
    captions = captions if isinstance(captions, str) and captions.strip() else None

    def contents(final):
        names = dict(video=final+".mp4", thumbnail=final+".jpg" if thumbnail else None, captions=final+".srt" if captions else None,
                     metadata=final+".json", text=final+".txt")
        filled = dict(copy.deepcopy(document), files=names)
        texts = {names["metadata"]: json.dumps(filled, ensure_ascii=False, indent=2)+"\n", names["text"]: publishing_text(filled)}
        if captions:
            texts[names["captions"]] = captions
        return names, {name: text.encode("utf-8") for name, text in texts.items()}

    suffix = ".zip" if archive else ""
    temporary = destination/f".{uuid4().hex}.part"
    try:
        for _ in range(1000):
            final = unique_path(destination, stem, suffix).name
            final = final[:-len(suffix)] if suffix else final
            names, texts = contents(final)
            media = [(names["video"], video), *([(names["thumbnail"], thumbnail)] if thumbnail else [])]
            if archive:
                with zipfile.ZipFile(temporary, "w", zipfile.ZIP_STORED) as bundle:
                    for name, path in media:
                        bundle.write(path, f"{final}/{name}", compress_type=zipfile.ZIP_STORED)
                    for name, data in texts.items():
                        bundle.writestr(f"{final}/{name}", data, compress_type=zipfile.ZIP_DEFLATED)
            else:
                temporary.mkdir()
                for name, path in media:
                    shutil.copyfile(path, temporary/name)
                for name, data in texts.items():
                    (temporary/name).write_bytes(data)
            target = _publish(temporary, destination, stem, suffix)
            if target.name == final+suffix:
                break
            # Another export took the name while this one was being written: the files inside carry the wrong stem.
            shutil.rmtree(target) if target.is_dir() else target.unlink()
        else:
            raise ValueError("Could not find a free name for the package")
    finally:
        if temporary.is_dir():
            shutil.rmtree(temporary, ignore_errors=True)
        else:
            temporary.unlink(missing_ok=True)
    written = [name for name in (names["video"], names["thumbnail"], names["captions"], names["metadata"], names["text"]) if name]
    size = target.stat().st_size if archive else sum((target/name).stat().st_size for name in written)
    return dict(path=str(target), stem=final, files=written, bytes=size, archive=bool(archive))
