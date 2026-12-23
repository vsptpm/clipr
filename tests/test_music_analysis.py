"""Music analysis (AUD-006, TST-014): tempo, beats and the "no steady beat" result on synthetic signals.

No media file is needed. Every signal is made here with NumPy from fixed seeds. One test writes a short WAV file to a
temporary folder and runs the FFmpeg route, the stage store and the command line; it is skipped without FFmpeg.
Beat limits are those of docs/ADAPTIVE_VISUAL_MUSIC_AUDIT.md section 9: median distance at most 20 ms, 95% within 50 ms.
"""
import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
import wave
from pathlib import Path

import numpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import music  # noqa: E402

RATE = music.RATE


def clicks(bpm, seconds=30.0, offset=0.05, level=0.6, seed=1, rate=RATE):
    """A click track: a 20 ms burst of decaying noise on every beat. Returns (samples, beat times)."""
    rng = numpy.random.default_rng(seed)
    samples = numpy.zeros(int(seconds*rate))
    times = numpy.arange(offset, seconds-0.05, 60.0/bpm)
    size = int(0.02*rate)
    decay = numpy.exp(-numpy.arange(size)/rate/0.004)
    for moment in times:
        start = int(round(moment*rate))
        burst = level*rng.standard_normal(size)*decay
        samples[start:start+size] += burst[:len(samples)-start]
    return samples, times


def white_noise(seconds, seed, level=0.2):
    return level*numpy.random.default_rng(seed).standard_normal(int(seconds*RATE))


def swelling_noise(count, level, seed=5):
    """White noise whose level rises and falls every 2.7 s."""
    rng = numpy.random.default_rng(seed)
    return level*0.5*(1+numpy.sin(2*numpy.pi*0.37*numpy.arange(count)/RATE))*rng.standard_normal(count)


def speech_like(seconds, seed):
    """Noise between 200 and 3500 Hz shaped into syllables of 80 to 250 ms with irregular gaps and pauses."""
    rng = numpy.random.default_rng(seed)
    count = int(seconds*RATE)
    spectrum = numpy.fft.rfft(rng.standard_normal(count))
    frequency = numpy.fft.rfftfreq(count, 1/RATE)
    spectrum[(frequency < 200) | (frequency > 3500)] = 0
    carrier = numpy.fft.irfft(spectrum, count)
    carrier /= numpy.abs(carrier).max()
    shape = numpy.zeros(count)
    moment = 0.2
    while moment < seconds-0.5:
        length, height = rng.uniform(0.08, 0.25), rng.uniform(0.3, 1.0)
        start, size = int(moment*RATE), int(length*RATE)
        shape[start:start+size] = height*numpy.hanning(size)[:len(shape[start:start+size])]
        moment += length+rng.uniform(0.02, 0.22)
        if rng.random() < 0.12:
            moment += rng.uniform(0.3, 0.9)
    return 0.5*carrier*shape


def distances(found, reference):
    """Milliseconds from each reference beat to the nearest found beat, and from each found beat to the nearest reference."""
    found, reference = numpy.asarray(found), numpy.asarray(reference)
    missed = numpy.array([numpy.abs(found-moment).min() for moment in reference])*1000
    extra = numpy.array([numpy.abs(reference-moment).min() for moment in found])*1000
    return missed, extra


class Case(unittest.TestCase):
    def assert_beat(self, value, bpm, reference):
        record = value["tempo"]
        self.assertTrue(record["steady"], record["reason"])
        self.assertIsNone(record["reason"])
        self.assertLessEqual(abs(record["bpm"]-bpm), 0.5, f"{record['bpm']} for {bpm}")
        missed, extra = distances(value["beats"], reference)
        self.assertLessEqual(float(numpy.median(missed)), 20.0)
        self.assertLessEqual(float(numpy.percentile(missed, 95)), 50.0)
        # A doubled grid would put every second beat half a period from any click; a halved one would miss clicks.
        self.assertLessEqual(float(extra.max()), 50.0)
        self.assertEqual(len(value["beats"]), len(reference))
        self.assertGreater(record["confidence"], 0.0)
        self.assertLessEqual(record["confidence"], 1.0)

    def assert_no_beat(self, value, reason=None):
        record = value["tempo"]
        self.assertIsNone(record["bpm"], record)
        self.assertFalse(record["steady"])
        self.assertEqual(record["confidence"], 0.0)
        self.assertEqual(value["beats"], [])
        self.assertTrue(record["reason"])
        if reason:
            self.assertIn(reason, record["reason"])


