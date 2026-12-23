"""Single-project admission, capability evidence and durable analysis jobs."""
import hashlib
import json
import math
import os
import sqlite3
import time
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo


def state_dir():
    root = Path(os.getenv("CLIPR_STATE_DIR", Path(__file__).resolve().parents[1]/"storage"/"ai"))
    root.mkdir(parents=True, exist_ok=True)
    return root


@contextmanager
def slot(name, timeout=900):
    # Separate databases allow one render alongside one analysis, even across processes.
    db = sqlite3.connect(state_dir()/f"{name}.lock.sqlite3", timeout=timeout)
    try:
        db.execute("BEGIN IMMEDIATE")
        yield
    finally:
        db.close()


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True).encode()).hexdigest()


CATALOGUE_SCHEMA = 1


class Deferred(ValueError):
    def __init__(self, reason, until):
        super().__init__(reason)
        self.until = until


class ProviderPaused(Deferred):
    """An outage cooldown requires an explicit later retry, never a scheduled generation."""
    automatic = False


class Router:
    def __init__(self):
        config = Path(os.getenv("CLIPR_ROUTER_CONFIG", Path(__file__).with_name("router.json")))
        self.policy = json.loads(config.read_text(encoding="utf-8-sig"))
        if not 0 < self.policy["margin"] <= 1:
            raise ValueError("Quota utilisation must be in (0,1]")
        self.db = sqlite3.connect(state_dir()/"router.sqlite3",timeout=30)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS models(id TEXT PRIMARY KEY, label TEXT, available INTEGER, actions TEXT);
        CREATE TABLE IF NOT EXISTS evidence(id TEXT, feature TEXT, passed INTEGER, checked REAL, detail TEXT,
                                            PRIMARY KEY(id,feature));
        CREATE TABLE IF NOT EXISTS probe_history(id TEXT, feature TEXT, passed INTEGER, checked REAL, detail TEXT);
        CREATE TABLE IF NOT EXISTS calls(id TEXT, pool TEXT, at REAL, reserved INTEGER, input INTEGER,
                                         output INTEGER,total INTEGER, status TEXT);
        CREATE INDEX IF NOT EXISTS calls_time ON calls(at);
        CREATE TABLE IF NOT EXISTS cooldown(scope TEXT PRIMARY KEY, until REAL);
        CREATE TABLE IF NOT EXISTS provider_failures(id TEXT PRIMARY KEY, failures INTEGER, code INTEGER, at REAL);
        CREATE TABLE IF NOT EXISTS jobs(key TEXT PRIMARY KEY, payload TEXT, due REAL, state TEXT, detail TEXT);
        CREATE TABLE IF NOT EXISTS results(key TEXT PRIMARY KEY, value TEXT);
        CREATE TABLE IF NOT EXISTS youtube_usage(at REAL, seconds REAL);
        CREATE TABLE IF NOT EXISTS catalogue_meta(key TEXT PRIMARY KEY, value);
        """)

    def catalogue(self, listed):
        with self.db:
            self.db.execute("UPDATE models SET available=0")
            for m in listed:
                if not m.name:
                    continue
                label = self.policy.get("bindings",{}).get(m.name,m.display_name)
                self.db.execute("INSERT OR REPLACE INTO models VALUES(?,?,1,?)",
                                (m.name,label,json.dumps(m.supported_actions or [])))
            self.db.execute("DELETE FROM evidence WHERE id IN (SELECT id FROM models WHERE available=0)")
            # A deliberate metadata refresh permits one new attempt after a model-not-found response.
            self.db.execute("DELETE FROM provider_failures WHERE code=404")
            # PRV-011: when the listing last succeeded, so readiness can state the catalogue's age. No secret is stored.
            self.db.executemany("INSERT OR REPLACE INTO catalogue_meta VALUES(?,?)",
                                (("refreshedAt",time.time()),("schemaVersion",CATALOGUE_SCHEMA)))

    def record(self, model, feature, passed, detail):
        with self.db:
            entry = (model, feature, passed, time.time(), json.dumps(detail))
            self.db.execute("INSERT INTO probe_history VALUES(?,?,?,?,?)", entry)
            # Transient quota/availability errors do not revoke an earlier successful probe.
            if not (detail.get("transient") or detail.get("code") in (429,500,502,503,504)) or not self.db.execute(
                "SELECT 1 FROM evidence WHERE id=? AND feature=? AND passed",(model,feature)
            ).fetchone():
                self.db.execute("INSERT OR REPLACE INTO evidence VALUES(?,?,?,?,?)",entry)

    def candidates(self, mode):
        required = {"transcript":["json"],"video":["video-json"],"text":["text"]}[mode]
        result = []
        for label in self.policy["routes"][mode]:
            for row in self.db.execute("SELECT id FROM models WHERE available AND label=? ORDER BY id",(label,)):
                if all(self.db.execute("SELECT 1 FROM evidence WHERE id=? AND feature=? AND passed",
                                       (row["id"],cap)).fetchone() for cap in required):
                    result.append(row["id"])
        return result

    def reserve(self, model, estimate, youtube_seconds=0):
        now = time.time()
        pacific = datetime.fromtimestamp(now,ZoneInfo("America/Los_Angeles"))
        midnight = pacific.replace(hour=0,minute=0,second=0,microsecond=0)
        day = midnight.timestamp()
        row = self.db.execute("SELECT label FROM models WHERE id=? AND available",(model,)).fetchone()
        if not row or row["label"] not in self.policy["profiles"]:
            from .provider_health import ConfigurationError
            raise ConfigurationError("Gemini model configuration needs a discovered identifier and a matching quota profile. No request was sent.")
        missing = self.db.execute("SELECT 1 FROM provider_failures WHERE id=? AND code=404",(model,)).fetchone()
        if missing:
            from .provider_health import ConfigurationError
            raise ConfigurationError("Gemini previously returned HTTP 404 for this model. Refresh discovery metadata and check its ID before another request. No request was sent.")
        limits = self.policy["profiles"][row["label"]]
        pool = limits[3] if len(limits)>3 else ""
        scopes = [("project","1",(),self.policy["project"]), (model,"id=?",(model,),limits)]
        if pool:
            scopes.append((pool,"pool=?",(pool,),self.policy["groups"][pool]))
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if youtube_seconds:
                used = self.db.execute(
                    "SELECT coalesce(sum(seconds),0) FROM youtube_usage WHERE at>=?",(day,)
                ).fetchone()[0]
                allowance = min(28800,self.policy.get("youtube_daily_seconds",28800))*self.policy["margin"]
                if used+youtube_seconds>allowance:
                    raise Deferred("Daily YouTube video allowance reached",(midnight+timedelta(days=1)).timestamp())
            for scope, where, params, caps in scopes:
                cool = self.db.execute("SELECT until FROM cooldown WHERE scope=?",(scope,)).fetchone()
                if cool and cool[0]>now:
                    raise ProviderPaused("Gemini requests are paused by provider cooldown; retry explicitly after it ends",cool[0])
                rpm,tpm,rpd = [max(1,math.floor(c*self.policy["margin"])) if c is not None else None for c in caps[:3]]
                if scope=="project" and os.getenv("CLIPR_GEMINI_DAILY_REQUESTS"):
                    rpd=min(rpd,int(os.environ["CLIPR_GEMINI_DAILY_REQUESTS"]))
                recent,tokens = self.db.execute(f"SELECT count(*),coalesce(sum(coalesce(input,reserved)),0) FROM calls WHERE {where} AND at>?",
                                                (*params,now-60)).fetchone()
                daily = self.db.execute(f"SELECT count(*) FROM calls WHERE {where} AND at>=?",(*params,day)).fetchone()[0]
                if rpd is not None and daily>=rpd:
                    raise Deferred("Daily request budget reached",(midnight+timedelta(days=1)).timestamp())
                if tpm is not None and estimate>tpm:
                    raise ValueError("Input exceeds configured minute token budget")
                if (rpm is not None and recent>=rpm) or (tpm is not None and tokens+estimate>tpm):
                    raise Deferred("Minute request or token budget reached",now+60)
            if youtube_seconds:
                self.db.execute("INSERT INTO youtube_usage VALUES(?,?)",(now,youtube_seconds))
            return self.db.execute("INSERT INTO calls VALUES(?,?,?,?,NULL,NULL,NULL,'reserved')",
                                   (model,pool,now,estimate)).lastrowid

    def provider_failed(self, model, failure):
        """Back off persistently after remote availability/quota errors; never refund unknown usage."""
        from .gemini_diagnostics import transient
        code = failure.get("code")
        if code==404:
            with self.db:
                self.db.execute("INSERT OR REPLACE INTO provider_failures VALUES(?,1,404,?)",(model,time.time()))
            return None
        if code!=429 and not transient(failure):
            return None
        now = time.time()
        with self.db:
            previous = self.db.execute("SELECT failures,at FROM provider_failures WHERE id=?",(model,)).fetchone()
            streak = previous[0]+1 if previous and now-previous[1]<86400 else 1
            until = now+min(900,60*2**min(streak-1,4))
            self.db.execute("INSERT OR REPLACE INTO provider_failures VALUES(?,?,?,?)",(model,streak,code,now))
            scope = "project" if code==429 else model
            self.db.execute("INSERT INTO cooldown VALUES(?,?) ON CONFLICT(scope) DO UPDATE SET until=max(until,excluded.until)",
                            (scope,until))
        return until

    def provider_succeeded(self, model):
        with self.db:
            self.db.execute("DELETE FROM provider_failures WHERE id=?",(model,))

    def finish(self, receipt, status, usage=None):
        usage = usage or {}
        with self.db:
            self.db.execute("UPDATE calls SET status=?,input=?,output=?,total=? WHERE rowid=?",
                            (status,usage.get("input"),usage.get("output"),usage.get("total"),receipt))

    def cool(self, scope, until):
        with self.db:
            self.db.execute("INSERT INTO cooldown VALUES(?,?) ON CONFLICT(scope) DO UPDATE SET until=max(until,excluded.until)",
                            (scope,until))

    def enqueue(self, key, payload, deferred):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO jobs VALUES(?,?,?,'queued',?)",
                            (key,json.dumps(payload),deferred.until,str(deferred)))


def client():
    from .provider_health import ConfigurationError
    try:
        from google import genai
    except ImportError as exc:
        raise ConfigurationError("Gemini configuration needs the optional requirements-ai.txt dependencies. No request was sent.") from exc
    load_settings()
    if not os.getenv("GEMINI_API_KEY"):
        raise ConfigurationError("Gemini configuration needs GEMINI_API_KEY in .env. No request was sent.")
    if os.getenv("CLIPR_GEMINI_FREE_PROJECT") != "1":
        raise ConfigurationError("Set CLIPR_GEMINI_FREE_PROJECT=1 only for a confirmed billing-disabled project. No request was sent.")
    return genai.Client(api_key=os.environ["GEMINI_API_KEY"],enterprise=False,
                        http_options={"retry_options":{"attempts":1},"timeout":120000})


def load_settings():
    """Private settings into the environment, without overriding what is already set. A named environment (INF-020)
    reads only its own file, `CLIPR_ENV_FILE`; it never falls back to the repository's `.env`."""
    named = os.getenv("CLIPR_ENV_FILE")
    if os.getenv("CLIPR_ENVIRONMENT") and not named:
        from .provider_health import ConfigurationError
        raise ConfigurationError("This environment has no CLIPR_ENV_FILE; refusing to read another environment's settings.")
    path = Path(named) if named else Path(__file__).resolve().parents[1]/".env"
    if path.exists():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            key,sep,value = line.strip().partition("=")
            if sep and (key.strip().startswith("CLIPR_") or key.strip()=="GEMINI_API_KEY"):
                os.environ.setdefault(key.strip(),value.strip().strip("\"'"))


def usage_counts(result):
    data = result.usage_metadata
    return dict(input=getattr(data,"prompt_token_count",None),output=getattr(data,"candidates_token_count",None),
                total=getattr(data,"total_token_count",None))
