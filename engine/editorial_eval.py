"""Reproducible editorial evaluation against the owner's own judgements (Sprint 36, EVL-025). Evaluation only.

Builds one labelled set from what the owner has actually said about clips:
  * blind rating sheets (worth posting 1-5, first three seconds 1-5, understood alone, finished thought), and
  * approve / reject decisions (with rejection reasons) saved through normal Studio use.
Human judgements are copied verbatim and never mixed with model readings. Every item is tagged with its population
(owner project or development check) and its split. Today every item is **development**: each clip was seen while the
editorial rules were being built, so nothing here is a held-out result. A scorer is a function item -> number (higher
means "better clip"); `evaluate` reports rank agreement with each human label, with n and a bootstrap interval, next
to trivial baselines so noise is visible.

The Studio database is opened read-only (`mode=ro`). Output goes outside Git (storage/validation/...).

    python -m engine.editorial_eval build  --output storage/validation/sprint36/dataset.json
    python -m engine.editorial_eval score  --dataset storage/validation/sprint36/dataset.json [--readings file.json ...]
"""
from __future__ import annotations

import argparse
import json
import math
import random
import re
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SHEETS = (ROOT/"storage/validation/sprint22/owner-ratings-sprint21-blind.json",
          ROOT/"storage/validation/sprint22/owner-ratings-sprint22-blind.json")
SHEET_TRANSCRIPT = ROOT/"storage/validation/sprint21/transcript.json"   # the transcript the blind clips were cut from
SHEET_VIDEO = "mH5PRZIwJ_I"
DATABASE = ROOT/"storage/studio/studio.sqlite3"
JOBS = ROOT/"storage/studio/jobs"
DEVELOPMENT = re.compile(r"^\[(?:Sprint \d+|Internal evaluation|Dev|Development|Check|Test)\b", re.I)
OPENING_SECONDS = 10.0


# ---- dataset ----------------------------------------------------------------------------------------------------

def segments_between(segments, start, end):
    return [s for s in segments if float(s["end"]) > start and float(s["start"]) < end]


def text_between(segments, start, end):
    return " ".join(str(s.get("text", "")).strip() for s in segments_between(segments, start, end)).strip()


def _transcript_for(db, project):
    language = json.loads(project["config"])["language"]
    for job in db.execute("SELECT id,payload FROM jobs WHERE project=? AND kind='transcript-highlights' AND state='completed'"
                          " ORDER BY created DESC LIMIT 20", (project["id"],)):
        payload = json.loads(job["payload"])
        if (payload.get("source"), payload.get("subtitles")) != (project["source"], project["subtitles"]):
            continue
        if (payload.get("config") or {}).get("language", language) != language:
            continue
        path = JOBS/job["id"]/"transcript.json"
        if path.is_file():
            return json.loads(path.read_text(encoding="utf-8"))
    return None


def _item(**fields):
    start, end, segments = fields.pop("start"), fields.pop("end"), fields.pop("segments")
    return dict(fields, startSeconds=round(start, 3), endSeconds=round(end, 3), seconds=round(end-start, 3),
                opening=text_between(segments, start, start+OPENING_SECONDS), text=text_between(segments, start, end),
                before=text_between(segments, max(0.0, start-15), start), after=text_between(segments, end, end+10))


