import copy
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from engine import caption_placement as placement
from engine.caption_styles import PLACEMENTS, POSITIONS, TEMPLATES, header, settings
from engine.media import caption_lines, probe, render
from engine.timeline import validate

try:
    from fastapi.testclient import TestClient
    from studio.api import app
except ImportError:
    TestClient = None

WIDTH, HEIGHT = placement.ANALYSIS


def picture(busy_rows=(), value=2.0):
    """One importance map: flat, with busy rows given as (top, bottom) in output pixels. 2.0 is detail plus movement."""
    result = np.zeros((HEIGHT, WIDTH), dtype=np.float32)
    for top, bottom in busy_rows:
        result[int(top*HEIGHT/1920):int(bottom*HEIGHT/1920)] = value
    return result


def cues(count=3, length=4.0, text="A caption of ordinary length"):
    return [dict(start=index*length, end=(index+1)*length, text=text) for index in range(count)]


def decide(maps, captions=None, template="karaoke", faces=None):
    captions = captions or cues(len(maps))
    times = [index*4.0+1 for index in range(len(maps))]
    return placement.choose(captions, settings({"template": template, "position": "auto"}), maps,
                            faces or [[] for _ in maps], times)


class StyleTests(unittest.TestCase):
    def test_automatic_is_a_valid_position_and_named_positions_are_unchanged(self):
        self.assertEqual(settings({"template": "bold", "position": "auto"})["position"], "auto")
        with self.assertRaises(ValueError):
            settings({"position": "lower-edge"})  # only automatic placement may use the finer positions
        self.assertEqual(header(settings({"template": "bold", "position": "auto"})), header(settings({"template": "bold"})))
        self.assertEqual({name: PLACEMENTS[name] for name in POSITIONS}, POSITIONS)
        validate({"version": 2, "clips": [dict(title="t", startSeconds=0, endSeconds=5, captions=cues(1),
                                              captionAppearance={"template": "minimal", "position": "auto"})]}, 10, 1, 180)

    def test_a_placed_cue_keeps_its_words_and_times_and_only_gains_a_position(self):
        cue = {"start": 1, "end": 3, "text": "Two words", "words": [
            {"start": 1.0, "end": 1.8, "text": "Two", "timing": "audio-aligned"},
            {"start": 2.0, "end": 2.9, "text": "words", "timing": "audio-aligned"}]}
        for template in TEMPLATES:
            style = settings({"template": template, "position": "auto"})
            plain, placed = list(caption_lines(cue, style)), list(caption_lines(cue, style, "upper-edge"))
            self.assertEqual(len(plain), len(placed))
            for before, after in zip(plain, placed):
                self.assertIn(",Clipr,,0,0,0,,", before)
                self.assertEqual(after, before.replace(",Clipr,,0,0,0,,", ",Clipr,,0,0,150,,{\\an8}"))
        self.assertIn(",0,0,220,,{\\an2}", next(caption_lines(cue, settings(None), "lower-edge")))
        overlay = dict(cue, textMode="overlay")
        self.assertEqual(list(caption_lines(overlay, settings(None), "lower-edge")), list(caption_lines(overlay, settings(None))))


