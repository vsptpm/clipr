"""Spoken-language choice and evidence (LNG-001), the opt-in Sherpa backend (CAP-012) and the selection, grounding
and coverage reporting added in sprint 9 (EDT-006, BUG-002, EVD-018)."""
import json
import os
import struct
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

from engine import language, sherpa_backend
from engine.editorial_quality import description_grounding

try:
    from fastapi.testclient import TestClient
    from studio.api import app
    from studio.store import database, enqueue, selection_summary, speech_backend, transition
except ImportError:
    TestClient = None

VIDEO = "https://youtu.be/OHOpb2fS-cM"


class LanguageEvidenceTests(unittest.TestCase):
    def test_metadata_keeps_only_original_speech_tracks_and_no_urls(self):
        info = dict(language=None, title="New Home in Abu Dhabi", subtitles={},
                    automatic_captions={"ml-orig": [{"url": "https://x"}], "ml": [], "en": [], "fr": [], "de": []})
        found = language.metadata_evidence(info)
        self.assertEqual(found, dict(source="youtube-metadata", declared=None, manualSubtitles=[], automaticOriginal=["ml"]))
        self.assertNotIn("https", json.dumps(found))

    def test_title_is_never_evidence(self):
        # An English title with Malayalam original captions resolves to Malayalam only with enough evidence.
        result = language.resolve("auto", [language.metadata_evidence(dict(title="Day 3 vlog", automatic_captions={"ml-orig": []}))])
        self.assertEqual((result["selected"], result["status"], result["detected"]), ("und", "uncertain", "ml"))

    def test_auto_is_confident_only_with_agreeing_evidence(self):
        meta = language.metadata_evidence(dict(language="ml", automatic_captions={"ml-orig": []}))
        self.assertEqual(language.resolve("auto", [meta])["selected"], "ml")
        speech = dict(source="local-speech", heard=["en"], minimumProbability=0.95)
        disputed = language.resolve("auto", [meta, speech])
        self.assertEqual((disputed["selected"], disputed["status"]), ("und", "uncertain"))
        self.assertEqual(language.resolve("auto", [speech])["selected"], "en")
        weak = dict(source="local-speech", heard=["en"], minimumProbability=0.55)
        self.assertEqual(language.resolve("auto", [weak])["status"], "uncertain")
        self.assertEqual(language.resolve("auto", [])["status"], "none")

    def test_unsupported_detected_language_is_not_applied(self):
        result = language.resolve("auto", [dict(source="youtube-metadata", declared="ta", manualSubtitles=["ta"])])
        self.assertEqual((result["selected"], result["status"]), ("und", "uncertain"))

    def test_manual_choice_wins_and_conflict_is_reported(self):
        meta = language.metadata_evidence(dict(language="ml", automatic_captions={"ml-orig": []}))
        chosen = language.resolve("en", [meta])
        self.assertEqual((chosen["selected"], chosen["status"], chosen["conflict"]), ("en", "chosen", True))
        mixed = language.resolve("mixed", [meta])
        self.assertEqual((mixed["selected"], mixed["mixed"], mixed["conflict"]), ("ml", True, False))
        self.assertFalse(language.resolve("ml", [meta])["conflict"])

    def test_speech_evidence_ignores_declared_subtitle_languages_and_non_detecting_backends(self):
        declared = dict(language=dict(detected="en", detectedBy="declared"), chunks=[])
        self.assertIsNone(language.speech_evidence(declared))
        heard = dict(language=dict(detected="en", detectedBy="recogniser"), origin=dict(model="faster-whisper:small"),
                     chunks=[dict(language="en", probability=0.97), dict(language="en", probability=0.91)])
        self.assertEqual(language.speech_evidence(heard)["minimumProbability"], 0.91)

    def test_legacy_projects_keep_their_creation_language(self):
        self.assertEqual(language.legacy_choice(dict(language="en")), "en")
        self.assertEqual(language.legacy_choice(dict(language="en", language_choice="mixed")), "mixed")
        with self.assertRaises(ValueError):
            language.resolve("ta")


