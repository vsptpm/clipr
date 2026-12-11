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

    def test_provenance_edits_exports_and_population(self):
        seg = lambda i, a, b, text: dict(id=i, startSeconds=a, endSeconds=b, captions=[dict(start=a, end=b, text=text)])
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"CLIPR_STUDIO_DIR": tmp}):
            from studio.store import database
            ml = json.dumps(dict(language="en", language_choice="ml", content_category="podcast"))
            with database() as db:
                db.execute("INSERT INTO projects VALUES('p1','Owner vlog','v',100,?,NULL,NULL,0)", (ml,))
                db.execute("INSERT INTO projects VALUES('p2','[Sprint 24 live check] x','v',100,'{}',NULL,NULL,0)")
                stamp = dict(engineRevision="abc1234", recordedAt="2026-12-01T10:00:00Z")
                def clip(key, project, candidate, edit, decision="approved", revision=1, media=None):
                    db.execute("INSERT INTO clips VALUES(?,?,?,?,?,?,?)",
                               (key, project, json.dumps(candidate), json.dumps(edit), decision, revision, media))
                single = dict(selectionSource="smart-offline", startSeconds=10, endSeconds=40, captions=[dict(text="hello wrold")], **stamp)
                clip("trim", "p1", single, dict(startSeconds=12.5, endSeconds=40, captions=[dict(text="hello wrold")]), revision=3)
                clip("extend", "p1", single, dict(startSeconds=10, endSeconds=45, captions=[dict(text="hello wrold")]), media="e.mp4")
                clip("fix", "p1", single, dict(startSeconds=10, endSeconds=40, captions=[dict(text="hello world")]))
                clip("frame", "p1", single, dict(startSeconds=10, endSeconds=40, framing=dict(mode="fit")), decision="rejected")
                story = dict(selectionSource="gemini", segments=[seg("s1", 0, 10, "a"), seg("s2", 20, 30, "b")], **stamp)
                clip("story", "p1", story, dict(segments=[seg("s1", 0, 10, "a"), seg("s2", 20, 30, "b"), seg("s3", 50, 60, "c")]))
                clip("plain", "p1", single, dict(startSeconds=10, endSeconds=40, framing=dict(mode="auto")), revision=2)   # decided twice, never edited
                clip("old", "p1", dict(selectionSource="deterministic", startSeconds=0, endSeconds=9), dict(startSeconds=0, endSeconds=9))
                clip("dev", "p2", single, dict(startSeconds=10, endSeconds=40))
                db.execute("INSERT INTO jobs VALUES('j1','p1','render',?, 'completed','done','',1,0)", (json.dumps(dict(clip="fix")),))
                db.execute("INSERT INTO jobs VALUES('j2','p1','render',?, 'failed','done','',1,0)", (json.dumps(dict(clip="plain")),))
            path = Path(tmp)/"studio.sqlite3"
            before = hashlib.sha256(path.read_bytes()).hexdigest()
            summary = feedback_summary.summarise(path)
            full = feedback_summary.summarise(path, include_development=True)
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), before)
        edits = summary["edits"]
        self.assertEqual((edits["clips"], edits["edited"]), (7, 5))
        self.assertEqual((edits["openingTrimmed"], edits["meanOpeningTrimSeconds"]), (1, 2.5))
        self.assertEqual((edits["endingExtended"], edits["meanEndingExtensionSeconds"]), (2, 17.5))   # the story ending moves 30 s with its added segment
        self.assertEqual((edits["segmentsAdded"], edits["segmentsRemoved"], edits["storiesWithSegmentsAdded"]), (1, 0, 1))
        self.assertEqual(edits["captionsCorrected"], 1)
        self.assertEqual(edits["framingChanged"], 1)       # automatic framing on "plain" is not a change
        # EVL-024: "trim" was edited and saved three times; "plain" was saved again with only a decision change.
        self.assertEqual((edits["savedBeyondFirst"], edits["resavedWithoutEdit"]), (2, 1))
        self.assertEqual((edits["exported"], edits["rendered"]), (1, 1))
        self.assertEqual(summary["population"]["fresh"]["clips"], 6)
        self.assertEqual(summary["population"]["historical"]["clips"], 1)
        self.assertNotIn("development", summary["population"])
        self.assertEqual(full["population"]["development"]["clips"], 1)
        prov = summary["provenance"]
        self.assertEqual(prov["engineRevisions"], {"abc1234": 6, "unstamped": 1})
        self.assertEqual((prov["recordedAtFirst"], prov["stampedClips"]), ("2026-12-01T10:00:00Z", 6))
        self.assertEqual(summary["groups"]["language"]["ml"]["clips"], 7)
        self.assertEqual(summary["groups"]["contentCategory"]["podcast"]["clips"], 7)
        self.assertEqual(summary["groups"]["method"]["gemini"]["segmentsAdded"], 1)
        self.assertEqual(summary["groups"]["engineRevision"]["unstamped"]["edited"], 0)
        self.assertIn("not that it was published", summary["note"])
        self.assertEqual(summary["methods"]["smart-offline"]["clips"], 5)   # existing fields unchanged


    def test_development_prefixes_match_the_dashboard_rule(self):
        # EVL-024: the same prefixes the dashboard marks (UIX-051); other bracketed titles are owner projects.
        for title in ("[Sprint 24 live check] x", "[Internal evaluation] NASA", "[Dev] a", "[Check] b", "[test run] c"):
            self.assertTrue(feedback_summary.DEVELOPMENT.match(title), title)
        for title in ("[4K] Kochi vlog", "[Vlog] Day 3", "Owner vlog", "Sprint 24 [check]"):
            self.assertFalse(feedback_summary.DEVELOPMENT.match(title), title)


if __name__ == "__main__":
    unittest.main()
