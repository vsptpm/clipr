"""Local music analysis (AUD-006; experimental, opt-in): onset envelope, tempo with a confidence, beat times and a
loudness curve for one audio or video file, or an explicit "no steady beat" result.

Nothing in analysis, Studio, planning or rendering calls this module. It needs FFmpeg and NumPy, no model, no network
and no provider. docs/ADAPTIVE_VISUAL_MUSIC_AUDIT.md gives the design and the accuracy limits (section 9).

    python -m engine.music SOURCE [--json] [--no-cache] [--refresh] [--store stages.sqlite3] [--output music.json]

Method, in the order it runs:

1. Audio is decoded by FFmpeg to 16 kHz mono 32-bit float and read from a pipe in blocks of 65,536 samples, so the
   waveform of a long file is never held in memory. Only the onset envelope (200 values a second) is kept.
2. Onset envelope: spectral flux, the summed positive change of log(1 + 50 |FFT|) between 20 ms Hann frames taken
   every 5 ms. A flux value is given the time three quarters of the way through its frame: a sudden onset raises the
   flux somewhere between the moment it enters the frame and the moment it reaches the frame's centre, so that time
   is within 5 ms of the onset whatever its level. The stream is taken to follow 20 ms of silence, so a sound that
   starts with the file counts as an onset.
3. The envelope has its 1 s moving average removed, is cut off at zero and smoothed over 35 ms.
4. Tempo candidates come from two estimators that fail in opposite directions. The spectrum of the envelope (its
   projection on a sinusoid at each tempo) also peaks at twice and three times the true tempo. The autocorrelation
   of the envelope also peaks at a half and a third of it. Their product peaks only where both agree, which is how
   half and double tempo answers are refused. A weak preference for tempos near 120 bpm (one octave standard
   deviation) breaks ties in music whose off beats are as strong as its beats.
5. Beat phase is the angle of the projection at the chosen tempo. Then every beat of that grid looks for an onset
   peak within 70 ms (a quarter of a beat if that is less), and a straight line through the matched peaks gives the
   final tempo and phase. Beats are a constant-tempo grid: drift is measured (`residualMs`), not followed.
6. "No steady beat" is returned, with tempo None and a reason, when the file is silent or shorter than 6 s, when the
   envelope does not repeat (periodicity under 0.30), when under half of the grid's beats meet an onset, when the two
   estimators differ by more than 1%, or when the steady pulse lies outside 60 to 200 bpm (reported as
   `outsideRangeBpm`, never folded into the range).

Confidence, 0 to 1 = periodicity x beatsMatched, and 0 when no tempo is returned.
  periodicity   mean of the envelope's normalised autocorrelation at 1, 2, 3 and 4 beat periods, negative values
                counted as 0: the share of the envelope's variation that returns every beat and keeps returning.
  beatsMatched  share of the grid's beats, between the first and the last matched one, with an onset peak nearby.
It is a description of fit, not a probability, and the 0.30 and 0.5 limits were set on synthetic signals only.

The same input gives the same JSON on the same machine and FFmpeg build: nothing is random and nothing depends on
the time, the locale or the block size. Values are rounded before they are returned.
"""
import argparse
import hashlib
import json
import math
import subprocess
import tempfile
from pathlib import Path
from uuid import uuid4

import numpy

