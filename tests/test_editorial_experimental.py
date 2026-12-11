"""Sprints 27 and 28: the experimental story-completion and ranking rules (`fuse(..., experimental=True)`), and proof that
the default path does not use them. Synthetic transcripts only; no model, no media, no network."""
import json
import sys
import unittest
from pathlib import Path

from engine import candidate_fusion as cf
from engine import editorial_english as en
from engine import editorial_experimental as ex
from engine import editorial_refine as er
from engine import local_discovery as ld
from tests.test_editorial_english import doc, podcast, say

ROOT = Path(__file__).resolve().parents[1]


def cues(lines, gap=1.5, per_word=0.3):
    """A subtitle-file-like transcript: rows with times and text, no word times."""
    segments, t = [], 0.0
    for line in lines:
        end = round(t+per_word*len(line.split()), 3)
        segments.append(dict(start=t, end=end, text=line))
        t = round(end+gap, 3)
    return doc(segments)


def spaced(lines, gap=1.2):
    """Word-timed rows, one sentence each, with a settled pause after every sentence."""
    segments, t = [], 0.0
    for line in lines:
        segments.append(say(t, line))
        t = round(segments[-1]["end"]+gap, 3)
    return doc(segments)


def stripped(result):
    return {k: v for k, v in result.items() if k not in ("elapsedSeconds", "timings", "audio")}


class DefaultPathTests(unittest.TestCase):
    """Production selectors unchanged: the default fusion never loads the experimental module."""

    def test_the_default_fusion_does_not_import_the_experimental_module(self):
        # A fresh interpreter in which importing the experimental module is an error: the three production selectors
        # (density-v1, editorial-v1, smart offline with Studio's options) still run, and give what this process gives.
        script = (
            "import json, sys\n"
            "sys.modules['engine.editorial_experimental'] = None\n"
            "from engine import candidate_fusion as cf, local_discovery as ld\n"
            "from tests.test_editorial_english import podcast\n"
            "t = podcast()\n"
            "b, e = cf.run_baseline(t), ld.discover(t)\n"
            "f = cf.fuse(t, b, e, allow_multicut=False, structure=True)\n"
            "s = cf.smart_result(t, f)\n"
            "strip = lambda d: {k: v for k, v in d.items() if k not in ('elapsedSeconds', 'timings', 'audio', 'run')}\n"
            "print(json.dumps([strip(b), strip(e), strip(f), strip(s)], ensure_ascii=False))\n"
            "try:\n"
            "    cf.fuse(t, b, e, allow_multicut=False, experimental=True)\n"
            "except ImportError:\n"
            "    print('BLOCKED')\n")
        import subprocess
        done = subprocess.run([sys.executable, "-c", script], cwd=ROOT, capture_output=True, text=True, timeout=120)
        self.assertEqual(done.returncode, 0, done.stderr[-800:])
        isolated, blocked = done.stdout.strip().split("\n")[-2:]
        self.assertEqual(blocked, "BLOCKED")                         # the flag is the only way in
        transcript = podcast()
        baseline, editorial = cf.run_baseline(transcript), ld.discover(transcript)
        with_module = cf.fuse(transcript, baseline, editorial, allow_multicut=False, structure=True)
        strip = lambda d: {k: v for k, v in d.items() if k not in ("elapsedSeconds", "timings", "audio", "run")}
        here = json.dumps([strip(baseline), strip(editorial), strip(with_module), strip(cf.smart_result(transcript, with_module))],
                          ensure_ascii=False)
        self.assertEqual(here, isolated)
        self.assertNotIn("experimental", with_module)
        self.assertTrue(all("experimental" not in r for r in with_module["recommendations"]+with_module["held"]))
        self.assertEqual(with_module["editorialRules"], "en")

    def test_the_default_malayalam_fusion_is_the_same_with_explicit_default_flags(self):
        from tests.test_editorial_refine import fusion_inputs
        transcript, baseline, editorial = fusion_inputs()
        plain = cf.fuse(transcript, baseline, editorial, count=5, minimum=5, maximum=25)
        explicit = cf.fuse(transcript, baseline, editorial, count=5, minimum=5, maximum=25, experimental=False,
                           subtitle_policy="strict", durations=True)
        self.assertEqual(json.dumps(stripped(plain), ensure_ascii=False), json.dumps(stripped(explicit), ensure_ascii=False))

    def test_the_default_fusion_is_byte_identical_to_the_frozen_sprint_22_run(self):
        saved = ROOT/"storage/validation/sprint22/fusion-60.json"
        inputs = [ROOT/"storage/validation/sprint21/transcript.json", ROOT/"storage/validation/sprint21/baseline-highlights.json",
                  ROOT/"storage/validation/sprint21/v1-audio.json", ROOT/"storage/validation/sprint22/loudness.npy",
                  ROOT/"storage/validation/sprint22/reaction-events.json"]
        if not saved.is_file() or not all(p.is_file() for p in inputs):
            self.skipTest("the frozen run's local evidence (outside Git) is not on this machine")
        transcript, baseline, editorial = (json.loads(p.read_text(encoding="utf-8")) for p in inputs[:3])
        result = cf.fuse(transcript, baseline, editorial, audio=cf.cached_audio(inputs[3], inputs[4]), minimum=15)   # as the CLI passed it
        frozen = json.loads(saved.read_text(encoding="utf-8"))
        self.assertEqual(json.dumps(stripped(result), ensure_ascii=False, indent=2), json.dumps(stripped(frozen), ensure_ascii=False, indent=2))

    def test_malayalam_keeps_its_phrases_and_rules_under_the_flag(self):
        from tests.test_editorial_refine import fusion_inputs
        transcript, baseline, editorial = fusion_inputs()
        self.assertEqual(ex.phrases_for(transcript), cf.phrases_for(transcript))
        self.assertFalse(hasattr(ex.phrases_for(transcript), "rules"))
        plain = cf.fuse(transcript, baseline, editorial, count=5, minimum=5, maximum=25)
        flagged = cf.fuse(transcript, baseline, editorial, count=5, minimum=5, maximum=25, experimental=True)
        verdicts = lambda r: sorted((x["startSeconds"], x["endSeconds"], x["dimensions"]["ending"]["verdict"],
                                     x["dimensions"]["context"]["verdict"]) for x in r["recommendations"]+r["held"])
        self.assertEqual(verdicts(plain), verdicts(flagged))
        self.assertEqual(plain["admissible"], flagged["admissible"])
        self.assertEqual(flagged["experimental"]["rules"], "default (unchanged)")


