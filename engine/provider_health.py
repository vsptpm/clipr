"""Local provider readiness; never contacts a provider or refreshes discovery."""
import json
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
            labels = policy.get("youtube_routes",{}).get(route)
            if labels is None:
                labels = policy["routes"]["transcript"][:1] if route!="highlights" else policy["routes"]["transcript"]
            candidates = [name for label in labels for name,binding in models
                          if binding==label and binding in policy["profiles"]]
            if not candidates:
                return dict(state="configuration-error",ready=False,detail=missing_models())
            if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='provider_failures'").fetchone():
                missing = {row[0] for row in db.execute("SELECT id FROM provider_failures WHERE code=404")}
                candidates = [name for name in candidates if name not in missing]
                if not candidates:
                    return dict(state="configuration-error",ready=False,detail=(
                        "Gemini returned HTTP 404 for the configured model. Refresh discovery metadata and check "
                        "the model ID before retrying. No new request was sent. "+LOCAL_WORK))
            if route=="highlights":
                verified = {row[0] for row in db.execute("SELECT id FROM evidence WHERE feature='json' AND passed")}
                candidates = [name for name in candidates if name in verified]
                if not candidates:
                    return dict(state="configuration-error",ready=False,detail=(
                        "Gemini transcript routing has no model with a passed structured-output capability check. "
                        "Discovery lists IDs; it does not verify generation. A live capability check needs approval. "+LOCAL_WORK))
            cooldowns = dict(db.execute("SELECT scope,until FROM cooldown"))
            now = time.time()
            waits = [max(cooldowns.get("project",0),cooldowns.get(name,0),
                         cooldowns.get(policy["profiles"][dict(models)[name]][3],0)
                         if len(policy["profiles"][dict(models)[name]])>3 else 0) for name in candidates]
            if all(until>now for until in waits):
                return dict(state="cooldown",ready=False,retryAt=min(waits),detail=(
                    "Gemini requests are paused by the local provider cooldown. No request was sent. "
                    "Wait until the cooldown ends, then retry explicitly; recovery is not yet verified. "+LOCAL_WORK))
            return dict(state="configured",ready=True,detail=(
                "Gemini routing is configured locally; remote availability has not been checked."))
    except (OSError,ValueError,KeyError,TypeError,sqlite3.Error):
        return dict(state="configuration-error",ready=False,detail=(
            "Gemini routing or discovery storage could not be read. Check engine/router.json and the configured "
            "CLIPR_STATE_DIR. No request was sent. "+LOCAL_WORK))
