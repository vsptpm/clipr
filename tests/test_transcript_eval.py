import random
import unittest
from unittest.mock import patch

from engine import transcript_eval as ev


class NormalisationTests(unittest.TestCase):
    def test_rules_are_the_same_for_both_sides_and_keep_script_and_digits(self):
        self.assertEqual(ev.normalise("We'll hear argument -- in Case 23-719, \"Trump\" v. Anderson."), "well hear argument in case 23 719 trump v anderson")
        self.assertEqual(ev.normalise("  Hello,\n  WORLD!  "), "hello world")
        self.assertEqual(ev.tokens("ഇത് ഒരു podcast ആണ്."), ["ഇത്", "ഒരു", "podcast", "ആണ്"])
        self.assertNotEqual(ev.normalise("twenty four"), ev.normalise("24"))            # numbers are not rewritten
        self.assertNotEqual(ev.normalise("പോഡ്കാസ്റ്റ്"), ev.normalise("podcast"))          # nor is a transliteration

    def test_the_two_spellings_of_a_malayalam_chillu_are_one_letter(self):
        old, new = "അവന്‍", "അവൻ"
        self.assertNotEqual(old, new)
        self.assertEqual(ev.normalise(old), ev.normalise(new))
        self.assertEqual(ev.characters("ക‌ക"), ["ക", "ക"])                           # zero-width characters are not letters
        self.assertEqual(ev.script_of("ആണ്"), "MALAYALAM")
        self.assertEqual((ev.script_of("show"), ev.script_of("2024")), ("LATIN", "DIGIT"))


class AlignmentTests(unittest.TestCase):
    def test_counts_substitutions_deletions_and_insertions(self):
        result = ev.score("the quick brown fox jumps over the lazy dog", "the quick brown box jumps over lazy dog today")
        self.assertEqual({k: result["words"][k] for k in ("match", "substitute", "delete", "insert", "errors")},
                         dict(match=7, substitute=1, delete=1, insert=1, errors=3))
        self.assertEqual(result["words"]["rate"], round(3/9, 4))
        self.assertEqual(ev.score("same words", "Same, words!")["words"]["rate"], 0.0)
        self.assertEqual(ev.score("one two three", "")["words"], dict(reference=3, match=0, substitute=0, delete=3, insert=0, errors=3, rate=1.0))
        self.assertIsNone(ev.score("", "invented words")["words"]["rate"])
        cer = ev.score("മലയാളം", "മലയാലം")["characters"]
        self.assertEqual((cer["reference"], cer["errors"]), (6, 1))

    def test_long_texts_pinned_at_unique_runs_give_the_exact_answer(self):
        rng = random.Random(7)
        vocabulary = [f"w{i}" for i in range(400)]
        ref = [rng.choice(vocabulary) for _ in range(3000)]
        hyp = []
        for word in ref:
            roll = rng.random()
            if roll < 0.05:
                continue
            hyp.append(rng.choice(vocabulary) if roll < 0.12 else word)
            if roll > 0.97:
                hyp.append(rng.choice(vocabulary))
        exact = ev.error_rate(ev._exact(ref, hyp), len(ref))
        with patch.object(ev, "EXACT_CELLS", 40_000):
            pinned = ev.align(ref, hyp)
        self.assertEqual(ev.error_rate(pinned, len(ref))["errors"], exact["errors"])
        self.assertEqual([i for _, i, _ in pinned if i is not None], list(range(len(ref))))        # every word accounted for once
        self.assertEqual([j for _, _, j in pinned if j is not None], list(range(len(hyp))))

    def test_texts_with_nothing_in_common_are_still_scored(self):
        ref = [f"a{i}" for i in range(900)]
        hyp = [f"b{i}" for i in range(700)]
        with patch.object(ev, "EXACT_CELLS", 10_000):
            rate = ev.error_rate(ev.align(ref, hyp), len(ref))
        self.assertEqual((rate["match"], rate["errors"], rate["rate"]), (0, 900, 1.0))

    def test_missed_and_invented_stretches_are_found(self):
        reference = "a b c d e f g h i j k l m n o p"
        missed = ev.score(reference, "a b c d k l m n o p")
        self.assertEqual(missed["missedRuns"], dict(count=1, words=6))
        invented = ev.score(reference, reference+" thank you for watching please subscribe")
        self.assertEqual(invented["inventedRuns"], dict(count=1, words=6))
        self.assertEqual(ev.score(reference, reference.replace(" h ", " x "))["missedRuns"]["count"], 0)

    def test_recognition_is_reported_per_writing_system(self):
        ref = ev.tokens("ഇത് നല്ല podcast episode ആണ്")
        hyp = ev.tokens("ഇത് നല്ല പോഡ്കാസ്റ്റ് episode ആണ്")
        self.assertEqual(ev.by_script(ev.align(ref, hyp), ref), dict(MALAYALAM=dict(words=3, correct=3), LATIN=dict(words=2, correct=1)))


class TimingTests(unittest.TestCase):
    def test_word_timing_uses_only_correctly_recognised_words(self):
        ref = [dict(text="hello", start=1.0, end=1.4), dict(text="big", start=1.5, end=1.7), dict(text="world", start=2.0, end=2.5)]
        hyp = [dict(text="hello", start=1.05, end=1.5), dict(text="pig", start=9.0, end=9.9), dict(text="world", start=1.9, end=2.5)]
        operations = ev.align([w["text"] for w in ref], [w["text"] for w in hyp])
        timing = ev.word_timing(operations, ref, hyp)
        self.assertEqual((timing["start"]["count"], timing["start"]["medianSeconds"], timing["start"]["within100ms"]), (2, 0.075, 1.0))
        self.assertEqual(timing["end"]["meanSignedSeconds"], 0.05)
        self.assertIsNone(ev.spread([]))

    def test_boundaries_are_compared_through_the_word_alignment(self):
        ref = "one two three four five six".split()
        hyp = "one two three for five six".split()
        operations = ev.align(ref, hyp)
        result = ev.boundary_agreement(operations, ref_ends={2, 5}, hyp_ends={2, 3, 5})
        self.assertEqual((result["precision"], result["recall"]), (round(2/3, 3), 1.0))

    def test_readability_reports_speed_length_and_duration(self):
        segments = [dict(text="x"*30, start=0, end=2), dict(text="x"*100, start=2, end=4), dict(text="x"*10, start=4, end=4.5), dict(text="x"*40, start=5, end=13)]
        result = ev.readability(segments)
        self.assertEqual((result["segments"], result["over84Characters"], result["under1Second"], result["over7Seconds"]), (4, 0.25, 0.25, 0.25))
        self.assertEqual(result["over20CharactersPerSecond"], 0.25)


if __name__ == "__main__":
    unittest.main()
