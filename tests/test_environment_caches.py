"""INF-021: every default location the engine writes to belongs to the environment's storage, never to the release.

A checkout started without `CLIPR_STATE_DIR` (the live Studio) keeps every path where it always was. No file is written
here outside a temporary folder, and no engine command runs.
"""
import argparse
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from engine import project, runtime, semantic_check, transcript

REPOSITORY = Path(__file__).resolve().parents[1]


def without_storage():
    values = {key: value for key, value in os.environ.items() if key != "CLIPR_STATE_DIR"}
    return mock.patch.dict(os.environ, values, clear=True)


def process_arguments():
    parser = argparse.ArgumentParser()
    project.arguments(parser)
    return parser


class CheckoutDefaults(unittest.TestCase):
    """Without an environment's storage, each default is exactly the old one: existing caches are still found."""

    def test_caption_cache_is_the_old_relative_path(self):
        with without_storage():
            self.assertEqual(runtime.caption_cache(), Path("storage/transcripts/cache.sqlite3"))
            self.assertFalse(runtime.caption_cache().is_absolute())
            self.assertEqual(process_arguments().get_default("cache"), Path("storage/transcripts/cache.sqlite3"))
            self.assertEqual((REPOSITORY/runtime.caption_cache()).resolve(),
                             (REPOSITORY/"storage"/"transcripts"/"cache.sqlite3").resolve())

    def test_semantic_cache_is_the_old_path(self):
        with without_storage():
            self.assertEqual(runtime.semantic_cache(), REPOSITORY/"storage"/"cache"/"semantic-check")
            self.assertEqual(runtime.semantic_cache(), semantic_check.DEFAULT_CACHE)

    def test_no_storage_is_reported_without_the_variable(self):
        with without_storage():
            self.assertIsNone(runtime.state_storage())


class EnvironmentDefaults(unittest.TestCase):
    """With the environment's storage set and the code in a release folder, nothing resolves inside the release."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        base = Path(folder.name).resolve()
        self.release = base/"releases"/"rc-test"
        self.storage = base/"environments"/"dev"/"storage"/"state"
        self.release.mkdir(parents=True)
        self.storage.mkdir(parents=True)
        before = os.getcwd()
        self.addCleanup(os.chdir, before)
        os.chdir(self.release)                      # engine subprocesses run from the release folder
        for patch in (mock.patch.dict(os.environ, {"CLIPR_STATE_DIR": str(self.storage)}),
                      mock.patch.object(runtime, "ROOT", self.release)):
            patch.start()
            self.addCleanup(patch.stop)

    def inside(self, path, folder):
        return Path(path).resolve().is_relative_to(folder)

    def test_caption_cache_moves_to_the_storage(self):
        self.assertEqual(runtime.caption_cache(), self.storage/"transcripts"/"cache.sqlite3")
        self.assertEqual(process_arguments().get_default("cache"), self.storage/"transcripts"/"cache.sqlite3")

    def test_semantic_cache_moves_to_the_storage(self):
        self.assertEqual(runtime.semantic_cache(), self.storage/"cache"/"semantic-check")

    def test_transcript_build_uses_the_storage(self):
        seen = []

        def route(video, language, cache):
            seen.append(cache)
            raise ValueError("stop here")
        store = transcript.Store(self.storage/"stages.sqlite3")
        try:
            with mock.patch.object(transcript, "youtube_route", route), mock.patch.dict(os.environ, {"CLIPR_YOUTUBE_TOKEN": "x"}):
                with self.assertRaises(ValueError):
                    transcript.build(video="abcdefghijk", duration=600, language="en", store=store)
        finally:
            store.close()
        self.assertEqual(seen, [self.storage/"transcripts"/"cache.sqlite3"])

    def test_an_explicit_cache_is_kept(self):
        chosen = self.release/"chosen.sqlite3"
        self.assertEqual(process_arguments().parse_args(["--input", "a.mp4", "--timeline", "t.json", "--confirm-rights", "--language", "en",
                                                         "--cache", str(chosen)]).cache, chosen)

    def test_no_mutable_default_resolves_inside_the_release(self):
        self.assertGreaterEqual(len(runtime.MUTABLE_DEFAULTS), 2)
        for name, resolver in runtime.MUTABLE_DEFAULTS.items():
            with self.subTest(name):
                path = resolver()
                self.assertTrue(Path(path).is_absolute(), f"{name}: {path} depends on the working directory")
                self.assertFalse(self.inside(path, self.release), f"{name}: {path} is inside the release")
                self.assertTrue(self.inside(path, self.storage), f"{name}: {path} is outside the environment's storage")


class NoRelativeStorageDefaults(unittest.TestCase):
    """A default written as a path under `storage/` beside the code is how the caption cache reached the release."""

    PATTERN = re.compile(r"""(default\s*=|\w\s*=)\s*(Path\()?["']storage[/\\"']""")
    ALLOWED = {("runtime.py", 'return state/"transcripts"/"cache.sqlite3" if state else Path("storage/transcripts/cache.sqlite3")')}

    def test_engine_has_no_relative_storage_default(self):
        found = []
        for path in sorted((REPOSITORY/"engine").glob("*.py")):
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if self.PATTERN.search(line) and (path.name, line.strip()) not in self.ALLOWED:
                    found.append(f"{path.name}:{number}: {line.strip()}")
        self.assertEqual(found, [], "use a resolver in engine.runtime.MUTABLE_DEFAULTS instead")


if __name__ == "__main__":
    unittest.main()
