"""Editorial feedback from normal Studio use, summarised per selection method (EVD-035, EDT-033 follow-up).

Read-only: the Studio database is opened with `mode=ro`, so nothing is written, migrated or locked for writing. It counts
the owner's own decisions (approved, rejected, undecided) and rejection reasons for each method that proposed a clip
(`selectionSource`: smart-offline, deterministic, local-ai, gemini, owner ...), and for smart offline clips whether a
Most Replayed peak was among their nominations. These are human decisions; no AI score is mixed in. Development
projects named "[Sprint N ...]" are left out unless `--include-development` is given.

    python -m studio.feedback_summary [--database storage/studio/studio.sqlite3] [--output summary.json]
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path

DEVELOPMENT = re.compile(r"^\[Sprint \d+")
REASONS = ("poor-opening", "poor-ending", "missing-context", "caption-issue", "framing-issue", "uninteresting", "other")


def summarise(database, include_development=False):
    uri = f"file:{Path(database).resolve()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    try:
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        feedback = {}
        if "clip_feedback" in tables:
            feedback = {r["clip"]: (json.loads(r["reasons"] or "[]"), bool((r["note"] or "").strip()))
                        for r in conn.execute("SELECT clip,reasons,note FROM clip_feedback")}
        rows = conn.execute("SELECT clips.id,clips.candidate,clips.decision,clips.media,projects.title FROM clips "
                            "JOIN projects ON projects.id=clips.project").fetchall()
    finally:
        conn.close()
    methods = defaultdict(lambda: dict(clips=0, approved=0, rejected=0, undecided=0, exported=0, reasons=Counter(),
                                       rejectedWithReason=0, notes=0, projects=set(), replayPeak=Counter()))
    skipped = 0
    for row in rows:
        if not include_development and DEVELOPMENT.match(row["title"] or ""):
            skipped += 1
            continue
        try:
            candidate = json.loads(row["candidate"] or "{}")
        except ValueError:
            candidate = {}
        method = candidate.get("selectionSource") or ("owner" if candidate.get("generationOrigin", "").startswith("manual") else "unknown")
        entry = methods[method]
        entry["clips"] += 1
        entry["projects"].add(row["title"])
        decision = row["decision"] if row["decision"] in ("approved", "rejected") else "undecided"
        entry[decision] += 1
        entry["exported"] += bool(row["media"])
        if decision == "rejected" and row["id"] in feedback:
            reasons, noted = feedback[row["id"]]
            entry["reasons"].update(r for r in reasons if r in REASONS)
            entry["rejectedWithReason"] += bool(reasons)
            entry["notes"] += noted
        if method == "smart-offline":
            peak = bool((candidate.get("transcriptGrounding") or {}).get("replayPeaks") or candidate.get("replayPeaks"))
            entry["replayPeak"][f"{decision}{'WithPeak' if peak else 'WithoutPeak'}"] += 1
    result = {}
    for method, entry in sorted(methods.items()):
        decided = entry["approved"]+entry["rejected"]
        result[method] = dict(
            clips=entry["clips"], projects=len(entry["projects"]), approved=entry["approved"], rejected=entry["rejected"],
            undecided=entry["undecided"], exported=entry["exported"],
            approvalShareOfDecided=round(entry["approved"]/decided, 3) if decided else None,
            rejectionReasons={r: entry["reasons"][r] for r in REASONS if entry["reasons"][r]},
            rejectedWithReason=entry["rejectedWithReason"], rejectionNotes=entry["notes"],
            **({"replayPeak": dict(entry["replayPeak"])} if method == "smart-offline" else {}))
    return dict(note="Owner decisions from normal Studio use, read-only. Human decisions only; small counts are not evidence "
                     "of quality. Clips decided before a method changed describe the earlier method.",
                developmentProjectsLeftOut=not include_development, developmentClipsLeftOut=skipped, methods=result)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Read-only summary of owner decisions per selection method")
    parser.add_argument("--database", type=Path, default=Path("storage/studio/studio.sqlite3"))
    parser.add_argument("--include-development", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    summary = summarise(args.database, args.include_development)
    text = json.dumps(summary, indent=2, ensure_ascii=False)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
