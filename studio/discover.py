"""YouTube Discover (DSC-001 to DSC-006): find candidate source videos with the official YouTube Data API v3.

Discovery is kept apart from downloading and editing. Nothing here fetches audiovisual media, creates a project or
starts analysis: the YouTube API Services Developer Policies (III.E.1) forbid an API client to "encourage, enable, or
require others to download ... YouTube audiovisual content without YouTube's prior written approval". The watchlist
therefore leads only to the local-file workflow, after the owner confirms both reuse permission and permission to hold
the media.

Rules applied from the Developer Policies (read December 11, 2026):
- API data fetched with an API key is Non-Authorized Data: kept at most 30 days, then refreshed or deleted (III.E.4.b,
  III.E.4.d). Caches expire well before that; saved items lose their YouTube fields after 30 days and keep only the
  video or channel ID and the owner's own note and status.
- No derived metrics (III.E.4.h): counts are shown exactly as YouTube returns them; no ratio or score is computed.
- YouTube is named as the source wherever results appear, and titles and thumbnails are not modified (III.F.2.a,
  III.C.5).
- Quota: search.list has its own daily allowance (100 calls by default) and other methods use the 10,000-unit pool;
  both reset at midnight Pacific Time. The owner sets a lower daily budget here, and a request is refused before it is
  sent when the budget is spent.

The key comes from CLIPR_YOUTUBE_API_KEY (environment or .env), is sent only in the X-Goog-Api-Key header (never in a
URL), and is never returned, logged or stored. CLIPR_YOUTUBE_MOCK=1 serves labelled sample data with no network access
(development and tests).
"""
from __future__ import annotations

import datetime
import hashlib
import html
import json
import os
import re
import sqlite3
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from contextlib import closing
from zoneinfo import ZoneInfo

from .store import root

API_BASE = "https://www.googleapis.com/youtube/v3/"
KEY_ENV = "CLIPR_YOUTUBE_API_KEY"
MOCK_ENV = "CLIPR_YOUTUBE_MOCK"
LIVE_ENV = "CLIPR_DISCOVER_LIVE"          # live requests stay off unless this is "1" (DSC-010, owner 2026-12-11)
STORE = "discover.sqlite3"
API_DATA_DAYS = 30                       # Developer Policies III.E.4.b and III.E.4.d
SEARCH_TTL = 6*3600                      # cached search pages
DETAILS_TTL = 24*3600                    # cached video and channel details
TIMEOUT = 15
SEARCH_LIMIT, UNIT_LIMIT = 100, 10_000   # YouTube's default daily allocation
DEFAULT_SEARCH_BUDGET, DEFAULT_UNIT_BUDGET = 50, 1000
PACIFIC = ZoneInfo("America/Los_Angeles")
TERMS_URL = "https://www.youtube.com/t/terms"
PRIVACY_URL = "https://policies.google.com/privacy"
TERMS_VERSION = "2026-12-11"             # Clipr terms and privacy policy shown at /terms and /privacy

# Official YouTube video categories most relevant here (IDs are YouTube's; assignable categories vary by region).
CATEGORIES = {"1": "Film & Animation", "2": "Autos & Vehicles", "10": "Music", "15": "Pets & Animals", "17": "Sports",
              "19": "Travel & Events", "20": "Gaming", "22": "People & Blogs", "23": "Comedy", "24": "Entertainment",
              "25": "News & Politics", "26": "Howto & Style", "27": "Education", "28": "Science & Technology"}
LANGUAGES = {"ml": "Malayalam", "en": "English", "hi": "Hindi", "ta": "Tamil", "te": "Telugu", "kn": "Kannada",
             "ar": "Arabic"}
ORDERS = ("relevance", "date", "viewCount")
QUOTA_REASONS = {"quotaExceeded", "dailyLimitExceeded", "rateLimitExceeded", "userRateLimitExceeded"}
KEY_REASONS = {"keyInvalid", "keyExpired", "API_KEY_INVALID", "authError"}   # authError: documented 401 reason

