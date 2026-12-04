"""Package Studio exports for independent human review.

Each export is copied with its editing plan, original source timestamps, analysis strategy, token
usage and measurements, plus a blank evaluation sheet. Human scores are never filled in here, and
model scores are written to a separate file so the two cannot be confused.
Run `python -m studio.review_pack --sources examples/validation-sources.json --output storage/validation/review`.
"""
import argparse
import csv
import json
import shutil
import zipfile
from pathlib import Path

from .measure import collect, read
from .store import database, root

CRITERIA = ("openingHook","highlightRelevance","narrativeCoherence","sceneSelection","contextPreservation",
            "visualSubjectPreservation","cropQuality","layoutSuitability","captionReadability","captionTiming",
            "audioContinuity","editingRhythm","overallPublishability")
GUIDE = """# Clipr independent review pack

Watch each MP4 in `exports/` beside its original YouTube source listed in `sources.json`, then fill in
`evaluation-sheet.csv` (or the per-export JSON sheets). Score each criterion from 1 (poor) to 5 (excellent).
Write `n/a` where a criterion does not apply, for example captions on a clip without speech.
Answer `wouldPublish` with yes or no, and add free-text notes on anything that would stop you publishing.

- `plans/` holds the exact timeline each export was rendered from, with original source timestamps.
- `measurements.json` records analysis strategy, token usage and processing figures per project.
- `ai-scores.json` holds the model's own editorial scores. They are not human ratings. Score before reading them.
- `schema-pairs/` holds paired full and compact plans generated from identical evidence, with a blank
  preference sheet.

Every source is Creative Commons licensed. Attribution and licence are in `sources.json`.
The independent review sheets are blank. The separate AI score file contains model suggestions.
"""


def build(output, sources, extras):
    measurements = collect()
    catalogue = {item["youtubeUrl"].rsplit("=",1)[-1]:item for item in sources.get("sources",[])}
    for folder in ("exports","plans","sheets"):
        (output/folder).mkdir(parents=True,exist_ok=True)
    rows, ai, counts = [], [], {}
    with database() as db:
        for project in measurements["projects"]:
            source = catalogue.get(project["videoId"],{})
            key = source.get("key",project["videoId"])
            jobs = [dict(row) for row in db.execute(
                "SELECT id,payload FROM jobs WHERE project=? AND kind='render' AND state='completed' ORDER BY created",
                (project["project"],))]
            for job in jobs:
                run = next(iter((root()/"jobs"/job["id"]).glob("run-*")),None)
                plan = read(run/"timeline.json") if run else None
                if not plan or not (run/"clip-01.mp4").is_file():
                    continue
                # Two projects can share a source, so exports are numbered per source, not per project.
                index = counts[key] = counts.get(key,0)+1
                name = f"{key}-export-{index}"
                shutil.copyfile(run/"clip-01.mp4",output/"exports"/f"{name}.mp4")
                clip = plan["clips"][0]
                cuts = [[cut["startSeconds"],cut["endSeconds"]] for cut in clip.get("segments",[clip])]
                (output/"plans"/f"{name}.json").write_text(json.dumps(plan,ensure_ascii=False,indent=2),encoding="utf-8")
                sheet = dict(export=f"exports/{name}.mp4",sourceUrl=project["sourceUrl"],title=clip.get("title"),
                             orderedSourceRangesSeconds=cuts,reviewer="",reviewedOn="",
                             scores={criterion:None for criterion in CRITERIA},wouldPublish=None,notes="")
                (output/"sheets"/f"{name}.json").write_text(json.dumps(sheet,ensure_ascii=False,indent=2),encoding="utf-8")
                rows.append([f"{name}.mp4",project["sourceUrl"],json.dumps(cuts),"",*[""]*len(CRITERIA),"",""])
            for clip in db.execute("SELECT candidate FROM clips WHERE project=?",(project["project"],)):
                candidate = json.loads(clip["candidate"])
                ai.append(dict(source=key,title=candidate.get("title"),origin="Gemini editorial score, not a human rating",
                               editorialScore=candidate.get("editorialScore"),rationale=candidate.get("rationale"),
                               sourceRangesSeconds=[[cut["startSeconds"],cut["endSeconds"]]
                                                    for cut in candidate.get("segments",[candidate])]))
    with (output/"evaluation-sheet.csv").open("w",newline="",encoding="utf-8-sig") as file:
        writer = csv.writer(file)
        writer.writerow(["export","sourceUrl","sourceRangesSeconds","reviewer",*CRITERIA,"wouldPublish","notes"])
        writer.writerows(rows)
    (output/"measurements.json").write_text(json.dumps(measurements,ensure_ascii=False,indent=2),encoding="utf-8")
    (output/"sources.json").write_text(json.dumps(sources,ensure_ascii=False,indent=2),encoding="utf-8")
    (output/"ai-scores.json").write_text(json.dumps(ai,ensure_ascii=False,indent=2),encoding="utf-8")
    (output/"README.md").write_text(GUIDE,encoding="utf-8")
    for extra in extras:
        target = output/extra.name
        if extra.is_dir():
            shutil.copytree(extra,target,dirs_exist_ok=True)
        elif extra.is_file():
            shutil.copyfile(extra,target)
    archive = output.with_suffix(".zip")
    with zipfile.ZipFile(archive,"w",zipfile.ZIP_DEFLATED) as bundle:
        for path in sorted(output.rglob("*")):
            if path.is_file():
                bundle.write(path,path.relative_to(output).as_posix())
    return archive, len(rows)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--sources",type=Path,required=True,help="Source attribution manifest")
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--include",type=Path,action="append",default=[],help="Extra file or folder to add")
    options = parser.parse_args()
    if options.output.exists() or options.output.with_suffix(".zip").exists():
        parser.error("Choose a new output name so existing review files are preserved")
    archive, count = build(options.output.resolve(),json.loads(options.sources.read_text(encoding="utf-8-sig")),options.include)
    print(f"{count} exports packaged in {archive}")