FAKE_WORKER = r'''
import json, sys, base64
print(json.dumps(dict(ready=True)), flush=True)
for line in sys.stdin:
    raw = base64.b64decode(line.strip())
    print(json.dumps(dict(text="  വാക്ക്   ഒന്ന് ", tokens=["▁വാ", "ക്ക്"], timestamps=[0.04, 0.32])), flush=True)
'''


def silent_wav(path, seconds=3):
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(16000)
        wav.writeframes(struct.pack("<h", 0)*int(16000*seconds))


class SherpaBackendTests(unittest.TestCase):
    def test_missing_artifacts_are_reported_exactly_and_nothing_is_downloaded(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"CLIPR_STUDIO_SHERPA_MODEL": tmp}):
            (Path(tmp)/"tokens.txt").write_text("x")
            state = sherpa_backend.status(check_runtime=False)
            self.assertFalse(state["available"])
            self.assertIn("model.int8.onnx is missing", state["missing"])
            self.assertIn("tokens.txt has 1 bytes, expected 67,605", state["missing"])
            self.assertIn("197,595,555 bytes", state["requirements"])
            self.assertIn("owner approval", state["requirements"])
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("CLIPR_STUDIO_SHERPA_MODEL", None)
            self.assertEqual(sherpa_backend.status()["missing"][0], "CLIPR_STUDIO_SHERPA_MODEL is not set")

    def test_segments_keep_speech_region_times_and_token_points_as_provenance(self):
        with tempfile.TemporaryDirectory() as tmp:
            worker = Path(tmp)/"fake_worker.py"
            worker.write_text(FAKE_WORKER, encoding="utf-8")
            raw = struct.pack("<h", 0)*16000*4
            with sherpa_backend.Session(tmp, command=[sys.executable, "-I", str(worker)]) as session:
                rows = sherpa_backend.recognise_pcm(session, raw, regions=[(8000, 24000), (40000, 56000)])
        self.assertEqual([(row["start"], row["end"]) for row in rows], [(0.5, 1.5), (2.5, 3.5)])
        self.assertEqual(rows[0]["text"], "വാക്ക് ഒന്ന്")
        self.assertEqual(rows[0]["timing"], "speech-region")
        self.assertNotIn("words", rows[0])
        self.assertEqual(rows[0]["native"]["provenance"], "recognised-token-point")
        self.assertEqual(rows[0]["native"]["relativeTo"], "segment-start")

    def test_silence_is_never_decoded(self):
        with tempfile.TemporaryDirectory() as tmp:
            audio = Path(tmp)/"silence.wav"
            silent_wav(audio)

            class Refuse:
                def decode(self, *_):
                    raise AssertionError("silence reached the recogniser")
            self.assertEqual(sherpa_backend.recognise_pcm(Refuse(), sherpa_backend.read_pcm(audio)), [])

    def test_long_speech_regions_are_split_into_bounded_windows(self):
        with patch("faster_whisper.vad.get_speech_timestamps", return_value=[dict(start=0, end=16000*30)]):
            import numpy as np
            regions = sherpa_backend.speech_regions(np.zeros(16000*30, dtype=np.float32))
        self.assertEqual([(a/16000, b/16000) for a, b in regions], [(0, 12), (12, 24), (24, 30)])

    def test_backend_is_registered_and_identity_needs_the_pinned_files(self):
        from engine.transcript import BACKENDS
        self.assertIn("sherpa-int8", BACKENDS)
        with tempfile.TemporaryDirectory() as tmp, self.assertRaises(ValueError):
            sherpa_backend.identity(tmp)

    def test_studio_uses_sherpa_only_after_opt_in_and_keeps_english_on_whisper(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"CLIPR_STUDIO_DIR": str(Path(tmp)/"studio")}):
            os.environ.pop("CLIPR_STUDIO_WHISPER_MODEL", None)
            os.environ.pop("CLIPR_STUDIO_SHERPA_MODEL", None)
            off = speech_backend(dict(language="ml", language_choice="ml"))
            self.assertFalse(off["available"])
            self.assertIn("CLIPR_STUDIO_SHERPA_MODEL is not set", off["reason"])
            ready = dict(sherpa_backend.status(False), available=True, missing=[])
            with patch.dict(os.environ, {"CLIPR_STUDIO_SHERPA_MODEL": tmp}), patch("engine.sherpa_backend.status", return_value=ready):
                chosen = speech_backend(dict(language="ml", language_choice="mixed"))
                self.assertEqual((chosen["backend"], chosen["experimental"]), ("sherpa-int8", True))
                self.assertIn("English words in mixed speech", chosen["reason"])
                from studio.store import speech_arguments
                self.assertEqual(speech_arguments(dict(language="ml"), "--backend")[-2:], ["--backend", "sherpa-int8"])
                self.assertNotEqual(speech_backend(dict(language="en"))["backend"], "sherpa-int8")
            self.assertIn("undetermined", speech_backend(dict(language="und", language_choice="auto"))["reason"])


