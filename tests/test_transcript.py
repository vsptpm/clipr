import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import stages, transcript, workspace
from engine.workspace import Cancelled

from transcript_support import bursts, make_source, tone_recogniser

ROOT = Path(__file__).resolve().parents[1]
ENGLISH = "1\n00:00:01,000 --> 00:00:04,000\nWelcome back to the show.\n\n2\n01:10:05,500 --> 01:10:09,000\nThat was the last question.\n"
MALAYALAM = "WEBVTT\n\n00:00:02.000 --> 00:00:05.000\nഇന്ന് നമ്മൾ ഒരു പുതിയ വിഷയം സംസാരിക്കുന്നു\n\n02:30:00.000 --> 02:30:04.000\nഅടുത്ത ആഴ്ച വീണ്ടും കാണാം\n"
MIXED = "1\n00:00:01,000 --> 00:00:04,000\nഇത് ഒരു നല്ല podcast episode ആണ്\n\n2\n00:00:05,000 --> 00:00:08,000\nSubscribe ചെയ്യാൻ മറക്കരുത് please\n"


class Base(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp(prefix="transcript-test-")).resolve()
        self.addCleanup(shutil.rmtree, self.folder, True)
        self.temp = self.folder/"temp"
        self.temp.mkdir()
        env = {"CLIPR_TEMP_DIR": str(self.temp), "CLIPR_TRANSCRIPT_CHUNK_SECONDS": "30", "CLIPR_TRANSCRIPT_OVERLAP_SECONDS": "6"}
        patcher = patch.dict(os.environ, env)
        patcher.start()
        self.addCleanup(patcher.stop)
        os.environ.pop("CLIPR_YOUTUBE_TOKEN", None)
        self.store = stages.Store(self.folder/"stages.sqlite3")
        self.addCleanup(self.store.close)

    def subtitles(self, text, name="captions.srt"):
        path = self.folder/name
        path.write_text(text, encoding="utf-8")
        return path

    def leftovers(self):
        return sorted(path.name for path in self.temp.iterdir())


