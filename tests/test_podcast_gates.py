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


if __name__ == "__main__":
    unittest.main()
