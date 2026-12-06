"""Transcript-grounded highlights: rows, windows, validation, ranking and resumable stages.

The model is replaced by saved answers throughout. These tests show that the machinery is sound. They say
nothing about how good a real model's choices are.
"""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from engine import highlights
from engine.routing import Deferred, Router
from engine.stages import Store
from engine.timeline import validate

TOPICS = ["volcano eruption lava crater magma", "sourdough bread flour starter oven", "glacier ice melting arctic sea",
          "violin strings orchestra concert bow", "marathon runner training shoes race", "telescope galaxy stars orbit lens",
          "honey bees hive pollen queen", "chess opening gambit knight bishop", "coffee beans roast espresso grinder",
          "bridge steel cable engineer span", "coral reef fish ocean diver", "desert camel dune oasis sand"]


def transcript(sentences, gap=0.4, words=True, duration=None):
    """A transcript-v1 with one segment per two sentences. Each sentence is (text, seconds)."""
    segments, at, pending = [], 1.0, []
    for number, (text, seconds) in enumerate(sentences):
        tokens = text.split()
        step = seconds/len(tokens)
        timed = [dict(start=round(at+i*step, 3), end=round(at+(i+1)*step-0.02, 3), text=token, probability=0.9) for i, token in enumerate(tokens)]
        pending.append((text, timed))
        at += seconds+gap
        if len(pending) == 2 or number == len(sentences)-1:
            every = [word for _, group in pending for word in group]
            segment = dict(start=every[0]["start"], end=every[-1]["end"], text=" ".join(part for part, _ in pending))
            if words:
                segment["words"] = every
            segments.append(segment)
            pending = []
    return dict(version="transcript-v1", source=dict(durationSeconds=duration or round(at+1, 3)), origin=dict(kind="test"), segments=segments)


def talk(minutes=40):
    """A long conversation: a new topic every five sentences, each sentence eight seconds."""
    sentences = []
    for block in range(int(minutes*60/42)):
        subject = TOPICS[block % len(TOPICS)].split()
        for line in range(5):
            sentences.append((f"Part {block} line {line} covers {subject[line % 5]} and {subject[(line+1) % 5]} with {subject[(line+2) % 5]} today.", 8.0))
    return transcript(sentences)


def nominate(rows, first, count=3, score=80, title="Moment", topic=None):
    return dict(startRow=rows[first]["id"], endRow=rows[first+count-1]["id"], title=title, reason="It works.", score=score,
                **({"topic": topic} if topic else {}))


class Counting:
    """A caller that answers from a dict by window number and counts what it is asked."""
    def __init__(self, answers):
        self.answers, self.asked = answers, []

    def __call__(self, request):
        self.asked.append(request["window"])
        value = self.answers[request["window"]]
        if isinstance(value, Exception):
            raise value
        return json.loads(json.dumps(value))


class RowTests(unittest.TestCase):
    def test_rows_are_sentences_with_measured_edges_and_stable_ids(self):
        source = transcript([("We spoke to Dr. Rao about it.", 3.0), ("What did she say?", 2.0), ("She said the U.S. team agreed.", 3.0)])
        rows = highlights.rows(source)
        self.assertEqual([row["text"] for row in rows], ["We spoke to Dr. Rao about it.", "What did she say?", "She said the U.S. team agreed."])
        self.assertEqual([row["id"] for row in rows], ["r00000", "r00001", "r00002"])
        words = [word for segment in source["segments"] for word in segment["words"]]
        self.assertEqual(rows[0]["start"], words[0]["start"])
        self.assertEqual(rows[0]["end"], words[6]["end"])
        self.assertEqual(rows[1]["start"], words[7]["start"])
        self.assertTrue(all(row["measured"] for row in rows))
        self.assertEqual(highlights.rows(source), rows)
        self.assertEqual(highlights.fingerprint(highlights.rows(source)), highlights.fingerprint(rows))

    def test_a_sentence_that_crosses_segments_is_one_row(self):
        source = transcript([("This thought starts here and", 3.0), ("ends in the next segment.", 3.0)])
        source["segments"] = [dict(start=item["start"], end=item["end"], text=" ".join(word["text"] for word in item["words"][:n] if n) or item["text"],
                                   words=item["words"]) for item, n in [(source["segments"][0], 0)]]
        self.assertEqual(len(highlights.rows(source)), 1)

    def test_text_without_punctuation_is_cut_at_pauses_and_long_runs_are_capped(self):
        source = transcript([("first run of words without a stop", 3.0), ("second run after a pause", 3.0)], gap=1.2)
        self.assertEqual([row["text"] for row in highlights.rows(source)], ["first run of words without a stop", "second run after a pause"])
        endless = transcript([(" ".join(["word"]*120), 60.0)])
        rows = highlights.rows(endless, max_seconds=20)
        self.assertGreater(len(rows), 2)
        self.assertTrue(all(row["end"]-row["start"] <= 20 for row in rows))

    def test_a_transcript_without_word_times_uses_its_segments_and_says_so(self):
        rows = highlights.rows(transcript([("One sentence here.", 3.0), ("Another one.", 2.0), ("A third.", 2.0)], words=False))
        self.assertEqual(len(rows), 2)
        self.assertFalse(any(row["measured"] for row in rows))


