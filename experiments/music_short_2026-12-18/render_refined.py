#!/usr/bin/env python3
"""Refined vertical render: full-screen 9:16, widening smoothly only while burned-in lyric words show.

    python render_refined.py SOURCE.mp4 WORKDIR/analysis.json OUTPUT.mp4

Every frame shows a window of the source that is `w` of its width, centred on `c` (both 0..1):
  w = 0.4222 (9:16 of a 4:3 frame)  -> the picture fills 1080x1920 ("full")
  w larger                          -> the picture is 1080 wide and less tall, centred on a blurred,
                                       darkened copy of itself
`w` and `c` only ever change in two ways: instantly on a cut of the film, or eased (smoothstep) over
10 to 14 frames inside a shot. The audio is the original, continuous, so picture and sound stay in sync.
Frames are decoded and encoded by FFmpeg (VideoToolbox); only the per-frame geometry is done here.
"""
import json, subprocess, sys
from pathlib import Path
import numpy as np, cv2

SRC, ANALYSIS, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
SW, SH, OW, OH, FPS = 2880, 2160, 1080, 1920, 30
F0, F1 = 1398, 2205                 # the 16-bar chorus: 46.600 s to 73.500 s, both on a cut and a bar line
FULL = OW / OH * SH / SW            # 0.4222: the widest window that still fills the screen

# Window needed for each lyric word, read off enlarged frames (word extent plus a small margin):
#   NAMUKKONNU 0.08-0.89 of the width, KOODANDE? 0.25-0.75, HAPPY / NEW YEAR 0.18-0.80.
NAM, KOO, HNY = (0.84, 0.485), (0.56, 0.50), (0.66, 0.49)
# (source frame, state, frames to ease). 0 frames = the change sits on a cut of the film.
EVENTS = [
    (1398, NAM, 0),      # chorus starts on the lyric: NAMUKKONNU flies in from frame 1400
    (1418, KOO, 10),     # push in as KOODANDE? replaces it (on screen 1419-1449)
    (1450, None, 0),     # cut to Santa: full screen
    (1586, NAM, 12),     # ease out before NAMUKKONNU flies in at 1596 (settled 1605)
    (1617, KOO, 10),     # the film cuts to the garden at 1615 but NAMUKKONNU lingers 2 frames; then KOODANDE? to 1647
    (1684, HNY, 10),     # HAPPY appears at the top from 1693, NEW YEAR at the bottom until 1745
    (1746, None, 14),    # ease back to full screen
    (1789, NAM, 0),      # cut: NAMUKKONNU from 1796
    (1826, KOO, 0),      # cut: KOODANDE? 1826-1853, across the cut at 1840
    (1856, None, 0),     # cut: full screen
    (1996, NAM, 0),      # cut: NAMUKKONNU from 1998
    (2030, KOO, 0),      # cut: KOODANDE? until 2049
    (2050, None, 14),    # ease back, arriving on the cut at 2064
]


def shot_centres():
    """Full-screen window centre per shot: the lead's face position from analyse.py."""
    shots = [s for s in json.load(open(ANALYSIS))["shots"] if s["end"] > F0 and s["start"] < F1]
    return [(max(s["start"], F0) if s["start"] > F0 + 2 else F0, s["cx"]) for s in shots]


def geometry():
    """(w, c) for every frame of the cut."""
    centres = shot_centres()
    def full_c(f):
        return [c for a, c in centres if a <= f][-1]
    out, cur, anim, ev = [], (FULL, full_c(F0)), None, list(EVENTS)
    for f in range(F0, F1):
        if ev and ev[0][0] == f:
            _, state, n = ev.pop(0)
            anim = dict(start=f, n=n, frm=cur, to=state)
        if anim:
            to = anim["to"] or (FULL, full_c(f))
            k = 1.0 if anim["n"] == 0 else min(1.0, (f - anim["start"]) / anim["n"])
            k = k * k * (3 - 2 * k)                                   # smoothstep
            cur = (anim["frm"][0] + (to[0] - anim["frm"][0]) * k, anim["frm"][1] + (to[1] - anim["frm"][1]) * k)
            if k >= 1.0 and anim["to"] is not None: anim = None
            # an animation towards "full" stays active so the centre follows each new shot on its cut
        w, c = cur
        c = min(max(c, w / 2), 1 - w / 2)                             # keep the window inside the picture
        out.append((w, c))
    return out


