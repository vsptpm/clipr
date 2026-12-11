"""Labelled sample answers for Discover when CLIPR_YOUTUBE_MOCK=1 (development and tests; no network access).

Shapes follow the YouTube Data API v3 responses Discover reads. Every title says "Sample" so a screenshot can never be
mistaken for real YouTube data. Some items deliberately lack metadata (hidden likes, disabled comments, no declared
language, a live broadcast without a duration, a short video outside the default duration range).
"""
import hashlib

PAGES = 3
PER_PAGE = 8


def _id(seed):
    return ("s" + hashlib.sha256(seed.encode()).hexdigest())[:11]


def _channel(seed):
    return "UC" + ("SAMPLE" + hashlib.sha256(seed.encode()).hexdigest().upper())[:22]


def answer(method, params):
    if method == "search":
        return _search(params)
    if method == "videos":
        return dict(kind="youtube#videoListResponse", items=[_video(video, n)
                    for n, video in enumerate(params.get("id", "").split(",")) if video and not video.endswith("gone")])
    if method == "channels":
        handle = params.get("forHandle") or params.get("id") or "sample"
        return dict(items=[dict(id=params.get("id") or _channel(handle), snippet=dict(
            title=f"Sample channel {handle.lstrip('@')}", customUrl=handle if handle.startswith("@") else None,
            thumbnails={}), statistics=dict(subscriberCount="12000", videoCount="140", hiddenSubscriberCount=False))])
    if method == "i18nLanguages":
        return dict(items=[dict(id=code, snippet=dict(hl=code, name=name))
                           for code, name in (("en", "English"), ("ml", "Malayalam"), ("hi", "Hindi"))])
    return dict(items=[])


def _search(params):
    page = int((params.get("pageToken") or "P1")[1:] or 1)
    q = params.get("q") or "channel uploads"
    size = 0 if "no results" in q else min(int(params.get("maxResults") or PER_PAGE), PER_PAGE)
    items = [dict(kind="youtube#searchResult", id=dict(kind="youtube#video", videoId=_id(f"{q}|{page}|{n}|"
             f"{params.get('channelId', '')}|{params.get('videoLicense', '')}")), snippet=dict(
             title=f"Sample {page}.{n + 1} &amp; {q}", channelId=params.get("channelId") or _channel(str(n % 3)),
             channelTitle=f"Sample channel {n % 3 + 1}", publishedAt=f"2026-12-{10 - n % 9:02d}T08:00:00Z",
             liveBroadcastContent="live" if n == 4 else "none")) for n in range(size)]
    return dict(kind="youtube#searchListResponse", items=items, pageInfo=dict(totalResults=PAGES * PER_PAGE,
                resultsPerPage=size), nextPageToken=f"P{page + 1}" if page < PAGES else None,
                prevPageToken=f"P{page - 1}" if page > 1 else None, sampleLicense=params.get("videoLicense"))


def _video(video, n):
    durations = ["PT12M30S", "PT48M2S", "PT1H5M", "PT22M", "P0D", "PT2M10S", "PT35M", "PT7M45S"]
    statistics = dict(viewCount=str(1000 * (n + 3)), likeCount=str(40 * (n + 1)), commentCount=str(5 * n))
    if n == 1:
        statistics.pop("likeCount")          # likes hidden by the uploader
    if n == 6:
        statistics.pop("commentCount")       # comments disabled
    snippet = dict(title=f"Sample video {video} & friends", channelId=_channel(str(n % 3)),
                   channelTitle=f"Sample channel {n % 3 + 1}", publishedAt=f"2026-12-{10 - n % 9:02d}T08:00:00Z",
                   thumbnails={}, liveBroadcastContent="live" if n == 4 else "none")
    if n != 3:
        snippet["defaultAudioLanguage"] = "ml" if n % 2 == 0 else "en"
    return dict(id=video, snippet=snippet, contentDetails=dict(duration=durations[n % len(durations)]),
                statistics=statistics, status=dict(license="creativeCommon" if n % 4 != 3 else "youtube"))