class ChoiceTests(unittest.TestCase):
    def test_a_flat_picture_keeps_the_template_position_with_low_confidence(self):
        for template, expected in (("karaoke", "lower"), ("bold", "middle")):
            chosen, base = decide([picture()]*3, template=template)
            self.assertEqual([item["position"] for item in chosen], [expected]*3)
            self.assertEqual((base["position"], base["confidence"], chosen[0]["confidence"]), (expected, "low", "low"))
        # A template position that touches a little picture gives way to one with nothing under it at all.
        chosen, base = decide([picture([(1150, 1250)], 0.01)]*3, template="bold")
        self.assertLess(chosen[0]["costs"]["middle"], placement.INDIFFERENT)
        self.assertEqual((base["position"], base["confidence"]), ("lower", "measured"))

    def test_busy_picture_under_the_lower_area_moves_the_whole_clip_once(self):
        chosen, base = decide([picture([(1100, 1920)])]*3)
        self.assertEqual([item["position"] for item in chosen], ["upper"]*3)
        self.assertEqual((base["position"], base["confidence"], base["obstructed"]), ("upper", "measured", False))
        self.assertTrue(decide([picture([(0, 1920)])]*3)[1]["obstructed"])  # nowhere is clear, and the result says so
        self.assertGreater(chosen[0]["costs"]["lower"], 0.9)
        self.assertEqual(chosen[0]["costs"]["upper"], 0.0)

    def test_the_lower_area_is_kept_unless_another_position_is_clearly_better(self):
        slightly = picture([(1100, 1920)], 0.08)
        slightly[:int(1100*HEIGHT/1920)] = 0.06  # elsewhere is a quarter less busy: not worth leaving for
        chosen, base = decide([slightly]*3)
        self.assertEqual((base["position"], base["confidence"]), ("lower", "measured"))
        self.assertLess(base["costs"]["upper"]-placement.PRIOR["upper"], base["costs"]["lower"])
        self.assertNotEqual(decide([picture([(1300, 1640)], 0.5)]*3)[1]["position"], "lower")

    def test_only_an_obstructed_cue_leaves_the_clip_position_and_neighbours_move_together(self):
        usual, other = picture([(0, 1300)]), picture([(600, 1920)])  # only the lower area is free, then only the top
        chosen, base = decide([usual, usual, usual, other, other, usual, usual, usual], cues(8))
        self.assertEqual(base["position"], "lower")
        self.assertEqual([item["position"] for item in chosen], ["lower"]*3+["upper"]*2+["lower"]*3)
        mild = picture([(600, 1920)], 0.16)  # under the obstruction threshold: the cue stays
        self.assertEqual({item["position"] for item in decide([usual]*7+[mild], cues(8))[0]}, {"lower"})

    def test_a_face_under_the_caption_counts_and_overlays_are_left_alone(self):
        box = placement.anchored(200, 880, 200, "lower")
        face = (box[0]*WIDTH/1080+20, box[1]*HEIGHT/1920, 60.0, 50.0)
        self.assertEqual(placement.cost([picture()], [[]], box), 0.0)
        self.assertGreater(placement.cost([picture()], [[face]], box), 0.3)
        chosen, _ = decide([picture()]*3, faces=[[face]]*3)
        self.assertNotEqual(chosen[0]["position"], "lower")
        above = (box[0], box[1]-120, box[2], box[1]-40)  # a caption over the hair of that face, not touching the face itself
        self.assertGreater(placement.cost([picture()], [[(face[0], face[1]+10, 60.0, 50.0)]], above), 0.1)
        beside = (0, box[1], box[0]-200, box[3])
        self.assertEqual(placement.cost([picture()], [[(face[0]+100, face[1], 60.0, 50.0)]], beside), 0.0)
        captions = cues(3)
        captions[1]["textMode"] = "overlay"
        chosen, _ = decide([picture([(1100, 1920)])]*3, captions)
        self.assertIsNone(chosen[1])
        self.assertEqual(decide([picture()]*2, [dict(cue, textMode="overlay") for cue in cues(2)]), ([None, None], None))

    def test_positions_that_are_not_allowed_are_never_chosen_except_the_template_position(self):
        lower_half = [name for name in placement.ORDER if name not in placement.UPPER]
        maps, times = [picture([(1000, 1920)])]*3, [1.0, 5.0, 9.0]
        style = settings({"template": "karaoke", "position": "auto"})
        free, base = placement.choose(cues(3), style, maps, [[]]*3, times)
        self.assertIn(base["position"], placement.UPPER)
        held, base = placement.choose(cues(3), style, maps, [[]]*3, times, allowed=lower_half)
        self.assertNotIn(base["position"], placement.UPPER)
        self.assertFalse({item["position"] for item in held} & set(placement.UPPER))
        self.assertEqual(held[0]["costs"], free[0]["costs"])  # every position is still measured and reported
        usual, other = picture([(0, 1300)]), picture([(600, 1920)])
        held, base = placement.choose(cues(8), style, [usual]*3+[other]*2+[usual]*3, [[]]*8, [i*4.0+1 for i in range(8)], allowed=lower_half)
        self.assertEqual({item["position"] for item in held}, {"lower"})

    def test_choice_is_deterministic_and_boxes_follow_the_named_margins(self):
        maps = [picture([(1500, 1700)], 0.6), picture(), picture([(200, 500)])]
        self.assertEqual(decide(maps), decide(maps))
        self.assertEqual(placement.anchored(100, 900, 300, "lower"), (100, 1320, 900, 1620))
        self.assertEqual(placement.anchored(100, 900, 300, "upper-edge"), (100, 150, 900, 450))
        estimate = placement.box(settings({"template": "bold"}), "word "*20, "lower")
        self.assertEqual(estimate[3], 1620+19)
        self.assertGreater(estimate[3]-estimate[1], 2*80)

    def test_the_backdrop_of_a_surrounded_picture_is_known_and_never_counted(self):
        meta = dict(width=1920, height=1080)
        self.assertEqual(placement.picture_area(meta, dict(framing={"mode": "fit"})), (0, 164, 270, 316))
        self.assertEqual(placement.picture_area(meta, dict(framing={"mode": "full-frame"}, sourceCrop=(1920, 800, 0, 140))), (0, 183, 270, 297))
        for framing in ({"mode": "center"}, {"mode": "split"}, None):
            self.assertIsNone(placement.picture_area(meta, dict(framing=framing)))


