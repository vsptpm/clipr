"""Read-only summary of owner decisions per selection method (normal Studio use). Temporary database only."""
import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from studio import feedback_summary


class FeedbackSummaryTests(unittest.TestCase):
    def test_decisions_and_reasons_are_counted_per_method_without_writing(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"CLIPR_STUDIO_DIR": tmp}):
            from studio.store import database
            with database() as db:
                db.execute("INSERT INTO projects VALUES('p1','Owner vlog','v',100,'{}',NULL,NULL,0)")
                db.execute("INSERT INTO projects VALUES('p2','[Sprint 22 check] vlog','v',100,'{}',NULL,NULL,0)")
                clip = lambda key, project, source, decision, media=None, peak=False: db.execute(
                    "INSERT INTO clips VALUES(?,?,?,?,?,?,?)",
                    (key, project, json.dumps(dict(selectionSource=source, transcriptGrounding=dict(replayPeaks=[{}] if peak else []))),
                     "{}", decision, 1, media))
                clip("a", "p1", "smart-offline", "approved", "a.mp4", peak=True)
                clip("b", "p1", "smart-offline", "rejected")
                clip("c", "p1", "deterministic", "rejected")
                clip("d", "p1", "deterministic", "pending")
                clip("e", "p2", "smart-offline", "approved")              # development project, left out
                db.execute("INSERT INTO clip_feedback VALUES('b',?,?,0)", (json.dumps(["poor-ending", "missing-context"]), "cut early"))
                db.execute("INSERT INTO clip_feedback VALUES('c',?,'',0)", (json.dumps(["uninteresting"]),))
            path = Path(tmp)/"studio.sqlite3"
            before = hashlib.sha256(path.read_bytes()).hexdigest()
            summary = feedback_summary.summarise(path)
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), before)
        smart, rule = summary["methods"]["smart-offline"], summary["methods"]["deterministic"]
        self.assertEqual((smart["clips"], smart["approved"], smart["rejected"], smart["exported"]), (2, 1, 1, 1))
        self.assertEqual(smart["rejectionReasons"], {"poor-ending": 1, "missing-context": 1})
        self.assertEqual((smart["rejectionNotes"], smart["approvalShareOfDecided"]), (1, 0.5))
        self.assertEqual(smart["replayPeak"], {"approvedWithPeak": 1, "rejectedWithoutPeak": 1})
        self.assertEqual((rule["rejected"], rule["undecided"], rule["rejectionReasons"]), (1, 1, {"uninteresting": 1}))
        self.assertEqual(summary["developmentClipsLeftOut"], 1)
        self.assertNotIn("replayPeak", rule)


if __name__ == "__main__":
    unittest.main()
