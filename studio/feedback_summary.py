"""Editorial feedback from normal Studio use, summarised per selection method (EVD-035, EDT-033 follow-up).

Read-only: the Studio database is opened with `mode=ro`, so nothing is written, migrated or locked for writing. It counts
the owner's own decisions (approved, rejected, undecided) and rejection reasons for each method that proposed a clip
(`selectionSource`: smart-offline, deterministic, local-ai, gemini, owner ...), and for smart offline clips whether a
Most Replayed peak was among their nominations. These are human decisions; no AI score is mixed in. Development
projects whose title starts with a development prefix ("[Sprint N", "[Internal evaluation", "[Dev", "[Check", "[Test") are left out unless `--include-development` is given.

Sections added in Sprint 31 (all derived from the saved candidate, timeline, feedback and render-job rows; nothing is
captured as events and the schema is untouched): `provenance` (engine revision, recordedAt range, selection source,
language, content category), `population` (development, historical = no engine stamp, fresh), `edits` (saved timeline
against the candidate: opening/ending changes in seconds, segments added/removed, caption corrections, framing changes,
revision count) and `groups` (the same figures by method, engine revision, language, content category and population).
Only the saved end state is compared: intermediate edits that were undone are invisible.

    python -m studio.feedback_summary [--database storage/studio/studio.sqlite3] [--output summary.json]
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path

# The same prefixes the dashboard marks as development checks (UIX-051, `studio.tsx` BRACKETED), so "[4K] Kochi vlog"
# stays an owner project (EVL-024).
DEVELOPMENT = re.compile(r"^\[(?:Sprint \d+|Internal evaluation|Dev|Development|Check|Test)\b[^\]]{0,60}\]", re.I)
TOLERANCE = 0.05   # seconds; smaller differences are rounding, not an edit
REASONS = ("poor-opening", "poor-ending", "missing-context", "caption-issue", "framing-issue", "uninteresting", "other")


def _load(text, default):
    try:
        value = json.loads(text or "")
    except (TypeError, ValueError):
        return default
    return value if isinstance(value, type(default)) else default


def _span(item):
    """(start, end) of a single clip, or of a story's first and last segment; None when absent."""
    segments = [x for x in item.get("segments") or [] if isinstance(x, dict) and "startSeconds" in x and "endSeconds" in x]
    if segments:
        return segments[0]["startSeconds"], segments[-1]["endSeconds"]
    if "startSeconds" in item and "endSeconds" in item:
        return item["startSeconds"], item["endSeconds"]
    return None


def _text(captions):
    return " ".join(str(c.get("text", "")).strip() for c in captions or [] if isinstance(c, dict)).strip()


def clip_edits(candidate, edit):
    """What the owner changed between the candidate and the saved timeline (end state only)."""
    out = dict(openingTrim=0.0, endingExtension=0.0, segmentsAdded=0, segmentsRemoved=0, captionCorrected=False,
               framingChanged=False, edited=False)
    before, after = _span(candidate), _span(edit)
    if before and after:
        out["openingTrim"] = round(after[0]-before[0], 3)       # positive: opening trimmed; negative: opened earlier
        out["endingExtension"] = round(after[1]-before[1], 3)   # positive: ending extended; negative: ending trimmed
    cand_segments = [x for x in candidate.get("segments") or [] if isinstance(x, dict)]
    edit_segments = [x for x in edit.get("segments") or [] if isinstance(x, dict)]
    if cand_segments or edit_segments:
        def key(seg):
            return seg.get("id") or (round(seg.get("startSeconds", 0), 1), round(seg.get("endSeconds", 0), 1))
        ids_before, ids_after = {key(x) for x in cand_segments}, {key(x) for x in edit_segments}
        if cand_segments and edit_segments:
            out["segmentsAdded"] = len(ids_after-ids_before)
            out["segmentsRemoved"] = len(ids_before-ids_after)
            by_key = {key(x): x for x in cand_segments}
            out["captionCorrected"] = any(_text(x.get("captions")) != _text(by_key[key(x)].get("captions"))
                                          for x in edit_segments if key(x) in by_key and "captions" in by_key[key(x)] and "captions" in x)
    elif candidate.get("captions") and edit.get("captions"):
        out["captionCorrected"] = _text(candidate["captions"]) != _text(edit["captions"])
    frames = [edit.get("framing")] + [x.get("framing") for x in edit_segments]
    out["framingChanged"] = any(isinstance(f, dict) and f.get("mode") not in (None, "auto") for f in frames)
    out["edited"] = bool(abs(out["openingTrim"]) >= TOLERANCE or abs(out["endingExtension"]) >= TOLERANCE or out["segmentsAdded"]
                         or out["segmentsRemoved"] or out["captionCorrected"] or out["framingChanged"])
    return out


def _blank():
    return dict(clips=0, approved=0, rejected=0, undecided=0, exported=0, rendered=0, edited=0, openingTrimmed=0,
                openingExtended=0, endingExtended=0, endingTrimmed=0, trimSeconds=0.0, extensionSeconds=0.0,
                storiesWithSegmentsAdded=0, storiesWithSegmentsRemoved=0, segmentsAdded=0, segmentsRemoved=0,
                captionsCorrected=0, framingChanged=0, savedBeyondFirst=0, resavedWithoutEdit=0, saveTotal=0)