# Built-in presets, version 2 (owner request 2026-12-11): a 365-day publication window and more targeted keywords.
# None of these keywords has been tried against the live API; treat them as starting points to refine. Podcasts and
# interviews allow 10 to 120 minutes; vlogs keep 5 to 60. Raising PRESETS_VERSION replaces the built-in rows once and
# leaves the owner's own presets alone.
PRESETS_VERSION = "2"
_ML = dict(language="ml", region="IN")
_EN = dict(language="en")
_LONG = dict(minMinutes=10, maxMinutes=120)
BUILTIN_PRESETS = [
    ("Malayalam daily vlogs", dict(q="malayalam daily vlog", **_ML)),
    ("Malayalam family vlogs", dict(q="malayalam family vlog", **_ML)),
    ("Malayalam day in my life", dict(q="malayalam day in my life", **_ML)),
    ("Kerala travel vlogs", dict(q="kerala travel vlog malayalam", **_ML)),
    ("Malayalam cooking vlogs", dict(q="malayalam cooking vlog", **_ML)),
    ("Malayalam fitness", dict(q="malayalam fitness workout", **_ML)),
    ("Malayalam gym vlogs", dict(q="malayalam gym vlog", **_ML)),
    ("Malayalam vlogs (Malayalam script)", dict(q="മലയാളം വ്ലോഗ്", **_ML)),
    ("Malayalam podcasts", dict(q="malayalam podcast", **_ML, **_LONG)),
    ("Malayalam interviews", dict(q="malayalam interview podcast", **_ML, **_LONG)),
    ("Malayalam podcasts (Malayalam script)", dict(q="മലയാളം പോഡ്കാസ്റ്റ്", **_ML, **_LONG)),
    ("English podcasts, full episodes", dict(q="podcast full episode", **_EN, **_LONG)),
    ("English interview podcasts", dict(q="interview podcast", **_EN, **_LONG)),
    ("English day in my life", dict(q="day in my life vlog", **_EN)),
    ("English travel vlogs", dict(q="travel vlog", **_EN)),
    ("English fitness vlogs", dict(q="fitness vlog", **_EN)),
    ("English gym workout vlogs", dict(q="gym workout vlog", **_EN)),
    ("English healthy lifestyle vlogs", dict(q="healthy lifestyle vlog", **_EN)),
]
PRESET_DEFAULTS = dict(creativeCommons=True, recentDays=365, minMinutes=5, maxMinutes=60, order="relevance")


class DiscoverError(Exception):
    """A refusal or failure the owner can act on. `kind` drives the HTTP status; the message never holds the key."""
    STATUS = {"terms": 403, "not_configured": 409, "confirm": 400, "invalid": 400, "budget": 429, "quota": 429, "invalid_key": 401,
              "disabled": 403, "network": 502, "youtube": 502, "not_found": 404}

    def __init__(self, kind, message):
        super().__init__(_scrub(message))
        self.kind = kind
        self.status = self.STATUS.get(kind, 400)


def _key():
    return (os.environ.get(KEY_ENV) or "").strip()


def mock():
    return os.environ.get(MOCK_ENV) == "1"


def configured():
    return bool(_key()) or mock()


def live_enabled():
    """Live YouTube requests are refused unless the owner sets CLIPR_DISCOVER_LIVE=1, even with a key in .env.
    The owner kept Discover disabled for live use until DSC-010 (download coexistence) is resolved. Sample mode is
    unaffected. Local-files-only mode (DSC-012) also keeps them off."""
    from . import local_files
    return os.environ.get(LIVE_ENV) == "1" and not local_files.enabled()


def _scrub(text):
    key = _key()
    text = str(text)
    return text.replace(key, "[hidden]") if key else text


# Storage ---------------------------------------------------------------------------------------------------------

_schema_lock = threading.Lock()


def _db():
    path = root()/STORE
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    with _schema_lock:
        db.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS cache (key TEXT PRIMARY KEY, body TEXT, fetched REAL, expires REAL);
            CREATE TABLE IF NOT EXISTS quota (day TEXT, kind TEXT, used INTEGER, PRIMARY KEY (day, kind));
            CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT);
            CREATE TABLE IF NOT EXISTS watch (video TEXT PRIMARY KEY, saved REAL, note TEXT DEFAULT '',
              reviewed INTEGER DEFAULT 0, data TEXT, fetched REAL);
            CREATE TABLE IF NOT EXISTS channels (channel TEXT PRIMARY KEY, saved REAL, note TEXT DEFAULT '',
              data TEXT, fetched REAL);
            CREATE TABLE IF NOT EXISTS presets (id TEXT PRIMARY KEY, name TEXT, params TEXT, builtin INTEGER,
              created REAL);
            CREATE TABLE IF NOT EXISTS notes (id TEXT PRIMARY KEY, text TEXT, written REAL, archived REAL,
              reason TEXT);
        """)
    return db


def purge(db=None, now=None):
    """Apply the 30-day limit (Developer Policies III.E.4.b and III.E.4.d) conservatively (DSC-009).

    The policies do not say whether video and channel IDs may be kept longer, so they are treated as API data: a saved
    video or channel not refreshed for 30 days is deleted entirely, ID included. The owner's own note is kept apart,
    in `notes`, without the ID or any other YouTube data. Cached answers expire sooner (6 h or 24 h)."""
    now = now or time.time()
    limit = now-API_DATA_DAYS*86400
    def run(db):
        db.execute("DELETE FROM cache WHERE expires<? OR fetched<?", (now, limit))
        for table, column, label in (("watch", "video", "Saved video"), ("channels", "channel", "Saved channel")):
            expired = db.execute(f"SELECT {column} AS id, note, saved FROM {table} WHERE COALESCE(fetched, saved)<?",
                                 (limit,)).fetchall()
            for row in expired:
                if (row["note"] or "").strip():
                    db.execute("INSERT INTO notes VALUES (?, ?, ?, ?, ?)", (uuid.uuid4().hex[:12], row["note"],
                               row["saved"], now, f"{label} removed after 30 days without a refresh"))
            db.execute(f"DELETE FROM {table} WHERE COALESCE(fetched, saved)<?", (limit,))
        db.commit()
    if db is not None:
        return run(db)
    with closing(_db()) as db:
        run(db)


def notes():
    with closing(_db()) as db:
        purge(db)
        return [dict(id=row["id"], text=row["text"], written=row["written"], archived=row["archived"],
                     reason=row["reason"]) for row in db.execute("SELECT * FROM notes ORDER BY archived DESC")]


def remove_note(note):
    with closing(_db()) as db:
        db.execute("DELETE FROM notes WHERE id=?", (note,))
        db.commit()
    return dict(id=note, removed=True)


def accepted(db=None):
    def run(db):
        row = db.execute("SELECT value FROM settings WHERE key='termsAccepted'").fetchone()
        value = json.loads(row["value"]) if row else None
        return value if value and value.get("version") == TERMS_VERSION else None
    if db is not None:
        return run(db)
    with closing(_db()) as db:
        return run(db)


def accept(version):
    """Record locally that the owner accepted Clipr's terms and privacy policy (Developer Policies III.A)."""
    if version != TERMS_VERSION:
        raise DiscoverError("invalid", "These terms have changed. Reload Discover and read the current version.")
    value = dict(version=TERMS_VERSION, at=datetime.datetime.now().astimezone().isoformat(timespec="seconds"))
    with closing(_db()) as db:
        db.execute("INSERT OR REPLACE INTO settings VALUES ('termsAccepted', ?)", (json.dumps(value),))
        db.commit()
    return value


