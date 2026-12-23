"""Local semantic check of candidate clips (Sprint 21 item 4). Experimental, evaluation only, CLI only.

A local model answers five small questions about one candidate clip at a time, reading only the transcript rows inside
the clip: is the opening engaging, is the context understandable without the earlier video, is there a payoff, does the
ending complete the thought, is it worth sharing. Each answer is yes, no or unsure and must cite evidence as row ids of
the clip, optionally with a short quote. The code checks every citation: a yes or no that cites no row, a row outside
the clip, an unknown row or a quote not found in the cited row is "ungrounded" and counts as unsure.

The answers are a local model reading (not a human rating). They never replace the rule score: `rerank` adds a small,
bounded adjustment, `weight * (semantic - 50)` points, so an all-unsure reading leaves the rule order untouched and with
the default weight a clip moves at most 10 points on the 0-100 rule scale. Semantic is a tie-breaker and adjuster.

Requests run through `local_selector` (private Ollama child, pinned model layers, one heavy model, memory admission),
with temperature 0 and a fixed seed. Answers are cached by (model digest, prompt version, candidate text hash), so a
rerun of the same pool costs nothing.
"""
import argparse
import hashlib
import json
import os
import statistics
import sys
import threading
import time
import unicodedata
from pathlib import Path

from . import highlights, local_selector
from .runtime import semantic_cache

ROOT = Path(__file__).resolve().parents[1]
PROMPT_VERSION = "semantic-check-v1"
LABEL = "local model reading (not a human rating)"
ANSWERS = ("yes", "no", "unsure")
VALUE = dict(yes=1.0, no=0.0, unsure=0.5)
QUESTIONS = (
    ("opening", "Is the opening engaging: would the first line make a viewer keep watching?"),
    ("context", "Is the context understandable without the earlier part of the video?"),
    ("payoff", "Does the clip deliver a meaningful payoff or point?"),
    ("ending", "Is the ending complete, not cut in the middle of a thought?"),
    ("share", "Is the clip worth sharing on its own?"),
)
KEYS = tuple(key for key, _ in QUESTIONS)
QUOTE_LIMIT = 80
OUTPUT_TOKENS = 700
DEFAULT_WEIGHT = 0.2
DEFAULT_CACHE = ROOT/"storage"/"cache"/"semantic-check"

SYSTEM = ("You review one short video clip from its transcript. The transcript is automatic speech recognition and may be "
          "noisy. Answer each question with yes, no or unsure. For every yes or no, cite the row ids of the clip that show "
          "it, and optionally copy a short exact quote (at most 8 words) from the first cited row. Say unsure when the text "
          "does not let you tell. Do not assume a clip is good.")


# ---- prompt and schema --------------------------------------------------------------------------------------

def clip_rows(pool, candidate):
    """The rows inside a candidate, from its start row to its end row, inclusive."""
    ids = [row["id"] for row in pool["rows"]]
    try:
        first, last = ids.index(candidate["startRow"]), ids.index(candidate["endRow"])
    except ValueError:
        raise ValueError(f"Candidate {candidate.get('id')} names a row that is not in the pool") from None
    if last < first:
        raise ValueError(f"Candidate {candidate.get('id')} ends before it starts")
    return pool["rows"][first:last+1]


def build_prompt(rows, language=None):
    """(system, user) for one candidate. Only the clip's own rows are shown."""
    lines = "\n".join(f"{row['id']} | {' '.join(row['text'].split())}" for row in rows)
    spoken = local_selector.LANGUAGE_NAMES.get((language or "").split("-")[0], language) if language else None
    questions = "\n".join(f"{key}: {text}" for key, text in QUESTIONS)
    user = (f"Clip transcript{f' ({spoken})' if spoken else ''}, one row per line, id | text:\n{lines}\n\n"
            f"Questions:\n{questions}\n\nAnswer every question in JSON.")
    return SYSTEM, user


