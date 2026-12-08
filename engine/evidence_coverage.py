"""Evidence coverage: which indexed source intervals have reported evidence, and which do not.

Coverage means that an observation was reported for an interval. It does not mean the observation
is true, and an uncovered interval is not an interesting one. Nothing here contacts a provider,
changes a timestamp or feeds analysis, planning or rendering.
"""
import argparse
import json
import re
import sqlite3
import time
from bisect import bisect_left, bisect_right
from contextlib import closing
from fractions import Fraction
from pathlib import Path
from statistics import median

from . import shot_index
from .clock_timestamps import clock_diagnosis
from .observation_contract import MODALITIES, ORIGINS, TIMING
from .routing import digest, state_dir

VERSION = "evidence-coverage-v1"
SETTINGS = dict(
    coveredFraction=0.6,          # share of a shot that credible observations must overlap
    broadObservationShots=3,      # an observation touching this many shots is too broad to trust per shot
    sectionMinimum=0.5,           # covered share below which an opening, middle or closing third is flagged
    shortShotSeconds=2.0,         # uncovered shots this short are listed as possibly overlooked
    durationTolerance=0.75,       # report vs index source length: YouTube rounds to whole seconds (958.0 for a 957.498 s file)
    ambiguousClockIsUncertain=True,
    targetMaximumSeconds=20.0,    # longest single verification window
    targetMinimumSeconds=1.0,
    budgetTargets=6,
    budgetSeconds=90.0,
)
CLASSES = ("no-reported-evidence", "partially-covered", "covered-by-reported-evidence",
           "uncertain-or-disputed", "independently-corroborated")
CANDIDATE_MODALITIES = {"visual": "picture", "speech": "speech", "audioEvent": "sound"}
REJECTED_CLIP = re.compile(r"Clip (-?[0-9.]+)\D+?(-?[0-9.]+) s: (.*)")
MAX_ITEMS = 2000


def number(value):
    return value if type(value) in (int, float) and value == value and abs(value) != float("inf") else None


def interval(item):
    start, end = number(item.get("startSeconds")), number(item.get("endSeconds"))
    return (start, end) if start is not None and end is not None else None


