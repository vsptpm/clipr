"""YouTube Discover (DSC-001 to DSC-006): search, filters, quota, caching, deduplication, retention and isolation.

Every test uses a fake transport or the labelled sample mode; no request reaches YouTube.
"""
import json
import os
import sqlite3
import tempfile
import threading
import time
import unittest
import urllib.parse
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient

KEY = "AIzaTESTKEY-never-shown-0123456789"


def video(vid, **over):
    item = dict(id=vid, snippet=dict(title=f"Title {vid} & more", channelId="UC" + "a"*22, channelTitle="Chan",
                                     publishedAt="2026-12-01T00:00:00Z", defaultAudioLanguage="ml",
                                     thumbnails=dict(medium=dict(url=f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg",
                                                                 width=320, height=180))),
                contentDetails=dict(duration="PT30M"), statistics=dict(viewCount="100", likeCount="5",
                                                                       commentCount="2"),
                status=dict(license="creativeCommon"))
    for key, value in over.items():
        item[key] = value
    return item


class FakeYouTube:
    def __init__(self):
        self.calls = []
        self.videos = {}
        self.pages = {}
        self.fail = None
        self.delay = 0

    def __call__(self, url, headers, timeout):
        parsed = urllib.parse.urlsplit(url)
        params = dict(urllib.parse.parse_qsl(parsed.query))
        method = parsed.path.rsplit("/", 1)[-1]
        self.calls.append((method, params, dict(headers), url))
        if self.delay:
            time.sleep(self.delay)
        if self.fail:
            return self.fail()
        if method == "search":
            page = self.pages.get(params.get("pageToken", ""), dict(items=[], nextPageToken=None))
            return 200, json.dumps(page).encode()
        if method == "videos":
            ids = params["id"].split(",")
            return 200, json.dumps(dict(items=[self.videos[i] for i in ids if i in self.videos])).encode()
        if method == "i18nLanguages":
            return 200, json.dumps(dict(items=[dict(id="en")])).encode()
        if method == "channels":
            return 200, json.dumps(dict(items=[dict(id="UC" + "b"*22, snippet=dict(title="Found"),
                                                    statistics=dict(subscriberCount="10", videoCount="3"))])).encode()
        return 404, b"{}"


def result(vid, title=None):
    return dict(id=dict(kind="youtube#video", videoId=vid),
                snippet=dict(title=title or f"Search &amp; {vid}", channelId="UC" + "a"*22, channelTitle="Chan"))


class DiscoverTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)/"studio"
        env = mock.patch.dict(os.environ, {"CLIPR_STUDIO_DIR": str(self.root), "CLIPR_STATE_DIR":
                                           str(Path(self.temp.name)/"state"), "CLIPR_YOUTUBE_API_KEY": KEY,
                                           "CLIPR_YOUTUBE_MOCK": "", "CLIPR_DISCOVER_LIVE": "1"})
        env.start()
        self.addCleanup(env.stop)
        from studio import api, discover
        self.discover = discover
        self.fake = FakeYouTube()
        patch = mock.patch.object(discover, "transport", self.fake)
        patch.start()
        self.addCleanup(patch.stop)
        self.client = TestClient(api.app)
        self.client.post("/api/discover/accept", json={"version": discover.TERMS_VERSION})
        ids = [f"vid{n:08d}" for n in range(6)]
        for vid in ids:
            self.fake.videos[vid] = video(vid)
        self.fake.pages[""] = dict(items=[result(v) for v in ids[:3]], nextPageToken="NEXT1",
                                   pageInfo=dict(totalResults=6))
        self.fake.pages["NEXT1"] = dict(items=[result(v) for v in ids[3:]], prevPageToken="PREV0")

    def search(self, **body):
        return self.client.post("/api/discover/search", json={"q": "malayalam vlog", **body})

    def methods(self):
        return [call[0] for call in self.fake.calls]

    # Search, pagination and filters

    def test_search_returns_details_and_pages(self):
        first = self.search().json()
        self.assertEqual([i["id"] for i in first["items"]], ["vid00000000", "vid00000001", "vid00000002"])
        item = first["items"][0]
        self.assertEqual(item["title"], "Title vid00000000 & more")          # from videos.list, unmodified
        self.assertEqual((item["views"], item["likes"], item["comments"]), (100, 5, 2))
        self.assertEqual((item["durationSeconds"], item["license"], item["declaredAudioLanguage"]),
                         (1800, "creativeCommon", "ml"))
        self.assertEqual(item["url"], "https://www.youtube.com/watch?v=vid00000000")
        self.assertEqual(first["nextPageToken"], "NEXT1")
        self.assertEqual(self.methods(), ["search", "videos"])
        second = self.search(pageToken="NEXT1").json()
        self.assertEqual([i["id"] for i in second["items"]], ["vid00000003", "vid00000004", "vid00000005"])
        self.assertEqual((second["nextPageToken"], second["prevPageToken"]), (None, "PREV0"))
        self.assertEqual(self.fake.calls[2][1]["pageToken"], "NEXT1")

    def test_filters_map_to_youtube_parameters(self):
        self.search(channelId="UC" + "c"*22, publishedAfter="2026-11-01", publishedBefore="2026-12-01",
                    language="ml", region="in", category="22", creativeCommons=True, order="viewCount", pageSize=10)
        params = self.fake.calls[0][1]
        self.assertEqual(params["type"], "video")
        self.assertEqual(params["channelId"], "UC" + "c"*22)
        self.assertEqual((params["publishedAfter"], params["publishedBefore"]),
                         ("2026-11-01T00:00:00Z", "2026-12-01T23:59:59Z"))
        self.assertEqual((params["relevanceLanguage"], params["regionCode"], params["videoCategoryId"]),
                         ("ml", "IN", "22"))
        self.assertEqual((params["videoLicense"], params["order"], params["maxResults"]),
                         ("creativeCommon", "viewCount", "10"))
        self.assertNotIn("videoDuration", params)

    def test_creative_commons_off_sends_no_licence_filter_and_recent_days(self):
        self.search(creativeCommons=False, recentDays=30)
        params = self.fake.calls[0][1]
        self.assertNotIn("videoLicense", params)
        self.assertRegex(params["publishedAfter"], r"^\d{4}-\d\d-\d\dT00:00:00Z$")

    def test_duration_range_is_applied_to_details_and_reported(self):
        self.fake.videos["vid00000001"] = video("vid00000001", contentDetails=dict(duration="PT2M"))
        self.fake.videos["vid00000002"] = video("vid00000002", contentDetails=dict(duration="PT1H30M"))
        body = self.search(minMinutes=5, maxMinutes=60).json()
        self.assertEqual([i["id"] for i in body["items"]], ["vid00000000"])
        self.assertEqual(body["hiddenByDuration"], 2)
        self.assertNotIn("videoDuration", self.fake.calls[0][1])       # 5 to 60 spans YouTube's buckets
        self.search(minMinutes=25, maxMinutes=90)
        self.assertEqual(self.fake.calls[2][1]["videoDuration"], "long")

    def test_invalid_parameters_are_refused_before_any_request(self):
        for body in ({"q": ""}, {"order": "rating"}, {"channelId": "nope"}, {"publishedAfter": "1/1/2026"},
                     {"minMinutes": 30, "maxMinutes": 5}, {"region": "IND"}, {"pageToken": "bad token!"}):
            with self.subTest(body=body):
                self.assertEqual(self.client.post("/api/discover/search", json={"q": "x", **body}).status_code, 400)
        self.assertEqual(self.fake.calls, [])

    # Missing metadata

    def test_missing_metadata_is_none_and_listed(self):
        bare = dict(id="vid00000000", snippet=dict(title="Bare"), contentDetails=dict(duration="P0D"),
                    statistics=dict(viewCount="7"), status=dict())
        self.fake.videos["vid00000000"] = bare
        del self.fake.videos["vid00000001"]                           # removed between search and details
        items = {i["id"]: i for i in self.search().json()["items"]}
        first = items["vid00000000"]
        self.assertEqual((first["likes"], first["comments"], first["durationSeconds"], first["license"],
                          first["declaredAudioLanguage"], first["thumbnail"]), (None,)*6)
        self.assertIn("likes", first["missing"])
        gone = items["vid00000001"]
        self.assertFalse(gone["available"])
        self.assertEqual(gone["title"], "Search & vid00000001")        # search snippet, HTML entities decoded
        self.assertIsNone(gone["views"])

    def test_no_derived_metric_is_returned(self):
        item = self.search().json()["items"][0]     # exactly YouTube's fields plus Clipr's own saved/project flags
        self.assertEqual(set(item), {"id", "url", "title", "channelId", "channelTitle", "channelUrl", "thumbnail",
                                     "publishedAt", "durationSeconds", "views", "likes", "comments",
                                     "declaredAudioLanguage", "declaredLanguage", "license", "live", "available",
                                     "missing", "project", "saved"})

    # Credentials, quota and failures

    def test_key_is_sent_only_in_a_header_and_never_returned(self):
        body = self.search().text
        method, params, headers, url = self.fake.calls[0]
        self.assertEqual(headers["X-Goog-Api-Key"], KEY)
        self.assertNotIn(KEY, url)
        self.assertNotIn("key", params)
        self.assertNotIn(KEY, body)
        status = self.client.get("/api/discover/status").json()
        self.assertTrue(status["configured"])
        self.assertNotIn(KEY, json.dumps(status))
        self.assertNotIn(KEY, (self.root/"discover.sqlite3").read_bytes().decode("latin-1"))

    def test_not_configured(self):
        with mock.patch.dict(os.environ, {"CLIPR_YOUTUBE_API_KEY": ""}):
            response = self.search()
            self.assertEqual(response.status_code, 409)
            self.assertIn("CLIPR_YOUTUBE_API_KEY", response.json()["detail"])
            self.assertFalse(self.client.get("/api/discover/status").json()["configured"])
        self.assertEqual(self.fake.calls, [])

    def test_invalid_key(self):
        self.fake.fail = lambda: (400, json.dumps(dict(error=dict(code=400, message="API key not valid. Please pass "
                                  "a valid API key.", errors=[dict(reason="badRequest")]))).encode())
        response = self.search()
        self.assertEqual(response.status_code, 401)
        self.assertIn("rejected the API key", response.json()["detail"])
        self.assertNotIn(KEY, response.text)

    def test_youtube_quota_exhausted(self):
        self.fake.fail = lambda: (403, json.dumps(dict(error=dict(code=403, message=f"quota {KEY}",
                                  errors=[dict(reason="quotaExceeded")]))).encode())
        response = self.search()
        self.assertEqual(response.status_code, 429)
        self.assertIn("quota", response.json()["detail"])
        self.assertIn("midnight Pacific", response.json()["detail"])
        self.assertNotIn(KEY, response.text)

    def test_local_budget_refuses_before_sending(self):
        self.assertEqual(self.client.post("/api/discover/settings", json={"searchBudget": 1}).status_code, 200)
        self.assertEqual(self.search().status_code, 200)
        response = self.search(q="another search")
        self.assertEqual(response.status_code, 429)
        self.assertIn("budget of 1 searches is used up", response.json()["detail"])
        self.assertEqual(self.methods(), ["search", "videos"])            # the second search was never sent
        quota = self.client.get("/api/discover/status").json()["quota"]
        self.assertEqual((quota["search"]["used"], quota["units"]["used"]), (1, 1))
        self.assertEqual(self.client.post("/api/discover/settings", json={"searchBudget": 101}).status_code, 400)

    def test_network_failure_is_clear_and_not_cached(self):
        def down():
            raise OSError("connection refused")
        self.fake.fail = down
        response = self.search()
        self.assertEqual(response.status_code, 502)
        self.assertIn("could not be reached", response.json()["detail"])
        self.fake.fail = None
        self.assertEqual(self.search().status_code, 200)                  # nothing cached from the failure

    def test_non_json_answer(self):
        self.fake.fail = lambda: (200, b"<html>")
        self.assertEqual(self.search().status_code, 502)

    # Caching and deduplication

    def test_identical_search_is_served_from_cache(self):
        self.search()
        again = self.search().json()
        self.assertTrue(again["cached"])
        self.assertEqual(self.methods(), ["search", "videos"])

    def test_cache_expires(self):
        self.search()
        later = time.time() + self.discover.SEARCH_TTL + 60
        with mock.patch("studio.discover.time.time", return_value=later):
            self.search()
        self.assertEqual(self.methods().count("search"), 2)

    def test_concurrent_identical_requests_send_one(self):
        self.fake.delay = 0.3
        results = []
        def run():
            results.append(self.discover.fetch("search", dict(q="same", type="video"), kind="search"))
        threads = [threading.Thread(target=run) for _ in range(5)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(len(results), 5)
        self.assertEqual(self.methods(), ["search"])
        self.assertEqual(self.discover.quota_status()["search"]["used"], 1)

    def test_api_data_older_than_30_days_is_removed(self):
        self.search()
        self.client.post("/api/discover/watchlist/vid00000000")
        self.client.post("/api/discover/watchlist/vid00000000", json={"note": "Ask the creator", "reviewed": True})
        self.client.post("/api/discover/watchlist/vid00000001")             # no note: nothing to keep
        entry = self.client.get("/api/discover/watchlist").json()[0]
        self.assertTrue(entry["details"]["title"].startswith("Title vid0000000"))
        later = time.time() + 31*86400
        with mock.patch("studio.discover.time.time", return_value=later):
            self.assertEqual(self.client.get("/api/discover/watchlist").json(), [])   # IDs deleted too (DSC-009)
            kept = self.client.get("/api/discover/notes").json()
        self.assertEqual([n["text"] for n in kept], ["Ask the creator"])  # the owner's note, kept apart
        self.assertNotIn("vid00000000", json.dumps(kept))
        with closing_db(self.root) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM watch").fetchone()[0], 0)
            self.assertNotIn(b"vid00000000", b"".join(bytes(str(r), "utf8") for r in db.execute("SELECT * FROM notes")))
        with closing_db(self.root) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM cache WHERE fetched<?", (later-30*86400,)).fetchone()[0],
                             0)

    # Watchlist, channels, presets, connection test

    def test_watchlist_and_duplicate_project_detection(self):
        project = self.client.post("/api/projects", json={"duration": 60, "title": "Existing", "local": True}).json()
        from studio.store import database
        with database() as db:
            db.execute("UPDATE projects SET video=? WHERE id=?", ("vid00000001", project["id"]))
        items = {i["id"]: i for i in self.search().json()["items"]}
        self.assertEqual(items["vid00000001"]["project"]["id"], project["id"])
        self.assertIsNone(items["vid00000000"]["project"])
        self.assertEqual(self.client.post("/api/discover/watchlist/vid00000001").status_code, 200)
        self.assertTrue({i["id"]: i for i in self.search().json()["items"]}["vid00000001"]["saved"])
        listed = self.client.get("/api/discover/watchlist").json()
        self.assertEqual(listed[0]["project"]["id"], project["id"])
        self.assertEqual(self.client.delete("/api/discover/watchlist/vid00000001").status_code, 200)
        self.assertEqual(self.client.get("/api/discover/watchlist").json(), [])
        self.assertEqual(self.client.post("/api/discover/watchlist/bad").status_code, 400)

    def test_refresh_and_connection_test_need_confirmation(self):
        self.search()
        self.client.post("/api/discover/watchlist/vid00000000")
        calls = len(self.fake.calls)
        self.assertEqual(self.client.post("/api/discover/watchlist/refresh", json={}).status_code, 400)
        self.assertEqual(self.client.post("/api/discover/test", json={}).status_code, 400)
        self.assertEqual(len(self.fake.calls), calls)
        del self.fake.videos["vid00000000"]                              # now unavailable on YouTube
        self.client.post("/api/discover/watchlist/vid00000000", json={"note": "Mine"})
        refreshed = self.client.post("/api/discover/watchlist/refresh", json={"confirm": True}).json()
        self.assertEqual((refreshed["refreshed"], refreshed["unavailable"]), (0, 1))
        self.assertEqual(self.client.get("/api/discover/watchlist").json(), [])    # gone from YouTube: deleted
        self.assertEqual([n["text"] for n in self.client.get("/api/discover/notes").json()], ["Mine"])
        tested = self.client.post("/api/discover/test", json={"confirm": True}).json()
        self.assertTrue(tested["ok"])
        self.client.post("/api/discover/test", json={"confirm": True})
        self.assertEqual(self.methods().count("i18nLanguages"), 2)        # a test is never answered from cache

    def test_channels(self):
        self.assertEqual(self.client.post("/api/discover/channels", json={"query": "@somecreator"}).status_code, 400)
        saved = self.client.post("/api/discover/channels", json={"query": "https://www.youtube.com/@somecreator",
                                                                 "confirm": True}).json()
        self.assertEqual(saved["id"], "UC" + "b"*22)
        self.assertEqual(self.fake.calls[-1][1]["forHandle"], "@somecreator")
        self.assertEqual(self.client.get("/api/discover/channels").json()[0]["details"]["title"], "Found")
        self.assertEqual(self.client.post("/api/discover/channels", json={"query": "https://evil.example/@x",
                                                                          "confirm": True}).status_code, 400)
        self.assertEqual(self.client.delete(f"/api/discover/channels/{saved['id']}").status_code, 200)

    def test_preset_version_upgrade_replaces_builtins_and_keeps_owner_presets(self):
        from studio import discover
        with discover.closing(discover._db()) as db:                      # a store seeded by the first version
            db.execute("INSERT INTO presets VALUES ('builtin-0', 'Old', ?, 1, 0)",
                       (json.dumps(dict(q="malayalam vlog", recentDays=30)),))
            db.execute("INSERT INTO presets VALUES ('builtin-7', 'Old 7', '{}', 1, 7)")
            db.execute("INSERT INTO presets VALUES ('mine', 'Mine', ?, 0, 99)", (json.dumps(dict(q="x")),))
            db.execute("INSERT INTO settings VALUES ('presetsSeeded', '1')")
            db.commit()
        presets = self.client.get("/api/discover/presets").json()
        builtin = [p for p in presets if p["builtin"]]
        self.assertEqual(len(builtin), len(discover.BUILTIN_PRESETS))
        self.assertNotIn("Old", [p["name"] for p in presets])
        self.assertTrue(all(p["params"]["recentDays"] == 365 for p in builtin))
        self.assertIn("mine", [p["id"] for p in presets])                    # the owner's own preset survives
        self.client.delete("/api/discover/presets/builtin-3")                # removing a built-in sticks
        self.assertNotIn("builtin-3", [p["id"] for p in self.client.get("/api/discover/presets").json()])

    def test_live_requests_refused_without_the_live_switch(self):
        with mock.patch.dict(os.environ, {"CLIPR_DISCOVER_LIVE": ""}):
            status = self.client.get("/api/discover/status").json()
            self.assertTrue(status["configured"])
            self.assertFalse(status["live"])
            self.assertEqual(status["liveVariable"], "CLIPR_DISCOVER_LIVE")
            for response in (self.client.post("/api/discover/search", json={"q": "malayalam vlog"}),
                             self.client.post("/api/discover/test", json={"confirm": True})):
                self.assertEqual(response.status_code, 403)
                self.assertIn("DSC-010", response.text)
                self.assertNotIn(KEY, response.text)
            self.assertEqual(self.fake.calls, [])                             # nothing reached YouTube
            with mock.patch.dict(os.environ, {"CLIPR_YOUTUBE_MOCK": "1"}):  # sample mode is unaffected
                self.assertEqual(self.client.post("/api/discover/search", json={"q": "malayalam vlog"})
                                 .status_code, 200)
            self.assertEqual(self.fake.calls, [])

    def test_presets_default_to_owner_preferences(self):
        presets = self.client.get("/api/discover/presets").json()
        self.assertEqual({p["params"]["language"] for p in presets}, {"ml", "en"})
        for preset in presets:
            params = preset["params"]
            self.assertTrue(params["creativeCommons"])
            self.assertEqual(params["recentDays"], 365)
            long_form = any(word in preset["name"].lower() for word in ("podcast", "interview"))
            self.assertEqual((params["minMinutes"], params["maxMinutes"]), (10, 120) if long_form else (5, 60))
            self.assertNotIn("channelId", params)
        self.assertGreaterEqual(len(presets), 15)
        names = " ".join(p["name"] for p in presets)
        for word in ("vlogs", "fitness", "podcasts", "travel", "family", "cooking", "gym", "interview"):
            self.assertIn(word, names)
        made = self.client.post("/api/discover/presets", json={"name": "Mine", "params": {"q": "kerala food",
                                "order": "date", "channelId": "UC" + "d"*22}}).json()
        self.assertNotIn("channelId", made["params"])                      # presets never keep a channel ID
        self.assertIn(made["id"], [p["id"] for p in self.client.get("/api/discover/presets").json()])
        self.assertEqual(self.client.post("/api/discover/presets", json={"name": "Bad", "params": {"order": "x"}})
                         .status_code, 400)
        self.client.delete(f"/api/discover/presets/{made['id']}")
        self.assertEqual(len(self.client.get("/api/discover/presets").json()), len(presets))

    # Isolation from the media pipeline and from other sites

    def test_discover_never_downloads_or_creates_projects(self):
        self.search()
        self.client.post("/api/discover/watchlist/vid00000000")
        from studio.store import database
        with database() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM projects").fetchone()[0], 0)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM jobs").fetchone()[0], 0)
        self.assertTrue(all(call[3].startswith("https://www.googleapis.com/youtube/v3/") for call in self.fake.calls))
        from studio import api
        discover_routes = [route.path for route in api.app.routes if getattr(route, "path", "").startswith(
            "/api/discover")]
        self.assertFalse([path for path in discover_routes if "download" in path or "project" in path])

    def test_studio_schema_untouched(self):
        self.search()
        with closing_db(self.root, "studio.sqlite3") as db:
            tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        self.assertFalse(tables & {"cache", "watch", "channels", "presets", "quota"})

    def test_cross_site_requests_refused(self):
        self.assertEqual(self.client.get("/api/discover/watchlist", headers={"Sec-Fetch-Site": "cross-site"})
                         .status_code, 403)
        self.assertEqual(self.client.post("/api/discover/search", json={"q": "x"},
                                          headers={"Origin": "https://evil.example"}).status_code, 403)
        self.assertEqual(self.fake.calls, [])

    def test_sample_mode_needs_no_key_and_sends_nothing(self):
        with mock.patch.dict(os.environ, {"CLIPR_YOUTUBE_API_KEY": "", "CLIPR_YOUTUBE_MOCK": "1"}):
            body = self.search().json()
            self.assertTrue(body["sample"])
            self.assertTrue(body["items"])
            self.assertTrue(all("Sample" in item["title"] for item in body["items"]))
            self.assertFalse(self.client.get("/api/discover/status").json()["configured"])
            self.assertEqual(self.discover.quota_status()["search"]["used"], 0)
        self.assertEqual(self.fake.calls, [])


    def test_terms_must_be_accepted_before_any_request(self):
        with closing_db(self.root) as db:
            db.execute("DELETE FROM settings WHERE key='termsAccepted'")
            db.commit()
        response = self.search()
        self.assertEqual(response.status_code, 403)
        self.assertIn("terms and privacy policy", response.json()["detail"])
        self.assertEqual(self.client.post("/api/discover/test", json={"confirm": True}).status_code, 403)
        self.assertEqual(self.fake.calls, [])
        self.assertIsNone(self.client.get("/api/discover/status").json()["accepted"])
        self.assertEqual(self.client.post("/api/discover/accept", json={"version": "old"}).status_code, 400)
        recorded = self.client.post("/api/discover/accept", json={"version": self.discover.TERMS_VERSION}).json()
        self.assertEqual(recorded["version"], self.discover.TERMS_VERSION)
        self.assertEqual(self.client.get("/api/discover/status").json()["accepted"]["at"], recorded["at"])
        self.assertEqual(self.search().status_code, 200)

    def test_delete_all_discover_data(self):
        self.search()
        self.client.post("/api/discover/watchlist/vid00000000")
        self.client.post("/api/discover/presets", json={"name": "Mine", "params": {"q": "x"}})
        self.assertEqual(self.client.post("/api/discover/delete-all", json={}).status_code, 400)
        self.assertTrue(self.client.post("/api/discover/delete-all", json={"confirm": True}).json()["deleted"])
        self.assertEqual(self.client.get("/api/discover/watchlist").json(), [])
        self.assertFalse(any(not p["builtin"] for p in self.client.get("/api/discover/presets").json()))
        status = self.client.get("/api/discover/status").json()
        self.assertEqual((status["cacheEntries"], status["quota"]["search"]["used"]), (0, 1))   # quota kept

    def test_documented_auth_error_reason(self):
        self.fake.fail = lambda: (401, json.dumps(dict(error=dict(code=401, message="Invalid Credentials",
                                  errors=[dict(reason="authError")]))).encode())
        self.assertEqual(self.search().status_code, 401)

def closing_db(root, name="discover.sqlite3"):
    from contextlib import closing
    return closing(sqlite3.connect(root/name))


if __name__ == "__main__":
    unittest.main()