class ReportingTests(unittest.TestCase):
    def test_shortfall_separates_provider_nominations_from_local_rejection(self):
        report = dict(clips=[dict(title="kept")], stories=[], attempts=[
            dict(status="failed"),
            dict(status="ok", rejectedClips=1, rejectedStories=0,
                 rejectionReasons=["Clip 1016–1076 s: Clip exceeds source or requested duration bounds"])])
        found = selection_summary(report, 5)
        self.assertEqual((found["nominated"], found["rejected"], found["shown"], found["shortfall"]), (2, 1, 1, 4))
        self.assertIn("Provider nominated 2 of 5", found["sentence"])
        self.assertIn("1016–1076 s", found["sentence"])
        self.assertIsNone(selection_summary(dict(attempts=[dict(status="failed")]), 5))

    def test_unobserved_descriptions_are_labelled_not_asserted(self):
        self.assertEqual(description_grounding(dict(summary="A tour of the bedrooms"))["status"], "unverified")
        self.assertEqual(description_grounding(dict(transcriptExcerpt="we made it"))["status"], "transcript")
        located = description_grounding(dict(editorialGrounding=dict(status="located-observations", observationOrigins=["model"])))
        self.assertFalse(located["verified"])
        reviewed = description_grounding(dict(editorialGrounding=dict(status="located-observations", observationOrigins=["reviewed"])))
        self.assertTrue(reviewed["verified"])

    def test_coverage_accepts_youtube_whole_second_rounding_only(self):
        from engine.evidence_coverage import SETTINGS, compatible
        from engine import shot_index
        index = dict(version=shot_index.VERSION, summary=dict(complete=True),
                     source=dict(videoId="v", revision="r", stream=dict(containerSeconds=957.498)))
        self.assertEqual(compatible(index, dict(videoId="v", revision="r", durationSeconds=958.0), SETTINGS), [])
        self.assertIn("duration-mismatch", compatible(index, dict(videoId="v", revision="r", durationSeconds=959.0), SETTINGS))


