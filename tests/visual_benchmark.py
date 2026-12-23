"""EVD-027 phase 4: the autonomous visual pipeline on one source, measured, then scored against a reviewed interval.

    python tests/visual_benchmark.py SOURCE --model qwen3.5:2b-q4_K_M --output out.json [--reference 862:880] [--resume answers.json]

The pipeline (`engine.visual_events`) runs first, with no knowledge of any reviewed event. `--reference` is read only
after it has finished, to score recall and timing. On the owner's Paalukachal vlog the reference is the milk boil-over
(development diagnostic only; found by watching the footage, so it is not independent evidence). Without a reference,
only counts are reported: false positives need a person to look at the frames.
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine import local_selector, visual_events  # noqa: E402
from resource_probe import Sampler  # noqa: E402


def overlaps(a0, a1, b0, b1):
    return a0 <= b1 and b0 <= a1


def load_answers(path, model, digest):
    """Survey answers of an interrupted run (EVD-033), keyed for `visual_events.survey`. Empty if there is no file.

    Reads the progress file `save_answers` writes, or the report of a run that was stopped. Answers from another model
    are refused, and a window that failed (an empty answer) is not carried over, so it is asked again.
    """
    path = Path(path)
    if not path.is_file():
        return {}
    document = json.loads(path.read_text(encoding="utf-8"))
    if (document.get("model"), document.get("digest")) != (model, digest):
        raise ValueError(f"{path} holds answers from another model ({document.get('model')}); they cannot be resumed with {model}")
    return {visual_events.window_key(row): row["answer"] for row in document.get("survey", []) if row.get("answer")}


def save_answers(path, model, digest, duration, windows, records):
    """Write the answers so far, whole and then swapped in, so a stop mid-write leaves the previous file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(path.name+".partial")
    partial.write_text(json.dumps(dict(model=model, digest=digest, durationSeconds=duration, windows=windows, complete=len(records) == windows,
                                       survey=[{k: r[k] for k in ("start", "end", "frames", "answer")} for r in records]),
                                  indent=1, ensure_ascii=False), encoding="utf-8")
    os.replace(partial, path)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--resume", type=Path, help="File for survey answers, written after every window. If it exists, the windows "
                                                    "it already answers are not asked again. It may be a stopped run's report")
    parser.add_argument("source", type=Path)
    parser.add_argument("--model", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--max-calls", type=int, default=240)
    parser.add_argument("--nominations", type=int, default=12)
    parser.add_argument("--keep-frames", type=Path)
    parser.add_argument("--reference", help="start:end of a reviewed event, used only for scoring after the run")
    options = parser.parse_args()
    rules = dict(local_selector.settings(), model=options.model)
    verified = local_selector.verify(rules["models"], options.model)
    duration = visual_events.source_seconds(options.source)
    think = False if options.model.startswith("qwen3.5") else None
    failures = []
    with Sampler(names=["ollama", "llama-server"], interval=1.0) as sampler:
        started = time.monotonic()
        with local_selector.runtime(rules) as server:
            def ask(system, user, schema, images):
                return local_selector.chat(server, options.model, system, user, schema, rules, images=images, think=think, output=300)

            def safe(system, user, schema, images):
                try:
                    return ask(system, user, schema, images)
                except local_selector.LocalModelError as exc:
                    failures.append(str(exc))
                    return {}, dict(error=str(exc))
            windows = visual_events.plan(duration, options.max_calls)
            if options.resume:
                answered = load_answers(options.resume, options.model, verified["digest"])
                records = visual_events.survey(
                    options.source, windows, safe, keep=options.keep_frames, answered=answered,
                    saved=lambda done: save_answers(options.resume, options.model, verified["digest"], duration, len(windows), done))
            else:
                records = visual_events.survey(options.source, windows, safe, keep=options.keep_frames)
            surveyed = time.monotonic()
            picked = visual_events.nominate([r for r in records if r["answer"]], options.nominations)
            checks = [(r, visual_events.verify(options.source, r, safe, duration=duration)) for r in picked]
        finished = time.monotonic()
    items, candidates = visual_events.to_evidence([r for r in records if r["answer"]], checks, options.model, duration)
    usage = [r["usage"] for r in records]+[u for _, c in checks for u in c["usage"]]
    report = dict(model=options.model, digest=verified["digest"], durationSeconds=duration, windows=len(windows),
                  seconds=dict(survey=round(surveyed-started, 1), verify=round(finished-surveyed, 1), total=round(finished-started, 1)),
                  calls=sum(not u.get("reused") for u in usage), failures=failures,
                  tokens=dict(prompt=sum(u.get("promptTokens") or 0 for u in usage), output=sum(u.get("outputTokens") or 0 for u in usage)),
                  perSurveySeconds=[r["usage"].get("seconds") for r in records],
                  memory={k: v for k, v in sampler.report().items() if k != "baseline"} | dict(baseline=sampler.baseline),
                  surveyCounts=dict(change={k: sum(r["answer"].get("change") == k for r in records) for k in ("none", "minor", "notable")},
                                    interest={k: sum(r["answer"].get("interest") == k for r in records) for k in ("low", "medium", "high")},
                                    withEvent=sum(bool(r["answer"].get("event")) for r in records)),
                  nominated=[dict(start=r["start"], end=r["end"], event=r["answer"].get("event"), change=r["answer"].get("change"),
                                  interest=r["answer"].get("interest"), question=r["answer"].get("stateQuestion")) for r in picked],
                  checks=[dict(start=r["start"], event=r["answer"].get("event"), confirmed=c["confirmed"], eventSeconds=c["eventSeconds"],
                               states=[[s["t"], s["state"]] for s in c["states"]]) for r, c in checks],
                  candidates=[{k: c[k] for k in ("id", "startSeconds", "endSeconds", "title", "rationale")} | dict(clip=c["clip"]) for c in candidates],
                  survey=[{k: r[k] for k in ("start", "end", "frames", "answer")} for r in records], evidence=items)
    if options.resume:
        # Times, tokens and memory above cover only the windows asked in this session.
        report["resumed"] = dict(reusedWindows=sum(bool(r["usage"].get("reused")) for r in records))
    if options.reference:
        a, b = (float(x) for x in options.reference.split(":"))
        inside = [r for r in records if overlaps(r["start"], r["end"], a, b)]
        report["scoredAgainst"] = dict(
            reference=[a, b], note="used only after the run, for scoring",
            surveyWindowsInside=[dict(start=r["start"], end=r["end"], answer=r["answer"]) for r in inside],
            nominatedInside=[n for n in report["nominated"] if overlaps(n["start"], n["end"], a, b)],
            confirmedInside=[c for c in report["checks"] if c["confirmed"] and overlaps(c["eventSeconds"], c["eventSeconds"], a-2, b+2)],
            confirmedElsewhere=sum(1 for c in report["checks"] if c["confirmed"] and not overlaps(c["eventSeconds"], c["eventSeconds"], a-2, b+2)),
            candidateClipsCovering=[c["id"] for c in candidates if overlaps(c["clip"]["startSeconds"], c["clip"]["endSeconds"], a, b)])
    options.output.parent.mkdir(parents=True, exist_ok=True)
    options.output.write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    summary = {k: report[k] for k in ("model", "windows", "seconds", "calls", "tokens", "surveyCounts")}
    summary["nominated"] = len(report["nominated"])
    summary["confirmed"] = sum(c["confirmed"] for c in report["checks"])
    summary["failures"] = len(failures)
    summary["peakRss"], summary["peakFootprint"] = report["memory"]["peakRssBytes"], report["memory"]["peakFootprintBytes"]
    if options.reference:
        s = report["scoredAgainst"]
        summary["reference"] = dict(windowsInside=len(s["surveyWindowsInside"]), nominatedInside=len(s["nominatedInside"]),
                                    confirmedInside=len(s["confirmedInside"]), confirmedElsewhere=s["confirmedElsewhere"],
                                    clipsCovering=len(s["candidateClipsCovering"]))
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
