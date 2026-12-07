import unittest

from malayalam_word_probe import route, stitch, token_words


class TokenProbeTests(unittest.TestCase):
    def test_unicode_continuations_punctuation_numerals_and_offsets(self):
        words = token_words(["\u2581\u0d15", "\u0d4d\u0d15", ",", " 2026", "."], [.1, .18, .26, .42, .5], 1, 25)
        self.assertEqual([w["text"] for w in words], ["\u0d15\u0d4d\u0d15,", "2026."])
        self.assertAlmostEqual(words[0]["anchor"], 25.1)
        self.assertAlmostEqual(words[0]["endEstimate"], 25.34)
        self.assertNotIn("endEstimate", words[-1])
        self.assertTrue(all(w["timing"] == "inferred-token-group" for w in words))

    def test_shared_and_invalid_token_points(self):
        rows = token_words(["word next"], [0.2], 1)
        self.assertNotIn("endEstimate", rows[0])
        with self.assertRaises(ValueError):
            token_words(["a", "b"], [0.8, 0.2], 1)

    def test_uncertainty_and_join_ownership(self):
        self.assertEqual(route("en", .9, [("en", .9), ("ml", .09)]), "en")
        self.assertEqual(route("ml", .53, [("en", .45), ("ml", .53)]), "uncertain")
        def word(at):
            return dict(text="yes", anchor=at)
        rows, counts = stitch([(0, 1, [word(.94), word(1.01)]), (1, 2, [word(.94), word(1.02), word(1.4)])], str.lower)
        self.assertEqual([row["anchor"] for row in rows], [.94, 1.4])
        self.assertEqual(counts, dict(outsideCore=2, seamDuplicates=1))
