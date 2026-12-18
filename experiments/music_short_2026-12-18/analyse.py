#!/usr/bin/env python3
"""Analysis for a beat-aligned vertical cut of a music video.

    python analyse.py SOURCE.mp4 WORKDIR [--face-model yunet.onnx]

Writes WORKDIR/analysis.json with: tempo and beat phase, shot cuts (exact frame numbers), the main
face position of every shot, and the frames on which burned-in yellow lyric text is on screen.
Needs ffmpeg on PATH, numpy and opencv-python. Reads the source only; never writes to it.
"""
import argparse, json, subprocess, sys, wave
from pathlib import Path
import numpy as np, cv2

PW, PH, FPS = 720, 540, 30          # proxy size; the source here is 4:3 at 30 fps


def run(*cmd):
    return subprocess.run(list(cmd), check=True, capture_output=True, text=True)


def make_proxy(src, work):
    """Small all-purpose copies: a 720x540 video for picture analysis and 16 kHz mono audio."""
    proxy, wav = work / "proxy.mp4", work / "audio.wav"
    if not proxy.exists():
        run("ffmpeg", "-v", "error", "-y", "-i", str(src), "-vf", f"scale={PW}:{PH}", "-c:v", "libx264",
            "-preset", "veryfast", "-crf", "23", "-g", "15", "-an", str(proxy))
    if not wav.exists():
        run("ffmpeg", "-v", "error", "-y", "-i", str(src), "-vn", "-ac", "1", "-ar", "16000", str(wav))
    return proxy, wav


# ---------------------------------------------------------------- beat
def onset_envelope(wav, hop=80, win=320):
    """Spectral flux: the summed positive change of the log magnitude spectrum, 200 values a second."""
    w = wave.open(str(wav))
    x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(float) / 32768
    sr = w.getframerate()
    frames = np.lib.stride_tricks.sliding_window_view(x, win)[::hop] * np.hanning(win)
    mag = np.abs(np.fft.rfft(frames, axis=1))
    flux = np.maximum(0, np.diff(np.log1p(50 * mag), axis=0)).sum(1)
    return flux, np.arange(len(flux)) * hop / sr, x, sr


def beat_grid(flux, t, t0, t1, lo=120, hi=160, step=0.05):
    """Tempo and phase by projecting the onset envelope on a complex sinusoid at each candidate tempo.

    The tempo with the largest projection wins; the angle of that projection gives the beat phase.
    Beat k is at phase + k * period. Only [t0, t1] is used, so pick a section with a steady groove.
    """
    seg = (t > t0) & (t < t1)
    o = flux[seg] - flux[seg].mean()
    best = max(((abs((o * np.exp(-2j * np.pi * t[seg] * b / 60)).sum()), b) for b in np.arange(lo, hi, step)))
    bpm = float(best[1]); period = 60 / bpm
    c = (o * np.exp(-2j * np.pi * t[seg] / period)).sum()
    phase = float((np.angle(c) / (2 * np.pi)) * period % period)
    return bpm, period, phase


def loudness(x, sr, step=0.5):
    """RMS level in dB per window: shows where the drop and the end of the music are."""
    h = int(sr * step)
    return [round(float(20 * np.log10(np.sqrt(np.mean(x[i:i + h] ** 2)) + 1e-9)), 1) for i in range(0, len(x) - h, h)]


# ---------------------------------------------------------------- shots
def detect_cuts(proxy, threshold=0.255, min_gap=0.15):
    """FFmpeg scene score, then each cut snapped to the frame with the largest picture change nearby.

    The scene score alone lands a frame early or late on fast dance footage, and whip pans score like
    cuts between 0.18 and 0.25, so the threshold is 0.255 (tuned on this film: its weakest real cut scores 0.26, its strongest whip pan 0.25)
    and cuts closer than min_gap are merged. Check the result against a contact sheet on other footage.
    """
    err = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(proxy), "-vf",
                          f"select='gt(scene,{threshold})',showinfo", "-an", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    times = [float(p.split("pts_time:")[1].split()[0]) for p in err.splitlines() if "pts_time:" in p]
    kept = []
    for s in times:
        if not kept or s - kept[-1] >= min_gap:
            kept.append(s)
    cap = cv2.VideoCapture(str(proxy)); frames = []
    for s in kept:
        guess = round(s * FPS); best = (0, guess)
        cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, guess - 3)); prev = None
        for f in range(max(0, guess - 3), guess + 3):
            ok, im = cap.read()
            if not ok: break
            g = cv2.cvtColor(cv2.resize(im, (180, 135)), cv2.COLOR_BGR2GRAY).astype(float)
            if prev is not None:
                d = float(np.abs(g - prev).mean())
                if d > best[0]: best = (d, f)     # f is the first frame of the new shot
            prev = g
        frames.append(best[1])
    return sorted(set(frames))