class ImportTests(Base):
    def test_english_subtitles_become_the_contract_and_are_cached(self):
        path = self.subtitles(ENGLISH)
        result = transcript.build(subtitles=path, duration=7200, video="abcdefghijk", language="en", store=self.store)
        self.assertEqual(result["version"], "transcript-v1")
        self.assertEqual([(s["start"], s["end"], s["text"]) for s in result["segments"]],
                         [(1.0, 4.0, "Welcome back to the show."), (4205.5, 4209.0, "That was the last question.")])
        self.assertEqual(result["origin"]["kind"], "subtitle-file")
        self.assertFalse(result["origin"]["automatic"])
        self.assertEqual(result["timing"], dict(unit="source-seconds", words="none"))
        self.assertTrue(all("words" not in segment for segment in result["segments"]))      # none are invented
        self.assertIsNone(result["confidence"])
        self.assertEqual((result["language"]["detected"], result["language"]["detectedBy"], result["language"]["mixed"]), ("en", "declared", False))
        self.assertEqual(result["language"]["scripts"], {"LATIN": 1.0})
        self.assertEqual(result["coverage"]["lastSeconds"], 4209.0)
        self.assertEqual((result["cache"]["status"], result["complete"]), ("miss", True))
        again = transcript.build(subtitles=path, duration=7200, video="abcdefghijk", language="en", store=self.store)
        self.assertEqual(again["cache"]["status"], "hit")
        self.assertEqual(again["segments"], result["segments"])
        changed = self.subtitles(ENGLISH.replace("show", "programme"))
        self.assertEqual(transcript.build(subtitles=changed, duration=7200, video="abcdefghijk", language="en", store=self.store)["cache"]["status"], "miss")
        self.assertEqual(transcript.build(subtitles=changed, duration=7200, video="abcdefghijk", language="en", store=self.store, refresh=True)["cache"]["status"], "miss")

    def test_malayalam_and_mixed_language_are_described_from_the_text(self):
        malayalam = transcript.build(subtitles=self.subtitles(MALAYALAM, "ml.vtt"), automatic=True, duration=3*3600, video="abcdefghijk",
                                     language="ml", store=self.store)
        self.assertEqual(malayalam["language"]["scripts"], {"MALAYALAM": 1.0})
        self.assertFalse(malayalam["language"]["mixed"])
        self.assertTrue(malayalam["origin"]["automatic"])
        self.assertEqual(malayalam["segments"][1]["start"], 9000.0)
        self.assertEqual(malayalam["segments"][0]["script"], "MALAYALAM")
        mixed = transcript.build(subtitles=self.subtitles(MIXED, "mixed.srt"), duration=600, video="abcdefghijk", language="auto", store=self.store)
        self.assertTrue(mixed["language"]["mixed"])
        self.assertEqual(set(mixed["language"]["scripts"]), {"MALAYALAM", "LATIN"})
        self.assertEqual((mixed["language"]["requested"], mixed["language"]["detected"]), ("auto", None))   # not guessed from the script

    def test_invalid_times_are_dropped_and_counted_and_a_malformed_file_is_refused(self):
        text = ("1\n00:00:05,000 --> 00:00:03,000\nEnds before it starts\n\n2\n00:00:06,000 --> 00:00:09,000\nGood one\n\n"
                "3\n00:20:00,000 --> 00:20:05,000\nPast the end of the source\n\n4\n00:00:10,000 --> 00:00:12,000\n♪♪\n\n"
                "5\n00:00:08,000 --> 00:00:11,000\nOverlaps the good one\n\n6\n00:00:08,000 --> 00:00:11,000\nOverlaps the good one\n\n"
                "7\n00:09:58,000 --> 00:10:04,000\nRuns over the end\n")
        result = transcript.build(subtitles=self.subtitles(text), duration=600, video="abcdefghijk", language="en", store=self.store)
        self.assertEqual([(s["start"], s["end"], s["text"]) for s in result["segments"]],
                         [(6.0, 8.0, "Good one"), (8.0, 11.0, "Overlaps the good one"), (598.0, 600.0, "Runs over the end")])
        self.assertEqual(result["dropped"], dict(invalidTime=1, outsideSource=1, empty=1, duplicate=1, trimmedOverlaps=1))
        broken = self.subtitles("1\n00:00:0x,000 --> 00:00:03,000\nBad stamp\n", "broken.srt")
        with self.assertRaisesRegex(ValueError, "subtitle-file: ValueError: Invalid subtitle timestamp"):
            transcript.build(subtitles=broken, duration=600, video="abcdefghijk", language="en", store=self.store)
        self.assertEqual(self.store.status(self.store.db.execute("SELECT id FROM runs ORDER BY created DESC").fetchone()[0])["state"], "failed")

    def test_missing_captions_name_every_route_that_was_unavailable(self):
        with self.assertRaisesRegex(ValueError, "give the source duration"):
            transcript.build(language="en", store=self.store)
        with self.assertRaises(ValueError) as caught:
            transcript.build(video="abcdefghijk", duration=600, language="ml", store=self.store)
        for reason in ("no subtitle file supplied", "no owner-authorised YouTube captions", "no local recogniser"):
            self.assertIn(reason, str(caught.exception))

    def test_owner_captions_are_read_through_the_existing_provider(self):
        listing = json.dumps(dict(items=[dict(id="t1", snippet=dict(status="serving", language="ml", trackKind="ASR", lastUpdated="x"))]))
        answers = iter([listing, MALAYALAM])
        with patch.dict(os.environ, {"CLIPR_YOUTUBE_TOKEN": "test-token"}), \
                patch("engine.providers.YouTubeCaptionProvider.fetch", lambda self, *args: next(answers)):
            result = transcript.build(video="abcdefghijk", duration=3*3600, language="ml", store=self.store,
                                      caption_cache=self.folder/"captions.sqlite3")
        self.assertEqual((result["origin"]["kind"], result["origin"]["automatic"], len(result["segments"])), ("youtube-captions", True, 2))
        self.assertEqual(result["timing"]["words"], "none")


