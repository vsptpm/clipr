"""Editorial pipeline v2 (engine.moments): discovery, construction, verification and ranking, with a fake model."""
import tempfile
import unittest
from pathlib import Path

from engine import moments
from engine.stages import Store
from engine.workspace import Cancelled


def transcript(texts, step=6.0):
    return dict(version="transcript-v1", source=dict(durationSeconds=len(texts)*step),
                segments=[dict(start=i*step, end=i*step+step-0.5, text=t) for i, t in enumerate(texts)])


STORY = ["Welcome back to the show.", "Today we talk about the shuttle.", "Why did the shuttle need wings at all?",
         "The wings came from a military requirement for cross range.", "The air force wanted to land after one orbit.",
         "So the orbiter grew a large delta wing.", "That wing made the heat shield far harder.", "And that is why the tiles mattered so much.",
         "Anyway, what did you do next?", "I moved to the training division.", "It was a quiet year.", "We wrote many manuals."]
SEEDS = [dict(startRow="r00003", endRow="r00007")]


def answer_story(request, beat):
    ids = request["schema"]["properties"]["roles"]["required"] if "roles" in request["schema"]["properties"] else None
    if request["version"] == moments.CONSTRUCT_PROMPT:
        roles = {row: "outside" for row in ids}
        roles.update({"r00002": "hook", "r00003": "context", "r00004": "context", "r00005": "insight", "r00006": "insight", "r00007": "payoff"})
        return dict(verdict="story", reason="a question and its answer", title="Why the shuttle had wings", opening="r00002",
                    payoff="r00007", roles=roles), dict(promptTokens=10, outputTokens=5)
    ids = request["schema"]["properties"]["hookRow"]["enum"]
    return dict(standaloneOpening="yes", missingReference="none", missingReferenceText="", hook="strong", continuity="smooth",
                payoff="complete", topicDrift="none", unnecessaryContent="none", keep="yes", why="clear", hookRow=ids[0],
                payoffRow=ids[-1]), dict(promptTokens=10, outputTokens=5)