def schema(rows):
    """Evidence first, then the answer; row ids closed to the clip's rows; quotes bounded."""
    item = {"type": "object", "required": ["rows", "quote", "answer"], "additionalProperties": False,
            "properties": {"rows": {"type": "array", "items": {"type": "string", "enum": [row["id"] for row in rows]},
                                    "maxItems": 3},
                           "quote": {"type": "string", "maxLength": QUOTE_LIMIT},
                           "answer": {"type": "string", "enum": list(ANSWERS)}}}
    return {"type": "object", "required": list(KEYS), "additionalProperties": False,
            "properties": {key: item for key in KEYS}}


# ---- grounding and scoring ----------------------------------------------------------------------------------

def _normal(text):
    return " ".join(unicodedata.normalize("NFC", str(text)).casefold().split())


def ground(answer, rows, all_ids=()):
    """One answer checked against the clip: {answer, value, rows, quote, grounded, reason}.

    A yes or no must cite at least one row; every cited row must be known and inside the clip; a quote, when given,
    must occur in a cited row's text (whitespace and case ignored). Anything else is ungrounded and counts as unsure.
    """
    answer = answer if isinstance(answer, dict) else {}
    said = answer.get("answer") if answer.get("answer") in ANSWERS else None
    cited = [str(item) for item in answer.get("rows") or [] if isinstance(item, (str, int))]
    quote = str(answer.get("quote") or "").strip()
    inside = {row["id"]: row for row in rows}
    known = set(all_ids) | set(inside)
    reason = None
    if said is None:
        reason = "no valid answer"
    elif said != "unsure":
        if not cited:
            reason = "no row cited"
        elif any(item not in known for item in cited):
            reason = "unknown row cited"
        elif any(item not in inside for item in cited):
            reason = "row outside the clip cited"
        elif quote and not any(_normal(quote) in _normal(inside[item]["text"]) for item in cited):
            reason = "quote not found in the cited rows"
    elif cited and any(item not in inside for item in cited):
        reason = "row outside the clip cited"
    grounded = reason is None
    final = said if grounded else "unsure"
    return dict(answer=final, said=said, value=VALUE[final], rows=cited, quote=quote, grounded=grounded, reason=reason)


def score(checked):
    """Semantic score 0-100: the mean of yes=1, no=0, unsure or ungrounded=0.5 over the questions answered."""
    values = [checked[key]["value"] for key in KEYS if key in checked]
    return round(100*sum(values)/len(values), 1) if values else 50.0


def rerank(pool, answers, weight=DEFAULT_WEIGHT):
    """Candidates reordered by rule score plus `weight * (semantic - 50)`. The rule score is kept unchanged.

    `answers` maps candidate id to a checked reading ({"semantic": score, ...}). A candidate without one is adjusted by 0.
    Ties go to the higher rule score, then the original rank.
    """
    items = []
    for position, candidate in enumerate(pool["candidates"]):
        semantic = (answers.get(candidate["id"]) or {}).get("semantic")
        adjustment = round(weight*(semantic-50), 2) if semantic is not None else 0.0
        items.append(dict(id=candidate["id"], ruleRank=candidate.get("rank", position+1), ruleScore=candidate["ruleScore"],
                          semantic=semantic, adjustment=adjustment, blended=round(candidate["ruleScore"]+adjustment, 2)))
    items.sort(key=lambda item: (-item["blended"], -item["ruleScore"], item["ruleRank"]))
    for rank, item in enumerate(items, 1):
        item["rank"] = rank
    return items


