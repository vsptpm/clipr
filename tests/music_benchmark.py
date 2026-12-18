"""Music Short benchmark (EVL-027): score framings of a music film against hand-made references.

    python tests/music_benchmark.py verify                 check the media hashes in examples/music-fixtures.json
    python tests/music_benchmark.py lead                   per-frame lead face boxes from the hand marks (needs YuNet)
    python tests/music_benchmark.py shots                  Clipr's shot index against the hand-verified cuts
    python tests/music_benchmark.py audio                  tempo by autocorrelation, independent of the experiment
    python tests/music_benchmark.py clipr auto|track|center|fit     plan and export one Clipr layout, unchanged code
    python tests/music_benchmark.py bench                  the four layouts under /usr/bin/time (macOS and Linux)
    python tests/music_benchmark.py score                  metrics for the reference exports and every Clipr layout

Evaluation only. It imports the engine read-only, never starts Studio, makes no provider request and keeps every
file it writes under storage/validation/music (ignored by Git), including a private CLIPR_STATE_DIR, so the live
storage and its queue are not touched. Media is found through the manifest; `--root` names another folder to resolve
localPath against. Nothing in the engine or Studio imports this file.

A framing is described per frame by a window on the source: `w`, the part of the source width that is shown, and `c`,
its centre, both 0..1. A 9:16 output of a source with aspect A is full screen when w = (9/16)/A; a wider window shows
the picture 1080 wide and less tall. Every metric below is computed from that description and the reference file,
so two renderers are compared by what they show, not by how they encode.
"""
import argparse
import hashlib
import json
import os
import statistics
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT/"examples"/"music-fixtures.json"
REFERENCE = ROOT/"examples"/"music-eastern-reference.json"
LEAD = ROOT/"examples"/"music-eastern-lead-faces.json"
PROXY_WIDTH, PROXY_HEIGHT = 720, 540


def folder(root):
    path = root/"storage"/"validation"/"music"
    path.mkdir(parents=True, exist_ok=True)
    return path


def isolate(root):
    """Private engine state and no bytecode in the checkout; called before the engine is imported."""
    os.environ["CLIPR_STATE_DIR"] = str(folder(root)/"state")
    os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(ROOT))


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def media(root, name):
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    for item in manifest["sources"]+manifest["referenceExports"]:
        if item["id"] == name:
            path = root/item["localPath"]
            if item.get("role") == "holdout":
                raise SystemExit(f"{name} is the holdout: it is not opened before the acceptance run")
            if not path.is_file():
                raise SystemExit(f"{path} is missing; copy the file there (it is never in Git)")
            if sha256(path) != item["sha256"]:
                raise SystemExit(f"{path} is not the file the manifest names")
            return path, item
    raise SystemExit(f"Unknown media id {name}")


def proxy(root):
    """A 720x540 copy for picture measurements, made once."""
    source, _ = media(root, "eastern-part1")
    target = folder(root)/"proxy.mp4"
    if not target.exists():
        subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(source), "-vf",
                        f"scale={PROXY_WIDTH}:{PROXY_HEIGHT}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                        "-g", "15", "-an", str(target)], check=True)
    return target


def face_model():
    path = Path(os.getenv("CLIPR_FACE_MODEL", Path.home()/"Clipr"/"models"/"face_detection_yunet_2026may.onnx"))
    if not path.is_file():
        raise SystemExit("Set CLIPR_FACE_MODEL to the YuNet model file")
    os.environ["CLIPR_FACE_MODEL"] = str(path)
    return path


