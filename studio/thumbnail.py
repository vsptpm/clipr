"""Thumbnails for a finished clip: frames worth using, and a 1080 x 1920 JPEG with a headline and a logo.

Everything reads the FINAL rendered MP4, which is only ever read. The headline is drawn by libass through FFmpeg's
`ass` filter with complex shaping, the same path the caption burn uses (engine/media.py), because Malayalam conjuncts
need HarfBuzz. Nothing here draws text any other way.

Frame scoring uses OpenCV when it can be imported: sharpness is the variance of the Laplacian of a 270 px wide grey
frame. Without OpenCV the documented fallback is pure Python on the same grey frames: sharpness is the mean absolute
difference between horizontal neighbours on every fourth row. Both fall when a picture is blurred, so the ordering of
frames within one clip agrees, but the two `sharpness` figures are on different scales and must not be compared.
"""
import math
import os
import re
import shutil
import tempfile
import unicodedata
from pathlib import Path
from uuid import uuid4

from engine import caption_metrics
from engine.malayalam_text import display as malayalam_display, is_malayalam
from engine.media import INPUT, probe, run

WIDTH, HEIGHT = 1080, 1920
SAMPLES = 48                      # frames scored per clip, evenly spaced
SMALL = 270                       # width they are decoded at
EDGE, NEAR_CUT = 0.3, 0.35        # seconds left out at each end of the clip and around each `avoid` time
COMPARE = 0.5                     # seconds between the frames compared to tell a transition from a steady shot
BLACK, WHITE = 24.0, 232.0        # mean luma (0-255) below and above which a frame is rejected
# Headline faces. `files` are looked for in the font folders (engine.caption_metrics.font_folders); a font is only
# reported available when one of them is there. Nirmala UI ships with Windows and covers Malayalam.
LATIN_FONT, MALAYALAM_ORDER = "arial", ("noto", "nirmala", "sangam")
FONTS = {
    "arial": dict(label="Arial Bold", family="Arial", malayalam=False, files=("arialbd.ttf", "Arial Bold.ttf")),
    **{key: dict(label=font["label"], family=font["family"], malayalam=True, files=tuple(font["files"]))
       for key, font in caption_metrics.FONTS.items()},
    "nirmala": dict(label="Nirmala UI Bold", family="Nirmala UI", malayalam=True, files=("Nirmala.ttc", "NirmalaB.ttf", "Nirmala.ttf")),
}
# Width estimates come from the caption metrics table (measured for Noto Sans Malayalam, Malayalam Sangam MN and
# Arial Bold): the table to read and how much to add to its Malayalam figures. Nirmala UI is not in the table:
# measured through libass on fifteen phrases it draws from 7% narrower to 17% wider than the Noto figures, so it is
# estimated from them with 20% added. libass still wraps at the margins if an estimate is short.
METRICS = {"noto": ("noto", 1.05), "sangam": ("sangam", 1.05), "nirmala": ("noto", 1.2)}
LATIN_ROOM = 1.03                 # Arial Bold measured within 1.2% of the table
SIZES = {"small": 84, "medium": 108, "large": 132}
MINIMUM_SIZE, MAXIMUM_LINES, MAXIMUM_HEADLINE = 56, 3, 200
SIDE = 70                         # left and right margin of the headline
# YouTube Shorts draws its buttons down the right edge and its title over the bottom fifth: a bottom headline stays clear of both.
POSITIONS = {"top": (8, SIDE, SIDE, 150), "middle": (5, SIDE, SIDE, 0), "bottom": (2, SIDE, 190, 430)}
LOGO_BOX, LOGO_MARGIN = 220, 56
LOGO_POSITIONS = {"top-left": ("{m}", "{m}"), "top-right": ("W-w-{m}", "{m}"), "bottom-left": ("{m}", "H-h-{m}"), "bottom-right": ("W-w-{m}", "H-h-{m}")}
DEFAULTS = dict(font=None, textColour="#FFFFFF", accentColour="#FFD400", outlineColour="#000000", position="top", size="medium",
                uppercase=False, band=False, logoPosition="top-right", accent="last")
MALAYALAM_RUN = re.compile(r"[ഀ-ൿ‌‍]+(?:[ ]+[ഀ-ൿ‌‍]+)*")   # as engine.media.script_runs
WORD_JOINER = "⁠"            # drawn as nothing by libass; put after a backslash so it cannot start \N, \h or \{