def summary(readings):
    """Saturation and discrimination over checked readings: per-question shares, grounded share, score spread."""
    readings = [reading for reading in readings if reading.get("checked")]
    count = len(readings)
    questions = {}
    for key in KEYS:
        rows = [reading["checked"][key] for reading in readings]
        said = [row["said"] for row in rows]
        questions[key] = dict(yesShare=_share(said, "yes"), noShare=_share(said, "no"), unsureShare=_share(said, "unsure"),
                              groundedShare=round(sum(row["grounded"] for row in rows)/count, 3) if count else None,
                              finalYesShare=_share([row["answer"] for row in rows], "yes"),
                              reasons=_counts(row["reason"] for row in rows if row["reason"]))
    answers = [reading["checked"][key] for reading in readings for key in KEYS]
    scores = [reading["semantic"] for reading in readings]
    patterns = {"".join(reading["checked"][key]["answer"][0] for key in KEYS) for reading in readings}
    return dict(candidates=count, questions=questions,
                yesShare=_share([row["said"] for row in answers], "yes"),
                groundedShare=round(sum(row["grounded"] for row in answers)/len(answers), 3) if answers else None,
                allYesShare=round(sum(all(reading["checked"][key]["said"] == "yes" for key in KEYS) for reading in readings)/count, 3) if count else None,
                semanticMean=round(statistics.fmean(scores), 2) if scores else None,
                semanticStdev=round(statistics.pstdev(scores), 2) if scores else None,
                distinctScores=len(set(scores)), distinctPatterns=len(patterns))


def _share(values, wanted):
    values = list(values)
    return round(sum(value == wanted for value in values)/len(values), 3) if values else None


def _counts(values):
    found = {}
    for value in values:
        found[value] = found.get(value, 0)+1
    return found


def kendall_tau(first, second):
    """Kendall's tau-a between two orderings of the same ids."""
    where = {item: index for index, item in enumerate(second)}
    pairs = [(a, b) for i, a in enumerate(first) for b in first[i+1:]]
    if not pairs:
        return None
    agree = sum(1 if where[a] < where[b] else -1 for a, b in pairs)
    return round(agree/len(pairs), 3)


# ---- cache --------------------------------------------------------------------------------------------------

def text_hash(rows):
    return hashlib.sha256("\n".join(f"{row['id']}|{row['text']}" for row in rows).encode()).hexdigest()


def cache_key(digest, rows, prompt_version=PROMPT_VERSION):
    return hashlib.sha256(f"{digest}|{prompt_version}|{text_hash(rows)}".encode()).hexdigest()[:32]


class Cache:
    """One JSON file per (model digest, prompt version, candidate text hash)."""
    def __init__(self, folder):
        self.folder = Path(folder) if folder else None

    def get(self, key):
        path = self.folder/f"{key}.json" if self.folder else None
        if path and path.is_file():
            return json.loads(path.read_text(encoding="utf-8"))
        return None

    def put(self, key, value):
        if not self.folder:
            return
        self.folder.mkdir(parents=True, exist_ok=True)
        staged = self.folder/f".{key}.{os.getpid()}.tmp"
        staged.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
        staged.replace(self.folder/f"{key}.json")


# ---- running ------------------------------------------------------------------------------------------------

def check(pool, candidates, ask, digest, cache=None, prompt_version=PROMPT_VERSION):
    """Readings for `candidates`: [{id, checked, semantic, usage, cached, seconds}]. `ask(system, user, schema)` -> (answer, usage)."""
    cache = cache or Cache(None)
    all_ids = [row["id"] for row in pool["rows"]]
    language = (pool.get("source") or {}).get("language")
    readings = []
    for candidate in candidates:
        rows = clip_rows(pool, candidate)
        key = cache_key(digest, rows, prompt_version)
        stored, started = cache.get(key), time.monotonic()
        error, hit = None, stored is not None
        if stored is None:
            system, user = build_prompt(rows, language)
            try:
                raw, usage = ask(system, user, schema(rows))
                stored = dict(raw=raw, usage=usage, promptVersion=prompt_version, textHash=text_hash(rows))
                cache.put(key, stored)
            except local_selector.LocalModelError as exc:
                error = str(exc)
        reading = dict(id=candidate["id"], cacheKey=key, cached=hit, seconds=round(time.monotonic()-started, 3), label=LABEL)
        if error:
            reading.update(error=error, checked=None, semantic=None)
        else:
            raw = stored["raw"] if isinstance(stored.get("raw"), dict) else {}
            checked = {key_: ground(raw.get(key_), rows, all_ids) for key_ in KEYS}
            reading.update(checked=checked, semantic=score(checked), usage=stored.get("usage"), raw=raw)
        readings.append(reading)
    return readings


