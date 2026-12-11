"""EDT-034: English editorial rules for smart offline. Synthetic Whisper-like transcripts only; no model, no media."""
import json
import unittest

from engine import candidate_fusion as cf
from engine import editorial_english as en
from engine import editorial_refine as er
from engine import local_discovery as ld


def say(start, text, step=0.32, end_pause=None):
    """A faster-whisper-like segment: words with times and the recogniser's punctuation."""
    tokens = text.split()
    words, t = [], start
    for token in tokens:
        words.append(dict(start=round(t, 3), end=round(t+step-0.04, 3), text=token))
        t += step
    return dict(start=start, end=words[-1]["end"], text=text, words=words)


def doc(segments, duration=None, language="en"):
    return {"version": "transcript-v1", "language": {"requested": language},
            "source": {"durationSeconds": duration or segments[-1]["end"]+5.0, "videoId": "test"}, "segments": segments,
            "origin": {"kind": "local-recognition"}}


class PhraseTests(unittest.TestCase):
    def test_english_transcripts_get_english_rules_and_malayalam_keeps_its_own(self):
        english = doc([say(0.0, "Hello there.")])
        self.assertIs(cf.rules_for(english), en.RULES)
        self.assertIsNone(cf.rules_for(doc([say(0.0, "Hello there.")], language="ml")))
        self.assertIsNone(cf.rules_for(doc([say(0.0, "Hello there.")], language="mixed")))
        self.assertIs(cf.phrases_for(english).rules, en.RULES)
        self.assertFalse(hasattr(ld.phrases(english), "rules"))

    def test_a_row_is_cut_after_a_sentence_end_even_without_a_pause(self):
        items = en.phrases(doc([say(0.0, "We launched in nineteen eighty one. Then everything changed for the crew.")]))
        self.assertEqual([p["text"] for p in items], ["We launched in nineteen eighty one.", "Then everything changed for the crew."])
        self.assertEqual(items[0]["timing"], "word")
        self.assertLess(items[0]["pauseAfter"], 0.1)


class EndingTests(unittest.TestCase):
    def test_a_finished_sentence_with_a_settled_pause_is_complete(self):
        items = en.phrases(doc([say(0.0, "The shuttle was designed to be reusable."), say(4.0, "Next we looked at the tiles.")]))
        close = er.ending(items, 0, 0, None)
        self.assertEqual(close["verdict"], "complete", close)
        self.assertIn("sentence-end", close["closing"])

    def test_a_pause_alone_is_not_a_finished_thought(self):
        items = en.phrases(doc([say(0.0, "The shuttle was designed to be"), say(4.0, "Something else entirely here.")]))
        self.assertEqual(er.ending(items, 0, 0, None)["verdict"], "incomplete")     # ends on "be"
        items = en.phrases(doc([say(0.0, "The shuttle was designed carefully"), say(4.0, "Something else entirely here.")]))
        self.assertEqual(er.ending(items, 0, 0, None)["verdict"], "uncertain")      # no sentence mark, no closing form

    def test_a_sentence_mark_without_a_pause_is_not_enough(self):
        items = en.phrases(doc([say(0.0, "It was reusable. And that changed everything for us.")]))
        close = er.ending(items, 0, 0, None)
        self.assertNotEqual(close["verdict"], "complete")

    def test_a_comma_or_a_dangling_word_is_incomplete(self):
        for text in ("We flew it twice,", "We flew it with the."):
            items = en.phrases(doc([say(0.0, text), say(4.0, "Something else entirely here.")]))
            self.assertEqual(er.ending(items, 0, 0, None)["verdict"], "incomplete", text)

    def test_words_that_carry_the_sentence_on_make_it_incomplete(self):
        items = en.phrases(doc([say(0.0, "We flew it twice."), say(1.3, "and then again."), say(6.0, "Different topic now here.")]))
        close = er.ending(items, 0, 0, None)
        self.assertEqual(close["verdict"], "incomplete")
        self.assertIn("next-phrase-adds-on", close["against"])

    def test_a_short_answer_after_the_sentence_is_kept_as_the_reaction_tail(self):
        items = en.phrases(doc([say(0.0, "Was it worth it?"), say(1.2, "Absolutely."), say(5.0, "Let us talk about the next mission now.")]))
        close = er.ending(items, 0, 0, None)
        self.assertEqual(close["through"], 1)
        self.assertEqual(close["verdict"], "complete", close)