def _vision():
    """OpenCV and NumPy when both import, else None: scoring then uses the pure Python fallback."""
    try:
        import cv2
        import numpy
        return cv2, numpy
    except Exception:
        return None


def _seconds(value, duration):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        raise ValueError("Choose a time inside the clip for the thumbnail frame.")
    if value > duration:
        raise ValueError("That time is after the end of the clip.")
    return min(float(value), max(0.0, duration-0.07))      # the last frame, not the empty moment after it


def _measure(frames, width, height, lag):
    """Brightness, sharpness and the difference from the frame `lag` samples earlier, for each grey frame."""
    vision = _vision()
    rows, kept = [], []
    if vision:
        cv2, numpy = vision
        for index, data in enumerate(frames):
            frame = numpy.frombuffer(data, numpy.uint8).reshape(height, width)
            change = float(cv2.absdiff(frame, kept[index-lag]).mean()) if index >= lag else None
            rows.append((float(frame.mean()), float(cv2.Laplacian(frame, cv2.CV_64F).var()), change))
            kept.append(frame)
        return rows
    for index, data in enumerate(frames):
        lines = [data[at:at+width] for at in range(0, len(data), width*4)]
        gradient = sum(abs(a-b) for line in lines for a, b in zip(line, line[1:]))/max(1, len(lines)*(width-1))
        change = (sum(abs(a-b) for line, before in zip(lines, kept[index-lag]) for a, b in zip(line, before))/max(1, len(lines)*width)
                  if index >= lag else None)
        rows.append((sum(data)/len(data), gradient, change))
        kept.append(lines)
    return rows


def candidate_frames(video, count=8, avoid=()):
    """Up to `count` still frames of the finished clip worth using as a thumbnail, in time order.

    Each is `{"seconds", "score" 0..1, "sharpness", "brightness"}`; the best has `"recommended": True`. Frames within
    0.3 s of either end or 0.35 s of an `avoid` time (cuts and transitions, in output seconds) are never offered.
    Near-black and near-white frames are rejected; a frame that differs strongly from the picture half a second before and after is in
    the middle of a transition or fast movement and scores lower. When every frame is rejected the least bad are
    returned with `"poor": True`. The same file always gives the same answer.
    """
    video = Path(video)
    meta = probe(video)
    duration = meta["duration"]
    count = max(1, min(24, int(count)))
    avoid = [float(at) for at in avoid if isinstance(at, (int, float)) and not isinstance(at, bool) and math.isfinite(at)]
    step = max(duration/SAMPLES, 1/30)
    height = max(2, round(SMALL*meta["height"]/meta["width"]/2)*2)
    # One decode of the clip. `round=up` gives each slot the last frame at or before its time, so slot n is the picture at n*step.
    raw = run(["ffmpeg", "-nostdin", "-v", "error", *INPUT, "-i", str(video), "-map", f"0:{meta['videoStream']}", "-an", "-sn",
               "-vf", f"fps=fps={1/step:.9f}:start_time=0:round=up,scale={SMALL}:{height}:flags=bilinear,format=gray", "-f", "rawvideo", "-"])
    size = SMALL*height
    lag = max(1, round(COMPARE/step))
    measured = _measure([raw[at:at+size] for at in range(0, len(raw)-size+1, size)], SMALL, height, lag)
    samples = []
    for index, (brightness, sharpness, change) in enumerate(measured):
        following = measured[index+lag][2] if index+lag < len(measured) else None
        seconds = round(index*step, 3)
        if not EDGE <= seconds <= duration-EDGE or any(abs(seconds-at) < NEAR_CUT for at in avoid):
            continue
        # Against the picture about half a second before and after: a cut changes one side only, a dissolve or a whip pan both.
        both = min(change, following) if change is not None and following is not None else 0.0
        samples.append(dict(seconds=seconds, brightness=brightness, sharpness=sharpness, change=both,
                            poor=not BLACK <= brightness <= WHITE))
    if not samples:
        return []
    good = [item for item in samples if not item["poor"]]
    pool = good or samples
    ranked = sorted(item["sharpness"] for item in pool)
    reference = ranked[min(len(ranked)-1, int(len(ranked)*0.9))] or 1.0      # the clip's own sharp frames set the scale
    for item in samples:
        sharp = min(1.0, item["sharpness"]/reference)
        exposure = max(0.0, 1-((item["brightness"]-125)/125)**2)
        steady = 1-min(1.0, max(0.0, (item["change"]-8)/40))
        item["score"] = round((0.5*sharp+0.2*exposure+0.3*steady)*(0.2 if item["poor"] else 1.0), 4)
    first, last = pool[0]["seconds"], pool[-1]["seconds"]
    spacing = max(step, (last-first)/(2*count))
    best = lambda items: sorted(items, key=lambda item: (-item["score"], item["seconds"]))
    # The best frame of each stretch of the clip first, so the choice is spread out; then the best of what is left.
    stretch = (last-first)/count or 1.0
    winners = {}
    for item in best(pool):
        winners.setdefault(min(count-1, int((item["seconds"]-first)/stretch)), item)
    chosen = []
    for item in [*best(winners.values()), *best(pool)]:
        if len(chosen) < count and all(abs(item["seconds"]-other["seconds"]) >= spacing-1e-9 for other in chosen):
            chosen.append(item)
    top = best(chosen)[0]
    return [dict(seconds=item["seconds"], score=item["score"], sharpness=round(item["sharpness"], 3), brightness=round(item["brightness"], 2),
                 **({"recommended": True} if item is top else {}), **({"poor": True} if item["poor"] else {}))
            for item in sorted(chosen, key=lambda item: item["seconds"])]


