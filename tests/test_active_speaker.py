import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from engine import active_speaker as speaker, media


class AttributionTests(unittest.TestCase):
    def test_unknown_breaks_challenger_streak(self):
        votes = [0, 0, 0, 1, None, 1, 1, None, 1, 1, 1]
        self.assertEqual(list(speaker.hold(votes)), [None, None, *([0]*8), 1])

    def test_requires_both_valid_regions_and_audible_unambiguous_motion(self):
        for activity, pcm in [(None, 1), ([8, 0], None), ([8, 0], 0), ([0, 0], 1),
                              ([8, 7], 1), ([2.55, 2.45], 1)]:
            self.assertIsNone(speaker.winner(activity, pcm))
        self.assertEqual(speaker.winner([8, 0], 0.1), 0)
        self.assertEqual(speaker.winner([0, 8], 0.1), 1)

    def test_shot_resets_votes_and_invalid_region_forces_fallback(self):
        frames = []
        for i in range(32):
            frame = np.zeros((120, 320), dtype=np.uint8) if i < 16 else np.full((120, 320), 200, dtype=np.uint8)
            frame[0, 0] = i
            frames.append((i/8, frame))

        def detect(_, frame):
            i = frame[0, 0]
            if i >= 18:
                return None
            upper = np.zeros((12, 24), dtype=np.int16)
            mouth = np.full((12, 24), 20*(i%2), dtype=np.int16)
            return [(90, 70, 35, 40, mouth, upper), (220, 70, 35, 40, upper, upper)]

        with patch.object(speaker, "face_pair", side_effect=detect):
            shots = speaker.analyse(frames, np.ones(4*speaker.RATE)*0.1, None, 0, 4)
        self.assertEqual([shot["start"] for shot in shots], [0, 2])
        self.assertEqual(shots[0]["held"], [None, None, 0, 0])
        self.assertEqual(shots[1]["held"], [None]*4)
        self.assertEqual(speaker.crop_points(shots, 0), [])

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg required")
    def test_decoded_pcm_and_picture_share_source_clock_after_seek(self):
        with tempfile.TemporaryDirectory() as folder:
            fixture = Path(folder)/"offset.mov"
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=black:s=320x180:r=16:d=4",
                            "-itsoffset", "2", "-f", "lavfi", "-i", "sine=1000:sample_rate=16000:duration=2",
                            "-vf", "drawbox=color=white:t=fill:enable='gte(t,2)',select='not(mod(n,3))'",
                            "-fps_mode", "vfr", "-c:v", "libx264", "-c:a", "pcm_s16le", str(fixture)], check=True)
            frames, pcm = speaker.decode(fixture, media.probe(fixture), 1.25, 3.25)
            sampled = list(frames)
            self.assertAlmostEqual(sampled[0][0], 1.3125)
            self.assertAlmostEqual(next(t for t, f in sampled if f.mean() > 200), 2.0625)
            self.assertEqual(np.flatnonzero(abs(pcm)>0.01)[0]//16, 750)
