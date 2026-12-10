"""Sprint 21: local editorial discovery (EDT-025, EDT-026, EDT-022, EDT-024). Synthetic transcripts only; no model, no media."""
import argparse
import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from engine import captions, highlights, local_selector
from engine import local_discovery as d


def segment(start, spoken, end=None):
    """A Sherpa-like segment: `spoken` is [(offset, word)]; each word is one token that starts a word."""
    tokens = [" "+word for _, word in spoken]
    points = [offset for offset, _ in spoken]
    finish = end if end is not None else start+points[-1]+0.4
    return dict(start=start, end=finish, text=" ".join(word for _, word in spoken),
                native=dict(tokens=tokens, timestamps=points, relativeTo="segment-start", provenance="recognised-token-point"))


def spoken(text, step=0.3, at=0.1):
    return [(round(at+i*step, 3), word) for i, word in enumerate(text.split())]


def transcript(segments, duration):
    return {"version": "transcript-v1", "source": {"durationSeconds": duration, "videoId": "test"}, "segments": segments,
            "origin": {"kind": "local-recognition"}}


FILLER = "പതിവ് പോലെ ഇന്ന് ജിമ്മിൽ വന്നു വർക്ക്ഔട്ട് ചെയ്തു വീട്ടിൽ പോയി കിടന്നു ഉറങ്ങി"


def plain_source(duration=3000.0, every=25.0, strong_at=None, strong_text=None):
    """Ordinary speech every `every` seconds, each phrase ~4 s and followed by a long pause, plus optional strong moments."""
    segments, t = [], 0.0
    strong = dict(strong_at or {})
    while t < duration-20:
        if any(abs(t-at) < 1 for at in strong):
            key = next(at for at in strong if abs(t-at) < 1)
            for n, line in enumerate(strong[key]):
                segments.append(segment(t+n*6.0, spoken(line)))
            t += every
            continue
        segments.append(segment(t, spoken(FILLER)))
        segments.append(segment(t+6.0, spoken(FILLER)))
        segments.append(segment(t+12.0, spoken(FILLER)))
        t += every
    return transcript(segments, duration)


STRONG = ["എന്താണ് ഇതിന്റെ സീക്രട്ട് എന്ന് അറിയാമോ",
          "ത്രീ ഹണ്ട്രഡ് കിലോ ഡെഡ്‌ലിഫ്റ്റ് ശരിക്കും ആദ്യമായി ചെയ്തു",
          "ട്രെയിനർ പറഞ്ഞു റെക്കോർഡ് ആണ് അടിപൊളി"]


OTHER = ["ആരാണ് ഈ മസിൽ മാൻ എന്ന് ചോദിച്ചാൽ",
         "ഫൈവ് തൗസന്റ് കലോറി ബിരിയാണി ഒറ്റയ്ക്ക് തീർത്തു ഭയങ്കരം",
         "ഹോട്ടലുകാർ ഞെട്ടിപ്പോയി കൊള്ളാം"]
THIRD = ["എങ്ങനെ ഈ ഭാരം കുറച്ചു എന്ന് പറയാം",
         "ടെൻ കിലോ ഇരുപത് ദിവസം കൊണ്ട് പോയി ഇതുവരെ ഇല്ലാത്ത മാറ്റം",
         "ഡോക്ടർ പോലും ഷോക്ക് ആയി സൂപ്പർ"]


class WordsTests(unittest.TestCase):
    def test_malayalam_words_keep_their_vowel_signs(self):
        text = "ഞാൻ ലിസ്റ്റ് കഴിച്ചത് മട്ടണ് ബിരിയാണി"
        self.assertEqual(d.words(text), ["ഞാൻ", "ലിസ്റ്റ്", "കഴിച്ചത്", "മട്ടണ്", "ബിരിയാണി"])
        # The older splitter used by density-v1 keeps only fragments: the reason its Malayalam density meant little.
        self.assertLess(len(highlights.terms(text)), 2)

    def test_continuation_markers(self):
        for word in ("ചെയ്തിട്ട്", "വരുമ്പോ", "ചെയ്യുന്ന", "അവന്റെ", "ഒരു", "പക്ഷെ"):
            self.assertTrue(d.continues(word), word)
        for word in ("ചെയ്തു", "ആണ്", "ഉണ്ട്", "കൊള്ളാം"):
            self.assertFalse(d.continues(word), word)


