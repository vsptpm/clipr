"""EDT-013 stage 1: the local selector against the saved Gemini answers and a no-model rule, on NASA HWHAP 418.

    python tests/local_selector_benchmark.py --output storage/validation/sprint11/selector.json [--arms deterministic,local] \
        [--budgets 60,90] [--cancel-check]

No provider is called. The Gemini arms are the answers saved from the approved December 6 run (arm A: candidate ids,
arm B: row ranges), read from tests/narrative_examples/nasa-hwhap-418.json. The local arm needs the configured runtime
and model (docs/LOCAL_SELECTOR.md).

Measures are machine-readable and labelled by what they are:
- valid candidate rate and windows answered first time (contract);
- narrative flags (a text rule) and whether a clip holds the payoff rows of a moment annotated by the developer
  (developer annotation, not an independent rating);
- agreement with Gemini's picks (agreement, not quality);
- diversity (word likeness, thirds), ending positions, speed, tokens and memory.
"""
import argparse
import json
import os
import sys
import tempfile
import threading
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ["CLIPR_HIGHLIGHT_PROMPT"] = "v3"

from engine import highlights, local_selector       # noqa: E402
from engine.stages import Store                       # noqa: E402
from engine.workspace import Cancelled                # noqa: E402
from resource_probe import Sampler                    # noqa: E402

FIXTURE = Path(__file__).parent/"narrative_examples"/"nasa-hwhap-418.json"
EXCLUDED = [(89.7, 112.6), (3831.6, 3851.7)]
DURATION = 3936.0


def transcript():
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    segments = [dict(start=start, end=end, text=text) for start, end, text in data["rows"]]
    return data, dict(version="transcript-v1", source=dict(durationSeconds=DURATION, title="NASA HWHAP 418"), segments=segments)


def clip(row_list, start, end, origin):
    begin, finish = highlights.edges(row_list, start, end)
    return dict(startRow=row_list[start]["id"], endRow=row_list[end]["id"], startSeconds=round(begin, 3), endSeconds=round(finish, 3),
                durationSeconds=round(finish-begin, 3), text=" ".join(row["text"] for row in row_list[start:end+1]), source=origin,
                ending=end-start)


def overlap(a, b):
    shared = min(a["endSeconds"], b["endSeconds"])-max(a["startSeconds"], b["startSeconds"])
    return max(0.0, shared)/min(a["durationSeconds"], b["durationSeconds"])


def score(row_list, items, gemini, moments):
    """Measures of one set of clips."""
    weight = highlights.weigher(row_list)
    vectors = [highlights.vector(item["text"], weight) for item in items]       # wording only: cosine of weighted words
    pairs = [sum(value*b.get(word, 0.0) for word, value in a.items()) for i, a in enumerate(vectors) for b in vectors[i+1:]]
    flags = [highlights.narrative_flags(row_list, int(item["startRow"][1:]), int(item["endRow"][1:])) for item in items]
    payoff = []
    for item in items:
        a, b = int(item["startRow"][1:]), int(item["endRow"][1:])
        for moment in moments:
            m0, m1 = int(moment["startRow"][1:]), int(moment["endRow"][1:])
            if a <= m1 and b >= m0:
                rows = [int(key[1:]) for key, role in moment["roles"].items() if role == "payoff"]
                payoff.append(all(a <= row <= b for row in rows))
                break
    agree = [any(overlap(item, other) >= 0.5 for other in gemini) for item in items] if gemini is not None else []
    return dict(clips=len(items), lengths=[item["durationSeconds"] for item in items],
                flagged=sum(bool(f) for f in flags), flags=Counter(flag for f in flags for flag in f),
                annotatedMomentsTouched=len(payoff), annotatedPayoffHeld=sum(payoff),
                agreesWithGemini=sum(agree) if gemini is not None else None,
                likenessMax=round(max(pairs), 3) if pairs else None, likenessMean=round(sum(pairs)/len(pairs), 3) if pairs else None,
                byThird=highlights.thirds(items, DURATION), endings=Counter(f"+{item['ending']}" for item in items if "ending" in item),
                spans=[[item["startSeconds"], item["endSeconds"], item.get("title", "")] for item in items])


