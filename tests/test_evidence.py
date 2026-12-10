"""EVD-029 foundations: the common evidence shape, and a clip that rests on no transcript row."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from engine import evidence


class EvidenceShapeTests(unittest.TestCase):
    def test_ids_are_stable_and_times_exact(self):
        a = evidence.audio("Boiling", 612.3456, 615.0, 0.41, "yamnet")
        b = evidence.audio("Boiling", 612.3456, 615.0, 0.41, "yamnet")
        self.assertEqual(a["id"], b["id"])
        self.assertEqual(a["id"], "audio:boiling:000612.346-000615.000")
        self.assertEqual((a["startSeconds"], a["endSeconds"]), (612.346, 615.0))
        self.assertFalse(a["reviewed"])
        f = evidence.frame(12.5)
        self.assertEqual(f["id"], "frame:000012.500")
        v = evidence.visual([f, evidence.frame(14.5)], "pot boils over", "yes", "Is liquid spilling over the pot?", "qwen3.5:2b")
        self.assertEqual((v["startSeconds"], v["endSeconds"]), (12.5, 14.5))
        self.assertEqual(v["origin"], "local-model:qwen3.5:2b")

    def test_rows_shots_and_conflicting_ids(self):
        rows = evidence.from_rows([dict(id="r00000", start=0.0, end=2.0, text="Hello.")])
        shots = evidence.from_shots(dict(shots=[dict(index=3, startSeconds=4.0, endSeconds=9.5, motion=0.1, black=False)]))
        self.assertEqual(rows[0]["id"], "row:r00000")
        self.assertEqual(shots[0]["id"], "shot:0003")
        with self.assertRaises(ValueError):
            evidence.index([rows[0], dict(rows[0], text="Other.")])

    def test_a_candidate_is_checked_against_its_evidence(self):
        items = [evidence.frame(100.0), evidence.frame(103.0)]
        good = evidence.candidate(100.0, 103.0, [i["id"] for i in items], "Pot boils over", "frames", "local-visual")
        self.assertEqual(evidence.validate(good, items, 600.0), [])
        self.assertTrue(evidence.validate(dict(good, evidence=["frame:000001.000"]), items, 600.0))
        self.assertTrue(evidence.validate(dict(good, endSeconds=700.0), items, 600.0))
        far = evidence.candidate(10.0, 20.0, [items[0]["id"]], "x", "y", "local-visual")
        self.assertIn("outside the candidate", " ".join(evidence.validate(far, items, 600.0)))

    def test_clip_interval_grows_to_the_minimum_inside_the_source(self):
        self.assertEqual(evidence.around(100.0, 103.0, 600.0, 15, 60), (92.9, 107.9))
        start, end = evidence.around(595.0, 599.0, 600.0, 15, 60)
        self.assertEqual(end, 600.0)
        self.assertAlmostEqual(end-start, 15.0, places=3)
        self.assertEqual(evidence.around(0.0, 200.0, 600.0, 15, 60), (0.0, 60.0))


class SilentClipStudioTests(unittest.TestCase):
    def test_a_clip_with_no_transcript_row_goes_through_studio_unchanged(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {"CLIPR_STUDIO_DIR": str(Path(folder)/"studio"),
                                                                              "CLIPR_STATE_DIR": str(Path(folder)/"ai"), "GEMINI_API_KEY": ""}):
            from studio.api import app, database
            from studio.store import record_candidates
            with TestClient(app) as client:
                project = client.post("/api/projects", json=dict(url="", title="silent", duration=600, config={"count": 3})).json()
                items = [evidence.frame(300.0), evidence.frame(304.0),
                         evidence.visual([evidence.frame(300.0), evidence.frame(304.0)], "pot boils over", "yes", "q", "qwen3.5:2b")]
                cand = evidence.candidate(300.0, 304.0, [i["id"] for i in items], "Milk boils over", "Seen in two frames", "local-visual")
                clip = evidence.to_clip(cand, items, 600.0)
                with database() as db:
                    db.execute("BEGIN IMMEDIATE")
                    record_candidates(db, project["id"], dict(videoId=project["video"], clips=[clip]))
                saved = client.get("/api/projects/"+project["id"]).json()["clips"]
        self.assertEqual(len(saved), 1)
        candidate = saved[0]["candidate"]
        self.assertEqual((candidate["startSeconds"], candidate["endSeconds"]), (clip["startSeconds"], clip["endSeconds"]))
        self.assertEqual(candidate["generationOrigin"], "local-evidence")
        self.assertIsNone(candidate.get("transcriptRows"))
        self.assertEqual([e["kind"] for e in candidate["evidence"]], ["frame", "frame", "visual"])
        self.assertFalse(any(e["reviewed"] for e in candidate["evidence"]))
        self.assertEqual(saved[0]["generatedCaptions"], [])


if __name__ == "__main__":
    unittest.main()
