"""Local semantic check (Sprint 21 item 4): grounding, scoring, rerank, cache and prompt, with a fake caller. No model runs.

These tests show the machinery only. They say nothing about how well a real model reads a clip.
"""
import json
import tempfile
import unittest
from pathlib import Path

from engine import local_selector, semantic_check as sc


def pool():
    rows = [dict(id=f"r{index:05d}", start=index*5.0, end=index*5.0+4.5, text=text) for index, text in enumerate([
        "Welcome back to the channel.", "Today I tried a brutal leg workout.", "It nearly broke me, honestly.",
        "The trick was resting only thirty seconds.", "That is why my legs gave up so early.", "Anyway, see you next time."])]
    candidates = [dict(id="c001", startRow="r00001", endRow="r00003", startSeconds=5.0, endSeconds=19.5, ruleScore=80.0, rank=1),
                  dict(id="c002", startRow="r00003", endRow="r00005", startSeconds=15.0, endSeconds=29.5, ruleScore=78.0, rank=2),
                  dict(id="c003", startRow="r00000", endRow="r00001", startSeconds=0.0, endSeconds=9.5, ruleScore=60.0, rank=3)]
    return dict(source=dict(videoId="x", durationSeconds=30.0, language="en"), rows=rows, candidates=candidates)


def answer(value="yes", rows=("r00001",), quote=""):
    return dict(rows=list(rows), quote=quote, answer=value)


class Grounding(unittest.TestCase):
    def setUp(self):
        self.pool = pool()
        self.rows = sc.clip_rows(self.pool, self.pool["candidates"][0])
        self.ids = [row["id"] for row in self.pool["rows"]]

    def test_clip_rows_inclusive(self):
        self.assertEqual([row["id"] for row in self.rows], ["r00001", "r00002", "r00003"])
        with self.assertRaises(ValueError):
            sc.clip_rows(self.pool, dict(id="bad", startRow="r00009", endRow="r00010"))

    def test_grounded_yes_with_quote(self):
        result = sc.ground(answer(quote="brutal LEG  workout"), self.rows, self.ids)
        self.assertTrue(result["grounded"])
        self.assertEqual((result["answer"], result["value"]), ("yes", 1.0))

    def test_outside_unknown_missing_and_bad_quote_become_unsure(self):
        cases = {"row outside the clip cited": answer(rows=("r00005",)), "unknown row cited": answer(rows=("r09999",)),
                 "no row cited": answer(rows=()), "quote not found in the cited rows": answer(quote="see you next time"),
                 "no valid answer": dict(rows=["r00001"], quote="", answer="maybe")}
        for reason, given in cases.items():
            result = sc.ground(given, self.rows, self.ids)
            self.assertFalse(result["grounded"], reason)
            self.assertEqual(result["reason"], reason)
            self.assertEqual((result["answer"], result["value"]), ("unsure", 0.5))

    def test_quote_must_be_in_a_cited_row_not_just_the_clip(self):
        result = sc.ground(answer(rows=("r00001",), quote="thirty seconds"), self.rows, self.ids)
        self.assertFalse(result["grounded"])

    def test_unsure_needs_no_evidence_and_no_is_grounded_like_yes(self):
        self.assertTrue(sc.ground(answer("unsure", rows=()), self.rows, self.ids)["grounded"])
        result = sc.ground(answer("no", rows=("r00003",)), self.rows, self.ids)
        self.assertEqual((result["answer"], result["value"], result["grounded"]), ("no", 0.0, True))


class Scoring(unittest.TestCase):
    def test_score_and_rerank_keep_rule_score(self):
        checked = {key: dict(value=value) for key, value in zip(sc.KEYS, (1, 1, 0, 0.5, 1))}
        self.assertEqual(sc.score(checked), 70.0)
        self.assertEqual(sc.score({}), 50.0)
        data = pool()
        ranked = sc.rerank(data, {"c001": dict(semantic=20.0), "c002": dict(semantic=90.0)}, weight=0.2)
        self.assertEqual([item["id"] for item in ranked], ["c002", "c001", "c003"])
        first = ranked[0]
        self.assertEqual((first["ruleScore"], first["adjustment"], first["blended"]), (78.0, 8.0, 86.0))
        self.assertEqual(ranked[2]["adjustment"], 0.0)       # no reading: rule score only
        self.assertEqual([item["id"] for item in sc.rerank(data, {}, 0.2)], ["c001", "c002", "c003"])

    def test_all_unsure_keeps_rule_order_and_ties_go_to_rule(self):
        data = pool()
        data["candidates"][1]["ruleScore"] = 80.0
        ranked = sc.rerank(data, {c["id"]: dict(semantic=50.0) for c in data["candidates"]})
        self.assertEqual([item["id"] for item in ranked], ["c001", "c002", "c003"])

    def test_summary_measures_saturation(self):
        readings = [dict(checked={key: sc.ground(answer(), sc.clip_rows(pool(), pool()["candidates"][0])) for key in sc.KEYS},
                         semantic=100.0) for _ in range(2)]
        readings.append(dict(checked={key: sc.ground(answer(rows=("r00005",)), sc.clip_rows(pool(), pool()["candidates"][0]))
                                      for key in sc.KEYS}, semantic=50.0))
        result = sc.summary(readings)
        self.assertEqual(result["yesShare"], 1.0)
        self.assertEqual(result["groundedShare"], round(2/3, 3))
        self.assertEqual(result["questions"]["opening"]["finalYesShare"], round(2/3, 3))
        self.assertEqual(result["allYesShare"], 1.0)
        self.assertEqual(result["distinctScores"], 2)
        self.assertEqual(sc.kendall_tau(["a", "b", "c"], ["a", "b", "c"]), 1.0)
        self.assertEqual(sc.kendall_tau(["a", "b", "c"], ["c", "b", "a"]), -1.0)