VERSION = "music-v1"
KIND = "music"
RATE = 16000
WINDOW, HOP = 320, 80                       # 20 ms frames every 5 ms
FPS = RATE/HOP                              # 200 envelope values a second
BLOCK = 65536                               # samples read from FFmpeg at a time
LATENCY = 0.75*WINDOW/RATE                  # seconds from a frame's start to the time its flux value stands for
COMPRESSION = 50.0
RANGE = (60.0, 200.0)                       # supported tempo, bpm
SCAN = (30.0, 300.0)                        # searched, so that a pulse outside the range is named and not folded
PRIOR_CENTRE, PRIOR_OCTAVES = 120.0, 1.0
BASELINE_SECONDS, SMOOTH_FRAMES = 1.0, 15
MINIMUM_SECONDS = 6.0
SILENCE_DB = -70.0
PERIODICITY_FLOOR = 0.30
MATCH_FLOOR = 0.5
AGREEMENT = 0.01                            # the two estimators must be within 1% of each other
MATCH_SECONDS, MATCH_BEAT_SHARE, MATCH_HEIGHT = 0.07, 0.25, 1.5
RESIDUAL_LIMIT = 0.020                      # seconds: the median distance from matched onsets to the grid may not exceed it
LEVEL_SHARE = 0.5                           # a metrical level counts in full when its pulse is this share of the clearest
LOUDNESS_STEP = 0.5                         # seconds per loudness value
ONSET_STORE_FRAMES = 10                     # stored envelope: maximum of every 10 values, 20 a second
SETTINGS = dict(algorithm=VERSION, rate=RATE, window=WINDOW, hop=HOP, range=list(RANGE), scan=list(SCAN))


# ---- envelope and loudness, block by block ----------------------------------------------------------------------------

class Envelope:
    """Spectral flux and RMS level of a mono 16 kHz stream, fed in blocks of any size. The result does not depend on
    where the blocks are split."""

    def __init__(self):
        self.window = numpy.hanning(WINDOW)
        self.tail = numpy.zeros(WINDOW, dtype=numpy.float32)     # the stream is taken to follow silence
        self.previous = None
        self.flux = [numpy.zeros(1)]
        self.step = int(round(LOUDNESS_STEP*RATE))
        self.pending = numpy.zeros(0, dtype=numpy.float32)
        self.squares = []
        self.total_squares = 0.0
        self.samples = 0

    def feed(self, block):
        block = numpy.asarray(block, dtype=numpy.float32)
        if not len(block):
            return
        self.samples += len(block)
        level = numpy.concatenate([self.pending, block])
        whole = len(level)//self.step
        if whole:
            self.squares.extend(self._mean_squares(level[:whole*self.step].reshape(whole, self.step)))
        self.pending = level[whole*self.step:]
        data = numpy.concatenate([self.tail, block])
        count = (len(data)-WINDOW)//HOP+1 if len(data) >= WINDOW else 0
        for first in range(0, count, 1024):          # bounded working memory whatever the block size
            last = min(count, first+1024)
            piece = data[first*HOP:(last-1)*HOP+WINDOW].astype(numpy.float64)
            frames = numpy.lib.stride_tricks.sliding_window_view(piece, WINDOW)[::HOP]
            spectrum = numpy.log1p(COMPRESSION*numpy.abs(numpy.fft.rfft(frames*self.window, axis=1)))
            if self.previous is not None:
                spectrum = numpy.vstack([self.previous, spectrum])
            self.flux.append(numpy.maximum(0.0, numpy.diff(spectrum, axis=0)).sum(axis=1))
            self.previous = spectrum[-1:].copy()
        self.tail = data[count*HOP:].copy()

    @staticmethod
    def _mean_squares(rows):
        rows = rows.astype(numpy.float64)
        return [float(value) for value in (rows*rows).mean(axis=1)]

    def finish(self):
        """(flux at 200 values a second, loudness in dBFS every 0.5 s, duration in seconds, whole-file level in dBFS)."""
        squares = list(self.squares)
        if len(self.pending)*2 >= self.step:         # a last part of at least half a step is kept
            squares.extend(self._mean_squares(self.pending.reshape(1, -1)))
        flux = numpy.concatenate(self.flux) if self.previous is not None else numpy.zeros(0)
        whole = sum(self.squares)*self.step
        if len(self.pending):
            whole += float((self.pending.astype(numpy.float64)**2).sum())
        level = decibels(whole/self.samples) if self.samples else -120.0
        return flux, [round(decibels(value), 1) for value in squares], self.samples/RATE, level


def decibels(mean_square):
    return max(-120.0, 10.0*math.log10(mean_square)) if mean_square > 0 else -120.0


def frame_times(count):
    """The time each flux value stands for. Frame 0 is the 20 ms of silence put before the stream."""
    return numpy.arange(count)*(HOP/RATE)+LATENCY-WINDOW/RATE


# ---- tempo and beats from the envelope --------------------------------------------------------------------------------

