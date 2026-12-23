"""EVD-034: audio features are computed in blocks without holding the waveform in float64, with the same results.
No model is run and nothing is downloaded: the scorer is a fake."""
import shutil
import subprocess
import tempfile
import tracemalloc
import unittest
from pathlib import Path

import numpy

from engine import audio_events
from engine.audio_events import FFT, HOP, PATCH, PATCH_HOP, PATCH_HOP_SECONDS, PATCH_SECONDS, RATE, WINDOW


def reference_patches(wave):
    """The computation as it was before EVD-034, kept here word for word as the reference."""
    wave = numpy.asarray(wave, dtype=numpy.float64)
    minimum = int(round((PATCH_SECONDS+WINDOW/RATE-HOP/RATE)*RATE))
    size = max(len(wave), minimum)
    hop = int(PATCH_HOP_SECONDS*RATE)
    size = minimum+int(numpy.ceil((size-minimum)/hop))*hop
    wave = numpy.pad(wave, (0, size-len(wave)))
    count = 1+(len(wave)-WINDOW)//HOP
    window = 0.5-0.5*numpy.cos(2*numpy.pi*numpy.arange(WINDOW)/WINDOW)
    frames = numpy.lib.stride_tricks.as_strided(wave, shape=(count, WINDOW), strides=(wave.strides[0]*HOP, wave.strides[0]))
    spectrum = numpy.abs(numpy.fft.rfft(frames*window, n=FFT))
    log_mel = numpy.log(spectrum@audio_events.mel_matrix()+0.001)
    total = 1+(len(log_mel)-PATCH)//PATCH_HOP if len(log_mel) >= PATCH else 0
    out = numpy.stack([log_mel[i*PATCH_HOP:i*PATCH_HOP+PATCH] for i in range(total)]) if total else numpy.zeros((0, PATCH, 64))
    return out.astype(numpy.float32), [round(i*PATCH_HOP_SECONDS, 3) for i in range(total)]


