"""INF-010: memory when speech recognition, the local selector and an FFmpeg render run alone and together. Measurement only.

    python tests/concurrency_probe.py --source VLOG.mp4 --framing PLAN.json --transcript NASA.json \
        --output storage/validation/sprint11/concurrency.json [--scenarios asr,llm,render,all]

Each workload runs as its own process on copies in a temporary folder; sources are only read. A watchdog stops the
probe's own processes, and never anything else, if memory pressure reaches critical or available memory falls below
`--floor-mb`, so a running Studio is never put at risk. A stopped scenario is reported as stopped, with the reading
that stopped it.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import psutil

sys.path.insert(0, str(Path(__file__).resolve().parent))
from resource_probe import Sampler, pressure                 # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable


def commands(args, temp):
    asr = ("import tempfile,json;from pathlib import Path;from engine import transcript;from engine.stages import Store\n"
           "with tempfile.TemporaryDirectory() as t, Store(Path(t)/'s.sqlite3') as s:\n"
           f"    r=transcript.build({str(args.source)!r},language='ml',model={str(args.sherpa)!r},backend='sherpa-int8',store=s)\n"
           "print(len(r['segments']))")
    render = ("import json,tempfile;from pathlib import Path;from engine import media\n"
              f"src=Path({str(args.source)!r});plan=json.load(open({str(args.framing)!r}));meta=media.probe(src)\n"
              f"clip=dict(startSeconds=595.0,endSeconds=653.0,framing=plan['framing'],captions=[])\n"
              f"with tempfile.TemporaryDirectory() as w: media.render(src,meta,clip,Path({str(temp)!r})/'r.mp4',Path(w))\n"
              "print('rendered')")
    llm = [PY, "-m", "engine", "highlights", "--transcript", str(args.transcript), "--local", "--store", str(Path(temp)/"llm.sqlite3"),
           "--exclude", "89.7-112.6", "--exclude", "3831.6-3851.7", "--output", str(Path(temp)/"llm.json")]
    return {"asr": [PY, "-c", asr], "render": [PY, "-c", render], "llm": llm}


def run(names, cmds, floor, env):
    processes, started = {}, time.monotonic()
    stopped = None
    with Sampler(names=["ollama"], interval=0.5, footprint_every=4) as sampler:
        for name in names:
            processes[name] = subprocess.Popen(cmds[name], cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            sampler.add(processes[name].pid)
        finished = {}
        while len(finished) < len(processes):
            for name, process in processes.items():
                if name not in finished and process.poll() is not None:
                    finished[name] = round(time.monotonic()-started, 1)
            available, level = psutil.virtual_memory().available, pressure()
            if stopped is None and (available < floor or (level or 0) >= 4):
                stopped = dict(availableBytes=available, pressure=level, atSeconds=round(time.monotonic()-started, 1))
                for process in processes.values():
                    for item in [*psutil.Process(process.pid).children(recursive=True), psutil.Process(process.pid)] if process.poll() is None else []:
                        try:
                            item.kill()
                        except psutil.Error:
                            pass
            time.sleep(0.25)
    outcomes = {}
    for name, process in processes.items():
        out, err = process.communicate()
        outcomes[name] = dict(exit=process.returncode, seconds=finished.get(name), tail=(out.strip().splitlines() or [""])[-1][:200],
                              error=err.strip().splitlines()[-1][:300] if process.returncode and err.strip() else None)
    return dict(workloads=outcomes, wallSeconds=round(time.monotonic()-started, 1), stopped=stopped, memory=sampler.report())


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--framing", type=Path, required=True)
    parser.add_argument("--transcript", type=Path, required=True)
    parser.add_argument("--sherpa", type=Path, default=ROOT/"storage"/"models"/"sherpa-ml")
    parser.add_argument("--scenarios", default="asr,llm,render,all")
    parser.add_argument("--floor-mb", type=int, default=800)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    for name in ("source", "framing", "transcript", "sherpa"):
        setattr(args, name, getattr(args, name).resolve())          # renders run FFmpeg from their work folder
    env = dict(os.environ, CLIPR_HIGHLIGHT_PROMPT="v3")
    report = dict(started=time.strftime("%Y-%m-%dT%H:%M:%S"), totalBytes=psutil.virtual_memory().total, scenarios={})
    with tempfile.TemporaryDirectory(prefix="clipr-concurrency-") as temp:
        for scenario in args.scenarios.split(","):
            names = ["asr", "llm", "render"] if scenario == "all" else [scenario]
            cmds = commands(args, Path(temp)/scenario)                # each scenario its own stage store: nothing reused
            (Path(temp)/scenario).mkdir()
            report["scenarios"][scenario] = run(names, cmds, args.floor_mb << 20, env)
            entry = report["scenarios"][scenario]
            print(json.dumps({scenario: dict(wall=entry["wallSeconds"], stopped=entry["stopped"],
                                             exits={k: v["exit"] for k, v in entry["workloads"].items()},
                                             peakFootprintMB=round((entry["memory"]["peakFootprintBytes"] or 0)/2**20),
                                             peakRssMB=round((entry["memory"]["peakRssBytes"] or 0)/2**20),
                                             minAvailableMB=round((entry["memory"]["minAvailableBytes"] or 0)/2**20),
                                             swapDeltaMB=round(entry["memory"]["swapUsedDeltaBytes"]/2**20),
                                             pressure=entry["memory"]["worstPressure"])}), flush=True)
            time.sleep(5)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")


if __name__ == "__main__":
    main()