def delete_all(confirm=False):
    """Delete every Discover record kept on this computer except today's quota count and the budget settings."""
    if not confirm:
        raise DiscoverError("confirm", "Confirm deleting all Discover data.")
    with closing(_db()) as db:
        for table in ("cache", "watch", "channels", "notes"):
            db.execute(f"DELETE FROM {table}")
        db.execute("DELETE FROM presets WHERE builtin=0")
        db.commit()
    return dict(deleted=True)


def _setting(db, name, default):
    row = db.execute("SELECT value FROM settings WHERE key=?", (name,)).fetchone()
    try:
        return int(row["value"]) if row else default
    except (TypeError, ValueError):
        return default


def quota_day(now=None):
    return datetime.datetime.fromtimestamp(now or time.time(), PACIFIC).date().isoformat()


def quota_status(db=None):
    def run(db):
        day = quota_day()
        used = {row["kind"]: row["used"] for row in db.execute("SELECT kind, used FROM quota WHERE day=?", (day,))}
        midnight = datetime.datetime.combine(datetime.date.fromisoformat(day)+datetime.timedelta(days=1),
                                             datetime.time(), PACIFIC)
        return dict(day=day, resetsAt=midnight.isoformat(),
                    search=dict(used=used.get("search", 0), budget=_setting(db, "searchBudget", DEFAULT_SEARCH_BUDGET),
                                limit=SEARCH_LIMIT),
                    units=dict(used=used.get("units", 0), budget=_setting(db, "unitBudget", DEFAULT_UNIT_BUDGET),
                               limit=UNIT_LIMIT))
    if db is not None:
        return run(db)
    with closing(_db()) as db:
        return run(db)


def save_settings(search_budget=None, unit_budget=None):
    with closing(_db()) as db:
        if search_budget is not None:
            if not 1 <= int(search_budget) <= SEARCH_LIMIT:
                raise DiscoverError("invalid", f"The daily search budget must be between 1 and {SEARCH_LIMIT}.")
            db.execute("INSERT OR REPLACE INTO settings VALUES ('searchBudget', ?)", (str(int(search_budget)),))
        if unit_budget is not None:
            if not 1 <= int(unit_budget) <= UNIT_LIMIT:
                raise DiscoverError("invalid", f"The daily unit budget must be between 1 and {UNIT_LIMIT}.")
            db.execute("INSERT OR REPLACE INTO settings VALUES ('unitBudget', ?)", (str(int(unit_budget)),))
        db.commit()
        return quota_status(db)


def _reserve(kind):
    """Count one request against today's budget before it is sent (YouTube charges even invalid requests)."""
    if mock():
        return
    with closing(_db()) as db:
        db.execute("BEGIN IMMEDIATE")
        status = quota_status(db)
        bucket = status[kind]
        if bucket["used"] >= bucket["budget"]:
            db.rollback()
            what = "searches" if kind == "search" else "quota units"
            raise DiscoverError("budget", f"Today's Discover budget of {bucket['budget']} {what} is used up. It resets at "
                                          f"midnight Pacific Time; the budget can be changed in Settings.")
        db.execute("INSERT INTO quota VALUES (?, ?, 1) ON CONFLICT(day, kind) DO UPDATE SET used=used+1",
                   (status["day"], kind))
        db.commit()


# Requests --------------------------------------------------------------------------------------------------------

def _http(url, headers, timeout):
    """Send one GET. Returns (status, body bytes). Raises OSError subclasses on network failure."""
    request = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, response.read(4_000_000)
    except urllib.error.HTTPError as error:
        return error.code, error.read(200_000)


transport = _http        # replaced in tests
_inflight: dict = {}
_inflight_lock = threading.Lock()


