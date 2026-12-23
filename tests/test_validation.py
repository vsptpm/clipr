"""Regressions found while validating real YouTube sources through Studio."""
import json
import os
import subprocess
import struct
import tempfile
import unittest
from argparse import Namespace
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace

from engine import editorial, story_selection
from engine.director import EditingDirector
from engine.media import letterbox, probe, render
from engine.routing import Router
from engine.youtube import CLIP_FIELDS, SCHEMA, editorial_clips

try:
    from fastapi.testclient import TestClient
    from studio import __main__ as launcher
    from studio.api import app
    from studio.store import database, enqueue
    from studio.worker import claim, execute, explain, heartbeat
except ImportError:
    TestClient = None


def candidate(start, end):
    return dict({key:"Text" for key in CLIP_FIELDS},startSeconds=start,endSeconds=end,editorialScore=80,hashtags=[])


class LiveResponseTests(unittest.TestCase):
    def test_story_schema_has_no_array_limits(self):
        # Gemini rejected the combined Director and multimodal schema with HTTP 400 while these were declared.
        schema = json.loads(json.dumps(SCHEMA))
        editorial.configure(schema)
        story_selection.configure(schema,2)
        EditingDirector("story","auto",None,"travel").configure(schema)
        self.assertNotRegex(json.dumps(schema),"minItems|maxItems")

    def test_rounded_end_is_snapped_and_rejections_are_explained(self):
        args = Namespace(duration=115.897,min_duration=15,max_duration=60,clips=5,allow_excerpt=False)
        payload = json.dumps({"clips":[candidate(80,116),candidate(143.5,116),candidate(10,95)]})
        reasons = []
        clips, rejected = editorial_clips(payload,args,(0,115.897),None,reasons=reasons)
        self.assertEqual([(clip["startSeconds"],clip["endSeconds"]) for clip in clips],[(80,115.897)])
        self.assertEqual(rejected,2)
        self.assertEqual(len(reasons),2)
        self.assertTrue(all("duration bounds" in reason for reason in reasons))
        # A boundary well past the source remains an error.
        self.assertEqual(editorial_clips(json.dumps({"clips":[candidate(90,120)]}),args,(0,115.897),None)[0],[])
        for start, end in ((-0.1,20),(80,116.1),(80,float("inf")),(80,float("nan")),(True,30),(80,"116"),(80,10**400)):
            with self.subTest(start=start,end=end):
                self.assertEqual(editorial_clips(json.dumps({"clips":[candidate(start,end)]}),
                                                args,(0,args.duration),None)[0],[])
        self.assertEqual(editorial_clips(json.dumps({"clips":[candidate(50,81)]}),args,(40,80.9),None)[0],[])


class LetterboxTests(unittest.TestCase):
    def test_baked_bars_are_removed_and_plain_footage_is_untouched(self):
        with tempfile.TemporaryDirectory() as tmp:
            barred, plain = Path(tmp)/"barred.mp4", Path(tmp)/"plain.mp4"
            for path, picture in ((barred,"testsrc2=s=640x272:r=30,pad=640:360:0:44"),(plain,"testsrc2=s=640x360:r=30")):
                subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i",picture,"-t","3","-c:v","libx264",
                                "-pix_fmt","yuv420p",str(path)],check=True)
            meta = probe(barred)
            width, height, x, y = letterbox(barred,meta,0,3)
            self.assertEqual((width,x),(640,0))
            self.assertLessEqual(abs(height-272),4)
            self.assertLessEqual(abs(y-44),2)
            self.assertIsNone(letterbox(plain,probe(plain),0,3))
            output = Path(tmp)/"out.mp4"
            clip = dict(title="Bars",startSeconds=0,endSeconds=2,framing={"mode":"center"})
            details = render(barred,meta,clip,output,Path(tmp))
            self.assertEqual(details["sourceCrop"][1],height)
            # With the bars cropped, a centre crop fills the top of the vertical frame with picture.
            pixel = subprocess.run(["ffmpeg","-v","error","-i",str(output),"-frames:v","1","-vf","crop=64:64:508:16,scale=1:1",
                                    "-f","rawvideo","-pix_fmt","gray","-"],capture_output=True,check=True).stdout
            self.assertGreater(pixel[0],40)


class SourceEndTests(unittest.TestCase):
    def test_cut_ending_at_the_container_end_is_clamped_to_the_picture(self):
        from engine.timeline import validate
        clip = dict(title="To the end",startSeconds=53.5,endSeconds=103.48)
        self.assertEqual(validate({"version":2,"clips":[dict(clip)]},103.44,15,60,0.5)[0]["endSeconds"],103.44)
        with self.assertRaisesRegex(ValueError,"exceeds source"):
            validate({"version":2,"clips":[dict(clip,endSeconds=104.2)]},103.44,15,60,0.5)
        with self.assertRaisesRegex(ValueError,"exceeds source"):
            validate({"version":2,"clips":[dict(clip)]},103.44,15,60)


