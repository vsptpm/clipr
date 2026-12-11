"""Sprint 22: boundary refinement, separate dimensions and candidate fusion (EDT-028, EDT-029, EDT-030).

Synthetic transcripts only; no model, no media, no provider."""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy

from engine import candidate_fusion as cf
from engine import editorial_refine as er
from engine import local_discovery as ld
from tests.test_local_discovery import FILLER, plain_source, segment, spoken, transcript


def story(at=0.0):
    """Clip 9's shape: a question, a meal plan, a finished clause that a bridging phrase carries on, the real payoff, a
    short answer, then a new topic after a long break."""
    return [
        segment(at+0.0, spoken("എന്താണ് ഇന്നത്തെ ഡയറ്റ് എന്ന് അറിയാമോ")),
        segment(at+3.0, spoken("അഞ്ച് മീൽ ഫൈവ് മീൽസ് ആണ് നോർമലി പക്ഷെ ലോഡിങ് സമയത്ത് ആറ് മീൽ")),
        segment(at+8.0, spoken("പത്ത് ദിവസം സീറോ കാർബ് കഴിഞ്ഞ് ചോറ് കഴിക്കുമ്പോൾ റഷ് കിട്ടും")),
        segment(at+12.0, spoken("ഞാൻ വന്നിട്ട്")),
        segment(at+13.0, spoken("ഷുഗർ മൂന്ന് മാസം തൊട്ടിട്ടില്ല ആദ്യമായി ഹണി കഴിച്ചപ്പോൾ ഞാൻ കരഞ്ഞു")),
        segment(at+17.0, spoken("അതെ ഞാൻ")),
        segment(at+22.0, spoken("ഇനി നമുക്ക് ആംസ് സെക്കന്റ് സെറ്റ് തുടങ്ങാം ഷോൾഡർ പ്രസ്സ് ഡംബൽ")),
    ]


def items_of(segments, duration=60.0):
    return ld.phrases(transcript(segments, duration))


def envelope(duration, loud):
    """Loudness every 50 ms: quiet (-60 dB) except the given (start, end) intervals at speech level (-15 dB)."""
    values = numpy.full(int(duration/ld.FRAME), -60.0, dtype=numpy.float32)
    for start, end in loud:
        values[int(start/ld.FRAME):int(end/ld.FRAME)] = -15.0
    return values


class SpellingTests(unittest.TestCase):
    def test_one_word_in_three_spellings_is_one_key(self):
        self.assertEqual(er.key("നമ്മള്"), er.key("നമ്മൾ"))
        self.assertEqual(er.key("നമ്മൾ"), er.key("നമ്മള"))
        for word in ("നമ്മള്", "നമ്മൾ", "നമ്മള"):
            self.assertTrue(er.continuing(word), word)

    def test_finite_forms_and_forms_that_continue(self):
        for word in ("കരഞ്ഞു", "കിട്ടും", "ആളനയാണ്", "കഴിക്കുന്നെ", "ചെയ്യാം"):
            self.assertTrue(er.finite(word), word)
        for word in ("ചെയ്തിട്ട്", "നടന്നോണ്ടിരിക്കുമ്പോഴത്തേക്കും", "കാണുന്നുണ്ടെങ്കിൽ", "എന്നുള്ള", "ഒരു"):
            self.assertFalse(er.finite(word), word)
            self.assertTrue(er.continuing(word), word)

    def test_a_word_ending_like_an_infinitive_is_not_taken_for_one(self):
        # "ഞാൻ" ends like the infinitive -ാൻ; it must not make a start look dependent.
        self.assertNotIn(er.key("ഞാൻ"), er.DEPENDENT_STARTS)