def make_badge(size=250):
    """The film's own title badge: a circle cut from the title card at 13.30 s, with a soft edge."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", "13.30", "-i", SRC, "-frames:v", "1", "-vf",
                          "crop=1760:1760:560:240", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                         check=True, capture_output=True).stdout
    im = np.frombuffer(raw, np.uint8).reshape(1760, 1760, 3)
    yy, xx = np.mgrid[:1760, :1760]
    alpha = np.clip((868 - np.hypot(xx - 880, yy - 880)) / 3, 0, 1).astype(np.float32)
    im = cv2.resize(im, (size, size), interpolation=cv2.INTER_AREA)
    alpha = cv2.resize(alpha, (size, size), interpolation=cv2.INTER_AREA)[..., None]
    return im.astype(np.float32), alpha


def main():
    geo = geometry(); n = F1 - F0; t0 = F0 / FPS; dur = n / FPS
    badge, alpha = make_badge(); bx, by, bs = 44, 150, badge.shape[0]
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-hwaccel", "videotoolbox", "-ss", f"{t0:.4f}", "-i", SRC,
                            "-frames:v", str(n), "-vf", "scale=in_color_matrix=bt709:in_range=tv,format=bgr24",
                            "-f", "rawvideo", "-"], stdout=subprocess.PIPE)
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{OW}x{OH}",
                            "-r", str(FPS), "-i", "-", "-ss", f"{t0:.4f}", "-t", f"{dur:.4f}", "-i", SRC,
                            "-filter_complex",
                            "[0:v]scale=out_color_matrix=bt709:out_range=tv,format=yuv420p[v];"
                            f"[1:a]afade=t=in:d=0.008,afade=t=out:st={dur-0.008:.3f}:d=0.008[a]",
                            "-map", "[v]", "-map", "[a]", "-c:v", "h264_videotoolbox", "-profile:v", "high",
                            "-b:v", "10M", "-maxrate", "12M", "-bufsize", "20M", "-r", str(FPS), "-g", str(FPS),
                            "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
                            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", OUT],
                           stdin=subprocess.PIPE)
    size = SW * SH * 3
    for i, (w, c) in enumerate(geo):
        buf = dec.stdout.read(size)
        if len(buf) < size: raise SystemExit(f"source ended at frame {i}")
        src = np.frombuffer(buf, np.uint8).reshape(SH, SW, 3)
        cw = int(round(w * SW / 2)) * 2
        x0 = int(round(min(max(c * SW - cw / 2, 0), SW - cw)))
        ph = OH if w <= FULL + 1e-6 else int(round(OW * SH / cw / 2)) * 2
        pic = cv2.resize(src[:, x0:x0 + cw], (OW, ph), interpolation=cv2.INTER_AREA)
        if ph >= OH:
            frame = pic[(ph - OH) // 2:(ph - OH) // 2 + OH].copy()
        else:
            fw = int(FULL * SW); fx = int(min(max(c * SW - fw / 2, 0), SW - fw))
            bg = cv2.resize(src[:, fx:fx + fw], (135, 240), interpolation=cv2.INTER_AREA)
            bg = cv2.resize(cv2.GaussianBlur(bg, (0, 0), 5), (OW, OH), interpolation=cv2.INTER_CUBIC)
            frame = (bg * 0.5).astype(np.uint8)
            y = (OH - ph) // 2
            frame[y:y + ph] = pic
        roi = frame[by:by + bs, bx:bx + bs].astype(np.float32)
        frame[by:by + bs, bx:bx + bs] = (roi * (1 - alpha) + badge * alpha).astype(np.uint8)
        enc.stdin.write(frame.tobytes())
    enc.stdin.close(); dec.stdout.close()
    if enc.wait() != 0: raise SystemExit("encode failed")
    Path(OUT).with_suffix(".geometry.json").write_text(json.dumps(
        [dict(frame=F0 + i, w=round(w, 4), c=round(c, 4)) for i, (w, c) in enumerate(geo)]))
    print("wrote", OUT, n, "frames")


if __name__ == "__main__":
    main()
