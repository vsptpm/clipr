import json
import unittest

from engine import podcast_gates as gates


def transcript(sentences=40, words=6, step=0.5):
    segments, at = [], 0.0
    for n in range(sentences):
        items = []
        for i in range(words):
            text = f"word{n}x{i}"+("." if i == words-1 else "")
            items.append(dict(start=round(at, 3), end=round(at+step*0.8, 3), text=text))
            at += step
        at += 0.4
        segments.append(dict(start=items[0]["start"], end=items[-1]["end"], text=" ".join(w["text"] for w in items), words=items))
    return dict(segments=segments, source=dict(durationSeconds=at))


def result(source, spans, asked=5, made=2, duration=1500):
    clips = []
    for first, last in spans:
        a, b = source["segments"][first]["start"]-0.1, source["segments"][last]["end"]+0.2
        clips.append(dict(startSeconds=max(0, a), endSeconds=b, durationSeconds=b-max(0, a), score=90, title="t", reason="r",
                          text=" ".join(s["text"] for s in source["segments"][first:last+1])))
    return dict(recommendations=clips, limits=dict(count=asked), source=dict(durationSeconds=duration), requests=dict(made=made, reused=0))


class PodcastGateTests(unittest.TestCase):
    def status(self, report, name):
        return next(item["status"] for item in report["measured"] if item["gate"].startswith(name))

    def test_clean_sentence_cuts_meet_the_measured_gates(self):
        source = transcript()
        report = gates.measure(result(source, [(0, 5), (8, 13), (16, 21), (24, 29)]), source)
        for name in ("hook", "completeness", "no cut inside", "diversity: enough", "diversity: no pair", "provider requests"):
            self.assertEqual(self.status(report, name), "met", name)
        self.assertEqual(self.status(report, "timestamp accuracy"), "not measured")

    def test_a_cut_inside_a_sentence_or_word_is_reported(self):
        source = transcript()
        bad = result(source, [(0, 5)])
        bad["recommendations"][0]["startSeconds"] = source["segments"][0]["words"][2]["start"]+0.1      # inside the third word
        bad["recommendations"][0]["endSeconds"] = source["segments"][5]["words"][3]["end"]+0.1          # mid-sentence
        report = gates.measure(bad, source)
        self.assertEqual(self.status(report, "hook"), "not met")
        self.assertEqual(self.status(report, "completeness"), "not met")
        self.assertEqual(self.status(report, "no cut inside"), "not met")

    def test_annotations_shortfall_overlap_and_request_count(self):
        source = transcript()
        found = result(source, [(0, 5), (4, 9)], made=5)
        marks = [found["recommendations"][0]["startSeconds"]+0.1, found["recommendations"][0]["endSeconds"]-0.1]
        report = gates.measure(found, source, dict(sentenceBoundaries=marks))
        self.assertEqual(self.status(report, "timestamp accuracy"), "not met")       # 2 of 4 cut points are near a mark
        self.assertEqual(self.status(report, "diversity: enough"), "not met")
        self.assertEqual(self.status(report, "diversity: no pair"), "not met")
        self.assertEqual(self.status(report, "provider requests"), "not met")
        self.assertEqual(self.status(gates.measure(result(source, [(0, 5)], duration=600), source), "diversity: enough"), "not measured")

    def test_human_gates_are_never_filled_in_and_the_sheet_hides_model_scores(self):
        source = transcript()
        found = result(source, [(8, 13), (0, 5)])
        report = gates.measure(found, source)
        self.assertTrue(all(item["status"] == "needs an independent reviewer" for item in report["human"]))
        sheet = gates.rating_sheet(found)
        self.assertEqual([clip["number"] for clip in sheet["clips"]], [1, 2])
        self.assertLess(sheet["clips"][0]["startSeconds"], sheet["clips"][1]["startSeconds"])
        self.assertTrue(all(value is None for clip in sheet["clips"] for value in clip["ratings"].values()))
        self.assertNotIn('"score"', json.dumps(sheet))
        self.assertNotIn('"reason"', json.dumps(sheet))

    def test_a_transcript_without_word_times_is_not_measured(self):
        source = transcript()
        bare = dict(source, segments=[{k: v for k, v in segment.items() if k != "words"} for segment in source["segments"]])
        self.assertEqual(self.status(gates.measure(result(source, [(0, 5)]), bare), "hook"), "not measured")

    def test_a_filled_sheet_is_scored_only_with_a_named_reviewer_and_every_answer(self):
        def sheet(reviewer, rows):
            return dict(reviewer=reviewer, clips=[dict(number=number, ratings=dict(zip(
                ("worthPosting", "firstThreeSeconds", "understoodAlone", "finishedThought", "sameTopicAs"), row))) for number, row in enumerate(rows, 1)])
        rows = [(5, 4, "yes", "Yes", None), (4, 4, "yes", "yes", ""), (4, 2, "yes", "yes", None), (2, 5, "yes", "no", None), (3, 3, "no", "yes", None)]
        status = lambda report: {row["gate"]: row["status"] for row in report["human"]}
        blank = gates.score_ratings(gates.rating_sheet(dict(recommendations=[dict(startSeconds=0, endSeconds=30, text="x")])))
        self.assertEqual(set(status(blank).values()), {"not measured"})                      # the blank form settles nothing
        self.assertEqual(set(status(gates.score_ratings(sheet("", rows))).values()), {"not measured"})      # no reviewer named
        scored = gates.score_ratings(sheet("A. Reviewer", rows))
        # 3 of 5 worth posting is under 70%; 3 of 5 hooks meets 60%; 4 of 5 understood and finished meet 80%; no repeats.
        self.assertEqual(status(scored), dict(worthPosting="not met", firstThreeSeconds="met", understoodAlone="met",
                                              finishedThought="met", sameTopicAs="met"))
        partial = gates.score_ratings(sheet("A. Reviewer", rows[:4]+[(None, 3, "no", "yes", None)]))
        self.assertEqual((status(partial)["worthPosting"], status(partial)["firstThreeSeconds"]), ("not measured", "met"))
        repeat = gates.score_ratings(sheet("A. Reviewer", rows[:4]+[(3, 3, "no", "yes", 2)]))
        self.assertEqual(status(repeat)["sameTopicAs"], "not met")
        with self.assertRaisesRegex(ValueError, "worthPosting"):
            gates.score_ratings(sheet("A. Reviewer", [(9, 4, "yes", "yes", None)]))

    def test_a_sheet_for_several_runs_is_scored_for_one_run_and_the_review_page_is_blind(self):
        import tempfile
        from pathlib import Path
        from engine import highlights, review_page
        words = [dict(text="".join(chr(97+int(d)) for d in f"{i:03d}")+"qx"[i%2]*3+".", start=i*4.0, end=i*4.0+3.0) for i in range(60)]
        transcript = dict(version="transcript-v1", source=dict(durationSeconds=240.0), segments=[dict(start=0.0, end=240.0, text=" ".join(w["text"] for w in words), words=words)])
        answers = lambda picks: {"0": dict(highlights=[dict(startRow=f"r{a:05d}", endRow=f"r{b:05d}", title="Secret "+"alpha bravo charlie delta echo foxtrot golf hotel india".split()[a//5], reason="why", topic="t", score=80+i)
                                                         for i, (a, b) in enumerate(picks)])}
        from engine.stages import Store
        with tempfile.TemporaryDirectory() as folder:
            with Store(Path(folder)/"stages.sqlite3") as store:
                one = highlights.build(transcript, highlights.replay(answers([(0, 5), (10, 15), (20, 40)])), count=2, store=store)
                two = highlights.build(transcript, highlights.replay(answers([(10, 15), (30, 36)])), count=2, store=store, refresh=True)
            self.assertEqual([len(w["accepted"]) for w in one["windows"]], [2])
            out = review_page.build([("one", one), ("two", two)], transcript, None, Path(folder), "Review")
            self.assertEqual(out["clips"], 3)
            self.assertEqual((out["runs"][0]["nominations"], out["runs"][0]["accepted"], out["runs"][0]["refused"]), (3, 2, 1))
            page = (Path(folder)/"review.html").read_text(encoding="utf-8")
            self.assertNotIn("Secret", page)
            self.assertIn("Secret alpha", (Path(folder)/"comparison.html").read_text(encoding="utf-8"))
            sheet = json.loads((Path(folder)/"rating-sheet.json").read_text(encoding="utf-8"))
            # Shuffled: a fixed random order, the same clips, and the run of each clip kept apart from what the reviewer opens.
            mixed = Path(folder)/"mixed"
            review_page.build([("one", one), ("two", two)], transcript, None, mixed, "Review", shuffle=4)
            again = Path(folder)/"again"
            review_page.build([("one", one), ("two", two)], transcript, None, again, "Review", shuffle=4)
            shuffled = json.loads((mixed/"rating-sheet.json").read_text(encoding="utf-8"))
            self.assertEqual(shuffled, json.loads((again/"rating-sheet.json").read_text(encoding="utf-8")))
            self.assertEqual(sorted(clip["startRow"] for clip in shuffled["clips"]), sorted(clip["startRow"] for clip in sheet["clips"]))
            self.assertNotEqual([clip["startRow"] for clip in shuffled["clips"]], [clip["startRow"] for clip in sheet["clips"]])
            key = json.loads((mixed/"arm-key.json").read_text(encoding="utf-8"))
            self.assertEqual({tuple(item["run"] for item in clip["runs"]) for clip in key["clips"]}, {("one",), ("two",), ("one", "two")})
            blind = (mixed/"review.html").read_text(encoding="utf-8")
            for hidden in ("Secret", '"run"', '"rank"', '"score"', "why"):
                self.assertNotIn(hidden, blind)
        self.assertEqual([clip["number"] for clip in sheet["clips"]], [1, 2, 3])
        self.assertTrue(all(value is None for clip in sheet["clips"] for value in clip["ratings"].values()))
        sheet["reviewer"] = "A. Reviewer"
        for clip in sheet["clips"]:
            clip["ratings"] = dict(worthPosting=4, firstThreeSeconds=4, understoodAlone="yes", finishedThought="yes", sameTopicAs=None)
        sheet["clips"][1]["ratings"]["sameTopicAs"] = 3                       # clip 3 belongs to the second run only
        first = gates.score_ratings(gates.for_result(sheet, one))
        self.assertEqual(first["clips"], 2)
        self.assertEqual({item["gate"]: item["status"] for item in first["human"]}["sameTopicAs"], "met")
        second = gates.score_ratings(gates.for_result(sheet, two))
        self.assertEqual({item["gate"]: item["status"] for item in second["human"]}["sameTopicAs"], "not met")
        with self.assertRaises(ValueError):
            gates.for_result(dict(sheet, clips=sheet["clips"][:1]), one)


if __name__ == "__main__":
    unittest.main()