class FallbackTests(unittest.TestCase):
    def test_a_manual_position_is_never_analysed(self):
        with patch.object(placement, "sample", side_effect=AssertionError("analysed")):
            for appearance in ({"template": "bold"}, {"template": "bold", "position": "upper"}, None):
                self.assertIsNone(placement.for_clip("source", {}, dict(captions=cues(), captionAppearance=appearance), 0, 12))
            self.assertIsNone(placement.for_clip("source", {}, dict(captions=[], captionAppearance={"position": "auto"}), 0, 12))

    def test_a_failed_measurement_keeps_the_template_position_and_says_why(self):
        clip = dict(captions=cues(), captionAppearance={"template": "bold", "position": "auto"})
        before = copy.deepcopy(clip)
        with patch.object(placement, "sample", side_effect=ValueError("Frames could not be decoded")):
            result = placement.for_clip("source", {}, clip, 0, 12)
        self.assertEqual((result["status"], result["reason"], result["positions"]), ("fallback", "Frames could not be decoded", ["middle"]*3))
        self.assertEqual((result["changes"], result["lowConfidence"], result["cues"][0]["confidence"]), (0, 3, "none"))
        self.assertEqual(clip, before)


@unittest.skipUnless(shutil.which("ffmpeg"), "FFmpeg is not installed")
class MediaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        cls.source = Path(cls.folder.name)/"source.mp4"
        # A flat grey picture whose bottom third is a busy moving pattern.
        graph = "color=gray:s=640x240:r=25:d=8[a];testsrc2=s=640x120:r=25:d=8[b];[a][b]vstack[v]"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "anullsrc", "-filter_complex", graph, "-map", "[v]", "-map", "0:a",
                        "-t", "8", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-c:a", "aac", str(cls.source)], check=True)
        cls.meta = probe(cls.source)
        cls.captions = [dict(start=0.5, end=3.5, text="First caption for the test"), dict(start=4.0, end=7.5, text="Second caption for the test")]

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def setUp(self):
        # A detector that finds no face. Without any detector the upper positions are not used over the picture.
        patcher = patch.object(placement, "face_detector", return_value=(lambda grey: [], "test"))
        patcher.start()
        self.addCleanup(patcher.stop)

    def clip(self, **appearance):
        return dict(title="t", startSeconds=0, endSeconds=8, framing={"mode": "center"}, captions=copy.deepcopy(self.captions),
                    captionAppearance=appearance, output=dict(width=720, height=1280, fps=30, crf=28))

    def export(self, clip, name):
        target = Path(self.folder.name)/f"{name}.mp4"
        work = Path(tempfile.mkdtemp(dir=self.folder.name))
        details = render(self.source, self.meta, clip, target, work)
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(target), "-vf", "fps=2:round=up,scale=180:320,format=gray", "-f", "rawvideo",
                              "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout
        return details, np.frombuffer(raw, np.uint8).reshape(-1, 320, 180).astype(np.int16)

    def test_export_moves_captions_off_the_busy_area_and_the_preview_plan_agrees(self):
        _, bare = self.export(dict(self.clip(template="minimal"), captions=[]), "bare")
        automatic = self.clip(template="minimal", position="auto")
        before = copy.deepcopy(automatic)
        details, placed = self.export(automatic, "auto")
        self.assertEqual(automatic, before)  # wording, timing and settings are not rewritten
        found = details["captionPlacement"]
        self.assertEqual((found["status"], found["positions"], found["changes"]), ("measured", ["upper", "upper"], 0))
        self.assertEqual(found["cues"][0]["sized"], "rendered")
        self.assertGreater(found["cues"][0]["costs"]["lower"], 5*found["cues"][0]["costs"]["upper"]+0.1)
        rows = np.nonzero((np.abs(placed-bare) > 40).any(axis=2).any(axis=0))[0]
        self.assertTrue(len(rows) and rows.max() < 120, rows)  # burned text only in the upper third
        _, manual = self.export(self.clip(template="minimal", position="lower"), "manual")
        rows = np.nonzero((np.abs(manual-bare) > 40).any(axis=2).any(axis=0))[0]
        self.assertTrue(len(rows) and rows.min() > 200, rows)  # a named position is honoured even over busy picture
        plan = placement.plan(self.source, self.meta, automatic)
        self.assertEqual((plan["cues"], plan["approximate"]), (found["positions"], False))
        self.assertEqual(plan["placement"]["cues"], found["cues"])
        self.assertEqual(placement.plan(self.source, self.meta, self.clip(template="minimal", position="lower"))["cues"], [None, None])

    def test_without_a_face_detector_the_upper_positions_are_used_only_over_backdrop(self):
        with patch.object(placement, "face_detector", return_value=(None, "No local face detector installed")):
            filled = placement.plan(self.source, self.meta, self.clip(template="minimal", position="auto"))["placement"]
            self.assertFalse(set(filled["positions"]) & set(placement.UPPER))
            self.assertFalse(set(filled["considered"]) & set(placement.UPPER))
            self.assertEqual((filled["status"], filled["faceDetector"]), ("measured", "No local face detector installed"))
            surrounded = dict(self.clip(template="minimal", position="auto"), framing={"mode": "fit"})
            self.assertEqual(placement.plan(self.source, self.meta, surrounded)["placement"]["considered"], list(placement.ORDER))

    def test_a_story_segment_is_placed_in_its_own_output_time(self):
        segment = dict(id="a", sourceVideoId="video", startSeconds=2, endSeconds=8, playbackSpeed=2, framing={"mode": "center"},
                       captions=[dict(start=1.0, end=1.9, text="Outside the cut"), dict(start=4.0, end=7.5, text="Second caption for the test")],
                       captionAppearance={"template": "karaoke", "position": "auto"})
        story = dict(title="t", output=dict(width=720, height=1280, fps=30, crf=28), segments=[segment])
        plan = placement.plan(self.source, self.meta, story, "video")
        self.assertEqual(plan["segments"], {"a": [None, "upper"]})
        self.assertEqual(plan["placement"]["a"]["analysedFrames"], 6)
        target = Path(self.folder.name)/"story.mp4"
        details = render(self.source, self.meta, story, target, Path(tempfile.mkdtemp(dir=self.folder.name)))
        self.assertEqual(details["captionPlacement"]["a"]["positions"], ["upper"])

    @unittest.skipUnless(TestClient, "Install requirements-app.txt for Studio tests")
    def test_the_studio_reports_the_same_placement_without_saving(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"CLIPR_STUDIO_DIR": tmp}), TestClient(app) as client:
            project = client.post("/api/projects", json=dict(url="https://youtu.be/OHOpb2fS-cM", duration=8)).json()
            route = "/api/projects/"+project["id"]
            timeline = {key: value for key, value in self.clip(template="minimal", position="auto").items() if key != "output"}
            self.assertEqual(client.post(route+"/caption-placement", json=timeline).status_code, 404)
            with self.source.open("rb") as file:
                self.assertEqual(client.post(route+"/assets", data={"kind": "source", "rights": "true"}, files={"file": ("source.mp4", file)}).status_code, 200)
            answer = client.post(route+"/caption-placement", json=timeline)
            self.assertEqual(answer.status_code, 200, answer.text)
            body = answer.json()
            self.assertEqual((body["cues"], body["approximate"], body["details"]["status"]), (["upper", "upper"], False, "measured"))
            self.assertEqual(client.post(route+"/caption-placement", json=dict(timeline, captionAppearance={"template": "bold"})).json()["cues"], [None, None])
            self.assertEqual(client.post(route+"/caption-placement", json=dict(timeline, endSeconds=99)).status_code, 422)
            self.assertEqual(client.get(route).json()["clips"], [])


if __name__ == "__main__":
    unittest.main()
