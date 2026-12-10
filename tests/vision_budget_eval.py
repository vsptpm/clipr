"""Can cheap evidence choose where the vision model looks? (EVD-027, EVD-030; offline replay, no model call.)

    python tests/vision_budget_eval.py --survey storage/validation/sprint12/visual/paalukachal-qwen35.json \
        --source SOURCE.mp4 --audio storage/validation/sprint12/audio/paalukachal-gap0.json \
        --output storage/validation/sprint12/visual/paalukachal-budget.json [--reference 862:880]

The saved full survey asked the vision model about every window. Each window is one independent request at temperature
0, so a plan that asks about only some windows gets the same answers for those windows. This replays the saved answers.

**Baseline, not ground truth.** An "event" is what the full survey itself flagged: a window with an event and a notable
change or high interest, with consecutive flagged windows joined into one event. The full run's verification step says
which of the nominated ones it confirmed. Neither is a human judgement. `--reference` (a reviewed event, the
Paalukachal boil-over) is read only after the replay and reported as one more line, not used to choose anything.

Budgets: 100%, 50%, 25% and 10% of the windows. Strategies at each budget (none reads the reference or the answers):
- `uniform`: evenly spaced windows.
- `cues`: windows ranked by cheap local evidence (a shot boundary from the FFmpeg shot index; a YAMNet event other than
  speech or music overlapping it; a YAMNet event starting in it), ties and leftovers filled evenly.
- `hybrid`: half the budget uniform, half by cues.

Per plan: event recall, quiet-event recall (events with no non-speech audio cue nearby), late-event recall (events in
the last third), which events it misses, nominations the full run's verification did not confirm, and the estimated
processing time from the measured mean seconds per survey call and per verification call.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import shot_index, visual_events  # noqa: E402

IGNORED_AUDIO = {"Speech", "Music", "Silence", "Inside, small room", "Narration, monologue", "Conversation"}
BUDGETS = (1.0, 0.5, 0.25, 0.1)


def overlaps(a0, a1, b0, b1):
    return a0 < b1 and b0 < a1


def evenly(pool, k):
    """k indexes spread evenly over the sorted pool."""
    pool = sorted(pool)
    if k >= len(pool):
        return set(pool)
    if k <= 0:
        return set()
    return {pool[round(i*(len(pool)-1)/(k-1))] if k > 1 else pool[len(pool)//2] for i in range(k)}


def flagged(record):
    a = record["answer"]
    return bool(a.get("event")) and (a.get("change") == "notable" or a.get("interest") == "high")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--survey", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--audio", type=Path)
    parser.add_argument("--reference")
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    saved = json.loads(options.survey.read_text(encoding="utf-8"))
    records = saved["survey"]
    asked = [n for n, r in enumerate(records) if r.get("answer")]
    total = len(records)
    duration = saved.get("durationSeconds") or max(r["end"] for r in records)
    index = shot_index.load(str(options.source))
    cuts = [item["seconds"] for item in index["boundaries"]]
    audio = []
    if options.audio:
        audio = [e for e in json.loads(options.audio.read_text(encoding="utf-8"))["events"] if e["label"] not in IGNORED_AUDIO]

    def cue(n):
        r = records[n]
        return (2*any(r["start"] <= c < r["end"] for c in cuts) + 2*any(overlaps(r["start"], r["end"], e["startSeconds"], e["endSeconds"]) for e in audio)
                + any(r["start"] <= e["startSeconds"] < r["end"] for e in audio))

    # Baseline events: flagged windows of the full survey, consecutive ones joined.
    events, current = [], None
    for n in range(total):
        if records[n].get("answer") and flagged(records[n]):
            if current and n == current["windows"][-1]+1:
                current["windows"].append(n)
            else:
                current = dict(windows=[n])
                events.append(current)
        else:
            current = None
    checks = {c["start"]: c for c in saved.get("checks", [])}
    for number, event in enumerate(events):
        first, last = records[event["windows"][0]], records[event["windows"][-1]]
        event.update(id=f"e{number+1:02d}", start=first["start"], end=last["end"], what=first["answer"].get("event"),
                     quiet=not any(overlaps(first["start"]-2, last["end"]+2, e["startSeconds"], e["endSeconds"]) for e in audio),
                     late=first["start"] >= 2*duration/3,
                     confirmed=any(checks.get(records[n]["start"], {}).get("confirmed") for n in event["windows"]),
                     checked=any(records[n]["start"] in checks for n in event["windows"]))
    reference = tuple(float(x) for x in options.reference.split(":")) if options.reference else None
    survey_calls = [s for s in saved.get("perSurveySeconds", []) if s]
    per_survey = sum(survey_calls)/len(survey_calls) if survey_calls else None
    verify_calls = max(0, saved.get("calls", 0)-len(survey_calls))
    per_verify = saved["seconds"]["verify"]/verify_calls if verify_calls and saved.get("seconds") else None
    per_check = per_verify*10 if per_verify else None           # 5 frames, two questions each

    def by_cue(start, k):
        """Fill to k windows from the strongest cue score down; windows with equal scores are taken evenly spread, never
        earliest first (a first version broke ties by time and so re-created the earliest-window bias)."""
        chosen = set(start)
        for score in sorted({cue(n) for n in asked}, reverse=True):
            group = [n for n in asked if cue(n) == score and n not in chosen]
            room = k-len(chosen)
            if room <= 0:
                break
            chosen |= set(group) if len(group) <= room else evenly(group, room)
        return chosen
    report = dict(note=__doc__.strip().splitlines()[0], baseline="the full survey's own flags and verification; not ground truth",
                  survey=str(options.survey), windows=total, answered=len(asked), durationSeconds=duration,
                  shotBoundaries=len(cuts), audioEvents=len(audio), audioLabels=sorted({e["label"] for e in audio}),
                  cuedWindows=sum(cue(n) > 0 for n in asked), measuredSecondsPerSurveyCall=round(per_survey, 2) if per_survey else None,
                  measuredSecondsPerVerifyCall=round(per_verify, 2) if per_verify else None,
                  events=[{k: e[k] for k in ("id", "start", "end", "what", "quiet", "late", "checked", "confirmed")} | dict(windows=len(e["windows"]))
                          for e in events],
                  reference=list(reference) if reference else None, plans=[])
    for budget in BUDGETS:
        k = round(budget*len(asked))
        plans = dict(uniform=evenly(asked, k))
        if budget < 1:
            plans["cues"] = by_cue(set(), k)
            half = evenly(asked, k//2)
            plans["hybrid"] = by_cue(half, k)
        for name, chosen in plans.items():
            subset = [records[n] for n in sorted(chosen)]
            nominated = visual_events.nominate(subset)
            nominated_at = {r["start"] for r in nominated}
            found = [e for e in events if any(n in chosen for n in e["windows"])]
            found_ids = {e["id"] for e in found}
            rate = lambda group: (f"{sum(e['id'] in found_ids for e in group)}/{len(group)}" if group else "0/0")
            unconfirmed = [r["start"] for r in nominated if r["start"] in checks and not checks[r["start"]]["confirmed"]]
            unchecked = [r["start"] for r in nominated if r["start"] not in checks]
            plan = dict(budget=budget, strategy=name, calls=len(chosen),
                        eventRecall=rate(events), quietRecall=rate([e for e in events if e["quiet"]]),
                        lateRecall=rate([e for e in events if e["late"]]), confirmedRecall=rate([e for e in events if e["confirmed"]]),
                        missed=[dict(id=e["id"], start=e["start"], what=e["what"], quiet=e["quiet"], late=e["late"], confirmed=e["confirmed"])
                                for e in events if e["id"] not in found_ids],
                        nominated=len(nominated), nominatedUnconfirmedByFullRun=len(unconfirmed), nominatedNeverChecked=len(unchecked),
                        estimatedSeconds=dict(survey=round(len(chosen)*per_survey, 1) if per_survey else None,
                                              verify=round(len(nominated)*per_check, 1) if per_check else None))
            if reference:
                inside = [n for n in range(total) if overlaps(records[n]["start"], records[n]["end"], *reference)]
                plan["reference"] = dict(windowsAsked=sum(n in chosen for n in inside), windows=len(inside),
                                         nominatedInside=sum(overlaps(r["start"], r["end"], *reference) for r in nominated))
            report["plans"].append(plan)
    options.output.parent.mkdir(parents=True, exist_ok=True)
    options.output.write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k not in ("plans", "events")}))
    print("events", len(events), "quiet", sum(e["quiet"] for e in events), "late", sum(e["late"] for e in events),
          "confirmed", sum(e["confirmed"] for e in events))
    for plan in report["plans"]:
        print(f"{plan['budget']:>4} {plan['strategy']:<8} calls={plan['calls']:<4} recall={plan['eventRecall']:<6} quiet={plan['quietRecall']:<6} "
              f"late={plan['lateRecall']:<6} confirmed={plan['confirmedRecall']:<5} missed={len(plan['missed'])} est={plan['estimatedSeconds']} "
              f"ref={plan.get('reference')}")


if __name__ == "__main__":
    main()
