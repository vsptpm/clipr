"""Why Gemma 3 4B aborts some Malayalam glosses with "token repeat limit reached" (EDT-013 stage 2, LNG-003; research).

    python tests/gemma_repeat_probe.py --eval storage/validation/sprint12/malayalam/paalukachal-eval.json \
        --output storage/validation/sprint12/malayalam/gemma-repeat-probe.json

Re-asks the gloss request for every passage whose Gemma gloss failed in a saved evaluation, under a few settings, and
records whether it finishes, how many tokens it wrote and the text it was repeating when it stopped. Settings:
`baseline` (the evaluation's own: temperature 0, repeat penalty 1, schema), `penalty` (repeat penalty 1.1 over the
last 64 tokens), `sampled` (temperature 0.3, seed 7), `no-schema` (the same instructions without the JSON grammar).
These are probes, not production settings: the selector's settings are unchanged.
"""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine import local_selector  # noqa: E402
from malayalam_editorial_eval import GLOSS_SCHEMA, GLOSS_SYSTEM  # noqa: E402
from resource_probe import Sampler  # noqa: E402

MODEL = "gemma3:4b-it-q4_K_M"
SETTINGS = dict(baseline=(dict(), True), penalty=(dict(repeat_penalty=1.1, repeat_last_n=64), True),
                sampled=(dict(temperature=0.3), True), **{"no-schema": (dict(), False)})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--eval", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--passages", help="comma-separated passage ids; default every failed Gemma gloss")
    options = parser.parse_args()
    saved = json.loads(options.eval.read_text(encoding="utf-8"))
    records = saved["models"][MODEL]["records"]
    wanted = options.passages.split(",") if options.passages else [r["passage"] for r in records if r.get("glossError")]
    ids = list(saved["rows"])
    regions = {p["id"]: p for p in saved["passages"]}
    rules = dict(local_selector.settings(), model=MODEL)
    local_selector.verify(rules["models"], MODEL, check_hashes=True)
    out = dict(note=__doc__.strip().splitlines()[0], model=MODEL, source=str(options.eval), passages=wanted, results=[])
    with Sampler(names=["ollama", "llama-server"], interval=1.0) as sampler:
        with local_selector.runtime(rules) as server:
            for passage in wanted:
                region = regions[passage]
                rows = ids[ids.index(region["startRow"]):ids.index(region["endRow"])+1]
                text = "\n".join(f"{row}|{saved['rows'][row][2]}" for row in rows)
                for name, (sampling, constrained) in SETTINGS.items():
                    system = GLOSS_SYSTEM if constrained else GLOSS_SYSTEM+" Answer as JSON with the keys translation, summary, language, englishWords, unclear and tone."
                    started = time.monotonic()
                    entry = dict(passage=passage, setting=name, sampling=sampling, schema=constrained)
                    try:
                        answer, usage = local_selector.chat(server, MODEL, system, text, GLOSS_SCHEMA if constrained else None, rules,
                                                            label=f"{passage} {name}", output=900, sampling=sampling)
                        entry.update(finished=True, usage=usage, answer=answer if constrained else answer[:1200])
                    except local_selector.LocalModelError as exc:
                        entry.update(finished=False, error=str(exc))
                    entry["seconds"] = round(time.monotonic()-started, 1)
                    out["results"].append(entry)
                    print(passage, name, entry["finished"], entry.get("error", "")[:220], flush=True)
    out["memory"] = sampler.report()
    options.output.parent.mkdir(parents=True, exist_ok=True)
    options.output.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