def synthetic(seconds, seed=7):
    """Noise, a swept tone and silence: float32, as FFmpeg delivers it."""
    random = numpy.random.default_rng(seed)
    count = int(seconds*RATE)
    t = numpy.arange(count)/RATE
    wave = 0.2*random.standard_normal(count)+0.5*numpy.sin(2*numpy.pi*(200+300*t)*t)
    wave[count//3:count//3+RATE] = 0.0
    return wave.astype(numpy.float32)


class FakeModel:
    """Stands in for the ONNX session: a fixed projection of each patch, so any change in a patch changes a score."""
    def __init__(self):
        self.weights = numpy.random.default_rng(3).standard_normal((PATCH*64, 521)).astype(numpy.float32)/100
        self.batches = []

    def get_inputs(self):
        return [type("Input", (), {"name": "waveform"})()]

    def run(self, _, feed):
        batch = feed["waveform"]
        self.batches.append((batch.shape, batch.dtype))
        return [1/(1+numpy.exp(-batch.reshape(len(batch), -1)@self.weights))]


TOLERANCE = 1e-5    # log-mel units, float32; the values range from about -7 to 6


class AudioEventMemoryTests(unittest.TestCase):
    def test_patches_match_the_old_computation(self):
        for seconds in (0.005, 0.5, 0.975, 0.98, 3.0, 7.3, 61.7, 130.0):
            wave = synthetic(seconds)
            expected, expected_starts = reference_patches(wave)
            got, starts = audio_events.patches(wave)
            self.assertEqual((got.shape, got.dtype, starts), (expected.shape, numpy.dtype("float32"), expected_starts), seconds)
            self.assertLessEqual(float(numpy.abs(got-expected).max()), TOLERANCE, seconds)

    def test_other_input_types_keep_their_old_result(self):
        cases = (numpy.zeros(3*RATE), synthetic(2.0).astype(numpy.float64), (synthetic(2.0)*32767).astype(numpy.int16),
                 numpy.zeros(0, dtype=numpy.float32), [0.0, 0.5, -0.5]*400)
        for wave in cases:
            expected, expected_starts = reference_patches(wave)
            got, starts = audio_events.patches(wave)
            self.assertEqual((got.shape, starts), (expected.shape, expected_starts))
            self.assertLessEqual(float(numpy.abs(got-expected).max()), TOLERANCE)

    def test_chunking_does_not_change_frames_or_scores(self):
        wave = synthetic(95.3)
        expected, expected_starts = reference_patches(wave)
        whole, samples = audio_events.log_mel([wave])
        self.assertEqual((samples, whole.dtype), (len(wave), numpy.dtype("float32")))
        old_scores = audio_events.score(FakeModel(), expected, size=64)
        for cuts in ([RATE*30, RATE*60, RATE*90], [1, 399, 400, 401, 560, 15600, 15601], list(range(7777, len(wave), 7777))):
            for block in (1, 37, 4096):
                features, count = audio_events.log_mel(numpy.split(wave, cuts), block=block)
                self.assertEqual(count, len(wave))
                self.assertEqual(features.shape, whole.shape)
                self.assertLessEqual(float(numpy.abs(features-whole).max()), TOLERANCE)
        self.assertEqual(audio_events.patch_starts(audio_events.patch_count(len(whole))), expected_starts)
        model = FakeModel()
        new_scores = audio_events.score_features(model, whole, size=64)
        self.assertEqual(new_scores.shape, old_scores.shape)
        self.assertLessEqual(float(numpy.abs(new_scores-old_scores).max()), 1e-5)
        self.assertEqual({dtype for _, dtype in model.batches}, {numpy.dtype("float32")})
        self.assertEqual(max(shape[0] for shape, _ in model.batches), 64)
        # The events that come out of both sets of scores are the same.
        names = [str(i) for i in range(521)]
        watch = {str(i): 0.5 for i in range(0, 521, 40)}
        self.assertEqual(audio_events.events(new_scores, expected_starts, names, watch),
                         audio_events.events(old_scores, expected_starts, names, watch))

    def test_peak_allocation_is_far_below_the_old_one(self):
        wave = synthetic(240.0)
        pieces = numpy.split(wave, range(RATE*30, len(wave), RATE*30))

        def peak(work):
            tracemalloc.start()
            try:
                work()
                return tracemalloc.get_traced_memory()[1]
            finally:
                tracemalloc.stop()

        old = peak(lambda: reference_patches(wave))
        new = peak(lambda: audio_events.score_features(FakeModel(), audio_events.log_mel(pieces)[0]))
        # Old: about 1.3 MB per second of audio. New: the float32 frames (26 KB per second) plus one working block.
        self.assertGreater(old, 200e6)
        self.assertLess(new, 80e6)
        self.assertLess(new, old/4)

    @unittest.skipUnless(shutil.which("ffmpeg"), "FFmpeg is not installed")
    def test_chunked_decoding_gives_the_same_samples(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder)/"tone.wav"
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=7.3:sample_rate=44100",
                            str(source)], check=True)
            whole = audio_events.decode(source)
            spent = {}
            pieces = list(audio_events.decode_chunks(source, seconds=2.0, spent=spent))
            self.assertEqual([len(piece) for piece in pieces[:-1]], [2*RATE]*(len(pieces)-1))
            self.assertGreater(len(pieces), 3)
            self.assertTrue(numpy.array_equal(numpy.concatenate(pieces), whole))
            self.assertGreaterEqual(spent["decode"], 0.0)
            part = numpy.concatenate(list(audio_events.decode_chunks(source, start=1.0, duration=2.5)))
            self.assertTrue(numpy.array_equal(part, audio_events.decode(source, start=1.0, duration=2.5)))
            with self.assertRaises(subprocess.CalledProcessError):
                list(audio_events.decode_chunks(Path(folder)/"missing.wav"))


if __name__ == "__main__":
    unittest.main()