# ------------------------------------------------------------------ references
def lead(root):
    """The YuNet face nearest each shot's hand mark, on every frame of the window."""
    import cv2
    reference = json.loads(REFERENCE.read_text(encoding="utf-8"))
    detector = cv2.FaceDetectorYN.create(str(face_model()), "", (PROXY_WIDTH, PROXY_HEIGHT), 0.6, 0.3, 50)
    capture = cv2.VideoCapture(str(proxy(root)))
    boxes, summary = {}, []
    for shot in reference["lead"]["shots"]:
        capture.set(cv2.CAP_PROP_POS_FRAMES, shot["startFrame"])
        found = []
        for frame in range(shot["startFrame"], shot["endFrame"]):
            ok, picture = capture.read()
            if not ok:
                break
            _, faces = detector.detect(picture)
            best = None
            for face in faces if faces is not None else []:
                x, y, w, h = (float(value) for value in face[:4])
                centre = (x+w/2)/PROXY_WIDTH
                if abs(centre-shot["centreMark"]) <= 0.15 and (best is None or abs(centre-shot["centreMark"]) < best[0]):
                    best = (abs(centre-shot["centreMark"]), [round(x/PROXY_WIDTH, 4), round(y/PROXY_HEIGHT, 4),
                                                             round(w/PROXY_WIDTH, 4), round(h/PROXY_HEIGHT, 4)])
            if best:
                boxes[frame] = best[1]
                found.append(best[1][0]+best[1][2]/2)
        frames = shot["endFrame"]-shot["startFrame"]
        summary.append(dict(startFrame=shot["startFrame"], lead=shot["lead"], mark=shot["centreMark"],
                            framesWithBox=len(found), frames=frames,
                            medianCentre=round(statistics.median(found), 3) if found else None))
    LEAD.write_text(json.dumps(dict(
        about="Lead face box per frame as [left, top, width, height] of the source picture (0..1). Identity from the "
              "hand marks in music-eastern-reference.json; the box is the YuNet detection nearest the mark within 0.15. "
              "Frames with no such detection are absent and are not scored.",
        shots=summary, boxes=boxes), indent=None, separators=(",", ":")), encoding="utf-8")
    for row in summary:
        print(row)
    print("frames with a lead box:", len(boxes), "of", reference["window"]["endFrame"]-reference["window"]["startFrame"])