class WindowTests(unittest.TestCase):
    def test_windows_cover_every_row_overlap_and_respect_both_limits(self):
        rows = highlights.rows(talk(40))
        spans = highlights.windows(rows, seconds=600, overlap=60, characters=10**6)
        self.assertGreater(len(spans), 3)
        self.assertEqual(spans[0][0], 0)
        self.assertEqual(spans[-1][1], len(rows)-1)
        for first, last in spans:
            self.assertLessEqual(rows[last]["end"]-rows[first]["start"], 600)
        for (_, last), (first, _) in zip(spans, spans[1:]):
            self.assertLessEqual(first, last)                                    # no gap
            self.assertGreater(rows[last]["end"]-rows[first]["start"], 30)       # a real overlap
            self.assertLessEqual(rows[last]["end"]-rows[first]["start"], 60)
        small = highlights.windows(rows, seconds=10**6, overlap=0, characters=2000)
        self.assertTrue(all(sum(len(row["text"]) for row in rows[a:b+1]) <= 2000 for a, b in small))
        self.assertEqual(sorted({i for a, b in small for i in range(a, b+1)}), list(range(len(rows))))

    def test_the_request_shows_only_the_rows_of_its_window(self):
        rows = highlights.rows(talk(10))
        request = highlights.prompt(rows, (5, 9), 15, 60, 4)
        self.assertEqual([line.split("|")[0] for line in request["text"].splitlines()], [row["id"] for row in rows[5:10]])
        self.assertIn("15 to 60 seconds", request["system"])


class ResolveTests(unittest.TestCase):
    def setUp(self):
        self.rows = highlights.rows(talk(10))

    def refuse(self, item, window=(10, 40), minimum=15, maximum=60):
        clip, reason = highlights.resolve(self.rows, window, item, minimum, maximum)
        self.assertIsNone(clip)
        return reason

    def test_times_come_from_the_rows_and_never_reach_a_neighbour(self):
        clip, reason = highlights.resolve(self.rows, (10, 40), nominate(self.rows, 12, 4), 15, 60)
        self.assertIsNone(reason)
        self.assertLessEqual(clip["startSeconds"], self.rows[12]["start"])
        self.assertGreaterEqual(clip["startSeconds"], self.rows[11]["end"])
        self.assertGreaterEqual(clip["endSeconds"], self.rows[15]["end"])
        self.assertLessEqual(clip["endSeconds"], self.rows[16]["start"])
        self.assertLess(self.rows[12]["start"]-clip["startSeconds"], 0.2)
        self.assertEqual(clip["text"], " ".join(row["text"] for row in self.rows[12:16]))
        self.assertTrue(clip["measuredEdges"])

    def test_a_clip_never_starts_before_the_middle_of_the_gap_to_the_sentence_before(self):
        """The recogniser often ends a word early, so a cut on the previous sentence's end lands on that word's tail."""
        rows = [dict(row) for row in self.rows]
        gap = rows[12]["start"]-rows[11]["end"]
        self.assertGreater(gap, 0.3)                                   # room for the whole lead
        roomy, _ = highlights.resolve(rows, (10, 40), nominate(rows, 12, 4), 15, 60)
        self.assertAlmostEqual(roomy["startSeconds"], rows[12]["start"]-0.15, places=3)
        rows[11]["end"] = rows[12]["start"]-0.10                      # the speakers are 0.10 s apart
        tight, _ = highlights.resolve(rows, (10, 40), nominate(rows, 12, 4), 15, 60)
        self.assertAlmostEqual(tight["startSeconds"], rows[12]["start"]-0.05, places=3)
        rows[11]["end"] = rows[12]["start"]                           # no gap: the cut is the shared edge
        none, _ = highlights.resolve(rows, (10, 40), nominate(rows, 12, 4), 15, 60)
        self.assertAlmostEqual(none["startSeconds"], rows[12]["start"], places=3)
        self.assertEqual(tight["endSeconds"], roomy["endSeconds"])

    def test_bad_row_references_are_refused_with_a_reason(self):
        good = nominate(self.rows, 12, 4)
        self.assertEqual(self.refuse(dict(good, startRow=None)), "startRow missing")
        self.assertEqual(self.refuse({key: value for key, value in good.items() if key != "endRow"}), "endRow missing")
        self.assertEqual(self.refuse(dict(good, startRow="12")), "startRow is not a row id")
        self.assertEqual(self.refuse(dict(good, startRow=12)), "startRow is not a row id")
        self.assertEqual(self.refuse(dict(good, endRow="r99999")), "endRow does not exist")
        self.assertEqual(self.refuse(dict(good, startRow=self.rows[2]["id"])), "startRow is outside the part that was read")
        self.assertEqual(self.refuse(dict(good, endRow=self.rows[45]["id"])), "endRow is outside the part that was read")
        self.assertEqual(self.refuse(dict(good, startRow=good["endRow"], endRow=good["startRow"])), "endRow is before startRow")
        self.assertEqual(self.refuse("r00012"), "not an object")

    def test_other_bad_fields_and_lengths_are_refused(self):
        good = nominate(self.rows, 12, 4)
        self.assertEqual(self.refuse(dict(good, title=" ")), "title missing")
        self.assertEqual(self.refuse(dict(good, score="high")), "score is not a number from 0 to 100")
        self.assertEqual(self.refuse(dict(good, score=float("nan"))), "score is not a number from 0 to 100")
        self.assertEqual(self.refuse(nominate(self.rows, 12, 1)), "shorter than 15 s")
        self.assertEqual(self.refuse(nominate(self.rows, 12, 9)), "longer than 60 s")

    def test_a_malformed_answer_is_an_error_and_extra_items_are_refused(self):
        with self.assertRaises(ValueError):
            highlights.read_answer(self.rows, (10, 40), "not json", 15, 60, 4)
        with self.assertRaises(ValueError):
            highlights.read_answer(self.rows, (10, 40), {"clips": []}, 15, 60, 4)
        answer = dict(highlights=[nominate(self.rows, 10+4*i, 3) for i in range(6)])
        accepted, refused = highlights.read_answer(self.rows, (10, 40), json.dumps(answer), 15, 60, 4)
        self.assertEqual(len(accepted), 4)
        self.assertEqual([item["reason"] for item in refused], ["over the requested number"]*2)


