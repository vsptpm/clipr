"""Frozen visual-priority comparison on new, labelled synthetic fixtures."""
import hashlib
import json
import subprocess
import time
from pathlib import Path

import numpy as np

from engine import evidence_coverage, shot_index

FREEZE = {
    "engine/evidence_coverage.py": "8a9695295bf83d432e374b9ca692195bbcfc140f42086b6ededcf6420322e1fb",
    "engine/shot_index.py": "5e1b9dc4f621e193e59a0e4183521ed1f6ac8c86a8fd97f65fcbf9228dfdbc91",
}
BUDGETS = ((2, 30), (4, 60), (6, 90))
CASES = {
    # Cut positions and independently authored labels. No event label is passed to either ranker.
    "quiet-before-tail": dict(cuts=(0, 12, 27, 43, 60, 81, 96), busy=(1, 3, 5),
                              events=((67, 71, "late-low-motion"), (30, 34, "quiet-middle"))),
    "late-after-busy": dict(cuts=(0, 16, 32, 45, 66, 90), busy=(0, 2, 3),
                            events=((76, 82, "late-low-motion"), (19, 25, "quiet-opening"))),
    "small-reveal-middle": dict(cuts=(0, 11, 29, 52, 73, 86, 102), busy=(1, 3, 5),
                                events=((37, 43, "quiet-middle"), (77, 81, "late-low-motion"))),
}
RATE, SIZE = 10, (160, 90)


def generate(path, definition):
    cuts, events, busy = definition["cuts"], definition["events"], definition["busy"]
    width, height = SIZE
    x = np.arange(width)
    args = ["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s",
            f"{width}x{height}", "-framerate", str(RATE), "-i", "-", "-c:v", "libx264", "-threads", "1",
            "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", str(path)]
    with subprocess.Popen(args, stdin=subprocess.PIPE) as encoder:
        for scene, (start, stop) in enumerate(zip(cuts, cuts[1:])):
            for frame in range(start*RATE, stop*RATE):
                background = [48, 144, 92, 183, 68, 164][scene]
                image = np.full((height, width), background, dtype=np.uint8)
                if scene in busy:
                    image[:, :] = np.where((x+frame*7)//9%2, background+42, background-34)
                    image[15:55, (frame*3)%(width-35):][:, :35] = 226
                else:
                    image[18:40, 68:94] = background+20
                if any(a*RATE <= frame < b*RATE for a, b, _ in events):
                    image[43:49, 81:89] = background+32
                encoder.stdin.write(image.tobytes())
        encoder.stdin.close()
        if encoder.wait():
            raise ValueError("FFmpeg could not write the held-back fixture")


def run(out):
    for path, expected in FREEZE.items():
        if hashlib.sha256(Path(path).read_bytes()).hexdigest() != expected:
            raise ValueError(f"Frozen scorer changed: {path}")
    out.mkdir(parents=True, exist_ok=True)
    records = []
    for name, definition in CASES.items():
        source = out/f"{name}.mp4"
        generate(source, definition)
        index = shot_index.build(source, video_id=name)
        duration = definition["cuts"][-1]
        coverage = evidence_coverage.build(index, dict(videoId=name, sourceDurationSeconds=duration))
        start = time.perf_counter()
        visual = evidence_coverage.visual_priority(index, source)
        extraction = time.perf_counter()-start
        for count, seconds in BUDGETS:
            for mode, signal in (("baseline", None), ("visual", visual)):
                start = time.perf_counter()
                targets = evidence_coverage.targets(coverage, count, seconds, visual=signal)
                ranking = time.perf_counter()-start
                spans = [(w["startSeconds"], w["endSeconds"]) for w in targets["windows"]]
                labels = [dict(kind=kind, start=any(x <= a < y for x, y in spans),
                               share=round(evidence_coverage.overlap(spans, a, b)/(b-a), 6))
                          for a, b, kind in definition["events"]]
                distraction = sum(evidence_coverage.overlap(spans, definition["cuts"][i], definition["cuts"][i+1])
                                  for i in definition["busy"])
                records.append(dict(fixture=name, sha256=index["source"]["sha256"], budget=count, mode=mode, windows=spans,
                                    seconds=targets["totalSeconds"], events=labels, distractorSeconds=round(distraction, 6),
                                    visualExtractionSeconds=extraction if signal else 0, rankingSeconds=ranking))
    (out/"comparison.json").write_text(json.dumps(dict(freeze=FREEZE, records=records), indent=2), encoding="utf-8")


if __name__ == "__main__":
    run(Path("storage/validation/visual-holdback"))