def _add(entry, decision, exported, rendered, edits, revision):
    entry["clips"] += 1
    entry[decision] += 1
    entry["exported"] += exported
    entry["rendered"] += rendered
    entry["edited"] += edits["edited"]
    opening, ending = edits["openingTrim"], edits["endingExtension"]
    if opening >= TOLERANCE:
        entry["openingTrimmed"] += 1
        entry["trimSeconds"] += opening
    elif opening <= -TOLERANCE:
        entry["openingExtended"] += 1
    if ending >= TOLERANCE:
        entry["endingExtended"] += 1
        entry["extensionSeconds"] += ending
    elif ending <= -TOLERANCE:
        entry["endingTrimmed"] += 1
    entry["segmentsAdded"] += edits["segmentsAdded"]
    entry["segmentsRemoved"] += edits["segmentsRemoved"]
    entry["storiesWithSegmentsAdded"] += bool(edits["segmentsAdded"])
    entry["storiesWithSegmentsRemoved"] += bool(edits["segmentsRemoved"])
    entry["captionsCorrected"] += edits["captionCorrected"]
    entry["framingChanged"] += edits["framingChanged"]
    # The clip revision rises on every save, a decision alone included (EVL-024). "edited" (above) compares the saved
    # timeline with the candidate and is the editorial figure; a clip saved again with its timeline unchanged is a
    # decision-only change (or an edit that was undone).
    entry["savedBeyondFirst"] += revision > 1
    entry["resavedWithoutEdit"] += revision > 1 and not edits["edited"]
    entry["saveTotal"] += revision


def _render(entry):
    out = dict(entry)
    decided = entry["approved"]+entry["rejected"]
    out["approvalShareOfDecided"] = round(entry["approved"]/decided, 3) if decided else None
    out["meanOpeningTrimSeconds"] = round(entry["trimSeconds"]/entry["openingTrimmed"], 2) if entry["openingTrimmed"] else None
    out["meanEndingExtensionSeconds"] = round(entry["extensionSeconds"]/entry["endingExtended"], 2) if entry["endingExtended"] else None
    out["meanSaves"] = round(entry["saveTotal"]/entry["clips"], 2) if entry["clips"] else None
    for field in ("trimSeconds", "extensionSeconds", "saveTotal"):
        del out[field]
    return out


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
        rendered = set()
        if "jobs" in tables:
            for r in conn.execute("SELECT payload FROM jobs WHERE kind='render' AND state='completed'"):
                clip = _load(r["payload"], {}).get("clip")
                if clip:
                    rendered.add(clip)
        rows = conn.execute("SELECT clips.id,clips.candidate,clips.edit,clips.decision,clips.revision,clips.media,projects.title,"
                            "projects.config FROM clips JOIN projects ON projects.id=clips.project").fetchall()
    finally:
        conn.close()
    methods = defaultdict(lambda: dict(clips=0, approved=0, rejected=0, undecided=0, exported=0, reasons=Counter(),
                                       rejectedWithReason=0, notes=0, projects=set(), replayPeak=Counter()))
    overall = _blank()
    groups = {name: defaultdict(_blank) for name in ("method", "engineRevision", "language", "contentCategory", "population")}
    provenance = dict(engineRevisions=Counter(), selectionSources=Counter(), languages=Counter(), contentCategories=Counter())
    stamps = []
    skipped = 0
    for row in rows:
        development = bool(DEVELOPMENT.match(row["title"] or ""))
        if not include_development and development:
            skipped += 1
            continue
        candidate = _load(row["candidate"], {})
        edit = _load(row["edit"], {})
        config = _load(row["config"], {})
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
        engine = candidate.get("engineRevision") or "unstamped"
        language = str(config.get("language_choice") or config.get("language") or "unknown")
        category = str(config.get("content_category") or "unspecified")
        population = "development" if development else ("historical" if engine == "unstamped" else "fresh")
        edits = clip_edits(candidate, edit)
        exported = bool(row["media"])
        did_render = row["id"] in rendered
        revision = row["revision"] if isinstance(row["revision"], int) else 1
        for bucket in (overall, groups["method"][method], groups["engineRevision"][engine], groups["language"][language],
                       groups["contentCategory"][category], groups["population"][population]):
            _add(bucket, decision, exported, did_render, edits, revision)
        provenance["engineRevisions"][engine] += 1
        provenance["selectionSources"][method] += 1
        provenance["languages"][language] += 1
        provenance["contentCategories"][category] += 1
        if candidate.get("recordedAt"):
            stamps.append(str(candidate["recordedAt"]))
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
                     "of quality. Clips decided before a method changed describe the earlier method. Edits compare only the "
                     "saved timeline with the candidate, so intermediate or undone edits are not seen. Saves count every "
                     "save, decisions included; resavedWithoutEdit counts clips saved again with an unchanged timeline. An export (media file "
                     "or completed render job) shows the owner rendered the clip, not that it was published or went viral. "
                     "Development clips (titles starting \"[Sprint N\", \"[Internal evaluation\", \"[Dev\", \"[Check\" or \"[Test\") and historical clips (no engine stamp) are reported apart "
                     "from fresh owner clips.",
                developmentProjectsLeftOut=not include_development, developmentClipsLeftOut=skipped, methods=result,
                provenance=dict(engineRevisions=dict(provenance["engineRevisions"]), selectionSources=dict(provenance["selectionSources"]),
                                languages=dict(provenance["languages"]), contentCategories=dict(provenance["contentCategories"]),
                                recordedAtFirst=min(stamps) if stamps else None, recordedAtLast=max(stamps) if stamps else None,
                                stampedClips=len(stamps)),
                population={k: _render(v) for k, v in sorted(groups["population"].items())},
                edits=_render(overall),
                groups={name: {k: _render(v) for k, v in sorted(g.items())} for name, g in groups.items() if name != "population"})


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