class SetupEndingTests(unittest.TestCase):
    def test_announcements_are_not_finished_thoughts(self):
        for line in ("But here's the thing.", "Let me explain.", "So the reason is this.", "Let me give you an example.",
                     "Let's talk about the money."):
            self.assertEqual(ex.setup_ending(line, "It started in March.")[0], "ends-on-announcement", line)

    def test_a_list_announced_on_the_last_sentence_is_a_set_up(self):
        self.assertEqual(ex.setup_ending("So there are two different aspects.", "Then we moved on.")[0], "ends-on-list-announcement")
        self.assertEqual(ex.setup_ending("In addition, there's two other special cases.", "")[0], "ends-on-list-announcement")
        self.assertEqual(ex.setup_ending("There are three reasons for that.", "First, the cost was too high.")[0],
                         "list-announced-not-delivered")

    def test_a_question_left_open_is_a_set_up_and_a_tag_is_not(self):
        self.assertEqual(ex.setup_ending("So what did the engineers do about it?", "They tested it.")[0], "ends-on-question")
        self.assertIsNone(ex.setup_ending("You know?", "And then we left."))
        self.assertIsNone(ex.setup_ending("Right?", ""))

    def test_a_sentence_that_opens_the_next_point_is_a_set_up(self):
        self.assertEqual(ex.setup_ending("Well, in 2003, Rick was the division chief.", "And I was his assistant.")[0], "opens-next-point")
        self.assertIsNone(ex.setup_ending("Well, in 2003, Rick was the division chief.", "Space travel is expensive."))

    def test_an_ordinary_finished_sentence_is_left_alone(self):
        for line in ("It was the best day of my career.", "Once they fixed that, not a single tile came loose.",
                     "We had no data.", "That is what I do for fun now."):
            self.assertIsNone(ex.setup_ending(line, "The next week was quiet."), line)

    def test_the_default_rules_accept_a_set_up_ending_and_the_experimental_rules_do_not(self):
        transcript = spaced(["We reviewed the whole budget that year.", "It was a difficult meeting.", "But here's the thing.",
                             "Nobody had read the report."])
        default, flagged = en.phrases(transcript), ex.phrases(transcript)
        self.assertEqual(er.ending(default, 0, 2, None)["verdict"], "complete")
        close = er.ending(flagged, 0, 2, None)
        self.assertEqual(close["verdict"], "incomplete")
        self.assertIn("ends-on-announcement", close["against"])
        self.assertEqual(er.ending(flagged, 0, 1, None)["verdict"], "complete")       # the sentence before still ends cleanly
        self.assertIn("ends on a sentence that announces what comes next", ex.extra_flags(dict(ending=close, context=dict(cues={}))))


