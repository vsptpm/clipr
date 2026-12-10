"""Hybrid replay on NASA HWHAP 418: saved Gemini nominations, built into clips by local construction.

    python tests/moments_hybrid.py --studio-job storage/validation/sprint12/editorial --output storage/validation/sprint14/hybrid/nasa-hybrid.json

No provider request. The seeds are the December 6 Gemini answers already in the fixture: arm A's constrained picks and
arm B's complete moments. They go through `engine.moments` under the podcast policy, once with a 60 s limit and once
with the optional 90 s story limit, checked by the approved local model. Gemini's picks are another model's answer,
not ground truth; the developer annotations are one developer's reading, not an independent rating.
"""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine import highlights, local_selector, moments  # noqa: E402
from engine.stages import Store  # noqa: E402
from local_selector_benchmark import EXCLUDED, gemini_arms, score, transcript as fixture  # noqa: E402
from moments_benchmark import picks_of  # noqa: E402
from resource_probe import Sampler  # noqa: E402


def gemini_seeds(arm_a, arm_b):
    """Every distinct Gemini nomination as a seed, labelled with its origin."""
    seen, seeds = set(), []
    for arm, items in (("gemini-armA", arm_a), ("gemini-armB", arm_b)):
        for item in items:
            key = (item["startRow"], item["endRow"])
            if key not in seen:
                seen.add(key)
                seeds.append(dict(startRow=item["startRow"], endRow=item["endRow"], origin="gemini", title=arm))
    return seeds


def summary(result):
    return dict(recommended=len(result["recommendations"]), review=len(result.get("review", [])),
                rejected=len(result.get("rejected", [])), heldBack=result.get("heldBack"), refused=len(result.get("refused", [])),
                shortfall=result.get("shortfall"),
                clips=[dict(status=item.get("status"), kind=item.get("kind"), start=item["startSeconds"], end=item["endSeconds"],
                            seconds=round(item.get("durationSeconds", item["endSeconds"]-item["startSeconds"]), 1),
                            concerns=item.get("concerns", []), title=item.get("title", ""))
                       for item in result["recommendations"]+result.get("review", [])])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--studio-job", type=Path, required=True, help="Folder with nasa-transcript.json")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--store", type=Path, help="Stage store (default: beside the output)")
    parser.add_argument("--limits", default="60,90")
    options = parser.parse_args()
    source = json.loads((options.studio_job/"nasa-transcript.json").read_text(encoding="utf-8"))
    row_list = highlights.rows(source)
    data, fixed = fixture()
    assert [r["text"] for r in highlights.rows(fixed)] == [r["text"] for r in row_list], "Studio transcript differs from the fixture"
    arm_a, arm_b = gemini_arms(data, row_list)
    seeds = gemini_seeds(arm_a, arm_b)
    report = dict(note=__doc__.strip().splitlines()[0], seeds=len(seeds), providerRequests=0, arms={})
    report["arms"]["gemini-armA-saved"] = dict(score=score(row_list, arm_a, None, data["moments"]))
    report["arms"]["gemini-armB-saved"] = dict(score=score(row_list, arm_b, None, data["moments"]))
    rules = local_selector.settings()
    rules["model"] = rules["model"] or local_selector.DEFAULT_MODEL
    verified = local_selector.verify(rules["models"], rules["model"])
    store_path = options.store or options.output.with_suffix(".stages.sqlite3")
    options.output.parent.mkdir(parents=True, exist_ok=True)
    with local_selector.runtime(rules) as server:
        model_id = local_selector.model_id(rules, server, verified)+":"+moments.CACHE_VERSION

        def ask(request, beat):
            return local_selector.chat(server, rules["model"], request["system"], request["text"], request["schema"], rules,
                                       report=beat, label=request["version"])
        for limit in [float(x) for x in options.limits.split(",")]:
            with Sampler(names=["ollama", "llama-server"], interval=1.0) as sampler, Store(store_path) as store:
                started = time.monotonic()
                result = moments.run(source, seeds, ask, model_id=model_id, store=store, run_id=f"hybrid-{limit:g}",
                                     excluded=EXCLUDED, maximum=limit, policy="podcast")
                seconds = round(time.monotonic()-started, 2)
            usage = result["usage"]
            report["arms"][f"hybrid-{limit:g}s"] = dict(
                seconds=seconds, memory={k: v for k, v in sampler.report().items() if k != "baseline"},
                tokens=dict(prompt=sum(u.get("promptTokens") or 0 for u in usage), output=sum(u.get("outputTokens") or 0 for u in usage),
                            calls=len(usage)),
                requests=result.get("requests"), summary=summary(result), result=result,
                score=score(row_list, picks_of(row_list, result), arm_a+arm_b, data["moments"]))
            options.output.write_text(json.dumps(report, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    for name, arm in report["arms"].items():
        s = arm["score"]
        print(name, dict(clips=s["clips"], payoffHeld=f"{s['annotatedPayoffHeld']}/{s['annotatedMomentsTouched']}",
                         likenessMax=s["likenessMax"], byThird=s["byThird"], lengths=s["lengths"]),
              arm.get("seconds", ""), (arm.get("summary") or {}).get("shortfall", ""))


if __name__ == "__main__":
    main()
