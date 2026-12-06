import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import evidence_coverage as coverage
from engine import shot_index

VIDEO = "video"


def index(cuts, seconds=60.0, video=VIDEO, revision=None, dark=(), grades=None):
    """A shot index with cuts at the given times, built by the real detector."""
    rate, count = 25, round(seconds*25)
    scores = [0.002]*count
    scores[0] = 0.0
    for moment in cuts:
        scores[round(moment*rate)] = (grades or {}).get(moment, 0.6)
    luma = [90.0]*count
    for start, end in dark:
        luma[round(start*rate):round(end*rate)] = [10.0]*(round(end*rate)-round(start*rate))
    measured = dict(pts=[round(item*1000/rate) for item in range(count)], scores=scores, luma=luma,
                    lagPts=[item*500 for item in range(round(seconds*2))], lagScores=[0.01]*round(seconds*2))
    source = dict(sha256="a"*64, bytes=1, videoId=video, revision=revision, label="test",
                  stream=dict(containerSeconds=seconds))
    return dict(version=shot_index.VERSION, source=source, settings=shot_index.SETTINGS,
                settingsDigest=shot_index.settings_digest(shot_index.SETTINGS),
                **shot_index.detect(measured, "1/1000", shot_index.SETTINGS))


def seen(start, end, modality="picture", timing="approximate", origin="model", video=VIDEO):
    return dict(id=f"o-{start}-{end}-{modality}", startSeconds=start, endSeconds=end, kind="action", modality=modality,
                description="x", timing=timing, videoId=video, sourceVersion=None, origin=origin)


def report(observations=(), clips=(), seconds=60.0, video=VIDEO, **extra):
    return dict(videoId=video, sourceDurationSeconds=seconds, sourceVersion=None, timedObservations=list(observations),
                clips=[dict(startSeconds=a, endSeconds=b) for a, b in clips], **extra)


def classes(result):
    return [row["classification"] for row in result["shots"]]


SIX = [10.0, 20.0, 30.0, 40.0, 50.0]  # six shots of ten seconds


class ClassificationTests(unittest.TestCase):
    def test_visual_rank_reserves_quiet_tail_and_keeps_exact_shot_edges(self):
        result = coverage.build(index(SIX), report())
        baseline = coverage.targets(result, 2)
        ranked = coverage.targets(result, 2, visual=([32.000123, 53.000123], [1.0, 0.0], [1.0, 0.0]))
        last = ranked["windows"][-1]
        self.assertEqual((last["startSeconds"], last["endSeconds"]), (40, 60))
        self.assertEqual(last["visualSignals"]["motion"], 0)
        self.assertIn("reserved-late-coverage", last["reasons"])
        self.assertNotIn("visualSignals", baseline["windows"][0])

    def test_each_class_and_the_per_shot_record(self):
        result = coverage.build(index(SIX), report([
            seen(10, 20), seen(20.5, 24.25), seen(30, 40, timing="uncertain"), seen(40, 50, origin="local-media-review"),
            seen(12, 18, modality="speech")], clips=[(50, 60)]))
        self.assertEqual(classes(result), ["no-reported-evidence", "covered-by-reported-evidence", "partially-covered",
                                           "uncertain-or-disputed", "independently-corroborated", "no-reported-evidence"])
        row = result["shots"][1]
        self.assertEqual((row["startSeconds"], row["endSeconds"], row["boundaryConfidence"]), (10.0, 20.0, "high"))
        self.assertEqual((row["modalities"], row["provenance"], row["timing"]),
                         (["picture", "speech"], ["model:observation"], ["approximate"]))
        self.assertEqual((row["overlapSeconds"], len(row["observationIds"])), (10.0, 2))
        self.assertEqual(result["shots"][2]["overlapSeconds"], 3.75)
        self.assertEqual(result["shots"][3]["reasons"], ["uncertain-timing"])
        self.assertEqual(result["summary"]["reportedSecondsByModality"], dict(picture=33.75, speech=6.0, sound=0))

    def test_candidate_inclusion_alone_is_not_coverage(self):
        result = coverage.build(index(SIX), report(clips=[(0, 60)], directorTimeline=dict(clips=[dict(startSeconds=0, endSeconds=30)])))
        self.assertEqual(set(classes(result)), {"no-reported-evidence"})
        self.assertEqual([row["inCandidate"] for row in result["shots"]], [10.0]*6)
        self.assertEqual([row["inSelected"] for row in result["shots"]], [10.0]*3+[0.0]*3)
        self.assertEqual(result["summary"]["candidateSeconds"], 60.0)

    def test_a_description_attached_to_a_whole_candidate_is_uncertain(self):
        source = report(clips=[(10, 20)])
        source["clips"][0]["multimodalEvidence"] = dict(visual="A hiker walks", speech="", audioEvent="Wind")
        result = coverage.build(index(SIX), source)
        self.assertEqual(classes(result)[1], "uncertain-or-disputed")
        self.assertEqual(result["shots"][1]["reasons"], ["candidate-level-claim"])
        self.assertEqual(result["shots"][1]["modalities"], ["picture", "sound"])
        self.assertEqual(result["summary"]["independentObservations"], 0)

    def test_an_observation_across_many_shots_supports_none_of_them(self):
        result = coverage.build(index(SIX), report([seen(5, 35)]))
        self.assertEqual(classes(result)[:4], ["uncertain-or-disputed"]*4)
        self.assertEqual(result["gaps"]["broadObservations"][0]["shots"], 4)
        loose = coverage.build(index(SIX), report([seen(5, 35)]), dict(broadObservationShots=9))
        self.assertEqual(classes(loose)[:4], ["partially-covered", "covered-by-reported-evidence",
                                              "covered-by-reported-evidence", "partially-covered"])