class ShowPassageTests(unittest.TestCase):
    def verdicts(self, lines, first=0, last=None):
        transcript = spaced(lines)
        default, flagged = en.phrases(transcript), ex.phrases(transcript)
        last = len(default)-1 if last is None else last
        return er.context(default, first, last), er.context(flagged, first, last)

    def test_a_single_closing_thanks_is_refused(self):
        base, flagged = self.verdicts(["Michael, thank you so much for joining me today.", "I hope this is the last show on the topic.",
                                       "I look forward to chatting with you again.", "Thank you very much."])
        self.assertEqual(base["verdict"], "pass")                 # EDT-038: the default needs two listed phrases
        self.assertEqual(flagged["verdict"], "fail")
        self.assertIn("show-housekeeping", flagged["against"])

    def test_greetings_introductions_promotions_and_credits_are_refused_alone(self):
        for line in ("Hello everyone and welcome back to the show.", "I'm your host, Leah, and this is the weekly update.",
                     "Joining me today is a flight director with thirty years of experience.",
                     "In this episode we look at how the shuttle was built.",
                     "Don't forget to subscribe and leave us a review.", "This episode was produced by Dana and edited by Will."):
            base, flagged = self.verdicts([line, "It runs for about an hour."])
            self.assertEqual(flagged["verdict"], "fail", line)
            self.assertIn("show-housekeeping", flagged["cues"], line)

    def test_a_short_passage_inside_a_long_story_is_a_concern_not_a_refusal(self):
        story = ["Why did the tiles keep falling off?", "Nobody knew at first, and the engineers tested hundreds of them over a year.",
                 "It turned out the glue cured differently in the cold of the hangar at night.",
                 "Once they fixed that, not a single tile came loose on any later flight.",
                 "The whole team celebrated for a week after the first clean landing."]
        _, flagged = self.verdicts(story+["Thank you for listening to this part."])
        self.assertEqual(flagged["verdict"], "concern")
        self.assertIn("show-passage", flagged["against"])
        self.assertNotIn("show-housekeeping", flagged["cues"])

    def test_a_story_without_show_talk_is_untouched(self):
        base, flagged = self.verdicts(["Why did the tiles keep falling off?", "Nobody knew at first.", "It was the glue."])
        self.assertEqual((base["verdict"], base["against"]), (flagged["verdict"], flagged["against"]))

    def test_an_opening_that_answers_something_outside_the_clip_is_a_concern(self):
        transcript = doc([say(0.0, "So what happened to the tiles? Yeah, they fell off in the cold. That was the whole problem.")])
        flagged = ex.phrases(transcript)
        found = er.context(flagged, 1, 2)
        self.assertIn("starts-on-answer", found["against"])
        self.assertNotEqual(found["verdict"], "pass")


