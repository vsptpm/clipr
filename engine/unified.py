"""Unified local highlights (EVD-027 phase 6; experimental, opt-in, not connected to Studio): one plan from every kind of evidence.

    Source → speech (transcript rows), visual (frames, observations) and audio (event hints) evidence
           → moment discovery → narrative construction → editorial verification → ranking → a Studio candidate plan

The speech side is `engine.moments` (its result document); the visual side is `engine.visual_events` (confirmed
speech-independent candidates); the audio side is `engine.audio_events`. Audio never makes a candidate on its own: an
audio hint only travels with a speech or visual candidate it overlaps, as supporting evidence. Every clip in the plan
says which route chose it. The plan has the shape `studio.store.record_candidates` accepts, so editing, validation and
export are the existing ones; nothing here changes a production default.

    python -m engine.unified --speech moments.json [--visual visual.json] [--audio events.json] --video-id ID --duration S --output plan.json
"""
import argparse
import json
from pathlib import Path

VERSION = "unified-v0"


def overlap(a, b):
    shared = min(a["endSeconds"], b["endSeconds"])-max(a["startSeconds"], b["startSeconds"])
    return max(0.0, shared)/max(1e-6, min(a["endSeconds"]-a["startSeconds"], b["endSeconds"]-b["startSeconds"]))


def speech_clips(document):
    clips, stories = [], []
    for item in document.get("recommendations", []):
        common = dict(title=item["title"] or "Highlight", generationOrigin="local-editorial", selectionSource=document["origin"]["kind"],
                      rationale="; ".join(f"{k}: {v}" for k, v in item["properties"].items() if k in ("hook", "payoff", "missingReference", "unnecessaryContent")),
                      editorialProperties=item["properties"], transcriptRows=[item["startRow"], item["endRow"]], rank=item["rank"])
        if item["kind"] == "story":
            stories.append(dict(common, segments=[dict(id=f"s{n+1}", sourceVideoId=document.get("videoId", "local"), startSeconds=c["startSeconds"], endSeconds=c["endSeconds"])
                                                  for n, c in enumerate(item["cuts"])]))
        else:
            clips.append(dict(common, startSeconds=item["startSeconds"], endSeconds=item["endSeconds"]))
    return clips, stories


def attach_audio(clips, events):
    for clip in clips:
        spans = clip.get("segments") or [clip]
        heard = [e for e in events if any(overlap(e, s) > 0 for s in spans)]
        if heard:
            clip["audioHints"] = [{k: e[k] for k in ("id", "label", "score", "startSeconds", "endSeconds")} for e in heard]
    return clips


def plan(video_id, duration, speech=None, visual=None, audio=None, distinct=0.5):
    clips, stories = speech_clips(dict(speech, videoId=video_id)) if speech else ([], [])
    for candidate in (visual or {}).get("candidates", []):
        clip = dict(candidate["clip"])
        if any(overlap(clip, other) >= distinct for other in clips):
            continue                                   # the speech route already covers this stretch
        clips.append(clip)
    events = (audio or {}).get("events", [])
    attach_audio(clips, events)
    attach_audio(stories, events)
    for clip in clips:
        if not 0 <= clip["startSeconds"] < clip["endSeconds"] <= duration+0.001:
            raise ValueError(f"Clip outside the source: {clip['startSeconds']}–{clip['endSeconds']}")
    return dict(version=VERSION, videoId=video_id, clips=clips, stories=stories,
                routes=dict(speech=sum(c.get("generationOrigin") == "local-editorial" for c in clips+stories),
                            visual=sum(c.get("generationOrigin") == "local-evidence" for c in clips),
                            audioHintsAttached=sum(len(c.get("audioHints", [])) for c in clips+stories)))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--speech", type=Path)
    parser.add_argument("--visual", type=Path)
    parser.add_argument("--audio", type=Path)
    parser.add_argument("--video-id", required=True)
    parser.add_argument("--duration", type=float, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    load = lambda path: json.loads(path.read_text(encoding="utf-8")) if path else None
    result = plan(args.video_id, args.duration, load(args.speech), load(args.visual), load(args.audio))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(result["routes"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