class DisputeTests(unittest.TestCase):
    def test_rejected_claims_are_kept_exactly_and_never_moved(self):
        source = report(seconds=115.897, attempts=[dict(
            rejectionReasons=["Clip 143.5–115.897 s: starts after it ends", "Clip 22.5–27.25 s: unsupported", "No hook"],
            timedObservationDiagnostics=dict(issues=[dict(row=2, reason="outside-source")]),
            observationReplay=dict(payload=dict(rows=[dict(startSeconds=0, endSeconds=5), dict(startSeconds=144, endSeconds=155)])))])
        result = coverage.build(index([20.0, 30.0], seconds=115.897), source)
        claims = [(item["startSeconds"], item["endSeconds"], item["reason"], item["clockDigitsFit"]) for item in result["disputedClaims"]]
        self.assertEqual(claims, [(143.5, 115.897, "rejected-candidate", True), (22.5, 27.25, "rejected-candidate", False),
                                  (144, 155, "rejected-observation:outside-source", True)])
        self.assertEqual(classes(result), ["no-reported-evidence", "uncertain-or-disputed", "no-reported-evidence"])
        self.assertEqual(result["shots"][1]["reasons"], ["rejected-candidate"])
        self.assertEqual(len(result["gaps"]["disputedOutsideSource"]), 2)

    def test_a_time_that_also_reads_as_clock_digits_is_labelled_not_changed(self):
        source = report([seen(103, 110)], clips=[(125, 136)], seconds=180.0)
        result = coverage.build(index([100.0, 120.0], seconds=180.0), source)
        self.assertEqual(classes(result), ["no-reported-evidence", "uncertain-or-disputed", "uncertain-or-disputed"])
        self.assertEqual(result["shots"][1]["reasons"], ["ambiguous-clock-digits"])
        self.assertEqual(result["shots"][2]["reasons"], ["ambiguous-clock-digits-candidate"])
        self.assertEqual((result["observations"][0]["startSeconds"], result["candidates"]), (103, [(125, 136)]))
        plain = coverage.build(index([100.0, 120.0], seconds=180.0), source, dict(ambiguousClockIsUncertain=False))
        self.assertEqual(classes(plain), ["no-reported-evidence", "partially-covered", "no-reported-evidence"])

    def test_an_invalid_saved_observation_is_disputed_not_repaired(self):
        result = coverage.build(index(SIX), report([seen(50, 70), seen(10, 20, video="other")]))
        self.assertEqual(result["observations"], [])
        self.assertEqual([item["reason"] for item in result["disputedClaims"]], ["invalid-saved-observation"]*2)
        self.assertEqual(result["disputedClaims"][0]["endSeconds"], 70)