class SubtitleOnlyTests(unittest.TestCase):
    LINES = ["The shuttle flew for thirty years.", "The shuttle carried hundreds of astronauts into orbit.",
             "Nobody expected the shuttle to fly for thirty years.", "Space travel changed after that."]

    def test_a_subtitle_only_ending_is_uncertain_with_its_reason(self):
        transcript = cues(self.LINES, gap=1.5)
        default, flagged = en.phrases(transcript), ex.phrases(transcript)
        self.assertTrue(ex.subtitle_only(flagged, None))
        self.assertEqual(er.ending(default, 0, 2, None)["verdict"], "complete")       # EDT-036: the default trusts the cue gap
        close = er.ending(flagged, 0, 2, None)
        self.assertIn("subtitle-boundary-unverified", close["cues"])
        self.assertNotIn("settled-pause", close["boundary"])
        self.assertIn("cue-gap", close["boundary"])
        self.assertTrue(close["provisional"])
        dims = dict(ending=close, context=dict(cues={}))
        self.assertTrue(ex.relabel(dims))
        self.assertEqual(close["verdict"], "uncertain")
        self.assertIn("subtitle timing only", close["reason"])

    def test_a_short_cue_gap_or_a_continuing_next_cue_is_not_even_provisional(self):
        tight = ex.phrases(cues(self.LINES, gap=0.6))
        close = er.ending(tight, 0, 2, None)
        self.assertEqual(close["verdict"], "uncertain")
        self.assertNotIn("provisional", close)
        self.assertIn("subtitle timing only", close["reason"])
        carried = ex.phrases(cues(self.LINES[:3]+["And the shuttle changed space travel."], gap=1.5))
        close = er.ending(carried, 0, 2, None)
        self.assertEqual(close["verdict"], "uncertain")
        self.assertNotIn("provisional", close)

    def test_the_same_words_with_word_times_are_judged_on_measured_pauses(self):
        flagged = ex.phrases(spaced(self.LINES, gap=1.5))
        self.assertFalse(ex.subtitle_only(flagged, None))
        close = er.ending(flagged, 0, 2, None)
        self.assertEqual(close["verdict"], "complete")
        self.assertNotIn("subtitle-boundary-unverified", close["cues"])
        self.assertNotIn("provisional", close)

    def test_the_policy_decides_whether_a_provisional_clip_is_offered_and_it_is_labelled(self):
        transcript = podcast()
        for segment in transcript["segments"]:
            segment.pop("words")
        baseline, editorial = cf.run_baseline(transcript), ld.discover(transcript)
        offered = cf.fuse(transcript, baseline, editorial, allow_multicut=False, experimental=True)
        self.assertTrue(offered["experimental"]["subtitleOnly"])
        self.assertTrue(offered["recommendations"])
        for r in offered["recommendations"]:
            self.assertEqual(r["dimensions"]["ending"]["verdict"], "uncertain")
            self.assertTrue(r["experimental"]["provisional"])
            self.assertIn("boundary from subtitle timing only (no word times or audio)", r["narrativeFlags"])
            self.assertIn("ending not established from the transcript", r["narrativeFlags"])
        strict = cf.fuse(transcript, baseline, editorial, allow_multicut=False, experimental=True, subtitle_policy="strict")
        self.assertEqual(strict["recommendations"], [])
        self.assertEqual(strict["shortfall"]["returned"], 0)


class TopicChangeTests(unittest.TestCase):
    LINES = ["Why did the tiles keep falling off the orbiter?", "Nobody knew at first and the engineers tested hundreds of tiles.",
             "It turned out the glue cured differently in the cold.", "Once they fixed the glue, not a single tile came loose.",
             "The engineers never saw a tile fall off the orbiter again.", "Anyway, moving on, the food in the canteen was terrible.",
             "The coffee was even worse than the food."]

    def test_a_late_change_of_topic_makes_the_ending_incomplete(self):
        flagged = ex.phrases(spaced(self.LINES))
        close = er.ending(flagged, 0, 6, None)
        self.assertEqual(close["verdict"], "incomplete")
        self.assertEqual(close["cues"]["topic-change-before-end"], 5)
        self.assertEqual(er.ending(flagged, 0, 4, None)["verdict"], "complete")
        self.assertEqual(er.ending(en.phrases(spaced(self.LINES)), 0, 6, None)["verdict"], "complete")      # the default does not see it

    def test_the_clip_is_tried_again_ending_before_the_change(self):
        flagged = ex.phrases(spaced(self.LINES))
        best, _ = ex.refine(flagged, 0, 6, None, maximum=60.0, minimum=5.0, allow_multicut=False)
        self.assertTrue(best["admissible"])
        self.assertLess(best["pieces"][-1][1], 5)
        self.assertNotIn("canteen", " ".join(p["text"] for p in flagged[best["pieces"][0][0]:best["pieces"][-1][1]+1]))