class ClickTracks(Case):
    def test_required_tempos_without_half_or_double(self):
        for bpm in (96, 120, 174):
            with self.subTest(bpm=bpm):
                samples, reference = clicks(bpm)
                value = music.analyse_samples(samples)
                self.assert_beat(value, bpm, reference)
                for wrong in (bpm/2, bpm*2):
                    self.assertGreater(abs(value["tempo"]["bpm"]-wrong), 10)
                estimators = value["tempo"]["fit"]["estimators"]
                self.assertLessEqual(abs(estimators["spectrumBpm"]-bpm), 0.5)
                self.assertLessEqual(abs(estimators["autocorrelationBpm"]-bpm), 0.5)
                self.assertGreater(value["tempo"]["confidence"], 0.9)

    def test_phase_offset(self):
        for bpm, offset in ((120, 0.137), (96, 0.31), (174, 0.2)):
            with self.subTest(bpm=bpm, offset=offset):
                samples, reference = clicks(bpm, offset=offset)
                value = music.analyse_samples(samples)
                self.assert_beat(value, bpm, reference)
                self.assertLessEqual(abs(value["beats"][0]-offset), 0.02)

    def test_click_at_the_very_start_is_a_beat(self):
        samples, reference = clicks(120, offset=0.0)
        value = music.analyse_samples(samples)
        self.assert_beat(value, 120, reference)
        self.assertLessEqual(value["beats"][0], 0.02)

    def test_swelling_noise_between_clicks(self):
        for bpm in (96, 120, 174):
            with self.subTest(bpm=bpm):
                samples, reference = clicks(bpm)
                value = music.analyse_samples(samples+swelling_noise(len(samples), 0.1))
                self.assert_beat(value, bpm, reference)
                clean = music.analyse_samples(samples)
                self.assertLess(value["tempo"]["confidence"], clean["tempo"]["confidence"])

    def test_ends_of_the_supported_range(self):
        self.assertEqual(music.RANGE, (60.0, 200.0))
        for bpm in (70, 190):
            with self.subTest(bpm=bpm):
                samples, reference = clicks(bpm)
                self.assert_beat(music.analyse_samples(samples), bpm, reference)

    def test_outside_the_range_is_named_not_folded(self):
        for bpm in (50, 240):
            with self.subTest(bpm=bpm):
                value = music.analyse_samples(clicks(bpm)[0])
                self.assert_no_beat(value, "outside the supported range")
                self.assertLessEqual(abs(value["tempo"]["outsideRangeBpm"]-bpm), 0.5)

    def test_quiet_and_loud_tracks_agree(self):
        loud, reference = clicks(120, level=0.6)
        quiet, _ = clicks(120, level=0.02)
        for samples in (loud, quiet):
            self.assert_beat(music.analyse_samples(samples), 120, reference)

    def test_drifting_tempo_is_not_reported_as_steady(self):
        moments = [0.2]
        while moments[-1] < 39:
            moments.append(moments[-1]+60/(120+moments[-1]/10))      # 120 rising to 124 bpm over 40 s
        samples = numpy.zeros(40*RATE)
        rng = numpy.random.default_rng(2)
        size = int(0.02*RATE)
        for moment in moments:
            start = int(round(moment*RATE))
            samples[start:start+size] += (0.6*rng.standard_normal(size)*numpy.exp(-numpy.arange(size)/RATE/0.004))[:len(samples)-start]
        self.assert_no_beat(music.analyse_samples(samples), "drift")


