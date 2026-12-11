"""Batch layout controls (RFM-013): one layout for every cut of a clip or every clip of a project, a default layout for
new clips, and recalculating Automatic framing for a whole project.

* Only the `framing` of each cut changes. Cut times, captions, other edits and the owner's approve/reject decision are
  kept. Manual layouts (anything other than Automatic) are kept unless the owner asks to replace them.
* Automatic is never copied as coordinates: every cut keeps `{"mode": "auto"}` and is planned on its own, per clip and
  per shot, exactly as the export plans it (`api.planned_layout`, engine.project.automatic_framing).
* An existing export stays on disk and stays linked; it is marked outdated (`export_outdated`) instead of being dropped.
* Nothing here runs transcription, editorial analysis or any provider request.
"""
from __future__ import annotations

import json
import time

from .store import root

LAYOUTS = ("auto", "fit", "center", "split", "track", "full-frame")
SETTINGS_FILE = "settings.json"


def _cuts(edit):
    """The framing holders of a saved clip: its segments (story) or the clip itself (highlight)."""
    return edit["segments"] if isinstance(edit.get("segments"), list) else [edit]


def _manual(framing):
    return isinstance(framing, dict) and framing.get("mode") not in (None, "auto")


def plan_changes(edit, layout, replace_manual=False):
    """The new edit and the number of cuts that change. A manual layout is kept unless `replace_manual`."""
    if layout not in LAYOUTS:
        raise ValueError(f"Unknown layout {layout!r}")
    new = json.loads(json.dumps(edit))
    changed = 0
    for cut in _cuts(new):
        current = cut.get("framing")
        if _manual(current) and not replace_manual:
            continue
        target = {"mode": layout}
        if current != target:
            cut["framing"] = target
            changed += 1
    return new, changed


def apply(db, project, layout, *, clip=None, replace_manual=False, dry_run=False):
    """Apply `layout` to one clip or every clip of `project`. Returns counts; with `dry_run` nothing is written."""
    query = "SELECT * FROM clips WHERE project=?" + (" AND id=?" if clip else "")
    rows = db.execute(query, (project, clip) if clip else (project,)).fetchall()
    affected, cuts, kept = [], 0, 0
    for row in rows:
        edit = json.loads(row["edit"])
        new, changed = plan_changes(edit, layout, replace_manual)
        kept += sum(1 for cut in _cuts(edit) if _manual(cut.get("framing")) and not replace_manual
                    and cut.get("framing") != {"mode": layout})
        if not changed:
            continue
        affected.append(row["id"])
        cuts += changed
        if dry_run:
            continue
        db.execute("UPDATE clips SET edit=?,revision=revision+1 WHERE id=?", (json.dumps(new), row["id"]))
        if row["media"]:
            db.execute("INSERT OR REPLACE INTO export_outdated VALUES(?,?,?,?)",
                       (row["id"], row["media"], "layout", time.time()))
    return dict(layout=layout, clips=len(affected), cuts=cuts, keptManual=kept, considered=len(rows),
                clipIds=affected, applied=not dry_run, replaceManual=replace_manual)


def outdated(db, clip_row):
    """True when the clip's linked export was made before its saved layout changed."""
    found = db.execute("SELECT media FROM export_outdated WHERE clip=?", (clip_row["id"],)).fetchone()
    return bool(found and clip_row["media"] and found["media"] == clip_row["media"])


def settings():
    path = root()/SETTINGS_FILE
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        value = {}
    return value if isinstance(value, dict) else {}


def default_layout():
    """The layout new clips start on (Settings). Automatic unless the owner chose another."""
    layout = settings().get("defaultLayout")
    return layout if layout in LAYOUTS else "auto"


def save_default_layout(layout):
    if layout not in LAYOUTS:
        raise ValueError(f"Unknown layout {layout!r}")
    value = settings() | {"defaultLayout": layout}
    path = root()/SETTINGS_FILE
    staged = path.with_suffix(".tmp")
    staged.write_text(json.dumps(value, indent=1), encoding="utf-8")
    staged.replace(path)
    return value
