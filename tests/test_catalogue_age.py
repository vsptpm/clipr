"""PRV-011: the discovery catalogue records when it was last refreshed and readiness reports its age.
Every database is temporary and no provider is contacted: the model listing is a fixture."""
import os
import sqlite3
import tempfile
import time
import unittest
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from engine.provider_health import catalogue_age, snapshot
from engine.routing import CATALOGUE_SCHEMA, Router

LISTED = [SimpleNamespace(name="models/test", display_name="Gemini 3.1 Flash Lite", supported_actions=[])]


class CatalogueAgeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.state = Path(self.tmp.name)/"ai"
        env = patch.dict(os.environ, dict(CLIPR_STATE_DIR=str(self.state)))
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("CLIPR_ROUTER_CONFIG", None)

    def router(self):
        router = Router()
        self.addCleanup(router.db.close)
        return router

    def tables(self):
        with closing(sqlite3.connect(self.state/"router.sqlite3")) as db:
            return {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}

    def test_refresh_time_is_stored_and_its_age_reported_beside_readiness(self):
        before = time.time()
        self.router().catalogue(LISTED)
        state = snapshot()
        self.assertEqual((state["state"], state["ready"]), ("configured", True))
        age = state["catalogue"]
        self.assertEqual((age["age"], age["schemaVersion"]), ("known", CATALOGUE_SCHEMA))
        self.assertTrue(before <= age["refreshedAt"] <= time.time())
        self.assertTrue(0 <= age["ageSeconds"] < 60)
        with patch("engine.provider_health.time.time", return_value=age["refreshedAt"]+86400*3):
            later = snapshot()
        self.assertEqual(later["catalogue"]["ageSeconds"], 259200.0)
        # Age is separate from readiness: an old catalogue is still "configured", and nothing was refreshed.
        self.assertEqual((later["state"], later["ready"], later["catalogue"]["refreshedAt"]), ("configured", True, age["refreshedAt"]))

    def test_only_a_successful_listing_moves_the_time(self):
        router = self.router()
        with patch("engine.routing.time.time", return_value=1_000_000.0):
            router.catalogue(LISTED)
        with self.assertRaises(AttributeError):          # a listing that breaks part-way rolls back with the catalogue
            router.catalogue([*LISTED, object()])
        self.assertEqual(snapshot()["catalogue"]["refreshedAt"], 1_000_000.0)
        self.assertEqual(router.db.execute("SELECT count(*) FROM models WHERE available").fetchone()[0], 1)
        router.record("models/test", "json", True, {})   # a probe is not a catalogue refresh
        self.assertEqual(snapshot()["catalogue"]["refreshedAt"], 1_000_000.0)
        with patch("engine.routing.time.time", return_value=2_000_000.0):
            router.catalogue(LISTED)
        self.assertEqual(snapshot()["catalogue"]["refreshedAt"], 2_000_000.0)

    def test_existing_database_without_the_timestamp_reports_unknown_age(self):
        router = Router()
        router.catalogue(LISTED)
        router.db.execute("DROP TABLE catalogue_meta")   # the schema as it was before PRV-011
        router.db.commit()
        router.db.close()
        self.assertNotIn("catalogue_meta", self.tables())
        state = snapshot()
        self.assertEqual((state["state"], state["ready"]), ("configured", True))
        self.assertEqual(state["catalogue"], dict(age="unknown", refreshedAt=None, ageSeconds=None))
        self.assertNotIn("catalogue_meta", self.tables())     # reading status changes nothing
        # Opening the router migrates the old database; the age stays unknown until a listing succeeds.
        router = self.router()
        self.assertIn("catalogue_meta", self.tables())
        self.assertEqual(router.db.execute("SELECT count(*) FROM models WHERE available").fetchone()[0], 1)
        self.assertEqual(snapshot()["catalogue"]["age"], "unknown")
        router.catalogue(LISTED)
        self.assertEqual(snapshot()["catalogue"]["age"], "known")

    def test_unreadable_values_are_unknown_and_other_states_carry_the_age(self):
        router = self.router()
        router.catalogue(LISTED)
        for value in ("yesterday", None, float("inf"), -5, b"x"):
            router.db.execute("UPDATE catalogue_meta SET value=? WHERE key='refreshedAt'", (value,))
            router.db.commit()
            self.assertEqual(catalogue_age(router.db)["age"], "unknown", value)
            self.assertEqual(snapshot()["state"], "configured")
        router.catalogue(LISTED)
        self.assertEqual(snapshot("highlights")["catalogue"]["age"], "known")     # no capability check passed
        self.assertFalse(snapshot("highlights")["ready"])
        router.provider_failed("models/test", {"code": 503})
        paused = snapshot()
        self.assertEqual((paused["state"], paused["catalogue"]["age"]), ("cooldown", "known"))
        router.catalogue([])
        self.assertEqual((snapshot()["state"], snapshot()["catalogue"]["age"]), ("configuration-error", "known"))

    def test_no_database_is_created_to_answer(self):
        state = snapshot()
        self.assertEqual(state["state"], "configuration-error")
        self.assertNotIn("catalogue", state)
        self.assertFalse(self.state.exists())


if __name__ == "__main__":
    unittest.main()