class NoSteadyBeat(Case):
    def test_silence(self):
        value = music.analyse_samples(numpy.zeros(20*RATE))
        self.assert_no_beat(value, "silence")
        self.assertEqual(set(value["loudness"]["values"]), {-120.0})

    def test_white_noise(self):
        for seed in range(4):
            for seconds in (8, 20):
                with self.subTest(seed=seed, seconds=seconds):
                    self.assert_no_beat(music.analyse_samples(white_noise(seconds, seed)), "no steady beat")

    def test_speech_like(self):
        for seed in range(6):
            for seconds in (10, 25):
                with self.subTest(seed=seed, seconds=seconds):
                    value = music.analyse_samples(speech_like(seconds, seed))
                    self.assert_no_beat(value, "no steady beat")
                    self.assertLess(value["tempo"]["fit"]["periodicity"], music.PERIODICITY_FLOOR)

    def test_steady_tone(self):
        self.assert_no_beat(music.analyse_samples(0.3*numpy.sin(2*numpy.pi*440*numpy.arange(20*RATE)/RATE)))

    def test_too_short(self):
        self.assert_no_beat(music.analyse_samples(clicks(120, seconds=3)[0]), "shorter than")

    def test_empty(self):
        value = music.analyse_samples(numpy.zeros(0))
        self.assert_no_beat(value, "silence")
        self.assertEqual(value["durationSeconds"], 0.0)


class Output(Case):
    def test_same_input_gives_identical_json(self):
        samples = clicks(120)[0]+swelling_noise(30*RATE, 0.05)
        first = json.dumps(music.analyse_samples(samples), sort_keys=True)
        self.assertEqual(first, json.dumps(music.analyse_samples(samples.copy()), sort_keys=True))
        self.assertEqual(first, json.dumps(json.loads(first), sort_keys=True))

    def test_block_size_does_not_change_the_result(self):
        samples = clicks(174, seconds=20)[0]+swelling_noise(20*RATE, 0.05)
        whole = json.dumps(music.analyse_samples(samples), sort_keys=True)
        for block in (7919, 320, len(samples)):
            self.assertEqual(whole, json.dumps(music.analyse_samples(samples, block=block), sort_keys=True))

    def test_confidence_is_periodicity_times_matched_share(self):
        samples, _ = clicks(120)
        for extra in (0.0, 0.1, 0.2):
            record = music.analyse_samples(samples+swelling_noise(len(samples), extra))["tempo"]
            fit = record["fit"]
            self.assertTrue(0.0 <= record["confidence"] <= 1.0)
            self.assertTrue(0.0 <= fit["periodicity"] <= 1.0)
            self.assertTrue(0.0 <= fit["beatsMatched"] <= 1.0)
            if record["steady"]:
                self.assertAlmostEqual(record["confidence"], fit["periodicity"]*fit["beatsMatched"], delta=0.002)

    def test_loudness_curve(self):
        tone = 0.5*numpy.sin(2*numpy.pi*440*numpy.arange(10*RATE)/RATE)
        value = music.analyse_samples(numpy.concatenate([tone, numpy.zeros(5*RATE)]))
        levels = value["loudness"]["values"]
        self.assertEqual(value["loudness"]["stepSeconds"], 0.5)
        self.assertEqual(len(levels), 30)
        self.assertTrue(all(abs(level+9.0) <= 0.1 for level in levels[:20]), levels[:20])     # 0.5 peak sine: -9.03 dBFS RMS
        self.assertTrue(all(level == -120.0 for level in levels[20:]))

    def test_stored_envelope(self):
        samples, reference = clicks(120, seconds=10, offset=1.0)
        value = music.analyse_samples(samples)
        onset = value["onset"]
        self.assertEqual(onset["valuesPerSecond"], 20.0)
        self.assertLessEqual(abs(len(onset["values"])-200), 1)
        self.assertEqual(max(onset["values"]), 1.0)
        self.assertGreaterEqual(min(onset["values"]), 0.0)
        self.assertEqual(max(onset["values"][:19]), 0.0)          # nothing before the first click at 1.0 s
        self.assertGreater(max(onset["values"][19:22]), 0.5)
        self.assertEqual(value["durationSeconds"], 10.0)

    def test_wrong_sample_rate_is_refused(self):
        with self.assertRaises(ValueError):
            music.analyse_samples(numpy.zeros(1000), rate=44100)

    def test_nothing_else_in_the_engine_uses_it(self):
        for path in sorted((ROOT/"engine").glob("*.py")):
            if path.name == "music.py":
                continue
            text = path.read_text(encoding="utf-8")
            for phrase in ("from .music", "from . import music", "engine.music", "import music"):
                self.assertNotIn(phrase, text, f"{path.name} refers to the music stage, which is opt-in")

    def test_stage_key_changes_with_the_algorithm_version(self):
        from engine.stages import stage_key
        self.assertEqual(music.SETTINGS["algorithm"], music.VERSION)
        current = stage_key("a"*64, music.KIND, music.SETTINGS)
        self.assertEqual(current, stage_key("a"*64, music.KIND, dict(music.SETTINGS)))
        self.assertNotEqual(current, stage_key("a"*64, music.KIND, dict(music.SETTINGS, algorithm="music-v0")))
        self.assertNotEqual(current, stage_key("b"*64, music.KIND, music.SETTINGS))


