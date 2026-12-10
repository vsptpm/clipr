"""Reproducible SDK probes using synthetic media and Google's documented YouTube example."""
import argparse
import json
import random
import tempfile
import time
from contextlib import closing
from pathlib import Path
from google.genai import types

from .media import run
from .routing import Deferred, Router, client, load_settings, slot, usage_counts
from .selection import SCHEMA
from .timeline import validate

YOUTUBE_SAMPLE = "https://www.youtube.com/watch?v=9hE5-98ZeCg"
TEXT_FEATURES = frozenset({"text","json"})


def fixtures(root):
    video, audio = root/"blue.mp4", root/"speech.wav"
    run(["ffmpeg","-v","error","-f","lavfi","-i","flite=text='Silver maple':voice=slt",
         "-ar","16000","-ac","1",str(audio)])
    run(["ffmpeg","-v","error","-f","lavfi","-i","color=c=blue:s=160x90:r=5:d=3",
         "-i",str(audio),"-c:v","libx264","-pix_fmt","yuv420p","-c:a","aac",str(video)])
    return video,audio


def probe(api, model, feature, video, audio):
    bare = model.removeprefix("models/")
    if feature in ("agentic","static"):
        remote = api.files.upload(file=str(video))
        try:
            deadline = time.monotonic()+90
            while remote.state.name=="PROCESSING" and time.monotonic()<deadline:
                time.sleep(2)
                remote = api.files.get(name=remote.name)
            if remote.state.name!="ACTIVE":
                raise ValueError("Probe video unavailable")
            result = api.interactions.create(model=bare,store=False,input=[
                {"type":"video","uri":remote.uri,"mime_type":remote.mime_type,"processing":feature},
                {"type":"text","text":"Name the dominant colour in one word."}])
        finally:
            api.files.delete(name=remote.name)
        usage = result.usage
        counts = {k:getattr(usage,v,None) for k,v in
                  [("input","total_input_tokens"),("output","total_output_tokens"),("total","total_tokens")]}
        return "blue" in (result.output_text or "").lower(),counts,{"status":str(result.status)}
    config = {"temperature":0}
    if feature in ("json","video-json"):
        config.update(response_mime_type="application/json",response_json_schema=SCHEMA)
        prompt = "Return version 1 and one clip from second 0 to second 2. Title it with the dominant colour."
        contents = [types.Part.from_bytes(data=video.read_bytes(),mime_type="video/mp4"),prompt] if feature=="video-json" else "Transcript [0,2]: Blue. "+prompt
    elif feature=="audio":
        contents = [types.Part.from_bytes(data=audio.read_bytes(),mime_type="audio/wav"),
                    "Return a JSON list of the spoken words, each with text, start and end in seconds. No markdown."]
        config["response_mime_type"]="application/json"
    elif feature=="youtube":
        contents = [types.Part.from_uri(file_uri=YOUTUBE_SAMPLE,mime_type="video/mp4"),
                    "Describe one visible event in the first ten seconds in one sentence."]
    else:
        contents = "Extract the two-word tree name from 'The silver maple grows quickly'. Reply with only its name."
    result = api.models.generate_content(model=model,contents=contents,config=config)
    text = result.text or ""
    detail = {}
    passed = False
    try:
        if feature in ("json","video-json"):
            clips = validate(json.loads(text),3,1,3)
            passed = len(clips)==1 and "blue" in clips[0]["title"].lower()
        elif feature=="audio":
            words = json.loads(text)
            passed = "silver maple" in " ".join(w["text"] for w in words).lower()
            detail["timestampedWords"] = words
        elif feature=="youtube":
            detail["description"] = text[:280]
            passed = bool(text.strip())
        else:
            passed = text.strip().strip(".").casefold()=="silver maple"
    except (KeyError,TypeError,ValueError):
        detail["validation"]="response failed fixture checks"
    return passed, usage_counts(result), detail


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=["list","probe","status"])
    parser.add_argument("--model",help="Exact identifier returned by list")
    parser.add_argument("--feature",choices=["text","json","video-json","audio","youtube","static","agentic"])
    args = parser.parse_args()
    load_settings()
    r = Router()
    with closing(r.db), slot("analysis"):
        if args.action=="status":
            for table in ("models","evidence","probe_history","cooldown"):
                print(table,json.dumps([dict(x) for x in r.db.execute(f"SELECT * FROM {table}")]))
            print("jobs",json.dumps([dict(x) for x in r.db.execute("SELECT key,due,state,detail FROM jobs")]))
            print("usage",json.dumps([dict(x) for x in r.db.execute(
                "SELECT id,count(*) requests,sum(input) input,sum(output) output,sum(total) total FROM calls GROUP BY id")]))
            return
        with client() as api:
            if args.action=="list":
                r.catalogue(list(api.models.list()))
                for row in r.db.execute("SELECT id,label,actions FROM models WHERE available"):
                    print(*row)
                return
            if not args.feature or not args.model:
                parser.error("probe requires --model and --feature")
            with tempfile.TemporaryDirectory() as tmp:
                # Text and JSON probes send text only; synthetic media needs FFmpeg's flite, absent on some builds.
                video,audio = (None,None) if args.feature in TEXT_FEATURES else fixtures(Path(tmp))
                estimate = 160000 if args.feature=="youtube" else 2000
                receipt = r.reserve(args.model,estimate,3600 if args.feature=="youtube" else 0)
                try:
                    passed,usage,detail = probe(api,args.model,args.feature,video,audio)
                except Exception as exc:
                    code = getattr(exc,"code",None) or getattr(exc,"status_code",None)
                    detail = {"error":type(exc).__name__,"code":code}
                    passed,usage = False,{}
                    if code in (429,503):
                        r.cool("project" if code==429 else args.model,time.time()+60+random.random())
                r.finish(receipt,"ok" if passed else "failed",usage)
                r.record(args.model,args.feature,passed,{"usage":usage,**detail})
                print(json.dumps(dict(model=args.model,feature=args.feature,passed=passed,usage=usage,detail=detail)))
                if not passed:
                    raise SystemExit(1)


if __name__=="__main__":
    try:
        main()
    except Deferred as exc:
        raise SystemExit(f"Deferred until {exc.until}: {exc}")
    except Exception as exc:
        raise SystemExit(f"Discovery failed: {type(exc).__name__} ({str(exc) if isinstance(exc,ValueError) else getattr(exc,'code','')})")