class CompatibilityTests(unittest.TestCase):
    def test_incompatible_inputs_are_rejected_with_every_reason(self):
        good = index(SIX)
        for change, reason in ((dict(video="other"), "source-mismatch"), (dict(seconds=61.0), "duration-mismatch")):
            with self.assertRaisesRegex(ValueError, reason):
                coverage.build(good, report(**change))
        with self.assertRaisesRegex(ValueError, "revision-mismatch"):
            coverage.build(index(SIX, revision="etag-2"), report())
        partial = dict(good, summary=dict(good["summary"], complete=False))
        with self.assertRaisesRegex(ValueError, "shot-index-incomplete-or-unsupported"):
            coverage.build(partial, report())
        with self.assertRaisesRegex(ValueError, "shot-index-incomplete-or-unsupported"):
            coverage.build(dict(good, version="shot-index-v0"), report())
        with self.assertRaisesRegex(ValueError, "no source"):
            coverage.build(good, dict(clips=[]))
        self.assertEqual(coverage.build(good, report(seconds=60.4))["durationSeconds"], 60.4)

    def test_output_is_deterministic_and_inputs_are_untouched(self):
        shots, source = index([7.32, 20.0, 41.68]), report([seen(7.32, 19.96), seen(41.5, 59.125)], clips=[(3.25, 30.5)])
        before = copy.deepcopy((shots, source))
        first = coverage.build(shots, source)
        self.assertEqual(json.dumps(first, sort_keys=True), json.dumps(coverage.build(shots, source), sort_keys=True))
        self.assertEqual((shots, source), before)
        self.assertEqual((first["shots"][1]["startSeconds"], first["shots"][1]["overlapSeconds"]), (7.32, 12.64))
        self.assertEqual(first["shots"][3]["overlapSeconds"], 17.445)

    def test_fingerprints_follow_the_index_the_evidence_and_the_settings(self):
        base = coverage.build(index(SIX), report([seen(10, 20)]))["fingerprints"]
        moved = coverage.build(index([10.0, 20.0, 30.0, 40.0, 50.04]), report([seen(10, 20)]))["fingerprints"]
        told = coverage.build(index(SIX), report([seen(10, 21)]))["fingerprints"]
        tuned = coverage.build(index(SIX), report([seen(10, 20)]), dict(coveredFraction=0.7))["fingerprints"]
        other = dict(index(SIX), settingsDigest="changed")
        self.assertEqual((moved["shotIndex"], moved["evidence"]), (base["shotIndex"], base["evidence"]))  # same file identity
        self.assertNotEqual(coverage.build(other, report([seen(10, 20)]))["fingerprints"]["shotIndex"], base["shotIndex"])
        self.assertNotEqual(told["evidence"], base["evidence"])
        self.assertNotEqual(tuned["settings"], base["settings"])


class GapTests(unittest.TestCase):
    def test_gaps_sections_and_intervals_outside_candidates(self):
        result = coverage.build(index([10.0, 20.0, 30.0, 40.0, 50.0, 51.0]), report([seen(0, 10), seen(10, 20)], clips=[(5, 25)]))
        gaps = result["gaps"]
        self.assertEqual([(item["startSeconds"], item["endSeconds"], item["classification"]) for item in gaps["intervals"]],
                         [(20.0, 60.0, "no-reported-evidence")])
        self.assertEqual([(item["section"], item["coveredShare"], item["insufficient"]) for item in gaps["sections"]],
                         [("opening", 1.0, False), ("middle", 0.0, True), ("closing", 0.0, True)])
        self.assertEqual(gaps["outsideCandidates"], [dict(startSeconds=0.0, endSeconds=5), dict(startSeconds=25, endSeconds=60.0)])
        self.assertEqual(gaps["shortUncovered"], [5])


