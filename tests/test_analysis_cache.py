import argparse
import json
import os
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, redirect_stdout
from io import StringIO
from itertools import count
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from engine import analysis_cache, youtube
from engine.content import classify, decide_route
from engine.routing import Router
from test_youtube import example

try:
    from fastapi.testclient import TestClient
    from studio.api import app
    from studio.store import database, transition
    from studio.worker import claim, execute
except ImportError:
    TestClient = None

VIDEO = "-0EJRimOuVE"
URL = f"https://youtu.be/{VIDEO}"
ORIGINAL = "0 A.D. Alpha 21 Ulysses Trailer"
RENAMED = "Rerun gaming 0 A.D."
MODEL = "models/test"


class AnalysisCacheTests(unittest.TestCase):
    def setUp(self):
        stack = self.enterContext(ExitStack())
        self.temp = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        stack.enter_context(patch.dict(os.environ, {
            "CLIPR_STATE_DIR":str(self.temp/"ai"), "CLIPR_STUDIO_DIR":str(self.temp/"studio"),
            "GEMINI_API_KEY":"", "CLIPR_YOUTUBE_TOKEN":"",
        }))
        # Walk across minute limits while exercising the real quota ledger.
        ticks = count(1_800_000_000,30)
        stack.enter_context(patch("engine.routing.time",SimpleNamespace(time=lambda:next(ticks))))
        stack.enter_context(redirect_stdout(StringIO()))
        client = stack.enter_context(patch("engine.youtube.client"))
        self.create = client.return_value.__enter__.return_value.interactions.create
        self.create.return_value = SimpleNamespace(status="completed",steps=[],usage=None,
            output_text=json.dumps({"clips":[example()]}))
        router = Router()
        router.catalogue([SimpleNamespace(name=MODEL,display_name="Gemini 3.1 Flash Lite",supported_actions=[])])
        router.db.close()
        self.parser = argparse.ArgumentParser()
        youtube.arguments(self.parser)

    def run_analysis(self, name, *, url=URL, extra=()):
        destination = self.temp/f"{name}.json"
        youtube.execute(self.parser.parse_args([url,"--duration","103.48","--output-mode","auto",
            "--no-retry-transient","--confirm-analysis","--output",str(destination),*extra]))
        return json.loads(destination.read_text(encoding="utf-8"))

    def ledger(self):
        router = Router()
        try:
            return tuple(router.db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
                         for table in ("results","calls","youtube_usage"))
        finally:
            router.db.close()

    def test_identity_changes_the_appropriate_layer(self):
        base = self.run_analysis("base")
        self.assertEqual(base["cacheChecks"][0]["layer"],"evidence")
        self.assertTrue(self.run_analysis("again")["cacheHit"])
        different_video = self.run_analysis("another",url="https://youtu.be/OHOpb2fS-cM")
        self.assertEqual(different_video["cacheChecks"][0]["reason"],"no-result")
        self.assertNotEqual(different_video["videoId"],base["videoId"])
        for name,extra,changed in (
            ("revision",("--version","v2"),"source"),
            ("instructions",("--preferences","Find dialogue"),"prompt"),
            ("override",("--content-category","gaming"),"validation"),
            ("mode",("--mode","static"),"mode"),
        ):
            with self.subTest(name=name):
                answer = self.run_analysis(name,extra=extra)
                self.assertFalse(answer["cacheHit"])
                self.assertIn(changed,answer["cacheChecks"][0]["changed"])
        original = youtube.video_part
        with patch("engine.youtube.video_part",side_effect=lambda *args: dict(original(*args),resolution="high")):
            self.assertIn("sourceInput",self.run_analysis("sampling")["cacheChecks"][0]["changed"])
        with patch("engine.youtube.PROMPT_VERSION",youtube.PROMPT_VERSION+1):
            self.assertIn("promptVersion",self.run_analysis("prompt")["cacheChecks"][0]["changed"])
        router = Router()
        router.catalogue([SimpleNamespace(name=name,display_name="Gemini 3.1 Flash Lite",supported_actions=[])
                          for name in (MODEL,"models/test-alt")])
        router.db.close()
        self.assertIn("model",self.run_analysis("model",extra=("--model","models/test-alt"))["cacheChecks"][0]["changed"])
        self.create.return_value.output_text = json.dumps({"clips":[example()]})
        reuse = ("--reuse-analysis",str(self.temp/"base.json"))
        full = self.run_analysis("full",extra=reuse)
        self.assertEqual(full["cacheChecks"][0]["layer"],"planning")
        self.assertTrue(self.run_analysis("full-again",extra=reuse)["cacheHit"])
        from engine.director import cached_evidence
        evidence = cached_evidence(base,VIDEO,103.48,None)
        self.create.return_value.output_text = json.dumps(dict(title="Highlight",objective="Context",
            rationale="A complete beat",type="highlight",cuts=[dict(evidenceId=evidence[0]["id"],role="Action")]))
        compact = self.run_analysis("compact",extra=(*reuse,"--plan-schema","compact"))
        self.assertIn("schema",compact["cacheChecks"][0]["changed"])
        self.assertTrue(self.run_analysis("native-again")["cacheHit"])

    def test_subtitle_contents_not_upload_filename_define_transcript_input(self):
        initial = ("1\n00:00:00,000 --> 00:00:30,000\nSpeaker describes the scene.\n\n"
                   "2\n00:00:30,000 --> 00:01:00,000\nThe next step begins.\n")
        first, copy = [self.temp/name for name in ("captions.srt","other-project.srt")]
        for file in (first,copy):
            file.write_text(initial,encoding="utf-8")
        args = ("--mode","transcript","--captions")
        self.assertFalse(self.run_analysis("caption-base",extra=(*args,str(first)))["cacheHit"])
        self.assertTrue(self.run_analysis("caption-copy",extra=(*args,str(copy)))["cacheHit"])
        copy.write_text(initial.replace("scene","trail"),encoding="utf-8")
        changed = self.run_analysis("caption-change",extra=(*args,str(copy)))
        self.assertEqual(changed["cacheChecks"][0]["changed"],["sourceInput"])
        self.assertEqual(self.ledger(),(2,2,0))

    def test_old_unfingerprinted_cache_and_empty_or_incomplete_provider_result(self):
        router = Router()
        with router.db:
            router.db.execute("INSERT INTO results VALUES(?,?)",
                              ("legacy",json.dumps(dict(videoId=VIDEO,clips=[example()]))))
        router.db.close()
        self.create.return_value.output_text = '{"clips":[]}'
        result = self.run_analysis("empty")
        self.assertEqual(result["cacheChecks"][0]["reason"],"legacy-request-unverified")
        self.assertEqual(self.ledger(),(1,1,1))
        self.create.return_value.status = "in_progress"
        self.assertEqual(self.run_analysis("incomplete")["status"],"failed")
        self.assertEqual(self.ledger(),(1,2,2))
        self.assertFalse(analysis_cache.reusable(dict(status="failed",clips=[example()])))
        self.assertFalse(analysis_cache.reusable(dict(status="cancelled",clips=[example()])))

    def test_concurrent_cli_requests_reserve_once(self):
        entered = threading.Event()
        release = threading.Event()
        fixture = self.create.return_value

        def provider(**_):
            entered.set()
            if not release.wait(5):
                raise RuntimeError("Provider mock was not released")
            return fixture

        self.create.side_effect = provider
        with ThreadPoolExecutor(max_workers=2) as pool:
            one = pool.submit(self.run_analysis,"one")
            self.assertTrue(entered.wait(5))
            two = pool.submit(self.run_analysis,"two")
            release.set()
            results = [one.result(10),two.result(10)]
        self.assertEqual(sorted(result["cacheHit"] for result in results),[False,True])
        self.assertEqual(self.ledger(),(1,1,1))


