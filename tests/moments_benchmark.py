"""Editorial pipeline v2 on NASA HWHAP 418: before (saved Studio Qwen picks, saved Gemini answers) and after.

    python tests/moments_benchmark.py --studio-job storage/validation/sprint12/editorial --output storage/validation/sprint12/editorial/benchmark.json

Inputs are files already on disk: the Studio job's transcript and highlights (the 36 saved local candidates seed
discovery, so no discovery inference is repeated) and the saved December 6 Gemini answers in the fixture. Runs the new
pipeline twice, without a model (mechanical roles, rule checks) and with the approved local model, under the memory
sampler. Gemini's picks are another model's answer, not ground truth; the developer annotations of 5 moments are one
developer's reading, not an independent rating.
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine import highlights, local_selector, moments  # noqa: E402
from engine.stages import Store  # noqa: E402
from local_selector_benchmark import DURATION, EXCLUDED, clip, gemini_arms, score, transcript as fixture  # noqa: E402
from resource_probe import Sampler  # noqa: E402


def picks_of(row_list, result):
    out = []
    for item in result["recommendations"]:
        a, b = narrative_rows(item)
        out.append(dict(clip(row_list, a, b, result["origin"]["kind"]), title=item.get("title", ""), kind=item.get("kind", "continuous"),
                        durationSeconds=item.get("durationSeconds", item["endSeconds"]-item["startSeconds"])))
    return out


def narrative_rows(item):
    return int(item["startRow"][1:]), int(item["endRow"][1:])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--studio-job", type=Path, required=True, help="Folder with nasa-transcript.json and nasa-qwen-highlights.json")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--skip-model", action="store_true")
    parser.add_argument("--run", default="model-1", help="Stage run id; finished requests with the same identity are reused")
    options = parser.parse_args()
    source = json.loads((options.studio_job/"nasa-transcript.json").read_text(encoding="utf-8"))
    saved = json.loads((options.studio_job/"nasa-qwen-highlights.json").read_text(encoding="utf-8"))
    seeds = moments.seeds_from(saved)
    row_list = highlights.rows(source)
    data, fixed = fixture()
    assert [r["text"] for r in highlights.rows(fixed)] == [r["text"] for r in row_list], "Studio transcript differs from the fixture"
    arm_a, arm_b = gemini_arms(data, row_list)
    gemini = arm_a+arm_b
    annotated = data["moments"]
    report = dict(note=__doc__.strip().splitlines()[0], seeds=len(seeds), arms={})
    saved_items = [dict(clip(row_list, int(r["startRow"][1:]), int(r["endRow"][1:]), "local-ai"), title=r["title"]) for r in saved["recommendations"]]
    report["arms"]["before-qwen-studio"] = dict(score=score(row_list, saved_items, gemini, annotated), picks=[[i["startSeconds"], i["endSeconds"], i["title"]] for i in saved_items])
    report["arms"]["gemini-armA"] = dict(score=score(row_list, arm_a, None, annotated))
    report["arms"]["gemini-armB"] = dict(score=score(row_list, arm_b, None, annotated))
    store_path = options.studio_job/"stages.sqlite3"
    started = time.monotonic()
    with Store(store_path) as store:
        result = moments.run(source, seeds, None, store=store, run_id=f"nomodel-{int(time.time())}", excluded=EXCLUDED)
    report["arms"]["after-no-model"] = dict(seconds=round(time.monotonic()-started, 2), result=result,
                                            score=score(row_list, picks_of(row_list, result), gemini, annotated))
    if not options.skip_model:
        rules = local_selector.settings()
        rules["model"] = rules["model"] or local_selector.DEFAULT_MODEL
        verified = local_selector.verify(rules["models"], rules["model"])
        with Sampler(names=["ollama", "llama-server"], interval=1.0) as sampler:
            started = time.monotonic()
            with Store(store_path) as store, local_selector.runtime(rules) as server:
                def ask(request, beat):
                    return local_selector.chat(server, rules["model"], request["system"], request["text"], request["schema"], rules,
                                               report=beat, label=request["version"])
                model_id = local_selector.model_id(rules, server, verified)+":"+moments.CACHE_VERSION
                result = moments.run(source, seeds, ask, model_id=model_id, store=store, run_id=options.run, excluded=EXCLUDED)
            seconds = round(time.monotonic()-started, 2)
        usage = result["usage"]
        report["arms"]["after-local-model"] = dict(
            seconds=seconds, memory={k: v for k, v in sampler.report().items() if k != "baseline"} | dict(baseline=sampler.baseline),
            tokens=dict(prompt=sum(u.get("promptTokens") or 0 for u in usage), output=sum(u.get("outputTokens") or 0 for u in usage),
                        calls=len(usage), byKind={k: sum(1 for u in usage if u["kind"] == k) for k in ("moment-construct", "moment-verify")},
                        perCallSeconds=[u.get("seconds") for u in usage]),
            result=result, score=score(row_list, picks_of(row_list, result), gemini, annotated))
    options.output.parent.mkdir(parents=True, exist_ok=True)
    options.output.write_text(json.dumps(report, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    for name, arm in report["arms"].items():
        s = arm["score"]
        print(name, dict(clips=s["clips"], flagged=s["flagged"], payoffHeld=f"{s['annotatedPayoffHeld']}/{s['annotatedMomentsTouched']}",
                         agreesWithGemini=s["agreesWithGemini"], likenessMax=s["likenessMax"], byThird=s["byThird"]), arm.get("seconds", ""))


if __name__ == "__main__":
    main()