class _Pending:
    def __init__(self):
        self.event = threading.Event()
        self.result = None
        self.error = None


def _error(status, body):
    try:
        error = json.loads(body).get("error", {})
    except (ValueError, AttributeError):
        error = {}
    reasons = {item.get("reason") for item in error.get("errors", []) if isinstance(item, dict)}
    reasons |= {detail.get("reason") for detail in error.get("details", []) if isinstance(detail, dict)}
    message = str(error.get("message") or "")
    if reasons & QUOTA_REASONS:
        return DiscoverError("quota", "YouTube's daily quota for this API key is exhausted. Searches resume after "
                                      "midnight Pacific Time.")
    if reasons & KEY_REASONS or "API key not valid" in message:
        return DiscoverError("invalid_key", f"YouTube rejected the API key. Check {KEY_ENV} in .env.")
    if reasons & {"accessNotConfigured", "SERVICE_DISABLED"}:
        return DiscoverError("disabled", "YouTube Data API v3 is not enabled for this key's Google Cloud project.")
    if status == 403:
        return DiscoverError("disabled", f"YouTube refused the request (HTTP 403). {message[:200]}".strip())
    return DiscoverError("youtube", f"YouTube answered HTTP {status}. {message[:200]}".strip())


def fetch(method, params, kind="units", ttl=DETAILS_TTL, fresh=False):
    """One API call, cached for `ttl` and shared by identical concurrent callers. Returns (data, cached).
    `fresh` skips the cache read (connection test, refresh) but still deduplicates and stores the answer."""
    if not accepted():
        raise DiscoverError("terms", "Accept Clipr's terms and privacy policy in Discover before searching YouTube.")
    if not configured():
        raise DiscoverError("not_configured", f"YouTube discovery is not configured. Add {KEY_ENV} to .env and "
                                              "restart Studio.")
    if not mock() and not live_enabled():
        raise DiscoverError("disabled", "Live YouTube requests are turned off until the download policy question "
                                        f"(DSC-010) is resolved. The owner can enable them with {LIVE_ENV}=1.")
    query = urllib.parse.urlencode(sorted((k, v) for k, v in params.items() if v not in (None, "")))
    key = hashlib.sha256(f"{'mock' if mock() else 'live'}:{method}?{query}".encode()).hexdigest()
    now = time.time()
    with closing(_db()) as db:
        purge(db, now)
        row = None if fresh else db.execute("SELECT body FROM cache WHERE key=? AND expires>?", (key, now)).fetchone()
    if row:
        return json.loads(row["body"]), True
    with _inflight_lock:
        pending = _inflight.get(key)
        owner = pending is None
        if owner:
            pending = _inflight[key] = _Pending()
    if not owner:
        pending.event.wait(TIMEOUT+5)
        if pending.error:
            raise pending.error
        if pending.result is None:
            raise DiscoverError("network", "The identical request already in progress did not finish.")
        return pending.result, True
    try:
        _reserve(kind)
        if mock():
            from .discover_samples import answer
            status, body = 200, json.dumps(answer(method, dict(params))).encode()
        else:
            try:
                status, body = transport(API_BASE+method+"?"+query, {"X-Goog-Api-Key": _key(), "Accept":
                                         "application/json"}, TIMEOUT)
            except (OSError, ValueError) as error:
                raise DiscoverError("network", f"YouTube could not be reached ({type(error).__name__}). Check the "
                                               "internet connection and try again.") from None
        if status != 200:
            raise _error(status, body)
        try:
            data = json.loads(body)
        except ValueError:
            raise DiscoverError("youtube", "YouTube returned a response that is not JSON.") from None
        with closing(_db()) as db:
            db.execute("INSERT OR REPLACE INTO cache VALUES (?, ?, ?, ?)", (key, json.dumps(data), now, now+ttl))
            db.commit()
        pending.result = data
        return data, False
    except DiscoverError as error:
        pending.error = error
        raise
    except Exception as error:   # keep waiters from hanging; never leak details that could hold the key
        pending.error = DiscoverError("youtube", f"Discover failed ({type(error).__name__}).")
        raise pending.error from None
    finally:
        pending.event.set()
        with _inflight_lock:
            _inflight.pop(key, None)


# Search ----------------------------------------------------------------------------------------------------------

_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
_CHANNEL = re.compile(r"^UC[A-Za-z0-9_-]{22}$")
_TOKEN = re.compile(r"^[A-Za-z0-9_-]{1,100}$")
_DURATION = re.compile(r"^P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?$")


def seconds(duration):
    match = _DURATION.match(duration or "")
    if not match or duration in ("P", "PT"):
        return None
    days, hours, minutes, secs = (int(part or 0) for part in match.groups())
    total = days*86400+hours*3600+minutes*60+secs
    return total or None        # P0D is a live or upcoming broadcast: no duration yet


def _count(statistics, name):
    value = (statistics or {}).get(name)
    try:
        return int(value)
    except (TypeError, ValueError):
        return None             # hidden by the uploader, disabled, or not returned