def _still(arguments, destination):
    """Run FFmpeg for one JPEG under a temporary name beside `destination`, then give it the final name."""
    destination = Path(destination).resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.parent/(uuid4().hex+".jpg")
    try:
        arguments(temporary)
        if not temporary.is_file() or not temporary.stat().st_size:
            raise ValueError("No picture could be read from the clip at that time.")
        temporary.replace(destination)
    finally:
        temporary.unlink(missing_ok=True)
    return destination


def frame_jpeg(video, seconds, destination, width=WIDTH):
    """One frame of the clip as a JPEG `width` pixels wide, its shape kept."""
    video = Path(video).resolve()
    if isinstance(width, bool) or not isinstance(width, int) or not 16 <= width <= 4096:
        raise ValueError("Choose a picture width between 16 and 4096 pixels.")
    meta = probe(video)
    at = _seconds(seconds, meta["duration"])
    return _still(lambda temporary: run(
        ["ffmpeg", "-nostdin", "-v", "error", "-ss", f"{at:.3f}", *INPUT, "-i", str(video), "-map", f"0:{meta['videoStream']}", "-an",
         "-frames:v", "1", "-vf", f"scale={width}:-2", "-q:v", "2", "-f", "image2", "-update", "1", str(temporary)]), destination)


def _files(key):
    return [folder/name for folder in caption_metrics.font_folders() for name in FONTS[key]["files"] if (folder/name).is_file()]


def fonts():
    """The headline fonts on offer, each marked available only when its file is in a font folder on this computer."""
    return [dict(id=key, label=font["label"], family=font["family"], malayalam=font["malayalam"], available=bool(_files(key)))
            for key, font in FONTS.items()]


def _malayalam_font(chosen=None):
    """The font Malayalam is drawn in: the chosen one when it is a Malayalam font and installed, else the first installed."""
    order = [*([chosen] if chosen in FONTS and FONTS[chosen]["malayalam"] else []), *MALAYALAM_ORDER]
    return next((key for key in order if _files(key)), order[0])