def build(sheets=SHEETS, database=DATABASE):
    items = []
    sheet_segments = json.loads(SHEET_TRANSCRIPT.read_text(encoding="utf-8"))["segments"]
    for sheet in sheets:
        data = json.loads(Path(sheet).read_text(encoding="utf-8"))
        for clip in data["clips"]:
            r = clip["ratings"]
            items.append(_item(id=f"{Path(sheet).stem}#{clip['number']}", video=SHEET_VIDEO, language="ml",
                               population="owner-blind-review", split="development", origin=Path(sheet).name,
                               start=float(clip["startSeconds"]), end=float(clip["endSeconds"]), segments=sheet_segments,
                               human=dict(worth=r.get("worthPosting"), hook=r.get("firstThreeSeconds"),
                                          understood=_yes(r.get("understoodAlone")), finished=_yes(r.get("finishedThought")),
                                          note=clip.get("notes") or "")))
    db = sqlite3.connect(f"file:{database}?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    reasons = {}
    for row in db.execute("SELECT * FROM clip_feedback"):
        reasons[row["clip"]] = {k: row[k] for k in row.keys() if k != "clip"}
    for project in db.execute("SELECT * FROM projects"):
        decided = db.execute("SELECT * FROM clips WHERE project=? AND decision IN ('approved','rejected')",
                             (project["id"],)).fetchall()
        if not decided:
            continue
        transcript = _transcript_for(db, project)
        segments = transcript["segments"] if transcript else []
        for clip in decided:
            edit = json.loads(clip["edit"] or "{}")
            candidate = json.loads(clip["candidate"] or "{}")
            start, end = _bounds(edit) or _bounds(candidate) or (0.0, 0.0)
            items.append(_item(id=f"clip:{clip['id'][:12]}", video=project["video"],
                               language=json.loads(project["config"])["language"],
                               population="development-check" if DEVELOPMENT.match(project["title"] or "") else "owner-project",
                               split="development", origin=f"project:{project['id'][:8]}",
                               selection=(candidate.get("selectionSource") or ("gemini" if candidate.get("rationale") else "unknown")),
                               start=start, end=end, segments=segments,
                               human=dict(decision=clip["decision"], feedback=reasons.get(clip["id"]))))
    db.close()
    return dict(version="editorial-eval-v1", note="Human judgements copied verbatim; every item is development data "
                "(seen while the rules were built). Not a held-out evaluation.", openingSeconds=OPENING_SECONDS, items=items)


def _bounds(document):
    """Start and end of a saved clip: flat bounds, or the span of its timeline segments (version 2 and 3 edits)."""
    segments = document.get("segments")
    if isinstance(segments, list) and segments and all(isinstance(s, dict) for s in segments):
        return (min(float(s["startSeconds"]) for s in segments), max(float(s["endSeconds"]) for s in segments))
    if document.get("startSeconds") not in (None, "") and document.get("endSeconds") not in (None, ""):
        return float(document["startSeconds"]), float(document["endSeconds"])
    return None


def _yes(value):
    return {"yes": 1, "no": 0}.get(str(value).strip().lower()) if value not in (None, "") else None


# ---- metrics ----------------------------------------------------------------------------------------------------

def _ranks(values):
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0]*len(values)
    i = 0
    while i < len(order):
        j = i
        while j+1 < len(order) and values[order[j+1]] == values[order[i]]:
            j += 1
        for k in range(i, j+1):
            ranks[order[k]] = (i+j)/2+1
        i = j+1
    return ranks


def spearman(x, y):
    if len(x) < 3:
        return None
    rx, ry = _ranks(x), _ranks(y)
    mx, my = sum(rx)/len(rx), sum(ry)/len(ry)
    sx = math.sqrt(sum((a-mx)**2 for a in rx))
    sy = math.sqrt(sum((b-my)**2 for b in ry))
    return None if not sx or not sy else sum((a-mx)*(b-my) for a, b in zip(rx, ry))/(sx*sy)


def auc(scores, labels):
    """Probability that a positive item outscores a negative one (ties count half)."""
    pos = [s for s, l in zip(scores, labels) if l]
    neg = [s for s, l in zip(scores, labels) if not l]
    if not pos or not neg:
        return None
    return sum((p > n)+0.5*(p == n) for p in pos for n in neg)/(len(pos)*len(neg))


def bootstrap(metric, x, y, rounds=2000, seed=7):
    rng = random.Random(seed)
    values = []
    for _ in range(rounds):
        pick = [rng.randrange(len(x)) for _ in x]
        value = metric([x[i] for i in pick], [y[i] for i in pick])
        if value is not None:
            values.append(value)
    if len(values) < rounds/2:
        return None
    values.sort()
    return [round(values[int(0.025*len(values))], 3), round(values[int(0.975*len(values))-1], 3)]


LABELS = (("hook", "spearman"), ("worth", "spearman"), ("understood", "auc"), ("finished", "auc"), ("decision", "auc"))


def evaluate(items, scorer):
    """Agreement of one scorer with each human label. Items the scorer returns None for are left out (and counted)."""
    out = {}
    for label, kind in LABELS:
        pairs = []
        for item in items:
            human = item["human"].get(label)
            if label == "decision" and human is not None:
                human = 1 if human == "approved" else 0
            if human is None:
                continue
            score = scorer(item)
            if score is not None:
                pairs.append((score, human))
        if not pairs:
            continue
        x, y = [p[0] for p in pairs], [p[1] for p in pairs]
        metric = spearman if kind == "spearman" else auc
        value = metric(x, y)
        out[label] = dict(metric=kind, n=len(pairs), positives=sum(y) if kind == "auc" else None,
                          value=None if value is None else round(value, 3), interval95=bootstrap(metric, x, y))
    return out