def normalise(params):
    """Validate search parameters; returns the cleaned dict. Raises DiscoverError("invalid") with a clear message."""
    p = dict(params or {})
    out = {}
    q = str(p.get("q") or "").strip()
    if len(q) > 200:
        raise DiscoverError("invalid", "The search text is limited to 200 characters.")
    out["q"] = q
    channel = str(p.get("channelId") or "").strip()
    if channel and not _CHANNEL.match(channel):
        raise DiscoverError("invalid", "The channel must be a YouTube channel ID (UC…).")
    out["channelId"] = channel
    if not q and not channel:
        raise DiscoverError("invalid", "Enter search words or choose a channel.")
    for name in ("publishedAfter", "publishedBefore"):
        value = str(p.get(name) or "").strip()
        if value:
            try:
                datetime.date.fromisoformat(value)
            except ValueError:
                raise DiscoverError("invalid", "Dates must be YYYY-MM-DD.") from None
        out[name] = value
    days = p.get("recentDays")
    if days not in (None, "", 0) and not out["publishedAfter"]:
        try:
            days = int(days)
        except (TypeError, ValueError):
            raise DiscoverError("invalid", "Recent uploads must be a number of days.") from None
        if not 1 <= days <= 3650:
            raise DiscoverError("invalid", "Recent uploads must be between 1 and 3650 days.")
        out["publishedAfter"] = (datetime.date.today()-datetime.timedelta(days=days)).isoformat()
    for name in ("minMinutes", "maxMinutes"):
        value = p.get(name)
        if value in (None, ""):
            out[name] = None
            continue
        try:
            value = float(value)
        except (TypeError, ValueError):
            raise DiscoverError("invalid", "Durations must be numbers of minutes.") from None
        if not 0 <= value <= 24*60:
            raise DiscoverError("invalid", "Durations must be between 0 and 1440 minutes.")
        out[name] = value
    if out["minMinutes"] is not None and out["maxMinutes"] is not None and out["minMinutes"] > out["maxMinutes"]:
        raise DiscoverError("invalid", "The shortest duration is longer than the longest.")
    language = str(p.get("language") or "").strip().lower()
    if language and not re.match(r"^[a-z]{2,3}(-[A-Za-z0-9]{2,8})?$", language):
        raise DiscoverError("invalid", "The language must be a language code such as ml or en.")
    out["language"] = language
    region = str(p.get("region") or "").strip().upper()
    if region and not re.match(r"^[A-Z]{2}$", region):
        raise DiscoverError("invalid", "The region must be a two-letter country code such as IN.")
    out["region"] = region
    category = str(p.get("category") or "").strip()
    if category and not category.isdigit():
        raise DiscoverError("invalid", "The category must be an official YouTube category ID.")
    out["category"] = category
    out["creativeCommons"] = bool(p.get("creativeCommons"))
    order = p.get("order") or "relevance"
    if order not in ORDERS:
        raise DiscoverError("invalid", "Sort by relevance, date or view count.")
    out["order"] = order
    token = str(p.get("pageToken") or "")
    if token and not _TOKEN.match(token):
        raise DiscoverError("invalid", "The page token is not valid.")
    out["pageToken"] = token
    try:
        out["pageSize"] = max(1, min(50, int(p.get("pageSize") or 24)))
    except (TypeError, ValueError):
        raise DiscoverError("invalid", "The page size must be a number.") from None
    return out


def _bucket(low, high):
    """YouTube's videoDuration bucket, only when the whole range sits inside one (short < 4 min, medium 4 to 20,
    long > 20). Otherwise every duration is requested and the exact range is applied to the returned details."""
    if low is not None and low > 20:
        return "long"
    if low is not None and high is not None and low > 4 and high < 20:
        return "medium"
    if high is not None and high < 4:
        return "short"
    return None


def search(params, projects=None):
    """One page of results with full details. `projects` maps YouTube IDs already used by Clipr projects."""
    p = normalise(params)
    query = dict(part="snippet", type="video", maxResults=p["pageSize"], q=p["q"], channelId=p["channelId"],
                 order=p["order"], pageToken=p["pageToken"], relevanceLanguage=p["language"], regionCode=p["region"],
                 videoCategoryId=p["category"], videoDuration=_bucket(p["minMinutes"], p["maxMinutes"]),
                 videoLicense="creativeCommon" if p["creativeCommons"] else None,
                 publishedAfter=p["publishedAfter"]+"T00:00:00Z" if p["publishedAfter"] else None,
                 publishedBefore=p["publishedBefore"]+"T23:59:59Z" if p["publishedBefore"] else None)
    found, cached = fetch("search", query, kind="search", ttl=SEARCH_TTL)
    ids = [item.get("id", {}).get("videoId") for item in found.get("items", []) if isinstance(item, dict)]
    ids = [video for video in ids if isinstance(video, str) and _ID.match(video)]
    details = {}
    if ids:
        listed, details_cached = fetch("videos", dict(part="snippet,contentDetails,statistics,status",
                                                      id=",".join(ids), maxResults=len(ids)))
        cached = cached and details_cached
        details = {item.get("id"): item for item in listed.get("items", []) if isinstance(item, dict)}
    items, hidden = [], 0
    for entry in found.get("items", []):
        video = (entry.get("id") or {}).get("videoId") if isinstance(entry, dict) else None
        if not isinstance(video, str) or not _ID.match(video):
            continue
        item = describe(video, details.get(video), entry.get("snippet"))
        length = item["durationSeconds"]
        if length is not None and ((p["minMinutes"] is not None and length < p["minMinutes"]*60) or
                                   (p["maxMinutes"] is not None and length > p["maxMinutes"]*60)):
            hidden += 1
            continue
        _remember(item)
        items.append(item)
    used = projects or {}
    for item in items:
        item["project"] = used.get(item["id"])
    with closing(_db()) as db:
        saved = {row["video"] for row in db.execute("SELECT video FROM watch")}
        status = quota_status(db)
    for item in items:
        item["saved"] = item["id"] in saved
    info = found.get("pageInfo") or {}
    return dict(items=items, nextPageToken=found.get("nextPageToken"), prevPageToken=found.get("prevPageToken"),
                totalResults=info.get("totalResults"), hiddenByDuration=hidden, cached=cached, query=p,
                quota=status, sample=mock(), source="Sample data (not from YouTube)" if mock() else "YouTube")


