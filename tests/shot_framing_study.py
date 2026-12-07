"""Measure per-shot layouts and prepare an independent annotation page from authorised excerpts."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import time

from engine import media, shot_framing, shot_index
from tests.speaker_framing_benchmark import centre_at, visible
from tests.speaker_framing_dry_run import describe, travel


def stage(source, start, end, target):
    if not target.exists():
        subprocess.run(["ffmpeg","-nostdin","-v","error","-n","-ss",str(start),"-i",str(source),"-t",str(end-start),
                        "-c:v","libx264","-preset","veryfast","-c:a","aac","-movflags","+faststart",str(target)],
                       check=True, timeout=120)


def metrics(plan, shape):
    mode_seconds = Counter()
    samples = contained = 0
    distances = []
    for shot in plan:
        framing = shot["framing"]
        mode = framing["mode"]
        mode_seconds[mode] += shot["endSeconds"]-shot["startSeconds"]
        keys = framing.get("keyframes",[])
        distances.append(travel(keys))
        for at, box in shot.get("samples",[]):
            samples += 1
            if mode == "split":
                centres = [framing["left"], framing["right"]]
            else:
                centres = [centre_at(keys, at) if keys else framing.get("centre",.5)]
            contained += mode == "fit" or visible(box, centres, shape["width"]/shape["height"],
                                                  1080/(960 if mode=="split" else 1920), .4 if mode=="split" else .5)
    return dict(secondsByLayout=dict(mode_seconds), detectorBoxes=samples, containedDetectorBoxes=contained,
                maxWithinShotCropTravel=max(distances,default=0))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("source","model","manifest","out"):
        parser.add_argument(argument,type=Path)
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text(encoding="utf-8-sig"))
    with args.source.open("rb") as file:
        if hashlib.file_digest(file,"sha256").hexdigest() != manifest["sourceSha256"] or not manifest.get("sourceLicense"):
            raise ValueError("Expected the rights-cleared source identified by the manifest")
    if not args.model.is_file():
        raise ValueError("Expected the installed YuNet model")
    args.out.mkdir(parents=True,exist_ok=True)
    page = Path(__file__).with_name("speaker_annotations.html").read_text(encoding="utf-8")
    (args.out/"annotations.html").write_text(page.replace("__MANIFEST__",json.dumps(manifest).replace("<","\\u003c")),
                                            encoding="utf-8")
    results = []
    for excerpt in manifest["excerpts"]:
        path = args.out/f"{excerpt['id']}.mp4"
        stage(args.source,excerpt["excerptStart"],excerpt["excerptEnd"],path)
        meta = media.probe(path)
        baseline = describe(path,meta,dict(startSeconds=0,endSeconds=meta["duration"]),args.model)
        started, cpu = time.perf_counter(), time.process_time()
        index = shot_index.build(path)
        rows = shot_framing.plan(path,meta,index,0,meta["duration"],args.model)
        result = dict(id=excerpt["id"],baseline=baseline,shotCount=len(rows), metrics=metrics(rows,meta),
                      elapsedSeconds=round(time.perf_counter()-started,2), pythonCpuSeconds=round(time.process_time()-cpu,2),
                      shots=[{key:value for key,value in row.items() if key!="samples"} for row in rows])
        results.append(result)
        print(excerpt["id"],result["metrics"],result["elapsedSeconds"],flush=True)
    report = dict(sourceSha256=manifest["sourceSha256"], modelSha256=hashlib.sha256(args.model.read_bytes()).hexdigest(),
                  results=results)
    (args.out/"report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")


if __name__ == "__main__":
    main()