class ContextTests(unittest.TestCase):
    def test_a_start_inside_a_sentence_fails(self):
        items = en.phrases(doc([say(0.0, "When we finally got the engines"), say(2.5, "working the team was thrilled.")]))
        self.assertEqual(er.context(items, 1, 1)["verdict"], "fail")

    def test_a_start_after_a_sentence_end_passes(self):
        items = en.phrases(doc([say(0.0, "That was the first mission."), say(3.0, "Building a reusable spacecraft took a decade.")]))
        self.assertEqual(er.context(items, 1, 1)["verdict"], "pass")

    def test_a_word_that_cannot_open_a_sentence_fails_and_a_connective_is_a_concern(self):
        items = en.phrases(doc([say(0.0, "That was the first mission."), say(3.0, "Of course the crew trained for years.")]))
        self.assertEqual(er.context(items, 1, 1)["verdict"], "fail")
        items = en.phrases(doc([say(0.0, "That was the first mission."), say(3.0, "So the crew trained for years after that.")]))
        self.assertEqual(er.context(items, 1, 1)["verdict"], "concern")


def podcast():
    """Fifteen minutes of ordinary talk with two self-contained stories, as faster-whisper would write it."""
    filler = ["We talked about the schedule for a while and the meetings that week.",
              "There were a lot of reviews and the paperwork kept growing every month.",
              "Most of it was routine work that nobody really remembers now."]
    story_a = ["Why did the tiles keep falling off?", "Nobody knew at first, and the engineers tested hundreds of them.",
               "It turned out the glue cured differently in the cold.", "Once they fixed that, not a single tile came loose."]
    story_b = ["What was it like to see the launch for the first time?", "I was standing three miles away and the ground shook.",
               "My whole chest was vibrating and I could not stop smiling.", "It was the best day of my career."]
    segments, t = [], 0.0
    while t < 880:
        lines = story_a if abs(t-300) < 1 else story_b if abs(t-600) < 1 else filler
        for line in lines:
            segments.append(say(t, line))
            t = segments[-1]["end"]+1.1
        t = round((t//30+1)*30, 3)
    return doc(segments, duration=900.0)


class SmartEnglishTests(unittest.TestCase):
    def test_fusion_finds_finished_english_clips_and_returns_fewer_rather_than_forcing(self):
        transcript = podcast()
        baseline = cf.run_baseline(transcript)
        editorial = ld.discover(transcript)
        result = cf.fuse(transcript, baseline, editorial, allow_multicut=False)
        self.assertEqual(result["editorialRules"], "en")
        self.assertTrue(result["recommendations"], result["shortfall"])
        for r in result["recommendations"]:
            self.assertEqual(r["dimensions"]["ending"]["verdict"], "complete")
            self.assertNotEqual(r["dimensions"]["context"]["verdict"], "fail")
            self.assertTrue(r["text"].rstrip().endswith((".", "?", "!")), r["text"][-60:])
            self.assertLessEqual(r["durationSeconds"], 60.0+1e-6)
        self.assertLessEqual(len(result["recommendations"]), 5)

    def test_smart_result_and_captions_use_the_english_phrases(self):
        transcript = podcast()
        fused = cf.fuse(transcript, cf.run_baseline(transcript), ld.discover(transcript), allow_multicut=False)
        shaped = cf.smart_result(transcript, fused)
        self.assertEqual([r["startSeconds"] for r in shaped["recommendations"]], [r["startSeconds"] for r in fused["recommendations"]])
        track = cf.caption_track(transcript, "en")
        self.assertEqual(len(track.cues), len(en.phrases(transcript)))

    def test_malayalam_fusion_output_is_unchanged_by_the_english_rules(self):
        from tests.test_editorial_refine import fusion_inputs
        transcript, baseline, editorial = fusion_inputs()
        self.assertIsNone(cf.rules_for(transcript))
        result = cf.fuse(transcript, baseline, editorial, count=5, minimum=5, maximum=25)
        self.assertNotIn("editorialRules", result)


if __name__ == "__main__":
    unittest.main()
