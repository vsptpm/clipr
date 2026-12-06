"""Local shot index: where the picture changes, measured from the source file alone.

A boundary says that the picture changed. It says nothing about whether the moment matters.
No provider is contacted and nothing here feeds analysis, planning or rendering yet.
"""
import argparse
import hashlib
import json
import os
import sqlite3
import subprocess
import time
from bisect import bisect_left, bisect_right
from contextlib import closing
from fractions import Fraction
from pathlib import Path
from statistics import median

from .routing import digest, state_dir
from .workspace import workspace

VERSION = "shot-index-v1"
SETTINGS = dict(
    analysisWidth=160,           # pixels; scores are measured on a small copy of every frame
    cutCertain=0.30,             # frame score that is a cut on its own
    cutFloor=0.10,               # lowest score accepted for an isolated spike
    isolationRatio=3.0,          # a spike must exceed its neighbours by this factor
    isolationWindowSeconds=0.5,
    lagSeconds=0.5,              # spacing of the second, slower comparison
    gradualFloor=0.20,           # lowest lag score accepted for a gradual transition
    gradualRatio=3.0,            # and it must exceed the local median lag score by this factor
    gradualWindowSeconds=5.0,
    minimumShotSeconds=0.25,     # closer boundaries collapse into the strongest one
    blackLuma=18.0,              # mean luma at or below this marks a black shot
)
MAX_SECONDS = 4*3600
MAX_BOUNDARIES = 20_000
MAX_ENTRIES = 500
MAX_VARIANTS = 4


def settings_digest(settings):
    return digest([VERSION, sorted(settings.items())])


def fingerprint(source):
    """Hash the whole file in fixed chunks so memory stays constant for long sources."""
    sha = hashlib.sha256()
    with open(source, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            sha.update(chunk)
    return sha.hexdigest()


def identity(source, video_id=None, revision=None):
    source = Path(source)
    return dict(sha256=fingerprint(source), bytes=source.stat().st_size, videoId=video_id, revision=revision,
                label=video_id or digest(str(source.resolve()))[:20])


def probe(source):
    result = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                             "stream=time_base,r_frame_rate,avg_frame_rate,width,height,start_time,duration:format=duration",
                             "-of", "json", str(source)], capture_output=True, timeout=120)
    if result.returncode:
        raise ValueError("Could not read a video stream")
    data = json.loads(result.stdout)
    if not data.get("streams"):
        raise ValueError("Could not read a video stream")
    stream = data["streams"][0]
    duration = float(stream.get("duration") or data["format"]["duration"])
    return dict(timeBase=stream["time_base"], frameRate=stream["avg_frame_rate"], width=stream["width"],
                height=stream["height"], startSeconds=float(stream.get("start_time") or 0),
                durationSeconds=duration, containerSeconds=float(data["format"]["duration"]))


def read_series(path):
    """Parse FFmpeg's metadata printer: one header line and one value line per frame."""
    points, values = [], []
    with open(path, encoding="utf-8", errors="replace") as handle:
        for line in handle:
            if line.startswith("frame:"):
                fields = dict(part.split(":", 1) for part in line.split())
                points.append(int(fields["pts"]))
            elif "=" in line and len(values) < len(points):
                values.append(float(line.rsplit("=", 1)[1]))
    del points[len(values):]
    return points, values


