import shutil
import subprocess
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from engine import shot_index

BASE = "1/1000"  # one tick per millisecond


def series(seconds, rate=25, spikes=(), level=0.002, luma=90.0, lag=()):
    """Synthetic measurements: a flat score with chosen spikes, and chosen lag scores."""
    count = round(seconds*rate)
    pts = [round(index*1000/rate) for index in range(count)]
    scores = [level]*count
    scores[0] = 0.0
    for moment, value in spikes:
        scores[round(moment*rate)] = value
    brightness = luma if isinstance(luma, list) else [luma]*count
    lag_pts = [index*500 for index in range(round(seconds*2))]
    lag_scores = [0.01]*len(lag_pts)
    for moment, value in lag:
        lag_scores[round(moment*2)] = value
    return dict(pts=pts, scores=scores, luma=brightness, lagPts=lag_pts, lagScores=lag_scores)


def detect(measured, **changes):
    return shot_index.detect(measured, BASE, dict(shot_index.SETTINGS, **changes))


class DetectionTests(unittest.TestCase):
    def test_cuts_keep_exact_time_and_grade_confidence(self):
        measured = series(20, spikes=[(4.0, 0.6), (9.04, 0.12), (15.0, 0.45), (15.04, 0.2)])
        result = detect(measured)
        found = {item["seconds"]: item for item in result["boundaries"]}
        self.assertEqual(sorted(found), [4.0, 9.04, 15.0])
        self.assertEqual((found[4.0]["confidence"], found[9.04]["confidence"], found[15.0]["confidence"]),
                         ("high", "medium", "low"))
        self.assertEqual((found[9.04]["pts"], found[9.04]["frame"]), (9040, 226))
        self.assertEqual([(shot["startSeconds"], shot["endSeconds"]) for shot in result["shots"]],
                         [(0.0, 4.0), (4.0, 9.04), (9.04, 15.0), (15.0, 20.0)])
        self.assertEqual(sum(shot["frames"] for shot in result["shots"]), 500)
        self.assertTrue(result["shots"][-1]["final"])
        self.assertEqual(result, detect(measured))

    def test_a_dark_cut_passes_and_a_weak_or_crowded_spike_does_not(self):
        measured = series(20, spikes=[(5.0, 0.12), (10.0, 0.09), (15.0, 0.12), (15.2, 0.08)])
        self.assertEqual([item["seconds"] for item in detect(measured)["boundaries"]], [5.0])

    def test_boundaries_closer_than_the_minimum_collapse_into_the_strongest(self):
        measured = series(10, spikes=[(3.0, 0.5), (3.08, 0.9), (3.16, 0.4), (7.0, 0.5), (7.4, 0.5)])
        result = detect(measured)
        self.assertEqual([item["seconds"] for item in result["boundaries"]], [3.08, 7.0, 7.4])
        self.assertEqual(result["summary"]["collapsedBoundaries"], 2)
        self.assertEqual(result["shots"][2]["frames"], 10)
        self.assertEqual(len(detect(measured, minimumShotSeconds=0.05)["boundaries"]), 5)

    def test_gradual_change_needs_a_lag_peak_without_a_cut_inside(self):
        measured = series(30, spikes=[(8.2, 0.6), (20.32, 0.05)], lag=[(8.5, 0.7), (20.5, 0.6), (21.0, 0.4), (25.0, 0.15)])
        result = detect(measured)
        kinds = [(item["seconds"], item["kind"]) for item in result["boundaries"]]
        self.assertEqual(kinds, [(8.2, "cut"), (20.32, "gradual")])
        change = result["boundaries"][1]
        self.assertEqual((change["transitionStartSeconds"], change["transitionEndSeconds"]), (20.0, 21.0))
        self.assertEqual((change["confidence"], change["lagScore"]), ("medium", 0.6))
        self.assertEqual(result["boundaries"][0]["lagScore"], 0.7)

    def test_steady_motion_is_not_a_run_of_gradual_changes(self):
        measured = series(30, level=0.03, lag=[(moment/2, 0.3) for moment in range(10, 50)])
        result = detect(measured)
        self.assertEqual(result["boundaries"], [])
        self.assertEqual(result["shots"][0]["motion"], 0.03)

    def test_black_shots_and_incomplete_endings_are_marked(self):
        luma = [16.0]*50+[90.0]*150+[16.4]*50
        measured = series(10, spikes=[(2.0, 0.5), (8.0, 0.5)], luma=luma)
        result = shot_index.detect(measured, BASE, shot_index.SETTINGS, expected_end=10.0)
        self.assertEqual([shot["black"] for shot in result["shots"]], [True, False, True])
        self.assertEqual(result["summary"]["blackShots"], 2)
        self.assertTrue(result["summary"]["complete"])
        self.assertFalse(shot_index.detect(measured, BASE, shot_index.SETTINGS, expected_end=14.0)["summary"]["complete"])
        self.assertFalse(shot_index.detect(dict(measured, decodeFailed=True), BASE, shot_index.SETTINGS)["summary"]["complete"])

    def test_lookups_for_later_coverage_mapping(self):
        index = detect(series(20, spikes=[(4.0, 0.6), (9.04, 0.6)]))
        self.assertEqual(shot_index.shot_at(index, 9.039)["index"], 1)
        self.assertEqual(shot_index.shot_at(index, 9.04)["index"], 2)
        self.assertIsNone(shot_index.shot_at(index, 20.0))
        self.assertEqual([item["seconds"] for item in shot_index.boundaries_near(index, 9.3, 0.5)], [9.04])


class CacheTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.source = Path(self.folder.name)/"source.bin"
        self.source.write_bytes(b"first revision"*1000)
        self.cache = Path(self.folder.name)/"shots.sqlite3"
        self.builds = 0

    def fake(self, source, video_id=None, revision=None, settings=None, threads=2, known=None):
        self.builds += 1
        result = shot_index.detect(series(10, spikes=[(4.0, 0.6)]), BASE, settings)
        return dict(version=shot_index.VERSION, source=known, settings=settings, **result)

    def load(self, **options):
        with patch.object(shot_index, "build", self.fake):
            return shot_index.load(self.source, "video", cache=self.cache, **options)

    def rows(self):
        with closing(shot_index.open_cache(self.cache)) as db:
            return db.execute("SELECT count(*) FROM indexes").fetchone()[0]

    def test_reuse_and_each_reason_for_a_miss(self):
        first = self.load()
        self.assertEqual(first["cache"], dict(status="miss", reason="no-index", stored=True))
        again = self.load()
        self.assertEqual(again["cache"], dict(status="hit", reason="compatible-index"))
        self.assertEqual((self.builds, again["boundaries"]), (1, first["boundaries"]))
        self.assertEqual(self.load(settings=dict(cutFloor=0.2))["cache"]["reason"], "settings-changed")
        self.assertEqual(self.load(revision="etag-2")["cache"]["reason"], "source-changed")
        self.assertEqual(self.load(refresh=True, revision="etag-2")["cache"]["reason"], "refresh-requested")
        self.source.write_bytes(b"second revision"*1000)
        self.assertEqual(self.load()["cache"]["reason"], "source-changed")
        self.assertEqual(self.builds, 5)

    def test_a_new_revision_replaces_the_old_and_variants_are_bounded(self):
        for floor in (0.11, 0.12, 0.13, 0.14, 0.15, 0.16):
            self.load(settings=dict(cutFloor=floor))
        self.assertEqual(self.rows(), shot_index.MAX_VARIANTS)
        self.source.write_bytes(b"second revision"*1000)
        self.load()
        self.assertEqual(self.rows(), 1)

    def test_version_changes_and_incomplete_indexes_never_hit(self):
        self.load()
        with patch.object(shot_index, "VERSION", "shot-index-v2"):
            self.assertEqual(self.load()["cache"]["status"], "miss")
        partial = lambda *args, **kwargs: dict(self.fake(*args, **kwargs), summary=dict(complete=False))
        with patch.object(shot_index, "build", partial):
            result = shot_index.load(self.source, "other", cache=self.cache)
            self.assertFalse(result["cache"]["stored"])
            self.assertEqual(shot_index.load(self.source, "other", cache=self.cache)["cache"]["reason"], "no-index")

    def test_the_cache_is_its_own_file(self):
        with tempfile.TemporaryDirectory() as state, patch.dict("os.environ", {"CLIPR_STATE_DIR": state}):
            with patch.object(shot_index, "build", self.fake):
                shot_index.load(self.source, "video")
            self.assertEqual(sorted(path.name for path in Path(state).iterdir()), ["shot-index.sqlite3"])


class MediaTests(unittest.TestCase):
    def test_generated_clip_gives_frame_exact_cuts_a_fade_and_a_black_shot(self):
        if not shutil.which("ffmpeg"):
            self.skipTest("FFmpeg is not installed")
        with tempfile.TemporaryDirectory() as folder:
            video = Path(folder)/"shots.mp4"
            # Black 0–2 s, bars 2–5 s, a different pattern 5–8 s, then a one-second fade to a third from 8 to 9 s.
            graph = ("color=black:s=320x180:r=25:d=2[a];smptebars=s=320x180:r=25:d=3[b];"
                     "testsrc2=s=320x180:r=25:d=4,hue=s=0[c];rgbtestsrc=s=320x180:r=25:d=4[d];"
                     "[c][d]xfade=transition=fade:duration=1:offset=3[e];[a][b][e]concat=n=3:v=1[v]")
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "anullsrc", "-filter_complex", graph, "-map", "[v]",
                            "-pix_fmt", "yuv420p", "-c:v", "libx264", "-g", "250", "-t", "12", str(video)], check=True)
            cache = Path(folder)/"shots.sqlite3"
            index = shot_index.load(video, cache=cache)
            repeat = shot_index.load(video, cache=cache)
        cuts = [item["seconds"] for item in index["boundaries"] if item["kind"] == "cut"]
        self.assertEqual(cuts, [2.0, 5.0])
        fades = [item for item in index["boundaries"] if item["kind"] == "gradual"]
        self.assertEqual(len(fades), 1)
        self.assertTrue(fades[0]["transitionStartSeconds"] < 9.0 and fades[0]["transitionEndSeconds"] > 8.0)
        self.assertTrue(7.8 <= fades[0]["seconds"] <= 9.0)
        self.assertTrue(index["shots"][0]["black"])
        self.assertEqual(index["summary"]["frames"], 300)
        self.assertEqual(index["shots"][-1]["endSeconds"], 12.0)
        self.assertTrue(index["summary"]["complete"])
        self.assertEqual(repeat["cache"]["status"], "hit")
        self.assertEqual(repeat["shots"], index["shots"])


if __name__ == "__main__":
    unittest.main()
