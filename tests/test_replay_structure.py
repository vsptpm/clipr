"""EVD-035 (Most Replayed nominations), EDT-033 (structural diagnostics) and the opt-in smart offline route.

Saved research markers and synthetic transcripts only; no network, no model, no provider."""
import argparse
import contextlib
import io
import json
import math
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy

from engine import candidate_fusion as cf
from engine import local_discovery as ld
from engine import replay
from engine import structure
from tests.test_editorial_refine import envelope, fusion_inputs
from tests.test_local_discovery import FILLER, plain_source, segment, spoken, transcript

FIXTURE = Path(__file__).parent/"fixtures"/"most-replayed-Hd0DQzywopU.json"
SAVED = json.loads(FIXTURE.read_text(encoding="utf-8"))
SOURCE_SECONDS = 957.498          # the downloaded file's probed duration (YouTube says 957 s)


def markers(duration, values):
    width = duration/len(values)
    return [dict(start_time=round(i*width, 3), end_time=round((i+1)*width, 3), value=v) for i, v in enumerate(values)]


def flat_with_peak(duration, at, height=1.0, base=0.2, count=100):
    width = duration/count
    peak = int(at/width)
    return markers(duration, [height if i == peak else base for i in range(count)])


class ValidationTests(unittest.TestCase):
    def test_saved_research_markers_are_accepted_against_the_downloaded_duration(self):
        clean, problems = replay.validate(SAVED["heatmap"], SOURCE_SECONDS)
        self.assertEqual(problems, [])
        self.assertEqual(len(clean), 100)
        self.assertTrue(all(0 <= v <= 1 and a < b for a, b, v in clean))

    def test_a_different_source_duration_is_refused(self):
        clean, problems = replay.validate(SAVED["heatmap"], 1200.0)
        self.assertEqual(clean, [])
        self.assertTrue(any("the source is 1200.0 s" in p for p in problems))

    def test_impossible_markers_are_refused(self):
        good = markers(100.0, [0.5]*20)
        cases = {
            "outside 0-1": [dict(good[0], value=1.4)]+good[1:],
            "not finite": [dict(good[0], value=math.nan)]+good[1:],
            "impossible times": [dict(good[0], end_time=-1)]+good[1:],
            "overlaps": good[:5]+[dict(good[5], start_time=good[3]["start_time"])]+good[6:],
            "not three numbers": [dict(start_time=0, end_time=5)]+good[1:],
            "outside 10-400": good[:5],
        }
        for reason, case in cases.items():
            clean, problems = replay.validate(case, 100.0 if reason != "outside 10-400" else 25.0)
            self.assertEqual(clean, [], reason)
            self.assertTrue(any(reason in p for p in problems), (reason, problems))
        self.assertEqual(replay.validate(good, None)[1], ["source duration unknown"])

    def test_missing_heatmap_is_normal_and_never_fetched(self):
        found = replay.evidence(dict(id="abc", duration=300), 300.0)
        self.assertFalse(found["available"])
        self.assertIn("no Most Replayed data", found["reason"])
        self.assertEqual(found["markers"], [])
        self.assertIn("no extra request", found["request"])
        self.assertIn("not a virality score", found["note"])

    def test_evidence_keeps_provenance_and_revalidates_against_the_published_media(self):
        found = replay.evidence(dict(id=SAVED["videoId"], heatmap=SAVED["heatmap"], duration=SAVED["duration"]), SOURCE_SECONDS)
        self.assertTrue(found["available"])
        self.assertEqual((found["source"], found["extractor"], found["videoId"]), (replay.SOURCE, "yt-dlp", SAVED["videoId"]))
        self.assertEqual(found["sourceDurationSeconds"], SOURCE_SECONDS)
        self.assertIsNotNone(replay.revalidate(found, SOURCE_SECONDS))
        self.assertIsNone(replay.revalidate(found, 2000.0))
        self.assertIsNone(replay.revalidate(dict(found, source="something-else"), SOURCE_SECONDS))
        self.assertIsNone(replay.revalidate(dict(source=replay.SOURCE, available=False), SOURCE_SECONDS))
        refused = replay.evidence(dict(heatmap=SAVED["heatmap"]), 2000.0)
        self.assertFalse(refused["available"])
        self.assertIn("refused", refused["reason"])


