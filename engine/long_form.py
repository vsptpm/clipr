"""Planning helpers for sources longer than one request can carry. Offline: nothing here calls a provider.

Not wired into analysis. The production duration limit is unchanged. These functions exist so that the
arithmetic of long-form analysis (windows, time mapping, merging, budgets, resumption) can be tested before
any pipeline uses it. Design and measurements: docs/LONG_FORM_ANALYSIS.md.
"""
import hashlib
import json
import math
from bisect import bisect_left

VERSION = "long-form-plan-v1"
# Tokens per source second. "measured" figures come from saved Clipr requests, the rest are estimates.
VIDEO_LOW_RESERVED = 53.0        # what engine/youtube.py reserves for low-resolution video
VIDEO_LOW_MEASURED = 42.4        # 78,852 input tokens on a 31-minute source (BENCHMARKS.md)
FRAME_TOKENS = 66.0              # provider documentation for a low-resolution frame. Not measured by Clipr
REQUEST_OVERHEAD = 1024          # prompt and schema, as the engine reserves


def windows(duration, size, overlap, boundaries=(), tolerance=0.0):
    """Cover 0..duration with windows of at most `size` seconds that overlap by about `overlap`.

    A window edge moves to the nearest of `boundaries` (shot cuts or sentence gaps) within `tolerance`, so a
    window does not start inside a shot or a sentence. Coverage has no gap and every window is at most `size`.
    """
    if not (duration > 0 and size > 0 and 0 <= overlap < size):
        raise ValueError("Window size must be positive and larger than the overlap")
    marks = sorted(mark for mark in boundaries if 0 < mark < duration)

    def snap(value, low, high):
        index = bisect_left(marks, value)
        near = [mark for mark in marks[max(0, index-1):index+1] if abs(mark-value) <= tolerance and low < mark <= high]
        return min(near, key=lambda mark: abs(mark-value)) if near else value

    result, start = [], 0.0
    while True:
        if start+size >= duration:
            result.append((round(start, 3), round(float(duration), 3)))
            return result
        end = snap(start+size, start, start+size)          # never longer than size
        result.append((round(start, 3), round(end, 3)))
        following = snap(end-overlap, start, end-1e-6) if overlap else end
        start = following if following > start else end    # always advance


def to_source(window, seconds, slack=0.0):
    """Source time of a time reported relative to a window. None when it lies outside the window."""
    start, end = window
    if seconds is None or not math.isfinite(seconds) or seconds < -slack or seconds > end-start+slack:
        return None
    return round(min(max(start+seconds, start), end), 3)


def transcript_chunks(cues, budget, overlap_seconds=0.0, cost=None):
    """Split timed cues [start, end, text] into consecutive chunks whose cost stays within `budget`.

    Chunks break only between cues. Each chunk after the first repeats the cues of the last `overlap_seconds`
    of the previous one so a thought that crosses a break is seen whole once. `cost` defaults to the UTF-8
    size of the JSON the engine sends, which is also what it reserves as the token estimate.
    """
    cost = cost or (lambda cue: len(json.dumps(cue, ensure_ascii=False).encode())+1)
    if any(cost(cue) > budget for cue in cues):
        raise ValueError("A single cue exceeds the chunk budget")
    chunks, first = [], 0
    while first < len(cues):
        total, last = 0, first
        while last < len(cues) and total+cost(cues[last]) <= budget:
            total += cost(cues[last])
            last += 1
        chunks.append(dict(first=first, last=last-1, start=cues[first][0], end=cues[last-1][1], cost=total))
        if last >= len(cues):
            break
        back = last
        while back-1 > first and cues[last-1][1]-cues[back-1][0] <= overlap_seconds:
            back -= 1
        first = back if back > first else last
    return chunks


def overlap_ratio(a, b):
    """Shared time of two intervals as a share of the shorter one."""
    shared = min(a[1], b[1])-max(a[0], b[0])
    shorter = min(a[1]-a[0], b[1]-b[0])
    return max(0.0, shared)/shorter if shorter > 0 else 0.0


def merge(candidates, threshold=0.5):
    """Remove candidates that repeat another one in source time, as overlapping windows will produce.

    Each candidate has startSeconds, endSeconds and optionally score and window. Of two that overlap by more
    than `threshold` of the shorter, the higher score stays, then the earlier, then the longer. Deterministic
    and independent of input order. The kept candidate records which windows reported it.
    """
    ordered = sorted(candidates, key=lambda item: (-float(item.get("score", 0)), item["startSeconds"],
                                                   -(item["endSeconds"]-item["startSeconds"]), json.dumps(item, sort_keys=True)))
    kept = []
    for item in ordered:
        span = (item["startSeconds"], item["endSeconds"])
        twin = next((other for other in kept if overlap_ratio(span, (other["startSeconds"], other["endSeconds"])) > threshold), None)
        if twin is None:
            kept.append(dict(item, reportedBy=sorted({item["window"]} if "window" in item else set())))
        elif "window" in item and item["window"] not in twin["reportedBy"]:
            twin["reportedBy"] = sorted({*twin["reportedBy"], item["window"]})
    return sorted(kept, key=lambda item: (item["startSeconds"], item["endSeconds"]))


