"""Sprint 19, from the owner's review of the Paalukachal clips: rejection reasons kept apart from the clip, old caption
walls found and rebuilt only where nobody edited them, two-line screens burned in as two lines, and clip endings that
stop where speech pauses."""
import json
import re
import unittest

from engine import caption_screens as cs
from engine import moments, narrative
from engine.media import caption_lines
from engine.caption_styles import settings
from tests.test_caption_regeneration import TEXT, CaptionRegenerationTests


class FeedbackAndCaptionWallTests(unittest.TestCase):
    setUp = CaptionRegenerationTests.setUp
    tearDown = CaptionRegenerationTests.tearDown

    def detail(self):
        return self.client.get("/api/projects/"+self.project["id"]).json()["clips"][0]

    def decide(self, decision):
        clip = self.detail()
        answer = self.client.patch(f"/api/clips/{clip['id']}", json=dict(decision=decision, revision=clip["revision"], timeline=clip["timeline"]))
        self.assertEqual(answer.status_code, 200, answer.text)

    def test_rejection_reasons_are_kept_apart_from_the_clip(self):
        refused = self.client.put(f"/api/clips/{self.clip['id']}/feedback", json={"reasons": ["poor-ending"]})
        self.assertEqual(refused.status_code, 409, "only a rejected clip takes reasons")
        self.decide("rejected")
        before = self.detail()
        saved = self.client.put(f"/api/clips/{self.clip['id']}/feedback", json={"reasons": ["caption-issue", "poor-ending"], "note": ""})
        self.assertEqual(saved.status_code, 200, saved.text)
        self.assertEqual(saved.json()["reasons"], ["poor-ending", "caption-issue"], "kept in the list's order")
        after = self.detail()
        self.assertEqual(after["feedback"]["reasons"], ["poor-ending", "caption-issue"])
        self.assertEqual((after["revision"], after["timeline"], after["decision"]), (before["revision"], before["timeline"], "rejected"))
        self.assertEqual(self.client.put(f"/api/clips/{self.clip['id']}/feedback", json={"reasons": ["boring"]}).status_code, 422)
        self.client.put(f"/api/clips/{self.clip['id']}/feedback", json={"reasons": []})
        self.assertIsNone(self.detail()["feedback"])

    def test_reasons_are_cleared_when_the_clip_is_no_longer_rejected(self):
        self.decide("rejected")
        self.client.put(f"/api/clips/{self.clip['id']}/feedback", json={"reasons": ["poor-opening"]})
        self.decide("pending")
        self.assertIsNone(self.detail()["feedback"])

    def test_a_clip_being_exported_is_not_rebuilt_in_bulk(self):
        from studio.api import database
        from studio.store import enqueue
        with database() as db:
            db.execute("BEGIN IMMEDIATE")
            enqueue(db, self.project["id"], "render", dict(clip=self.clip["id"]))
        answer = self.client.post(f"/api/projects/{self.project['id']}/captions/rebuild-old").json()
        self.assertEqual((answer["rebuilt"], answer["skipped"][0]["reason"]), ([], "is being exported"))

    def test_a_project_with_feedback_can_still_be_deleted(self):
        self.decide("rejected")
        self.client.put(f"/api/clips/{self.clip['id']}/feedback", json={"reasons": ["other"], "note": "too quiet"})
        self.assertIn(self.client.delete("/api/projects/"+self.project["id"]).status_code, (200, 204))

    def test_an_old_caption_wall_is_reported_and_rebuilt_once(self):
        layout = self.detail()["captionLayout"]
        self.assertEqual(layout["screens"], 1)
        self.assertEqual(layout["overTwoLines"], 1)
        self.assertFalse(layout["edited"])
        self.decide("rejected")
        answer = self.client.post(f"/api/projects/{self.project['id']}/captions/rebuild-old").json()
        self.assertEqual([item["id"] for item in answer["rebuilt"]], [self.clip["id"]])
        clip = self.detail()
        self.assertEqual(clip["captionLayout"]["overTwoLines"], 0)
        self.assertEqual(clip["decision"], "rejected", "the decision is kept")
        self.assertEqual(self.client.post(f"/api/projects/{self.project['id']}/captions/rebuild-old").json(), {"rebuilt": [], "skipped": []})

    def test_edited_or_exported_walls_are_skipped(self):
        timeline = self.clip["timeline"]
        timeline["segments"][0]["captions"] = [dict(start=10.0, end=22.0, text=TEXT+" തിരുത്ത്")]
        self.client.patch(f"/api/clips/{self.clip['id']}", json=dict(decision="pending", revision=self.clip["revision"], timeline=timeline))
        answer = self.client.post(f"/api/projects/{self.project['id']}/captions/rebuild-old").json()
        self.assertEqual(answer["rebuilt"], [])
        self.assertEqual(answer["skipped"][0]["reason"], "captions were edited")
        from studio.api import database
        with database() as db:
            db.execute("UPDATE clips SET media='job/run/clip-01.mp4' WHERE id=?", (self.clip["id"],))
            db.execute("UPDATE clips SET candidate=edit WHERE id=?", (self.clip["id"],))   # unedited again
        answer = self.client.post(f"/api/projects/{self.project['id']}/captions/rebuild-old").json()
        self.assertEqual(answer["skipped"][0]["reason"], "has an export", "an export is never detached in bulk")


