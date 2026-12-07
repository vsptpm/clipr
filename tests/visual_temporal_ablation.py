"""Diagnostic replay on the previously scored holdback. No changes to either ranker."""
import hashlib
import json
from pathlib import Path

from engine import evidence_coverage, shot_index
from tests.visual_priority_holdback import BUDGETS, CASES, FREEZE


def reserve(all_windows, enhanced, duration, count, seconds):
    """Replace the terminal reservation with a closing-third interior grid point."""
    anchor = duration*5/6
    feasible = [span for span in all_windows if span[1]-span[0] <= seconds]
    if not feasible:
        return []
    temporal = min(feasible, key=lambda span: (max(span[0]-anchor, anchor-span[1], 0),
                                              abs(sum(span)/2-anchor), span[0]))
    terminal = max(enhanced, key=lambda span: span[1], default=None)
    result, used = [temporal], temporal[1]-temporal[0]
    for span in enhanced:
        if span != terminal and span != temporal and len(result) < count and used+span[1]-span[0] <= seconds+1e-9:
            result.append(span)
            used += span[1]-span[0]
    return sorted(result)


def main():
    folder = Path("storage/validation/visual-holdback")
    frozen = json.loads((folder/"comparison.json").read_text(encoding="utf-8"))
    for path, sha in FREEZE.items():
        if hashlib.sha256(Path(path).read_bytes()).hexdigest() != sha:
            raise ValueError(f"Frozen ranker changed: {path}")
    rows = []
    for name, definition in CASES.items():
        duration = definition["cuts"][-1]
        source = folder/f"{name}.mp4"
        index = shot_index.build(source, video_id=name)
        evidence = evidence_coverage.build(index, dict(videoId=name, sourceDurationSeconds=duration))
        windows = evidence_coverage.targets(evidence, 10000, duration)["windows"]
        available = [(w["startSeconds"], w["endSeconds"]) for w in windows]
        for count, seconds in BUDGETS:
            original = next(row for row in frozen["records"] if row["fixture"] == name and row["budget"] == count
                            and row["mode"] == "visual")
            if original["sha256"] != index["source"]["sha256"]:
                raise ValueError("Frozen fixture changed")
            selected = reserve(available, [tuple(span) for span in original["windows"]], duration, count, seconds)
            rows.append(dict(fixture=name, budget=count, windows=selected,
                             events=[dict(kind=kind, share=evidence_coverage.overlap(selected, a, b)/(b-a))
                                     for a, b, kind in definition["events"]],
                             distracted=sum(evidence_coverage.overlap(selected, definition["cuts"][i], definition["cuts"][i+1])
                                            for i in definition["busy"]),
                             selectedSeconds=sum(b-a for a, b in selected)))
    Path("storage/validation/malayalam-hybrid/visual-ablation.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