@unittest.skipUnless(TestClient,"Install requirements-app.txt for Studio tests")
class StudioRoutingTests(unittest.TestCase):
    def test_saved_gaming_titles_and_independent_edits(self):
        self.assertEqual(decide_route("auto",classify(103.48,None,title=ORIGINAL),False)["strategy"],"visual-first")
        self.assertEqual(decide_route("auto",classify(103.48,None,title=RENAMED),False)["strategy"],"audio-visual")
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ,{
            "CLIPR_STUDIO_DIR":str(Path(temp)/"studio"),"CLIPR_STATE_DIR":str(Path(temp)/"ai"),
            "GEMINI_API_KEY":"fixture","CLIPR_GEMINI_FREE_PROJECT":"1","CLIPR_YOUTUBE_TOKEN":"",
        }), patch("engine.youtube.client") as provider, redirect_stdout(StringIO()), TestClient(app) as api:
            router = Router()
            router.catalogue([SimpleNamespace(name=MODEL,display_name="Gemini 3.1 Flash Lite",supported_actions=[])])
            router.db.close()
            backend = provider.return_value.__enter__.return_value.interactions.create
            backend.return_value = SimpleNamespace(status="completed",steps=[],usage=None,
                output_text=json.dumps({"clips":[example()]}))
            parser = argparse.ArgumentParser()
            youtube.arguments(parser)
            cancelled = False

            def run_child(command, **_):
                status = youtube.execute(parser.parse_args(command[4:]))
                if cancelled:
                    with database() as db:
                        job = Path(command[command.index("--output")+1]).parent.name
                        transition(db,job,"cancelling","cancelling")
                return SimpleNamespace(returncode=status,poll=lambda:status)

            with patch("studio.api.public_metadata",return_value=dict(videoId=VIDEO,title=ORIGINAL)):
                api.get("/api/youtube/metadata",params={"url":URL}).raise_for_status()

            def make(title,config=None):
                return api.post("/api/projects",json=dict(url=URL,title=title,duration=103.48,
                    config=config or {})).raise_for_status().json()["id"]

            def analyse(project):
                job = api.post(f"/api/projects/{project}/analysis",json={"consent":True}).raise_for_status().json()["job"]
                with patch("studio.worker.subprocess.Popen",side_effect=run_child):
                    execute(claim())
                report, = (Path(temp)/"studio"/"jobs"/job).glob("analysis-*.json")
                return json.loads(report.read_text(encoding="utf-8"))

            a,b = make(ORIGINAL),make(RENAMED)
            initial = analyse(a)
            original, = api.get(f"/api/projects/{a}").json()["clips"]
            edit = dict(original["timeline"],title="My draft",endSeconds=58)
            api.patch("/api/clips/"+original["id"],json=dict(revision=original["revision"],decision="approved",
                timeline=edit)).raise_for_status()
            with database() as db:
                db.execute("UPDATE projects SET title=? WHERE id=?",(RENAMED,a))
            for study in (analyse(a),analyse(b)):
                self.assertTrue(study["cacheHit"])
                self.assertEqual(study["analysisRoute"],initial["analysisRoute"])
            self.assertEqual(backend.call_count,1)
            saved, = api.get(f"/api/projects/{a}").json()["clips"]
            independent, = api.get(f"/api/projects/{b}").json()["clips"]
            self.assertEqual((saved["timeline"],saved["decision"]),(edit,"approved"))
            self.assertNotEqual(independent["id"],saved["id"])
            self.assertEqual(independent["timeline"]["endSeconds"],60)
            explicit = analyse(make("Any title",{"content_category":"gaming","mode":"visual-first"}))
            self.assertEqual(explicit["contentIntelligence"]["primaryCategory"],"gaming")
            self.assertEqual(explicit["analysisRoute"]["reason"],"Explicit analysis mode")
            self.assertEqual(api.get(f"/api/projects/{a}/cache").json()["layers"],{"evidence":2})
            cancelled = True
            c = make("Cancelled",{"instructions":"Other requested cut"})
            analyse(c)
            status = api.get(f"/api/projects/{c}").json()
            self.assertEqual(status["jobs"][0]["state"],"cancelled")
            self.assertEqual(status["clips"],[])
            self.assertEqual(api.get(f"/api/projects/{a}/cache").json()["entries"],2)
            cancelled = False
            self.assertFalse(analyse(c)["cacheHit"])
            invalidation = api.post(f"/api/projects/{b}/cache/invalidate",json={"consent":True}).json()
            self.assertEqual(invalidation["invalidated"],3)
            self.assertEqual(invalidation["reason"],"explicit-source-invalidation")
            self.assertEqual(api.get(f"/api/projects/{a}").json()["clips"][0]["timeline"],edit)
