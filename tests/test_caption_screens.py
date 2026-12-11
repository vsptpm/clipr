import re
import unittest

from engine import caption_screens as cs
from engine.caption_styles import TEMPLATES, header, settings
from engine.media import caption_lines


def cue(text, start=0.0, end=None, words=True):
    tokens = text.split()
    end = end if end is not None else 0.4*len(tokens)
    out = dict(start=start, end=end, text=text, sourceStart=100+start, sourceEnd=100+end)
    if words:
        step = (end-start)/len(tokens)
        out["words"] = [dict(text=token, start=round(start+i*step, 3), end=round(start+(i+0.8)*step, 3), timing="audio-aligned")
                        for i, token in enumerate(tokens)]
    return out


LONG = ("The Colorado Supreme Court held that the President is disqualified, and the question today is whether "
        "a state may enforce that rule. We think it may not, because Congress has the primary role here.")


class CaptionScreenTests(unittest.TestCase):
    def test_every_word_is_kept_in_order_and_every_screen_fits_two_lines(self):
        for size in (60, 66, 72, 80):
            shaped = cs.shape([cue(LONG)], size)
            self.assertEqual(" ".join(piece["text"] for piece in shaped), LONG)
            self.assertGreater(len(shaped), 1)
            for piece in shaped:
                rows = cs.lines(piece["text"].split(), cs.per_line(size))
                self.assertLessEqual(len(rows), 2)
                self.assertTrue(all(cs.width(row) <= cs.per_line(size) for row in rows))

    def test_breaks_prefer_sentence_and_clause_ends_and_never_leave_a_dangling_word(self):
        shaped = cs.shape([cue(LONG)], 66)
        endings = [piece["text"].split()[-1] for piece in shaped[:-1]]
        self.assertIn("rule.", endings)
        self.assertTrue(any(word.endswith(",") for word in endings))
        self.assertFalse([word for word in endings if word.lower() in cs.DANGLING])

    def test_times_come_from_measured_words_and_stay_inside_the_cue(self):
        source = cue(LONG, start=2.0, end=14.0)
        shaped = cs.shape([source], 66)
        self.assertEqual(shaped[0]["start"], 2.0)
        self.assertEqual(shaped[-1]["end"], 14.0)
        for before, after in zip(shaped, shaped[1:]):
            self.assertLessEqual(before["end"], after["start"]+1e-9)
            self.assertEqual(after["start"], after["words"][0]["start"])
        for piece in shaped:
            self.assertEqual([word["text"] for word in piece["words"]], piece["text"].split())
            self.assertAlmostEqual(piece["sourceStart"]-piece["start"], 100)
            self.assertTrue(all(piece["start"] <= word["start"] and word["end"] <= piece["end"]+1e-9 for word in piece["words"]))

    def test_a_pause_is_a_better_break_than_the_middle_of_a_phrase(self):
        text = "we went to the river that morning the water was cold and nobody else was there"
        source = cue(text)
        at = text.split().index("morning")
        for word in source["words"][at+1:]:
            word["start"] += 0.5
            word["end"] += 0.5
        source["end"] += 0.5
        shaped = cs.shape([source], 66)
        self.assertIn("morning", [piece["text"].split()[-1] for piece in shaped])

    def test_without_word_times_the_time_is_shared_by_length(self):
        shaped = cs.shape([cue(LONG, start=1.0, end=13.0, words=False)], 66)
        self.assertEqual(" ".join(piece["text"] for piece in shaped), LONG)
        self.assertEqual((shaped[0]["start"], shaped[-1]["end"]), (1.0, 13.0))
        self.assertTrue(all(a["end"] <= b["start"]+1e-9 for a, b in zip(shaped, shaped[1:])))
        self.assertTrue(all("words" not in piece for piece in shaped))

    def test_short_and_overlay_cues_are_left_alone(self):
        short = cue("A short line.")
        overlay = dict(cue(LONG), textMode="overlay")
        self.assertEqual(cs.shape([short, overlay], 66), [short, overlay])

    def test_word_pieces_are_grouped_and_mismatched_words_fall_back_to_shared_time(self):
        pieces = cue(LONG)
        at = LONG.split().index("disqualified,")
        whole = pieces["words"][at]
        middle = (whole["start"]+whole["end"])/2
        pieces["words"][at:at+1] = [dict(whole, text="disqual", end=middle), dict(whole, text="ified,", start=middle)]
        shaped = cs.shape([pieces], 66)
        self.assertEqual(" ".join(piece["text"] for piece in shaped), LONG)
        self.assertEqual(sum(len(piece["words"]) for piece in shaped), len(LONG.split())+1)
        self.assertTrue(all(len(cs.lines(piece["text"].split(), cs.per_line(66))) <= 2 for piece in shaped))
        mismatched = cue(LONG)
        mismatched["words"][3]["text"] = "something-else"
        shaped = cs.shape([mismatched], 66)
        self.assertEqual(" ".join(piece["text"] for piece in shaped), LONG)
        self.assertTrue(all("words" not in piece for piece in shaped))
        self.assertTrue(all(len(cs.lines(piece["text"].split(), cs.per_line(66))) <= 2 for piece in shaped))

    def test_malayalam_is_split_between_words_only_and_renders_through_every_template(self):
        text = "കേരളത്തിലെ ഏറ്റവും വലിയ നദിയായ പെരിയാർ പശ്ചിമഘട്ടത്തിൽ നിന്ന് ഉത്ഭവിച്ച് അറബിക്കടലിൽ ചേരുന്നു, അതിന്റെ തീരത്ത് നിരവധി പട്ടണങ്ങൾ സ്ഥിതി ചെയ്യുന്നു."
        shaped = cs.shape([cue(text)], 66)
        self.assertGreater(len(shaped), 1)
        self.assertEqual(" ".join(piece["text"] for piece in shaped), text)
        self.assertEqual([token for piece in shaped for token in piece["text"].split()], text.split())
        self.assertEqual(cs.width("ക്"), cs.width("ക"))                 # a joining mark takes no room of its own
        for name in TEMPLATES:
            style = settings({"template": name, "font": "Noto Sans Malayalam"})
            self.assertIn("Noto Sans Malayalam", header(style))
            for piece in shaped:
                events = list(caption_lines(piece, style))
                self.assertTrue(events)
                plain = [re.sub(r"\{[^}]*\}", "", event) for event in events]     # CAP-020 font runs are override tags
                for token in piece["text"].split():
                    self.assertTrue(any(token in event for event in plain), token)
                self.assertTrue(all("\\fnNoto Sans Malayalam\\b1}" in event for event in events), "the chosen Malayalam font is kept")
                self.assertEqual(any(r"\1c" in event for event in events), name in ("karaoke", "dynamic"))

    def test_a_sentence_split_across_cues_is_rejoined_and_cut_at_its_clause(self):
        first = cue("The Colorado Supreme Court held that President", start=0.0, end=3.0)
        second = cue("Donald Trump is disqualified, and we disagree.", start=3.1, end=7.0)
        later = cue("A new sentence starts much later.", start=20.0, end=23.0)
        joined = cs.join([first, second, later])
        self.assertEqual([item["text"] for item in joined], [first["text"]+" "+second["text"], later["text"]])
        self.assertEqual((joined[0]["start"], joined[0]["end"], joined[0]["sourceEnd"]), (0.0, 7.0, 107.0))
        self.assertEqual(len(joined[0]["words"]), len(first["words"])+len(second["words"]))
        shaped = cs.shape(joined, 66)
        self.assertNotIn("that President", [piece["text"] for piece in shaped])
        self.assertEqual(" ".join(piece["text"] for piece in shaped), " ".join(item["text"] for item in (first, second, later)))

    def test_cues_are_not_joined_after_a_sentence_end_a_pause_or_without_word_times(self):
        done = cue("This one is finished.", start=0.0, end=2.0)
        after = cue("so this stays apart", start=2.1, end=4.0)
        self.assertEqual(cs.join([done, after]), [done, after])
        open_cue, far = cue("this one trails off", start=0.0, end=2.0), cue("and resumes late", start=4.0, end=6.0)
        self.assertEqual(cs.join([open_cue, far]), [open_cue, far])
        bare = cue("no word times here", start=2.1, end=4.0, words=False)
        self.assertEqual(cs.join([open_cue, bare]), [open_cue, bare])
        self.assertEqual(cs.join([dict(open_cue, textMode="overlay"), cue("next part", start=2.1, end=3.0)])[0]["textMode"], "overlay")
        self.assertEqual(len(cs.join([dict(open_cue, textMode="overlay"), cue("next part", start=2.1, end=3.0)])), 2)

    def test_recognised_word_times_survive_projection_and_drive_highlighting(self):
        from engine.captions import Track, cue as make, project
        words = [(10.0, 10.4, "Hello"), (10.5, 11.0, "there,"), (11.1, 11.6, "friend.")]
        track = Track("whisper", "en", True, [make(10.0, 12.0, "Hello there, friend.", words)])
        shown = project(track, 9.0, 15.0)[0]
        self.assertEqual([(w["text"], w["start"], w["end"], w["timing"]) for w in shown["words"]],
                         [("Hello", 1.0, 1.4, "recognised"), ("there,", 1.5, 2.0, "recognised"), ("friend.", 2.1, 2.6, "recognised")])
        self.assertTrue(any(r"\1c" in event for event in caption_lines(shown, settings({"template": "karaoke"}))))
        # A cut through a word keeps only the fully contained next word and its measured timing.
        partial, = project(track, 10.8, 15.0)
        self.assertEqual(partial["text"],"friend.")
        self.assertEqual(partial["words"],[dict(text="friend.",start=.3,end=.8,timing="recognised")])
        self.assertNotIn("words", project(Track("whisper", "en", True, [make(10.0, 12.0, "Different text.", words)]), 9.0, 15.0)[0])

    def test_report_counts_layout_faults(self):
        before, after = cs.report([cue(LONG)], 66), cs.report(cs.shape([cue(LONG)], 66), 66)
        self.assertEqual((before["overTwoLines"], after["overTwoLines"]), (1, 0))
        self.assertEqual(before["words"], after["words"])

    def test_a_brief_screen_is_held_only_into_free_time(self):
        cues = [dict(start=0.0, end=0.3, text="Okay.", sourceStart=10.0, sourceEnd=10.3, words=[dict(text="Okay.", start=0.0, end=0.3, timing="recognised")]),
                dict(start=2.0, end=2.2, text="Right."),            # the next screen follows at once: it stays brief
                dict(start=2.2, end=2.5, text="So."),               # free time, but less than the minimum
                dict(start=2.6, end=4.0, text="A longer screen that needs no help."),
                dict(start=5.0, end=5.2, text="Last.")]             # the last screen keeps its own end
        held = cs.hold(cues)
        self.assertEqual([(cue["start"], cue["end"]) for cue in held], [(0.0, 0.7), (2.0, 2.2), (2.2, 2.6), (2.6, 4.0), (5.0, 5.2)])
        self.assertEqual((held[0]["sourceEnd"], held[0]["words"]), (10.7, cues[0]["words"]))      # word times are untouched
        self.assertEqual(cues[0]["end"], 0.3)                                                        # the input is not changed
        self.assertEqual(cs.hold([dict(start=0.0, end=0.3, text="x", textMode="condensed"), dict(start=3.0, end=4.0, text="y")])[0]["end"], 0.3)


    def test_words_stacked_on_one_instant_are_not_used_as_cut_times(self):
        text = "Not too long plugging. It is a good thing we do not have to try to cap it."
        tokens = text.split()
        words = [dict(text=token, start=min(1.0+0.2*index, 2.4), end=min(1.2+0.2*index, 2.4), timing="recognised") for index, token in enumerate(tokens)]
        out = cs.shape([dict(start=1.0, end=2.4, text=text, words=words)])
        self.assertGreater(len(out), 1)
        self.assertEqual(" ".join(piece["text"] for piece in out), text)
        self.assertTrue(all(a["end"] <= b["start"]+1e-6 and a["start"] < b["start"] for a, b in zip(out, out[1:])))
        self.assertTrue(all("words" not in piece for piece in out))
        instant = dict(start=5.0, end=5.02, text=text)             # no time to share between screens: left as it is
        self.assertEqual(cs.shape([instant]), [instant])