def candidate(begin, finish, value, words, picked=False):
    weight = lambda w: 1.0
    return dict(begin=begin, finish=finish, rankValue=value, vector=ld.vector(words.split(), weight),
                pickedBy=["density-v1"] if picked else [])


class RankingTests(unittest.TestCase):
    def test_every_part_of_the_rank_is_reported_and_nothing_claims_to_predict_views(self):
        transcript = podcast()
        result = cf.fuse(transcript, cf.run_baseline(transcript), ld.discover(transcript), allow_multicut=False, experimental=True,
                         durations=True)
        self.assertEqual(result["editorialRules"], ex.NAME)
        self.assertIn("not calibrated", result["experimental"]["note"])
        self.assertTrue(result["recommendations"])
        for r in result["recommendations"]:
            rank = r["experimental"]["rank"]
            self.assertEqual(set(rank["parts"]), set(ex.WEIGHTS))
            self.assertTrue(all(0.0 <= v <= 1.0 for v in rank["parts"].values()), rank["parts"])
            expected = 100*sum(ex.WEIGHTS[k]*rank["parts"][k] for k in ex.WEIGHTS)-sum(rank["penalties"].values())+sum(rank["bonus"].values())
            self.assertAlmostEqual(rank["value"], expected, places=1)
            self.assertAlmostEqual(r["rankValue"], rank["value"], places=1)
            self.assertIn("not calibrated", rank["note"])
            self.assertEqual(rank["bonus"]["replayPeak"], 0.0)             # Most Replayed stays a nomination (EVD-035)
            self.assertEqual(r["dimensions"]["ending"]["verdict"], "complete")
            self.assertIn("selection", r["experimental"])
        self.assertAlmostEqual(sum(ex.WEIGHTS.values()), 1.0)

    def test_the_opening_reads_curiosity_contrast_names_and_show_introductions(self):
        items = ex.phrases(spaced(["Have you ever wondered why rockets are white?", "It is a long story.",
                                   "Hello everyone and welcome back to the channel.", "It is a long story.",
                                   "The panel met on a grey morning in the hall.", "It is a long story."]))
        curious, cues_ = ex.opening(items, 0, None)
        intro, intro_cues = ex.opening(items, 2, None)
        plain, _ = ex.opening(items, 4, None)
        self.assertGreater(curious, plain)
        self.assertLess(intro, plain)
        self.assertIn("generic-introduction", intro_cues)
        self.assertLessEqual(-1.0, intro)
        self.assertLessEqual(curious, 1.0)

    def test_the_choice_spreads_over_the_source_when_other_thirds_have_passing_stories(self):
        pool = [candidate(10, 40, 60, "alpha one"), candidate(60, 90, 50, "beta two"), candidate(110, 140, 40, "gamma three"),
                candidate(160, 190, 30, "delta four"), candidate(400, 430, 28, "epsilon five"), candidate(700, 730, 24, "zeta six")]
        chosen = ex.select([dict(c) for c in pool], 5, 900.0)
        # Two from the first third (its share of five), then the later thirds ahead of higher-ranked first-third stories,
        # then the first third again once nothing else passes.
        self.assertEqual([c["begin"] for c in chosen], [10, 60, 400, 700, 110])
        self.assertIn("ahead of a story ranked", chosen[2]["selection"])
        self.assertIn("ahead of a story ranked", chosen[3]["selection"])
        baseline_order = sorted(pool, key=lambda c: -c["rankValue"])[:5]
        self.assertEqual([ex.third_of(c, 900.0) for c in baseline_order].count(0), 4)      # by rank alone: four of five early

    def test_a_clear_lead_keeps_a_story_from_a_full_third_and_coverage_is_never_forced(self):
        pool = [candidate(10, 40, 90, "alpha one"), candidate(60, 90, 80, "beta two"), candidate(110, 140, 70, "gamma three"),
                candidate(400, 430, 20, "epsilon five")]
        chosen = ex.select([dict(c) for c in pool], 3, 900.0, margin=15.0)
        self.assertEqual([c["begin"] for c in chosen], [10, 60, 110])            # a weak late clip never displaces a strong one
        self.assertIn("kept: it leads by", chosen[1]["selection"])
        self.assertEqual([c["begin"] for c in ex.select([dict(c) for c in pool], 3, 900.0, margin=100.0)], [10, 400, 60])
        only_first = [candidate(10, 40, 60, "alpha one"), candidate(60, 90, 58, "beta two"), candidate(110, 140, 56, "gamma three")]
        self.assertEqual(len(ex.select([dict(c) for c in only_first], 3, 900.0)), 3)             # nothing elsewhere: all three kept

    def test_no_two_clips_share_source_time_or_repeat_a_story(self):
        pool = [candidate(10, 40, 60, "alpha one"), candidate(39, 70, 59, "beta two"), candidate(300, 330, 50, "alpha one"),
                candidate(600, 630, 40, "gamma three")]
        chosen = ex.select([dict(c) for c in pool], 4, 900.0)
        self.assertEqual([c["begin"] for c in chosen], [10, 600])

    def test_a_selectors_pick_still_comes_before_a_story_neither_selector_chose(self):
        pool = [candidate(10, 40, 30, "alpha one", picked=True), candidate(400, 430, 80, "beta two"),
                candidate(60, 90, 25, "gamma three", picked=True), candidate(110, 140, 20, "delta four", picked=True)]
        chosen = ex.select([dict(c) for c in pool], 4, 900.0)
        self.assertEqual([c["begin"] for c in chosen], [10, 60, 110, 400])       # coverage never passes over a selector's pick
        ranked = ex.select([dict(c) for c in pool], 4, 900.0, picks_first=False)
        self.assertEqual(ranked[0]["begin"], 400)


