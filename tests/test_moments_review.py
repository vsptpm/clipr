import base64
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from engine import moments_review

FFMPEG_HOME = "/opt/homebrew/opt/ffmpeg-full/bin"
if shutil.which("ffmpeg") is None and os.path.isdir(FFMPEG_HOME):
    os.environ["PATH"] = FFMPEG_HOME+os.pathsep+os.environ["PATH"]
HAS_FFMPEG = shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None

TEXTS = ["Sentence zero opens.", "Sentence one sets up.", "Sentence two <b>bold</b> & more.", "Sentence three continues.", "Sentence four ends.",
         "Sentence five follows.", "Sentence six follows too.", "Sentence seven closes.", "Sentence eight is late.", "Sentence nine is last."]


def transcript():
    return dict(segments=[dict(start=float(i), end=i+0.9, text=text) for i, text in enumerate(TEXTS)])


def result():
    continuous = dict(region="m01", kind="continuous", title="SECRET TITLE ONE", startSeconds=2.0, endSeconds=4.9, durationSeconds=2.9, rows=[2, 3, 4],
                      startRow="r00002", endRow="r00004", cuts=None, roles={"r00002": "hook"}, properties={"hook": "strongish-PROPERTY"}, rank=1)
    story = dict(region="m02", kind="story", title="SECRET TITLE TWO", startSeconds=1.0, endSeconds=7.9, durationSeconds=4.0, rows=[1, 2, 6, 7],
                 startRow="r00001", endRow="r00007", roles={}, properties={"payoff": "partial-PROPERTY"}, heldBack="UNIQUE HELD REASON",
                 cuts=[dict(startRow="r00001", endRow="r00002", startSeconds=1.0, endSeconds=2.9), dict(startRow="r00006", endRow="r00007", startSeconds=6.0, endSeconds=7.9)])
    later = dict(region="m03", kind="continuous", title="SECRET TITLE THREE", startSeconds=8.0, endSeconds=8.9, durationSeconds=0.9, rows=[8],
                 startRow="r00008", endRow="r00008", cuts=None, roles={}, properties={}, status="needs-review", concerns=["UNIQUE CONCERN"])
    return dict(origin=dict(kind="local-ai", model="SECRET-MODEL"), recommendations=[continuous], heldBack=[story], review=[later])


class MomentsReviewTest(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder)

    def build(self, document=None, **options):
        summary = moments_review.build(document or result(), transcript(), self.folder/"out", **options)
        return summary, (self.folder/"out"/"review.html").read_text(encoding="utf-8")

    def test_page_hides_decision_until_reveal(self):
        summary, page = self.build()
        self.assertEqual(summary["clips"], 3)
        for secret in ("SECRET TITLE", "SECRET-MODEL", "UNIQUE HELD REASON", "UNIQUE CONCERN", "PROPERTY", "rank", "heldBack", "local-ai", "story"):
            self.assertNotIn(secret, page)
        visible = page.split("<script")[0]
        for region in ("m01", "m02", "m03"):
            self.assertNotIn(region, visible)
        blob = json.loads(re.search(r"id='page'>(.*?)</script>", page, re.S).group(1))
        revealed = base64.b64decode(blob["key"]).decode()
        self.assertIn("UNIQUE HELD REASON", revealed)
        self.assertIn("UNIQUE CONCERN", revealed)
        self.assertIn("recommended (rank 1)", revealed)
        self.assertIn("Honour-system blind", page)

    def test_context_cuts_and_escaping(self):
        _, page = self.build()
        self.assertIn("Sentence two &lt;b&gt;bold&lt;/b&gt; &amp; more.", page)
        self.assertNotIn("<b>bold</b>", page)
        self.assertIn("<p class='ctx'>Sentence zero opens.</p>", page)
        self.assertIn("<p class='ctx'>Sentence six follows too.</p>", page)
        self.assertIn("[cut]", page)
        self.assertIn("Audio is not available yet", page)
        self.assertIn("--media", page)

    def test_sheet_and_key(self):
        self.build()
        sheet = json.loads((self.folder/"out"/"rating-sheet.json").read_text())
        key = json.loads((self.folder/"out"/"key.json").read_text())
        self.assertEqual([clip["number"] for clip in sheet["clips"]], [1, 2, 3])
        self.assertEqual(len(key["clips"]), 3)
        self.assertEqual({clip["key"] for clip in key["clips"]}, {"m01@2.000", "m02@1.000", "m03@8.000"})
        self.assertTrue(all(value is None for clip in sheet["clips"] for value in clip["answers"].values()))
        decisions = {clip["key"]: clip["decision"] for clip in key["clips"]}
        self.assertEqual(decisions["m02@1.000"], "held back: UNIQUE HELD REASON")
        self.assertEqual(decisions["m03@8.000"], "review: UNIQUE CONCERN")

    def test_benchmark_arm_and_fixed_order(self):
        document = dict(arms={"after-local-model": dict(result=result()), "other": dict(score={})})
        first, _ = self.build(document)
        order = [c["key"] for c in json.loads((self.folder/"out"/"key.json").read_text())["clips"]]
        second, _ = self.build(document)
        self.assertEqual(order, [c["key"] for c in json.loads((self.folder/"out"/"key.json").read_text())["clips"]])
        self.assertEqual(first["page"], second["page"])
        with self.assertRaises(ValueError):
            self.build(document, arm="other")

    def test_refuses_output_inside_repository(self):
        with self.assertRaises(ValueError):
            moments_review.build(result(), transcript(), moments_review.REPOSITORY/"engine"/"review-out")
        self.assertFalse((moments_review.REPOSITORY/"engine"/"review-out").exists())
        moments_review.check_output(moments_review.REPOSITORY/"storage"/"anything")

    @unittest.skipUnless(HAS_FFMPEG, "FFmpeg is not on PATH")
    def test_story_is_cut_and_joined(self):
        media = self.folder/"tone.m4a"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=10", "-c:a", "aac", str(media)], check=True)
        self.build(media=media)
        key = json.loads((self.folder/"out"/"key.json").read_text())
        story = next(clip for clip in key["clips"] if clip["key"] == "m02@1.000")
        target = self.folder/"out"/story["file"]
        self.assertTrue(target.exists())
        self.assertFalse(list((self.folder/"out").glob("staged-*")))
        seconds = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(target)],
                                       capture_output=True, text=True, check=True).stdout)
        self.assertAlmostEqual(seconds, 1.9+1.9, delta=0.25)
        self.assertIn(f"src='{story['file']}'", (self.folder/"out"/"review.html").read_text())


if __name__ == "__main__":
    unittest.main()
