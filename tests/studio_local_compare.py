"""EDT-014: measure a Studio local-selector job's highlights on NASA HWHAP 418 beside the saved Gemini answers.

    python tests/studio_local_compare.py --run storage/validation/sprint11/studio-local/run.json \
        --output storage/validation/sprint11/studio-local/compare.json

Reads the job's saved highlights and transcript from Studio's job folder (read-only) and scores the local picks and the
two saved Gemini arms with the same measures as tests/local_selector_benchmark.py. Gemini's picks are another model's
answer, not ground truth; the annotated moments are a developer's reading, not an independent rating.
"""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine import highlights  # noqa: E402
from local_selector_benchmark import DURATION, clip, gemini_arms, score, transcript  # noqa: E402


def coverage(result):
    """Share of the source inside at least one window that was read."""
    spans = sorted((w["startSeconds"], w["endSeconds"]) for w in result["windows"] if w.get("state") in ("read", "reused")
                   and w.get("startSeconds") is not None)
    covered, reach = 0.0, 0.0
    for start, end in spans:
        start = max(start, reach)
        if end > start:
            covered += end-start
            reach = end
    return round(covered/DURATION, 3)


def grounding(row_list, studio_rows, recommendations):
    """Each pick's times against the transcript rows it names: exact edges, and agreement with the fixture's row times."""
    by_id = {row["id"]: row for row in studio_rows}
    out = []
    for rec in recommendations:
        first, last = by_id.get(rec["startRow"]), by_id.get(rec["endRow"])
        fixture = row_list[int(rec["startRow"][1:])], row_list[int(rec["endRow"][1:])]
        out.append(dict(rank=rec["rank"], rowsExist=bool(first and last),
                        startOffsetFromRow=round(rec["startSeconds"]-first["start"], 3) if first else None,
                        endOffsetFromRow=round(rec["endSeconds"]-last["end"], 3) if last else None,
                        fixtureRowStartGap=round(abs(first["start"]-fixture[0]["start"]), 3) if first else None,
                        fixtureTextMatches=bool(first and first["text"].strip() == fixture[0]["text"].strip())))
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--job", help="The job whose highlights to read (default: the run's first job)")
    parser.add_argument("--studio", type=Path, default=ROOT/"storage"/"studio")
    options = parser.parse_args()
    run = json.loads(options.run.read_text(encoding="utf-8"))
    folder = options.studio/"jobs"/(options.job or run["job"])
    result = json.loads((folder/"highlights.json").read_text(encoding="utf-8"))
    studio_rows = highlights.rows(json.loads((folder/"transcript.json").read_text(encoding="utf-8")))
    data, source = transcript()
    row_list = highlights.rows(source)
    moments = data["moments"]
    arm_a, arm_b = gemini_arms(data, row_list)
    gemini = arm_a+arm_b
    read = [w for w in result["windows"] if w["state"] in ("read", "reused")]
    usage = [w.get("usage") or {} for w in read]
    accepted = sum(len(w.get("accepted", ())) for w in result["windows"])
    refused = sum(len(w.get("refused", ())) for w in result["windows"])
    picks = [dict(clip(row_list, int(r["startRow"][1:]), int(r["endRow"][1:]), result["origin"]["kind"]), title=r["title"])
             for r in result["recommendations"]]
    late = [r for r in result["recommendations"] if r["startSeconds"] >= DURATION*2/3]
    report = dict(
        note="Gemini picks are another model's saved answer (December 6), not ground truth. annotatedPayoffHeld uses the developer's "
             "own role annotations of 5 moments, not an independent rating.",
        sameTranscript=dict(studioRows=len(studio_rows), fixtureRows=len(row_list),
                            identicalText=[r["text"] for r in studio_rows] == [r["text"] for r in row_list]),
        origin=result["origin"], complete=result["complete"], requests=result["requests"],
        requestedClips=result["limits"]["count"], returnedClips=len(result["recommendations"]), shortfall=result.get("shortfall"),
        windows=len(result["windows"]), windowsRead=len(read), windowStates=Counter(w["state"] for w in result["windows"]),
        coverage=coverage(result),
        validCandidateRate=round(accepted/(accepted+refused), 3) if accepted+refused else None,
        nominationsAccepted=accepted, nominationsRefused=refused,
        refusedReasons=Counter(i["reason"] for w in result["windows"] for i in w.get("refused", ())),
        duplicatesMerged=len(result.get("duplicates", [])),
        tokens=dict(prompt=sum(u.get("promptTokens") or 0 for u in usage), output=sum(u.get("outputTokens") or 0 for u in usage),
                    perWindowPrompt=[u.get("promptTokens") for u in usage], perWindowOutput=[u.get("outputTokens") for u in usage]),
        perWindowSeconds=[u.get("seconds") for u in usage],
        scoresGiven=sorted({r.get("score") for r in result["recommendations"]}),
        lateSource=dict(threshold=round(DURATION*2/3, 1), picks=len(late)),
        grounding=grounding(row_list, studio_rows, result["recommendations"]),
        local=score(row_list, picks, gemini, moments),
        geminiArmA=score(row_list, arm_a, None, moments), geminiArmB=score(row_list, arm_b, None, moments),
        picks=[{k: r.get(k) for k in ("rank", "startRow", "endRow", "startSeconds", "endSeconds", "title", "reason", "score",
                                      "narrativeFlags", "source")} for r in result["recommendations"]],
    )
    options.output.parent.mkdir(parents=True, exist_ok=True)
    options.output.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("sameTranscript", "complete", "requests", "requestedClips", "returnedClips", "coverage",
                                             "validCandidateRate", "tokens", "lateSource")}, indent=1, default=str)[:3000])


if __name__ == "__main__":
    main()