def collect(report):
    """Read evidence, disputed claims and candidate intervals from a saved analysis report."""
    video, duration = report.get("videoId"), number(report.get("sourceDurationSeconds"))
    if not isinstance(video, str) or not duration or duration <= 0:
        raise ValueError("The report names no source or duration")
    observations, disputed, candidates, selected = [], [], [], []

    def dispute(span, reason, origin):
        if len(disputed) < MAX_ITEMS:
            disputed.append(dict(startSeconds=span[0], endSeconds=span[1], reason=reason, source=origin))

    for row in report.get("timedObservations") or []:
        span = interval(row) if isinstance(row, dict) else None
        valid = (span and 0 <= span[0] < span[1] <= duration and row.get("videoId") == video
                 and row.get("modality") in MODALITIES and row.get("timing") in TIMING and row.get("origin") in ORIGINS
                 and isinstance(row.get("id"), str))
        if not valid:
            if span:
                dispute(span, "invalid-saved-observation", "timedObservations")
            continue
        observations.append(dict(id=row["id"], startSeconds=span[0], endSeconds=span[1], modality=row["modality"],
                                 timing=row["timing"], origin=row["origin"], kind=row.get("kind"), level="observation"))
    for record in report.get("editorialEvidence") or []:
        span = interval(record) if isinstance(record, dict) else None
        if (span and 0 <= span[0] < span[1] <= duration and record.get("videoId") == video
                and record.get("modality") in MODALITIES and record.get("origin") in ORIGINS):
            observations.append(dict(id="reviewed-"+digest([span, record["modality"], record.get("event")])[:14],
                                     startSeconds=span[0], endSeconds=span[1], modality=record["modality"],
                                     timing="approximate", origin=record["origin"], kind=record.get("event"), level="observation"))
    accepted = set()
    for clip in report.get("clips") or []:
        cuts = clip.get("segments") or [clip] if isinstance(clip, dict) else []
        for cut in cuts:
            span = interval(cut)
            if not span or not 0 <= span[0] < span[1] <= duration:
                continue
            accepted.add(span)
            candidates.append(span)
            evidence = clip.get("multimodalEvidence")
            for name, modality in CANDIDATE_MODALITIES.items():
                if isinstance(evidence, dict) and isinstance(evidence.get(name), str) and evidence[name].strip():
                    # A description attached to a whole candidate has no location of its own.
                    observations.append(dict(id="candidate-"+digest([span, modality])[:14], startSeconds=span[0],
                                             endSeconds=span[1], modality=modality, timing="uncertain", origin="model",
                                             kind=None, level="candidate-claim"))
    for story in report.get("stories") or []:
        for cut in story.get("segments") or [] if isinstance(story, dict) else []:
            span = interval(cut) if isinstance(cut, dict) else None
            if span and 0 <= span[0] < span[1] <= duration:
                candidates.append(span)
                accepted.add(span)
    timeline = report.get("directorTimeline")
    for clip in timeline.get("clips") or [] if isinstance(timeline, dict) else []:
        for cut in clip.get("segments") or [clip] if isinstance(clip, dict) else []:
            span = interval(cut)
            if span and 0 <= span[0] < span[1] <= duration:
                selected.append(span)
    proposed = (report.get("evidenceCoverage") or {}).get("providerCandidates") or {}
    seen = set()
    for clip in proposed.get("clips") or []:
        span = interval(clip) if isinstance(clip, dict) else None
        if span and span not in accepted and span not in seen:
            seen.add(span)
            dispute(span, "rejected-candidate", "providerCandidates")
    for attempt in report.get("attempts") or []:
        if not isinstance(attempt, dict):
            continue
        for reason in attempt.get("rejectionReasons") or []:
            match = REJECTED_CLIP.fullmatch(reason) if isinstance(reason, str) else None
            if match:
                span = (float(match[1]), float(match[2]))
                if span not in seen and span not in accepted:
                    seen.add(span)
                    dispute(span, "rejected-candidate", "rejectionReasons")
        rows = ((attempt.get("observationReplay") or {}).get("payload") or {}).get("rows") or []
        issues = (attempt.get("timedObservationDiagnostics") or {}).get("issues") or []
        for row_number in sorted({issue.get("row") for issue in issues if isinstance(issue, dict) and issue.get("row")}):
            row = rows[row_number-1] if row_number <= len(rows) and isinstance(rows[row_number-1], dict) else {}
            span = interval(row)
            reasons = sorted({issue["reason"] for issue in issues if issue.get("row") == row_number})
            if span:
                dispute(span, "rejected-observation:"+",".join(reasons), "timedObservationDiagnostics")
    return dict(videoId=video, durationSeconds=duration, revision=report.get("sourceVersion"),
                observations=observations[:MAX_ITEMS], disputed=disputed, candidates=sorted(set(candidates)),
                selected=sorted(set(selected)))


def union(spans):
    merged = []
    for start, end in sorted(spans):
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return merged


def overlap(spans, start, end):
    return sum(max(0.0, min(end, b)-max(start, a)) for a, b in union(spans))


def compatible(index, evidence, settings):
    """Name every reason the two inputs cannot be combined. An empty list means they can."""
    source, problems = index.get("source", {}), []
    if index.get("version") != shot_index.VERSION or not index.get("summary", {}).get("complete"):
        problems.append("shot-index-incomplete-or-unsupported")
    if source.get("videoId") != evidence["videoId"]:
        problems.append("source-mismatch")
    if source.get("revision") != evidence["revision"]:
        problems.append("revision-mismatch")
    length = source.get("stream", {}).get("containerSeconds")
    if length is None or abs(length-evidence["durationSeconds"]) > settings["durationTolerance"]:
        problems.append("duration-mismatch")
    return problems


