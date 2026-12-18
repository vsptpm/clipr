#!/usr/bin/env python3
"""Original vertical render: a fixed full-screen 9:16 window per shot, in one FFmpeg command.

    python render_v1.py SOURCE.mp4 analysis.json BADGE.png OUTPUT.mp4

The crop filter cannot change its size per frame but it can move: its x is an expression of the
frame number n, built here as a sum of  x_shot * between(n, first, last)  terms, one per shot.
"""
import json, subprocess, sys

SRC, ANALYSIS, BADGE, OUT = sys.argv[1:5]
SW, SH, FPS = 2880, 2160, 30
F0, F1 = 1398, 2205                      # 46.600 s to 73.500 s: 16 bars at 142.9 bpm
CW = 1216                                # 2160 * 9 / 16, rounded to an even number
T0, D = F0 / FPS, (F1 - F0) / FPS

terms = []
for s in json.load(open(ANALYSIS))["shots"]:
    a, b = max(s["start"], F0), min(s["end"], F1)
    if b <= a: continue
    if a - F0 <= 2: a = F0               # the first shot's flash frame belongs to it
    x = max(0, min(SW - CW, round(s["cx"] * SW - CW / 2))); x -= x % 2
    terms.append(f"{x}*between(n,{a - F0},{b - F0 - 1})")

graph = (f"[0:v]crop={CW}:{SH}:'{'+'.join(terms)}':0,scale=1080:1920:flags=lanczos[v0];"
         f"[v0][1:v]overlay=44:150,format=yuv420p[v];"
         f"[0:a]afade=t=in:d=0.008,afade=t=out:st={D - 0.008:.3f}:d=0.008[a]")
subprocess.run(["ffmpeg", "-v", "error", "-stats", "-y", "-ss", f"{T0:.4f}", "-t", f"{D:.4f}", "-i", SRC,
                "-i", BADGE, "-filter_complex", graph, "-map", "[v]", "-map", "[a]",
                "-c:v", "h264_videotoolbox", "-profile:v", "high", "-b:v", "10M", "-maxrate", "12M",
                "-bufsize", "20M", "-r", str(FPS), "-g", str(FPS),
                "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
                "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", OUT], check=True)
