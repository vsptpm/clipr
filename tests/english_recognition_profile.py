"""Compare existing offline English recogniser settings against human references."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import time

import psutil

from engine import providers, transcript_eval as evaluate


def words(rows):
    return [dict(text=text,start=row["start"],end=row["end"]) for row in rows for text in evaluate.tokens(row["text"])]


def score(reference, hypothesis):
    operations = evaluate.align([row["text"] for row in reference],[row["text"] for row in hypothesis])
    return dict(error=evaluate.error_rate(operations,len(reference)),timing=evaluate.word_timing(operations,reference,hypothesis))


def main():
    from faster_whisper import BatchedInferencePipeline
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = Path("storage/validation/transcription")
    model = Path("storage/models/faster-whisper-small")
    args.output.mkdir(parents=True,exist_ok=True)
    proc = psutil.Process()
    report = {"fixtures":{},"runs":[]}
    fixtures = []
    for name,start,end in (("ami-meeting",139,194),("fleurs-en",0,43)):
        ref = json.loads((root/"references"/f"{name}.json").read_text(encoding="utf-8"))
        if name=="ami-meeting":
            ref = words(dict(row,start=row["start"]-start,end=row["end"]-start)
                        for row in ref["words"] if start<=row["start"]<row["end"]<=end)
        else:
            utterances = [row for row in ref["utterances"] if row["end"]<=end]
            end = utterances[-1]["end"]
            ref = words(dict(row,start=None,end=None) for row in utterances)
        target = args.output/f"{name}.wav"
        start_decode = time.perf_counter()
        subprocess.run(["ffmpeg","-nostdin","-v","error","-y","-ss",str(start),"-i",str(root/"media"/f"{name}.mov"),
                        "-t",str(end-start),"-vn","-ac","1","-ar","16000",str(target)],check=True)
        report["fixtures"][name] = dict(sourceInterval=[start,end],decodeSeconds=round(time.perf_counter()-start_decode,3))
        fixtures.append((name,target,ref))
    # Reverse the setting order on the second block to reduce order effects.
    settings = [(2,1),(4,1),(2,2)]
    for repeat,order in enumerate((settings,settings[::-1]),1):
        for threads,batch in order:
            os.environ["CLIPR_THREADS"] = str(threads)
            started = time.perf_counter()
            model_instance = providers.load_whisper(model)
            load = time.perf_counter()-started
            engine = BatchedInferencePipeline(model_instance) if batch>1 else model_instance
            for name,audio,reference in fixtures:
                opts = providers.speech_options()
                if batch>1:
                    opts["batch_size"] = batch
                cpu = sum(proc.cpu_times()[:2])
                started = time.perf_counter()
                segments,_ = engine.transcribe(str(audio),language="en",**opts)
                hypothesis = words(dict(text=w.word,start=w.start,end=w.end) for s in segments for w in s.words or [])
                result = dict(fixture=name,repeat=repeat,threads=threads,batch=batch,loadSeconds=round(load,3),
                              wallSeconds=round(time.perf_counter()-started,3),cpuSeconds=round(sum(proc.cpu_times()[:2])-cpu,3),
                              rssAfterBytes=proc.memory_info().rss,**score(reference,hypothesis))
                report["runs"].append(result)
                print(json.dumps(result),flush=True)
                (args.output/"report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
            del engine,model_instance


if __name__=="__main__":
    main()