def fingerprints(index, evidence, settings):
    source = index["source"]
    return dict(version=VERSION, shotIndex=digest([source.get("sha256"), source.get("bytes"), source.get("videoId"),
                                                    source.get("revision"), index.get("settingsDigest")]),
                evidence=digest(evidence), settings=digest(sorted(settings.items())))


def build(index, report, settings=None):
    """Combine one shot index with one saved report. Deterministic, and it alters neither input."""
    settings = dict(SETTINGS, **(settings or {}))
    evidence = collect(report)
    problems = compatible(index, evidence, settings)
    if problems:
        raise ValueError("Incompatible inputs: "+", ".join(problems))
    duration, observations = evidence["durationSeconds"], evidence["observations"]
    shots = index["shots"]
    grades = {item["seconds"]: item["confidence"] for item in index["boundaries"]}
    starts = [shot["startSeconds"] for shot in shots]
    for item in observations:
        first = max(0, bisect_right(starts, item["startSeconds"])-1)
        touched = [shot["index"] for shot in shots[first:] if shot["startSeconds"] < item["endSeconds"]
                   and shot["endSeconds"] > item["startSeconds"]]
        item["shots"] = len(touched)
        item["broad"] = len(touched) >= settings["broadObservationShots"]
        labels = [clock_diagnosis(item[key], duration) for key in ("startSeconds", "endSeconds")]
        item["ambiguousClockDigits"] = "ambiguous-clock-digits" in labels
    for claim in evidence["disputed"]:
        labels = [clock_diagnosis(claim[key], duration) for key in ("startSeconds", "endSeconds")]
        claim["clockLabels"] = labels
        # True only when every endpoint beyond the source has a clock reading inside it. A label, never a correction.
        beyond = [label for label in labels if label.startswith("outside-source")]
        claim["clockDigitsFit"] = bool(beyond) and all(label.endswith("clock-digits-fit") for label in beyond)
        claim["insideSource"] = [0 <= claim[key] <= duration for key in ("startSeconds", "endSeconds")]
    ambiguous_candidates = [span for span in evidence["candidates"]
                            if "ambiguous-clock-digits" in (clock_diagnosis(span[0], duration), clock_diagnosis(span[1], duration))]
    rows = []
    for shot in shots:
        start, end = shot["startSeconds"], shot["endSeconds"]
        length = end-start
        here = [item for item in observations if item["startSeconds"] < end and item["endSeconds"] > start]
        weak = lambda item: (item["timing"] == "uncertain" or item["broad"] or item["level"] != "observation"
                             or settings["ambiguousClockIsUncertain"] and item["ambiguousClockDigits"])
        reviewed = [item for item in here if item["origin"] != "model"]
        credible = [item for item in here if item["origin"] == "model" and not weak(item)]
        spans = lambda items: [(item["startSeconds"], item["endSeconds"]) for item in items]
        claims = [claim for claim in evidence["disputed"] if claim["startSeconds"] < end and claim["endSeconds"] > start
                  and claim["startSeconds"] < claim["endSeconds"]]
        doubtful_candidate = settings["ambiguousClockIsUncertain"] and overlap(ambiguous_candidates, start, end) > 0
        covered = overlap(spans(reviewed+credible), start, end)
        reasons = []
        if overlap(spans(reviewed), start, end) >= settings["coveredFraction"]*length:
            label = "independently-corroborated"
        elif claims or doubtful_candidate or (here and not credible and not reviewed):
            label = "uncertain-or-disputed"
            reasons = sorted({*(claim["reason"].split(":")[0] for claim in claims),
                              *(("ambiguous-clock-digits-candidate",) if doubtful_candidate else ()),
                              *("broad-observation" for item in here if item["broad"]),
                              *("uncertain-timing" for item in here if item["timing"] == "uncertain" and item["level"] == "observation"),
                              *("candidate-level-claim" for item in here if item["level"] != "observation"),
                              *("ambiguous-clock-digits" for item in here if item["ambiguousClockDigits"])})
        elif covered >= settings["coveredFraction"]*length:
            label = "covered-by-reported-evidence"
        elif covered > 0:
            label = "partially-covered"
        else:
            label = "no-reported-evidence"
        rows.append(dict(
            shot=shot["index"], startSeconds=start, endSeconds=end, startsWith=shot["startsWith"],
            boundaryConfidence=grades.get(start), black=shot["black"], motion=shot["motion"],
            observationIds=[item["id"] for item in here], modalities=sorted({item["modality"] for item in here}),
            provenance=sorted({item["origin"]+":"+item["level"] for item in here}),
            timing=sorted({item["timing"] for item in here}),
            overlapSeconds=round(overlap(spans(here), start, end), 6), credibleOverlapSeconds=round(covered, 6),
            inCandidate=round(overlap(evidence["candidates"], start, end), 6),
            inSelected=round(overlap(evidence["selected"], start, end), 6),
            classification=label, reasons=reasons))
    result = dict(version=VERSION, videoId=evidence["videoId"], durationSeconds=duration, settings=settings,
                  fingerprints=fingerprints(index, evidence, settings), observations=observations,
                  disputedClaims=evidence["disputed"], candidates=evidence["candidates"], selected=evidence["selected"],
                  shots=rows)
    result["gaps"] = gaps(result, index)
    result["summary"] = summary(result, index)
    result["targets"] = targets(result)
    return result