def shots(root):
    isolate(root)
    from engine import shot_index
    source, _ = media(root, "eastern-part1")
    reference = json.loads(REFERENCE.read_text(encoding="utf-8"))
    cuts = reference["cuts"]["firstFrameOfNewShot"]
    started = time.monotonic()
    measured = shot_index.measure(source, shot_index.SETTINGS)
    index = shot_index.load(source, refresh=True)
    seconds = time.monotonic()-started
    scores, settings, fps = measured["scores"], shot_index.SETTINGS, reference["fps"]
    window = round(settings["isolationWindowSeconds"]*fps)
    found = {item["frame"] for item in index["boundaries"]}
    first, last = reference["window"]["startFrame"], reference["window"]["endFrame"]
    rows = []
    for frame in cuts:
        around = max(scores[other] for other in range(frame-window, frame+window+1) if other != frame)
        rows.append(dict(frame=frame, seconds=round(frame/fps, 3), score=round(scores[frame], 3),
                         strongestNeighbour=round(around, 3), ratio=round(scores[frame]/around, 2),
                         found=frame in found,
                         why=None if frame in found else
                         f"score below cutCertain {settings['cutCertain']} and below {settings['isolationRatio']} x neighbour"))
    extra = sorted(frame for frame in found if first < frame < last and frame not in cuts)
    quiet = sorted(scores[frame] for frame in range(first+2, last) if all(abs(frame-cut) > 1 for cut in cuts))
    result = dict(settings=settings, seconds=round(seconds, 1), cuts=rows, found=sum(row["found"] for row in rows),
                  reference=len(rows), boundariesNotInReference=extra,
                  nonCutScores=dict(median=round(statistics.median(quiet), 3), p95=round(quiet[int(.95*len(quiet))], 3),
                                    highest=round(quiet[-1], 3)),
                  lowestCutScore=min(row["score"] for row in rows))
    (folder(root)/"shots.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    for row in rows:
        print(row)
    print({key: value for key, value in result.items() if key not in ("cuts", "settings")})


def audio(root):
    """Bar and beat period from autocorrelation of onset envelopes in three bands. Shares no code with the experiment."""
    import numpy
    source, _ = media(root, "eastern-part1")
    reference = json.loads(REFERENCE.read_text(encoding="utf-8"))
    rate, window, hop = 16000, 1024, 80
    raw = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", str(source), "-vn", "-ac", "1", "-ar", str(rate),
                          "-f", "f32le", "-"], check=True, capture_output=True).stdout
    samples = numpy.frombuffer(raw, dtype=numpy.float32).astype(float)
    frames = numpy.lib.stride_tricks.sliding_window_view(samples, window)[::hop]*numpy.hanning(window)
    spectrum = numpy.abs(numpy.fft.rfft(frames, axis=1))
    frequency = numpy.fft.rfftfreq(window, 1/rate)
    times = (numpy.arange(len(spectrum))*hop+window/2)/rate
    section = reference["sections"]["loudSection"]
    inside = (times > section["startSeconds"]) & (times < section["endSeconds"]-1)
    result = dict(section=[section["startSeconds"], section["endSeconds"]-1], bands={})
    for name, (low, high) in {"40-160 Hz": (40, 160), "0.2-2 kHz": (200, 2000), "4-8 kHz": (4000, 8000)}.items():
        band = spectrum[:, (frequency >= low) & (frequency < high)].sum(1)
        onset = numpy.maximum(0, numpy.diff(numpy.log1p(20*band), prepend=0))[inside]
        onset = onset-onset.mean()
        power = float((onset*onset).sum())

        def correlation(lag):
            shift = int(round(lag*rate/hop))
            return float((onset[:-shift]*onset[shift:]).sum()/power)
        bars = numpy.arange(1.2, 2.4, 0.005)
        beats = numpy.arange(0.15, 0.6, 0.0025)
        bar = float(bars[int(numpy.argmax([correlation(lag) for lag in bars]))])
        beat = float(beats[int(numpy.argmax([correlation(lag) for lag in beats]))])
        result["bands"][name] = dict(barLagSeconds=round(bar, 3), barCorrelation=round(correlation(bar), 2),
                                     shortLagSeconds=round(beat, 4), bpmFromBar=round(240/bar, 2))
    result["referenceBpm"] = reference["tempo"]["bpm"]
    (folder(root)/"audio.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(json.dumps(result, indent=1))


# ------------------------------------------------------------------ Clipr's own layouts
def clipr(root, layout):
    """Plan and export the reference window with one Clipr layout, exactly as the export would. Unchanged engine code."""
    isolate(root)
    face_model()
    from engine import media as engine_media, project
    source, _ = media(root, "eastern-part1")
    reference = json.loads(REFERENCE.read_text(encoding="utf-8"))
    fps = reference["fps"]
    clip = dict(title="music benchmark", startSeconds=reference["window"]["startFrame"]/fps,
                endSeconds=reference["window"]["endFrame"]/fps)
    meta = engine_media.probe(source)
    out = folder(root)/"clipr"
    out.mkdir(exist_ok=True)
    started = time.monotonic()
    warning = report = None
    if layout in ("auto", "track"):
        framing, warning, report = project.automatic_framing(source, meta, clip, framing=layout)
    else:
        framing = dict(mode="fit") if layout == "fit" else dict(mode="center", centre=0.5)
    planned = time.monotonic()-started
    target = out/f"{layout}.mp4"
    target.unlink(missing_ok=True)
    work = out/f"work-{layout}"
    work.mkdir(exist_ok=True)
    started = time.monotonic()
    engine_media.render(source, meta, dict(clip, framing=framing), target, work)
    rendered = time.monotonic()-started
    probe = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                                       "format=duration,bit_rate:stream=codec_name,width,height,bit_rate,nb_frames",
                                       "-of", "json", str(target)], check=True, capture_output=True, text=True).stdout)
    result = dict(layout=layout, framing=framing, note=warning, groupFraming=report, planSeconds=round(planned, 2),
                  renderSeconds=round(rendered, 2), export=probe, sourceAspect=meta["width"]/meta["height"])
    (out/f"{layout}.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(json.dumps({key: value for key, value in result.items() if key not in ("export", "groupFraming")})[:1500])


def bench(root):
    timer = Path("/usr/bin/time")
    if not timer.exists():
        raise SystemExit("/usr/bin/time is needed for peak memory; run the layouts one by one on this platform")
    flag = "-l" if sys.platform == "darwin" else "-v"
    for layout in ("auto", "track", "center", "fit"):
        run = subprocess.run([str(timer), flag, sys.executable, __file__, "--root", str(root), "clipr", layout],
                             capture_output=True, text=True)
        if run.returncode:
            raise SystemExit(run.stderr[-800:])
        peak = next((int(line.split()[0]) for line in run.stderr.splitlines() if "maximum resident set size" in line), None)
        if peak is None:
            peak = next((int(line.split()[-1])*1024 for line in run.stderr.splitlines() if "Maximum resident set size" in line), 0)
        path = folder(root)/"clipr"/f"{layout}.json"
        saved = json.loads(path.read_text(encoding="utf-8"))
        saved["peakMemoryMb"] = round(peak/1048576)
        path.write_text(json.dumps(saved, indent=1), encoding="utf-8")
        print(layout, "plan", saved["planSeconds"], "s, render", saved["renderSeconds"], "s, peak", saved["peakMemoryMb"], "MB,",
              saved["framing"].get("mode"), saved["note"] or "")


# ------------------------------------------------------------------ scoring
def full_width(aspect):
    return (9/16)/aspect


def geometry_from_framing(framing, first, last, fps, aspect):
    """Per-frame (w, c) for a Clipr framing object, as engine.media.video_filters draws it."""
    full = full_width(aspect)
    mode = framing.get("mode", "center")
    if mode in ("fit", "full-frame"):
        return [(1.0, 0.5)]*(last-first)
    if mode == "split":
        return None
    points = framing.get("keyframes") or []
    ranges = framing.get("fitRanges") or []
    frames = []
    for frame in range(first, last):
        at = (frame-first)/fps
        if any(a <= at <= b-0.001 for a, b in ranges):
            frames.append((1.0, 0.5))
            continue
        centre = framing.get("centre", 0.5)
        if points:
            centre = points[-1][1]
            for (a, x), (b, y) in zip(points, points[1:]):
                if at < b:
                    centre = x+(y-x)*(max(at, a)-a)/(b-a)
                    break
        frames.append((full, min(max(centre, full/2), 1-full/2)))
    return frames


def metrics(frames, reference, boxes, aspect):
    full = full_width(aspect)
    first, last = reference["window"]["startFrame"], reference["window"]["endFrame"]
    cuts = set(reference["cuts"]["firstFrameOfNewShot"])
    edge = lambda index: (frames[index][1]-frames[index][0]/2, frames[index][1]+frames[index][0]/2)
    scored = whole = centred = 0
    sizes = []
    for frame in range(first, last):
        box = boxes.get(str(frame))
        if not box:
            continue
        left, right = edge(frame-first)
        scored += 1
        whole += left <= box[0] and box[0]+box[2] <= right
        centred += left <= box[0]+box[2]/2 <= right
        sizes.append(box[2]/frames[frame-first][0])
    words = []
    for word in reference["lyrics"]["words"]:
        a, b = word["settled"]
        inside = sum(edge(frame-first)[0] <= word["extent"][0] and word["extent"][1] <= edge(frame-first)[1]
                     for frame in range(a, b+1))
        shown = statistics.mean(max(0.0, min(edge(frame-first)[1], word["extent"][1])-max(edge(frame-first)[0], word["extent"][0]))
                                / (word["extent"][1]-word["extent"][0]) for frame in range(a, b+1))
        words.append(dict(text=word["text"], frames=b-a+1, complete=inside, meanShown=round(shown, 3)))
    text_frames = sum(word["frames"] for word in words)
    width_steps, centre_steps, jumps, changes_on_cuts = [], [], 0, 0
    for index in range(1, len(frames)):
        frame = first+index
        dw, dc = abs(frames[index][0]-frames[index-1][0]), abs(frames[index][1]-frames[index-1][1])
        if frame in cuts:
            changes_on_cuts += dw > 1e-6 or dc > 1e-6
            continue
        width_steps.append(dw)
        centre_steps.append(dc)
        jumps += dw > 0.02 or dc > 0.02
    moving = [step for step in centre_steps if step > 1e-6]
    return dict(
        leadFramesScored=scored,
        leadWhollyVisible=round(whole/scored, 4) if scored else None,
        leadCentreVisible=round(centred/scored, 4) if scored else None,
        leadFaceWidthOnScreen=round(statistics.mean(sizes), 3) if sizes else None,
        lyricFrames=text_frames,
        lyricWordsComplete=round(sum(word["complete"] for word in words)/text_frames, 4),
        lyricMeanShown=round(sum(word["meanShown"]*word["frames"] for word in words)/text_frames, 3),
        lyricByWord=words,
        fullScreenShare=round(sum(w <= full+1e-4 for w, _ in frames)/len(frames), 4),
        meanPictureHeight=round(statistics.mean(min(1.0, full/w) for w, _ in frames), 3),
        jumpsInsideShots=jumps,
        maxWidthStepInsideShots=round(max(width_steps), 4),
        maxCentreStepInsideShots=round(max(centre_steps), 4),
        framesWithCentreMovingInsideShots=len(moving),
        meanCentreSpeedWidthsPerSecond=round(statistics.mean(centre_steps)*reference["fps"], 4),
        changesOnCuts=changes_on_cuts,
    )


def score(root):
    reference = json.loads(REFERENCE.read_text(encoding="utf-8"))
    boxes = json.loads(LEAD.read_text(encoding="utf-8"))["boxes"]
    first, last, fps = reference["window"]["startFrame"], reference["window"]["endFrame"], reference["fps"]
    _, item = media(root, "eastern-part1")
    aspect = item["width"]/item["height"]
    full = full_width(aspect)
    variants = {}
    centres = reference["referenceExports"]["original"]["centrePerShot"]
    variants["reference-original"] = [
        (full, min(max(next(c for a, b, c in centres if a <= frame < b), full/2), 1-full/2)) for frame in range(first, last)]
    saved = json.loads((ROOT/reference["referenceExports"]["refined"]["geometry"]).read_text(encoding="utf-8"))
    variants["reference-refined"] = [(row["w"], row["c"]) for row in saved]
    details = {}
    for path in sorted((folder(root)/"clipr").glob("*.json")):
        run = json.loads(path.read_text(encoding="utf-8"))
        frames = geometry_from_framing(run["framing"], first, last, fps, aspect)
        details[f"clipr-{run['layout']}"] = dict(resolvedMode=run["framing"].get("mode"), note=run["note"],
                                                 planSeconds=run["planSeconds"], renderSeconds=run["renderSeconds"],
                                                 peakMemoryMb=run.get("peakMemoryMb"),
                                                 keyframes=len(run["framing"].get("keyframes") or []),
                                                 wholePictureRanges=len(run["framing"].get("fitRanges") or []))
        if frames:
            variants[f"clipr-{run['layout']}"] = frames
    results = {name: dict(metrics(frames, reference, boxes, aspect), **details.get(name, {})) for name, frames in variants.items()}
    (folder(root)/"scores.json").write_text(json.dumps(results, indent=1), encoding="utf-8")
    columns = ["leadWhollyVisible", "leadCentreVisible", "lyricWordsComplete", "lyricMeanShown", "fullScreenShare",
               "meanPictureHeight", "jumpsInsideShots", "framesWithCentreMovingInsideShots", "changesOnCuts"]
    print("| Framing | "+" | ".join(columns)+" |")
    for name, row in results.items():
        print(f"| {name} | "+" | ".join(str(row[column]) for column in columns)+" |")


def verify(root):
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    for item in manifest["sources"]+manifest["referenceExports"]:
        if item.get("role") == "holdout":
            print(item["id"], "holdout:", item["status"], "(not opened)")
            continue
        path, _ = media(root, item["id"])
        print(item["id"], "ok", path)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("command", choices=("verify", "lead", "shots", "audio", "clipr", "bench", "score"))
    parser.add_argument("layout", nargs="?", choices=("auto", "track", "center", "fit"))
    args = parser.parse_args()
    root = args.root.resolve()
    if args.command == "clipr":
        if not args.layout:
            parser.error("clipr needs a layout")
        return clipr(root, args.layout)
    return dict(verify=verify, lead=lead, shots=shots, audio=audio, bench=bench, score=score)[args.command](root)


if __name__ == "__main__":
    main()