def describe(video, detail, fallback_snippet=None):
    """API fields for one video, unmodified, with None for anything unavailable and the list of missing fields."""
    detail = detail if isinstance(detail, dict) else {}
    snippet = detail.get("snippet") or {}
    fallback = fallback_snippet if isinstance(fallback_snippet, dict) else {}
    title = snippet.get("title") or html.unescape(fallback.get("title") or "")   # search.list escapes HTML
    thumbs = snippet.get("thumbnails") or fallback.get("thumbnails") or {}
    thumb = next((thumbs[size] for size in ("medium", "high", "default") if isinstance(thumbs.get(size), dict)), {})
    channel = snippet.get("channelId") or fallback.get("channelId")
    statistics = detail.get("statistics") or {}
    status = detail.get("status") or {}
    item = dict(
        id=video, url=f"https://www.youtube.com/watch?v={video}", title=title or None,
        channelId=channel, channelTitle=snippet.get("channelTitle") or html.unescape(fallback.get("channelTitle") or "")
        or None, channelUrl=f"https://www.youtube.com/channel/{channel}" if channel else None,
        thumbnail=dict(url=thumb.get("url"), width=thumb.get("width"), height=thumb.get("height"))
        if thumb.get("url") else None,
        publishedAt=snippet.get("publishedAt") or fallback.get("publishedAt"),
        durationSeconds=seconds((detail.get("contentDetails") or {}).get("duration")),
        views=_count(statistics, "viewCount"), likes=_count(statistics, "likeCount"),
        comments=_count(statistics, "commentCount"),
        declaredAudioLanguage=snippet.get("defaultAudioLanguage"), declaredLanguage=snippet.get("defaultLanguage"),
        license=status.get("license") if status.get("license") in ("youtube", "creativeCommon") else None,
        live=(snippet.get("liveBroadcastContent") or fallback.get("liveBroadcastContent")) in ("live", "upcoming"),
        available=bool(detail))
    item["missing"] = [name for name in ("title", "channelTitle", "thumbnail", "publishedAt", "durationSeconds", "views",
                                         "likes", "comments", "declaredAudioLanguage", "license") if item[name] is None]
    return item


def _remember(item):
    """Keep the latest details of a returned video so it can be saved to the watchlist without another request."""
    now = time.time()
    with closing(_db()) as db:
        db.execute("INSERT OR REPLACE INTO cache VALUES (?, ?, ?, ?)",
                   ("video:"+item["id"], json.dumps(item), now, now+DETAILS_TTL))
        db.commit()


# Connection test -------------------------------------------------------------------------------------------------

def test_connection(confirm=False):
    """One i18nLanguages.list request (1 quota unit), sent only when the owner confirms."""
    if not confirm:
        raise DiscoverError("confirm", "Confirm the connection test: it sends one request to YouTube (1 quota unit).")
    if not configured():
        raise DiscoverError("not_configured", f"Add {KEY_ENV} to .env and restart Studio first.")
    data, _ = fetch("i18nLanguages", dict(part="snippet", hl="en"), ttl=60, fresh=True)   # never from the cache
    return dict(ok=True, languages=len(data.get("items", [])), quota=quota_status(), sample=mock())


# Watchlist, channels and presets ---------------------------------------------------------------------------------

def _age_days(fetched):
    return None if not fetched else round((time.time()-fetched)/86400, 1)


def watchlist(projects=None):
    used = projects or {}
    with closing(_db()) as db:
        purge(db)
        rows = db.execute("SELECT * FROM watch ORDER BY saved DESC").fetchall()
    out = []
    for row in rows:
        data = json.loads(row["data"]) if row["data"] else None
        out.append(dict(id=row["video"], url=f"https://www.youtube.com/watch?v={row['video']}", saved=row["saved"],
                        note=row["note"] or "", reviewed=bool(row["reviewed"]), details=data,
                        fetchedDaysAgo=_age_days(row["fetched"]), expired=data is None,
                        project=used.get(row["video"])))
    return out