class StoredRecognisedCaptionTests(unittest.TestCase):
    def test_a_long_unpunctuated_recogniser_cue_is_saved_as_two_line_screens(self):
        from studio.worker import caption_screens_for
        text = ("ഡാനി ചാച്ചൻ പാത്രം വാങ്ങിച്ചിട്ട് ഞാൻ പറഞ്ഞു അപ്പൊ അമ്മയൊക്കെ ഒരു ലോഡ് പാത്രം വാങ്ങിച്ച് ഞങ്ങക്ക് "
                "തന്നേച്ചു ഇവിടന്നപ്പോ ഡാനി ചാച്ചൻ ചോയിക്കണ ഇതെന്തിന് വാങ്ങിച്ചിട്ട് വന്ന്")
        for template in ("minimal", "karaoke"):
            with self.subTest(template=template):
                saved = caption_screens_for([dict(start=0.0, end=12.0, text=text)], template)
                self.assertGreater(len(saved), 2)
                self.assertEqual([t for piece in saved for t in piece["text"].split()], text.split())
                self.assertTrue(all(0 <= piece["start"] < piece["end"] <= 12.0 for piece in saved))
                self.assertEqual([p["start"] for p in saved], sorted(p["start"] for p in saved))
                self.assertTrue(all(cs.fits(piece["text"].split(), cs.per_line(settings({"template": template})["size"])) for piece in saved))


if __name__ == "__main__":
    unittest.main()
