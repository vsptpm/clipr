"""The JSON capability probe sends text only, so it must not need FFmpeg's flite fixtures (PRV-012)."""
import json
import sys
import unittest
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import discovery  # noqa: E402


class JsonProbeTests(unittest.TestCase):
    def test_json_probe_sends_text_only_and_builds_no_media(self):
        answer = json.dumps({"version": 1, "clips": [{"startSeconds": 0, "endSeconds": 2, "title": "Blue"}]})
        sent = []

        def generate(model, contents, config):
            sent.append(contents)
            return SimpleNamespace(text=answer, usage_metadata=None)

        api = SimpleNamespace(models=SimpleNamespace(generate_content=generate))
        router = mock.MagicMock()
        with mock.patch.object(discovery, "fixtures", side_effect=AssertionError("media fixture built")), \
                mock.patch.object(discovery, "load_settings"), \
                mock.patch.object(discovery, "Router", return_value=router), \
                mock.patch.object(discovery, "slot", return_value=nullcontext()), \
                mock.patch.object(discovery, "client", return_value=nullcontext(api)), \
                mock.patch.object(discovery, "usage_counts", return_value={}), \
                mock.patch.object(sys, "argv", ["discovery", "probe", "--model", "models/m", "--feature", "json"]):
            discovery.main()
        self.assertEqual(len(sent), 1)
        self.assertIsInstance(sent[0], str, "text only: no media part")
        self.assertTrue(sent[0].startswith("Transcript [0,2]: Blue."))
        router.reserve.assert_called_once_with("models/m", 2000, 0)
        router.record.assert_called_once()
        self.assertTrue(router.record.call_args.args[2], "fixture answer passes")


if __name__ == "__main__":
    unittest.main()