class PhraseTests(unittest.TestCase):
    def test_a_row_is_cut_at_an_internal_pause_before_a_word_only(self):
        row = segment(10.0, [(0.1, "ഒന്ന്"), (0.4, "രണ്ട്"), (2.0, "മൂന്ന്"), (2.3, "നാല്")], end=12.8)
        row["native"]["tokens"] = [" ഒന്ന്", " രണ്ട്", "മൂന്ന്", " നാല്"]       # the third token continues a word
        self.assertEqual(len(d.phrases(transcript([row], 20))), 1, "no cut inside a word")
        row["native"]["tokens"] = [" ഒന്ന്", " രണ്ട്", " മൂന്ന്", " നാല്"]
        first, second = d.phrases(transcript([row], 20))
        self.assertEqual((first["text"], second["text"]), ("ഒന്ന് രണ്ട്", "മൂന്ന് നാല്"))
        self.assertTrue(first["inRow"])
        self.assertAlmostEqual(first["speechEnd"], 10.4)
        self.assertLessEqual(first["end"], second["speechStart"])
        self.assertAlmostEqual(first["pauseAfter"], 2.0-0.4-d.TOKEN_TAIL, places=3)

    def test_word_times_cut_exactly_and_rows_without_timing_stay_whole(self):
        timed = dict(start=0.0, end=5.0, text="a b c", words=[dict(start=0.0, end=0.4, text="a"), dict(start=0.5, end=0.9, text="b"),
                                                            dict(start=2.0, end=2.5, text="c")])
        bare = dict(start=6.0, end=9.0, text="plain row")
        found = d.phrases(transcript([timed, bare], 10))
        self.assertEqual([(p["text"], p["timing"]) for p in found], [("a b", "word"), ("c", "word"), ("plain row", "segment")])

    def test_caption_track_is_cut_at_the_same_phrases(self):
        row = segment(10.0, [(0.1, "ഒന്ന്"), (0.4, "രണ്ട്"), (2.0, "മൂന്ന്"), (2.3, "നാല്")], end=12.8)
        doc = transcript([row], 20)
        first, second = d.phrases(doc)
        track = d.caption_track(doc, "ml")
        self.assertEqual([c.text for c in track.cues], ["ഒന്ന് രണ്ട്", "മൂന്ന് നാല്"])
        # A clip ending at the pause keeps the whole first caption; the row-level track would lose it (no word times).
        clip_end = d.edges(d.phrases(doc), 0, 0)[1]
        self.assertEqual([c["text"] for c in captions.project(track, 9.9, clip_end)], ["ഒന്ന് രണ്ട്"])
        from engine.transcript import caption_track
        self.assertEqual(captions.project(caption_track(doc, "ml"), 9.9, clip_end), [])