class Memory:
    """Peak resident memory of a process tree and the lowest available system memory, sampled every 0.2 s."""
    def __init__(self, pid):
        self.pid, self.peak, self.minimum, self.stop = pid, 0, None, threading.Event()
        self.thread = threading.Thread(target=self.run, daemon=True)

    def run(self):
        import psutil
        try:
            root = psutil.Process(self.pid)
        except psutil.NoSuchProcess:
            return
        while not self.stop.is_set():
            total = 0
            try:
                for process in [root, *root.children(recursive=True)]:
                    try:
                        total += process.memory_info().rss
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        pass
            except psutil.NoSuchProcess:
                break
            available = psutil.virtual_memory().available
            self.peak = max(self.peak, total)
            self.minimum = available if self.minimum is None else min(self.minimum, available)
            self.stop.wait(0.2)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *args):
        self.stop.set()
        self.thread.join()


def run(pool, model, top, cache_folder=DEFAULT_CACHE, weight=DEFAULT_WEIGHT):
    """Check the top `top` candidates with a pinned local model and return the full report."""
    if cache_folder is DEFAULT_CACHE:       # the default belongs to the environment's storage (INF-021)
        cache_folder = semantic_cache()
    import resource
    rules = local_selector.settings() | dict(model=model, output=OUTPUT_TOKENS)
    verified = local_selector.verify(rules["models"], model)
    candidates = sorted(pool["candidates"], key=lambda item: item.get("rank", 0))[:top]
    cache = Cache(cache_folder)
    digest = verified["digest"]
    pending = [c for c in candidates if cache.get(cache_key(digest, clip_rows(pool, c))) is None]
    started, server_info, memory = time.monotonic(), None, None
    think = False if model.startswith("qwen3.5") else None
    if pending:
        with local_selector.runtime(rules) as server:
            server_info = dict(version=server["version"])
            with Memory(server["pid"]) as memory:
                ask = lambda system, user, shape: local_selector.chat(server, model, system, user, shape, rules, think=think,
                                                                      output=OUTPUT_TOKENS, label="semantic check")
                readings = check(pool, candidates, ask, digest, cache)
    else:
        readings = check(pool, candidates, lambda *a: (_ for _ in ()).throw(AssertionError("cache miss")), digest, cache)
    wall = round(time.monotonic()-started, 3)
    children = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    children = children if sys.platform == "darwin" else children*1024
    subset = dict(pool, candidates=candidates)
    ranked = rerank(subset, {reading["id"]: reading for reading in readings if reading.get("semantic") is not None}, weight)
    rule_order = [c["id"] for c in candidates]
    new_order = [item["id"] for item in ranked]
    seconds = [reading["usage"]["seconds"] for reading in readings if reading.get("usage") and not reading["cached"]]
    return dict(version=PROMPT_VERSION, label=LABEL, evaluationOnly=True,
                note="Answers are a local model reading (not a human rating). The rule score is kept; semantic only adjusts it.",
                model=dict(name=model, digest=digest, runtime=server_info, seed=rules["seed"], temperature=0,
                           context=rules["context"], output=OUTPUT_TOKENS, think=think),
                source=pool.get("source"), top=len(candidates), weight=weight,
                resources=dict(wallSeconds=wall, modelCalls=len(seconds),
                               callSeconds=dict(total=round(sum(seconds), 3), median=round(statistics.median(seconds), 3),
                                                max=round(max(seconds), 3)) if seconds else None,
                               peakServerRssBytes=memory.peak if memory else None,
                               minAvailableBytes=memory.minimum if memory else None,
                               childrenMaxRssBytes=children if pending else None),
                summary=summary(readings),
                order=dict(rule=rule_order, reranked=new_order, kendallTau=kendall_tau(rule_order, new_order),
                           moved=sum(a != b for a, b in zip(rule_order, new_order))),
                ranked=ranked, readings=readings)


