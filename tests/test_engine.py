import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from engine.timeline import validate

ROOT = Path(__file__).resolve().parents[1]
PLAN = json.loads((ROOT / "examples/timeline.json").read_text())


class TimelineTests(unittest.TestCase):
    def test_bounds(self):
        for end in (float("nan"), 5, 0, True):
            plan = copy.deepcopy(PLAN)
            plan["clips"][0]["endSeconds"] = end
            with self.subTest(end=end), self.assertRaises(ValueError):
                validate(plan, 3, 1, 2)

    def test_overlap(self):
        with self.assertRaises(ValueError):
            validate(dict(version=1, clips=PLAN["clips"] * 2), 3, 1, 2)

    def test_caption_bounds(self):
        plan = copy.deepcopy(PLAN)
        plan["clips"][0]["captions"][0]["end"] = 2
        with self.assertRaises(ValueError):
            validate(plan, 3, 1, 2)


class MediaTests(unittest.TestCase):
    def test_cli_export(self):
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            source = work / "test source.mp4"
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=black:s=320x180:r=30",
                            "-f", "lavfi", "-i", "sine=frequency=400", "-t", "3", "-c:v", "libx264",
                            "-c:a", "aac", str(source)], check=True)
            original = hashlib.sha256(source.read_bytes()).digest()
            result = subprocess.check_output([sys.executable, "-m", "engine", "render", "--input", str(source),
                "--timeline", str(ROOT / "examples/timeline.json"), "--output", str(work),
                "--confirm-rights"], cwd=ROOT, text=True)
            folder = Path(result.strip())
            output = folder / "clip-01.mp4"
            streams = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_streams",
                "-of", "json", str(output)]))["streams"]
            video, audio = streams
            self.assertEqual((video["codec_name"], audio["codec_name"], video["width"], video["height"]),
                             ("h264", "aac", 1080, 1920))
            for stream in streams:
                self.assertAlmostEqual(float(stream["duration"]), 1.5, delta=0.05)
            pixels = subprocess.check_output(["ffmpeg", "-v", "error", "-ss", "0.5", "-i", str(output),
                "-frames:v", "1", "-vf", "format=gray", "-f", "rawvideo", "-"])
            self.assertGreater(max(pixels), 190)  # White caption is visible on black footage.
            self.assertEqual(original, hashlib.sha256(source.read_bytes()).digest())
            print((folder / "report.json").read_text())
            result = subprocess.check_output([sys.executable,"-m","engine","process","--input",str(source),
                "--language","en","--subtitles","en",str(ROOT/"examples/caption-first.srt"),
                "--timeline",str(ROOT/"examples/selected-clips.json"),"--reference",str(ROOT/"examples/caption-reference.json"),
                "--whisper-model",str(work/"unused-model"),"--cache",str(work/"cache.db"),
                "--output",str(work),"--confirm-rights"],cwd=ROOT,text=True)
            batch = Path(result.strip())
            report = json.loads((batch/"report.json").read_text())
            self.assertEqual(report["captionReuseRate"],1)
            self.assertEqual(report["localTranscribedSeconds"],0)
            self.assertIsNone(report["quality"]["wordBoundaryMaeSeconds"])
            caps = json.loads((batch/"timeline.json").read_text())["clips"][0]["captions"]
            self.assertEqual((caps[-1]["end"],caps[-1]["sourceEnd"]),(2,3))