class DiscoveryTests(unittest.TestCase):
    def test_a_strong_late_moment_wins_over_ordinary_early_speech(self):
        doc = plain_source(strong_at={2500.0: STRONG})
        result = d.discover(doc, count=3, minimum=15, maximum=60)
        top = result["recommendations"][0]
        self.assertGreaterEqual(top["startSeconds"], 2499)
        self.assertLessEqual(top["endSeconds"], 2560)
        self.assertIn("question", top["openingCues"])
        self.assertEqual(result["coverage"]["unread"], [])
        self.assertGreater(result["coverage"]["lastCandidateSeconds"], 2900, "candidates reach the end of the source")
        self.assertGreater(len(result["pool"]), 3, "a larger internal pool than the final count")

    def test_uniform_speech_gives_a_pool_without_position_bias(self):
        """Equal candidates must not favour the start of the source (ties by average rank and a position-free hash)."""
        result = d.discover(plain_source(), count=5)
        thirds = result["coverage"]["poolByThird"]
        self.assertTrue(all(n >= len(result["pool"])//5 for n in thirds), thirds)

    def test_density_v1_ties_windows_and_prefers_the_earliest(self):
        """The cause found in sprint 21: each window's best scores 60, so ties go to the earliest windows."""
        doc = plain_source(strong_at={2500.0: STRONG})
        with mock.patch.dict(os.environ, {"CLIPR_HIGHLIGHT_PROMPT": "v3"}):     # as `highlights --deterministic` sets it
            old = highlights.build(doc, local_selector.baseline(doc), count=3, minimum=15, maximum=60, model_id="deterministic:density-v1",
                                   window_rules=dict(seconds=200, overlap=20))
        picks = old["recommendations"]
        self.assertGreaterEqual(len(picks), 2)
        self.assertEqual({item["score"] for item in picks}, {60})
        self.assertEqual([item["startSeconds"] for item in picks], sorted(item["startSeconds"] for item in picks),
                         "tied scores are ranked by start time")

    def test_weak_late_clips_are_not_picked_to_fill_coverage(self):
        doc = plain_source(strong_at={100.0: STRONG, 400.0: OTHER, 700.0: THIRD})
        result = d.discover(doc, count=3, minimum=15, maximum=60)
        starts = sorted(item["startSeconds"] for item in result["recommendations"])
        self.assertEqual([round(s/100)*100 for s in starts], [100, 400, 700])
        self.assertEqual(result["coverage"]["recommendedByThird"], [3, 0, 0], "reported, not forced")

    def test_openings_and_endings_are_read_from_timestamps(self):
        segments = [segment(0.0, spoken("വെൽക്കം ബാക്ക് ഗയ്സ് ഇന്ന് നമ്മൾ ജിമ്മിൽ ആണ്")),
                    segment(8.0, spoken("പക്ഷെ അവിടെ ആരും ഉണ്ടായിരുന്നില്ല വീട്ടിൽ പോയി")),
                    segment(16.0, spoken("അവൻ പറഞ്ഞു ഞാൻ വരുമ്പോ", at=0.6), end=17.6),
                    segment(17.7, spoken("ഒരു കാര്യം ചെയ്തു")),
                    segment(30.0, spoken("എന്താണ് ഇതിന്റെ സീക്രട്ട് എന്ന് അറിയാമോ"))]
        items = d.phrases(transcript(segments, 60))
        weight = d.weigher(items)
        self.assertIn("generic-introduction", d.opening(items, 0, None)[1])
        self.assertIn("starts-on-connective", d.opening(items, 1, None)[1])
        self.assertIn("starts-on-reference", d.opening(items, 2, None)[1])
        self.assertIn("starts-mid-flow", d.opening(items, 3, None)[1])
        self.assertIn("question", d.opening(items, 4, None)[1])
        closed = d.ending(items, 0, 2, None, weight)[1]
        self.assertIn("speech-runs-on", closed)
        self.assertIn("ends-mid-sentence", closed)
        self.assertIn("long-pause-after", d.ending(items, 0, 1, None, weight)[1])

    def test_topic_drift_at_the_end_is_detected(self):
        a = "ഡെഡ്‌ലിഫ്റ്റ് ബാർബെൽ സ്ക്വാട്ട് ബെഞ്ച്പ്രസ്സ് പ്ലേറ്റ്സ്"
        b = "ബിരിയാണി ചിക്കൻ മട്ടൺ പൊറോട്ട ചായ"
        segments = [segment(0.0, spoken(a+" "+a)), segment(6.0, spoken(a)), segment(12.0, spoken(b)), segment(18.0, spoken(b+" "+b))]
        items = d.phrases(transcript(segments, 40))
        closed = d.ending(items, 0, 2, None, d.weigher(items))[1]
        self.assertIn("topic-drift", closed)
        self.assertNotIn("topic-drift", d.ending(items, 0, 1, None, d.weigher(items))[1])

    def test_a_short_reaction_after_the_end_is_kept(self):
        segments = [segment(0.0, spoken("ത്രീ ഹണ്ട്രഡ് കിലോ ഞാൻ ഇന്ന് ആദ്യമായി ഉയർത്തി")),
                    segment(10.0, spoken("കോച്ച് നോക്കി നിന്നു")), segment(11.6, spoken("അടിപൊളി"))]
        items = d.phrases(transcript(segments, 30))
        last, finish, notes = d.extend_reaction(items, 1, 0.0, d.edges(items, 0, 1)[1], 60)
        self.assertEqual(last, 2)
        self.assertTrue(notes)

    def test_deterministic_and_in_the_shape_studio_reads(self):
        doc = plain_source(strong_at={1200.0: STRONG})
        one, two = d.discover(doc), d.discover(doc)
        strip = lambda r: [{k: v for k, v in x.items()} for x in r["recommendations"]]
        self.assertEqual(strip(one), strip(two))
        for item in one["recommendations"]:
            for key in ("rank", "title", "reason", "topic", "score", "startSeconds", "endSeconds", "startRow", "endRow",
                        "measuredEdges", "text", "narrativeFlags", "third"):
                self.assertIn(key, item)
            self.assertTrue(15 <= item["durationSeconds"] <= 60)
            self.assertLessEqual(item["endSeconds"], doc["source"]["durationSeconds"])
        self.assertTrue(one["complete"])
        self.assertEqual(one["requests"]["waiting"], 0)

    def test_highlights_cli_routes_editorial_without_a_model(self):
        doc = plain_source(strong_at={1200.0: STRONG})
        with tempfile.TemporaryDirectory() as folder:
            source, output = Path(folder)/"t.json", Path(folder)/"h.json"
            source.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
            parser = argparse.ArgumentParser()
            highlights.arguments(parser)
            args = parser.parse_args(["--transcript", str(source), "--editorial", "--output", str(output)])
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(highlights.execute(args), 0)
            result = json.loads(output.read_text(encoding="utf-8"))
        self.assertEqual(result["origin"]["model"], d.MODEL_ID)
        self.assertFalse(result["audio"]["used"])


if __name__ == "__main__":
    unittest.main()