class PeakTests(unittest.TestCase):
    def test_peaks_of_the_saved_research_response(self):
        saved = replay.evidence(dict(heatmap=SAVED["heatmap"]), SOURCE_SECONDS)
        found = replay.peaks(saved)
        centres = [round((p["startSeconds"]+p["endSeconds"])/2) for p in found]
        # The research note's peaks (77, 163, 230, 316, 450, 527, 613, 824 s), as marker centres.
        self.assertEqual(len(centres), 8)
        for expected, got in zip([77, 163, 230, 316, 450, 527, 613, 824], centres):
            self.assertLessEqual(abs(expected-got), 10)
        self.assertTrue(all(b-a >= 60 for a, b in zip(centres, centres[1:])))
        self.assertNotIn(0, [p["index"] for p in found])           # the opening marker is skipped

    def test_a_flat_heatmap_has_no_meaningful_peak(self):
        saved = dict(markers=[[m["start_time"], m["end_time"], m["value"]] for m in markers(600.0, [0.4]*100)])
        self.assertEqual(replay.peaks(saved), [])

    def test_nominations_are_spans_around_peaks_with_no_score(self):
        doc = plain_source(duration=600.0, every=25.0)
        items = ld.phrases(doc)
        saved = replay.evidence(dict(heatmap=flat_with_peak(600.0, 400.0)), 600.0)
        found = replay.nominations(items, saved, minimum=15, maximum=60)
        self.assertTrue(found)
        for c in found:
            self.assertEqual((c["source"], c["picked"]), ("replay-heatmap", False))
            self.assertNotIn("sourceScore", c)
            self.assertNotIn("sourceRank", c)
            start, end = items[c["span"][0]]["start"], items[c["span"][1]]["end"]
            self.assertLess(start, 406.0)
            self.assertGreater(end, 400.0)


class FusionWithReplayTests(unittest.TestCase):
    def test_without_replay_or_diagnostics_the_result_is_the_frozen_one(self):
        doc, baseline, editorial = fusion_inputs()
        plain = cf.fuse(doc, baseline, editorial, count=5, minimum=5, maximum=25)
        same = cf.fuse(doc, baseline, editorial, count=5, minimum=5, maximum=25, replay=None, structure=False, excluded=())
        plain.pop("elapsedSeconds"); same.pop("elapsedSeconds")
        self.assertEqual(plain, same)
        for key in ("replayHeatmap", "excluded", "structure"):
            self.assertNotIn(key, plain)
        self.assertFalse(any("replayPeaks" in r or "structure" in r for r in plain["recommendations"]))

    def test_a_peak_joins_the_story_it_overlaps_and_never_ranks_it(self):
        doc, baseline, editorial = fusion_inputs()
        plain = cf.fuse(doc, baseline, editorial, count=5, minimum=5, maximum=25)
        story = next(r for r in plain["recommendations"] if 285 <= r["startSeconds"] <= 300)
        centre = (story["startSeconds"]+story["endSeconds"])/2
        results = []
        for height in (0.6, 1.0):
            heat = replay.evidence(dict(heatmap=flat_with_peak(600.0, centre, height=height, count=60)), 600.0)
            self.assertTrue(heat["available"])
            results.append(cf.fuse(doc, baseline, editorial, count=5, minimum=5, maximum=25, replay=heat))
        for result in results:
            found = next(r for r in result["recommendations"] if 285 <= r["startSeconds"] <= 300)
            self.assertIn("replay-heatmap", found["sources"])
            self.assertEqual(found["pickedBy"], story["pickedBy"])       # no picks-first credit from replay
            self.assertTrue(found["replayPeaks"])
            self.assertEqual(found["rankValue"], story["rankValue"])     # intensity never enters the rank value
            self.assertIn("not a score", result["replayHeatmap"]["note"])
        self.assertEqual([r["startSeconds"] for r in results[0]["recommendations"]],
                         [r["startSeconds"] for r in results[1]["recommendations"]])

    def test_a_nomination_never_bridges_two_stories(self):
        doc = plain_source(duration=600.0, every=25.0)
        items = ld.phrases(doc)
        at = lambda s: min(range(len(items)), key=lambda i: abs(items[i]["start"]-s))
        a = dict(span=(at(100), at(112)), source="density-v1", picked=True)
        b = dict(span=(at(125), at(137)), source="editorial-v1", picked=True)
        bridge = dict(span=(at(106), at(131)), source="replay-heatmap", picked=False, replayPeak={})
        stories = cf.attach(items, cf.merge(items, [a, b]), [bridge])
        self.assertEqual([[c["source"] for c in g] for g in stories], [["density-v1", "replay-heatmap"], ["editorial-v1"]])
        self.assertEqual(len(cf.merge(items, [a, b, bridge])), 1)    # a plain union would have joined the two stories

    def test_excluded_intervals_are_never_recommended(self):
        doc, baseline, editorial = fusion_inputs()
        plain = cf.fuse(doc, baseline, editorial, count=5, minimum=5, maximum=25)
        story = next(r for r in plain["recommendations"] if 285 <= r["startSeconds"] <= 300)
        result = cf.fuse(doc, baseline, editorial, count=5, minimum=5, maximum=25,
                         excluded=[(story["startSeconds"]+1, story["startSeconds"]+2)])
        self.assertFalse(any(r["startSeconds"] < story["startSeconds"]+2 and r["endSeconds"] > story["startSeconds"]+1
                             for r in result["recommendations"]+result["held"]))
        self.assertEqual(result["excluded"], [[story["startSeconds"]+1, story["startSeconds"]+2]])