class CandidateTests(unittest.TestCase):
    """Constrained selection (EDT-010): the model picks among candidates made here. Answers are mocked: this shows the
    machinery, not what a model would choose."""
    def setUp(self):
        self.source = talk(40)
        self.rows = highlights.rows(self.source)
        self.window = (0, len(self.rows)-1)

    def test_every_candidate_is_inside_the_limits_and_every_row_is_in_reach(self):
        found = highlights.candidates(self.rows, self.window, 15, 60)
        self.assertTrue(found)
        covered = set()
        for start, ends in found.items():
            for end in ends:
                begin, finish = highlights.edges(self.rows, start, end)
                self.assertTrue(15 <= finish-begin <= 60, (start, end))
            covered.update(range(start, max(ends)+1))
        self.assertEqual(covered, set(range(len(self.rows))))

    def test_a_candidate_resolves_by_its_id_and_anything_else_is_refused(self):
        found = highlights.candidates(self.rows, self.window, 15, 60)
        start = sorted(found)[3]
        end = found[start][-1]
        clip, reason = highlights.resolve(self.rows, self.window, dict(candidate=f"{self.rows[start]['id']}+{end-start}", title="t", score=70), 15, 60)
        self.assertIsNone(reason)
        self.assertEqual((clip["startRow"], clip["endRow"]), (self.rows[start]["id"], self.rows[end]["id"]))
        begin, finish = highlights.edges(self.rows, start, end)
        self.assertEqual((clip["startSeconds"], clip["endSeconds"]), (round(begin, 3), round(finish, 3)))
        refuse = lambda value: highlights.resolve(self.rows, self.window, dict(candidate=value, title="t", score=70), 15, 60)[1]
        self.assertEqual(refuse(f"{self.rows[start]['id']}+{len(self.rows)}"), "candidate is not one of those offered")
        self.assertEqual(refuse(f"{self.rows[start]['id']}+0"), "candidate is not one of those offered")
        self.assertEqual(refuse("12.5-40.0"), "candidate is not a candidate id")
        self.assertEqual(refuse(None), "candidate is not a candidate id")
        self.assertEqual(highlights.resolve(self.rows, (0, 5), dict(candidate=f"{self.rows[9]['id']}+3", title="t", score=70), 15, 60)[1],
                         "candidate is outside the part that was read")

    def test_no_wording_offers_a_moment_that_runs_into_an_excluded_interval_and_a_nomination_that_does_is_refused(self):
        gap = (self.rows[20]["start"]+1.0, self.rows[20]["end"]-1.0)                    # third-party music inside row 20
        hit = lambda start, end: highlights.crosses(*highlights.edges(self.rows, start, end), [gap])
        free = highlights.candidates(self.rows, self.window, 15, 60)
        kept = highlights.candidates(self.rows, self.window, 15, 60, excluded=[gap])
        self.assertTrue(any(hit(start, end) for start, ends in free.items() for end in ends))
        self.assertFalse(any(hit(start, end) for start, ends in kept.items() for end in ends))
        self.assertNotIn(20, kept)
        for start in range(len(self.rows)):
            allowed = highlights.end_range(self.rows, self.window, start, 15, 60, [gap])
            self.assertFalse(allowed and hit(start, allowed[1]), start)
        nomination = dict(startRow=self.rows[18]["id"], endRow=self.rows[22]["id"], title="t", score=70)
        self.assertIsNone(highlights.resolve(self.rows, self.window, nomination, 15, 60)[1])
        self.assertEqual(highlights.resolve(self.rows, self.window, nomination, 15, 60, excluded=[gap])[1], "runs into an excluded interval")
        with tempfile.TemporaryDirectory() as folder, Store(Path(folder)/"s.sqlite3") as store:
            answer = {"0": dict(highlights=[dict(nomination, reason="r", topic="music"), dict(startRow=self.rows[2]["id"], endRow=self.rows[5]["id"], title="u", reason="r", topic="talk", score=60)])}
            spans = highlights.windows(self.rows)
            saved = {str(i): answer["0"] if i == 0 else dict(highlights=[]) for i in range(len(spans))}
            result = highlights.build(self.source, highlights.replay(saved), store=store, excluded=[gap])
        self.assertEqual(result["limits"]["excluded"], [[round(gap[0], 3), round(gap[1], 3)]])
        self.assertEqual([item["reason"] for item in result["windows"][0]["refused"]], ["runs into an excluded interval"])
        self.assertTrue(all(not highlights.crosses(item["startSeconds"], item["endSeconds"], [gap]) for item in result["recommendations"]))
        for name in ("v2", "v3"):
            with patch.dict("os.environ", {"CLIPR_HIGHLIGHT_PROMPT": name}):
                with_gap = highlights.prompt(self.rows, self.window, 15, 60, 5, excluded=[gap])["text"]
                without = highlights.prompt(self.rows, self.window, 15, 60, 5)["text"]
            self.assertNotEqual(with_gap, without)
            self.assertTrue(with_gap.splitlines()[20].split("|")[-2] in ("-", "none"), with_gap.splitlines()[20])

    def test_an_ending_on_a_question_that_is_answered_at_once_is_not_offered_and_an_unpunctuated_stretch_stays_in_reach(self):
        sentences = [("Why does bread rise in the oven?", 8.0), ("Because the yeast makes gas that the dough traps.", 8.0),
                     ("That gas grows when it is heated.", 8.0), ("So the loaf swells until the crust sets.", 8.0)]*3
        rows = highlights.rows(transcript(sentences))
        found = highlights.candidates(rows, (0, len(rows)-1), 15, 60)
        asked = {row["index"] for row in rows if row["text"].endswith("?")}
        self.assertTrue(asked)
        self.assertFalse(asked & {end for ends in found.values() for end in ends})
        self.assertTrue(asked & {end for ends in highlights.candidates(rows, (0, len(rows)-1), 15, 60, open_question=0).values() for end in ends})
        bare = highlights.rows(transcript([(" ".join(["word"]*30), 19.0)]*6, gap=0.1))
        self.assertFalse(any(highlights.ends_sentence(row["text"].split()[-1]) for row in bare))
        reach = highlights.candidates(bare, (0, len(bare)-1), 15, 60)
        self.assertEqual({index for start, ends in reach.items() for index in range(start, max(ends)+1)}, set(range(len(bare))))

    def test_the_candidate_wording_shows_each_row_once_and_only_offered_endings(self):
        with patch.dict("os.environ", {"CLIPR_HIGHLIGHT_PROMPT": "v3"}):
            request = highlights.prompt(self.rows, self.window, 15, 60, 4)
        self.assertEqual(request["version"], highlights.PROMPT_VERSION_3)
        self.assertEqual(request["schema"]["properties"]["highlights"]["items"]["required"][0], "candidate")
        lines = request["text"].splitlines()
        self.assertEqual([line.split("|")[0] for line in lines], [row["id"] for row in self.rows])
        found = highlights.candidates(self.rows, self.window, 15, 60)
        for index, line in enumerate(lines):
            endings = line.split("|", 3)[2]
            self.assertEqual([index+int(part) for part in endings.split()] if endings != "-" else [], found.get(index, []))
        self.assertEqual(highlights.prompt(self.rows, self.window, 15, 60, 4)["version"], highlights.PROMPT_VERSION)

    def test_a_run_with_candidate_answers_recommends_only_offered_moments_and_reports_the_rest(self):
        found = highlights.candidates(self.rows, self.window, 15, 60)
        picks = [sorted(found)[2], sorted(found)[20], sorted(found)[35]]
        answer = dict(highlights=[dict(candidate=f"{self.rows[start]['id']}+{found[start][0]-start}", title=TOPICS[i]+" story", reason="r", topic=TOPICS[i], score=90-i)
                                  for i, start in enumerate(picks)]+[dict(candidate=f"{self.rows[5]['id']}+99", title="made up", reason="r", score=99)])
        with tempfile.TemporaryDirectory() as folder, patch.dict("os.environ", {"CLIPR_HIGHLIGHT_PROMPT": "v3"}), Store(Path(folder)/"s.sqlite3") as store:
            seen = []
            def call(request):
                seen.append(request["version"])
                return json.loads(json.dumps(answer)) if request["window"] == 0 else dict(highlights=[])
            result = highlights.build(self.source, call, count=3, store=store)
        self.assertEqual(set(seen), {highlights.PROMPT_VERSION_3})
        self.assertEqual(result["origin"]["prompt"], highlights.PROMPT_VERSION_3)
        self.assertEqual(sorted(item["startRow"] for item in result["recommendations"]), sorted(self.rows[start]["id"] for start in picks))
        self.assertEqual([(item["reason"], item["candidate"]) for item in result["windows"][0]["refused"]],
                         [("candidate is not one of those offered", f"{self.rows[5]['id']}+99")])
        validate(dict(highlights.to_plan(result), youtubeId="OHOpb2fS-cM"), result["source"]["durationSeconds"], 1, 180)


