"""Local provider readiness; never contacts a provider or refreshes discovery."""
import json
import math
import os
import sqlite3
import time
from contextlib import closing
from pathlib import Path

LOCAL_WORK = "Local transcription, manual clips, editing and export remain available."


class ConfigurationError(ValueError):
    """A local routing/catalogue problem, before any generation reservation."""


def missing_models():
    return ("Gemini model configuration is incomplete: no configured model IDs are in the local discovery catalogue. "
            "Run python -m engine.discovery list to refresh metadata when online, then check engine/router.json "
            "routes and quota profiles. No analysis request was sent. "+LOCAL_WORK)


def catalogue_age(db, now=None):
    """When model discovery last succeeded, read from an open router database (PRV-011).

    This is the age of the local list of model IDs. It says nothing about capability or provider health, and reading
    it never refreshes anything. A database written before the timestamp existed reports an unknown age.
    """
    unknown = dict(age="unknown",refreshedAt=None,ageSeconds=None)
    try:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='catalogue_meta'").fetchone():
            return unknown
        stored = dict(db.execute("SELECT key,value FROM catalogue_meta"))
        refreshed = stored.get("refreshedAt")
        if type(refreshed) not in (int,float) or not math.isfinite(refreshed) or refreshed<=0:
            return unknown
    except (sqlite3.Error,TypeError,ValueError):
        return unknown
    now = time.time() if now is None else now
    return dict(age="known",refreshedAt=refreshed,ageSeconds=round(max(0.0,now-refreshed),3),
                schemaVersion=stored.get("schemaVersion"))


def snapshot(route="native"):
    """Read configuration and active cooldowns without creating or changing a database.

    A configured route is not proof of remote availability. Native low/auto uses the first configured
    transcript label unless youtube_routes overrides it; probe-qualified transcript selection is separate.
    """
    config = Path(os.getenv("CLIPR_ROUTER_CONFIG",Path(__file__).with_name("router.json")))
    try:
        policy = json.loads(config.read_text(encoding="utf-8-sig"))
        route = "low" if route in ("native","auto","visual-first","audio-visual","hybrid") else route
        # Do not call state_dir(): status must not initialise storage.
        path = Path(os.getenv("CLIPR_STATE_DIR",Path(__file__).resolve().parents[1]/"storage"/"ai"))/"router.sqlite3"
        if not path.is_file():
            return dict(state="configuration-error",ready=False,detail=missing_models())
        with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True,timeout=1)) as db:
            models = db.execute("SELECT id,label FROM models WHERE available").fetchall()
            catalogue = catalogue_age(db)
            labels = policy.get("youtube_routes",{}).get(route)
            if labels is None:
                labels = policy["routes"]["transcript"][:1] if route!="highlights" else policy["routes"]["transcript"]
            candidates = [name for label in labels for name,binding in models
                          if binding==label and binding in policy["profiles"]]
            if not candidates:
                return dict(state="configuration-error",ready=False,detail=missing_models(),catalogue=catalogue)
            if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='provider_failures'").fetchone():
                missing = {row[0] for row in db.execute("SELECT id FROM provider_failures WHERE code=404")}
                candidates = [name for name in candidates if name not in missing]
                if not candidates:
                    return dict(state="configuration-error",ready=False,catalogue=catalogue,detail=(
                        "Gemini returned HTTP 404 for the configured model. Refresh discovery metadata and check "
                        "the model ID before retrying. No new request was sent. "+LOCAL_WORK))
            if route=="highlights":
                verified = {row[0] for row in db.execute("SELECT id FROM evidence WHERE feature='json' AND passed")}
                candidates = [name for name in candidates if name in verified]
                if not candidates:
                    return dict(state="configuration-error",ready=False,catalogue=catalogue,detail=(
                        "Gemini transcript routing has no model with a passed structured-output capability check. "
                        "Discovery lists IDs; it does not verify generation. A live capability check needs approval. "+LOCAL_WORK))
            cooldowns = dict(db.execute("SELECT scope,until FROM cooldown"))
            now = time.time()
            waits = [max(cooldowns.get("project",0),cooldowns.get(name,0),
                         cooldowns.get(policy["profiles"][dict(models)[name]][3],0)
                         if len(policy["profiles"][dict(models)[name]])>3 else 0) for name in candidates]
            if all(until>now for until in waits):
                return dict(state="cooldown",ready=False,retryAt=min(waits),catalogue=catalogue,detail=(
                    "Gemini requests are paused by the local provider cooldown. No request was sent. "
                    "Wait until the cooldown ends, then retry explicitly; recovery is not yet verified. "+LOCAL_WORK))
            return dict(state="configured",ready=True,catalogue=catalogue,detail=(
                "Gemini routing is configured locally; remote availability has not been checked."))
    except (OSError,ValueError,KeyError,TypeError,sqlite3.Error):
        return dict(state="configuration-error",ready=False,detail=(
            "Gemini routing or discovery storage could not be read. Check engine/router.json and the configured "
            "CLIPR_STATE_DIR. No request was sent. "+LOCAL_WORK))