def face_positions(proxy, cuts, model, total):
    """Per shot: the median horizontal centre (0..1) of the largest face, on every second frame.

    A value outside 0.36..0.64 is treated as a bystander in a crowd shot and replaced by the centre,
    because in this film the lead is always near the middle. Shots with no face also use the centre.
    """
    det = cv2.FaceDetectorYN.create(str(model), "", (PW, PH), 0.6, 0.3, 50)
    cap = cv2.VideoCapture(str(proxy)); out = []
    edges = [0] + cuts + [total]
    for a, b in zip(edges, edges[1:]):
        xs = []
        for f in range(a + 1, b - 1, 2):
            cap.set(cv2.CAP_PROP_POS_FRAMES, f); ok, im = cap.read()
            if not ok: break
            _, faces = det.detect(im)
            if faces is not None:
                fa = max(faces, key=lambda r: r[2] * r[3]); xs.append((fa[0] + fa[2] / 2) / PW)
        n = max(1, (b - a - 2) // 2)
        raw = float(np.median(xs)) if len(xs) >= max(2, 0.3 * n) else None
        cx = raw if raw is not None and 0.36 <= raw <= 0.64 else 0.5
        out.append(dict(start=a, end=b, face=None if raw is None else round(raw, 3), cx=round(cx, 3),
                        hits=f"{len(xs)}/{n}"))
    return out


# ---------------------------------------------------------------- burned-in lyric text
def lyric_frames(proxy, f0, f1):
    """Frames with saturated yellow text, and its horizontal extent (0..1).

    A colour mask (hue 20..34, saturation > 150, value > 170 in OpenCV HSV) after a 3x3 opening.
    It finds *when* the words are on screen reliably; the extents are noisy (glow, fly-in outlines,
    warm lights), so the final widths were read off enlarged frames and set by hand in the render.
    """
    cap = cv2.VideoCapture(str(proxy)); cap.set(cv2.CAP_PROP_POS_FRAMES, f0); out = {}
    for f in range(f0, f1):
        ok, im = cap.read()
        if not ok: break
        hsv = cv2.cvtColor(im, cv2.COLOR_BGR2HSV)
        m = ((hsv[..., 0] > 20) & (hsv[..., 0] < 34) & (hsv[..., 1] > 150) & (hsv[..., 2] > 170)).astype(np.uint8)
        m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        xs = np.where(m.sum(0) >= 3)[0]; ys = np.where(m.sum(1) >= 6)[0]
        if m.sum() >= 500 and len(xs) >= 25 and len(ys) >= 8 and xs.max() - xs.min() > 0.2 * PW:
            out[f] = [round(xs.min() / PW, 2), round(xs.max() / PW, 2), round(ys.min() / PH, 2), round(ys.max() / PH, 2)]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source"); ap.add_argument("workdir")
    ap.add_argument("--face-model", default=str(Path.home() / "Clipr/models/face_detection_yunet_2026may.onnx"))
    ap.add_argument("--groove", nargs=2, type=float, default=[45, 82.5], help="steady section used for tempo")
    a = ap.parse_args()
    work = Path(a.workdir); work.mkdir(parents=True, exist_ok=True)
    proxy, wav = make_proxy(Path(a.source), work)
    flux, t, x, sr = onset_envelope(wav)
    bpm, period, phase = beat_grid(flux, t, *a.groove)
    cuts = detect_cuts(proxy)
    total = int(cv2.VideoCapture(str(proxy)).get(cv2.CAP_PROP_FRAME_COUNT))
    shots = face_positions(proxy, cuts, a.face_model, total)
    for s in shots:                                   # where each cut falls on the beat grid
        k = (s["start"] / FPS - phase) / period
        s["beat"] = round(k, 2); s["offBeatMs"] = round(((k + 0.5) % 1 - 0.5) * period * 1000)
    result = dict(fps=FPS, bpm=round(bpm, 2), beatSeconds=round(period, 4), barSeconds=round(4 * period, 4),
                  beatPhase=round(phase, 3), rmsDbPerHalfSecond=loudness(x, sr), shots=shots,
                  lyricFrames=lyric_frames(proxy, 0, total))
    (work / "analysis.json").write_text(json.dumps(result, indent=1))
    print(f"bpm {bpm:.2f}  beat {period:.4f}s  bar {4*period:.4f}s  phase {phase:.3f}s  shots {len(shots)}")


if __name__ == "__main__":
    sys.exit(main())