class TwoLineBurnInTests(unittest.TestCase):
    def test_a_two_line_screen_is_written_with_its_own_break_and_no_wrapping(self):
        text = "കവറോടെയാണ് നമ്മുടെ കയ്യിൽ ഉള്ളത്ൈസ് അന്ന് നോക്കി നോക്കി"
        style = settings({"template": "minimal"})
        [line] = list(caption_lines(dict(start=0.0, end=2.0, text=text), style))
        self.assertIn("{\\q2}", line)
        first, second = re.sub(r"\{[^}]*\}", "", line.split("{\\q2}")[1]).split("\\N")    # CAP-020 font runs are tags
        # The recogniser's orphan vowel sign after a virama (ത്ൈ) is left out of the drawing; the saved text keeps it.
        self.assertEqual((first+" "+second), text.replace("ത്ൈ", "ത്"))
        self.assertEqual([first, second], cs.lines(text.replace("ത്ൈ", "ത്").split(), cs.per_line(60)))

    def test_a_word_wider_than_a_line_is_left_to_the_renderer(self):
        self.assertEqual(cs.with_break("ok "+"x"*30, 66), "ok "+"x"*30)

    def test_extra_spaces_do_not_stop_the_break_and_keep_every_offset(self):
        text = "  കവറോടെയാണ് നമ്മുടെ  കയ്യിൽ ഉള്ളത്ൈസ് അന്ന് നോക്കി നോക്കി "
        broken = cs.with_break(text, 60)
        self.assertEqual(len(broken), len(text))
        self.assertIn(cs.LINE_BREAK, broken)
        self.assertEqual(broken.replace(cs.LINE_BREAK, " ").split(), text.split())

    def test_short_screens_stay_one_line_and_walls_are_drawn_as_two_line_screens(self):
        style = settings({"template": "minimal"})
        [short] = list(caption_lines(dict(start=0.0, end=2.0, text="ശരി"), style))
        self.assertNotIn("\\q2", short)
        # Sprint 20 (CAP-018): a cue that cannot fit two lines is shown as consecutive two-line screens.
        wall = list(caption_lines(dict(start=0.0, end=12.0, text=TEXT), style))
        self.assertGreater(len(wall), 1)
        self.assertTrue(all(line.count("\\N") <= 1 for line in wall))
        [token] = list(caption_lines(dict(start=0.0, end=4.0, text="x"*60), style))
        self.assertNotIn("\\q2", token, "a single word wider than two lines is still left to the renderer")

    def test_word_highlighting_still_finds_every_word(self):
        words, at = [], 0.0
        text = "We landed and went straight to the hotel"
        for token in text.split():
            words.append(dict(text=token, start=at, end=at+0.2, timing="audio-aligned"))
            at += 0.25
        out = list(caption_lines(dict(start=0.0, end=at, text=text, words=words), settings({"template": "karaoke"})))
        self.assertTrue(all("{\\q2}" in line and line.count("\\N") == 1 for line in out))
        self.assertGreaterEqual(len(out), len(words))


def rows(*spec):
    """Rows (start, end, speechStart, speechEnd, text) as the Sherpa route gives them."""
    return [dict(id=f"r{i:05d}", index=i, start=a, end=b, speechStart=c, speechEnd=d, text=t, measured=False)
            for i, (a, b, c, d, t) in enumerate(spec)]