def gaps(coverage, index):
    settings, rows, duration = coverage["settings"], coverage["shots"], coverage["durationSeconds"]
    open_classes = ("no-reported-evidence", "partially-covered", "uncertain-or-disputed")
    runs = []
    for row in rows:
        if row["classification"] not in open_classes:
            continue
        if runs and runs[-1]["classification"] == row["classification"] and runs[-1]["endSeconds"] == row["startSeconds"]:
            runs[-1].update(endSeconds=row["endSeconds"], shots=[*runs[-1]["shots"], row["shot"]])
        else:
            runs.append(dict(startSeconds=row["startSeconds"], endSeconds=row["endSeconds"], shots=[row["shot"]],
                             classification=row["classification"]))
    end = index["summary"]["endSeconds"]
    sections = []
    for number_, name in enumerate(("opening", "middle", "closing")):
        start, stop = end*number_/3, end*(number_+1)/3
        credible = [(row["startSeconds"], row["endSeconds"]) for row in rows
                    if row["classification"] in ("covered-by-reported-evidence", "independently-corroborated")]
        share = overlap(credible, start, stop)/(stop-start)
        sections.append(dict(section=name, startSeconds=round(start, 6), endSeconds=round(stop, 6),
                             coveredShare=round(share, 4), insufficient=share < settings["sectionMinimum"]))
    outside = [dict(startSeconds=a, endSeconds=b) for a, b in complement(coverage["candidates"], index["summary"]["firstSeconds"], end)]
    return dict(
        intervals=runs, sections=sections, outsideCandidates=outside,
        broadObservations=[dict(id=item["id"], shots=item["shots"], startSeconds=item["startSeconds"],
                                endSeconds=item["endSeconds"]) for item in coverage["observations"] if item["broad"]],
        uncertainOnly=[row["shot"] for row in rows if row["classification"] == "uncertain-or-disputed"
                       and "rejected-candidate" not in row["reasons"] and "rejected-observation" not in row["reasons"]],
        disputedOutsideSource=[claim for claim in coverage["disputedClaims"]
                               if not all(claim["insideSource"]) or claim["startSeconds"] >= claim["endSeconds"]
                               or claim["endSeconds"] > duration],
        shortUncovered=[row["shot"] for row in rows if row["classification"] == "no-reported-evidence"
                        and not row["black"] and row["endSeconds"]-row["startSeconds"] <= settings["shortShotSeconds"]])