# ---- baselines --------------------------------------------------------------------------------------------------

def _rule_opening(item):
    """The rule route's opening reading (engine.local_discovery.opening, EDT-026) on the clip's first phrases."""
    from . import local_discovery as ld
    segments = [dict(s, start=float(s["start"]), end=float(s["end"])) for s in [*_split(item)]]
    if not segments:
        return None
    try:
        items = ld.phrases(dict(segments=segments))
    except Exception:                                   # noqa: BLE001 - a reading that fails is left out, not guessed
        return None
    return ld.opening(items, 0, None)[0] if items else None


def _split(item):
    # The rule reader needs timed rows; one row holding the opening text is enough for its word cues.
    if not item["opening"]:
        return []
    return [dict(start=item["startSeconds"], end=item["startSeconds"]+OPENING_SECONDS, text=item["opening"])]


BASELINES = {
    "length (longer first)": lambda item: item["seconds"],
    "position (earlier first)": lambda item: -item["startSeconds"],
    "rule opening (EDT-026)": _rule_opening,
}


def consistency(items, tolerance=1.0):
    """Clips with the same bounds (within `tolerance` s) on the same video that were decided more than once.

    On Paalukachal, the Sprint 18 acceptance check and the owner's own project hold eight such pairs; the decisions agree
    on 3 of 8. Development-check decisions were functional acceptance, not editorial judgement, so they are left out of
    the editorial labels by default."""
    decided = [i for i in items if i["human"].get("decision")]
    pairs = []
    for a_index, a in enumerate(decided):
        for b in decided[a_index+1:]:
            if (a["video"] == b["video"] and abs(a["startSeconds"]-b["startSeconds"]) <= tolerance
                    and abs(a["endSeconds"]-b["endSeconds"]) <= tolerance):
                pairs.append(dict(a=a["id"], b=b["id"], populations=[a["population"], b["population"]],
                                  decisions=[a["human"]["decision"], b["human"]["decision"]],
                                  agree=a["human"]["decision"] == b["human"]["decision"]))
    return dict(pairs=len(pairs), agree=sum(p["agree"] for p in pairs), details=pairs)


def report(dataset, readings=(), include_development=False):
    every = dataset["items"]
    items = [i for i in every if include_development or i["population"] != "development-check"]
    scorers = dict(BASELINES)
    for path in readings:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        for field in data["fields"]:
            values = {r["id"]: r.get(field) for r in data["readings"]}
            scorers[f"{data['label']} · {field}"] = (lambda v: lambda item: v.get(item["id"]))(values)
    groups = {"all": items}
    for language in sorted({i["language"] for i in items}):
        groups[f"language={language}"] = [i for i in items if i["language"] == language]
    counts = dict(items=len(items), byPopulation={p: sum(i["population"] == p for i in items)
                                                  for p in sorted({i["population"] for i in items})},
                  byLanguage={l: sum(i["language"] == l for i in items) for l in sorted({i["language"] for i in items})},
                  approved=sum(i["human"].get("decision") == "approved" for i in items),
                  rejected=sum(i["human"].get("decision") == "rejected" for i in items),
                  rated=sum(i["human"].get("worth") is not None for i in items),
                  heldOut=sum(i["split"] != "development" for i in items))
    counts["excludedDevelopmentChecks"] = len(every)-len(items)
    return dict(version="editorial-eval-v1", counts=counts, consistency=consistency(every),
                note="Development data only; rank agreement with small n. Intervals are bootstrap 95 %.",
                results={name: {g: evaluate(members, scorer) for g, members in groups.items()} for name, scorer in scorers.items()})


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    b = sub.add_parser("build")
    b.add_argument("--output", type=Path, required=True)
    s = sub.add_parser("score")
    s.add_argument("--dataset", type=Path, required=True)
    s.add_argument("--readings", type=Path, nargs="*", default=())
    s.add_argument("--output", type=Path)
    s.add_argument("--include-development", action="store_true", help="count development-check decisions as labels")
    args = parser.parse_args(argv)
    if args.command == "build":
        data = build()
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        print(json.dumps({k: v for k, v in report(data)["counts"].items()}, ensure_ascii=False))
    else:
        result = report(json.loads(args.dataset.read_text(encoding="utf-8")), args.readings, args.include_development)
        text = json.dumps(result, ensure_ascii=False, indent=1)
        if args.output:
            args.output.write_text(text, encoding="utf-8")
        print(text)


if __name__ == "__main__":
    main()