def measure(source, settings, threads=2, timeout=None, *, visual=False):
    """One bounded FFmpeg pass. Returns per-frame scores and luma plus the slower lag series."""
    width, lag = settings["analysisWidth"], settings["lagSeconds"]
    motion = ",signalstats,metadata=print:key=lavfi.signalstats.YDIF:file=motion.txt" if visual else ""
    graph = (
        f"[0:v:0]scale={width}:-2:flags=fast_bilinear,split[a][b];"
        "[a]signalstats,metadata=print:key=lavfi.signalstats.YAVG:file=luma.txt,"
        "select='gte(scene,0)',metadata=print:key=lavfi.scene_score:file=score.txt[x];"
        # Every frame at least one lag after the previous pick, so lag samples keep exact source timestamps.
        f"[b]select='isnan(prev_selected_t)+gte(t-prev_selected_t,{lag:g})',"
        f"select='gte(scene,0)',metadata=print:key=lavfi.scene_score:file=lag.txt{motion}[y]"
    )
    timeout = timeout or int(os.getenv("CLIPR_SHOT_TIMEOUT_SECONDS", "3600"))
    with workspace("shots") as work:
        result = subprocess.run(
            ["ffmpeg", "-v", "error", "-nostdin", "-threads", str(threads), "-i", str(Path(source).resolve()),
             "-an", "-sn", "-dn", "-filter_complex_threads", "1", "-filter_complex", graph,
             "-map", "[x]", "-f", "null", "-", "-map", "[y]", "-f", "null", "-"],
            cwd=work, capture_output=True, timeout=timeout)
        names = ("score.txt", "luma.txt", "lag.txt", "motion.txt") if visual else ("score.txt", "luma.txt", "lag.txt")
        files = [Path(work)/name for name in names]
        if not all(path.exists() for path in files):
            raise ValueError("FFmpeg produced no measurements")
        (points, scores), (_, luma), (lag_points, lag_scores) = (read_series(path) for path in files[:3])
        if visual:
            motion_points, motion_values = read_series(files[3])
        temporary = sum(path.stat().st_size for path in files)
    count = min(len(scores), len(luma))
    if not count:
        raise ValueError("FFmpeg produced no measurements")
    result = dict(pts=points[:count], scores=scores[:count], luma=luma[:count], lagPts=lag_points, lagScores=lag_scores,
                  decodeFailed=bool(result.returncode), temporaryBytes=temporary)
    if visual:
        result.update(motionPts=motion_points, motionValues=motion_values)
    return result