def prepare(flux):
    """Flux with its 1 s moving average removed, cut off at zero and smoothed over 35 ms."""
    flux = numpy.asarray(flux, dtype=numpy.float64)
    half = int(round(BASELINE_SECONDS*FPS))//2
    total = numpy.concatenate([[0.0], numpy.cumsum(flux)])
    index = numpy.arange(len(flux))
    low, high = numpy.maximum(0, index-half), numpy.minimum(len(flux), index+half+1)
    lifted = numpy.maximum(0.0, flux-(total[high]-total[low])/(high-low))
    kernel = numpy.hanning(SMOOTH_FRAMES+2)[1:-1]
    return numpy.convolve(lifted, kernel/kernel.sum(), mode="same")


def autocorrelation(envelope):
    """Normalised autocorrelation of the envelope about its mean, for lags up to half its length; 1 at lag 0."""
    centred = envelope-envelope.mean()
    count = len(centred)
    size = 1 << int(math.ceil(math.log2(2*count)))
    raw = numpy.fft.irfft(numpy.abs(numpy.fft.rfft(centred, size))**2, size)[:count//2+1]
    if raw[0] <= 0:
        return numpy.zeros(count//2+1)
    return raw/(count-numpy.arange(count//2+1))*(count/raw[0])


def at(values, position):
    """Linear interpolation; 0 outside the values."""
    return numpy.interp(position, numpy.arange(len(values)), values, left=0.0, right=0.0)


def parabola(values, index):
    """Position of the peak of the parabola through a value and its two neighbours."""
    if index <= 0 or index >= len(values)-1:
        return float(index)
    a, b, c = float(values[index-1]), float(values[index]), float(values[index+1])
    bend = a-2*b+c
    return float(index) if bend >= 0 else index+max(-0.5, min(0.5, 0.5*(a-c)/bend))


def periodicity(correlation, period_frames):
    """Mean autocorrelation at 1 to 4 beat periods, negative values as 0. Fewer periods when the file is short."""
    values = [max(0.0, float(at(correlation, k*period_frames))) for k in (1, 2, 3, 4) if k*period_frames <= len(correlation)-1]
    return sum(values)/len(values) if values else 0.0


def fit_beats(envelope, times, period, phase, duration):
    """Match a constant grid to onset peaks and fit a line through the matches.

    Returns (period, phase, first index, last index, matched share, median distance in seconds), or None when fewer
    than 8 beats meet a peak.
    """
    step = HOP/RATE
    result = None
    running = numpy.concatenate([[0.0], numpy.cumsum(envelope)])
    for _ in range(4):
        reach = max(1, int(round(min(MATCH_SECONDS, MATCH_BEAT_SHARE*period)/step)))
        first = int(math.ceil((times[0]-phase)/period))
        last = int(math.floor((times[-1]-phase)/period))
        if last-first < 7:
            return None
        numbers = numpy.arange(first, last+1)
        centres = numpy.rint((phase+numbers*period-times[0])/step).astype(int)
        offsets = numpy.arange(-reach, reach+1)
        cells = numpy.clip(centres[:, None]+offsets[None, :], 0, len(envelope)-1)
        windows = envelope[cells]
        best = windows.argmax(axis=1)
        heights = windows[numpy.arange(len(numbers)), best]
        peaks = cells[numpy.arange(len(numbers)), best]
        # A beat is matched by a peak that is higher than its neighbours (the edge of the search window alone does
        # not count) and stands MATCH_HEIGHT times over the mean of the envelope across the beat around it.
        half = max(reach+1, int(round(0.5*period/step)))
        low, high = numpy.clip(centres-half, 0, len(envelope)), numpy.clip(centres+half+1, 0, len(envelope))
        around = (running[high]-running[low])/numpy.maximum(1, high-low)
        inner = (best > 0) & (best < len(offsets)-1)
        matched = (heights > MATCH_HEIGHT*around) & (heights > 0) & inner
        if matched.sum() < 8:
            return None
        where = numpy.array([times[0]+parabola(envelope, int(p))*step for p in peaks[matched]])
        which = numbers[matched]
        slope, intercept = numpy.polyfit(which.astype(numpy.float64), where, 1)
        distance = float(numpy.median(numpy.abs(where-(intercept+slope*which))))
        span = numbers[(numbers >= which[0]) & (numbers <= which[-1])]
        share = float(matched.sum())/len(span)
        result = (float(slope), float(intercept), int(which[0]), int(which[-1]), share, distance)
        if abs(slope-period) < 1e-9 and abs(intercept-phase) < 1e-7:
            break
        period, phase = float(slope), float(intercept)
    return result


def no_beat(reason, **detail):
    return dict(bpm=None, confidence=0.0, steady=False, reason=reason, range=list(RANGE), **detail), []


def tempo(flux, duration, level=0.0):
    """(tempo record, beat times) from a 200 Hz flux envelope. The record's `bpm` is None when there is no steady beat."""
    flux = numpy.asarray(flux, dtype=numpy.float64)
    if level <= SILENCE_DB or not len(flux) or float(flux.max()) <= 0:
        return no_beat("silence")
    if duration < MINIMUM_SECONDS:
        return no_beat(f"shorter than {MINIMUM_SECONDS:g} s")
    envelope = prepare(flux)
    total = float(envelope.sum())
    if total <= 0:
        return no_beat("no onsets")
    count = len(envelope)
    times = frame_times(count)
    correlation = autocorrelation(envelope)

    size = 1 << int(math.ceil(math.log2(max(4*count, 1 << 18))))
    strength = numpy.abs(numpy.fft.rfft(envelope, size))/total
    bins = numpy.arange(int(math.ceil(SCAN[0]/60*size/FPS)), int(math.floor(SCAN[1]/60*size/FPS))+1)
    bpm = bins*FPS/size*60
    repeat = numpy.maximum(0.0, at(correlation, FPS*60/bpm))
    prior = numpy.exp(-0.5*(numpy.log2(bpm/PRIOR_CENTRE)/PRIOR_OCTAVES)**2)
    both = strength[bins]*repeat
    if float(both.max()) <= 0:
        return no_beat("no repeating pulse", periodicity=0.0)
    clearest = float(strength[bins][int(both.argmax())])
    score = repeat*prior*numpy.minimum(1.0, strength[bins]/(LEVEL_SHARE*clearest))
    inside = (bpm >= RANGE[0]) & (bpm <= RANGE[1])
    overall = int(score.argmax())
    within = int(numpy.flatnonzero(inside)[score[inside].argmax()])
    if score[overall] <= 0:
        return no_beat("no repeating pulse", periodicity=0.0)
    chosen = within if score[within] >= 0.5*score[overall] else overall

    # The spectrum's own peak next to the chosen bin, to a fraction of a bin.
    near = numpy.flatnonzero(numpy.abs(bpm/bpm[chosen]-1) <= 0.02)
    top = int(bins[near[strength[bins[near]].argmax()]])
    spectrum_bpm = parabola(strength, top)*FPS/size*60
    period = 60.0/spectrum_bpm
    projection = complex((envelope*numpy.exp(-2j*numpy.pi*times/period)).sum())
    phase = (-math.atan2(projection.imag, projection.real)/(2*math.pi)*period) % period
    pulse = abs(projection)/total

    fitted = fit_beats(envelope, times, period, phase, duration)
    if fitted and fitted[4] >= MATCH_FLOOR:
        period, phase = fitted[0], fitted[1]
    final = 60.0/period
    regular = periodicity(correlation, period*FPS)

    # The autocorrelation's own peak near the longest whole number of beats that fits, as the second estimator.
    multiple = max([k for k in (1, 2, 3, 4) if k*period*FPS <= len(correlation)-2] or [1])
    lags = numpy.arange(max(1, int(0.97*multiple*period*FPS)), min(len(correlation)-1, int(math.ceil(1.03*multiple*period*FPS)))+1)
    correlation_bpm = None
    if len(lags):
        peak = int(lags[correlation[lags].argmax()])
        if lags[0] < peak < lags[-1] and correlation[peak] > 0:
            correlation_bpm = 60.0*FPS*multiple/parabola(correlation, peak)

    def relative(factor):
        other = final*factor
        if not SCAN[0] <= other <= SCAN[1]:
            return None
        return dict(bpm=round(other, 2), relativeScore=round(float(score[int(numpy.abs(bpm-other).argmin())]/score[chosen]), 3))

    fit = dict(
        periodicity=round(regular, 3), pulseClarity=round(pulse, 3),
        beatsMatched=round(fitted[4], 3) if fitted else 0.0,
        residualMs=round(fitted[5]*1000, 1) if fitted else None,
        estimators=dict(spectrumBpm=round(spectrum_bpm, 2), autocorrelationBpm=round(correlation_bpm, 2) if correlation_bpm else None,
                        regressionBpm=round(60.0/fitted[0], 2) if fitted else None),
        alternatives=[item for item in (relative(f) for f in (0.5, 2/3, 1.5, 2.0, 3.0, 1/3)) if item])

    if regular < PERIODICITY_FLOOR:
        return no_beat(f"no steady beat: the onset pattern does not repeat (periodicity {regular:.2f}, needs {PERIODICITY_FLOOR:.2f})", fit=fit)
    if not fitted or fitted[4] < MATCH_FLOOR:
        return no_beat("no steady beat: fewer than half of the beats of the best grid meet an onset", fit=fit)
    if correlation_bpm is None or abs(correlation_bpm/spectrum_bpm-1) > AGREEMENT:
        return no_beat("no steady beat: the two tempo estimators disagree", fit=fit)
    if fitted[5] > RESIDUAL_LIMIT:
        return no_beat(f"no steady beat: onsets drift from a constant-tempo grid (median {fitted[5]*1000:.0f} ms)", fit=fit)
    if not RANGE[0] <= final <= RANGE[1]:
        return no_beat(f"steady pulse outside the supported range of {RANGE[0]:g} to {RANGE[1]:g} bpm", outsideRangeBpm=round(final, 2), fit=fit)

    beats = [round(phase+k*period, 3) for k in range(fitted[2], fitted[3]+1) if 0 <= phase+k*period <= duration]
    confidence = round(max(0.0, min(1.0, regular*fitted[4])), 3)
    return dict(bpm=round(final, 2), confidence=confidence, steady=True, reason=None, range=list(RANGE), fit=fit), beats


def stored_envelope(flux):
    """The envelope for storage: the maximum of every 10 values (20 a second), scaled so that the largest is 1."""
    flux = numpy.asarray(flux, dtype=numpy.float64)
    if not len(flux) or flux.max() <= 0:
        return [0.0]*int(math.ceil(len(flux)/ONSET_STORE_FRAMES))
    padded = numpy.pad(flux, (0, -len(flux) % ONSET_STORE_FRAMES))
    return [round(float(value), 3) for value in padded.reshape(-1, ONSET_STORE_FRAMES).max(axis=1)/flux.max()]


def result(envelope):
    flux, loudness, duration, level = envelope.finish()
    record, beats = tempo(flux, duration, level)
    return dict(
        version=VERSION, sampleRate=RATE, durationSeconds=round(duration, 3), levelDb=round(level, 1), tempo=record, beats=beats,
        onset=dict(valuesPerSecond=FPS/ONSET_STORE_FRAMES, firstSeconds=round(LATENCY-WINDOW/RATE, 4), values=stored_envelope(flux)),
        loudness=dict(stepSeconds=LOUDNESS_STEP, unit="dBFS RMS", values=loudness))


def analyse_samples(samples, rate=RATE, block=BLOCK):
    """Analyse mono float samples already at 16 kHz, in blocks, exactly as the FFmpeg route does."""
    if rate != RATE:
        raise ValueError(f"Samples must be mono at {RATE} Hz")
    samples = numpy.asarray(samples, dtype=numpy.float32)
    if samples.ndim != 1:
        raise ValueError(f"Samples must be mono at {RATE} Hz")
    envelope = Envelope()
    for start in range(0, len(samples), block):
        envelope.feed(samples[start:start+block])
    return result(envelope)


# ---- files ------------------------------------------------------------------------------------------------------------

def blocks(source, ffmpeg="ffmpeg", block=BLOCK):
    """Mono 16 kHz float blocks of a file's first audio stream, read from FFmpeg as they are decoded."""
    command = [ffmpeg, "-nostdin", "-v", "error", "-i", str(source), "-map", "0:a:0", "-vn", "-ac", "1", "-ar", str(RATE), "-f", "f32le", "-"]
    with tempfile.TemporaryFile() as errors:
        try:
            process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=errors, stdin=subprocess.DEVNULL)
        except OSError as exc:
            raise ValueError(f"FFmpeg could not be started: {exc}") from exc
        try:
            rest = b""
            while True:
                data = process.stdout.read(block*4)
                if not data:
                    break
                data = rest+data
                usable = len(data)-len(data) % 4
                rest = data[usable:]
                if usable:
                    yield numpy.frombuffer(data[:usable], dtype="<f4")
            code = process.wait()
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
            process.stdout.close()
        if code:
            errors.seek(0)
            detail = errors.read().decode("utf-8", "replace").strip().splitlines()
            raise ValueError("Could not decode audio"+(f": {detail[-1][:300]}" if detail else ""))


def analyse_file(source, ffmpeg="ffmpeg", report=None):
    """Analyse a file without the cache."""
    envelope = Envelope()
    for number, block in enumerate(blocks(source, ffmpeg)):
        envelope.feed(block)
        if report and number % 64 == 0:
            report(None, f"decoded {envelope.samples/RATE:.0f} s")
    return result(envelope)


def file_sha(path):
    """SHA-256 of the whole file, the source identity the transcript stages use."""
    sha = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            sha.update(chunk)
    return sha.hexdigest()


def analyse(source, store=None, run_id=None, refresh=False, ffmpeg="ffmpeg"):
    """Music analysis of a file through the stage store: computed once per file content and algorithm version."""
    from .stages import Store
    source = Path(source).resolve()
    if not source.is_file():
        raise ValueError("Source file not found")
    own = store is None
    store = store or Store()
    run_id = run_id or uuid4().hex
    try:
        [key] = store.declare(run_id, [dict(source=file_sha(source), kind=KIND, settings=SETTINGS)])
        if refresh:
            store.invalidate(key, "refresh requested")
        state, value = store.execute(run_id, key, lambda report: analyse_file(source, ffmpeg, report), attempts=10**9)
        if state not in ("completed", "reused"):
            record = store.get(key) or {}
            store.finish(run_id, "failed", str(record.get("detail") or state)[:500])
            raise ValueError(f"Music analysis did not finish ({state}): {record.get('detail') or 'another process holds it'}")
        store.finish(run_id, "completed")
        return dict(value, stage=dict(key=key, state=state))
    finally:
        if own:
            store.close()


def summary(value):
    record = value["tempo"]
    return dict(durationSeconds=value["durationSeconds"], bpm=record["bpm"], confidence=record["confidence"], steady=record["steady"],
                reason=record["reason"], beats=len(value["beats"]), outsideRangeBpm=record.get("outsideRangeBpm"),
                fit=record.get("fit"), stage=value.get("stage"))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", type=Path)
    parser.add_argument("--json", action="store_true", help="Print the whole result, not the summary")
    parser.add_argument("--no-cache", action="store_true", help="Analyse without reading or writing the stage store")
    parser.add_argument("--refresh", action="store_true", help="Discard a stored result and analyse again")
    parser.add_argument("--store", type=Path, help="Stage store to use (default: the engine's own)")
    parser.add_argument("--output", type=Path, help="Also write the whole result to this file")
    args = parser.parse_args(argv)
    try:
        if args.no_cache:
            value = analyse_file(args.source)
        elif args.store:
            from .stages import Store
            with Store(args.store) as store:
                value = analyse(args.source, store=store, refresh=args.refresh)
        else:
            value = analyse(args.source, refresh=args.refresh)
    except ValueError as exc:
        print(str(exc))
        return 2
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(value, indent=1, sort_keys=True), encoding="utf-8")
    print(json.dumps(value if args.json else summary(value), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
