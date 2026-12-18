"""Isolated prototypes for a crop window whose width changes over time (RFM-018). Evaluation only.

    python tests/crop_width_prototypes.py [--encoder libx264|videotoolbox] [--only scale,zoompan,segments]

Each prototype renders the 807-frame reference window of the music benchmark from the same per-frame geometry (the
refined reference export's window width and centre) with FFmpeg filters only, and is timed with /usr/bin/time. The
results are compared with the refined reference export, which was drawn frame by frame in Python.

    scale      scale with eval=frame so the wanted window is always 1080 wide, overlaid on the blurred fill
    zoompan    the whole picture on a 9:16 transparent canvas, zoomed and panned, overlaid on the blurred fill
    segments   one fixed chain per framing state, joined with concat, as engine.media.render_story joins story
               segments; a width can then change only between segments, so eased moves become jumps on cuts

Nothing here is imported by the engine or Studio. Output goes to storage/validation/music/proto (ignored by Git).
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import music_benchmark as bench

ROOT = bench.ROOT
SW, SH, OW, OH = 2880, 2160, 1080, 1920


def pieces(values):
    """Runs of equal value: [(first, last, value)]. An eased move becomes one run per frame, which keeps the
    expression exact without assuming an easing curve; a production version would emit the curve itself."""
    out, index = [], 0
    while index < len(values):
        end = index
        while end+1 < len(values) and abs(values[end+1]-values[index]) < 1e-9:
            end += 1
        out.append((index, end, values[index]))
        index = end+1
    return out


def expression(values, variable="n"):
    """An FFmpeg expression of the frame number that reproduces the series, as a balanced tree of comparisons."""
    parts = pieces(values)

    def tree(low, high):
        if low == high:
            return f"{parts[low][2]:.6f}"
        middle = (low+high)//2
        return f"if(lt({variable},{parts[middle][1]+1}),{tree(low, middle)},{tree(middle+1, high)})"
    return tree(0, len(parts)-1)


def rebuilt(values):
    return [value for first, last, value in pieces(values) for _ in range(first, last+1)]


FILL = ("scale=270:480,boxblur=12:2,scale=1080:1920")     # the blurred fill of engine.media's fit layout


# Frame number from the timestamp. In FFmpeg 9.1 the `n` of scale (eval=frame) and of overlay ran one frame ahead
# of the frames they were drawing: with `n`, every framing change landed one frame early (35 of the first 240 frames
# under 30 dB against the reference; none with `n-1` or with the timestamp). The timestamp does not depend on how a
# filter counts.
FRAME = "floor(t*30+0.5)"


def graph_scale(widths, centres):
    w, c = expression(widths, FRAME), expression(centres, FRAME)
    full = OW/OH*SH/SW
    return (f"[0:v]split[b][f];"
            f"[b]crop={2*round(full*SW/2)}:{SH}:x='clip(({c})*iw-ow/2,0,iw-ow)':y=0,{FILL}[bg];"
            f"[f]scale=w='2*trunc({OW}/({w})/2)':h=-2:eval=frame:flags=bicubic[p];"
            f"[bg][p]overlay=x='{OW/2}-({c})*w':y='(H-h)/2':eval=frame,format=yuv420p[v]")


def graph_zoompan(widths, centres):
    w, c = expression(widths, "on"), expression(centres, "on")
    full = OW/OH*SH/SW
    canvas_w = 2*round(OW/full/2)                       # the source scaled so a full-screen window is 1:1
    canvas_h = 2*round(canvas_w*OH/OW/2)
    picture_h = 2*round(canvas_w*SH/SW/2)
    c0 = expression(centres)
    return (f"[0:v]split[b][f];"
            f"[b]crop={2*round(full*SW/2)}:{SH}:x='clip(({c0})*iw-ow/2,0,iw-ow)':y=0,{FILL}[bg];"
            f"[f]scale={canvas_w}:{picture_h}:flags=bicubic,format=yuva420p,"
            f"pad={canvas_w}:{canvas_h}:0:(oh-ih)/2:color=black@0,"
            f"zoompan=z='1/({w})':x='(({c})-({w})/2)*iw':y='(ih-ih/zoom)/2':d=1:s={OW}x{OH}:fps=30[p];"
            f"[bg][p]overlay=0:0,format=yuv420p[v]")


def cut_only(frames, cuts, first):
    """The same framing with every change moved to a cut: each shot holds the widest window it needs."""
    edges = [first]+[cut for cut in cuts if first < cut < first+len(frames)]+[first+len(frames)]
    out = []
    for a, b in zip(edges, edges[1:]):
        shot = frames[a-first:b-first]
        widest = max(shot, key=lambda item: item[0])
        out.extend([widest]*len(shot))
    return out


def graph_segments(frames):
    runs, start = [], 0
    for index in range(1, len(frames)+1):
        if index == len(frames) or frames[index] != frames[start]:
            runs.append((start, index, *frames[start]))
            start = index
    full = OW/OH*SH/SW
    chains = [f"[0:v]split={len(runs)}"+"".join(f"[s{i}]" for i in range(len(runs)))]
    for i, (a, b, w, c) in enumerate(runs):
        width = 2*round(w*SW/2)
        x = round(min(max(c*SW-width/2, 0), SW-width))
        cut = f"trim=start_frame={a}:end_frame={b},setpts=PTS-STARTPTS"
        if w <= full+1e-6:
            chains.append(f"[s{i}]{cut},crop={width}:{SH}:{x}:0,scale={OW}:{OH}:flags=bicubic,setsar=1[o{i}]")
        else:
            fill_w = 2*round(full*SW/2)
            fill_x = round(min(max(c*SW-fill_w/2, 0), SW-fill_w))
            chains.append(f"[s{i}]{cut},split[a{i}][b{i}];[a{i}]crop={fill_w}:{SH}:{fill_x}:0,{FILL}[g{i}];"
                          f"[b{i}]crop={width}:{SH}:{x}:0,scale={OW}:-2:flags=bicubic[p{i}];"
                          f"[g{i}][p{i}]overlay=0:(H-h)/2,setsar=1[o{i}]")
    chains.append("".join(f"[o{i}]" for i in range(len(runs)))+f"concat=n={len(runs)}:v=1:a=0,format=yuv420p[v]")
    return ";".join(chains), len(runs)


def encode(kind):
    if kind == "videotoolbox":
        return ["-c:v", "h264_videotoolbox", "-profile:v", "high", "-b:v", "10M", "-maxrate", "12M", "-bufsize", "20M"]
    return ["-c:v", "libx264", "-threads", "2", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p"]   # engine.media.encoder


def timed(command, work):
    flag = "-l" if sys.platform == "darwin" else "-v"
    started = time.monotonic()
    run = subprocess.run(["/usr/bin/time", flag, *command], capture_output=True, text=True, cwd=work)
    seconds = time.monotonic()-started
    peak = next((int(line.split()[0]) for line in run.stderr.splitlines() if "maximum resident set size" in line), 0)
    if not peak:
        peak = next((int(line.split()[-1])*1024 for line in run.stderr.splitlines() if "Maximum resident set size" in line), 0)
    return run.returncode, round(seconds, 2), round(peak/1048576), run.stderr


def compare(output, reference, work):
    """PSNR and SSIM against the refined reference on a middle region that is picture in every framing state and
    clear of the badge the reference carries at the top left."""
    result = {}
    for name in ("psnr", "ssim"):
        run = subprocess.run(["ffmpeg", "-v", "info", "-nostdin", "-i", str(output), "-i", str(reference), "-lavfi",
                              f"[0:v]crop=1000:900:40:510[a];[1:v]crop=1000:900:40:510[b];[a][b]{name}", "-f", "null", "-"],
                             capture_output=True, text=True, cwd=work)
        line = next((line for line in run.stderr.splitlines() if ("average:" in line or "All:" in line)), "")
        key = "average:" if name == "psnr" else "All:"
        result[name] = float(line.split(key)[1].split()[0]) if key in line else None
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--encoder", choices=("libx264", "videotoolbox"), default="libx264")
    parser.add_argument("--only", default="scale,zoompan,segments")
    args = parser.parse_args()
    root = args.root.resolve()
    source, _ = bench.media(root, "eastern-part1")
    refined, _ = bench.media(root, "reference-refined")
    reference = json.loads(bench.REFERENCE.read_text(encoding="utf-8"))
    boxes = json.loads(bench.LEAD.read_text(encoding="utf-8"))["boxes"]
    first, last, fps = reference["window"]["startFrame"], reference["window"]["endFrame"], reference["fps"]
    saved = json.loads((ROOT/reference["referenceExports"]["refined"]["geometry"]).read_text(encoding="utf-8"))
    frames = [(row["w"], row["c"]) for row in saved]
    widths, centres = [w for w, _ in frames], [c for _, c in frames]
    worst = max(max(abs(a-b) for a, b in zip(series, rebuilt(series))) for series in (widths, centres))
    out = bench.folder(root)/"proto"
    out.mkdir(exist_ok=True)
    start, span = first/fps, (last-first)/fps
    results = dict(encoder=args.encoder, expressionError=round(worst, 6),
                   expressionCharacters=dict(width=len(expression(widths)), centre=len(expression(centres))))
    plans = {}
    if "scale" in args.only:
        plans["scale"] = (graph_scale(widths, centres), frames)
    if "zoompan" in args.only:
        plans["zoompan"] = (graph_zoompan(widths, centres), frames)
    if "segments" in args.only:
        snapped = cut_only(frames, reference["cuts"]["firstFrameOfNewShot"], first)
        graph, count = graph_segments(snapped)
        plans["segments"] = (graph, snapped)
        results["segmentCount"] = count
    for name, (graph, shown) in plans.items():
        target = out/f"{name}-{args.encoder}.mp4"
        script = out/f"{name}.graph.txt"
        script.write_text(graph, encoding="utf-8")
        command = ["ffmpeg", "-v", "error", "-nostdin", "-y", "-ss", f"{start:.4f}", "-t", f"{span:.4f}", "-i", str(source),
                   "-filter_complex", graph, "-map", "[v]", "-map", "0:a:0", "-frames:v", str(last-first),
                   *encode(args.encoder), "-r", str(fps), "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(target)]
        code, seconds, peak, errors = timed(command, out)
        row = dict(seconds=seconds, peakMemoryMb=peak, ok=code == 0 and target.exists(), graphCharacters=len(graph))
        if row["ok"]:
            row.update(compare(target, refined, out))
            row.update({key: value for key, value in bench.metrics(shown, reference, boxes, SW/SH).items()
                        if key in ("lyricWordsComplete", "fullScreenShare", "meanPictureHeight", "jumpsInsideShots",
                                   "changesOnCuts", "leadWhollyVisible")})
            row["frames"] = int(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                                "stream=nb_frames", "-of", "csv=p=0", str(target)],
                                               capture_output=True, text=True).stdout.strip() or 0)
        else:
            row["error"] = errors.strip().splitlines()[:3]
        results[name] = row
        print(name, row)
    (out/f"results-{args.encoder}.json").write_text(json.dumps(results, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