class DurationTests(unittest.TestCase):
    def test_alternatives_keep_the_start_and_chronology_inside_15_to_90_seconds(self):
        lines = [f"Part {n} of the story ended with a clear result for the whole crew that day." for n in range(1, 30)]
        items = ex.phrases(spaced(lines, gap=1.3))
        best, _ = ex.refine(items, 0, 3, None, maximum=60.0, minimum=5.0, allow_multicut=False)
        found = ex.duration_alternatives(items, dict(best), None)
        self.assertGreaterEqual(len(found), 3)
        self.assertEqual([f["band"] for f in found], sorted((f["band"] for f in found), key=lambda b: float(b.split("-")[0])))
        for f in found:
            self.assertEqual(f["startSeconds"], best["cuts"][0][0])
            self.assertTrue(15.0 <= f["durationSeconds"] <= 90.0, f)
            low, high = (float(v) for v in f["band"].replace(" s", "").split("-"))
            self.assertTrue(low <= f["durationSeconds"] <= high, f)
            self.assertEqual(f["ending"], "complete")
        self.assertEqual(ex.duration_alternatives(items, dict(best, pieces=[[0, 1], [3, 4]]), None), [])      # one cut only

    def test_the_production_limit_stays_60_seconds(self):
        import inspect
        self.assertEqual(inspect.signature(cf.fuse).parameters["maximum"].default, 60.0)
        self.assertIs(inspect.signature(cf.fuse).parameters["experimental"].default, False)
        self.assertIs(inspect.signature(cf.fuse).parameters["durations"].default, False)


if __name__ == "__main__":
    unittest.main()