def save_video(video):
    if not isinstance(video, str) or not _ID.match(video):
        raise DiscoverError("invalid", "Not a YouTube video ID.")
    with closing(_db()) as db:
        row = db.execute("SELECT body, fetched FROM cache WHERE key=?", ("video:"+video,)).fetchone()
        data, fetched = (row["body"], row["fetched"]) if row else (None, None)
        db.execute("INSERT INTO watch (video, saved, data, fetched) VALUES (?, ?, ?, ?) ON CONFLICT(video) DO UPDATE "
                   "SET data=COALESCE(excluded.data, data), fetched=COALESCE(excluded.fetched, fetched)",
                   (video, time.time(), data, fetched))
        db.commit()
    return dict(id=video, saved=True)


def update_video(video, note=None, reviewed=None):
    with closing(_db()) as db:
        if not db.execute("SELECT 1 FROM watch WHERE video=?", (video,)).fetchone():
            raise DiscoverError("not_found", "That video is not in the watchlist.")
        if note is not None:
            if len(note) > 2000:
                raise DiscoverError("invalid", "Notes are limited to 2,000 characters.")
            db.execute("UPDATE watch SET note=? WHERE video=?", (note, video))
        if reviewed is not None:
            db.execute("UPDATE watch SET reviewed=? WHERE video=?", (1 if reviewed else 0, video))
        db.commit()
    return dict(id=video)


def remove_video(video):
    with closing(_db()) as db:
        db.execute("DELETE FROM watch WHERE video=?", (video,))
        db.execute("DELETE FROM cache WHERE key=?", ("video:"+video,))
        db.commit()
    return dict(id=video, removed=True)


def refresh_watchlist(confirm=False):
    """Re-fetch details of saved videos (1 unit per 50 videos), only when the owner confirms."""
    with closing(_db()) as db:
        ids = [row["video"] for row in db.execute("SELECT video FROM watch")]
    if not confirm:
        raise DiscoverError("confirm", f"Confirm the refresh: it sends {max(1, -(-len(ids)//50)) if ids else 0} "
                                       "request(s) to YouTube.")
    refreshed = gone = 0
    for start in range(0, len(ids), 50):
        chunk = ids[start:start+50]
        data, _ = fetch("videos", dict(part="snippet,contentDetails,statistics,status", id=",".join(chunk),
                                       maxResults=len(chunk)), ttl=60, fresh=True)
        found = {item.get("id"): item for item in data.get("items", []) if isinstance(item, dict)}
        now = time.time()
        with closing(_db()) as db:
            for video in chunk:
                if video in found:
                    item = describe(video, found[video])
                    db.execute("UPDATE watch SET data=?, fetched=? WHERE video=?", (json.dumps(item), now, video))
                    refreshed += 1
                else:   # removed, private or otherwise unavailable on YouTube: delete it; keep only the owner's note
                    note = db.execute("SELECT note, saved FROM watch WHERE video=?", (video,)).fetchone()
                    if note and (note["note"] or "").strip():
                        db.execute("INSERT INTO notes VALUES (?, ?, ?, ?, ?)", (uuid.uuid4().hex[:12], note["note"],
                                   note["saved"], now, "Saved video no longer available on YouTube"))
                    db.execute("DELETE FROM watch WHERE video=?", (video,))
                    gone += 1
            db.commit()
    return dict(refreshed=refreshed, unavailable=gone, quota=quota_status())


_HANDLE = re.compile(r"^@?([A-Za-z0-9._-]{3,30})$")


def resolve_channel(text):
    """A channel ID, @handle or channel URL to (parameters for channels.list)."""
    text = (text or "").strip()
    if not text:
        raise DiscoverError("invalid", "Enter a channel ID, @handle or channel URL.")
    if text.startswith(("http://", "https://")):
        parsed = urllib.parse.urlsplit(text)
        if (parsed.hostname or "").lower() not in ("youtube.com", "www.youtube.com", "m.youtube.com"):
            raise DiscoverError("invalid", "Use a youtube.com channel link.")
        parts = [part for part in parsed.path.split("/") if part]
        if len(parts) >= 2 and parts[0] == "channel":
            text = parts[1]
        elif parts and parts[0].startswith("@"):
            text = parts[0]
        else:
            raise DiscoverError("invalid", "Use a channel link of the form youtube.com/@handle or /channel/UC….")
    if _CHANNEL.match(text):
        return dict(id=text)
    match = _HANDLE.match(text)
    if match:
        return dict(forHandle="@"+match.group(1))
    raise DiscoverError("invalid", "Enter a channel ID, @handle or channel URL.")


