"""EVD-019: accepted numeric times whose digits also read as a clock time are labelled, never changed or rejected."""
import copy
import json
import unittest

from engine.observation_contract import validate_rows
from engine.observation_replay import capture, replay

TRAVEL, FOOD = 115.897, 177.969


def row(start, end, kind="action", description="Something happens.", **extra):
    return dict(startSeconds=start, endSeconds=end, kind=kind, modality="picture", description=description,
                timing="approximate", **extra)


class ClockDigitLabel(unittest.TestCase):
    def test_saved_food_values_are_accepted_unchanged_and_labelled_per_field(self):
        rows = [row(0, 4, "introduction"), row(8, 35, "demonstration"), row(103.0, 136.0), row(100, 135)]
        before = copy.deepcopy(rows)
        kept, diagnostics = validate_rows(rows, "RU-0vjjvSiI", FOOD, provider=True)
        self.assertEqual(rows, before)
        self.assertEqual([(item["startSeconds"], item["endSeconds"]) for item in kept],
                         [(0, 4), (8, 35), (103.0, 136.0), (100, 135)])
        self.assertEqual((diagnostics["counts"], diagnostics["rejectedRows"], diagnostics["issues"],
                          diagnostics["normalisations"]), ({}, 0, [], []))
        self.assertEqual(diagnostics["clockDigits"], [
            dict(row=3, field="startSeconds", label="ambiguous-clock-digits", seconds=103.0, clockSeconds=63.0),
            dict(row=3, field="endSeconds", label="ambiguous-clock-digits", seconds=136.0, clockSeconds=96.0),
            dict(row=4, field="startSeconds", label="ambiguous-clock-digits", seconds=100, clockSeconds=60.0),
            dict(row=4, field="endSeconds", label="ambiguous-clock-digits", seconds=135, clockSeconds=95.0)])

    def test_saved_travel_values(self):
        # Accepted V2 rows 0-15 and 20-45 are plain seconds. The out-of-source reveal rows stay rejected exactly
        # as before and carry no label, because the label is only for accepted times.
        rows = [row(0, 15, "hook"), row(20, 45), row(144, 155, "reveal"), row(143.5, 115.897, "reveal"),
                row(140.0, 155.897, "reveal"), row(104, 114, "reveal")]
        kept, diagnostics = validate_rows(rows, "GvVR1SV95UU", TRAVEL, provider=True)
        self.assertEqual([(item["startSeconds"], item["endSeconds"]) for item in kept], [(0, 15), (20, 45), (104, 114)])
        self.assertEqual(diagnostics["counts"], {"outside-source": 4, "invalid-interval": 1})
        self.assertEqual(diagnostics["rejectedRows"], 3)
        # 104 and 114 are true seconds here, yet 1:04 and 1:14 also lie inside the source: the label says
        # "two readings exist", not "this value is wrong".
        self.assertEqual([(item["row"], item["field"], item["seconds"], item["clockSeconds"]) for item in diagnostics["clockDigits"]],
                         [(6, "startSeconds", 104, 64.0), (6, "endSeconds", 114, 74.0)])

    def test_label_changes_no_other_output(self):
        rows = [row(103, 136), row(20, 45), row(103, 136), row(196, 230), dict(row(50, 60), extra=1), row("110.5", 112)]
        kept, diagnostics = validate_rows(rows, "v", FOOD, provider=True, revision="r")
        others = {key: value for key, value in diagnostics.items() if key != "clockDigits"}
        self.assertEqual(sorted(others), ["counts", "issues", "normalisations", "rejectedRows"])
        self.assertEqual(others["counts"], {"duplicate": 1, "outside-source": 2, "unexpected-field": 1})
        self.assertEqual(others["rejectedRows"], 3)
        self.assertEqual([set(item) for item in kept], [{"startSeconds", "endSeconds", "kind", "modality", "description",
                                                         "timing", "id", "videoId", "sourceVersion", "origin"}]*3)
        # A normalised string time is labelled with the number that was kept.
        self.assertEqual([(item["row"], item["field"], item["seconds"]) for item in diagnostics["clockDigits"]],
                         [(1, "startSeconds", 103), (1, "endSeconds", 136), (6, "startSeconds", 110.5), (6, "endSeconds", 112)])

    def test_values_with_one_reading_get_no_label(self):
        for start, end in ((0, 99.9), (160, 170), (166, 177), (60, 99)):
            self.assertEqual(validate_rows([row(start, end)], "v", FOOD, provider=True)[1]["clockDigits"], [], (start, end))
        # Below 100 there is no clock reading at all.
        self.assertEqual(validate_rows([row(10, 50)], "v", 59, provider=True)[1]["clockDigits"], [])

    def test_clock_fields_and_replay_carry_the_label(self):
        agreed = row(100, 135, startClock="1:40", endClock="2:15")
        kept, diagnostics = validate_rows([agreed], "v", FOOD, provider=True, clock=True)
        self.assertEqual(len(kept), 1)
        self.assertEqual([(item["field"], item["clockFieldAgrees"]) for item in diagnostics["clockDigits"]],
                         [("startSeconds", True), ("endSeconds", True)])
        config = dict(promptDigest="p", schemaDigest="s", videoInputDigest="v")
        document, envelope = capture(json.dumps({"timedObservations": [row(103.0, 136.0)]}), config, "v", FOOD, None, ((0, FOOD),))
        _, live = validate_rows(document["timedObservations"], "v", FOOD, provider=True, bounds=((0, FOOD),))
        offline = replay(json.loads(json.dumps(envelope)))
        self.assertEqual(offline["clockDigits"], live["clockDigits"])
        self.assertEqual(offline["kept"], 1)


if __name__ == "__main__":
    unittest.main()
