"""Narrative assembly (EDT-012): a moment and its roles become an ordinary Story timeline, or a refusal with a reason.

The examples file holds a developer's reading of saved nominations. It checks the mechanics. It is not a rating and
says nothing about whether Clipr can find the roles on its own.
"""
import json
import unittest
from pathlib import Path

from engine import narrative, timeline

EXAMPLES = Path(__file__).parent/"narrative_examples"/"nasa-hwhap-418.json"


def spoken(*sentences, gap=0.5):
    """Rows from (seconds, text) pairs, one after another."""
    rows, at = [], 10.0
    for index, (length, text) in enumerate(sentences):
        rows.append(dict(id=f"r{index:05d}", index=index, start=at, end=at+length, text=text, measured=True))
        at += length+gap
    return rows


def moment(rows, roles, core, **more):
    return dict(title="t", startRow=rows[0]["id"], endRow=rows[-1]["id"], roles={f"r{k:05d}": v for k, v in roles.items()}, core=[f"r{k:05d}" for k in core], **more)


class AssemblyTests(unittest.TestCase):
    def setUp(self):
        self.rows = spoken((6, "Here is the question."), (8, "Some background first."), (9, "The background said again."), (10, "The point is this."),
                           (5, "A side remark."), (7, "And that is where it lands."), (4, "Thanks."))
        self.moment = moment(self.rows[:6], {0: "hook", 1: "context", 2: "redundant", 3: "insight", 4: "aside", 5: "payoff"}, [0, 3, 5])

    def test_it_keeps_what_must_stay_in_spoken_order_and_drops_the_rest(self):
        made = narrative.assemble(self.rows, self.moment, 40)
        self.assertTrue(made["fits"])
        self.assertEqual([item["rows"] for item in made["kept"]], [["r00000"], ["r00001"], ["r00003"], ["r00005"]])
        self.assertEqual([item["role"] for item in made["omitted"]], ["redundant", "aside"])
        starts = [cut["startSeconds"] for cut in made["cuts"]]
        self.assertEqual(starts, sorted(starts))
        self.assertLessEqual(made["seconds"], 40)
        self.assertEqual([check["result"] for check in made["checks"] if check["check"] == "chronology"], ["passed"])

    def test_the_story_is_an_ordinary_story_timeline_with_source_times(self):
        made = narrative.assemble(self.rows, self.moment, 40, source_id="abc")
        clip = made["clip"]
        plan = timeline.story_mapping(dict(clip, output={}), self.rows[-1]["end"]+1, "abc")
        self.assertEqual(len(plan.cuts), len(made["cuts"]))
        self.assertAlmostEqual(float(plan.duration), made["seconds"], delta=0.1)
        # The second cut's first output frame maps back to the source time of the sentence it opens with.
        key, source = plan.to_source(float(made["cuts"][0]["endSeconds"]-made["cuts"][0]["startSeconds"])+0.2)
        self.assertEqual(key, "s2")
        self.assertAlmostEqual(float(source), made["cuts"][1]["startSeconds"]+0.2, delta=0.1)
        for segment, cut in zip(clip["segments"], made["cuts"]):
            first, last = self.rows[narrative.index_of(cut["startRow"])], self.rows[narrative.index_of(cut["endRow"])]
            self.assertLessEqual(segment["startSeconds"], first["start"])
            self.assertGreaterEqual(segment["endSeconds"], last["end"])
            self.assertLess(first["start"]-segment["startSeconds"], 0.3)
        # Neighbouring kept sentences are one cut; a dropped sentence between two kept ones makes two.
        self.assertEqual([(cut["startRow"], cut["endRow"]) for cut in made["cuts"]], [("r00000", "r00001"), ("r00003", "r00003"), ("r00005", "r00005")])
        for a, b in zip(made["cuts"], made["cuts"][1:]):
            self.assertLessEqual(a["endSeconds"], b["startSeconds"])

    def test_a_smaller_budget_drops_the_optional_sentence_and_never_a_needed_one(self):
        made = narrative.assemble(self.rows, self.moment, 26)
        self.assertTrue(made["fits"])
        self.assertEqual([item["rows"][0] for item in made["kept"]], ["r00000", "r00003", "r00005"])

    def test_it_refuses_rather_than_force_a_story_into_the_budget(self):
        made = narrative.assemble(self.rows, self.moment, 20)
        self.assertFalse(made["fits"])
        self.assertIn("does not fit", made["reason"])
        self.assertNotIn("clip", made)
        self.assertGreater(made["seconds"], 20)

    def test_a_moment_without_a_payoff_is_incomplete(self):
        made = narrative.assemble(self.rows, moment(self.rows[:4], {0: "hook", 1: "context", 3: "insight"}, [0, 3]), 60)
        self.assertFalse(made["fits"])
        self.assertIn("incomplete", made["reason"])
        self.assertIn("payoff", made["reason"])

    def test_what_a_kept_sentence_leans_on_is_kept(self):
        leaning = dict(self.moment, needs={"r00005": ["r00004"]})
        made = narrative.assemble(self.rows, leaning, 40)
        self.assertIn(["r00004"], [item["rows"] for item in made["kept"]])

    def test_dropping_a_sentence_that_limits_a_kept_one_is_refused_as_misleading(self):
        rows = spoken((6, "Here is the claim."), (9, "It always works."), (20, "But only in the laboratory, never in the field."), (6, "So we shipped it."))
        made = narrative.assemble(rows, moment(rows, {0: "hook", 1: "insight", 2: "context", 3: "payoff"}, [0, 1, 3]), 30)
        self.assertFalse(made["fits"])
        self.assertIn("misleading", made["reason"])
        kept = narrative.assemble(rows, moment(rows, {0: "hook", 1: "insight", 2: "context", 3: "payoff"}, [0, 1, 3]), 60)
        self.assertTrue(kept["fits"])
        self.assertEqual(len(kept["cuts"]), 1)

    def test_a_sentence_split_across_rows_stays_whole_and_a_range_cutting_one_is_widened(self):
        rows = spoken((6, "It starts here and"), (5, "ends here."), (7, "The point."), (6, "The landing, which runs"), (3, "on."))
        cut = dict(title="t", startRow="r00001", endRow="r00003", roles={"r00001": "hook", "r00002": "insight", "r00003": "payoff"}, core=["r00001", "r00002", "r00003"])
        made = narrative.assemble(rows, cut, 60)
        self.assertEqual((made["startRow"], made["endRow"]), ("r00000", "r00004"))
        self.assertEqual(made["checks"][0]["result"], "widened")
        self.assertEqual(made["kept"][0]["rows"], ["r00000", "r00001"])
        self.assertEqual(made["kept"][-1]["rows"], ["r00003", "r00004"])

    def test_rows_outside_the_moment_and_unknown_roles_are_errors(self):
        with self.assertRaises(ValueError):
            narrative.assemble(self.rows, dict(self.moment, core=["r00006"]), 60)
        with self.assertRaises(ValueError):
            narrative.assemble(self.rows, dict(self.moment, roles={"r00000": "climax"}), 60)


class SavedExampleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.document = json.loads(EXAMPLES.read_text(encoding="utf-8"))
        cls.rows = narrative.saved_rows(cls.document)
        cls.report = narrative.study(cls.rows, cls.document, (60, 90), cls.document["constrainedCandidates"])

    def test_the_examples_say_who_wrote_them(self):
        self.assertIn("developer", self.document["annotatedBy"])
        self.assertIn("not evidence that Clipr can find roles", self.document["note"])
        self.assertEqual(self.report["annotationSource"], self.document["annotatedBy"])

    def test_every_assembled_story_is_a_valid_timeline_inside_its_moment_and_budget(self):
        end = self.rows[-1]["end"]+1
        for example in self.document["moments"]:
            for budget in (60, 90, 120):
                made = narrative.assemble(self.rows, example, budget)
                first, last = self.rows[narrative.index_of(made["startRow"])], self.rows[narrative.index_of(made["endRow"])]
                if not made["fits"]:
                    self.assertNotIn("clip", made)
                    self.assertTrue(made["reason"])
                    continue
                timeline.story_mapping(dict(made["clip"], output={}), end, "local")
                self.assertLessEqual(made["seconds"], budget)
                self.assertLessEqual(made["seconds"], made["momentSeconds"]+1)
                self.assertGreaterEqual(made["cuts"][0]["startSeconds"], first["start"]-0.2)
                self.assertLessEqual(made["cuts"][-1]["endSeconds"], last["end"]+0.3)
                kept = {row for item in made["kept"] for row in item["rows"]}
                self.assertTrue(set(example["core"]) <= kept)

    def test_some_moments_are_refused_at_sixty_seconds_and_fit_at_ninety(self):
        fits = self.report["summary"]["fits"]["annotated"]
        self.assertEqual(self.report["summary"]["moments"], 9)
        self.assertEqual((fits["60"], fits["90"]), (5, 9))

    def test_the_constrained_candidates_are_compared_by_the_roles_they_hold(self):
        found = {item["candidate"]: item for entry in self.report["moments"] for item in entry["constrainedCandidates"]}
        self.assertEqual(sorted(found), ["r00128+4", "r00244+4", "r00388+6"])
        self.assertEqual(found["r00128+4"]["missingRoles"], ["insight", "payoff"])
        self.assertEqual(found["r00244+4"]["missingRoles"], ["payoff"])
        self.assertEqual(found["r00388+6"]["roles"], ["payoff"])

    def test_the_mechanical_guess_is_measured_not_trusted(self):
        recall = self.report["summary"]["guessMeanRecallOfAnnotatedCore"]
        self.assertIsNotNone(recall)
        self.assertLess(recall, 0.6)          # it is a baseline: if this ever rises, look at why before believing it


if __name__ == "__main__":
    unittest.main()