def save_channel(text, confirm=False):
    lookup = resolve_channel(text)
    if not confirm:
        raise DiscoverError("confirm", "Confirm: looking up a channel sends one request to YouTube (1 quota unit).")
    data, _ = fetch("channels", dict(part="snippet,statistics", **lookup))
    items = [item for item in data.get("items", []) if isinstance(item, dict)]
    if not items:
        raise DiscoverError("not_found", "YouTube found no channel for that ID or handle.")
    item = items[0]
    snippet = item.get("snippet") or {}
    thumbs = snippet.get("thumbnails") or {}
    thumb = next((thumbs[size].get("url") for size in ("default", "medium") if isinstance(thumbs.get(size), dict)), None)
    stats = item.get("statistics") or {}
    details = dict(id=item.get("id"), title=snippet.get("title"), customUrl=snippet.get("customUrl"), thumbnail=thumb,
                   url=f"https://www.youtube.com/channel/{item.get('id')}",
                   subscribers=None if stats.get("hiddenSubscriberCount") else _count(stats, "subscriberCount"),
                   videos=_count(stats, "videoCount"))
    if not isinstance(details["id"], str) or not _CHANNEL.match(details["id"]):
        raise DiscoverError("youtube", "YouTube returned a channel without a valid ID.")
    with closing(_db()) as db:
        db.execute("INSERT INTO channels (channel, saved, data, fetched) VALUES (?, ?, ?, ?) ON CONFLICT(channel) DO "
                   "UPDATE SET data=excluded.data, fetched=excluded.fetched",
                   (details["id"], time.time(), json.dumps(details), time.time()))
        db.commit()
    return details


def channels():
    with closing(_db()) as db:
        purge(db)
        rows = db.execute("SELECT * FROM channels ORDER BY saved DESC").fetchall()
    return [dict(id=row["channel"], url=f"https://www.youtube.com/channel/{row['channel']}", note=row["note"] or "",
                 details=json.loads(row["data"]) if row["data"] else None, fetchedDaysAgo=_age_days(row["fetched"]),
                 expired=row["data"] is None) for row in rows]


def update_channel(channel, note):
    with closing(_db()) as db:
        if not db.execute("SELECT 1 FROM channels WHERE channel=?", (channel,)).fetchone():
            raise DiscoverError("not_found", "That channel is not saved.")
        db.execute("UPDATE channels SET note=? WHERE channel=?", ((note or "")[:2000], channel))
        db.commit()
    return dict(id=channel)


def remove_channel(channel):
    with closing(_db()) as db:
        db.execute("DELETE FROM channels WHERE channel=?", (channel,))
        db.commit()
    return dict(id=channel, removed=True)


def presets():
    with closing(_db()) as db:
        seeded = db.execute("SELECT value FROM settings WHERE key='presetsVersion'").fetchone()
        if not seeded or seeded["value"] != PRESETS_VERSION:
            db.execute("DELETE FROM presets WHERE builtin=1")
            for index, (name, params) in enumerate(BUILTIN_PRESETS):
                db.execute("INSERT OR REPLACE INTO presets VALUES (?, ?, ?, 1, ?)",
                           (f"builtin-{index}", name, json.dumps({**PRESET_DEFAULTS, **params}), index))
            db.execute("INSERT OR REPLACE INTO settings VALUES ('presetsVersion', ?)", (PRESETS_VERSION,))
            db.execute("DELETE FROM settings WHERE key='presetsSeeded'")
            db.commit()
        rows = db.execute("SELECT * FROM presets ORDER BY builtin DESC, created").fetchall()
    return [dict(id=row["id"], name=row["name"], params=json.loads(row["params"]), builtin=bool(row["builtin"]))
            for row in rows]


def save_preset(name, params):
    name = (name or "").strip()
    if not 1 <= len(name) <= 60:
        raise DiscoverError("invalid", "Preset names are 1 to 60 characters.")
    # A preset never stores a channel ID: IDs are kept only while the channel itself is saved (DSC-009).
    keep = {key: params.get(key) for key in ("q", "language", "region", "category", "creativeCommons",
                                             "recentDays", "publishedAfter", "publishedBefore", "minMinutes",
                                             "maxMinutes", "order") if key in (params or {})}
    normalise({**keep, "q": keep.get("q") or "x"})      # same validation as a search
    preset = dict(id=uuid.uuid4().hex[:12], name=name, params=keep, builtin=False)
    with closing(_db()) as db:
        db.execute("INSERT INTO presets VALUES (?, ?, ?, 0, ?)", (preset["id"], name, json.dumps(keep), time.time()))
        db.commit()
    return preset


def remove_preset(preset):
    with closing(_db()) as db:
        db.execute("DELETE FROM presets WHERE id=?", (preset,))
        db.commit()
    return dict(id=preset, removed=True)


def status():
    with closing(_db()) as db:
        purge(db)
        cache = db.execute("SELECT COUNT(*) FROM cache").fetchone()[0]
        return dict(configured=bool(_key()), sample=mock(), keyVariable=KEY_ENV, live=live_enabled(), liveVariable=LIVE_ENV, quota=quota_status(db),
                    accepted=accepted(db), termsVersion=TERMS_VERSION,
                    retentionDays=API_DATA_DAYS, cacheEntries=cache, categories=CATEGORIES, languages=LANGUAGES,
                    terms=TERMS_URL, privacy=PRIVACY_URL)
