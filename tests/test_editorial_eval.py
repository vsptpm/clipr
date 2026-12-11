"""Editorial evaluation framework (EVL-025): metrics, saved-clip bounds, consistency and label hygiene. No model, no network."""
import unittest

from engine import editorial_eval as ev


def item(identifier, population="owner-project", video="v", start=0.0, end=30.0, **human):
    return dict(id=identifier, population=population, video=video, language="ml", split="development",
                startSeconds=start, endSeconds=end, seconds=end-start, opening="", text="x", human=human)


class MetricTests(unittest.TestCase):
    def test_spearman_and_auc(self):
        self.assertAlmostEqual(ev.spearman([1, 2, 3, 4], [10, 20, 30, 40]), 1.0)
        self.assertAlmostEqual(ev.spearman([1, 2, 3, 4], [4, 3, 2, 1]), -1.0)
        self.assertIsNone(ev.spearman([1, 1, 1], [1, 2, 3]))            # a constant scorer has no ranking
        self.assertEqual(ev.auc([3, 2, 1], [1, 0, 0]), 1.0)
        self.assertEqual(ev.auc([1, 1], [1, 0]), 0.5)                   # ties count half
        self.assertIsNone(ev.auc([1, 2], [1, 1]))                       # needs both classes
        interval = ev.bootstrap(ev.spearman, list(range(20)), list(range(20)))
        self.assertEqual(interval, [1.0, 1.0])

    def test_bounds_from_flat_and_segment_edits(self):
        self.assertEqual(ev._bounds({"startSeconds": "595", "endSeconds": "653"}), (595.0, 653.0))
        self.assertEqual(ev._bounds({"segments": [{"startSeconds": 715.3, "endSeconds": 727.3},
                                                  {"startSeconds": 730.0, "endSeconds": 760.0}]}), (715.3, 760.0))
        self.assertIsNone(ev._bounds({"title": "no bounds"}))

    def test_text_between_uses_overlapping_segments(self):
        segments = [dict(start=0, end=5, text="a"), dict(start=5, end=10, text="b"), dict(start=10, end=15, text="c")]
        self.assertEqual(ev.text_between(segments, 4, 11), "a b c")
        self.assertEqual(ev.text_between(segments, 5, 10), "b")


class ReportTests(unittest.TestCase):
    def test_development_checks_are_not_editorial_labels_and_disagreement_is_reported(self):
        items = [item("own-a", decision="approved", start=0, end=30), item("own-r", decision="rejected", start=40, end=90),
                 item("dev-a", population="development-check", decision="approved", start=40, end=90)]
        result = ev.report(dict(items=items))
        self.assertEqual(result["counts"]["excludedDevelopmentChecks"], 1)
        self.assertEqual((result["counts"]["approved"], result["counts"]["rejected"]), (1, 1))
        self.assertEqual((result["consistency"]["pairs"], result["consistency"]["agree"]), (1, 0))
        longer = result["results"]["length (longer first)"]["all"]["decision"]
        self.assertEqual((longer["n"], longer["value"]), (2, 0.0))
        included = ev.report(dict(items=items), include_development=True)
        self.assertEqual(included["counts"]["approved"], 2)

    def test_readings_files_are_scored_by_item_id_and_missing_readings_left_out(self):
        import json
        import tempfile
        from pathlib import Path
        items = [item(str(n), worth=n, hook=n) for n in range(1, 6)]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"r.json"
            path.write_text(json.dumps(dict(label="m", fields=["hook"], readings=[
                dict(id=str(n), hook=n) for n in range(1, 5)])))
            result = ev.report(dict(items=items), [path])
        hook = result["results"]["m · hook"]["all"]["hook"]
        self.assertEqual((hook["n"], hook["value"]), (4, 1.0))


if __name__ == "__main__":
    unittest.main()
