"""Common evidence representation (EVD-029 foundations; experimental).

One shape for everything Clipr can point at in a source, so that a clip can rest on speech, picture or sound alike:

    {id, kind, startSeconds, endSeconds, origin, ...kind fields}

Kinds:
- `row`: a transcript row (`text`; id `row:r00012`).
- `shot`: a shot from the local shot index (`index`, `motion`, `black`; id `shot:0042`).
- `frame`: one decoded frame at an exact source time (`path`; id `frame:000123.450`).
- `visual`: an observation about one or more frames (`frames`, `label`, `answer`, `question`; id `visual:<label>:<start>-<end>`).
- `audio`: an audio-event classification over an interval (`label`, `score`; id `audio:<label>:<start>-<end>`).

`origin` records who produced the item: `transcript`, `rule` or `local-model:<model>`. Nothing produced by a model is
marked as reviewed; `reviewed` stays False until a person confirms it (EVD-028). Ids are derived from the source times
and labels alone, so the same input always yields the same id. Times are source seconds rounded to the millisecond.

A candidate is a source interval with the evidence ids that support it. It does not need a transcript row: a silent
visual moment is a candidate made of `visual` and `audio` items. `to_clip` turns a candidate into the plain range Studio
already accepts for manual clips, so editing, validation and export are reused unchanged and no caption is invented.
"""
import re

KINDS = ("row", "shot", "frame", "visual", "audio")
LABEL = re.compile(r"[^a-z0-9]+")


def ms(seconds):
    return round(float(seconds)*1000)


def stamp(seconds):
    return f"{ms(seconds)/1000:010.3f}"


def slug(text):
    return LABEL.sub("-", str(text).lower()).strip("-")[:40] or "item"


def item(kind, start, end, origin, ident=None, **fields):
    if kind not in KINDS:
        raise ValueError(f"Unknown evidence kind: {kind}")
    start, end = ms(start)/1000, ms(end)/1000
    if start < 0 or end < start:
        raise ValueError(f"Evidence times out of order: {start}–{end}")
    if kind == "frame":
        ident = ident or f"frame:{stamp(start)}"
    elif kind in ("visual", "audio"):
        ident = ident or f"{kind}:{slug(fields.get('label'))}:{stamp(start)}-{stamp(end)}"
    if not ident:
        raise ValueError("Evidence needs an id")
    return dict(id=ident, kind=kind, startSeconds=start, endSeconds=end, origin=origin, reviewed=False, **fields)


def from_rows(row_list):
    return [item("row", row["start"], row["end"], "transcript", f"row:{row['id']}", text=row["text"], row=row["id"]) for row in row_list]


def from_shots(index):
    return [item("shot", shot["startSeconds"], shot["endSeconds"], "rule", f"shot:{shot['index']:04d}", index=shot["index"],
                 motion=shot.get("motion"), black=shot.get("black", False)) for shot in index.get("shots", [])]


def frame(seconds, path=None, shot=None):
    return item("frame", seconds, seconds, "rule", path=str(path) if path else None, shot=shot)


def visual(frames, label, answer, question, model, start=None, end=None, detail=None):
    """An observation about frames. `frames` are frame items or ids; times default to their span."""
    times = [f["startSeconds"] for f in frames if isinstance(f, dict)]
    ids = [f["id"] if isinstance(f, dict) else f for f in frames]
    start = min(times) if start is None else start
    end = max(times) if end is None else end
    return item("visual", start, end, f"local-model:{model}", frames=ids, label=label, answer=answer, question=question, detail=detail)


def audio(label, start, end, score, model, classIndex=None):
    return item("audio", start, end, f"local-model:{model}", label=label, score=round(float(score), 4), classIndex=classIndex)


def index(items):
    """Evidence by id; refuses duplicate ids that disagree."""
    found = {}
    for entry in items:
        if entry["id"] in found and found[entry["id"]] != entry:
            raise ValueError(f"Two different evidence items share the id {entry['id']}")
        found[entry["id"]] = entry
    return found


def candidate(start, end, evidence_ids, title, rationale, origin, kind="visual"):
    start, end = ms(start)/1000, ms(end)/1000
    return dict(id=f"candidate:{kind}:{stamp(start)}-{stamp(end)}", kind=kind, startSeconds=start, endSeconds=end,
                evidence=list(evidence_ids), title=title, rationale=rationale, origin=origin)


def validate(cand, evidence, duration):
    """Problems with a candidate: unknown evidence, times outside the source, or evidence outside the candidate."""
    problems = []
    if not 0 <= cand["startSeconds"] < cand["endSeconds"] <= duration+0.001:
        problems.append(f"interval {cand['startSeconds']}–{cand['endSeconds']} is outside the source (0–{duration})")
    known = index(evidence)
    if not cand["evidence"]:
        problems.append("no evidence")
    for ident in cand["evidence"]:
        entry = known.get(ident)
        if entry is None:
            problems.append(f"unknown evidence {ident}")
        elif entry["endSeconds"] < cand["startSeconds"]-0.001 or entry["startSeconds"] > cand["endSeconds"]+0.001:
            problems.append(f"evidence {ident} lies outside the candidate")
    return problems


def around(start, end, duration, minimum, maximum, lead=0.5):
    """A clip interval around an event: the event plus lead-in, grown evenly to `minimum`, never past `maximum` or the source."""
    start, end = max(0.0, start-lead), min(duration, end+lead)
    if end-start > maximum:
        end = start+maximum
    short = minimum-(end-start)
    if short > 0:
        before = min(start, short*0.6)
        start -= before
        end = min(duration, end+short-before)
        if end-start < minimum:
            start = max(0.0, end-minimum)
    return round(start, 3), round(end, 3)


def to_clip(cand, evidence, duration, minimum=15, maximum=60):
    """The candidate as the plain range Studio accepts (`record_candidates`), with its evidence attached. No captions."""
    problems = validate(cand, evidence, duration)
    if problems:
        raise ValueError("; ".join(problems))
    start, end = around(cand["startSeconds"], cand["endSeconds"], duration, minimum, maximum)
    known = index(evidence)
    return dict(startSeconds=start, endSeconds=end, title=cand["title"], rationale=cand["rationale"], generationOrigin="local-evidence",
                selectionSource=cand["origin"], evidence=[{k: known[i][k] for k in ("id", "kind", "startSeconds", "endSeconds", "origin", "reviewed")}
                                                          | {k: known[i][k] for k in ("label", "answer", "score") if k in known[i]}
                                                          for i in cand["evidence"]],
                eventSeconds=[cand["startSeconds"], cand["endSeconds"]], transcriptRows=None)
