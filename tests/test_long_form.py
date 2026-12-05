import random
import unittest

from engine import long_form as plan


def cues(seconds, every=3.0, text="Some words that are spoken in this cue"):
    return [[round(i*every, 3), round(i*every+every-0.2, 3), text] for i in range(int(seconds/every))]


class WindowTests(unittest.TestCase):
    def check(self, found, duration, size):
        self.assertEqual(found[0][0], 0)
        self.assertEqual(found[-1][1], duration)
        for (a, b), (c, d) in zip(found, found[1:]):
            self.assertLessEqual(c, b)          # no gap
            self.assertGreater(c, a)            # always advances
            self.assertGreater(d, b)
        self.assertTrue(all(0 < b-a <= size+1e-6 for a, b in found))

    def test_windows_cover_the_source_without_gaps_for_every_length(self):
        for duration in (10, 1800, 3600, 7200, 10800, 11441, 14400):
            for size, overlap in ((1800, 60), (600, 30), (3600, 0), (900, 899)):
                self.check(plan.windows(duration, size, overlap), duration, size)
        self.assertEqual(plan.windows(100, 40, 10), [(0, 40), (30, 70), (60, 100)])
        self.assertEqual(plan.windows(30, 40, 10), [(0, 30)])
        self.assertEqual(len(plan.windows(14400, 1800, 60)), 9)
        for bad in ((0, 10, 1), (10, 0, 0), (10, 5, 5), (10, 5, -1)):
            with self.assertRaises(ValueError):
                plan.windows(*bad)

    def test_edges_move_to_a_nearby_boundary_and_never_lengthen_a_window(self):
        found = plan.windows(100, 40, 10, boundaries=[28.5, 38.0, 41.0, 66.0], tolerance=3)
        self.assertEqual(found[0], (0, 38.0))          # 41 is nearer to 40 but would exceed the size
        self.assertEqual(found[1][0], 28.5)            # 38 - 10 = 28, moved to the cut at 28.5
        self.check(found, 100, 40)
        self.assertEqual(plan.windows(100, 40, 10, boundaries=[5, 95], tolerance=3), plan.windows(100, 40, 10))
        marks = [i*7.3 for i in range(1, 2000)]
        self.check(plan.windows(14400, 1800, 60, boundaries=marks, tolerance=5), 14400, 1800)

    def test_every_source_second_is_inside_a_window_and_overlaps_are_bounded(self):
        found = plan.windows(11441, 1800, 60)
        for second in range(0, 11441, 7):
            self.assertTrue(any(a <= second <= b for a, b in found), second)
        self.assertTrue(all(b-c <= 60+1e-6 for (a, b), (c, d) in zip(found, found[1:])))

    def test_window_times_map_back_to_source_time_or_are_refused(self):
        window = (3540.0, 5340.0)
        self.assertEqual(plan.to_source(window, 0), 3540.0)
        self.assertEqual(plan.to_source(window, 61.25), 3601.25)
        self.assertEqual(plan.to_source(window, 1800), 5340.0)
        for outside in (-0.5, 1800.5, 3601.25, float("nan"), None):   # 3601.25 is a source time, not a window time
            self.assertIsNone(plan.to_source(window, outside))
        self.assertEqual(plan.to_source(window, 1800.4, slack=0.5), 5340.0)
        # The same event reported by two overlapping windows maps to one source time.
        first, second = plan.windows(7200, 1800, 60)[:2]
        event = 1770.0
        self.assertEqual(plan.to_source(first, event-first[0]), plan.to_source(second, event-second[0]))


class TranscriptTests(unittest.TestCase):
    def test_chunks_break_between_cues_stay_in_budget_and_cover_every_cue(self):
        track = cues(4*3600)
        chunks = plan.transcript_chunks(track, 60_000, overlap_seconds=30)
        self.assertGreater(len(chunks), 3)
        self.assertEqual((chunks[0]["first"], chunks[-1]["last"]), (0, len(track)-1))
        for before, after in zip(chunks, chunks[1:]):
            self.assertLessEqual(after["first"], before["last"]+1)          # no cue skipped
            self.assertGreater(after["first"], before["first"])
            self.assertLessEqual(track[before["last"]][1]-track[after["first"]][0], 30)
        self.assertTrue(all(chunk["cost"] <= 60_000 for chunk in chunks))
        self.assertEqual(len(plan.transcript_chunks(track, 10**9)), 1)
        self.assertEqual(plan.transcript_chunks(track, 60_000, 30), chunks)
        with self.assertRaises(ValueError):
            plan.transcript_chunks([[0, 1, "x"*500]], 100)

    def test_malayalam_text_costs_more_bytes_than_english_for_the_same_time(self):
        english = plan.transcript_chunks(cues(3600), 10**9)[0]["cost"]
        malayalam = plan.transcript_chunks(cues(3600, text="ഇത് ഒരു മലയാളം വാചകമാണ് സംസാരിക്കുന്നത്"), 10**9)[0]["cost"]
        self.assertGreater(malayalam, 1.5*english)