def complement(spans, start, end):
    result, cursor = [], start
    for a, b in union(spans):
        if a > cursor:
            result.append((cursor, min(a, end)))
        cursor = max(cursor, b)
    if cursor < end:
        result.append((cursor, end))
    return [(a, b) for a, b in result if b > a]


def summary(coverage, index):
    rows = coverage["shots"]
    start, end = index["summary"]["firstSeconds"], index["summary"]["endSeconds"]
    length = end-start
    by_class = {name: round(sum(row["endSeconds"]-row["startSeconds"] for row in rows if row["classification"] == name), 6)
                for name in CLASSES}
    by_modality = {}
    for modality in MODALITIES:
        spans = [(item["startSeconds"], item["endSeconds"]) for item in coverage["observations"]
                 if item["modality"] == modality and item["level"] == "observation"]
        by_modality[modality] = round(overlap(spans, start, end), 6)
    return dict(indexedSeconds=round(length, 6), shots=len(rows), observations=len(coverage["observations"]),
                independentObservations=sum(item["level"] == "observation" for item in coverage["observations"]),
                disputedClaims=len(coverage["disputedClaims"]), secondsByClass=by_class,
                reportedSecondsByModality=by_modality,
                candidateSeconds=round(overlap(coverage["candidates"], start, end), 6),
                selectedSeconds=round(overlap(coverage["selected"], start, end), 6))


def visual_priority(index, source):
    """Read local motion and scene measurements on the existing shot index's PTS clock."""
    known = index["source"]
    if source.stat().st_size != known["bytes"] or shot_index.fingerprint(source) != known["sha256"]:
        raise ValueError("Visual measurements require the exact local shot-index source")
    clock = Fraction(known["stream"]["timeBase"])
    measured = shot_index.measure(source, index["settings"], visual=True)
    points = measured["motionPts"]
    if (measured["decodeFailed"] or len(points) < 2 or points != measured["lagPts"]
            or measured["pts"][0] != index["shots"][0]["startPts"]
            or float(measured["pts"][-1]*clock) + 0.5 < index["summary"]["endSeconds"]):
        raise ValueError("Visual measurements do not match the complete shot index")
    # The first delta has no predecessor. Exclude cross-cut motion from the activity signal.
    times = [round(float(value*clock), 6) for value in points[1:]]
    cut_pts = [entry["pts"] for entry in index["boundaries"] if entry["kind"] == "cut"]
    motion = []
    for lo, hi, value in zip(points, points[1:], measured["motionValues"][1:]):
        cut = bisect_right(cut_pts, lo)
        motion.append(0.0 if cut < len(cut_pts) and cut_pts[cut] <= hi else value)
    activity = [min(1.0, max(0.0, (value-median(motion[max(0, i-4):i+5]))/12))
                for i, value in enumerate(motion)]
    return times, activity, measured["lagScores"][1:]


