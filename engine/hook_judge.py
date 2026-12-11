"""Experimental local-model editorial judge (Sprint 33/34, EDT-043). Evaluation only; never used by Studio.

For each item of an `engine.editorial_eval` dataset, one schema-constrained request to an installed local model
(Ollama runtime under storage/models, no download, no network) rates five editorial dimensions from the transcript:
hook (first seconds), standalone context, payoff, ending and overall worth, each 1-5. The answers are a local model
reading, never a human rating, and are written to their own file for `editorial_eval score --readings`.

    python -m engine.hook_judge --dataset storage/validation/sprint36/dataset.json --model gemma3:4b-it-q4_K_M \
        --output storage/validation/sprint36/judge-gemma3.json
"""
from __future__ import annotations

import argparse
import json
import statistics
import time
from pathlib import Path

from . import local_selector

PROMPT_VERSION = "hook-judge-v1"
FIELDS = ("hook", "standalone", "payoff", "ending", "worth")
SYSTEM = (
    "You are a strict short-video editor. You judge one candidate clip cut from a longer video, using only its automatic "
    "transcript, which may contain recognition errors and may be in Malayalam, English or both. Judge what a viewer who "
    "has NOT seen the long video would experience. Rate each dimension from 1 (poor) to 5 (excellent):\n"
    "hook: do the first seconds (OPENING) make a viewer want to keep watching (a question, a surprising or concrete claim, "
    "conflict, emotion, a promise)? Greetings, channel introductions and filler score 1-2.\n"
    "standalone: can the clip be understood without the earlier part of the video (no unexplained 'he', 'that', 'this "
    "one', no answer without its question)?\n"
    "payoff: does the clip deliver something (an answer, reveal, result, punchline, useful tip, emotional moment)?\n"
    "ending: does it end on a finished thought or reaction, not mid-sentence or mid-dialogue?\n"
    "worth: overall, would you post this as a short video?\n"
    "Most candidates are average: use 3 unless the transcript clearly justifies higher or lower.")


def schema():
    rating = {"type": "integer", "minimum": 1, "maximum": 5}
    return {"type": "object", "properties": {**{f: rating for f in FIELDS}, "reason": {"type": "string", "maxLength": 200}},
            "required": [*FIELDS, "reason"]}


def prompt(item):
    return (f"Language: {item['language']}. Clip length: {item['seconds']:.0f} s.\n"
            f"BEFORE THE CLIP (not shown to viewers, context only): {item['before'][:600] or '(start of video)'}\n"
            f"OPENING (first 10 s): {item['opening'][:600] or '(no speech)'}\n"
            f"FULL CLIP TRANSCRIPT: {item['text'][:2400] or '(no speech)'}\n"
            f"AFTER THE CLIP (not shown): {item['after'][:300] or '(end of video)'}\n"
            "Return the five ratings and a one-sentence reason.")


def run(dataset, model, limit=None):
    items = dataset["items"][:limit] if limit else dataset["items"]
    rules = local_selector.settings() | dict(model=model, output=200)
    verified = local_selector.verify(rules["models"], model)
    think = False if model.startswith(("qwen3.5", "qwen3")) else None
    readings, seconds = [], []
    started = time.monotonic()
    with local_selector.runtime(rules) as server:
        for item in items:
            if not item["text"]:
                readings.append(dict(id=item["id"], skipped="no transcript text"))
                continue
            began = time.monotonic()
            try:
                answer, _usage = local_selector.chat(server, model, SYSTEM, prompt(item), schema(), rules, think=think,
                                                     output=200, label="hook judge")
            except local_selector.LocalModelError as exc:
                readings.append(dict(id=item["id"], error=str(exc)[:200]))
                continue
            seconds.append(time.monotonic()-began)
            answer = answer if isinstance(answer, dict) else json.loads(answer)
            readings.append(dict(id=item["id"], **{f: answer.get(f) for f in FIELDS}, reason=str(answer.get("reason", ""))[:200]))
    return dict(version=PROMPT_VERSION, label=f"local model {model}", fields=list(FIELDS), evaluationOnly=True,
                note="Local model reading, not a human rating.", model=dict(name=model, digest=verified["digest"],
                temperature=0, seed=rules["seed"]), wallSeconds=round(time.monotonic()-started, 1),
                callSeconds=dict(median=round(statistics.median(seconds), 2), max=round(max(seconds), 2),
                                 n=len(seconds)) if seconds else None, readings=readings)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--limit", type=int)
    args = parser.parse_args(argv)
    result = run(json.loads(args.dataset.read_text(encoding="utf-8")), args.model, args.limit)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("wallSeconds", "callSeconds")}))


if __name__ == "__main__":
    main()
