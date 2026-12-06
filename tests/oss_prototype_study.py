"""Repeat the local research probes on saved rights-cleared fixture media and reports."""
import json
import os
import threading
import time
from pathlib import Path
from statistics import median
from unittest.mock import patch

import cv2
import numpy as np
import psutil

from engine import active_speaker, evidence_coverage, media, reframe

STORAGE = Path("storage")
VALIDATION = STORAGE/"validation"
INDEX_DIR = VALIDATION/"evidence-coverage"
PHASE2 = STORAGE/"phase2-bench"


def measure(call):
    """CPU in the caller plus a lower bound for child processes sampled every 10 ms."""
    process = psutil.Process()
    children = {}
    done = threading.Event()

    def sample():
        while not done.wait(0.01):
            for child in process.children(recursive=True):
                try:
                    cpu = child.cpu_times()
                    children[child.pid] = cpu.user+cpu.system
                except psutil.Error:
                    continue

    monitor = threading.Thread(target=sample, daemon=True)
    start, cpu_start = time.perf_counter(), time.process_time()
    monitor.start()
    try:
        result = call()
    finally:
        done.set()
        monitor.join()
    trace = dict(wall=round(time.perf_counter()-start, 4), cpuLowerBound=round(time.process_time()-cpu_start+sum(children.values()), 4))
    return result, trace


def speaker_control():
    source = PHASE2/"wikitongues-ml.mp4"
    model = PHASE2/"yunet.onnx"
    clip = dict(startSeconds=0, endSeconds=60)
    metadata = media.probe(source)
    report = {}
    cv2.setNumThreads(1)
    for mode in ("0", "1"):
        times = []
        with patch.dict(os.environ, {"CLIPR_FACE_MODEL": str(model), "CLIPR_ACTIVE_SPEAKER": mode}):
            for _ in range(3):
                split = {}
                (points, warning), elapsed = measure(lambda: reframe.track_faces(source, metadata, clip, two_subjects=split))
                times.append(elapsed)
        movement = [abs(b[1]-a[1]) for a, b in zip(points, points[1:])]
        report[mode] = dict(**{key: median(row[key] for row in times) for key in times[0]}, points=points,
                            split=split, warning=warning, cropPath=sum(movement), maxStep=max(movement, default=0))
    invalid_regions = 0
    real_face_pair = active_speaker.face_pair

    def with_empty_background(detector, frame):
        class CandidateControl:
            def detect(self, image):
                nonlocal invalid_regions
                code, faces = detector.detect(image)
                if faces is not None and len(faces) == 1:
                    height, width = frame.shape
                    dummy = np.array([width*.78, height*.18, width*.12, height*.25, *([0]*10), .99], dtype=np.float32)
                    faces = np.vstack((faces, dummy))
                    invalid_regions += 1
                return code, faces

        return real_face_pair(CandidateControl(), frame)

    with patch.object(active_speaker, "face_pair", side_effect=with_empty_background):
        shots = active_speaker.inspect(source, metadata, clip, model)
    accepted = sum(v is not None for shot in shots for v in shot["votes"])
    report.update(windows=sum(len(shot["votes"]) for shot in shots), acceptedVotes=accepted, invalidRegions=invalid_regions,
                  falseSwitches=sum(a != b for shot in shots for a, b in zip(shot["held"], shot["held"][1:])
                                    if a is not None and b is not None),
                  sameFallback=report["0"]["points"] == report["1"]["points"] and report["0"]["split"] == report["1"]["split"])
    assert invalid_regions > 0 and not accepted and report["sameFallback"]
    return report


def coverage_control():
    frozen = json.loads((INDEX_DIR/"evaluation.json").read_text(encoding="utf-8"))
    sources = {
        "travel": ("analysis/travel.json", "temporal-live/travel-control.json", "temporal-live/travel-trial.json",
                   "observation-contract/travel-v2-live.json"),
        "food": ("analysis/food.json", "temporal-live/food-control.json", "temporal-live/food-trial.json"),
    }
    events = {"travel": {"arch": (102.533333, 115.833333)},
              "food": {"plating": (152.4, 163.72), "dish": (163.72, 177.28)}}
    results = []
    for title, reports in sources.items():
        index = json.loads((INDEX_DIR/f"{title}.index.json").read_text(encoding="utf-8"))
        signals, cost = measure(lambda: evidence_coverage.visual_priority(index, VALIDATION/"media"/f"{title}.mp4"))
        for report in reports:
            saved = json.loads((VALIDATION/report).read_text(encoding="utf-8"))
            coverage = evidence_coverage.build(index, saved)
            original = [[w["startSeconds"], w["endSeconds"], w["score"], w["section"], w["reasons"]]
                        for w in coverage["targets"]["windows"]]
            assert original == frozen[report]["targets"], f"Frozen EVD-022 baseline drifted: {report}"
            for count in (2, 4, 6):
                for mode in ("baseline", "visual"):
                    choice, ranking_cost = measure(lambda: evidence_coverage.targets(coverage, count, count*15,
                                                     visual=signals if mode == "visual" else None))
                    windows = [[w["startSeconds"], w["endSeconds"]] for w in choice["windows"]]
                    result = {}
                    for name, (a, b) in events[title].items():
                        covered = evidence_coverage.overlap(windows, a, b)
                        result[name] = dict(start=any(x <= a < y for x, y in windows), seconds=round(covered, 3),
                                            fraction=round(covered/(b-a), 4), full=covered >= b-a-1e-6)
                    results.append(dict(source=title, report=report, count=count, mode=mode, windows=windows,
                                        seconds=choice["totalSeconds"], events=result, rankingCost=ranking_cost,
                                        extractionCost=cost if mode == "visual" else None))
    return results


if __name__ == "__main__":
    destination = VALIDATION/"oss-prototypes"/"local-study.json"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(dict(speaker=speaker_control(), coverage=coverage_control()), indent=2), encoding="utf-8")
    print(destination)
