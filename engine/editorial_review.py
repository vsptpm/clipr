"""Prepare blind reviewer sheets and measure cut errors from independent references."""
import argparse
import json
from pathlib import Path
from statistics import mean

from .routing import digest
from .timeline import seconds

RUBRIC = (
    "openingHook", "standaloneContext", "storyCompleteness", "informationValue",
    "emotionalEngagement", "visualRelevance", "sentenceBoundaries", "overallSuitability",
)
STORY_RUBRIC = ("openingHook","narrativeCoherence","visualAppeal","editorialRelevance","pacing",
                "contextPreservation","audioContinuity","captionAccuracy","layoutSuitability","subjectPreservation",
                "overallSuitability")


def review_sheet(analysis):
    rows = []
    for clip in analysis["clips"]:
        start,end = clip["startSeconds"],clip["endSeconds"]
        rows.append(dict(clipId=digest([analysis["videoId"],start,end])[:16],
                         suggestedStart=start,suggestedEnd=end,
                         scores={name:None for name in RUBRIC},
                         referenceStart=None,referenceEnd=None,notes=""))
    stories = []
    for story in analysis.get("stories",[]):
        cuts = [[segment["startSeconds"],segment["endSeconds"]] for segment in story["segments"]]
        silent = all(segment.get("evidenceProvenance",{}).get("sourceHasAudio") is False for segment in story["segments"])
        stories.append(dict(storyId=digest([analysis["videoId"],cuts])[:16],orderedSourceRanges=cuts,
                            category=story.get("category","unknown"),
                            notApplicable=["audioContinuity","captionAccuracy"] if silent else [],
                            scores={name:None for name in STORY_RUBRIC},notes=""))
    return dict(videoId=analysis["videoId"],reviewer="",clips=rows,stories=stories)


def evaluate_review(analysis, review):
    if review.get("videoId")!=analysis["videoId"] or not review.get("reviewer","").strip():
        raise ValueError("Use the matching video ID and identify the independent reviewer")
    expected = {row["clipId"]:row for row in review_sheet(analysis)["clips"]}
    seen = set()
    results = []
    for row in review["clips"]:
        identifier = row["clipId"]
        if identifier not in expected or identifier in seen:
            raise ValueError("Unknown or repeated clip ID")
        seen.add(identifier)
        reference_start,reference_end = seconds(row["referenceStart"]),seconds(row["referenceEnd"])
        if not 0<=reference_start<reference_end<=analysis["sourceDurationSeconds"]:
            raise ValueError("Reference cut lies outside source")
        scores = row["scores"]
        if set(scores)!=set(RUBRIC) or any(type(v) is not int or not 1<=v<=5 for v in scores.values()):
            raise ValueError("Score every rubric entry from 1 to 5")
        proposed = expected[identifier]
        results.append(dict(clipId=identifier,humanScores=scores,
                            startErrorSeconds=abs(proposed["suggestedStart"]-reference_start),
                            endErrorSeconds=abs(proposed["suggestedEnd"]-reference_end),notes=row.get("notes","")))
    expected_stories = {row["storyId"]:row for row in review_sheet(analysis)["stories"]}
    stories = []
    for row in review.get("stories",[]):
        identifier = row["storyId"]
        if identifier not in expected_stories:
            raise ValueError("Unknown or repeated story ID")
        optional = expected_stories.pop(identifier)["notApplicable"]
        scores = row["scores"]
        if set(scores)!=set(STORY_RUBRIC) or any(
                not (name in optional and value is None or type(value) is int and 1<=value<=5)
                for name,value in scores.items()):
            raise ValueError("Score each applicable story rubric entry from 1 to 5")
        stories.append(dict(storyId=identifier,humanScores=scores,notes=row.get("notes","")))
    return dict(videoId=analysis["videoId"],reviewer=review["reviewer"],reviewedClips=len(results),
                startMaeSeconds=mean(x["startErrorSeconds"] for x in results) if results else None,
                endMaeSeconds=mean(x["endErrorSeconds"] for x in results) if results else None,clips=results,stories=stories)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("analysis",type=Path)
    parser.add_argument("--review",type=Path,help="Score a completed independent review")
    parser.add_argument("--output",type=Path,required=True)
    args = parser.parse_args()
    analysis = json.loads(args.analysis.read_text(encoding="utf-8-sig"))
    result = (evaluate_review(analysis,json.loads(args.review.read_text(encoding="utf-8-sig")))
              if args.review else review_sheet(analysis))
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")


if __name__=="__main__":
    main()