class Prompt(unittest.TestCase):
    def test_prompt_shows_only_clip_rows_and_schema_closes_ids(self):
        data = pool()
        rows = sc.clip_rows(data, data["candidates"][0])
        system, user = sc.build_prompt(rows, "ml")
        self.assertIn("r00002 | It nearly broke me, honestly.", user)
        self.assertNotIn("r00000", user)
        self.assertNotIn("r00004", user)
        self.assertIn("(Malayalam)", user)
        for key in sc.KEYS:
            self.assertIn(f"{key}:", user)
        self.assertIn("unsure", system)
        shape = sc.schema(rows)
        self.assertEqual(shape["required"], list(sc.KEYS))
        item = shape["properties"]["ending"]
        self.assertEqual(item["required"], ["rows", "quote", "answer"])      # evidence before the answer
        self.assertEqual(item["properties"]["rows"]["items"]["enum"], ["r00001", "r00002", "r00003"])
        self.assertEqual(item["properties"]["quote"]["maxLength"], sc.QUOTE_LIMIT)


class CheckAndCache(unittest.TestCase):
    def test_check_uses_cache_on_rerun_and_records_errors(self):
        data = pool()
        calls = []

        def ask(system, user, shape):
            calls.append(user)
            if "nearly broke" not in user and "Welcome" in user:
                raise local_selector.LocalModelError("cut answer")
            ids = shape["properties"]["opening"]["properties"]["rows"]["items"]["enum"]
            return {key: answer(rows=(ids[0],)) for key in sc.KEYS}, dict(seconds=1.5)

        with tempfile.TemporaryDirectory() as folder:
            cache = sc.Cache(Path(folder))
            first = sc.check(data, data["candidates"], ask, "sha256:abc", cache)
            self.assertEqual(len(calls), 3)
            self.assertEqual([r["semantic"] for r in first], [100.0, 100.0, None])
            self.assertEqual(first[2]["error"], "cut answer")
            self.assertTrue(all(r["label"] == sc.LABEL for r in first))
            self.assertEqual(len(list(Path(folder).glob("*.json"))), 2)      # failures are not cached
            second = sc.check(data, data["candidates"][:2], ask, "sha256:abc", cache)
            self.assertEqual(len(calls), 3)
            self.assertTrue(all(r["cached"] for r in second))
            self.assertEqual([r["semantic"] for r in second], [100.0, 100.0])
            sc.check(data, data["candidates"][:1], ask, "sha256:other", cache)  # another model digest misses
            self.assertEqual(len(calls), 4)

    def test_cache_key_parts(self):
        rows = pool()["rows"][:2]
        key = sc.cache_key("d1", rows)
        self.assertNotEqual(key, sc.cache_key("d2", rows))
        self.assertNotEqual(key, sc.cache_key("d1", rows, "semantic-check-v0"))
        changed = [dict(rows[0]), rows[1]]
        changed[0]["text"] += "!"
        self.assertNotEqual(key, sc.cache_key("d1", changed))

    def test_test_pool_shape(self):
        transcript = dict(language=dict(requested="en"), segments=[
            dict(start=i*6.0, end=i*6.0+5.0, text=f"Sentence about {['squats', 'protein', 'sleeping', 'running', 'stretching'][i%5]} and {'abcdefghij'[i%10]*4}.")
            for i in range(30)])
        data = sc.test_pool(transcript, count=3)
        self.assertEqual(data["source"]["language"], "en")
        self.assertLessEqual(len(data["candidates"]), 3)
        self.assertEqual(data["candidates"][0]["ruleScore"], 100.0)
        for candidate in data["candidates"]:
            rows = sc.clip_rows(data, candidate)
            self.assertGreaterEqual(rows[-1]["end"]-rows[0]["start"], 14.0)
        json.dumps(data)


if __name__ == "__main__":
    unittest.main()
