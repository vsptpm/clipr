"""Unified local highlights plan (engine.unified): speech, visual and audio routes in one Studio-shaped plan."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from engine import evidence, unified

PROPS = dict(standaloneOpening=True, missingReference="none", hook="strong", continuity="smooth", payoff="complete",
             topicDrift="none", unnecessaryContent="none", modelKeep=True)
SPEECH = dict(origin=dict(kind="local-ai"), recommendations=[
    dict(rank=1, kind="continuous", title="Why wings", startRow="r00002", endRow="r00007", startSeconds=12.0, endSeconds=40.0, properties=PROPS),
    dict(rank=2, kind="story", title="Two cuts", startRow="r00010", endRow="r00030", startSeconds=60.0, endSeconds=150.0, properties=PROPS,
         cuts=[dict(startSeconds=60.0, endSeconds=80.0), dict(startSeconds=120.0, endSeconds=150.0)])])


def visual_result():
    items = [evidence.frame(300.0), evidence.frame(304.0)]
    cand = evidence.candidate(300.0, 304.0, [i["id"] for i in items], "Milk boils over", "frames", "local-visual:qwen3.5")
    twin = evidence.candidate(14.0, 18.0, [evidence.frame(14.0)["id"]], "Inside a speech clip", "frames", "local-visual:qwen3.5")
    return dict(candidates=[dict(cand, clip=evidence.to_clip(cand, items, 600.0)),
                            dict(twin, clip=evidence.to_clip(twin, [evidence.frame(14.0)], 600.0))])


class UnifiedTests(unittest.TestCase):
    def test_routes_merge_audio_only_supports_and_overlaps_are_dropped(self):
        audio = dict(events=[evidence.audio("Boiling", 301.0, 303.0, 0.2, "yamnet"), evidence.audio("Music", 500.0, 520.0, 0.9, "yamnet")])
        result = unified.plan("local-x", 600.0, SPEECH, visual_result(), audio)
        self.assertEqual(result["routes"], dict(speech=2, visual=1, audioHintsAttached=1))
        visual = [c for c in result["clips"] if c["generationOrigin"] == "local-evidence"]
        self.assertEqual(visual[0]["audioHints"][0]["label"], "Boiling")
        self.assertFalse(any(c["startSeconds"] <= 500 <= c["endSeconds"] for c in result["clips"]))   # audio alone made nothing

    def test_the_plan_is_accepted_by_studio(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {"CLIPR_STUDIO_DIR": str(Path(folder)/"studio"),
                                                                              "CLIPR_STATE_DIR": str(Path(folder)/"ai"), "GEMINI_API_KEY": ""}):
            from studio.api import app, database
            from studio.store import record_candidates
            with TestClient(app) as client:
                project = client.post("/api/projects", json=dict(url="", title="mixed", duration=600, config={"count": 5})).json()
                result = unified.plan(project["video"], 600.0, SPEECH, visual_result())
                with database() as db:
                    db.execute("BEGIN IMMEDIATE")
                    record_candidates(db, project["id"], result)
                saved = client.get("/api/projects/"+project["id"]).json()["clips"]
        origins = sorted(c["candidate"].get("generationOrigin") for c in saved)
        self.assertEqual(origins, ["local-editorial", "local-editorial", "local-evidence"])


if __name__ == "__main__":
    unittest.main()