def clip_items(segments, duration=120.0):
    return ld.phrases(transcript(segments, duration))


class StructureTests(unittest.TestCase):
    def check(self, report, name):
        return next(c for c in report["checks"] if c["name"] == name)

    def test_a_late_first_word_is_unverified_without_the_picture_and_ok_when_the_picture_changes(self):
        items = clip_items([segment(10.0, spoken(FILLER))])
        cuts = [[6.0, 14.0]]
        self.assertEqual(self.check(structure.diagnose(items, cuts), "delayed-opening-speech")["status"], "unverified")
        moving = lambda start, seconds: dict(frames=90, maxScene=0.6, meanScene=0.05)
        still = lambda start, seconds: dict(frames=90, maxScene=0.02, meanScene=0.001)
        self.assertEqual(self.check(structure.diagnose(items, cuts, visual=moving), "delayed-opening-speech")["status"], "ok")
        report = structure.diagnose(items, cuts, visual=still)
        self.assertEqual(self.check(report, "delayed-opening-speech")["status"], "flag")
        self.assertIn("first word comes late", report["flags"])

    def test_sound_before_the_first_word_is_not_dead_air(self):
        items = clip_items([segment(10.0, spoken(FILLER))])
        audio = ld.Audio(envelope(120.0, [(6.0, 14.0)]), [])
        still = lambda start, seconds: dict(frames=90, maxScene=0.02, meanScene=0.001)
        entry = self.check(structure.diagnose(items, [[6.0, 14.0]], audio, still), "delayed-opening-speech")
        self.assertEqual(entry["status"], "ok")
        self.assertGreater(entry["gapSeconds"], 3.0)

    def test_trailing_silence_is_heard_not_assumed(self):
        items = clip_items([segment(0.0, spoken(FILLER))])
        end = items[0]["speechEnd"]
        cuts = [[0.0, end+5.0]]
        self.assertEqual(self.check(structure.diagnose(items, cuts), "trailing-silence")["status"], "unverified")
        quiet = ld.Audio(envelope(120.0, [(0.0, end)]), [])
        self.assertEqual(self.check(structure.diagnose(items, cuts, quiet), "trailing-silence")["status"], "flag")
        laughing = ld.Audio(envelope(120.0, [(0.0, end+5.0)]), [])
        self.assertEqual(self.check(structure.diagnose(items, cuts, laughing), "trailing-silence")["status"], "ok")

    def test_only_a_long_stretch_without_any_change_is_reported(self):
        words = " ".join([FILLER]*7)                                 # one run of ~27 s, no cue, no pause
        items = clip_items([segment(0.0, spoken(words))])
        long_run = self.check(structure.diagnose(items, [[0.0, items[-1]["end"]]]), "flat-stretch")
        self.assertEqual(long_run["status"], "flag")
        storytelling = clip_items([segment(t, spoken(FILLER)) for t in (0.0, 6.0, 12.0, 18.0)])
        paced = self.check(structure.diagnose(storytelling, [[0.0, storytelling[-1]["end"]]]), "flat-stretch")
        self.assertEqual(paced["status"], "ok")                      # beats after pauses are changes; no hook quota

    def test_an_opening_promise_is_flagged_only_with_evidence(self):
        unresolved = clip_items([segment(0.0, spoken("എന്ത് കൊണ്ട് ഞാൻ ജിമ്മിൽ പോകുന്നു")), segment(4.0, spoken(FILLER))])
        report = structure.diagnose(unresolved, [[0.0, unresolved[-1]["end"]]])
        self.assertEqual(self.check(report, "opening-promise")["status"], "flag")
        resolved = clip_items([segment(0.0, spoken("എന്ത് കൊണ്ട് ഞാൻ ജിമ്മിൽ പോകുന്നു")),
                               segment(4.0, spoken("കാരണം ഡോക്ടർ പറഞ്ഞു"))])
        self.assertEqual(self.check(structure.diagnose(resolved, [[0.0, resolved[-1]["end"]]]), "opening-promise")["status"], "ok")
        # "കൊണ്ട്" alone means "with" or "in": not a why-question.
        plain = clip_items([segment(0.0, spoken("ഇരുപത് ദിവസം കൊണ്ട് പത്ത് കിലോ പോയി")), segment(4.0, spoken(FILLER))])
        entry = self.check(structure.diagnose(plain, [[0.0, plain[-1]["end"]]]), "opening-promise")
        self.assertEqual((entry["status"], entry["value"]), ("ok", None))
        announced = clip_items([segment(0.0, spoken(FILLER)), segment(4.5, spoken("ഞാൻ കാണിച്ചു തരാം"))])
        self.assertEqual(self.check(structure.diagnose(announced, [[0.0, announced[-1]["end"]+0.5]]), "opening-promise")["status"],
                         "flag")

    def test_diagnostics_are_report_only(self):
        doc, baseline, editorial = fusion_inputs()
        plain = cf.fuse(doc, baseline, editorial, count=5, minimum=5, maximum=25)
        checked = cf.fuse(doc, baseline, editorial, count=5, minimum=5, maximum=25, structure=True)
        self.assertEqual([(r["startSeconds"], r["endSeconds"], r["rankValue"], r["admissible"]) for r in plain["recommendations"]],
                         [(r["startSeconds"], r["endSeconds"], r["rankValue"], r["admissible"]) for r in checked["recommendations"]])
        self.assertTrue(all("checks" in r["structure"] for r in checked["recommendations"]))
        self.assertIn("never gate or rank", checked["structure"]["note"])

    def test_the_picture_is_read_with_list_arguments_and_never_written(self):
        with mock.patch("subprocess.run") as run:
            run.return_value = mock.Mock(stdout="frame:0\nlavfi.scene_score=0.5\nlavfi.scene_score=0.1\n")
            seen = structure.visual_activity(Path("/media/source.mp4"), 3.0, 2.0)
        command = run.call_args.args[0]
        self.assertIsInstance(command, list)
        self.assertEqual(command[-3:], ["-f", "null", "-"])
        self.assertEqual(seen, dict(frames=2, maxScene=0.5, meanScene=0.3))