@unittest.skipUnless(shutil.which("ffmpeg"), "FFmpeg is not installed, so the file route cannot run")
class FileRoute(Case):
    def test_wav_through_ffmpeg_store_and_command_line(self):
        from engine.stages import Store
        rate = 44100                                              # not the analysis rate, so FFmpeg resamples
        samples, reference = clicks(120, seconds=14, offset=0.25, rate=rate)
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            source = Path(folder)/"clicks.wav"
            with wave.open(str(source), "wb") as handle:
                handle.setnchannels(2)
                handle.setsampwidth(2)
                handle.setframerate(rate)
                pcm = numpy.clip(samples*32767, -32768, 32767).astype("<i2")
                handle.writeframes(numpy.column_stack([pcm, pcm]).tobytes())

            direct = music.analyse_file(source)
            self.assert_beat(direct, 120, reference)
            self.assertLessEqual(abs(direct["durationSeconds"]-14.0), 0.01)
            self.assertEqual(json.dumps(direct, sort_keys=True), json.dumps(music.analyse_file(source), sort_keys=True))

            with Store(Path(folder)/"stages.sqlite3") as store:
                first = music.analyse(source, store=store)
                second = music.analyse(source, store=store)
                self.assertEqual(first["stage"]["state"], "completed")
                self.assertEqual(second["stage"]["state"], "reused")
                self.assertEqual(first["stage"]["key"], second["stage"]["key"])
                record = store.get(first["stage"]["key"])
                self.assertEqual(record["kind"], music.KIND)
                self.assertEqual(record["source"], music.file_sha(source))
                self.assertEqual(record["settings"]["algorithm"], music.VERSION)
                for value in (first, second):
                    stored = {key: item for key, item in value.items() if key != "stage"}
                    self.assertEqual(json.dumps(stored, sort_keys=True), json.dumps(direct, sort_keys=True))
                again = music.analyse(source, store=store, refresh=True)
                self.assertEqual(again["stage"]["state"], "completed")

            printed = io.StringIO()
            with contextlib.redirect_stdout(printed):
                code = music.main([str(source), "--json", "--store", str(Path(folder)/"stages.sqlite3")])
            self.assertEqual(code, 0)
            shown = json.loads(printed.getvalue())
            self.assertEqual(shown["tempo"], direct["tempo"])
            self.assertEqual(shown["stage"]["state"], "reused")

            printed = io.StringIO()
            with contextlib.redirect_stdout(printed):
                code = music.main([str(source), "--no-cache"])
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(printed.getvalue())["bpm"], direct["tempo"]["bpm"])

            missing = io.StringIO()
            with contextlib.redirect_stdout(missing):
                self.assertEqual(music.main([str(Path(folder)/"absent.wav"), "--no-cache"]), 2)


if __name__ == "__main__":
    unittest.main()