@unittest.skipUnless(TestClient, "Install requirements-app.txt for Studio tests")
class StudioLanguageTests(unittest.TestCase):
    def environment(self, tmp):
        return patch.dict(os.environ, {"CLIPR_STUDIO_DIR": str(Path(tmp)/"studio"), "CLIPR_STATE_DIR": str(Path(tmp)/"ai")})

    def test_auto_without_evidence_asks_instead_of_guessing(self):
        with tempfile.TemporaryDirectory() as tmp, self.environment(tmp), TestClient(app) as client:
            project = client.post("/api/projects", json=dict(url=VIDEO, title="Malayalam vlog", duration=200,
                                                             config=dict(language="en", language_choice="auto"))).json()
            self.assertEqual(project["config"]["language"], "und")
            info = client.get("/api/projects/"+project["id"]).json()["language"]
            self.assertEqual((info["choice"], info["applied"], info["status"]), ("auto", "und", "none"))
            self.assertFalse(info["recognition"]["available"])
            refused = client.post(f"/api/projects/{project['id']}/transcript-highlights", json=dict(consent=True, localOnly=True))
            self.assertEqual(refused.status_code, 409)
            self.assertIn("Choose the spoken language", refused.json()["detail"])
            refused = client.post(f"/api/projects/{project['id']}/analysis", json=dict(consent=True))
            self.assertEqual(refused.status_code, 409)

    def test_download_evidence_resolves_auto_and_flags_a_wrong_manual_choice(self):
        with tempfile.TemporaryDirectory() as tmp, self.environment(tmp), TestClient(app) as client:
            project = client.post("/api/projects", json=dict(url=VIDEO, duration=200)).json()
            key = project["id"]
            meta = dict(duration=200, languageEvidence=language.metadata_evidence(
                dict(language="ml", automatic_captions={"ml-orig": [], "en": []})))
            with database() as db:
                db.execute("UPDATE projects SET source='a.mp4' WHERE id=?", (key,))
                db.execute("INSERT INTO asset_metadata VALUES(?,?,?)", ("a.mp4", key, json.dumps(meta)))
            info = client.get("/api/projects/"+key).json()["language"]
            # Created before the choice existed: English, kept, and the disagreement shown.
            self.assertEqual((info["choice"], info["applied"], info["legacy"], info["conflict"]), ("en", "en", True, True))
            changed = client.put(f"/api/projects/{key}/language", json=dict(choice="auto")).json()
            self.assertEqual((changed["language"]["applied"], changed["changed"]), ("ml", True))
            self.assertIn("transcript", changed["invalidated"])
            with database() as db:
                self.assertEqual(db.execute("SELECT source FROM projects WHERE id=?", (key,)).fetchone()[0], "a.mp4")
            same = client.put(f"/api/projects/{key}/language", json=dict(choice="ml")).json()
            self.assertEqual((same["changed"], same["invalidated"]), (False, []))
            self.assertEqual(client.put(f"/api/projects/{key}/language", json=dict(choice="ta")).status_code, 422)

    def test_language_change_retires_old_transcripts_and_refuses_stale_retries_and_active_jobs(self):
        with tempfile.TemporaryDirectory() as tmp, self.environment(tmp), TestClient(app) as client:
            key = client.post("/api/projects", json=dict(url=VIDEO, duration=200)).json()["id"]
            with database() as db:
                db.execute("UPDATE projects SET source='a.mp4' WHERE id=?", (key,))
                config = json.loads(db.execute("SELECT config FROM projects WHERE id=?", (key,)).fetchone()[0])
                job = enqueue(db, key, "transcript-highlights", dict(source="a.mp4", subtitles=None, config=config, localOnly=True))
                transition(db, job, "completed", "completed")
            folder = Path(tmp)/"studio"/"jobs"/job
            folder.mkdir(parents=True)
            (folder/"transcript.json").write_text(json.dumps(dict(segments=[], coverage=dict(unread=[]))), encoding="utf-8")
            self.assertTrue(client.get("/api/projects/"+key).json()["hasTranscript"])
            self.assertEqual(client.put(f"/api/projects/{key}/language", json=dict(choice="ml")).status_code, 200)
            self.assertFalse(client.get("/api/projects/"+key).json()["hasTranscript"])
            self.assertTrue((folder/"transcript.json").is_file())       # kept on disk, no longer used
            with database() as db:
                failed = enqueue(db, key, "analysis", dict(config=config))
                transition(db, failed, "failed", "failed")
            stale = client.post(f"/api/jobs/{failed}/retry")
            self.assertEqual(stale.status_code, 409)
            self.assertIn("language changed", stale.json()["detail"])
            with database() as db:
                enqueue(db, key, "render", dict(config=config))
            busy = client.put(f"/api/projects/{key}/language", json=dict(choice="en"))
            self.assertEqual(busy.status_code, 409)

    def test_existing_english_workflow_is_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp, self.environment(tmp), TestClient(app) as client:
            project = client.post("/api/projects", json=dict(url=VIDEO, duration=200, config=dict(language="en"))).json()
            self.assertEqual(project["config"]["language"], "en")
            self.assertNotIn("language_choice", project["config"])
            mixed = client.post("/api/projects", json=dict(url=VIDEO, duration=200, config=dict(language_choice="mixed"))).json()
            self.assertEqual((mixed["config"]["language"], mixed["config"]["language_choice"]), ("ml", "mixed"))
            long_auto = client.post("/api/projects", json=dict(url=VIDEO, duration=3700, config=dict(language_choice="auto")))
            self.assertEqual(long_auto.status_code, 422)

    def test_creation_preflight_suggests_from_saved_metadata_without_a_request_or_an_override(self):
        # UIX-038: the suggestion comes from a download already on file for the same video, never from the title,
        # adds no network request to the oEmbed preflight and changes no project's language.
        with tempfile.TemporaryDirectory() as tmp, self.environment(tmp), TestClient(app) as client:
            earlier = client.post("/api/projects", json=dict(url=VIDEO, duration=200, config=dict(language_choice="en"))).json()
            meta = dict(duration=200, languageEvidence=language.metadata_evidence(
                dict(language="ml", title="Day in my life in English", automatic_captions={"ml-orig": [], "en": []})))
            with database() as db:
                db.execute("UPDATE projects SET source='a.mp4' WHERE id=?", (earlier["id"],))
                db.execute("INSERT INTO asset_metadata VALUES(?,?,?)", ("a.mp4", earlier["id"], json.dumps(meta)))
            oembed = dict(videoId="OHOpb2fS-cM", title="Day in my life in English", author="A channel", authorUrl="")
            with patch("studio.api.public_metadata", return_value=dict(oembed)) as lookup, \
                    patch("urllib.request.urlopen", side_effect=AssertionError("extra request")):
                found = client.get("/api/youtube/metadata", params={"url": VIDEO}).json()
            self.assertEqual(lookup.call_count, 1)
            suggestion = found["languageSuggestion"]
            self.assertEqual((suggestion["language"], suggestion["name"]), ("ml", "Malayalam"))
            self.assertIn("uploader declared ml", suggestion["reasons"])
            self.assertIn("YouTube original-language captions in ml", suggestion["reasons"])
            self.assertFalse(any("title" in reason.lower() for reason in suggestion["reasons"]))
            # The explicit English choice on file stays English, with the conflict reported for UIX-039.
            info = client.get("/api/projects/"+earlier["id"]).json()
            self.assertEqual((info["config"]["language_choice"], info["language"]["applied"], info["language"]["conflict"]),
                             ("en", "en", True))
            # A video never downloaded here, or with weak metadata, gets no suggestion.
            other = dict(oembed, videoId="dQw4w9WgXcQ")
            with patch("studio.api.public_metadata", return_value=other):
                self.assertIsNone(client.get("/api/youtube/metadata", params={"url": "https://youtu.be/dQw4w9WgXcQ"})
                                  .json()["languageSuggestion"])
            weak = dict(duration=200, languageEvidence=language.metadata_evidence(dict(language="ml", automatic_captions={"en-orig": []})))
            with database() as db:
                db.execute("UPDATE asset_metadata SET metadata=? WHERE name='a.mp4'", (json.dumps(weak),))
            with patch("studio.api.public_metadata", return_value=dict(oembed)):
                self.assertIsNone(client.get("/api/youtube/metadata", params={"url": VIDEO}).json()["languageSuggestion"])

    def test_early_suggestion_for_a_new_url_from_one_cached_metadata_lookup(self):
        # UIX-042: a video never downloaded here gets a suggestion from one metadata lookup (mocked here: no network).
        # One lookup runs at a time; a second request for the same video answers "pending" at once instead of waiting;
        # the confident answer is cached; an explicit choice is never changed.
        import threading
        import studio.api as api
        info = dict(id="AAAAAAAAAAA", language="ml", automatic_captions={"ml-orig": [], "en": []}, formats=[{"url": "x"}])
        url = "https://youtu.be/AAAAAAAAAAA"
        with tempfile.TemporaryDirectory() as tmp, self.environment(tmp), TestClient(app) as client, \
                patch("urllib.request.urlopen", side_effect=AssertionError("no other request")):
            chosen = client.post("/api/projects", json=dict(url=url, duration=200, config=dict(language_choice="en"))).json()
            calls, started, gate = [], threading.Event(), threading.Event()
            def lookup(identifier):
                calls.append(identifier)
                started.set()
                gate.wait(5)
                return language.metadata_evidence(info)
            with patch("studio.api.lookup_language_metadata", side_effect=lookup):
                first = []
                thread = threading.Thread(target=lambda: first.append(client.get("/api/youtube/language", params={"url": url}).json()))
                thread.start()
                self.assertTrue(started.wait(5))
                same = client.get("/api/youtube/language", params={"url": url}).json()
                other = client.get("/api/youtube/language", params={"url": "https://youtu.be/ZZZZZZZZZZZ"}).json()
                gate.set()
                thread.join(10)
                again = client.get("/api/youtube/language", params={"url": url}).json()
            self.assertEqual(calls, ["AAAAAAAAAAA"], "one lookup for concurrent and repeated requests")
            self.assertEqual((same["lookup"], same["languageSuggestion"]), ("pending", None))
            self.assertEqual(other["lookup"], "busy", "one lookup at a time across Studio")
            self.assertEqual((first[0]["lookup"], first[0]["languageSuggestion"]["language"]), ("looked-up", "ml"))
            self.assertEqual((again["lookup"], again["languageSuggestion"]["language"]), ("cached", "ml"))
            self.assertIn("no media downloaded", again["languageSuggestion"]["source"])
            files = list((Path(tmp)/"studio"/"language-lookups").glob("*.json"))
            self.assertEqual(len(files), 1)
            saved = json.loads(files[0].read_text())
            self.assertEqual(saved["videoId"], "AAAAAAAAAAA")
            self.assertNotIn("AAAAAAAAAAA", files[0].name, "the file name is a hash, safe on case-insensitive disks")
            self.assertNotIn("formats", json.dumps(saved), "only the language facts are kept")
            # The explicit English choice is untouched by the suggestion.
            self.assertEqual(client.get("/api/projects/"+chosen["id"]).json()["config"]["language_choice"], "en")
            # The oEmbed preflight still makes no lookup of its own.
            with patch("studio.api.public_metadata", return_value=dict(videoId="BBBBBBBBBBB", title="t")), \
                    patch("studio.api.lookup_language_metadata", side_effect=AssertionError("preflight looked up")):
                self.assertIsNone(client.get("/api/youtube/metadata", params={"url": "https://youtu.be/BBBBBBBBBBB"}).json()["languageSuggestion"])

    def test_early_suggestion_cache_is_case_safe_checks_its_id_and_expires_weak_answers(self):
        import studio.api as api
        strong = language.metadata_evidence(dict(language="ml", automatic_captions={"ml-orig": []}))
        weak = language.metadata_evidence(dict(language="ml", automatic_captions={"en-orig": []}))
        with tempfile.TemporaryDirectory() as tmp, self.environment(tmp), TestClient(app) as client:
            ask = lambda video: client.get("/api/youtube/language", params={"url": "https://youtu.be/"+video}).json()
            with patch("studio.api.lookup_language_metadata", return_value=strong):
                self.assertEqual(ask("caseCASE123")["lookup"], "looked-up")
            with patch("studio.api.lookup_language_metadata", return_value=None) as lookup:
                self.assertEqual(ask("CASEcase123")["lookup"], "looked-up", "IDs differing by case are separate videos")
                self.assertEqual(ask("caseCASE123")["languageSuggestion"]["language"], "ml")
                self.assertEqual(lookup.call_count, 1)
            # A file holding another ID, or JSON that is not an object, is a miss, not an error.
            path = api._lookup_file("FFFFFFFFFFF")
            path.write_text(json.dumps(dict(videoId="GGGGGGGGGGG", evidence=strong, at=1e12)))
            with patch("studio.api.lookup_language_metadata", return_value=None) as lookup:
                self.assertEqual(ask("FFFFFFFFFFF")["lookup"], "looked-up")
            path.write_text("[1, 2]")
            with patch("studio.api.lookup_language_metadata", return_value=None) as lookup:
                answer = client.get("/api/youtube/language", params={"url": "https://youtu.be/FFFFFFFFFFF"})
                self.assertEqual((answer.status_code, answer.json()["lookup"]), (200, "looked-up"))
            # A weak answer is kept for 6 hours, then asked again; a confident one is kept.
            with patch("studio.api.lookup_language_metadata", return_value=weak) as lookup:
                self.assertIsNone(ask("HHHHHHHHHHH")["languageSuggestion"], "weak metadata suggests nothing")
                self.assertEqual(ask("HHHHHHHHHHH")["lookup"], "cached")
                self.assertEqual(lookup.call_count, 1)
            stale = json.loads(api._lookup_file("HHHHHHHHHHH").read_text())
            stale["at"] -= api.LOOKUP_WEAK_TTL_SECONDS+1
            api._lookup_file("HHHHHHHHHHH").write_text(json.dumps(stale))
            with patch("studio.api.lookup_language_metadata", return_value=weak) as lookup:
                self.assertEqual(ask("HHHHHHHHHHH")["lookup"], "looked-up")
            strong_file = json.loads(api._lookup_file("caseCASE123").read_text())
            strong_file["at"] -= 30*24*3600
            api._lookup_file("caseCASE123").write_text(json.dumps(strong_file))
            self.assertEqual(ask("caseCASE123")["lookup"], "cached", "a confident answer does not expire")

    def test_early_suggestion_failures_deadline_and_switch(self):
        import threading
        import studio.api as api
        with tempfile.TemporaryDirectory() as tmp, self.environment(tmp), TestClient(app) as client:
            ask = lambda video: client.get("/api/youtube/language", params={"url": "https://youtu.be/"+video}).json()
            with patch("studio.api.lookup_language_metadata", side_effect=OSError("offline")) as lookup:
                for _ in range(2):
                    self.assertEqual((ask("CCCCCCCCCCC")["languageSuggestion"], ask("CCCCCCCCCCC")["lookup"]), (None, "failed"))
                self.assertEqual(lookup.call_count, 1, "a failed lookup is not repeated in the same run")
            # A lookup past its deadline is abandoned; the request answers at once and the slot frees when it ends.
            release = threading.Event()
            def slow(identifier):
                release.wait(5)
                return None
            with patch("studio.api.lookup_language_metadata", side_effect=slow), patch.object(api, "LOOKUP_DEADLINE_SECONDS", 0.2):
                self.assertEqual(ask("DDDDDDDDDDD")["lookup"], "timed-out")
                self.assertEqual(ask("IIIIIIIIIII")["lookup"], "busy", "the abandoned lookup still holds the only slot")
                release.set()
                for _ in range(50):
                    if not api._lookups_running:
                        break
                    threading.Event().wait(0.05)
            with patch("studio.api.lookup_language_metadata", return_value=None):
                self.assertEqual(ask("IIIIIIIIIII")["lookup"], "looked-up", "the slot is free again")
            # The memory of failures is bounded.
            with patch.object(api, "LOOKUP_FAILED_LIMIT", 3):
                for index in range(5):
                    api._remember_failure(f"J{index}")
                self.assertLessEqual(len(api._lookups_failed), 3)
                self.assertNotIn("J0", api._lookups_failed)
            with patch.dict(os.environ, {"CLIPR_LANGUAGE_LOOKUP": "0"}), \
                    patch("studio.api.lookup_language_metadata", side_effect=AssertionError("lookup while switched off")):
                self.assertEqual(ask("EEEEEEEEEEE")["lookup"], "disabled")
            self.assertEqual(client.get("/api/youtube/language", params={"url": "https://example.com/x"}).status_code, 422)
        api._lookups_failed.clear()

    def test_smart_offline_languages_come_from_the_api_and_the_refusal_names_the_language(self):
        # UIX-040: the UI reads the supported list from the project detail; the refusal names the applied language.
        from studio.api import SMART_LANGUAGES
        with tempfile.TemporaryDirectory() as tmp, self.environment(tmp), TestClient(app) as client:
            hindi = client.post("/api/projects", json=dict(url=VIDEO, duration=200, config=dict(language_choice="hi"))).json()
            refused = client.get("/api/projects/"+hindi["id"]).json()["language"]["smartOffline"]
            self.assertEqual((refused["languages"], refused["offered"]), (list(SMART_LANGUAGES), False))
            self.assertIn("set to Hindi", refused["reason"])
            self.assertIn("Source assets › Change language", refused["reason"])
            for choice in ("mixed", "ml", "en"):                    # EDT-034 adds English
                project = client.post("/api/projects", json=dict(url=VIDEO, duration=200, config=dict(language_choice=choice))).json()
                offered = client.get("/api/projects/"+project["id"]).json()["language"]["smartOffline"]
                self.assertEqual((choice, offered["offered"], offered["reason"]), (choice, True, None))
            changed = client.put(f"/api/projects/{project['id']}/language", json=dict(choice="hi")).json()["language"]
            self.assertIn("set to Hindi", changed["smartOffline"]["reason"])


if __name__ == "__main__":
    unittest.main()