class SmartRouteTests(unittest.TestCase):
    def run_smart(self, doc, heatmap=None):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            path = folder/"transcript.json"
            path.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
            argv = ["--transcript", str(path), "--smart", "--clips", "3", "--output", str(folder/"out.json")]
            if heatmap is not None:
                (folder/"heat.json").write_text(json.dumps(heatmap), encoding="utf-8")
                argv += ["--heatmap", str(folder/"heat.json")]
            from engine import highlights
            parser = argparse.ArgumentParser()
            highlights.arguments(parser)
            args = parser.parse_args(argv)
            with mock.patch("engine.highlights.provider", side_effect=AssertionError("no provider")), \
                    contextlib.redirect_stdout(io.StringIO()):
                code = highlights.execute(args)
            self.assertEqual(code, 0)
            return json.loads((folder/"out.json").read_text(encoding="utf-8"))

    def test_smart_offline_gives_studio_shaped_clips_without_requests(self):
        doc = plain_source(duration=900.0, every=30.0, strong_at={300: ["എന്താണ് ഇതിന്റെ സീക്രട്ട് എന്ന് അറിയാമോ",
                                                                         "ത്രീ ഹണ്ട്രഡ് കിലോ ഡെഡ്‌ലിഫ്റ്റ് ആദ്യമായി ചെയ്തു",
                                                                         "ട്രെയിനർ പറഞ്ഞു റെക്കോർഡ് ആണ് അടിപൊളി"]})
        result = self.run_smart(doc)
        self.assertEqual(result["requests"]["made"], 0)
        self.assertFalse(result["replayHeatmapUsed"])
        self.assertTrue(result["recommendations"])
        for r in result["recommendations"]:
            for key in ("title", "startSeconds", "endSeconds", "score", "reason", "startRow", "endRow", "measuredEdges",
                        "topic", "rank", "text", "narrativeFlags", "source"):
                self.assertIn(key, r)
            self.assertEqual(r["source"], cf.SMART_SOURCE)
            self.assertIn("structure", r)
            self.assertLessEqual(r["endSeconds"]-r["startSeconds"], 60.0+1e-6)
        self.assertFalse(result["limits"]["multicut"])               # one cut per clip in Studio

    def test_a_heatmap_for_another_duration_is_ignored(self):
        doc = plain_source(duration=900.0, every=30.0)
        wrong = replay.evidence(dict(heatmap=flat_with_peak(1200.0, 300.0)), 1200.0)
        self.assertFalse(self.run_smart(doc, wrong)["replayHeatmapUsed"])
        right = replay.evidence(dict(heatmap=flat_with_peak(900.0, 300.0)), 900.0)
        used = self.run_smart(doc, right)
        self.assertTrue(used["replayHeatmapUsed"])
        self.assertIn("replayHeatmap", used)


if __name__ == "__main__":
    unittest.main()
