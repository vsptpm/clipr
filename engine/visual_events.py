"""Local visual evidence (EVD-027 phase 4; experimental, opt-in, evaluation only).

Two stages, kept apart so that discovery is never told what to find:

1. Autonomous survey. The whole source is split into a bounded number of windows (at most `max_calls`, each 4 to 20 s),
   and four frames from each window, at exact source times, are tiled into one image with their times written on
   them. A local vision model describes each window in a closed schema: activity, objects, people, whether something
   changes, the event a viewer would remember, and a yes/no question about one frame that is true after that event and
   false before it, with its opposite. No timestamp, label or example from any reviewed event is given.
2. Targeted verification. For each nominated window, single frames around it are asked the state question and its
   opposite in separate requests. A frame counts as "after" only when it answers yes then no, "before" only when it
   answers no then yes; anything else is unclear. The change is confirmed only when a "before" frame is followed by an
   "after" frame, and its time is the first "after" frame. Small models are near chance at comparing frames directly
   (Vinoground), so Clipr derives the change itself.

Every observation becomes an `engine.evidence` item with the model named in its origin and `reviewed` False.

    python -m engine.visual_events SOURCE --model qwen3.5:2b-q4_K_M --output visual.json [--max-calls 240]
"""
import argparse
import base64
import json
import subprocess
import time
from pathlib import Path

import cv2
import numpy

from . import evidence

SURVEY_PROMPT = "visual-survey-v1"
VERIFY_PROMPT = "visual-verify-v1"
SURVEY_SYSTEM = (
    "You see four frames from a home video, tiled left to right and top to bottom, numbered 1 to 4 with their time in "
    "the video. Describe only what is visible. activity: what is happening, in a few words. objects: up to six visible "
    "objects. people: how many people are visible. change: whether something visibly changes across the four frames "
    "(none, minor, notable). event: the one thing a viewer would remember from these seconds, or an empty string if "
    "nothing happens. eventFrames: the frame numbers where that event is visible. stateQuestion: a yes/no question about "
    "a single frame that is true once the event has happened and false before it; oppositeQuestion: its opposite. If "
    "nothing happens, ask about the main activity. interest: how much a viewer would want to see these seconds (low, "
    "medium, high). Do not guess what is outside the frames.")
SURVEY_SCHEMA = {"type": "object", "additionalProperties": False,
                 "required": ["activity", "objects", "people", "change", "event", "eventFrames", "stateQuestion", "oppositeQuestion", "interest"],
                 "properties": {"activity": {"type": "string", "maxLength": 80},
                                "objects": {"type": "array", "maxItems": 6, "items": {"type": "string", "maxLength": 30}},
                                "people": {"type": "integer", "minimum": 0, "maximum": 20},
                                "change": {"type": "string", "enum": ["none", "minor", "notable"]},
                                "event": {"type": "string", "maxLength": 100},
                                "eventFrames": {"type": "array", "maxItems": 4, "items": {"type": "integer", "minimum": 1, "maximum": 4}},
                                "stateQuestion": {"type": "string", "maxLength": 100},
                                "oppositeQuestion": {"type": "string", "maxLength": 100},
                                "interest": {"type": "string", "enum": ["low", "medium", "high"]}}}
VERIFY_SYSTEM = "Answer the question about this single frame from a video with yes or no, judging only what is visible."
VERIFY_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["answer"],
                 "properties": {"answer": {"type": "string", "enum": ["yes", "no"]}}}


def clock(seconds):
    return f"{int(seconds//60):02d}:{seconds % 60:05.2f}"