class MergeTests(unittest.TestCase):
    def test_duplicates_from_overlapping_windows_are_merged_whatever_the_order(self):
        found = [dict(startSeconds=1765, endSeconds=1795, score=70, window=0), dict(startSeconds=1768, endSeconds=1799, score=82, window=1),
                 dict(startSeconds=200, endSeconds=240, score=60, window=0), dict(startSeconds=3000, endSeconds=3030, score=60, window=1),
                 dict(startSeconds=1790, endSeconds=1850, score=50, window=1)]
        merged = plan.merge(found)
        self.assertEqual([(item["startSeconds"], item["score"]) for item in merged], [(200, 60), (1768, 82), (1790, 50), (3000, 60)])
        self.assertEqual(merged[1]["reportedBy"], [0, 1])
        for seed in range(20):
            shuffled = found[:]
            random.Random(seed).shuffle(shuffled)
            self.assertEqual(plan.merge(shuffled), merged)
        self.assertEqual(len(plan.merge(found, threshold=0.05)), 3)
        self.assertEqual(plan.merge([]), [])

    def test_overlap_is_measured_against_the_shorter_interval(self):
        self.assertEqual(plan.overlap_ratio((0, 100), (40, 60)), 1.0)
        self.assertEqual(plan.overlap_ratio((0, 10), (10, 20)), 0.0)
        self.assertAlmostEqual(plan.overlap_ratio((0, 30), (20, 60)), 1/3)


class BudgetTests(unittest.TestCase):
    def test_a_whole_video_request_stops_fitting_just_past_an_hour(self):
        self.assertTrue(plan.budget(3600, "native")["fitsPerMinuteLimit"])
        for seconds in (7200, 10800, 11441, 14400):
            self.assertFalse(plan.budget(seconds, "native")["fitsPerMinuteLimit"])
        self.assertEqual(plan.budget(11441, "native")["inputTokens"], round(11441*53+1024))

    def test_windows_reserve_the_whole_source_each_time_unless_told_otherwise(self):
        today = plan.budget(14400, "windows")
        self.assertEqual((today["requests"], today["youtubeSeconds"], today["daysForYoutubeAllowance"]), (9, 129600.0, 6))
        self.assertEqual(plan.budget(14400, "windows", reserve_whole_source=False)["youtubeSeconds"], 16200.0)
        self.assertTrue(today["fitsPerMinuteLimit"])

    def test_text_strategies_use_no_youtube_time_and_split_to_fit(self):
        transcript = plan.budget(14400, "transcript")
        self.assertEqual((transcript["youtubeSeconds"], transcript["requests"], transcript["fitsPerMinuteLimit"]), (0.0, 1, True))
        dense = plan.budget(14400, "transcript", transcript_tokens_per_second=52)
        self.assertEqual(dense["requests"], 4)
        self.assertTrue(dense["fitsPerMinuteLimit"])
        mixed = plan.budget(10800, "transcript+verify")
        self.assertEqual((mixed["requests"], mixed["youtubeSeconds"]), (7, 64800.0))
        self.assertFalse(any(plan.budget(3600, name)["measured"] for name in ("native", "windows", "transcript", "frames", "transcript+verify")))
        with self.assertRaises(ValueError):
            plan.budget(10, "other")


class ScheduleTests(unittest.TestCase):
    def setUp(self):
        revision = "sha256:abc"
        self.keys = [plan.stage_key(revision, "transcript", {"language": "ml"}, [i*1800, (i+1)*1800]) for i in range(4)]
        self.rank = plan.stage_key(revision, "rank", {"clips": 5})
        self.stages = [dict(key=key, tokens=50_000, requests=1) for key in self.keys]
        self.stages.append(dict(key=self.rank, tokens=20_000, needs=self.keys))

    def test_stage_keys_are_stable_and_independent(self):
        self.assertEqual(len({*self.keys, self.rank}), 5)
        self.assertEqual(self.keys[1], plan.stage_key("sha256:abc", "transcript", {"language": "ml"}, [1800, 3600]))
        self.assertNotEqual(self.keys[1], plan.stage_key("sha256:other", "transcript", {"language": "ml"}, [1800, 3600]))
        self.assertNotEqual(self.keys[1], plan.stage_key("sha256:abc", "transcript", {"language": "en"}, [1800, 3600]))

    def test_budget_is_enforced_and_work_resumes_where_it_stopped(self):
        first = plan.schedule(self.stages, tokens_left=120_000)
        self.assertEqual((first["run"], first["deferred"], first["blocked"]), (self.keys[:2], self.keys[2:], [self.rank]))
        second = plan.schedule(self.stages, done=first["run"], tokens_left=120_000)
        self.assertEqual((second["run"], second["blocked"]), (self.keys[2:], [self.rank]))   # nothing finished is repeated
        third = plan.schedule(self.stages, done=self.keys, tokens_left=120_000)
        self.assertEqual(third["run"], [self.rank])
        self.assertTrue(plan.schedule(self.stages, done=[*self.keys, self.rank])["complete"])
        self.assertEqual(plan.schedule(self.stages, requests_left=1)["run"], self.keys[:1])
        heavy = [dict(key="v", tokens=1, youtubeSeconds=11441)]
        self.assertEqual(plan.schedule(heavy, youtube_left=10000)["deferred"], ["v"])

    def test_one_failed_stage_does_not_stop_the_others_and_is_not_retried_forever(self):
        state = plan.schedule(self.stages, done=[self.keys[0]], failed={self.keys[1]: 1})
        self.assertEqual((state["run"], state["abandoned"], state["blocked"]), (self.keys[2:], [self.keys[1]], [self.rank]))
        self.assertFalse(state["complete"])
        retry = plan.schedule(self.stages, done=[self.keys[0]], failed={self.keys[1]: 1}, attempts=2)
        self.assertEqual(retry["run"], self.keys[1:])


if __name__ == "__main__":
    unittest.main()
