"""Capture timed claims before validation removes or changes source ranges."""
import json

from .editorial import clean_fields
from .timeline import seconds


def provider_candidates(text):
    try:
        response = json.loads(text)
    except (TypeError, ValueError):
        return None
    if not isinstance(response,dict):
        return None

    def observation(item, evidence, fields):
        details = clean_fields(item,fields)
        for key in ("startSeconds","endSeconds"):
            try:
                details[key] = seconds(item.get(key))
            except ValueError:
                details[key] = None
        details["observations"] = clean_fields(evidence,("visual","audioEvent","speech"))
        return details

    clips = response.get("clips")
    stories = response.get("stories")
    return {
        "clips":[observation(item,item.get("evidence"),("title","rationale"))
                 for item in clips if isinstance(item,dict)] if isinstance(clips,list) else [],
        "stories":[dict(clean_fields(story,("title","narrativeStructure")),segments=[
            observation(segment,segment,("purpose","rationale"))
            for segment in story["segments"] if isinstance(segment,dict)
        ]) for story in stories if isinstance(story,dict) and isinstance(story.get("segments"),list)]
        if isinstance(stories,list) else [],
    }