class RankTests(unittest.TestCase):
    def setUp(self):
        self.source = talk(40)
        self.rows = highlights.rows(self.source)
        self.duration = self.source["source"]["durationSeconds"]

    def clip(self, first, score, window=0, **extra):
        clip, reason = highlights.resolve(self.rows, (0, len(self.rows)-1), nominate(self.rows, first, 3, score, **extra), 15, 60)
        self.assertIsNone(reason)
        return dict(clip, window=window)

    def test_the_same_moment_from_two_windows_is_one_recommendation(self):
        chosen, duplicates = highlights.rank(self.rows, [self.clip(20, 70, 0), self.clip(21, 90, 1), self.clip(100, 60, 2)], 5, self.duration)
        self.assertEqual(len(chosen), 2)
        self.assertEqual(chosen[0]["score"], 90)
        self.assertEqual(chosen[0]["reportedBy"], [0, 1])
        self.assertEqual([item["reason"] for item in duplicates], ["overlaps a better nomination"])

    def test_the_same_topic_in_two_places_is_kept_once_and_the_better_one_stays(self):
        # Blocks 0 and 12 use the same subject words: the same topic an hour apart.
        early, late, other = self.clip(0, 60), self.clip(60, 85), self.clip(25, 70)
        chosen, duplicates = highlights.rank(self.rows, [early, late, other], 5, self.duration)
        self.assertEqual(sorted(item["startRow"] for item in chosen), sorted([late["startRow"], other["startRow"]]))
        self.assertTrue(duplicates[0]["reason"].startswith("same topic as"))

    def test_a_shared_topic_label_needs_shared_wording_to_count_as_a_repeat(self):
        # The first live run gave two different passages the label "constitutional law". A label alone decides nothing.
        labelled = highlights.rank(self.rows, [self.clip(5, 80, topic="Rate cuts"), self.clip(30, 70, topic="rate cuts")], 5, self.duration)
        self.assertEqual(len(labelled[0]), 2)
        one = dict(topic="rates", title="First", vector={"rate": 0.6, "bank": 0.8})
        some = dict(topic="rates", title="Second", vector={"rate": 0.3, "garden": 0.954})
        none = dict(topic="rates", title="Third", vector={"garden": 1.0})
        self.assertGreaterEqual(highlights.likeness(one, some), 0.45)
        self.assertLess(highlights.likeness(dict(one, topic="other"), some), 0.45)
        self.assertEqual(highlights.likeness(one, none), 0.0)

    def test_inflected_words_count_as_the_same_word(self):
        self.assertEqual(len({highlights.stem(word) for word in ("disqualified", "disqualifies", "disqualification", "disqualify")}), 1)
        self.assertEqual(highlights.stem("നദിയായ"), "നദിയായ")
        self.assertNotEqual(highlights.stem("states"), highlights.stem("statutes"))

    def test_the_length_aware_prompt_is_opt_in_and_changes_the_stage_key(self):
        import os
        from unittest.mock import patch
        window = (0, 30)
        usual = highlights.prompt(self.rows, window, 15, 60, 4)
        self.assertEqual(usual["version"], highlights.PROMPT_VERSION)
        with patch.dict(os.environ, {"CLIPR_HIGHLIGHT_PROMPT": "v2"}):
            aware = highlights.prompt(self.rows, window, 15, 60, 4)
        self.assertEqual(aware["version"], highlights.PROMPT_VERSION_2)
        first = aware["text"].splitlines()[0].split("|", 4)
        self.assertEqual(first[0], self.rows[0]["id"])
        self.assertEqual(float(first[2]), round(self.rows[0]["end"]-self.rows[0]["start"]))
        self.assertIn("thrown away", aware["system"])
        self.assertNotIn("thrown away", usual["system"])
        # The range shown for each row is exactly what the resolver accepts: every end inside it, none outside.
        at = {row["id"]: row["index"] for row in self.rows}
        shown = 0
        for line in aware["text"].splitlines():
            start, _, _, allowed, _ = line.split("|", 4)
            inside = [] if allowed == "none" else list(range(at[allowed.split("-")[0]], at[allowed.split("-")[1]]+1))
            shown += bool(inside)
            for end in range(at[start], window[1]+1):
                clip, reason = highlights.resolve(self.rows, window, dict(startRow=start, endRow=self.rows[end]["id"], title="t", score=50), 15, 60)
                self.assertEqual(clip is not None, end in inside, (start, end, reason))
        self.assertGreater(shown, 0)
        self.assertEqual(len(aware["text"].splitlines()), len(usual["text"].splitlines()))

    def test_the_reservation_stays_above_what_english_was_charged_and_is_cautious_elsewhere(self):
        # Measured on the first live run: (bytes of rows reserved before, input tokens charged).
        for size, charged in ((36183, 11662), (36023, 10411), (34141, 9872), (34727, 10511), (25986, 7982)):
            estimate = highlights.reserve_estimate("a"*size)
            self.assertGreater(estimate, charged)
            self.assertLess(estimate, size*0.45)
        malayalam = "നദി"*1000
        self.assertGreaterEqual(highlights.reserve_estimate(malayalam), len(malayalam.encode()))

    def test_identifier_heavy_wordings_reserve_more_and_stay_above_what_the_range_wording_was_charged(self):
        # Measured on the second live run, range wording: (bytes of the request, input tokens charged).
        for size, charged in ((40329, 15798), (39346, 13733), (37387, 13114), (38361, 14129), (28941, 10924)):
            plain, ranged, listed = (highlights.reserve_estimate("a"*size, version) for version in
                                     (highlights.PROMPT_VERSION, highlights.PROMPT_VERSION_2, highlights.PROMPT_VERSION_3))
            self.assertGreater(ranged, charged*1.1)
            self.assertTrue(plain < ranged < listed)
        self.assertEqual(highlights.reserve_estimate("a"*1000, "a wording nobody measured"), highlights.reserve_estimate("a"*1000, highlights.PROMPT_VERSION_3))

    def test_equal_scores_are_ordered_by_standing_in_their_own_window(self):
        first, second = dict(self.clip(5, 80, 0), windowRank=3), dict(self.clip(60, 80, 1), windowRank=1)
        chosen, _ = highlights.rank(self.rows, [first, second, self.clip(25, 70, 2)], 1, self.duration)
        self.assertEqual(chosen[0]["startRow"], second["startRow"])

    def test_the_requested_number_is_respected_and_ranks_are_global(self):
        pool = [self.clip(5*i, 50+i, i // 4) for i in range(1, 12)]
        chosen, _ = highlights.rank(self.rows, pool, 4, self.duration)
        self.assertEqual([item["rank"] for item in chosen], [1, 2, 3, 4])
        self.assertEqual(chosen[0]["score"], 61)
        self.assertEqual(len({item["startRow"] for item in chosen}), 4)


class BuildTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.source = talk(40)
        self.rows = highlights.rows(self.source)
        env = patch.dict("os.environ", {"CLIPR_HIGHLIGHT_WINDOW_SECONDS": "600", "CLIPR_HIGHLIGHT_OVERLAP_SECONDS": "60",
                                        "CLIPR_STATE_DIR": str(self.root)})
        env.start()
        self.addCleanup(env.stop)
        self.spans = highlights.windows(self.rows)
        self.store = Store(self.root/"stages.sqlite3")
        self.addCleanup(self.store.close)

    def answers(self):
        """Two valid nominations in every window, 12 rows apart so their topics differ."""
        name = lambda at: self.rows[at]["text"].split()[5].title()+" explained"
        return {index: dict(highlights=[nominate(self.rows, first+2, 3, 60+index, name(first+2)),
                                        nominate(self.rows, first+14, 3, 50+index, name(first+14))])
                for index, (first, last) in enumerate(self.spans)}

    def run_once(self, caller, **options):
        return highlights.build(self.source, caller, store=self.store, model_id="saved-answers", **options)

    def test_a_window_that_used_its_attempts_is_only_sent_again_when_a_run_is_told_to_and_nothing_else_is_repeated(self):
        """LFA-013. Saved answers and simulated provider failures: no model."""
        answers = self.answers()
        broken = Counting({**answers, 1: ValueError("Provider request failed (503)")})
        first = self.run_once(broken, attempts=2)
        self.assertEqual(broken.asked, list(range(len(self.spans))))
        self.assertEqual((first["complete"], first["requests"]["failed"], first["windows"][1]["state"]), (False, 1, "failed"))
        second = self.run_once(broken, attempts=2)                   # the one further attempt a later run is allowed
        self.assertEqual(broken.asked[len(self.spans):], [1])
        self.assertEqual(second["requests"]["reused"], len(self.spans)-1)
        healthy = Counting(answers)
        third = self.run_once(healthy, attempts=2)                   # used up: left unread, reported, nothing sent
        self.assertEqual(healthy.asked, [])
        self.assertEqual((third["windows"][1]["state"], third["requests"]["abandoned"], third["requests"]["retried"]), ("abandoned", 1, 0))
        self.assertFalse(third["complete"])
        self.assertEqual(third["coverage"]["unread"], [[self.rows[self.spans[0][1]]["end"], self.rows[self.spans[2][0]]["start"]]]
                         if self.rows[self.spans[0][1]]["end"] < self.rows[self.spans[2][0]]["start"] else third["coverage"]["unread"])
        capped = self.run_once(healthy, attempts=2, retry_failed=True, max_requests=0)      # authorised, but no request budget
        self.assertEqual(healthy.asked, [])
        self.assertEqual((capped["requests"]["waiting"], capped["requests"]["retried"]), (1, 1))
        from engine.routing import Deferred as Wait
        waiting = Counting({**answers, 1: Wait("Minute request or token budget reached", 123.0)})
        deferred = self.run_once(waiting, attempts=2)                # the quota ledger says wait: not a failure, not an attempt
        self.assertEqual((waiting.asked, deferred["deferredUntil"], deferred["requests"]["waiting"]), ([1], 123.0, 1))
        self.assertEqual(self.store.get(first["windows"][1]["key"])["attempts"], 0)
        done = self.run_once(healthy, attempts=2)                    # reopened once already: an ordinary run now finishes it
        self.assertEqual(healthy.asked, [1])
        self.assertTrue(done["complete"])
        self.assertEqual((done["requests"]["made"], done["requests"]["reused"]), (1, len(self.spans)-1))
        self.assertEqual(self.store.get(first["windows"][1]["key"])["retries"], 1)
        again = self.run_once(healthy, attempts=2, retry_failed=True)                       # nothing failed: nothing is sent
        self.assertEqual(healthy.asked, [1])
        self.assertEqual((again["requests"]["made"], again["requests"]["retried"]), (0, 0))

    def test_a_window_another_process_is_reading_is_not_sent_twice_by_a_retry(self):
        caller = Counting(self.answers())
        keys = self.store.declare("other-run", [dict(source=highlights.fingerprint(self.rows), kind="highlight-window",
                                                     settings=dict(version=highlights.VERSION, prompt=highlights.prompt_version(), model="saved-answers", minimum=15,
                                                                   maximum=60, perWindow=highlights.settings()["perWindow"], guidance=""),
                                                     span=[self.rows[first]["id"], self.rows[last]["id"]]) for first, last in self.spans])
        with Store(self.root/"stages.sqlite3") as other:
            self.assertEqual(other.claim(keys[0], "other-run"), "claimed")
            result = self.run_once(caller, retry_failed=True)
            self.assertNotIn(0, caller.asked)
            self.assertEqual(result["windows"][0]["state"], "busy")
            self.assertEqual(result["requests"]["retried"], 0)

    def test_recommendations_draw_on_the_whole_source_and_fit_the_limits(self):
        caller = Counting(self.answers())
        result = self.run_once(caller, count=5)
        self.assertTrue(result["complete"])
        self.assertEqual(caller.asked, list(range(len(self.spans))))
        self.assertEqual(result["coverage"]["unread"], [])
        self.assertEqual(len(result["recommendations"]), 5)
        self.assertGreater(result["coverage"]["nominatedByThird"][2], 0)
        self.assertGreater(result["coverage"]["recommendedByThird"][2], 0)
        starts = {row["start"] for row in self.rows}
        for item in result["recommendations"]:
            self.assertTrue(15 <= item["durationSeconds"] <= 60)
            first = next(row for row in self.rows if row["id"] == item["startRow"])
            last = next(row for row in self.rows if row["id"] == item["endRow"])
            self.assertTrue(first["start"]-0.151 <= item["startSeconds"] <= first["start"])
            self.assertTrue(last["end"] <= item["endSeconds"] <= last["end"]+0.251)
            self.assertIn(first["start"], starts)
        self.assertIsNone(result["shortfall"])
        plan = highlights.to_plan(result)
        self.assertEqual(len(validate(plan, self.source["source"]["durationSeconds"], 15, 60)), 5)

    def test_a_finished_run_is_reused_and_a_changed_limit_is_a_new_question(self):
        self.run_once(Counting(self.answers()))
        again = Counting(self.answers())
        result = self.run_once(again)
        self.assertEqual(again.asked, [])
        self.assertEqual(result["requests"], dict(made=0, reused=len(self.spans), waiting=0, failed=0, abandoned=0, retried=0))
        changed = Counting(self.answers())
        self.run_once(changed, maximum=45)
        self.assertEqual(len(changed.asked), len(self.spans))

    def test_a_failed_window_is_reported_and_only_it_is_asked_again(self):
        answers = self.answers()
        broken = dict(answers)
        broken[2] = ValueError("provider unavailable")
        first = Counting(broken)
        result = self.run_once(first)
        self.assertFalse(result["complete"])
        window = result["windows"][2]
        self.assertEqual(window["state"], "failed")
        self.assertIn("provider unavailable", window["detail"])
        self.assertEqual(len(result["coverage"]["unread"]), 1)
        a, b = self.spans[2]
        self.assertGreaterEqual(result["coverage"]["unread"][0][0], self.rows[a]["start"])
        self.assertLessEqual(result["coverage"]["unread"][0][1], self.rows[b]["end"])
        second = Counting(answers)
        result = self.run_once(second)
        self.assertEqual(second.asked, [2])
        self.assertTrue(result["complete"])

    def test_a_malformed_answer_fails_its_window_without_stopping_the_others(self):
        answers = self.answers()
        answers[1] = dict(clips=[])
        result = self.run_once(Counting(answers))
        self.assertEqual([entry["state"] for entry in result["windows"]].count("failed"), 1)
        self.assertGreater(len(result["recommendations"]), 0)

    def test_a_request_budget_leaves_the_rest_for_a_later_run(self):
        first = Counting(self.answers())
        result = self.run_once(first, max_requests=2)
        self.assertEqual(first.asked, [0, 1])
        self.assertEqual(result["requests"]["waiting"], len(self.spans)-2)
        self.assertFalse(result["complete"])
        second = Counting(self.answers())
        result = self.run_once(second)
        self.assertEqual(second.asked, list(range(2, len(self.spans))))
        self.assertTrue(result["complete"])

    def test_a_deferral_stops_the_run_keeps_what_is_done_and_counts_no_failure(self):
        answers = self.answers()
        answers[1] = Deferred("Minute request or token budget reached", 123.0)
        first = Counting(answers)
        result = self.run_once(first)
        self.assertEqual(first.asked, [0, 1])
        self.assertEqual([entry["state"] for entry in result["windows"]][:3], ["read", "waiting", "waiting"])
        self.assertEqual(result["deferredUntil"], 123.0)
        self.assertEqual(result["requests"]["made"], 1)
        self.assertEqual(self.store.get(result["windows"][1]["key"])["attempts"], 0)
        second = Counting(self.answers())
        self.assertTrue(self.run_once(second)["complete"])
        self.assertEqual(second.asked, list(range(1, len(self.spans))))

    def test_a_shortfall_names_its_causes(self):
        answers = {index: dict(highlights=[]) for index in range(len(self.spans))}
        first = self.spans[0][0]
        answers[0] = dict(highlights=[nominate(self.rows, first+2, 3), nominate(self.rows, first+10, 9), dict(startRow="x", endRow="y", title="Bad", score=1)])
        result = self.run_once(Counting(answers), count=5)
        self.assertEqual(result["shortfall"]["returned"], 1)
        causes = " ".join(result["shortfall"]["causes"])
        self.assertIn("longer than 60 s", causes)
        self.assertIn("not a row id", causes)

    def test_bad_arguments_and_an_empty_transcript(self):
        with self.assertRaises(ValueError):
            self.run_once(Counting({}), count=0)
        with self.assertRaises(ValueError):
            highlights.build(dict(version="other"), Counting({}), store=self.store)
        empty = dict(version="transcript-v1", source=dict(durationSeconds=60.0), segments=[])
        result = highlights.build(empty, Counting({}), store=self.store)
        self.assertEqual(result["recommendations"], [])

    def test_the_provider_caller_reserves_and_records_every_request(self):
        router = Router()
        self.addCleanup(router.db.close)
        router.db.execute("INSERT INTO models VALUES('models/primary','Gemini 3.1 Flash Lite',1,'[]')")
        router.record("models/primary", "json", True, {})
        answer = self.answers()[0]
        reply = Mock(text=json.dumps(answer), usage_metadata=Mock(prompt_token_count=900, candidates_token_count=80, total_token_count=980))
        with patch("engine.routing.client") as client:
            api = client.return_value.__enter__.return_value
            api.models.generate_content.return_value = reply
            caller = highlights.provider()
            self.assertEqual(router.db.execute("SELECT COUNT(*) FROM calls").fetchone()[0], 0)      # making the caller sends nothing
            result = self.run_once(caller, max_requests=1)
        self.assertEqual(api.models.generate_content.call_count, 1)
        sent = api.models.generate_content.call_args.kwargs
        self.assertTrue(sent["contents"].startswith(self.rows[0]["id"]+"|"))
        self.assertEqual(sent["config"]["response_json_schema"], highlights.SCHEMA)
        row = router.db.execute("SELECT status,input,output FROM calls").fetchall()
        self.assertEqual([tuple(item) for item in row], [("response", 900, 80)])
        self.assertEqual(result["windows"][0]["usage"]["input"], 900)
        self.assertEqual(result["requests"]["made"], 1)


if __name__ == "__main__":
    unittest.main()