def gemini_arms(data, row_list):
    arm_a = []
    for candidate in data["constrainedCandidates"]:
        start, extra = candidate[1:].split("+")
        arm_a.append(clip(row_list, int(start), int(start)+int(extra), "gemini"))
    seen, arm_b = set(), []
    for moment in data["moments"]:
        if "arm B" in moment["nominatedBy"] and moment["startRow"] not in seen:
            seen.add(moment["startRow"])
            arm_b.append(clip(row_list, int(moment["startRow"][1:]), int(moment["endRow"][1:]), "gemini"))
    return arm_a, arm_b


def run_arm(name, source, call, model_id, maximum, rules, store_path, sampler=None, cancel_after=None):
    store = Store(store_path)
    run = f"{name}-{maximum:g}-{int(time.time())}"
    cancelled_at = None
    if cancel_after:
        def cancel():
            nonlocal cancelled_at
            time.sleep(cancel_after)
            cancelled_at = time.monotonic()
            Store(store_path).cancel(run)
        threading.Thread(target=cancel, daemon=True).start()
    started = time.monotonic()
    try:
        result = highlights.build(source, call, count=5, minimum=15, maximum=maximum, model_id=model_id, store=store, run_id=run,
                                  excluded=EXCLUDED, window_rules=rules, attempts=1)
    except Cancelled:
        return dict(cancelled=True, cancelledAfter=cancel_after, stoppedSeconds=round(time.monotonic()-cancelled_at, 3) if cancelled_at else None)
    finally:
        store.close()
    elapsed = time.monotonic()-started
    again = None
    if not cancel_after:
        with Store(store_path) as second:
            repeat = highlights.build(source, call, count=5, minimum=15, maximum=maximum, model_id=model_id, store=second, run_id=run,
                                      excluded=EXCLUDED, window_rules=rules, attempts=1)
            again = dict(made=repeat["requests"]["made"], reused=repeat["requests"]["reused"],
                         same=[r["startRow"] for r in repeat["recommendations"]] == [r["startRow"] for r in result["recommendations"]])
    return dict(result=result, seconds=round(elapsed, 2), resume=again)


