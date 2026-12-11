"""UIX-057: the original YouTube address of a project, shown in the header and copyable. A YouTube project's comes from
its video ID; a project made from a local file can be given one, without becoming a YouTube project."""
import os
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient


class OriginalUrlTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.env = patch.dict(os.environ, {"CLIPR_STUDIO_DIR": self.folder.name, "CLIPR_STATE_DIR": self.folder.name+"/ai", "GEMINI_API_KEY": ""})
        self.env.start()
        from studio.api import app, database
        self.database = database
        self.client = TestClient(app).__enter__()

    def tearDown(self):
        self.client.__exit__(None, None, None)
        self.env.stop()
        self.folder.cleanup()

    def make(self, url=""):
        return self.client.post("/api/projects", json=dict(url=url, title="p", duration=120, config={"language": "ml"})).json()

    def detail(self, key):
        return self.client.get(f"/api/projects/{key}").json()

    def test_a_youtube_project_shows_its_own_address(self):
        project = self.make("https://youtu.be/4Xm_oTR58Jo")
        self.assertEqual((self.detail(project["id"])["originalUrl"], self.detail(project["id"])["originalUrlFrom"]),
                         ("https://www.youtube.com/watch?v=4Xm_oTR58Jo", "source"))
        listed = next(p for p in self.client.get("/api/projects").json() if p["id"] == project["id"])
        self.assertEqual(listed["originalUrl"], "https://www.youtube.com/watch?v=4Xm_oTR58Jo")
        refused = self.client.put(f"/api/projects/{project['id']}/original-url", json={"url": "https://youtu.be/aaaaaaaaaaa"})
        self.assertEqual(refused.status_code, 409, "its link comes from its source")

    def test_a_local_project_can_be_given_an_address_and_stays_local(self):
        project = self.make()
        key = project["id"]
        self.assertEqual((self.detail(key)["originalUrl"], self.detail(key)["originalUrlFrom"]), (None, None))
        for given in ("https://youtu.be/4Xm_oTR58Jo", "https://www.youtube.com/watch?v=4Xm_oTR58Jo&t=60s", "  https://m.youtube.com/watch?v=4Xm_oTR58Jo  "):
            answer = self.client.put(f"/api/projects/{key}/original-url", json={"url": given})
            self.assertEqual(answer.status_code, 200, answer.text)
            self.assertEqual(answer.json(), {"originalUrl": "https://www.youtube.com/watch?v=4Xm_oTR58Jo", "originalUrlFrom": "owner"})
        after = self.detail(key)
        self.assertEqual((after["originalUrl"], after["originalUrlFrom"]), ("https://www.youtube.com/watch?v=4Xm_oTR58Jo", "owner"))
        self.assertEqual(after["video"], project["video"], "still a local project: analysis routes and source unchanged")
        self.assertTrue(after["video"].startswith("local-"))
        self.assertEqual(self.client.put(f"/api/projects/{key}/original-url", json={"url": ""}).json(), {"originalUrl": None, "originalUrlFrom": None})
        self.assertIsNone(self.detail(key)["originalUrl"])

    def test_only_youtube_addresses_are_accepted(self):
        key = self.make()["id"]
        for bad in ("http://youtu.be/4Xm_oTR58Jo", "https://vimeo.com/123", "not a url", "https://www.youtube.com/watch?v=", "javascript:alert(1)"):
            self.assertEqual(self.client.put(f"/api/projects/{key}/original-url", json={"url": bad}).status_code, 422, bad)
        self.assertIsNone(self.detail(key)["originalUrl"])
        self.assertEqual(self.client.put("/api/projects/missing/original-url", json={"url": "https://youtu.be/4Xm_oTR58Jo"}).status_code, 404)

    def test_a_project_without_a_video_reference_has_no_address_and_the_list_still_loads(self):
        key = self.make()["id"]
        with self.database() as db:
            db.execute("UPDATE projects SET video=NULL WHERE id=?", (key,))
        listed = self.client.get("/api/projects")
        self.assertEqual(listed.status_code, 200, listed.text)
        self.assertIsNone(next(p for p in listed.json() if p["id"] == key)["originalUrl"])
        self.assertEqual(self.client.put(f"/api/projects/{key}/original-url", json={"url": "https://youtu.be/4Xm_oTR58Jo"}).status_code, 409)

    def test_the_address_is_removed_with_its_project(self):
        key = self.make()["id"]
        self.client.put(f"/api/projects/{key}/original-url", json={"url": "https://youtu.be/4Xm_oTR58Jo"})
        self.assertEqual(self.client.delete(f"/api/projects/{key}").status_code, 200)
        with self.database() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM project_links").fetchone()[0], 0)


if __name__ == "__main__":
    unittest.main()