def _style(style):
    if style is not None and not isinstance(style, dict):
        raise ValueError("The thumbnail style must be a set of named options.")
    unknown = set(style or {})-set(DEFAULTS)
    if unknown:
        raise ValueError("Unknown thumbnail style option: "+", ".join(sorted(map(str, unknown)))+".")
    chosen = DEFAULTS | {key: value for key, value in (style or {}).items() if value is not None}
    for key in ("textColour", "accentColour", "outlineColour"):
        if not isinstance(chosen[key], str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", chosen[key]):
            raise ValueError("Thumbnail colours must be written as #RRGGBB.")
    for key, allowed, name in (("position", POSITIONS, "position"), ("size", SIZES, "size"), ("logoPosition", LOGO_POSITIONS, "logo position"),
                               ("accent", ("last", "first", "none"), "accent line")):
        if not isinstance(chosen[key], str) or chosen[key] not in allowed:
            raise ValueError(f"Unknown thumbnail {name}. Choose one of: "+", ".join(allowed)+".")
    if chosen["font"] is not None and (not isinstance(chosen["font"], str) or chosen["font"] not in FONTS):
        raise ValueError("Unknown thumbnail font. Choose one of: "+", ".join(FONTS)+".")
    for key in ("uppercase", "band"):
        if not isinstance(chosen[key], bool):
            raise ValueError(f"The thumbnail option {key} must be true or false.")
    return chosen


def _bgr(colour):
    return (colour[5:7]+colour[3:5]+colour[1:3]).upper()


def _escape(text):
    """Headline text as libass draws it literally: no override block can open and no backslash can start an escape."""
    return text.replace("\\", "\\"+WORD_JOINER).replace("{", "\\{").replace("}", "\\}")


def _width(text, size, base, malayalam):
    """Estimated drawn width in pixels, deliberately a little wide. Latin set in a Malayalam font is estimated as
    Arial Bold, which is wider than Nirmala UI draws it."""
    table, factor = METRICS[malayalam]
    try:
        units = caption_metrics.advance(text, table, "arial-bold")
        units += (factor-1)*sum(caption_metrics.advance(found, table, "arial-bold") for found in MALAYALAM_RUN.findall(text))
    except (KeyError, TypeError, ValueError):
        units = sum(caption_metrics.legacy_units(char) for char in text)*0.7
    return units*size*LATIN_ROOM


def _split(words, lines, width):
    """`words` on exactly `lines` lines with the widest line as narrow as it can be."""
    lines = min(lines, len(words))
    if lines <= 1:
        return [" ".join(words)]
    options = []
    for cut in range(1, len(words)-lines+2):
        rest = _split(words[cut:], lines-1, width)
        options.append((max(width(" ".join(words[:cut])), *map(width, rest)), cut, [" ".join(words[:cut]), *rest]))
    return min(options)[2]


def _wrap(paragraphs, available, width):
    """The headline on at most three lines that each fit `available`, or None when it cannot be done at this size."""
    for total in range(len(paragraphs), MAXIMUM_LINES+1):
        # Spare lines go to the widest paragraph first.
        shares = [1]*len(paragraphs)
        for _ in range(total-len(paragraphs)):
            widest = max(range(len(paragraphs)), key=lambda index: (width(paragraphs[index])/shares[index], -index))
            shares[widest] += 1
        lines = [line for paragraph, share in zip(paragraphs, shares) for line in _split(paragraph.split(" "), share, width)]
        if all(width(line) <= available for line in lines):
            return lines
    return None


def headline_lines(headline, style=None):
    """How a headline will be laid out: `(lines, font size)`, or `([], 0)` for an empty headline. The text is the
    drawn copy: Malayalam repaired for shaping, control characters removed, at most three lines."""
    chosen = _style(style)
    if not isinstance(headline, str):
        raise ValueError("The thumbnail headline must be text.")
    text = malayalam_display(headline.replace("\r\n", "\n").replace("\r", "\n").replace(" ", "\n"))
    text = "".join(char for char in text if char == "\n" or char in "‌‍" or unicodedata.category(char)[0] != "C")
    paragraphs = [" ".join(part.split()) for part in text.split("\n")]
    paragraphs = [part for part in paragraphs if part]
    if not paragraphs:
        return [], 0
    if sum(map(len, paragraphs)) > MAXIMUM_HEADLINE:
        raise ValueError(f"The thumbnail headline is too long. Keep it under {MAXIMUM_HEADLINE} characters.")
    if len(paragraphs) > MAXIMUM_LINES:
        paragraphs = [*paragraphs[:MAXIMUM_LINES-1], " ".join(paragraphs[MAXIMUM_LINES-1:])]
    mixed = any(is_malayalam(char) for char in text)
    if chosen["uppercase"] and not mixed:
        paragraphs = [part.upper() for part in paragraphs]
    base, malayalam = chosen["font"] or LATIN_FONT, _malayalam_font(chosen["font"])
    _, left, right, _ = POSITIONS[chosen["position"]]
    size = SIZES[chosen["size"]]
    while True:
        lines = _wrap(paragraphs, WIDTH-left-right, lambda line: _width(line, size, base, malayalam))
        if lines:
            return lines, size
        if size <= MINIMUM_SIZE:
            raise ValueError("The thumbnail headline does not fit on three lines. Shorten it.")
        size = max(MINIMUM_SIZE, int(size*0.94))


def subtitle_script(headline, style=None):
    """The ASS script that draws the headline on the 1080 x 1920 thumbnail, or None for an empty headline."""
    chosen = _style(style)
    lines, size = headline_lines(headline, chosen)
    if not lines:
        return None
    base = chosen["font"] or LATIN_FONT
    if FONTS[base]["malayalam"]:
        base = _malayalam_font(base)
    malayalam = _malayalam_font(chosen["font"])
    family, malayalam_family = FONTS[base]["family"], FONTS[malayalam]["family"]
    align, left, right, vertical = POSITIONS[chosen["position"]]
    accent = {"last": len(lines)-1, "first": 0, "none": -1}[chosen["accent"]] if len(lines) > 1 else -1
    drawn = []
    for index, line in enumerate(lines):
        text = _escape(line)
        if malayalam_family != family:
            text = MALAYALAM_RUN.sub(lambda found: "{\\fn%s\\b1}%s{\\fn%s\\b1}" % (malayalam_family, found[0], family), text)
        drawn.append("{\\1c&H%s&}%s" % (_bgr(chosen["accentColour" if index == accent else "textColour"]), text))
    outline, back = max(4, round(size/13)), ("&H60" if chosen["band"] else "&H50")+(_bgr(chosen["outlineColour"]) if chosen["band"] else "000000")
    return f"""[Script Info]
ScriptType: v4.00+
PlayResX: {WIDTH}
PlayResY: {HEIGHT}
WrapStyle: 0
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Headline,{family},{size},&H00{_bgr(chosen['textColour'])},&H00{_bgr(chosen['accentColour'])},&H00{_bgr(chosen['outlineColour'])},{back},-1,0,0,0,100,100,0,0,{4 if chosen['band'] else 1},{outline},3,{align},{left},{right},{vertical},1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.00,9:59:59.99,Headline,,0,0,0,,{"\\N".join(drawn)}
"""


def _logo(path):
    path = Path(path).resolve()
    try:
        with path.open("rb") as file:
            signature = file.read(8)
        size = path.stat().st_size
    except OSError as exc:
        raise ValueError("The logo file could not be read.") from exc
    if signature != b"\x89PNG\r\n\x1a\n" or size > 20*2**20:
        raise ValueError("The logo must be a PNG image of at most 20 MB.")
    return path


def render(video, seconds, destination, *, headline="", style=None, logo=None):
    """A 1080 x 1920 JPEG thumbnail from the clip's frame at `seconds`: cover-cropped when the clip is not 9:16, with
    the headline (may be empty) drawn by libass and an optional PNG logo in a corner."""
    video = Path(video).resolve()
    chosen = _style(style)
    script = subtitle_script(headline, chosen)
    logo = _logo(logo) if logo else None
    meta = probe(video)
    at = _seconds(seconds, meta["duration"])
    with tempfile.TemporaryDirectory(prefix="clipr-thumbnail-") as folder:
        work = Path(folder)
        graph = (f"[0:{meta['videoStream']}]setpts=PTS-STARTPTS,scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,"
                 f"crop={WIDTH}:{HEIGHT},setsar=1")
        if script:
            # As the caption burn does: the script and fonts sit in the working folder and FFmpeg runs there, so the
            # filter argument holds plain relative names and no Windows drive colon or backslash needs escaping.
            (work/"headline.ass").write_text(script, encoding="utf-8")
            (work/"fonts").mkdir()
            copies = [path for key in FONTS for path in _files(key)[:1] if FONTS[key]["family"] in script]
            extra = os.getenv("CLIPR_FONT_DIR")
            if extra and Path(extra).is_dir():
                copies += [path for path in Path(extra).iterdir() if path.is_file() and path.suffix.lower() in (".ttf", ".otf", ".ttc")]
            for path in copies:
                shutil.copyfile(path, work/"fonts"/path.name)
            graph += ",ass=filename=headline.ass:shaping=complex:fontsdir=fonts"
        inputs = ["-ss", f"{at:.3f}", *INPUT, "-i", str(video)]
        if logo:
            x, y = (value.format(m=LOGO_MARGIN) for value in LOGO_POSITIONS[chosen["logoPosition"]])
            inputs += ["-protocol_whitelist", "file", "-f", "png_pipe", "-i", str(logo)]
            graph += (f"[picture];[1:v]scale={LOGO_BOX}:{LOGO_BOX}:force_original_aspect_ratio=decrease[logo];"
                      f"[picture][logo]overlay={x}:{y}")
        graph += "[out]"
        return _still(lambda temporary: run(
            ["ffmpeg", "-nostdin", "-v", "error", *inputs, "-filter_complex", graph, "-map", "[out]", "-an", "-frames:v", "1",
             "-q:v", "2", "-f", "image2", "-update", "1", str(temporary)], cwd=work), destination)