class EndingTests(unittest.TestCase):
    def test_speech_runs_on_only_across_a_window_cut_without_a_pause(self):
        row_list = rows((0, 12, 0.1, 11.9, "a b c"), (12, 20, 12.1, 19, "d e"), (21, 24, 21.2, 23.5, "f"), (24, 30, 26.0, 29, "g h"))
        self.assertTrue(narrative.speech_runs_on(row_list, 0))
        self.assertFalse(narrative.speech_runs_on(row_list, 1), "a pause between rows")
        self.assertFalse(narrative.speech_runs_on(row_list, 2), "rows touch, but speech stops for 2.5 s")
        self.assertFalse(narrative.speech_runs_on(rows((0, 12, 0, 11.9, "a"), (12, 15, 12, 14, "b")) and
                         [dict(r, **{"speechEnd": None}) for r in []] or [dict(id="r0", start=0, end=12, text="a"), dict(id="r1", start=12, end=15, text="b")], 0),
                         "without token points nothing is assumed")

    def clip(self, row_list, last, cuts=None):
        if cuts:
            built = [dict(startRow=row_list[a]["id"], endRow=row_list[b]["id"], startSeconds=row_list[a]["start"], endSeconds=row_list[b]["end"]) for a, b in cuts]
            return dict(kind="story", startRow=built[0]["startRow"], endRow=built[-1]["endRow"], startSeconds=built[0]["startSeconds"],
                        endSeconds=built[-1]["endSeconds"], durationSeconds=sum(c["endSeconds"]-c["startSeconds"] for c in built),
                        rows=[i for a, b in cuts for i in range(a, b+1)], cuts=built, roles={}, notes=[])
        return dict(kind="continuous", startRow=row_list[0]["id"], endRow=row_list[last]["id"], startSeconds=row_list[0]["start"],
                    endSeconds=row_list[last]["end"], durationSeconds=row_list[last]["end"]-row_list[0]["start"], rows=list(range(last+1)),
                    cuts=None, roles={}, notes=[])

    def test_an_ending_mid_sentence_is_extended_to_the_pause(self):
        row_list = rows((0, 12, 0.1, 11.9, "a"), (12, 24, 12.1, 23.9, "b"), (24, 27, 24.1, 26.5, "c"), (30, 40, 30.2, 39, "d"))
        out = moments.settle_ending(row_list, self.clip(row_list, 1), 10, 60, "podcast")
        self.assertEqual(out["endRow"], "r00002")
        self.assertTrue(any("extended" in note for note in out["notes"]))

    def test_without_room_it_moves_back_or_drops_the_last_cut_or_says_so(self):
        row_list = rows((0, 12, 0.1, 9, "a"), (12, 24, 12.1, 23.9, "b"), (24, 36, 24.1, 35.9, "c"), (36, 48, 36.1, 47.9, "d"), (48, 52, 48.1, 51, "e"))
        back = moments.settle_ending(row_list, self.clip(row_list, 2), 5, 40, "podcast")
        self.assertEqual(back["endRow"], "r00000", "back to the last row that ends on a pause")
        dropped = moments.settle_ending(row_list, self.clip(row_list, None, cuts=[(0, 0), (2, 2)]), 5, 30, "podcast")
        self.assertEqual(len(dropped["cuts"] or []), 0)
        self.assertEqual((dropped["kind"], dropped["endRow"]), ("continuous", "r00000"))
        stuck = moments.settle_ending(row_list, self.clip(row_list, 2), 30, 40, "podcast")
        self.assertEqual(stuck["endRow"], "r00002")
        self.assertTrue(stuck["endingConcerns"])

    def test_a_closing_filler_is_dropped_and_a_vlog_keeps_room_for_a_reaction(self):
        row_list = rows((0, 8, 0.2, 7.5, "a b c"), (9, 9.5, 9.1, 9.1, "ഏ"), (14, 20, 14.2, 19, "d"))
        out = moments.settle_ending(row_list, self.clip(row_list, 1), 5, 60, "vlog")
        self.assertEqual(out["endRow"], "r00000")
        self.assertAlmostEqual(out["endSeconds"], 8.8)
        podcast = moments.settle_ending(row_list, self.clip(row_list, 1), 5, 60, "podcast")
        self.assertEqual(podcast["endSeconds"], 8.25, "the podcast tail is unchanged")

    def test_a_vlog_ending_on_the_last_row_gets_no_tail_past_the_source(self):
        row_list = rows((0, 10, 0.1, 9.8, "a b"), (10.5, 19.7, 10.6, 19.5, "c d"))
        out = moments.settle_ending(row_list, self.clip(row_list, 1), 5, 60, "vlog")
        self.assertLessEqual(out["endSeconds"], 19.75)

    def test_the_last_cut_is_not_dropped_when_it_holds_the_payoff(self):
        row_list = rows((0, 12, 0.1, 9, "a"), (12, 24, 12.1, 23.9, "b"), (24, 36, 24.1, 35.9, "c"), (36, 48, 36.1, 47.9, "d"))
        clip = self.clip(row_list, None, cuts=[(0, 0), (2, 2)])
        clip["roles"] = {"r00002": "payoff"}
        kept = moments.settle_ending(row_list, clip, 5, 30, "vlog")
        self.assertEqual(len(kept["cuts"]), 2)
        self.assertTrue(kept["endingConcerns"])

    def test_a_clip_that_already_ends_on_a_pause_is_returned_unchanged(self):
        row_list = rows((0, 8, 0.2, 7.5, "a b c"), (8.1, 12, 8.9, 11, "d e"), (14, 20, 14.2, 19, "f"))
        clip = self.clip(row_list, 1)
        self.assertIs(moments.settle_ending(row_list, clip, 5, 60, "podcast"), clip)


if __name__ == "__main__":
    unittest.main()
