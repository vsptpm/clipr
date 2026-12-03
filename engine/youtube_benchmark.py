"""Run a comparison matrix over explicitly authorised, public YouTube fixtures."""
import argparse
import json
import time
from pathlib import Path

from . import youtube


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest",type=Path)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--confirm-analysis",action="store_true",required=True)
    parser.add_argument("--pause",type=float,default=0,help="Seconds between fixture modes")
    parser.add_argument("--resume",action="store_true",help="Keep completed reports and retry incomplete rows")
    flags = parser.parse_args()
    fixtures = json.loads(flags.manifest.read_text(encoding="utf-8-sig"))
    report = []
    for fixture in fixtures:
        url = fixture["url"]
        identifier = youtube.video_id(url)
        modes = fixture.get("modes",youtube.MODES)
        for mode in modes:
            output = flags.output/identifier/f"{mode}.json"
            tokens = [url,"--duration",str(fixture["duration"]),"--mode",mode,"--output",str(output),
                      "--language",fixture.get("language","en"),"--confirm-analysis"]
            for field, option in (("version","--version"),("min_duration","--min-duration"),("clips","--clips"),
                                  ("min_coverage","--min-coverage"),("preferences","--preferences"),
                                  ("title","--source-title"),("description","--source-description"),
                                  ("category_override","--content-category")):
                if field in fixture:
                    tokens.extend([option,str(fixture[field])])
            if mode in ("auto","transcript","hybrid") and fixture.get("captions"):
                tokens.extend(["--captions",str(flags.manifest.parent/fixture["captions"])])
            if mode=="segment" and fixture.get("segment"):
                tokens.extend(["--segment",*map(str,fixture["segment"])])
            if model := fixture.get("models",{}).get(mode):
                tokens.extend(["--model",model])
            cli = argparse.ArgumentParser()
            youtube.arguments(cli)
            try:
                previous = json.loads(output.read_text(encoding="utf-8")) if flags.resume and output.is_file() else {}
                if "clips" in previous:
                    data = previous
                else:
                    youtube.execute(cli.parse_args(tokens))
                    data = json.loads(output.read_text(encoding="utf-8"))
            except (OSError, ValueError) as exc:
                data = dict(videoId=identifier,mode=mode,status="skipped",requests=0,reason=str(exc))
            data["review"] = dict(clipQuality=None,timestampErrorSeconds=None,transcriptWordErrorRate=None)
            data["fixture"] = {key:fixture[key] for key in ("category","rightsSource") if key in fixture}
            if "projectUsage" not in data:
                from .hybrid import project_usage
                data["projectUsage"] = project_usage([data],sum(a["latencySeconds"] for a in data.get("attempts",[])))
            report.append(data)
            if flags.pause>0:
                time.sleep(flags.pause)
    flags.output.mkdir(parents=True,exist_ok=True)
    destination = flags.output/"comparison.json"
    destination.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(destination)


if __name__=="__main__":
    main()