class MomentsTests(unittest.TestCase):
    def test_discovery_widens_seeds_beyond_the_clip_budget_and_merges_overlaps(self):
        rows = moments.highlights.rows(transcript(STORY))
        regions = moments.discover(rows, SEEDS+[dict(startRow="r00004", endRow="r00006")], before=12, after=12)
        self.assertEqual(len(regions), 1)
        self.assertLess(regions[0]["first"], 3)
        self.assertGreater(regions[0]["last"], 7)
        self.assertEqual(len(regions[0]["seeds"]), 2)

    def test_a_story_is_built_from_the_model_roles_and_recommended_without_a_numeric_score(self):
        result = moments.run(transcript(STORY), SEEDS, answer_story, count=5, minimum=15, maximum=60)
        self.assertEqual(len(result["recommendations"]), 1)
        clip = result["recommendations"][0]
        self.assertEqual((clip["startRow"], clip["endRow"]), ("r00002", "r00007"))
        self.assertNotIn("score", clip)
        self.assertTrue(clip["properties"]["standaloneOpening"])
        self.assertTrue(result["shortfall"].startswith("1 of 5: only clips that pass every editorial check are recommended"))
        self.assertEqual(clip["status"], "recommended")

    def test_rules_veto_a_kind_verifier(self):
        def opening_on_connective(request, beat):
            answer, used = answer_story(request, beat)
            if request["version"] == moments.CONSTRUCT_PROMPT:
                answer.update(opening="r00007", payoff="r00007", roles={row: "insight" for row in answer["roles"]})
            return answer, used
        result = moments.run(transcript(STORY), SEEDS, opening_on_connective, minimum=1, maximum=60)
        self.assertEqual(result["recommendations"], [])
        # Valid but uncertain: shown for review with its concerns, never recommended or marked verified (EDT-018).
        self.assertEqual(len(result["review"]), 1)
        item = result["review"][0]
        self.assertEqual(item["status"], "review")
        self.assertIn("opening needs earlier context", item["heldBack"])
        self.assertIn("uncertain standalone context: the opening may need earlier context", item["concerns"])
        self.assertNotIn("score", item)

    def test_the_model_may_say_there_is_no_story(self):
        def none(request, beat):
            return dict(verdict="none", reason="small talk", title="", opening="r00001", payoff="r00001", roles={}), {}
        result = moments.run(transcript(STORY), SEEDS, none)
        self.assertEqual(result["recommendations"], [])
        self.assertTrue(result["refused"][0]["reason"].startswith("no complete moment"))

    def test_a_story_too_long_for_the_budget_is_refused_rather_than_cut_mid_thought(self):
        result = moments.run(transcript(STORY, step=20.0), SEEDS, answer_story, minimum=15, maximum=30)
        self.assertEqual(result["recommendations"], [])
        self.assertIn("cannot fit in 30 s", result["refused"][0]["reason"])

    def test_finished_calls_are_reused_and_a_cancelled_run_stops(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"stages.sqlite3"
            calls = []

            def counting(request, beat):
                calls.append(request["version"])
                return answer_story(request, beat)
            with Store(path) as store:
                first = moments.run(transcript(STORY), SEEDS, counting, store=store, run_id="r1")
            with Store(path) as store:
                second = moments.run(transcript(STORY), SEEDS, counting, store=store, run_id="r1")
            self.assertEqual(len(calls), 2)
            self.assertEqual(second["requests"], dict(made=0, reused=2))
            self.assertEqual(first["recommendations"][0]["startRow"], second["recommendations"][0]["startRow"])

            def cancelling(request, beat):
                with Store(path) as other:
                    other.cancel("r2")
                beat()
                return answer_story(request, beat)
            with Store(path) as store, self.assertRaises(Cancelled):
                moments.run(transcript(STORY), [dict(startRow="r00009", endRow="r00011")], cancelling, store=store, run_id="r2")

    def test_the_no_model_baseline_runs(self):
        result = moments.run(transcript(STORY), SEEDS, None, minimum=10, maximum=60)
        self.assertEqual(result["origin"]["kind"], "deterministic")
        self.assertEqual(result["requests"], dict(made=0, reused=0))


if __name__ == "__main__":
    unittest.main()


VLOG = ["Okay guys we are in the kitchen now.", "First we switch on the big cooker.", "The milk is going in the pot now.",
        "We wait for it to heat up slowly on the flame.", "Mom always made this at home on special days.", "Now we add the sugar and the fruit.",
        "Stir it and keep watching the pot closely.", "Look look it is rising up now.", "And there it boils over, everyone is laughing.",
        "That means good luck for the new house.", "Next we will show you the balcony.", "It has a nice view of the city."]


def vlog_answer(roles):
    def ask(request, beat):
        if "roles" in request["schema"]["properties"]:
            ids = request["schema"]["properties"]["roles"]["required"]
            given = {row: "outside" for row in ids}
            given.update(roles)
            return dict(verdict="story", reason="milk boils over", title="The milk boils over", opening="r00001", payoff="r00008",
                        roles=given), dict(promptTokens=10, outputTokens=5)
        ids = request["schema"]["properties"]["hookRow"]["enum"]
        return dict(standaloneOpening="yes", missingReference="none", missingReferenceText="", hook="strong", continuity="smooth",
                    payoff="complete", topicDrift="none", unnecessaryContent="none", keep="yes", why="lands", hookRow=ids[0],
                    payoffRow=ids[-1]), dict(promptTokens=10, outputTokens=5)
    return ask


class EditorialPolicyTests(unittest.TestCase):
    """EDT-016: a vlog moment can land on an action, a state change or a reaction without a spoken point."""
    ROLES = {"r00001": "hook", "r00002": "action", "r00003": "state-change", "r00004": "aside", "r00005": "action",
             "r00006": "action", "r00007": "state-change", "r00008": "reaction"}

    def test_vlog_policy_builds_a_story_without_any_insight(self):
        result = moments.run(transcript(VLOG, step=9.0), [dict(startRow="r00002", endRow="r00008")], vlog_answer(self.ROLES),
                             minimum=15, maximum=45, policy="vlog")
        self.assertEqual(result["policy"], "vlog")
        self.assertEqual(len(result["recommendations"]), 1, result["refused"])
        clip = result["recommendations"][0]
        self.assertEqual(clip["roles"]["r00008"], "reaction")
        self.assertIn("r00008", [row for i in clip["rows"] for row in [f"r{i:05d}"]])
        self.assertNotIn("insight", clip["roles"].values())

    def test_podcast_policy_still_requires_a_spoken_point(self):
        podcast_roles = {row: ("context" if role not in ("hook",) else role) for row, role in self.ROLES.items()}
        podcast_roles["r00008"] = "payoff"
        rows = moments.highlights.rows(transcript(VLOG, step=9.0))
        region = moments.discover(rows, [dict(startRow="r00002", endRow="r00008")])[0]
        answer = dict(verdict="story", title="t", opening="r00001", payoff="r00008", roles=podcast_roles)
        clip = moments.construct(rows, region, answer, 15, 45)
        self.assertEqual(clip["kind"], "refused")
        self.assertIn("insight", clip["reason"])

    def test_policy_roles_and_unverified_summary_in_the_request(self):
        rows = moments.highlights.rows(transcript(VLOG))
        region = moments.discover(rows, [dict(startRow="r00002", endRow="r00008")])[0]
        plain = moments.construct_request(rows, region)
        vlog = moments.construct_request(rows, region, "vlog", aid="They boil milk for the new house.")
        enum = lambda request: request["schema"]["properties"]["roles"]["properties"]["r00002"]["enum"]
        self.assertNotIn("visual-payoff", enum(plain))
        self.assertIn("visual-payoff", enum(vlog))
        self.assertNotIn("insight", enum(vlog))
        self.assertTrue(vlog["text"].startswith(moments.AID_HEADER))
        self.assertEqual(vlog["schema"]["properties"]["opening"]["enum"], plain["schema"]["properties"]["opening"]["enum"])
        self.assertEqual(plain["version"], moments.CONSTRUCT_PROMPT)
        self.assertNotIn("UNVERIFIED", plain["text"])
        with self.assertRaises(ValueError):
            moments.construct_request(rows, region, "news")


class UnpunctuatedTranscriptTests(unittest.TestCase):
    """EDT-017: Sherpa writes no punctuation; each row is then a unit, instead of the whole transcript being one sentence."""
    TEXTS = ["ഇന്ന് നമ്മൾ പാലുകാച്ചൽ ചെയ്യുന്നു", "ആദ്യം കുക്കർ ഓൺ ആക്കണം", "പാല് ഒഴിച്ചിട്ടുണ്ട്", "ഇപ്പോൾ ചൂടായി കൊണ്ടിരിക്കുന്നു",
             "പഞ്ചസാരയും പഴവും ഇടണം", "നോക്ക് പാല് പൊങ്ങി വരുന്നു", "എല്ലാവരും ചിരിക്കുന്നു", "അടുത്തത് ബാൽക്കണി കാണിക്കാം"]

    def test_rows_are_units_and_a_clip_stays_inside_its_passage(self):
        rows = moments.highlights.rows(transcript(self.TEXTS, step=8.0))
        self.assertFalse(moments.narrative.punctuated(rows))
        self.assertEqual(moments.narrative.whole_sentences(rows, 2, 4), (2, 4))
        self.assertEqual(len(moments.narrative.units(rows, 0, 7)), 8)
        region = dict(id="m01", first=0, last=7, startRow="r00000", endRow="r00007", seconds=63.5)
        roles = {"r00000": "hook", "r00001": "action", "r00002": "action", "r00003": "state-change", "r00004": "action",
                 "r00005": "visual-payoff", "r00006": "reaction", "r00007": "outside"}
        clip = moments.construct(rows, region, dict(verdict="story", title="t", opening="r00000", payoff="r00005", roles=roles), 15, 45, "vlog")
        self.assertNotEqual(clip["kind"], "refused", clip.get("reason"))
        self.assertLessEqual(clip["durationSeconds"], 45)
        self.assertNotIn("ends without closing punctuation", moments.rule_checks(rows, clip, "vlog")["flags"])

    def test_punctuated_transcripts_keep_sentence_units(self):
        rows = moments.highlights.rows(transcript(["We went to the", "market today.", "It was busy."]))
        self.assertTrue(moments.narrative.punctuated(rows))
        self.assertEqual(moments.narrative.whole_sentences(rows, 1, 1), (0, 1))


class CalibrationTests(unittest.TestCase):
    """EDT-018: hard validation failures are rejected; editorial uncertainty goes to review."""

    def test_hard_checks_catch_invalid_clips_only(self):
        rows = moments.highlights.rows(transcript(STORY))
        good = dict(rows=[2, 3, 4], cuts=None, startSeconds=12.0, endSeconds=29.5)
        self.assertEqual(moments.hard_checks(rows, good, duration=72, minimum=15, maximum=60), [])
        self.assertIn("refers to a row outside the transcript", moments.hard_checks(rows, dict(good, rows=[2, 99]), duration=72))
        self.assertTrue(moments.hard_checks(rows, dict(good, startSeconds=30.0, endSeconds=20.0), duration=72)[0].startswith("impossible"))
        self.assertTrue(moments.hard_checks(rows, dict(good, endSeconds=90.0), duration=72)[0].startswith("impossible"))
        self.assertTrue(moments.hard_checks(rows, good, duration=72, minimum=20, maximum=60)[0].startswith("invalid duration"))
        story = dict(rows=[1, 4], cuts=[dict(startSeconds=20.0, endSeconds=30.0), dict(startSeconds=25.0, endSeconds=35.0)])
        self.assertTrue(moments.hard_checks(rows, story, duration=72)[0].startswith("invalid timeline"))
        self.assertTrue(moments.hard_checks(rows, good, duration=72, unread=[(20.0, 22.0)])[0].startswith("covers a source interval"))
        self.assertIn("no source evidence: the clip holds no transcript rows", moments.hard_checks(rows, dict(good, rows=[]), duration=72))

    def test_a_clip_over_an_unread_interval_is_rejected_not_reviewed(self):
        document = transcript(STORY)
        document["coverage"] = dict(unread=[[20.0, 24.0]])
        result = moments.run(document, SEEDS, answer_story, count=5, minimum=15, maximum=60)
        self.assertEqual(result["recommendations"], [])
        self.assertEqual(result["review"], [])
        self.assertEqual(len(result["rejected"]), 1)
        self.assertIn("covers a source interval that was not read", result["rejected"][0]["reasons"][0])

    def test_no_model_never_invents_a_verdict(self):
        seeds = [dict(startRow="r00002", endRow="r00007", origin="gemini")]
        nominated = moments.run(transcript(STORY), seeds, None, minimum=15, maximum=60)
        rule_only = moments.run(transcript(STORY), [dict(seeds[0], origin="deterministic")], None, minimum=15, maximum=60)
        for result in (nominated, rule_only):
            for item in result["recommendations"]+result["review"]:
                self.assertNotIn("score", item)
        self.assertEqual(rule_only["recommendations"], [])
        self.assertTrue(rule_only["review"])
        self.assertIn("not checked by a language model", rule_only["review"][0]["concerns"])
        for item in nominated["recommendations"]:
            self.assertEqual(item["properties"]["why"], "keeps a whole moment nominated by a language model; not re-checked")

    def test_a_noisy_transcript_is_a_concern_not_a_rejection(self):
        rows_text = UnpunctuatedTranscriptTests.TEXTS
        roles = {"r00000": "hook", "r00001": "action", "r00002": "action", "r00003": "state-change",
                 "r00004": "action", "r00005": "visual-payoff", "r00006": "reaction", "r00007": "outside"}

        def unsure(request, beat):
            if "roles" in request["schema"]["properties"]:
                return dict(verdict="story", reason="milk", title="Milk", opening="r00000", payoff="r00005", roles=roles), {}
            ids = request["schema"]["properties"]["hookRow"]["enum"]
            return dict(standaloneOpening="yes", missingReference="none", missingReferenceText="", hook="adequate", continuity="jumps",
                        payoff="partial", topicDrift="none", unnecessaryContent="some", keep="no", why="noisy", hookRow=ids[0],
                        payoffRow=ids[-1]), {}
        result = moments.run(transcript(rows_text, step=8.0), [dict(startRow="r00001", endRow="r00006")], unsure,
                             minimum=15, maximum=45, policy="vlog")
        self.assertTrue(result["noisyTranscript"])
        self.assertEqual(result["rejected"], [])
        self.assertEqual(len(result["review"]), 1)
        self.assertIn("noisy transcript: judged from automatic recognition without punctuation", result["review"][0]["concerns"])