class EndingTests(unittest.TestCase):
    def test_silence_alone_is_not_a_finished_thought(self):
        items = items_of([segment(0.0, spoken("ഇന്ന് ഉച്ചയ്ക്ക് കഴിച്ചത് മട്ടൺ ബിരിയാണി")),
                          segment(8.0, spoken(FILLER))])
        close = er.ending(items, 0, 0, None)
        self.assertGreater(items[0]["pauseAfter"], 5.0)
        self.assertEqual(close["verdict"], "uncertain")          # a long pause, but no closing form

    def test_a_continuing_word_before_a_long_pause_is_incomplete(self):
        items = items_of([segment(0.0, spoken("ജിമ്മിൽ പോയി കുറെ നേരം ചെയ്തിട്ട്")), segment(8.0, spoken(FILLER))])
        self.assertEqual(er.ending(items, 0, 0, None)["verdict"], "incomplete")

    def test_a_short_phrase_added_within_a_second_keeps_the_sentence_open(self):
        items = items_of([segment(0.0, spoken("ഇന്ന് ഞാൻ ജിമ്മിൽ പോയി ഒരുപാട് ഭാരം എടുത്തു")),
                          segment(2.8, spoken("ശരിക്കും ഭയങ്കരം")), segment(10.0, spoken(FILLER))])
        close = er.ending(items, 0, 0, None)
        self.assertIn("finite-form", close["cues"])
        self.assertEqual(close["verdict"], "incomplete")
        self.assertIn("next-phrase-adds-on", close["against"])

    def test_a_bridging_phrase_carries_the_story_on(self):
        items = items_of(story())
        close = er.ending(items, 0, 2, None)                    # "... റഷ് കിട്ടും" then "ഞാൻ വന്നിട്ട്"
        self.assertEqual(close["verdict"], "incomplete")
        self.assertIn("next-phrase-bridges-on", close["against"])

    def test_a_finished_clause_keeps_its_answer_and_needs_a_boundary(self):
        items = items_of(story())
        close = er.ending(items, 0, 4, None)                    # "... ഞാൻ കരഞ്ഞു", then "അതെ ഞാൻ", then a long break
        self.assertEqual(close["verdict"], "complete")
        self.assertEqual(close["through"], 5)                   # the answer is kept as the reaction tail
        self.assertIn("long-break-after", close["boundary"])

    def test_sound_in_a_transcript_gap_is_kept_as_a_possible_reaction(self):
        segments = story()
        items = items_of(segments)
        tail_end = items[5]["speechEnd"]+ld.TOKEN_TAIL
        audio = ld.Audio(envelope(60.0, [(p["speechStart"], p["speechEnd"]+0.3) for p in items]+[(tail_end, tail_end+3.0)]))
        close = er.ending(items, 0, 4, audio)
        self.assertEqual(close["verdict"], "complete")
        self.assertIn("sound-in-gap", close["boundary"])
        (begin, finish), = er.span_times(items, [(0, 4)], audio)
        self.assertGreaterEqual(finish, tail_end+3.0-0.1)        # the sound is kept
        self.assertLessEqual(finish, tail_end+er.SOUND_ROOM+1e-6)
        self.assertLess(finish, items[6]["speechStart"])         # never into the next transcribed speech


class ContextTests(unittest.TestCase):
    def test_a_dependent_first_word_after_a_short_pause_fails(self):
        items = items_of([segment(0.0, spoken("ഒരുപാട് നാളുകൾക്ക് ശേഷം വീഡിയോ പോസ്റ്റിങ്")),
                          segment(2.3, spoken("ഓൺ യൂട്യൂബ് പക്ഷെ ഇന്ന് കോമ്പറ്റീഷൻ ഷൂട്ട് ചെയ്യാൻ പറ്റിയില്ല"))])
        result = er.context(items, 1, 1)
        self.assertEqual(result["verdict"], "fail")
        self.assertIn("starts-on-continuing-word", result["against"])

    def test_a_mid_sentence_start_is_weaker_after_an_edit(self):
        lead = spoken("ലോഡിങ് ഉം ഡിപ്ലീഷൻ ഉം ഒക്കെ ചെയ്തിട്ട്")
        body = spoken("അഞ്ച് മീൽ ഉണ്ട് ഫൈവ് മീൽസ് ആണ് നോർമലി")
        close = items_of([segment(0.0, lead), segment(2.3, body)])
        cut = items_of([segment(0.0, lead), segment(4.5, body)])
        self.assertEqual(er.context(close, 1, 1)["verdict"], "fail")
        self.assertIn("starts-mid-sentence", er.context(close, 1, 1)["against"])
        self.assertNotEqual(er.context(cut, 1, 1)["verdict"], "fail")
        self.assertIn("starts-after-edit-mid-sentence", er.context(cut, 1, 1)["against"])


class RefineTests(unittest.TestCase):
    def test_the_end_moves_to_the_finished_thought_when_it_fits(self):
        items = items_of(story())
        best, alternatives = er.refine(items, 0, 2, None, maximum=25, minimum=5)
        self.assertTrue(best["admissible"])
        self.assertEqual(best["kind"], "ending-extended")
        self.assertEqual(best["pieces"], [[0, 4]])
        original = next(a for a in alternatives if a["kind"] == "original")
        self.assertFalse(original["admissible"])

    def test_no_clean_version_within_the_limit_keeps_the_original_unadmitted(self):
        items = items_of(story())
        best, _ = er.refine(items, 0, 2, None, maximum=12, minimum=5)
        self.assertEqual(best["kind"], "original")
        self.assertFalse(best["admissible"])                      # never forced through the gates

    def test_a_strong_opening_does_not_make_up_for_an_unfinished_ending(self):
        items = items_of(story())
        dims = er.assess(items, [(0, 2)], None)
        self.assertGreater(dims["hook"]["value"], 0)
        self.assertFalse(er.admissible(dims))

    def test_multi_part_story_keeps_chronology_and_reports_the_join(self):
        items = items_of(story())
        dims = er.assess(items, [(0, 0), (4, 4)], None)
        self.assertIn("joins", dims)
        self.assertEqual(dims["joins"]["count"], 1)
        times = er.span_times(items, [(0, 0), (4, 4)], None)
        self.assertLess(times[0][1], times[1][0])