def summarise(row_list, outcome, gemini, moments):
    result = outcome["result"]
    accepted = sum(len(entry.get("accepted", ())) for entry in result["windows"])
    refused = sum(len(entry.get("refused", ())) for entry in result["windows"])
    read = [entry for entry in result["windows"] if entry["state"] in ("read", "reused")]
    usage = [entry.get("usage") or {} for entry in read]
    items = []
    for rec in result["recommendations"]:
        a, b = int(rec["startRow"][1:]), int(rec["endRow"][1:])
        items.append(dict(clip(row_list, a, b, result["origin"]["kind"]), title=rec["title"]))
    nominated = []
    for entry in result["windows"]:
        for acc in entry.get("accepted", ()):
            nominated.append(clip(row_list, int(acc["startRow"][1:]), int(acc["endRow"][1:]), result["origin"]["kind"]))
    return dict(origin=result["origin"], complete=result["complete"], windows=len(result["windows"]), windowsRead=len(read),
                windowsFailed=[dict(index=e["index"], state=e["state"], detail=e.get("detail")) for e in result["windows"] if e not in read],
                nominationsAccepted=accepted, nominationsRefused=refused,
                validCandidateRate=round(accepted/(accepted+refused), 3) if accepted+refused else None,
                refusedReasons=Counter(item["reason"] for entry in result["windows"] for item in entry.get("refused", ())),
                duplicates=len(result["duplicates"]), shortfall=result["shortfall"], seconds=outcome["seconds"], resume=outcome["resume"],
                perWindowSeconds=[u.get("seconds") for u in usage], promptTokens=[u.get("promptTokens") for u in usage],
                estimatedPromptTokens=[u.get("estimatedPromptTokens") for u in usage], outputTokens=[u.get("outputTokens") for u in usage],
                loadSeconds=[u.get("loadSeconds") for u in usage if u.get("loadSeconds")],
                candidatesOffered=[u.get("candidatesOffered") for u in usage],
                recommendations=score(row_list, items, gemini, moments), nominations=score(row_list, nominated, gemini, moments),
                recommendationDetail=[{k: r[k] for k in ("rank", "startRow", "endRow", "startSeconds", "endSeconds", "title", "reason", "score",
                                                         "narrativeFlags", "source")} for r in result["recommendations"]])


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--arms", default="deterministic,local")
    parser.add_argument("--budgets", default="60,90")
    parser.add_argument("--cancel-check", action="store_true", help="Also start a local run and cancel it after 20 s")
    args = parser.parse_args()
    data, source = transcript()
    row_list = highlights.rows(source)
    arm_a, arm_b = gemini_arms(data, row_list)
    gemini = arm_a+arm_b
    moments = data["moments"]
    rules = local_selector.settings()
    window = local_selector.window_rules(rules, row_list=row_list, maximum=60, excluded=EXCLUDED)
    report = dict(fixture=str(FIXTURE), rows=len(row_list), excluded=EXCLUDED, budgets=args.budgets,
                  windowRule=window["costName"], localWindows=len(highlights.windows(row_list, **{k: v for k, v in window.items() if k != "costName"})),
                  gemini=dict(note="Saved answers from the approved December 6 run (gemini-3.1-flash-lite). Arm A read 2 of 3 windows; "
                                   "arm B nominations were 80-150 s and none fit 15-60 s.",
                              armA=score(row_list, arm_a, None, moments), armB=score(row_list, arm_b, None, moments)),
                  arms={})
    store_path = Path(tempfile.mkdtemp(prefix="clipr-selector-"))/"stages.sqlite3"
    for maximum in [float(value) for value in args.budgets.split(",")]:
        window = local_selector.window_rules(rules, row_list=row_list, maximum=maximum, excluded=EXCLUDED)
        if "deterministic" in args.arms:
            outcome = run_arm("deterministic", source, local_selector.baseline(source), "deterministic:density-v1", maximum, window, store_path)
            report["arms"][f"deterministic-{maximum:g}"] = summarise(row_list, outcome, gemini, moments)
        if "local" in args.arms:
            rules["model"] = rules["model"] or local_selector.DEFAULT_MODEL
            verified = local_selector.verify(rules["models"], rules["model"])
            with Sampler() as sampler:
                with local_selector.runtime(rules) as server:
                    sampler.add(server["pid"])
                    call = local_selector.caller(server, rules["model"], rules)
                    outcome = run_arm("local", source, call, local_selector.model_id(rules, server, verified), maximum, window, store_path)
            summary = summarise(row_list, outcome, gemini, moments)
            summary["memory"] = sampler.report()
            summary["runtime"] = dict(version=server["version"], model=rules["model"], digest=verified["digest"], sizeBytes=verified["sizeBytes"])
            report["arms"][f"local-{maximum:g}"] = summary
            print(json.dumps({f"local-{maximum:g}": {k: summary[k] for k in ("seconds", "validCandidateRate", "windowsRead", "windows")}}), flush=True)
    if args.cancel_check:
        rules["model"] = rules["model"] or local_selector.DEFAULT_MODEL
        verified = local_selector.verify(rules["models"], rules["model"])
        with local_selector.runtime(rules) as server:
            pid = server["pid"]
            call = local_selector.caller(server, rules["model"], rules)
            outcome = run_arm("cancel", source, call, local_selector.model_id(rules, server, verified)+":cancel", 60.0, window, store_path,
                              cancel_after=20)
        import psutil
        stopped = time.monotonic()
        outcome["runtimeGone"] = not psutil.pid_exists(pid) or psutil.Process(pid).status() == psutil.STATUS_ZOMBIE
        report["cancel"] = outcome
    text = json.dumps(report, indent=1, ensure_ascii=False, default=str)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(text, encoding="utf-8")
    print(json.dumps({name: {k: arm[k] for k in ("seconds", "validCandidateRate", "windowsRead", "windows")} for name, arm in report["arms"].items()}))


if __name__ == "__main__":
    main()