class AppearanceTests(unittest.TestCase):
    def test_components_use_colour_tokens_in_both_appearances(self):
        import re
        web = Path(__file__).resolve().parents[1]/"apps"/"web"/"app"
        css = (web/"studio.css").read_text(encoding="utf-8")
        light, dark, rules = re.match(r".*?:root \{(.*?)\n\}.*?\.dark[^{]*\{(.*?)\n\}(.*)",css,re.S).groups()
        self.assertEqual(re.findall(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(",rules),[])
        names = lambda block: set(re.findall(r"(--[\w-]+):\s*#",block))
        self.assertEqual(names(dark)-names(light),set())
        # Media surfaces are deliberately the same in both appearances.
        self.assertTrue(all(name.startswith("--canvas") for name in names(light)-names(dark)))
        layout = (web/"layout.tsx").read_text(encoding="utf-8")
        self.assertIn('defaultTheme="system"',layout)
        self.assertIn("suppressHydrationWarning",layout)


@unittest.skipUnless(TestClient,"Install requirements-app.txt for Studio tests")
class StudioUsabilityTests(unittest.TestCase):
    def test_failure_messages_are_readable(self):
        self.assertIn("HTTP 400",explain({"code":400,"type":"BadRequestError"}))
        self.assertIn("temporarily unavailable",explain({"code":503,"type":"InternalServerError"}))
        self.assertIn("temporarily unavailable",explain({"code":None,"type":"APITimeoutError"}))
        self.assertIn("checks",explain({"code":None,"type":"ValueError","validation":"All candidate clips failed"}))
        self.assertNotIn("{",explain({"code":418,"type":"Odd"}))

    def test_analysis_failure_is_readable_in_project_status(self):
        # TST-012: admission reads local Gemini configuration (a key and the discovery catalogue). The test brings its
        # own placeholder key and catalogue, so it does not depend on the developer's .env or storage/ai. The engine
        # process is replaced below and no client is built, so the placeholder is never sent anywhere.
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.dict(os.environ,{"CLIPR_STUDIO_DIR":tmp,"CLIPR_STATE_DIR":str(Path(tmp)/"ai"),
                                   "GEMINI_API_KEY":"placeholder-not-a-key","CLIPR_GEMINI_FREE_PROJECT":"1"}),
            patch("engine.routing.client",side_effect=AssertionError("No provider client may be built")),
            TestClient(app) as client,
        ):
            os.environ.pop("CLIPR_ROUTER_CONFIG",None)      # the shipped engine/router.json; restored by patch.dict
            catalogue = Router()
            with closing(catalogue.db), catalogue.db:
                for number,label in enumerate(catalogue.policy["profiles"]):
                    catalogue.db.execute("INSERT INTO models VALUES(?,?,1,'[]')",(f"models/test-{number}",label))
            project = client.post("/api/projects",json={"url":"https://youtu.be/OHOpb2fS-cM","duration":60}).json()
            route = "/api/projects/"+project["id"]
            client.post(route+"/analysis",json={"consent":True}).raise_for_status()

            def reject(command, **_):
                path = Path(command[command.index("--output")+1])
                path.write_text(json.dumps({"attempts":[{"failure":{"code":400,"type":"BadRequestError"}}]}))
                return SimpleNamespace(returncode=1,poll=lambda:1)

            with patch("studio.worker.subprocess.Popen",side_effect=reject):
                execute(claim())
            failed = client.get(route).json()["jobs"][0]
            self.assertEqual(failed["state"],"failed")
            self.assertIn("Gemini rejected the analysis request (HTTP 400)",failed["detail"])
            self.assertNotIn("BadRequestError",failed["detail"])

    def test_large_loopback_upload_and_size_limit(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.dict(os.environ,{"CLIPR_STUDIO_DIR":tmp,"CLIPR_MAX_BYTES":str(16*2**20)}),
            TestClient(app) as client,
        ):
            project = client.post("/api/projects",json={"url":"https://youtu.be/OHOpb2fS-cM","duration":1}).json()
            route = "/api/projects/"+project["id"]
            source = Path(tmp)/"large.mp4"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","testsrc2=s=160x90:r=24","-t","1",
                            "-c:v","libx264",str(source)],check=True)
            # A valid free atom grows the real file beyond Next.js's usual 10 MB proxy body limit.
            with source.open("r+b") as file:
                file.seek(0,2)
                file.write(struct.pack(">I4s",12*2**20,b"free"))
                file.seek(12*2**20-9,1)
                file.write(b"\x00")
            headers = {"Origin":"http://127.0.0.1:3011"}
            with source.open("rb") as file:
                upload = client.post(route+"/assets",data={"kind":"source","rights":"true"},
                                     headers=headers,files={"file":("large.mp4",file)})
            self.assertEqual(upload.status_code,200,upload.text)
            self.assertEqual(upload.headers.get("access-control-allow-origin"),headers["Origin"])
            with patch.dict(os.environ,{"CLIPR_MAX_BYTES":str(10*2**20)}), source.open("rb") as file:
                rejected = client.post(route+"/assets",data={"kind":"source","rights":"true"},
                                       headers=headers,files={"file":("large.mp4",file)})
            self.assertEqual(rejected.status_code,422)
            self.assertIn("size limit",rejected.json()["detail"])
            stored, = (Path(tmp)/"assets"/project["id"]).glob("*.mp4")
            self.assertEqual(stored.stat().st_size,source.stat().st_size)

    def test_metadata_status_upload_origin_and_delete(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,{
                "CLIPR_STUDIO_DIR":tmp,"CLIPR_STATE_DIR":str(Path(tmp)/"ai")}), TestClient(app) as client:
            self.assertEqual(client.get("/api/youtube/metadata",params={"url":"https://example.com/x"}).status_code,422)
            answer = dict(title="A title",author_name="A channel",author_url="https://www.youtube.com/@a")
            with patch("studio.api.public_metadata",return_value=dict(videoId="OHOpb2fS-cM",title=answer["title"])) as lookup:
                found = client.get("/api/youtube/metadata",params={"url":"https://youtu.be/OHOpb2fS-cM"}).json()
            self.assertEqual((found["title"],lookup.call_args.args[0]),("A title","OHOpb2fS-cM"))

            state = client.get("/api/status").json()
            self.assertFalse(state["worker"]["active"])
            heartbeat()
            self.assertTrue(client.get("/api/status").json()["worker"]["active"])
            self.assertIn("ready",state["gemini"])

            # Uploads come straight from the Studio page on another loopback port.
            allowed = client.options("/api/projects/x/assets",headers={
                "Origin":"http://127.0.0.1:3011","Access-Control-Request-Method":"POST"})
            self.assertEqual(allowed.headers.get("access-control-allow-origin"),"http://127.0.0.1:3011")
            refused = client.options("/api/projects/x/assets",headers={
                "Origin":"http://127.0.0.1:9999","Access-Control-Request-Method":"POST"})
            self.assertNotIn("access-control-allow-origin",refused.headers)

            project = client.post("/api/projects",json={"url":"https://youtu.be/OHOpb2fS-cM","duration":3}).json()
            route = "/api/projects/"+project["id"]
            source = Path(tmp)/"source.mp4"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","testsrc2=s=320x180:r=30","-t","3",
                            "-c:v","libx264",str(source)],check=True)
            with source.open("rb") as file:
                client.post(route+"/assets",data={"kind":"source","rights":"true"},files={"file":("s.mp4",file)}).raise_for_status()
            with database() as db:
                job = enqueue(db,project["id"],"analysis",{})
            self.assertEqual(client.delete(route).status_code,409)
            client.post(f"/api/jobs/{job}/cancel").raise_for_status()
            removed = client.delete(route).json()
            self.assertGreater(removed["freedBytes"],0)
            self.assertEqual(client.get(route).status_code,404)
            self.assertFalse((Path(tmp)/"assets"/project["id"]).exists())

    def test_launcher_checks_report_missing_tools(self):
        _, _, notes = launcher.checks(build=True)
        self.assertTrue(any(note.startswith("FFmpeg") for note in notes))
        with patch("studio.__main__.shutil.which",return_value=None):
            errors, _, _ = launcher.checks()
        self.assertTrue(any("ffmpeg" in error for error in errors))
        self.assertTrue(any("Node.js" in error for error in errors))
        with patch.dict(os.environ,{"GEMINI_API_KEY":"","CLIPR_GEMINI_FREE_PROJECT":"1"}):
            ready, detail = launcher.gemini_status()
        self.assertFalse(ready)
        self.assertIn("GEMINI_API_KEY",detail)

    def test_launcher_refuses_a_python_older_than_the_pinned_packages_support(self):
        # PLT-013: numpy 2.5.5 in the macOS lock needs 3.12; google-genai 3.7.0 and yt-dlp need 3.11.
        self.assertEqual(launcher.MINIMUM_PYTHON,(3,12))
        with patch("studio.__main__.sys.version_info",(3,11,9)), patch("studio.__main__.sys.version","3.11.9 (test)"):
            errors, _, _ = launcher.checks(build=False)
        self.assertTrue(any("Python 3.12 or newer is required (found 3.11.9)" in error for error in errors))
        with patch("studio.__main__.sys.version_info",(3,12,0)):
            errors, _, _ = launcher.checks(build=False)
        self.assertFalse(any("or newer is required" in error for error in errors))

    def test_gemini_status_names_a_missing_package_instead_of_raising(self):
        # BUG-004: with no `google` package at all, find_spec("google.genai") raises instead of returning None.
        for missing in (ModuleNotFoundError("No module named 'google'"),None):
            with patch("studio.__main__.importlib.util.find_spec",side_effect=missing,return_value=None), \
                    patch.dict(os.environ,{"GEMINI_API_KEY":"placeholder","CLIPR_GEMINI_FREE_PROJECT":"1"}):
                ready, detail = launcher.gemini_status()
            self.assertFalse(ready)
            self.assertIn("google-genai is missing",detail)


if __name__=="__main__":
    unittest.main()