def fusion_inputs():
    segments = plain_source(duration=600.0, every=40.0)["segments"]
    segments = [s for s in segments if not 280 <= s["start"] < 330]+story(at=290.0)
    segments.sort(key=lambda s: s["start"])
    doc = transcript(segments, 600.0)
    items = ld.phrases(doc)
    index = {round(p["start"], 1): p for p in items}
    first = min(items, key=lambda p: abs(p["start"]-290.0))
    bridge = min(items, key=lambda p: abs(p["start"]-298.0))
    baseline = dict(recommendations=[dict(rank=1, startSeconds=first["start"], endSeconds=bridge["end"], score=60),
                                     dict(rank=2, startSeconds=40.0, endSeconds=55.0, score=60)], windows=[])
    editorial = dict(pool=[dict(rank=1, startPhrase=first["id"], endPhrase=bridge["id"], score=70)],
                     recommendations=[dict(startPhrase=first["id"], endPhrase=bridge["id"])])
    return doc, baseline, editorial


class FusionTests(unittest.TestCase):
    def test_both_selectors_proposals_merge_into_one_refined_story(self):
        doc, baseline, editorial = fusion_inputs()
        before = copy.deepcopy((baseline, editorial))
        result = cf.fuse(doc, baseline, editorial, count=5, minimum=5, maximum=25)
        self.assertEqual((baseline, editorial), before)          # inputs never changed
        story_clip = [r for r in result["recommendations"] if 285 <= r["startSeconds"] <= 300]
        self.assertEqual(len(story_clip), 1)
        self.assertEqual(story_clip[0]["sources"], ["density-v1", "editorial-v1"])
        self.assertEqual(story_clip[0]["refinement"], "ending-extended")
        self.assertEqual(story_clip[0]["dimensions"]["ending"]["verdict"], "complete")
        self.assertTrue(all(r["admissible"] for r in result["recommendations"]))

    def test_fewer_clips_when_fewer_pass_the_gates(self):
        doc, baseline, editorial = fusion_inputs()
        result = cf.fuse(doc, baseline, editorial, count=5, minimum=5, maximum=25)
        self.assertLess(len(result["recommendations"]), 5)
        self.assertIsNotNone(result["shortfall"])
        self.assertTrue(all(not h["admissible"] for h in result["held"]))

    def test_fusion_is_deterministic_and_says_what_its_numbers_are_not(self):
        doc, baseline, editorial = fusion_inputs()
        a = cf.fuse(doc, baseline, editorial, minimum=5, maximum=25)
        b = cf.fuse(doc, baseline, editorial, minimum=5, maximum=25)
        a.pop("elapsedSeconds"); b.pop("elapsedSeconds")
        self.assertEqual(json.dumps(a, sort_keys=True, ensure_ascii=False), json.dumps(b, sort_keys=True, ensure_ascii=False))
        self.assertIn("not calibrated confidence", a["note"])
        self.assertIn("EDT-023", a["note"])

    def test_the_production_rule_runs_here_without_a_stage_store(self):
        doc = plain_source(duration=900.0, every=30.0)
        with mock.patch("engine.stages.Store", side_effect=AssertionError("no stage store")):
            result = cf.run_baseline(doc)
        self.assertEqual(result["origin"]["model"], "deterministic:density-v1")

    def test_cli_reads_cached_audio_and_saved_selector_results(self):
        doc, baseline, editorial = fusion_inputs()
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            (folder/"t.json").write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
            (folder/"b.json").write_text(json.dumps(baseline), encoding="utf-8")
            (folder/"e.json").write_text(json.dumps(editorial), encoding="utf-8")
            numpy.save(folder/"l.npy", envelope(600.0, [(0.0, 300.0)]))
            (folder/"ev.json").write_text(json.dumps(dict(events=[])), encoding="utf-8")
            with mock.patch("sys.stdout"):
                code = cf.main(["--transcript", str(folder/"t.json"), "--baseline", str(folder/"b.json"), "--editorial",
                                str(folder/"e.json"), "--loudness", str(folder/"l.npy"), "--events", str(folder/"ev.json"),
                                "--min-duration", "5", "--max-duration", "25", "--output", str(folder/"out.json")])
            self.assertEqual(code, 0)
            out = json.loads((folder/"out.json").read_text(encoding="utf-8"))
            self.assertTrue(out["audio"]["cached"])
            self.assertEqual(out["origin"]["model"], "deterministic:fusion-v1")


if __name__ == "__main__":
    unittest.main()
