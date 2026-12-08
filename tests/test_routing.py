import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from engine.routing import Deferred, Router
from engine.selection import select


class RoutingTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        env = patch.dict("os.environ",{"CLIPR_STATE_DIR":str(self.root),"CLIPR_GEMINI_DAILY_REQUESTS":"400"})
        env.start()
        self.addCleanup(env.stop)
        self.router = Router()
        self.addCleanup(self.router.db.close)
        for model,label in [("models/primary","Gemini 3.1 Flash Lite"),("models/fallback","Gemini 2.5 Flash Lite")]:
            self.router.db.execute("INSERT INTO models VALUES(?,?,1,'[]')",(model,label))
            self.router.record(model,"json",True,{})

    def test_shared_token_limit_and_durable_queue(self):
        self.router.reserve("models/primary",190000)
        with self.assertRaises(Deferred) as caught:
            self.router.reserve("models/fallback",20000)
        self.router.enqueue("job",{"input":"source.mp4"},caught.exception)
        reopened = Router()
        self.addCleanup(reopened.db.close)
        row = reopened.db.execute("SELECT state,due FROM jobs").fetchone()
        self.assertEqual(row["state"],"queued")
        self.assertGreater(row["due"],time.time())

    @patch("engine.selection.client")
    def test_503_pauses_without_automatic_fallback_and_429_pauses_project(self, client):
        model = client.return_value.__enter__.return_value.models
        class ProviderError(Exception):
            def __init__(self, code):
                self.code = code
        result = Mock(text='{"version":1,"clips":[{"title":"A","startSeconds":0,"endSeconds":1}]}',
                      usage_metadata=Mock(prompt_token_count=15,candidates_token_count=10,total_token_count=25))
        model.generate_content.side_effect = [ProviderError(503),result,ProviderError(429)]
        source = self.root/"video.mp4"
        source.touch()
        stats = {}
        with self.assertRaisesRegex(Deferred,"Gemini is unavailable"):
            select(source,3,"transcript",[[0,2,"sample"]],1,3,None,stats)
        self.assertEqual(model.generate_content.call_count,1)
        # A later explicit action may use the healthy verified alternative.
        select(source,3,"transcript",[[0,2,"sample"]],1,3,None,stats)
        self.assertEqual(stats["aiModel"],"models/fallback")
        self.assertEqual(stats["aiAttempts"],1)
        with self.assertRaisesRegex(Deferred,"rate limited"):
            select(source,3,"transcript",[[0,2,"new sample"]],1,3,None,{})
        self.assertTrue(self.router.db.execute("SELECT 1 FROM cooldown WHERE scope='project'").fetchone())