def frame_at(source, seconds, width=448, ffmpeg="ffmpeg"):
    """One decoded frame at an exact source time, scaled to `width` pixels, as a BGR array."""
    data = subprocess.run([ffmpeg, "-nostdin", "-v", "error", "-ss", f"{seconds:.3f}", "-i", str(source), "-frames:v", "1",
                           "-vf", f"scale={width}:-2", "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True, check=True).stdout
    image = cv2.imdecode(numpy.frombuffer(data, numpy.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError(f"No frame at {seconds:.3f} s")
    return image


def label(image, text):
    out = image.copy()
    cv2.rectangle(out, (0, 0), (min(out.shape[1], 12+11*len(text)), 26), (0, 0, 0), -1)
    cv2.putText(out, text, (6, 19), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)
    return out


def jpeg(image, quality=85):
    ok, data = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, quality])
    if not ok:
        raise ValueError("Could not encode a frame")
    return data.tobytes()


def grid(frames, times):
    tiles = [label(frame, f"{n+1}  {clock(t)}") for n, (frame, t) in enumerate(zip(frames, times))]
    height, width = tiles[0].shape[:2]
    tiles = [cv2.resize(tile, (width, height)) for tile in tiles]
    return numpy.vstack([numpy.hstack(tiles[0:2]), numpy.hstack(tiles[2:4])])


def plan(duration, max_calls=240, frames=4, shortest=4.0, longest=20.0):
    """Survey windows covering the whole source, at most `max_calls`, each `shortest` to `longest` seconds."""
    window = min(longest, max(shortest, duration/max_calls))
    out, start = [], 0.0
    while start < duration-0.5:
        end = min(duration, start+window)
        out.append(dict(start=round(start, 3), end=round(end, 3), frames=[round(start+(i+0.5)*(end-start)/frames, 3) for i in range(frames)]))
        start = end
    return out


def window_key(window):
    return (window["start"], window["end"], tuple(window["frames"]))


def survey(source, windows, ask, keep=None, report=None, answered=None, saved=None):
    """Stage 1 over every window. `ask(system, user, schema, images)` returns (answer, usage). Returns per-window records.

    Resuming (EVD-033), both optional: `answered` maps `window_key` to an answer from an earlier run of the same plan,
    and a window with a non-empty answer there is not decoded or asked again; `saved(records)` is called after every
    newly asked window so the caller can write the answers so far.
    """
    out = []
    for number, window in enumerate(windows):
        if report:
            report(number/max(1, len(windows)), f"Looking at part {number+1} of {len(windows)}")
        if answered and answered.get(window_key(window)):
            out.append(dict(window, answer=answered[window_key(window)], usage=dict(reused=True)))
            continue
        frames = [frame_at(source, t) for t in window["frames"]]
        image = jpeg(grid(frames, window["frames"]))
        if keep:
            Path(keep).mkdir(parents=True, exist_ok=True)
            (Path(keep)/f"survey-{window['start']:08.2f}.jpg").write_bytes(image)
        answer, usage = ask(SURVEY_SYSTEM, f"Frames 1-4 at {', '.join(clock(t) for t in window['frames'])}.", SURVEY_SCHEMA,
                            [base64.b64encode(image).decode()])
        out.append(dict(window, answer=answer, usage=usage))
        if saved:
            saved(out)
    return out


SATURATED_SHARE = 0.7


def informative(records, field, share=SATURATED_SHARE):
    """Whether a survey field separates windows at all: not when one value covers `share` of them (EVD-030)."""
    values = [r["answer"].get(field) for r in records]
    return bool(values) and max(values.count(v) for v in set(values)) < share*len(values)


def facts(answer):
    """The concrete things a window's answer names: its objects and its activity, lower-cased."""
    named = {str(o).strip().lower() for o in answer.get("objects") or [] if str(o).strip()}
    activity = str(answer.get("activity") or "").strip().lower()
    return named | ({"activity:"+activity} if activity else set())


def novelty(records, index):
    """How much a window's named facts differ from its neighbours' on average (0 to 1): an observable change, not an opinion."""
    mine = facts(records[index]["answer"])
    def distance(other):
        theirs = facts(records[other]["answer"])
        union = mine | theirs
        return 1-len(mine & theirs)/len(union) if union else 0.0
    around = [n for n in (index-1, index+1) if 0 <= n < len(records)]
    # The mean over both neighbours: a window that differs from both outranks the neighbours that differ only from it.
    return sum(distance(n) for n in around)/len(around) if around else 0.0


def nominate(records, limit=12, share=SATURATED_SHARE):
    """Windows worth verifying, spread over the whole source (EVD-031). No reviewed time is used.

    A field that does not separate windows (one value in `share` of them, such as "high interest" everywhere) is ignored.
    A window is eligible when it names an event or its named facts change against a neighbour by half or more. The source
    is split into `limit` equal stretches and each stretch gives its strongest eligible window, nearest the stretch's
    middle on a tie, so a survey that cannot tell windows apart no longer yields only the earliest ones. Stretches with
    nothing eligible leave their place to the strongest remaining windows from the least covered stretches. Returned in
    source order."""
    ordered = sorted(records, key=lambda r: r["start"])
    if not ordered or limit <= 0:
        return []
    use_change, use_interest = informative(ordered, "change", share), informative(ordered, "interest", share)
    changes = {"notable": 2, "minor": 1}

    def score(n):
        a = ordered[n]["answer"]
        return ((changes.get(a.get("change"), 0) if use_change else 0) + (1 if use_interest and a.get("interest") == "high" else 0)
                + (1 if a.get("event") else 0) + round(novelty(ordered, n)*4)/4)
    eligible = [n for n in range(len(ordered)) if ordered[n]["answer"].get("event") or novelty(ordered, n) >= 0.5]
    first, last = ordered[0]["start"], ordered[-1]["end"]
    width = (last-first)/limit or 1.0
    stretch = lambda n: min(limit-1, int((ordered[n]["start"]-first)//width))
    middle = lambda n: abs(ordered[n]["start"]+(ordered[n]["end"]-ordered[n]["start"])/2-(first+(stretch(n)+0.5)*width))
    picked, per = [], [0]*limit
    for part in range(limit):
        inside = [n for n in eligible if stretch(n) == part]
        if inside:
            best = max(inside, key=lambda n: (score(n), -middle(n)))
            picked.append(best)
            per[part] += 1
    rest = sorted((n for n in eligible if n not in picked), key=lambda n: (per[stretch(n)], -score(n), middle(n)))
    while len(picked) < limit and rest:
        n = rest.pop(0)
        picked.append(n)
        per[stretch(n)] += 1
        rest.sort(key=lambda m: (per[stretch(m)], -score(m), middle(m)))
    return [ordered[n] for n in sorted(picked)]


def verify(source, record, ask, frames=5, margin=2.0, duration=None):
    """Stage 2 for one nominated window: each frame asked the state question and its opposite, separately."""
    start, end = max(0.0, record["start"]-margin), record["end"]+margin
    if duration:
        end = min(end, duration-0.05)
    times = [round(start+(i+0.5)*(end-start)/frames, 3) for i in range(frames)]
    question, opposite = record["answer"]["stateQuestion"], record["answer"]["oppositeQuestion"]
    states, usage = [], []
    for t in times:
        image = base64.b64encode(jpeg(frame_at(source, t))).decode()
        a, u1 = ask(VERIFY_SYSTEM, question, VERIFY_SCHEMA, [image])
        b, u2 = ask(VERIFY_SYSTEM, opposite, VERIFY_SCHEMA, [image])
        usage += [u1, u2]
        pair = (a.get("answer"), b.get("answer"))
        states.append(dict(t=t, answers=pair, state="after" if pair == ("yes", "no") else "before" if pair == ("no", "yes") else "unclear"))
    first_after = next((n for n, s in enumerate(states) if s["state"] == "after" and any(p["state"] == "before" for p in states[:n])), None)
    return dict(times=times, states=states, confirmed=first_after is not None,
                eventSeconds=states[first_after]["t"] if first_after is not None else None,
                lastBeforeSeconds=max((s["t"] for s in states[:first_after] if s["state"] == "before"), default=None) if first_after is not None else None,
                usage=usage)


def to_evidence(records, checks, model, duration, minimum=15, maximum=60):
    """Frames, observations and speech-independent candidates as `engine.evidence` items."""
    items, candidates = [], []
    for record in records:
        frames = [evidence.frame(t) for t in record["frames"]]
        items += frames
        a = record["answer"]
        items.append(evidence.visual(frames, a.get("event") or a.get("activity") or "activity", a.get("change"), "survey", model,
                                     start=record["start"], end=record["end"], detail=dict(activity=a.get("activity"), interest=a.get("interest"))))
    for record, check in checks:
        if not check["confirmed"]:
            continue
        before = evidence.frame(check["lastBeforeSeconds"])
        after = evidence.frame(check["eventSeconds"])
        observation = evidence.visual([before, after], record["answer"]["event"], "confirmed", record["answer"]["stateQuestion"], model)
        items += [before, after, observation]
        cand = evidence.candidate(before["startSeconds"], after["startSeconds"], [before["id"], after["id"], observation["id"]],
                                  record["answer"]["event"][:80], f"Seen changing between {clock(check['lastBeforeSeconds'])} and {clock(check['eventSeconds'])}",
                                  f"local-visual:{model}")
        candidates.append(dict(cand, clip=evidence.to_clip(cand, items, duration, minimum, maximum)))
    return items, candidates


def source_seconds(source, ffprobe="ffprobe"):
    out = subprocess.run([ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(source)],
                         capture_output=True, text=True, check=True).stdout
    return float(out.strip())


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", type=Path)
    parser.add_argument("--model", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--max-calls", type=int, default=240)
    parser.add_argument("--nominations", type=int, default=12)
    parser.add_argument("--keep-frames", type=Path)
    args = parser.parse_args(argv)
    from . import local_selector
    rules = dict(local_selector.settings(), model=args.model)
    verified = local_selector.verify(rules["models"], args.model)
    duration = source_seconds(args.source)
    think = False if args.model.startswith("qwen3.5") else None
    started = time.monotonic()
    with local_selector.runtime(rules) as server:
        def ask(system, user, schema, images):
            return local_selector.chat(server, args.model, system, user, schema, rules, images=images, think=think, output=300)
        windows = plan(duration, args.max_calls)
        records = survey(args.source, windows, ask, keep=args.keep_frames)
        surveyed = time.monotonic()
        picked = nominate(records, args.nominations)
        checks = [(r, verify(args.source, r, ask, duration=duration)) for r in picked]
    items, candidates = to_evidence(records, checks, args.model, duration)
    result = dict(model=args.model, digest=verified["digest"], prompts=[SURVEY_PROMPT, VERIFY_PROMPT], durationSeconds=duration,
                  windows=len(windows), seconds=dict(survey=round(surveyed-started, 1), total=round(time.monotonic()-started, 1)),
                  survey=[{k: r[k] for k in ("start", "end", "frames", "answer", "usage")} for r in records],
                  nominated=[r["start"] for r in picked], checks=[dict(start=r["start"], event=r["answer"]["event"], **c) for r, c in checks],
                  evidence=items, candidates=candidates)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(dict(windows=len(windows), nominated=len(picked), confirmed=len(candidates), seconds=result["seconds"])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