def targets(coverage, budget_targets=None, budget_seconds=None, *, visual=None):
    """Rank windows for later checking. A target is a place to look. It is never a finding.

    Selection rotates through the opening, middle and closing thirds so that late intervals keep their turn.
    """
    settings, rows = coverage["settings"], coverage["shots"]
    limit = settings["budgetTargets"] if budget_targets is None else budget_targets
    seconds = settings["budgetSeconds"] if budget_seconds is None else budget_seconds
    weight = {"no-reported-evidence": 1.0, "uncertain-or-disputed": 0.8, "partially-covered": 0.5}
    grade = {"high": 1.0, "medium": 0.8, "low": 0.6, None: 0.7}
    typical = median([row["motion"] for row in rows]) if rows else 0.0
    end = rows[-1]["endSeconds"] if rows else 0.0
    windows = []
    for row in rows:
        if row["classification"] not in weight or row["black"]:
            continue
        length = row["endSeconds"]-row["startSeconds"]
        if length < settings["targetMinimumSeconds"] and row["classification"] != "no-reported-evidence":
            continue
        last = windows[-1] if windows else None
        if (last and not last["part"] and last["endSeconds"] == row["startSeconds"] and last["classification"] == row["classification"]
                and row["endSeconds"]-last["startSeconds"] <= settings["targetMaximumSeconds"]):
            last.update(endSeconds=row["endSeconds"], shots=[*last["shots"], row["shot"]])
            last["rows"].append(row)
            continue
        # A shot longer than one window becomes consecutive windows, so no part of it is dropped.
        pieces = max(1, -int(-length//settings["targetMaximumSeconds"]))
        for piece in range(pieces):
            start = row["startSeconds"] if piece == 0 else round(row["startSeconds"]+piece*settings["targetMaximumSeconds"], 6)
            stop = row["endSeconds"] if piece == pieces-1 else round(row["startSeconds"]+(piece+1)*settings["targetMaximumSeconds"], 6)
            windows.append(dict(startSeconds=start, endSeconds=stop, shots=[row["shot"]], classification=row["classification"],
                                rows=[row], part=pieces > 1, inside=piece > 0))
    for window in windows:
        members = window.pop("rows")
        length = window["endSeconds"]-window["startSeconds"]
        activity = max(row["motion"] for row in members)
        lively = 1.0 if typical and activity >= typical else 0.7
        # The best located shot start inside the window. A window that begins mid-shot has none of its own.
        starts = [row["boundaryConfidence"] for row in members if row["startSeconds"] >= window["startSeconds"]]
        best = max(starts, key=lambda name: grade[name]) if starts else None
        boundary = grade[best]
        inside = window.pop("inside")
        outside = all(row["inCandidate"] == 0 for row in members)
        score = weight[window["classification"]]*lively*boundary*(1.0 if outside else 0.9)
        middle = (window["startSeconds"]+window["endSeconds"])/2
        reasons = [window["classification"], "inside-a-long-shot" if inside else "best-boundary-"+(best or "source-start-or-unknown"),
                   "activity-at-or-above-typical" if lively == 1.0 else "low-activity",
                   "outside-every-candidate" if outside else "inside-a-candidate",
                   *sorted({reason for row in members for reason in row["reasons"]})]
        if window.pop("part"):
            reasons.append("part-of-a-long-shot")
        if length <= settings["shortShotSeconds"]:
            reasons.append("short-shot")
        window.update(seconds=round(length, 6), score=round(score, 4), reasons=reasons,
                      section=("opening", "middle", "closing")[min(2, int(3*middle/end))] if end else "opening")
        if visual is not None:
            times, motion, scene = visual
            lo, hi = bisect_left(times, window["startSeconds"]), bisect_left(times, window["endSeconds"])
            activity = max(motion[lo:hi], default=0.0)
            change = min(1.0, max(scene[lo:hi], default=0.0))
            covered = sum(row["credibleOverlapSeconds"]*overlap([(row["startSeconds"], row["endSeconds"])],
                          window["startSeconds"], window["endSeconds"])/(row["endSeconds"]-row["startSeconds"])
                          for row in members)
            gap = max(0.0, 1-covered/length)
            window.update(score=round(0.52*gap+0.22*weight[window["classification"]]+0.10*boundary
                                      +0.09*activity+0.07*change, 4),
                          visualSignals=dict(gap=round(gap, 4), motion=round(activity, 4), sceneChange=round(change, 4)))
            reasons.append("local-visual-priority")
    ranked = {name: sorted((item for item in windows if item["section"] == name),
                           key=lambda item: (-item["score"], -item["seconds"], item["startSeconds"]))
              for name in ("closing", "middle", "opening")}
    chosen, used = [], 0.0
    if visual is not None and limit:
        # Reserve the latest uncovered window. With four or more slots, also keep its recent lead-in.
        closing = sorted(ranked["closing"], key=lambda item: item["endSeconds"], reverse=True)
        for reason in ("reserved-late-coverage", "reserved-late-lead-in")[:2 if limit >= 4 else 1]:
            late = next((item for item in closing if used+item["seconds"] <= seconds), None)
            if late is None:
                break
            chosen.append(late)
            closing.remove(late)
            ranked["closing"].remove(late)
            used += late["seconds"]
            late["reasons"].append(reason)
    order = ("middle", "opening", "closing") if chosen else ("closing", "middle", "opening")
    while len(chosen) < limit and any(ranked.values()):
        progressed = False
        for name in order:
            while ranked[name] and len(chosen) < limit:
                item = ranked[name].pop(0)
                if used+item["seconds"] <= seconds+1e-9:
                    chosen.append(item)
                    used += item["seconds"]
                    progressed = True
                    break
        if not progressed:
            break
    chosen.sort(key=lambda item: item["startSeconds"])
    for order, item in enumerate(chosen, 1):
        item["order"] = order
    return dict(windows=chosen, totalSeconds=round(used, 6), considered=len(windows),
                consideredSeconds=round(sum(item["seconds"] for item in windows), 6),
                budget=dict(targets=limit, seconds=seconds))


def open_cache(path=None):
    db = sqlite3.connect(path or state_dir()/"evidence-coverage.sqlite3", timeout=30)
    db.execute("CREATE TABLE IF NOT EXISTS coverage(key TEXT PRIMARY KEY, video TEXT, created REAL, value TEXT)")
    return db


def load(index, report, settings=None, cache=None, refresh=False):
    """Reuse a saved map when the shot index, the evidence and the settings all match."""
    chosen = dict(SETTINGS, **(settings or {}))
    evidence = collect(report)
    problems = compatible(index, evidence, chosen)
    if problems:
        raise ValueError("Incompatible inputs: "+", ".join(problems))
    key = digest(fingerprints(index, evidence, chosen))
    with closing(open_cache(cache)) as db:
        row = None if refresh else db.execute("SELECT value FROM coverage WHERE key=?", (key,)).fetchone()
        if row:
            return dict(json.loads(row[0]), cache=dict(status="hit", reason="compatible-map"))
        known = db.execute("SELECT count(*) FROM coverage WHERE video=?", (evidence["videoId"],)).fetchone()[0]
        value = build(index, report, settings)
        with db:
            db.execute("INSERT OR REPLACE INTO coverage VALUES(?,?,?,?)",
                       (key, evidence["videoId"], time.time(), json.dumps(value, separators=(",", ":"))))
            db.execute("DELETE FROM coverage WHERE key NOT IN (SELECT key FROM coverage ORDER BY created DESC LIMIT 500)")
    return dict(value, cache=dict(status="miss", reason="refresh-requested" if refresh else "inputs-changed" if known else "no-map"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("index", type=Path, help="Shot index JSON written by engine.shot_index --output")
    parser.add_argument("report", type=Path, help="Saved analysis report")
    parser.add_argument("--visual-source", type=Path, help="Opt in to local visual priority with the exact indexed media")
    parser.add_argument("--target-count", type=int, choices=range(1, 7))
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        index = json.loads(args.index.read_text(encoding="utf-8-sig"))
        coverage = build(index, json.loads(args.report.read_text(encoding="utf-8-sig")))
        if args.visual_source or args.target_count:
            visual = visual_priority(index, args.visual_source) if args.visual_source else None
            coverage["targets"] = targets(coverage, args.target_count, visual=visual)
    except (OSError, ValueError) as exc:
        raise SystemExit(f"clipr: {exc}")
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(coverage, indent=2), encoding="utf-8")
    print(json.dumps(dict(summary=coverage["summary"], sections=coverage["gaps"]["sections"],
                          targets=[[item["startSeconds"], item["endSeconds"], item["score"], item["reasons"]]
                                   for item in coverage["targets"]["windows"]])))


if __name__ == "__main__":
    main()