def detect(measured, time_base, settings, expected_end=None):
    """Turn the measured series into boundaries and shots. Pure and deterministic."""
    base = Fraction(time_base)
    pts, scores, luma = measured["pts"], measured["scores"], measured["luma"]
    times = [float(value*base) for value in pts]
    count = len(times)
    frame = median(b-a for a, b in zip(times, times[1:])) if count > 1 else 0.0
    window = settings["isolationWindowSeconds"]
    cuts = []
    for index in range(1, count):
        score = scores[index]
        if score < settings["cutFloor"]:
            continue
        low, high = bisect_left(times, times[index]-window), bisect_right(times, times[index]+window)
        around = max((scores[other] for other in range(low, high) if other != index), default=0.0)
        isolated = score >= settings["isolationRatio"]*around
        if score >= settings["cutCertain"] or isolated:
            confidence = "high" if isolated and score >= settings["cutCertain"] else "medium" if isolated else "low"
            cuts.append(dict(index=index, kind="cut", score=round(score, 4), neighbourScore=round(around, 4),
                             confidence=confidence, lumaBefore=round(luma[index-1], 1), lumaAfter=round(luma[index], 1)))
    lag_times = [float(value*base) for value in measured["lagPts"]]
    lag_scores = measured["lagScores"]
    cut_times = [times[cut["index"]] for cut in cuts]
    for cut, moment in zip(cuts, cut_times):
        # The slower comparison across the same instant, kept so a consumer can weigh a weak cut.
        position = bisect_left(lag_times, moment)
        cut["lagScore"] = round(lag_scores[position], 4) if 0 < position < len(lag_scores) else None
    span, slack = settings["gradualWindowSeconds"], frame/2
    def holds_cut(index):
        return bisect_right(cut_times, lag_times[index]+slack) > bisect_right(cut_times, lag_times[index-1]+slack)

    strong = []
    for index, score in enumerate(lag_scores):
        if score < settings["gradualFloor"] or not index or holds_cut(index):
            continue
        low, high = bisect_left(lag_times, lag_times[index]-span), bisect_right(lag_times, lag_times[index]+span)
        if score >= settings["gradualRatio"]*median(lag_scores[low:high]):
            strong.append(index)
    runs = []
    for index in strong:
        if runs and index <= runs[-1]["last"]+1:
            runs[-1].update(last=max(runs[-1]["last"], index))
            if lag_scores[index] > runs[-1]["score"]:
                runs[-1].update(score=lag_scores[index], peak=index)
            continue
        # A slow fade spreads its change over several samples, so weaker neighbours join the run.
        first = last = index
        weak = settings["gradualFloor"]/2
        while first-1 > 0 and lag_scores[first-1] >= weak and not holds_cut(first-1) and (
                not runs or first-1 > runs[-1]["last"]):
            first -= 1
        while last+1 < len(lag_scores) and lag_scores[last+1] >= weak and not holds_cut(last+1):
            last += 1
        runs.append(dict(first=first, last=last, score=lag_scores[index], peak=index))
    for run in runs:
        run.update(start=lag_times[run["first"]-1], end=lag_times[run["last"]])
    gradual = []
    for run in runs:
        # The boundary is the frame of greatest change inside the strongest lag sample of the run.
        low, high = bisect_right(times, lag_times[run["peak"]-1]), bisect_right(times, lag_times[run["peak"]])
        if high <= low:
            continue
        index = max(range(low, high), key=lambda item: (scores[item], -item))
        gradual.append(dict(index=index, kind="gradual", score=round(scores[index], 4), lagScore=round(run["score"], 4),
                            confidence="medium" if run["score"] >= 0.5 else "low",
                            transitionStartSeconds=round(run["start"], 6), transitionEndSeconds=round(run["end"], 6),
                            lumaBefore=round(luma[low-1], 1), lumaAfter=round(luma[high-1], 1)))
    # Boundaries closer than the minimum shot collapse into the strongest. A cut outranks a gradual change.
    merged, collapsed = [], 0
    for item in sorted(cuts+gradual, key=lambda entry: entry["index"]):
        if merged and times[item["index"]]-times[merged[-1]["index"]] < settings["minimumShotSeconds"]:
            collapsed += 1
            rank = lambda entry: (entry["kind"] == "cut", entry["score"])
            if rank(item) > rank(merged[-1]):
                merged[-1] = item
            continue
        merged.append(item)
    truncated = len(merged) > MAX_BOUNDARIES
    merged = merged[:MAX_BOUNDARIES]
    boundaries = [dict(item, seconds=round(times[item["index"]], 6), pts=pts[item["index"]], frame=item.pop("index"))
                  for item in (dict(entry) for entry in merged)]
    end = times[-1]+frame
    edges = [0, *(item["frame"] for item in boundaries), count]
    shots = []
    for number, (first, last) in enumerate(zip(edges, edges[1:])):
        if last <= first:
            continue
        inner = sorted(scores[first+1:last])
        mean = sum(luma[first:last])/(last-first)
        shots.append(dict(
            index=len(shots), startSeconds=round(times[first], 6), startPts=pts[first],
            endSeconds=round(times[last], 6) if last < count else round(end, 6),
            frames=last-first, meanLuma=round(mean, 1), black=mean <= settings["blackLuma"],
            motion=round(inner[len(inner)//2], 4) if inner else 0.0, peakInnerScore=round(inner[-1], 4) if inner else 0.0,
            startsWith=boundaries[number-1]["kind"] if number else "source-start"))
    if shots:
        shots[-1]["final"] = True
    complete = not measured.get("decodeFailed") and not truncated and (expected_end is None or end >= expected_end-0.5)
    return dict(boundaries=boundaries, shots=shots, summary=dict(
        frames=count, frameSeconds=round(frame, 6), firstSeconds=round(times[0], 6), endSeconds=round(end, 6),
        shots=len(shots), cuts=sum(item["kind"] == "cut" for item in boundaries),
        gradual=sum(item["kind"] == "gradual" for item in boundaries), collapsedBoundaries=collapsed,
        blackShots=sum(shot["black"] for shot in shots), complete=complete, boundaryLimitReached=truncated))


def build(source, video_id=None, revision=None, settings=None, threads=2, known=None):
    settings = dict(SETTINGS, **(settings or {}))
    started = time.monotonic()
    stream = probe(source)
    if stream["durationSeconds"] > MAX_SECONDS:
        raise ValueError("Source exceeds the four-hour limit of the shot index")
    measured = measure(source, settings, threads)
    result = detect(measured, stream["timeBase"], settings,
                    expected_end=stream["startSeconds"]+stream["durationSeconds"])
    result["summary"].update(elapsedSeconds=round(time.monotonic()-started, 3), threads=threads,
                             temporaryBytes=measured["temporaryBytes"])
    return dict(version=VERSION, source=dict(known or identity(source, video_id, revision), stream=stream),
                settings=settings, settingsDigest=settings_digest(settings), **result)


def open_cache(path=None):
    db = sqlite3.connect(path or state_dir()/"shot-index.sqlite3", timeout=30)
    db.execute("CREATE TABLE IF NOT EXISTS indexes(key TEXT PRIMARY KEY, label TEXT, source TEXT, settings TEXT, "
               "created REAL, value TEXT)")
    return db


def keys(known, settings):
    source = digest([known["sha256"], known["bytes"], known["videoId"], known["revision"]])
    chosen = settings_digest(settings)
    return digest([source, chosen]), source, chosen


def read(db, known, settings):
    """Return a compatible index or the reason there is none."""
    key, source, chosen = keys(known, settings)
    row = db.execute("SELECT value FROM indexes WHERE key=?", (key,)).fetchone()
    if row:
        try:
            value = json.loads(row[0])
        except ValueError:
            value = None
        if isinstance(value, dict) and value.get("version") == VERSION and value.get("summary", {}).get("complete"):
            return value, dict(status="hit", reason="compatible-index")
        return None, dict(status="miss", reason="incomplete-or-unreadable-index")
    others = db.execute("SELECT source,settings FROM indexes WHERE label=?", (known["label"],)).fetchall()
    reason = ("no-index" if not others else "settings-changed" if any(item[0] == source for item in others)
              else "source-changed")
    return None, dict(status="miss", reason=reason)


def save(db, known, settings, value):
    """Store a complete index and drop entries that it supersedes."""
    if not value["summary"]["complete"]:
        return False
    key, source, chosen = keys(known, settings)
    with db:
        db.execute("DELETE FROM indexes WHERE label=? AND source!=?", (known["label"], source))
        db.execute("INSERT OR REPLACE INTO indexes VALUES(?,?,?,?,?,?)",
                   (key, known["label"], source, chosen, time.time(), json.dumps(value, separators=(",", ":"))))
        db.execute("DELETE FROM indexes WHERE label=? AND key NOT IN (SELECT key FROM indexes WHERE label=? "
                   "ORDER BY created DESC LIMIT ?)", (known["label"], known["label"], MAX_VARIANTS))
        db.execute("DELETE FROM indexes WHERE key NOT IN (SELECT key FROM indexes ORDER BY created DESC LIMIT ?)",
                   (MAX_ENTRIES,))
    return True


def load(source, video_id=None, revision=None, settings=None, threads=2, refresh=False, cache=None):
    """Reuse a compatible index or build one. The cache file is separate from every analysis cache."""
    settings = dict(SETTINGS, **(settings or {}))
    known = identity(source, video_id, revision)
    with closing(open_cache(cache)) as db:
        value, check = (None, dict(status="miss", reason="refresh-requested")) if refresh else read(db, known, settings)
        if value is None:
            value = build(source, settings=settings, threads=threads, known=known)
            check["stored"] = save(db, known, settings, value)
    return dict(value, cache=check)


def shot_at(index, seconds):
    """The shot that contains a source time, or None outside the indexed range."""
    starts = [shot["startSeconds"] for shot in index["shots"]]
    position = bisect_right(starts, seconds)-1
    if position < 0 or seconds >= index["shots"][position]["endSeconds"]:
        return None
    return index["shots"][position]


def boundaries_near(index, seconds, tolerance):
    return [item for item in index["boundaries"] if abs(item["seconds"]-seconds) <= tolerance]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--video-id")
    parser.add_argument("--revision")
    parser.add_argument("--threads", type=int, choices=range(1, 9), default=2)
    parser.add_argument("--refresh", action="store_true", help="Measure again and replace the saved index")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        index = load(args.source, args.video_id, args.revision, threads=args.threads, refresh=args.refresh)
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        raise SystemExit(f"clipr: {exc}")
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(index, indent=2), encoding="utf-8")
    print(json.dumps(dict(cache=index["cache"], summary=index["summary"],
                          boundaries=[[item["seconds"], item["kind"], item["confidence"]] for item in index["boundaries"]])))


if __name__ == "__main__":
    main()