# ---- a stand-in pool ----------------------------------------------------------------------------------------

def test_pool(transcript, count=40, minimum=15, maximum=60, video_id=None, duration=None):
    """A rule-based pool in the discovery shape, for use until a real pool exists: across the whole transcript, the
    candidates densest in distinctive words (the `local_selector.baseline` rule), not overlapping, scaled so the best is 100.
    """
    row_list = highlights.rows(transcript)
    weight = highlights.weigher(row_list)
    found = highlights.candidates(row_list, (0, len(row_list)-1), minimum, maximum)
    scored = []
    for start, ends in found.items():
        for end in ends:
            words = [term for row in row_list[start:end+1] for term in highlights.terms(row["text"])]
            if not words:
                continue
            seconds = max(row_list[end]["end"]-row_list[start]["start"], 1.0)
            density = sum(weight(term) for term in set(words))/seconds
            flags = highlights.narrative_flags(row_list, start, end)
            scored.append((density*(0.7 if flags else 1.0), start, end))
    chosen = []
    for value, start, end in sorted(scored, reverse=True):
        if all(end < a or start > b for _, a, b in chosen):
            chosen.append((value, start, end))
        if len(chosen) == count:
            break
    top = (chosen[0][0] if chosen else 0.0) or 1.0
    language = (transcript.get("language") or {}).get("requested")
    return dict(source=dict(videoId=video_id, durationSeconds=duration, language=language,
                            pool="semantic_check.test_pool (density rule, stand-in)"),
                rows=[dict(id=row["id"], start=row["start"], end=row["end"], text=row["text"]) for row in row_list],
                candidates=[dict(id=f"c{rank:03d}", startSeconds=row_list[start]["start"], endSeconds=row_list[end]["end"],
                                 startRow=row_list[start]["id"], endRow=row_list[end]["id"],
                                 ruleScore=round(100*value/top, 1), rank=rank)
                            for rank, (value, start, end) in enumerate(chosen, 1)])


def main(argv=None):
    parser = argparse.ArgumentParser(description="Local semantic check of a candidate pool (evaluation only).")
    parser.add_argument("--pool", type=Path, help="pool JSON (source, rows, candidates)")
    parser.add_argument("--transcript", type=Path, help="build a stand-in rule pool from this transcript instead")
    parser.add_argument("--write-pool", type=Path, help="with --transcript: also save the stand-in pool here")
    parser.add_argument("--model", default="gemma3:4b-it-q4_K_M")
    parser.add_argument("--top", type=int, default=25)
    parser.add_argument("--weight", type=float, default=DEFAULT_WEIGHT)
    parser.add_argument("--cache", type=Path, default=semantic_cache())
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.pool:
        pool = json.loads(args.pool.read_text(encoding="utf-8"))
    elif args.transcript:
        pool = test_pool(json.loads(args.transcript.read_text(encoding="utf-8")))
        if args.write_pool:
            args.write_pool.parent.mkdir(parents=True, exist_ok=True)
            args.write_pool.write_text(json.dumps(pool, ensure_ascii=False, indent=1), encoding="utf-8")
    else:
        parser.error("give --pool or --transcript")
    report = run(pool, args.model, args.top, args.cache, args.weight)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    staged = args.output.with_suffix(args.output.suffix+".tmp")
    staged.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    staged.replace(args.output)
    s, r = report["summary"], report["resources"]
    print(json.dumps(dict(label=LABEL, wallSeconds=r["wallSeconds"], calls=r["modelCalls"], peakServerRssBytes=r["peakServerRssBytes"],
                          yesShare=s["yesShare"], groundedShare=s["groundedShare"], allYesShare=s["allYesShare"],
                          semanticStdev=s["semanticStdev"], kendallTau=report["order"]["kendallTau"]), indent=1))


if __name__ == "__main__":
    main()