class StitchTests(unittest.TestCase):
    def test_overlapping_chunks_keep_each_sentence_once(self):
        script = [(2, 6, "one"), (20, 26, "two"), (27, 33, "three spans the edge"), (34, 39, "four"), (50, 55, "five")]
        def heard(span):
            rows = []
            for a, b, text in script:
                if b <= span[0] or a >= span[1]:
                    continue
                cut = a < span[0] or b > span[1]
                rows.append(dict(start=max(a, span[0]), end=min(b, span[1]), text=text[:len(text)//2] if cut else text))
            return rows
        spans = [(0, 30), (24, 54), (48, 60)]
        joined, report = transcript.stitch([(span, heard(span)) for span in spans])
        self.assertEqual([(s["start"], s["end"], s["text"]) for s in joined], [(a, b, text) for a, b, text in script])
        self.assertEqual(report["joins"][0], dict(overlap=[24, 30], cut=26))        # at the end of a sentence heard whole
        self.assertGreater(report["duplicatesRemoved"], 0)
        shuffled, _ = transcript.stitch([(span, list(reversed(heard(span)))) for span in reversed(spans)])
        self.assertEqual(shuffled, joined)

    def test_duplicate_text_near_a_boundary_is_removed_and_different_text_is_kept(self):
        first = [dict(start=10, end=14, text="So that is the point."), dict(start=25.2, end=28.4, text="And then we moved on")]
        second = [dict(start=25.0, end=28.5, text="and then we moved on."), dict(start=28.6, end=31, text="Next question")]
        joined, report = transcript.stitch([((0, 30), first), ((24, 54), second)])
        self.assertEqual([s["text"] for s in joined], ["So that is the point.", "And then we moved on", "Next question"])
        other = [dict(start=25.0, end=28.5, text="Completely different words"), dict(start=28.6, end=31, text="Next question")]
        kept, _ = transcript.stitch([((0, 30), first), ((24, 54), other)])
        self.assertEqual(len(kept), 3)
        self.assertEqual(transcript.stitch([])[0], [])
        alone, report = transcript.stitch([((0, 30), first), ((30, 60), second)])    # no overlap: nothing to remove
        self.assertEqual((len(alone), report["duplicatesRemoved"]), (4, 0))

    def test_measured_words_survive_and_are_never_created(self):
        with_words = [dict(start=1, end=3, text="hello there", words=[dict(start=1, end=1.8, text="hello"), dict(start=2, end=3, text="there")])]
        without = [dict(start=40, end=43, text="segment only")]
        joined, _ = transcript.stitch([((0, 30), with_words), ((24, 54), without)])
        segments, _ = transcript.clean(joined, 60)
        result = transcript.assemble(dict(sha256="x"), 60, "en", dict(kind="local-recognition"), segments, {})
        self.assertEqual(result["timing"]["words"], "recognised")
        self.assertEqual(len(result["segments"][0]["words"]), 2)
        self.assertNotIn("words", result["segments"][1])
        trimmed, dropped = transcript.clean([dict(with_words[0]), dict(start=2.5, end=5, text="next")], 60)
        self.assertEqual((trimmed[0]["end"], [w["text"] for w in trimmed[0]["words"]], dropped["trimmedOverlaps"]), (2.5, ["hello", "there"], 1))
        nan = transcript.clean([dict(start=float("nan"), end=2, text="x"), dict(start=None, end=2, text="x"), dict(start=-1, end=2, text="x")], 60)
        self.assertEqual((nan[0], nan[1]["invalidTime"]), ([], 3))

    def test_the_existing_recogniser_is_asked_for_measured_words(self):
        word = types.SimpleNamespace(start=0.5, end=0.9, word=" hello", probability=0.8)
        heard = [types.SimpleNamespace(start=0.5, end=2.0, text=" hello there", avg_logprob=-0.2, words=[word]),
                 types.SimpleNamespace(start=3.0, end=4.0, text=" no words here", avg_logprob=-1.0, words=None)]
        asked = {}

        class Model:
            def __init__(self, path, **options):
                asked["options"] = options
            def transcribe(self, audio, **options):
                asked["transcribe"] = options
                return iter(heard), types.SimpleNamespace(language="ml", language_probability=0.91)

        folder = Path(tempfile.mkdtemp(prefix="model-test-"))
        self.addCleanup(shutil.rmtree, folder, True)
        with patch.dict(sys.modules, {"faster_whisper": types.SimpleNamespace(WhisperModel=Model)}):
            result = transcript.whisper_recogniser(folder)("audio.wav", "auto", (0, 30), lambda: False)
            with self.assertRaises(Cancelled):
                transcript.whisper_recogniser(folder)("audio.wav", "ml-IN", (0, 30), lambda: True)
        self.assertEqual(asked["transcribe"], dict(language="ml", word_timestamps=True, vad_filter=True,
                                                   vad_parameters=dict(min_silence_duration_ms=5000, speech_pad_ms=1000)))
        with patch.dict(os.environ, {"CLIPR_SPEECH_FILTER": "0"}):
            from engine.providers import speech_options
            self.assertEqual(speech_options(), dict(word_timestamps=True))        # the filter can be turned off
        self.assertTrue(asked["options"]["local_files_only"])                       # nothing is downloaded
        self.assertEqual((result["language"], result["probability"]), ("ml", 0.91))
        self.assertEqual(result["segments"][0]["words"], [dict(start=0.5, end=0.9, text="hello", probability=0.8)])
        self.assertNotIn("words", result["segments"][1])
        with self.assertRaisesRegex(ValueError, "model directory"):
            transcript.whisper_recogniser(folder/"missing")("audio.wav", "en", (0, 30), lambda: False)


@unittest.skipUnless(shutil.which("ffmpeg"), "FFmpeg is required")
class RecognitionTests(Base):
    DURATION = 100

    @classmethod
    def setUpClass(cls):
        cls.media = Path(tempfile.mkdtemp(prefix="transcript-media-")).resolve()
        cls.source = cls.media/"tones.mp4"
        make_source(cls.source, cls.DURATION)
        cls.other = cls.media/"tones-shifted.mp4"
        make_source(cls.other, cls.DURATION, shift=1.0)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.media, True)

    def build(self, recogniser, **options):
        return transcript.build(self.source, language="auto", recogniser=recogniser, model_id="tone-finder", store=self.store, **options)

    def check_times(self, result, source_shift=0.0):
        expected = [(a+source_shift, b+source_shift) for a, b in bursts(self.DURATION-source_shift)]
        found = [(s["start"], s["end"]) for s in result["segments"]]
        self.assertEqual(len(found), len(expected))                 # each sound once: nothing lost or doubled at a chunk edge
        for (a, b), (c, d) in zip(found, expected):
            self.assertLess(abs(a-c), 0.05)
            self.assertLess(abs(b-d), 0.05)

    def test_a_local_source_is_recognised_in_overlapping_chunks_with_source_times(self):
        recogniser = tone_recogniser()
        result = self.build(recogniser)
        self.check_times(result)
        spans = [tuple(chunk["span"]) for chunk in result["chunks"]]
        self.assertGreater(len(spans), 3)
        self.assertTrue(all(b-a <= 30+1e-6 for a, b in spans))
        self.assertTrue(all(c < b for (a, b), (c, d) in zip(spans, spans[1:])))       # they overlap
        self.assertEqual((spans[0][0], spans[-1][1]), (0, round(result["source"]["durationSeconds"], 3)))
        self.assertGreater(result["stitching"]["duplicatesRemoved"], 0)
        self.assertEqual(result["origin"], dict(kind="local-recognition", automatic=True, model="tone-finder"))
        self.assertEqual((result["language"]["detected"], result["language"]["detectedBy"]), ("ml", "recogniser"))
        self.assertEqual(result["timing"]["words"], "recognised")
        self.assertEqual(result["confidence"]["mean"], 0.9)
        self.assertTrue(all(abs(s["words"][0]["start"]-s["start"]) < 0.05 for s in result["segments"]))
        self.assertEqual(result["coverage"]["unread"], [])
        self.assertEqual(self.leftovers(), [])                       # no audio or folder left behind
        calls = len(recogniser.calls)
        again = self.build(recogniser)
        self.assertEqual((again["cache"]["status"], len(recogniser.calls)), ("hit", calls))
        self.assertEqual(again["segments"], result["segments"])

    def test_a_source_with_no_speech_gives_an_empty_transcript_not_an_error(self):
        quiet = lambda audio, language, span, cancelled: dict(language=None, probability=None, segments=[])
        result = transcript.build(self.source, language="auto", recogniser=quiet, model_id="hears-nothing", store=self.store)
        self.assertEqual((result["segments"], result["complete"], result["coverage"]["speechSeconds"]), ([], True, 0))
        self.assertEqual((result["timing"]["words"], result["confidence"], result["language"]["detected"]), ("none", None, None))
        self.assertEqual(result["coverage"]["longestGapSeconds"], result["source"]["durationSeconds"])
        self.assertEqual(transcript.build(self.source, language="auto", recogniser=quiet, model_id="hears-nothing", store=self.store)["cache"]["status"], "hit")
        lines = ["1", "00:00:01,000 --> 00:00:02,000", "♪♪", ""]
        empty = self.subtitles(chr(10).join(lines), "empty.srt")       # a caption file with nothing usable is still refused
        with self.assertRaisesRegex(ValueError, "no usable timed text"):
            transcript.build(subtitles=empty, duration=100, video="abcdefghijk", language="en", store=self.store)

    def test_the_speech_backend_is_chosen_by_name(self):
        made = []
        fake = (lambda model: made.append(model) or tone_recogniser(), lambda model: "other-backend:test")
        with patch.dict(transcript.BACKENDS, {"other": fake}):
            result = transcript.build(self.source, language="auto", model=self.media, backend="other", store=self.store)
            self.assertEqual((result["origin"]["model"], len(made)), ("other-backend:test", 1))
            self.check_times(result)
            with self.assertRaisesRegex(ValueError, "Unknown speech backend"):
                transcript.build(self.source, language="auto", model=self.media, backend="missing", store=self.store)
        self.assertEqual(sorted(transcript.BACKENDS), ["faster-whisper", "sherpa-int8"])   # sherpa-int8: opt-in experimental Malayalam

    def test_segment_only_recognition_reports_no_word_timing(self):
        result = self.build(tone_recogniser(words=False))
        self.assertEqual(result["timing"]["words"], "none")
        self.assertTrue(all("words" not in segment for segment in result["segments"]))

    def test_a_failed_chunk_is_reported_unread_and_only_it_is_retried(self):
        def fail(span, attempt):
            if span[0] > 0 and span[0] < 40 and attempt == 1:
                raise RuntimeError("recogniser crashed")
        recogniser = tone_recogniser(fail=fail)
        with self.assertRaisesRegex(ValueError, "local-recognition: ValueError: Recognition failed on 1 of"):
            self.build(recogniser)
        self.assertEqual(self.leftovers(), [])
        first = len(recogniser.calls)
        partial = None
        # The same failure with partial results allowed: a second recogniser that always fails that chunk.
        always = tone_recogniser(fail=lambda span, attempt: (_ for _ in ()).throw(RuntimeError("still broken")) if 0 < span[0] < 40 else None)
        with stages.Store(self.folder/"other.sqlite3") as other:
            partial = transcript.build(self.source, language="auto", recogniser=always, model_id="tone-finder", store=other, allow_partial=True, attempts=1)
            self.assertFalse(partial["complete"])
            self.assertEqual(len(partial["coverage"]["unread"]), 1)
            low, high = partial["coverage"]["unread"][0]
            self.assertTrue(0 < low < 40)
            self.assertIsNone(other.value(partial["cache"]["key"]))    # a partial transcript is never kept as finished
        result = self.build(recogniser)                                # resume: only the failed chunk runs again
        self.assertEqual(len(recogniser.calls), first+1)
        self.assertEqual(result["stages"]["reused"], len(result["chunks"])-1)
        self.check_times(result)

    def test_a_chunk_that_used_its_attempts_is_recognised_again_only_when_a_run_is_told_to(self):
        """LFA-013: a simulated recogniser failure. Finished chunks are never recognised twice."""
        state = dict(broken=True)
        def fail(span, attempt):
            if 0 < span[0] < 40 and state["broken"]:
                raise RuntimeError("recogniser crashed")
        recogniser = tone_recogniser(fail=fail)
        with self.assertRaisesRegex(ValueError, r"Recognition failed on 1 of \d+ chunks \(\d+ to \d+ s\).*Finished chunks are kept"):
            self.build(recogniser, attempts=1)
        first = len(recogniser.calls)
        state["broken"] = False                                       # the fault is gone, but the chunk has used its attempt
        with self.assertRaisesRegex(ValueError, "Recognition failed on 1 of"):
            self.build(recogniser, attempts=1)
        self.assertEqual(len(recogniser.calls), first)
        result = self.build(recogniser, attempts=1, retry_failed=True)
        self.assertEqual(len(recogniser.calls), first+1)
        self.assertTrue(result["complete"])
        self.assertEqual(result["stages"]["reused"], len(result["chunks"])-1)
        self.check_times(result)
        self.assertEqual(self.leftovers(), [])

    def test_cancellation_stops_quickly_keeps_finished_chunks_and_leaves_no_files(self):
        recogniser = tone_recogniser(delay=0.6)
        outcome = {}

        def runner():
            with stages.Store(self.folder/"stages.sqlite3") as store:
                try:
                    transcript.build(self.source, language="auto", recogniser=recogniser, model_id="tone-finder", store=store, run_id="job-1")
                except Cancelled:
                    outcome["stopped"] = time.monotonic()

        thread = threading.Thread(target=runner)
        thread.start()
        while len(recogniser.calls) < 2 and thread.is_alive():
            time.sleep(0.02)
        asked = time.monotonic()
        self.store.cancel("job-1")
        thread.join(20)
        self.assertIn("stopped", outcome)
        self.assertLess(outcome["stopped"]-asked, 2.0)
        self.assertEqual(self.leftovers(), [])
        status = self.store.status("job-1")
        self.assertEqual(status["state"], "cancelled")
        self.assertGreaterEqual(status["counts"]["completed"], 2)      # silence map and the first chunk
        self.assertEqual(status["counts"]["running"], 0)
        done = len(recogniser.calls)
        fast = tone_recogniser(recogniser.calls)
        result = transcript.build(self.source, language="auto", recogniser=fast, model_id="tone-finder", store=self.store, run_id="job-1")
        self.check_times(result)
        self.assertEqual(result["stages"]["reused"], 1)
        self.assertEqual(len(recogniser.calls), done+len(result["chunks"])-1)

    def test_a_killed_worker_is_resumed_without_repeating_finished_chunks_and_its_folder_is_swept(self):
        child = ("import sys; sys.path.insert(0, sys.argv[1])\n"
                 "from transcript_support import tone_recogniser\nfrom engine import transcript, stages\n"
                 "slow = lambda span, attempt: __import__('time').sleep(60) if span[0] > 40 else None\n"
                 "transcript.build(sys.argv[2], language='auto', recogniser=tone_recogniser(fail=slow), model_id='tone-finder',"
                 " store=stages.Store(sys.argv[3]), run_id='job-2')\n")
        process = subprocess.Popen([sys.executable, "-c", child, str(ROOT/"tests"), str(self.source), str(self.folder/"stages.sqlite3")],
                                   cwd=ROOT, env=dict(os.environ))
        try:
            deadline = time.monotonic()+60
            while time.monotonic() < deadline:
                counts = self.store.status("job-2")["counts"]
                if counts["completed"] >= 3 and counts["running"] >= 2:      # two chunks done, a third and the transcript running
                    break
                time.sleep(0.1)
            self.assertGreaterEqual(counts["completed"], 3)
            self.assertEqual(len(self.leftovers()), 1)
        finally:
            workspace.stop_tree(process)
            process.wait()
        self.assertEqual(len(self.leftovers()), 1)                    # the killed process could not clean up
        started = time.monotonic()
        recogniser = tone_recogniser()
        result = transcript.build(self.source, language="auto", recogniser=recogniser, model_id="tone-finder", store=self.store, run_id="job-2")
        self.check_times(result)
        self.assertEqual(result["stages"]["reused"], 2)
        self.assertEqual(len(recogniser.calls), len(result["chunks"])-2)
        self.assertEqual(self.leftovers(), [])                        # swept when the resumed run opened its own folder
        self.assertEqual(self.store.status("job-2")["counts"]["running"], 0)
        self.assertLess(time.monotonic()-started, 30)

    def test_a_changed_source_or_setting_reuses_nothing_and_a_refresh_is_explicit(self):
        recogniser = tone_recogniser()
        first = self.build(recogniser)
        calls = len(recogniser.calls)
        changed = transcript.build(self.other, language="auto", recogniser=recogniser, model_id="tone-finder", store=self.store)
        self.assertEqual(changed["cache"]["status"], "miss")
        self.assertEqual(len(recogniser.calls), calls+len(changed["chunks"]))
        self.assertNotEqual(changed["source"]["sha256"], first["source"]["sha256"])
        self.check_times(changed, source_shift=1.0)
        calls = len(recogniser.calls)
        model = transcript.build(self.source, language="auto", recogniser=recogniser, model_id="another-model", store=self.store)
        self.assertEqual((model["cache"]["status"], len(recogniser.calls)), ("miss", calls+len(model["chunks"])))
        calls = len(recogniser.calls)
        self.assertEqual(self.build(recogniser)["cache"]["status"], "hit")
        refreshed = self.build(recogniser, refresh=True)                # the transcript is rebuilt from the chunks it already has
        self.assertEqual((refreshed["cache"]["status"], len(recogniser.calls), refreshed["stages"]["reused"]), ("miss", calls, len(refreshed["chunks"])))
        # Invalidating the silence map invalidates the chunks that were cut from it, and the transcript.
        quiet = self.store.db.execute("SELECT key FROM stages WHERE kind='silence' AND source=?", (first["source"]["sha256"],)).fetchone()[0]
        reset = self.store.invalidate(quiet, "audio re-read")
        self.assertGreater(len(reset), len(first["chunks"]))
        again = self.build(recogniser)
        self.assertEqual((again["cache"]["status"], len(recogniser.calls)), ("miss", calls+len(again["chunks"])))
        with patch.dict(os.environ, {"CLIPR_TRANSCRIPT_CHUNK_SECONDS": "45"}):
            self.assertEqual(self.build(recogniser)["cache"]["status"], "miss")

    def test_concurrent_jobs_on_one_source_recognise_each_chunk_once(self):
        calls, results = [], []

        def runner():
            with stages.Store(self.folder/"stages.sqlite3") as store:
                results.append(transcript.build(self.source, language="auto", recogniser=tone_recogniser(calls, delay=0.1),
                                                model_id="tone-finder", store=store))

        threads = [threading.Thread(target=runner) for _ in range(3)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(60)
        self.assertEqual(len(results), 3)
        self.assertEqual(len(calls), len(set(calls)))
        self.assertEqual(len(calls), len(results[0]["chunks"]))
        self.assertTrue(all(result["segments"] == results[0]["segments"] for result in results))
        self.assertEqual(sorted(result["cache"]["status"] for result in results), ["hit", "hit", "miss"])
        self.assertEqual(self.leftovers(), [])

    def test_limits_refuse_work_before_it_starts(self):
        with patch.dict(os.environ, {"CLIPR_LOCAL_MAX_SECONDS": "60"}):
            with self.assertRaises(workspace.ResourceLimit):
                self.build(tone_recogniser())
        recogniser = tone_recogniser()
        with patch.dict(os.environ, {"CLIPR_LOCAL_MAX_TEMP_BYTES": "1000"}):
            with self.assertRaisesRegex(ValueError, "temporary bytes"):
                self.build(recogniser)
        self.assertEqual((recogniser.calls, self.leftovers()), ([], []))
        silent = self.media/"no-sound.mp4"
        if not silent.exists():
            subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-f", "lavfi", "-i", "color=gray:s=64x64:r=5:d=3", "-f", "mp4", str(silent)], check=True)
        with self.assertRaisesRegex(ValueError, "no local file with sound"):
            transcript.build(silent, language="auto", recogniser=recogniser, model_id="tone-finder", store=self.store)

    def test_the_command_builds_resumes_and_cancels(self):
        captions = self.subtitles(ENGLISH)
        command = [sys.executable, "-m", "engine", "transcript", "--confirm-rights", "--subtitles", str(captions), "--duration", "7200",
                   "--youtube-id", "abcdefghijk", "--language", "en", "--store", str(self.folder/"cli.sqlite3"), "--run", "cli-1",
                   "--output", str(self.folder/"out.json")]
        first = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=120)
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertEqual(json.loads(first.stdout)["cache"]["status"], "miss")
        self.assertEqual(len(json.loads((self.folder/"out.json").read_text(encoding="utf-8"))["segments"]), 2)
        second = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=120)
        self.assertEqual(json.loads(second.stdout)["cache"]["status"], "hit")
        missing = subprocess.run([*command[:5], "--input", str(self.source), "--store", str(self.folder/"cli.sqlite3")],
                                 cwd=ROOT, capture_output=True, text=True, timeout=120)
        self.assertNotEqual(missing.returncode, 0)
        self.assertIn("no local recogniser", missing.stderr)


if __name__ == "__main__":
    unittest.main()