def budget(duration, strategy, *, limits=(5, 250_000, 500), margin=0.8, youtube_daily=28_800, window=1_800, overlap=60,
           transcript_tokens_per_second=12.0, verify_windows=6, verify_seconds=90, frames_per_minute=6,
           reserve_whole_source=True, video_tokens_per_second=VIDEO_LOW_RESERVED):
    """Estimated provider cost of one strategy on one source. An estimate, never a measurement.

    Strategies: native (one whole-video request), windows (the whole source in bounded video windows),
    transcript (text only, chunked to fit one request), frames (timestamp-labelled local frames as images),
    transcript+verify (transcript, then a few short video windows). `reserve_whole_source` models the
    ledger as it works today: every native request reserves the whole source duration of YouTube time.
    """
    per_minute, per_day = limits[1]*margin, limits[2]*margin
    youtube_allowance = youtube_daily*margin
    cap = per_minute-REQUEST_OVERHEAD

    def video(count, seconds_each):
        return [seconds_each*video_tokens_per_second+REQUEST_OVERHEAD]*count, (duration if reserve_whole_source else seconds_each)*count

    def text(tokens_per_second, seconds):
        total = tokens_per_second*seconds
        count = max(1, math.ceil(total/cap))
        return [total/count+REQUEST_OVERHEAD]*count

    if strategy == "native":
        requests, youtube = video(1, duration)
    elif strategy == "windows":
        count = max(1, math.ceil((duration-overlap)/(window-overlap)))
        requests, youtube = video(count, min(window, duration))
    elif strategy == "transcript":
        requests, youtube = text(transcript_tokens_per_second, duration), 0.0
    elif strategy == "frames":
        requests, youtube = text(FRAME_TOKENS*frames_per_minute/60, duration), 0.0
    elif strategy == "transcript+verify":
        checks, youtube = video(verify_windows, verify_seconds)
        requests = text(transcript_tokens_per_second, duration)+checks
    else:
        raise ValueError("Unknown strategy")
    largest = max(requests)
    return dict(strategy=strategy, durationSeconds=duration, requests=len(requests), inputTokens=round(sum(requests)),
                largestRequestTokens=round(largest), fitsPerMinuteLimit=largest <= per_minute,
                minutesAtTokenLimit=math.ceil(sum(requests)/per_minute), youtubeSeconds=round(youtube, 1),
                daysForYoutubeAllowance=math.ceil(youtube/youtube_allowance) if youtube else 0,
                fitsDailyRequests=len(requests) <= per_day, sourcesPerDay=math.floor(youtube_allowance/youtube) if youtube else None,
                measured=False)


def stage_key(source_revision, kind, settings, span=None):
    """Identity of one stage result. A change to another stage or window leaves this key unchanged."""
    body = json.dumps([VERSION, source_revision, kind, settings, span], sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(body.encode()).hexdigest()[:24]


def schedule(stages, done=(), failed=(), tokens_left=math.inf, youtube_left=math.inf, requests_left=math.inf, attempts=1):
    """Decide what can run now. Finished stages are never repeated and a failed stage does not block its siblings.

    Each stage: key, tokens, youtubeSeconds, requests (default 1), needs (keys that must be done first).
    `failed` maps key to the number of attempts so far. Returns stages to run in order, stages waiting for
    budget, stages waiting for a dependency, stages given up, and whether the plan is complete.
    """
    done, failed = set(done), dict(failed)
    run, deferred, blocked, abandoned = [], [], [], []
    for stage in stages:
        key = stage["key"]
        if key in done:
            continue
        if failed.get(key, 0) >= attempts:
            abandoned.append(key)
            continue
        needs = stage.get("needs", ())
        if any(need not in done for need in needs):
            blocked.append(key)
            continue
        cost = (stage.get("tokens", 0), stage.get("youtubeSeconds", 0), stage.get("requests", 1))
        if cost[0] <= tokens_left and cost[1] <= youtube_left and cost[2] <= requests_left:
            tokens_left, youtube_left, requests_left = tokens_left-cost[0], youtube_left-cost[1], requests_left-cost[2]
            run.append(key)
        else:
            deferred.append(key)
    return dict(run=run, deferred=deferred, blocked=blocked, abandoned=abandoned,
                complete=not (run or deferred or blocked or abandoned))
