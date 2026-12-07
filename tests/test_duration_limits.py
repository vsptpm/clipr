"""The duration limits as they stand, route by route (LFA-005). Each test pins one of them, so a change to a limit is a
deliberate change to a test. Nothing here raises a limit."""
import argparse
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import highlights, media, transcript, workspace, youtube

try:
    from fastapi.testclient import TestClient
    from studio.api import app
except ImportError:
    TestClient = None

ROOT = Path(__file__).resolve().parent.parent
HOUR = 3600


def still(path, seconds):
    """A tiny local video of the given length: one frame a second, so an hour encodes in a moment."""
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-f", "lavfi", "-i", "color=c=black:s=32x32:r=1", "-f", "lavfi", "-i", "anullsrc=r=8000:cl=mono",
                    "-t", str(seconds), "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", "-b:a", "8k", str(path)], check=True)
    return path


class DurationLimitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        cls.at_limit = still(Path(cls.folder.name)/"hour.mp4", HOUR)
        cls.over = still(Path(cls.folder.name)/"over.mp4", HOUR+5)

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def test_local_files_and_so_every_export_stop_at_sixty_minutes_unless_the_setting_is_raised(self):
        with patch.dict(os.environ, {"CLIPR_LONG_FORM":"0"}, clear=False):
            os.environ.pop("CLIPR_MAX_SECONDS", None)
            self.assertAlmostEqual(media.probe(self.at_limit)["duration"], HOUR, delta=1.5)
            with self.assertRaisesRegex(ValueError, "Unsupported video duration"):
                media.probe(self.over)
        with patch.dict(os.environ, {"CLIPR_MAX_SECONDS": str(4*HOUR)}):
            self.assertGreater(media.probe(self.over)["duration"], HOUR)

    def test_native_video_analysis_refuses_over_sixty_minutes_before_any_request(self):
        args = argparse.Namespace(url="https://youtu.be/OHOpb2fS-cM", duration=HOUR+1, min_duration=15, max_duration=60, min_coverage=0.6)
        with patch("engine.youtube.Router", side_effect=AssertionError("the router was reached")), \
             patch("engine.youtube.client", side_effect=AssertionError("a provider client was made")):
            with self.assertRaisesRegex(ValueError, "maximum 60 minutes"):
                youtube.execute(args)

    def test_the_local_transcript_allows_four_hours_and_the_highlight_stage_has_no_limit_of_its_own(self):
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("CLIPR_LOCAL_MAX_SECONDS", None)
            self.assertEqual(workspace.limits()["maxSourceSeconds"], 4*HOUR)
        words = lambda at: [dict(text=f"word{at}", start=at, end=at+0.5), dict(text="ends.", start=at+0.5, end=at+1.0)]
        long = dict(version=transcript.VERSION, source=dict(durationSeconds=4*HOUR),
                    segments=[dict(start=float(at), end=at+1.0, text=f"word{at} ends.", words=words(float(at))) for at in range(0, 4*HOUR, 30)])
        rows = highlights.rows(long)
        spans = highlights.windows(rows)
        self.assertEqual(rows[-1]["end"], 4*HOUR-29.0)
        self.assertGreaterEqual(len(spans), 8)                       # read in parts of at most thirty minutes
        self.assertEqual((spans[0][0], spans[-1][1]), (0, len(rows)-1))

    def test_the_new_project_form_uses_shared_policy(self):
        page = (ROOT/"apps"/"web"/"app"/"studio.tsx").read_text(encoding="utf-8")
        self.assertIn("limits?.englishSeconds", page)
        self.assertIn("limits.nativeSeconds", page)

    @unittest.skipUnless(TestClient, "Install requirements-app.txt for Studio tests")
    def test_studio_refuses_a_project_over_sixty_minutes_on_every_route_and_an_upload_over_it(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"CLIPR_LONG_FORM":"0", "CLIPR_STUDIO_DIR": str(Path(tmp)/"studio"), "CLIPR_STATE_DIR": str(Path(tmp)/"ai")}), \
             TestClient(app) as client:
            make = lambda seconds: client.post("/api/projects", json=dict(url="https://youtu.be/OHOpb2fS-cM", duration=seconds))
            self.assertEqual(make(HOUR+1).status_code, 422)
            project = make(HOUR)
            self.assertEqual(project.status_code, 201, project.text)
            # A file over the limit cannot be attached, so nothing over it reaches the transcript route or an export.
            with self.over.open("rb") as file:
                refused = client.post("/api/projects/"+project.json()["id"]+"/assets", data={"kind": "source", "rights": "true"}, files={"file": ("over.mp4", file)})
            self.assertEqual(refused.status_code, 422, refused.text)
            self.assertIn("duration", refused.text.lower())

    @unittest.skipUnless(TestClient, "Install requirements-app.txt for Studio tests")
    def test_long_form_is_english_only_and_never_reaches_native_analysis(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,{"CLIPR_STUDIO_DIR":tmp,"CLIPR_LONG_FORM":"1"}), TestClient(app) as client:
            self.assertEqual(client.get("/api/status").json()["limits"]["englishSeconds"],4*HOUR)
            def make(language,duration):
                return client.post("/api/projects",json=dict(title="Local podcast",duration=duration,config=dict(language=language)))
            self.assertEqual(make("ml",HOUR+1).status_code,422)
            self.assertEqual(make("en",4*HOUR+1).status_code,422)
            created = make("en",4*HOUR)
            self.assertEqual(created.status_code,201,created.text)
            self.assertEqual(client.post("/api/projects/"+created.json()["id"]+"/analysis",json={"consent":True}).status_code,422)
            self.assertGreater(media.probe(self.over)["duration"],HOUR)


if __name__ == "__main__":
    unittest.main()