class TargetTests(unittest.TestCase):
    def test_targets_respect_the_budget_explain_themselves_and_reach_the_end(self):
        cuts = [float(item) for item in range(10, 120, 10)]
        result = coverage.build(index(cuts, seconds=120.0), report([seen(0, 10)], seconds=120.0))
        chosen = result["targets"]
        self.assertEqual((len(chosen["windows"]), chosen["totalSeconds"]), (5, 90.0))
        self.assertLessEqual(chosen["totalSeconds"], result["settings"]["budgetSeconds"])
        self.assertEqual({item["section"] for item in chosen["windows"]}, {"opening", "middle", "closing"})
        self.assertEqual(chosen["windows"][-1]["endSeconds"], 120.0)
        for earlier, later in zip(chosen["windows"], chosen["windows"][1:]):
            self.assertLessEqual(earlier["endSeconds"], later["startSeconds"])
        self.assertTrue(all(item["reasons"][0] == "no-reported-evidence" and len(item["reasons"]) >= 4 for item in chosen["windows"]))
        tight = coverage.targets(result, budget_targets=1, budget_seconds=20.0)["windows"]
        self.assertEqual([(item["startSeconds"], item["section"]) for item in tight], [(70.0, "closing")])
        self.assertEqual(coverage.targets(result, budget_targets=0)["windows"], [])

    def test_a_long_shot_becomes_consecutive_windows_and_black_is_skipped(self):
        result = coverage.build(index([50.0], dark=[(50.0, 60.0)]), report())
        windows = [(item["startSeconds"], item["endSeconds"]) for item in coverage.targets(result, 9, 600.0)["windows"]]
        self.assertEqual(windows, [(0.0, 20.0), (20.0, 40.0), (40.0, 50.0)])
        self.assertIn("inside-a-long-shot", coverage.targets(result, 9, 600.0)["windows"][1]["reasons"])

    def test_a_strong_cut_or_a_gap_never_names_a_payoff(self):
        strong = coverage.build(index(SIX, grades={50.0: 0.99}), report())
        weak = coverage.build(index(SIX, grades={50.0: 0.31}), report())
        self.assertEqual(strong["targets"], weak["targets"])
        self.assertNotIn("payoff", json.dumps(strong).lower())


class CacheTests(unittest.TestCase):
    def test_reuse_invalidation_and_a_file_of_its_own(self):
        with tempfile.TemporaryDirectory() as state, patch.dict("os.environ", {"CLIPR_STATE_DIR": state}):
            shots, source = index(SIX), report([seen(10, 20)])
            first = coverage.load(shots, source)
            self.assertEqual(first["cache"], dict(status="miss", reason="no-map"))
            with patch.object(coverage, "build", side_effect=AssertionError("rebuilt")):
                again = coverage.load(shots, source)
            self.assertEqual(again["cache"], dict(status="hit", reason="compatible-map"))
            self.assertEqual(again["shots"], first["shots"])
            self.assertEqual(coverage.load(shots, report([seen(10, 21)]))["cache"]["reason"], "inputs-changed")
            self.assertEqual(coverage.load(shots, source, dict(budgetTargets=2))["cache"]["reason"], "inputs-changed")
            self.assertEqual(coverage.load(dict(shots, settingsDigest="new"), source)["cache"]["reason"], "inputs-changed")
            self.assertEqual(coverage.load(shots, source, refresh=True)["cache"]["reason"], "refresh-requested")
            with self.assertRaisesRegex(ValueError, "source-mismatch"):
                coverage.load(shots, report(video="other"))
            self.assertEqual(sorted(path.name for path in Path(state).iterdir()), ["evidence-coverage.sqlite3"])


if __name__ == "__main__":
    unittest.main()
