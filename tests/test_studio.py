import json
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

try:
    from fastapi.testclient import TestClient
    from studio.api import app
    from studio.worker import claim, work
    from studio.store import database, defer, enqueue
except ImportError:
    TestClient = None

from engine.caption_styles import TEMPLATES, header, settings
from engine.media import caption_lines

def configured_provider():
    os.environ.update(GEMINI_API_KEY="fixture",CLIPR_GEMINI_FREE_PROJECT="1")
    from engine.routing import Router
    from types import SimpleNamespace
    router = Router()
    try:
        router.catalogue([SimpleNamespace(name="models/fixture",display_name="Gemini 3.1 Flash Lite",supported_actions=[])])
        router.record("models/fixture","json",True,{})
    finally:
        router.db.close()



class CaptionTemplateTests(unittest.TestCase):
    def test_four_templates_and_alignment(self):
        cue = {"start":0,"end":2,"text":"വാക്ക് शब्द",
               "words":[{"start":0.1,"end":0.5,"text":"വാക്ക്","timing":"audio-aligned"},
                        {"start":0.6,"end":1.2,"text":"शब्द","timing":"audio-aligned"}]}
        self.assertEqual(len(TEMPLATES),4)
        for name in TEMPLATES:
            style = settings({"template":name,"font":"Noto Sans","position":"upper"})
            self.assertIn("Noto Sans",header(style))
            events = list(caption_lines(cue,style))
            self.assertTrue(any("വാക്ക്" in event and "शब्द" in event for event in events))
            self.assertEqual(any(r"\1c" in event for event in events),name in ("karaoke","dynamic"))
        cue["words"][0]["timing"] = "estimated"
        self.assertFalse(any(r"\1c" in line for line in caption_lines(cue)))


@unittest.skipUnless(TestClient,"Install requirements-app.txt for Studio tests")
class StudioTests(unittest.TestCase):
    def test_status_tolerates_temporary_storage_files_disappearing_during_scan(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            temporary = root/"studio.sqlite3-shm"
            asset = root/"asset.txt"
            asset.write_bytes(b"123")
            with patch("studio.api.root",return_value=root), patch.object(Path,"rglob",return_value=[temporary,asset]), \
                    patch("studio.__main__.gemini_status",return_value=(False,"Fixture")), TestClient(app) as client:
                response = client.get("/api/status")
            self.assertEqual(response.status_code,200,response.text)
            self.assertEqual(response.json()["storage"]["usedBytes"],3)

    def test_quota_wait_releases_worker_and_job_becomes_due(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,{"CLIPR_STUDIO_DIR":tmp}), TestClient(app) as client:
            project = client.post("/api/projects",json={"url":"https://youtu.be/OHOpb2fS-cM","duration":60}).json()
            with database() as db:
                analysis = enqueue(db,project["id"],"analysis",{})
                defer(db,analysis,time.time()+3600,"Wait for quota")
                render = enqueue(db,project["id"],"render",{})
            self.assertEqual(claim()["id"],render)
            self.assertIsNone(claim())
            jobs = client.get("/api/projects/"+project["id"]).json()["jobs"]
            waiting = next(job for job in jobs if job["id"]==analysis)
            self.assertEqual(waiting["stage"],"waiting-for-quota")
            self.assertGreater(waiting["retryAt"],time.time())
            with database() as db:
                defer(db,analysis,time.time()-1,"Quota window open")
            self.assertEqual(claim()["id"],analysis)

    def test_review_cancel_retry_and_real_render(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,{
            "CLIPR_STUDIO_DIR":tmp,"CLIPR_STATE_DIR":str(Path(tmp)/"ai")}), TestClient(app) as client:
            video_id = "OHOpb2fS-cM"
            payload = dict(url="https://youtu.be/"+video_id,duration=3,config={"caption":"dynamic"})
            self.assertEqual(client.post("/api/projects",json=payload,headers={"Origin":"https://outside.example"}).status_code,403)
            project = client.post("/api/projects",json=payload).json()
            route = "/api/projects/"+project["id"]
            candidate = dict(title="Studio render check",startSeconds=0.5,endSeconds=2,
                             editorialScore=82,rationale="Fixture candidate",
                             editingRecommendation={"layout":"full-frame"})
            self.assertEqual(client.post(route+"/candidates",json=dict(videoId=video_id,clips=[candidate])).status_code,200)
            clip = client.get(route).json()["clips"][0]
            # UIX-033: new clips start on Automatic layout; the planner's suggestion stays in the candidate only.
            self.assertEqual(clip["timeline"]["framing"],{"mode":"auto"})
            self.assertEqual(clip["candidate"]["editingRecommendation"],{"layout":"full-frame"})
            # UIX-032: new clips carry when and with which revision they were built.
            self.assertRegex(clip["candidate"]["recordedAt"],r"^\d{4}-\d\d-\d\dT")
            self.assertIn("engineRevision",clip["candidate"])
            # AUD-003: a new project normalises its clips. One saved before the setting, or set to original, does not.
            self.assertEqual((project["config"]["audio"],clip["timeline"]["normaliseAudio"]),("normalised",True))
            for config in ({"audio":"original"},None):
                other = client.post("/api/projects",json=dict(payload,config=config or {})).json()
                if config is None:
                    with database() as db:
                        saved = json.loads(db.execute("SELECT config FROM projects WHERE id=?",(other["id"],)).fetchone()[0])
                        saved.pop("audio")
                        db.execute("UPDATE projects SET config=? WHERE id=?",(json.dumps(saved),other["id"]))
                client.post(f"/api/projects/{other['id']}/candidates",json=dict(videoId=video_id,clips=[candidate],stories=[dict(
                    title="Two cuts",segments=[dict(id="a",sourceVideoId=video_id,startSeconds=0.2,endSeconds=1),
                                               dict(id="b",sourceVideoId=video_id,startSeconds=1.5,endSeconds=2.5)])]))
                made = client.get("/api/projects/"+other["id"]).json()["clips"]
                self.assertEqual(len(made),2)
                story = next(item for item in made if "segments" in item["timeline"])
                self.assertEqual([part["framing"] for part in story["timeline"]["segments"]],[{"mode":"auto"}]*2)
                self.assertFalse(any("normaliseAudio" in part for item in made for part in [item["timeline"],*item["timeline"].get("segments",[])]))
            self.assertEqual(client.post("/api/projects",json=dict(payload,config={"audio":"loud"})).status_code,422)
            clip_route = "/api/clips/"+clip["id"]
            self.assertEqual(client.post(clip_route+"/render",json={"consent":True}).status_code,409)
            source = Path(tmp)/"test.mp4"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","testsrc2=s=320x180:r=30",
                            "-f","lavfi","-i","sine=frequency=420","-t","3","-c:v","libx264","-c:a","aac",str(source)],check=True)
            with source.open("rb") as file:
                upload = client.post(route+"/assets",data={"kind":"source","rights":"true"},files={"file":("test.mp4",file)})
            self.assertEqual(upload.status_code,200,upload.text)
            self.assertEqual(client.post(route+"/assets",data={"kind":"subtitles","rights":"true"},
                                        files={"file":("test.srt","1\n00:00:00,537 --> 00:00:01,649\nTest caption\n\n"
                                                       "2\n00:00:01,648 --> 00:00:02,003\nNext sentence\n")}).status_code,200)
            edit = dict(clip["timeline"],framing={"mode":"split","left":0.22,"right":0.78},normaliseAudio=True)
            patch_body = dict(decision="approved",revision=clip["revision"],timeline=edit)
            self.assertEqual(client.patch(clip_route,json=patch_body).status_code,200)
            self.assertEqual(client.patch(clip_route,json=patch_body).status_code,409)
            job = client.post(clip_route+"/render",json={"consent":True}).json()["job"]
            self.assertEqual(client.post("/api/jobs/"+job+"/cancel").status_code,200)
            retry = client.post("/api/jobs/"+job+"/retry").json()["job"]
            work(once=True)
            summary = client.get(route).json()
            self.assertEqual(summary["jobs"][0]["state"],"completed",summary["jobs"][0])
            rendered = summary["clips"][0]
            self.assertEqual(rendered["mediaVersion"],retry)
            first_cue, = rendered["generatedCaptions"]
            self.assertAlmostEqual(first_cue["start"],0.037)
            self.assertAlmostEqual(first_cue["end"],1.148)
            self.assertEqual(first_cue["sourceEnd"],1.649)
            same_revision_job = client.post(clip_route+"/render",json={"consent":True}).json()["job"]
            work(once=True)
            summary = client.get(route).json()
            self.assertEqual(summary["clips"][0]["revision"],rendered["revision"])
            self.assertEqual(summary["clips"][0]["mediaVersion"],same_revision_job)
            self.assertIn("rendering-media",client.get("/api/jobs/"+retry+"/events").text)
            media = client.get(clip_route+"/media",headers={"Range":"bytes=0-31"})
            self.assertEqual(media.status_code,206)
            self.assertEqual(media.headers["cache-control"],"no-store")
            self.assertIn(b"ftyp",media.content)
            self.assertEqual(client.get(route+"/cache").json()["entries"],0)
            story = client.post(route+"/story-map",json=summary["clips"][0]["timeline"]).json()
            first = story["segments"][0]
            first["captions"] = [{"start":.6,"end":1.0,"text":"Corrected caption"}]
            second = dict(first,id="second",startSeconds=2,endSeconds=3,captionsEnabled=False,
                          framing={"mode":"full-frame"})
            story["segments"] = [second,first]
            mapped = client.post(route+"/story-map",json=story)
            self.assertEqual(mapped.status_code,200,mapped.text)
            self.assertEqual(mapped.json()["mapping"]["segments"][1]["outputStartSeconds"],1)
            updated = client.patch(clip_route,json=dict(decision="approved",revision=summary["clips"][0]["revision"],timeline=story))
            self.assertEqual(updated.status_code,200,updated.text)
            self.assertEqual(client.get(route+"/source",headers={"Range":"bytes=0-31"}).status_code,206)
            story_job = client.post(clip_route+"/render",json={"consent":True}).json()["job"]
            self.assertEqual(claim()["id"],story_job)
            work(once=True)
            self.assertEqual(client.get(route).json()["jobs"][0]["state"],"failed")
            self.assertEqual(client.get(clip_route+"/media").status_code,404)
            resumed = client.post("/api/jobs/"+story_job+"/retry")
            self.assertEqual(resumed.status_code,202,resumed.text)
            work(once=True)
            exported = client.get(route).json()
            self.assertEqual(exported["jobs"][0]["state"],"completed",exported["jobs"][0])
            self.assertEqual(exported["clips"][0]["timeline"]["segments"][1]["captions"],first["captions"])
            self.assertEqual(client.get(clip_route+"/media",headers={"Range":"bytes=0-31"}).status_code,206)
            self.assertEqual(client.get(route+"/cache").json()["entries"],0)


@unittest.skipUnless(TestClient,"Install requirements-app.txt for Studio tests")
class TranscriptHighlightJobTests(unittest.TestCase):
    """The opt-in transcript route in the Studio worker. Saved answers stand in for the model."""

    def test_external_consent_and_local_transcript(self):
        from studio.external_processing import LOCAL_ONLY_VIDEO

        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,{
            "CLIPR_STUDIO_DIR":str(Path(tmp)/"studio"),"CLIPR_STATE_DIR":str(Path(tmp)/"ai"),
            "CLIPR_STUDIO_HIGHLIGHT_ANSWERS":"","GEMINI_API_KEY":"",
        }), TestClient(app) as client:
            configured_provider()
            confirmed = {"consent":True,"externalProcessing":True}
            cue = "1\n00:00:01,000 --> 00:00:04,000\nA sample transcript.\n"
            for video in ("OHOpb2fS-cM",LOCAL_ONLY_VIDEO):
                project = client.post("/api/projects",json={"url":f"https://youtu.be/{video}","duration":200}).json()
                route = "/api/projects/"+project["id"]
                def attach():
                    return client.post(route+"/assets",data={"kind":"subtitles","rights":"true"},
                                       files={"file":("test.srt",cue)})
                self.assertEqual(attach().status_code,200)
                self.assertEqual(client.post(route+"/transcript-highlights",json={"consent":True}).status_code,403)
                self.assertEqual(client.get(route).json()["jobs"],[])
                if video==LOCAL_ONLY_VIDEO:
                    self.assertEqual(client.post(route+"/analysis",json={"consent":True}).status_code,403)
                    self.assertEqual(client.post(route+"/transcript-highlights",json=confirmed).status_code,403)
                    self.assertFalse(client.get(route).json()["externalAnalysisAllowed"])
                else:
                    response = client.post(route+"/transcript-highlights",json=confirmed)
                    self.assertEqual(response.status_code,202)
                    job = "/api/jobs/"+response.json()["job"]
                    self.assertEqual(client.post(job+"/cancel").status_code,200)
                    self.assertEqual(attach().status_code,200)
                    self.assertEqual(client.post(job+"/retry").status_code,409)
                response = client.post(route+"/transcript-highlights",json={"consent":True,"localOnly":True})
                self.assertEqual(response.status_code,202)
                work(once=True)
                detail = client.get(route).json()
                self.assertTrue(detail["hasTranscript"])
                events = client.get("/api/jobs/"+response.json()["job"]+"/events").text
                self.assertIn("Local transcript ready.",events)
                self.assertNotIn("finding-highlights",events)
                self.assertEqual(detail["clips"],[])
                self.assertIn("attachment",client.get(route+"/transcript").headers["content-disposition"])
                self.assertEqual(attach().status_code,200)
                self.assertFalse(client.get(route).json()["hasTranscript"])
                self.assertEqual(client.get(route+"/transcript").status_code,409)

    def test_worker_blocks_known_restricted_file_before_provider(self):
        from studio.external_processing import LOCAL_ONLY_MEDIA, LOCAL_ONLY_REASON

        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,{
            "CLIPR_STUDIO_DIR":str(Path(tmp)/"studio"),"CLIPR_STATE_DIR":str(Path(tmp)/"ai"),
            "CLIPR_STUDIO_HIGHLIGHT_ANSWERS":"",
        }), TestClient(app) as client:
            project = client.post("/api/projects",json={"url":"https://youtu.be/OHOpb2fS-cM","duration":200}).json()
            route = "/api/projects/"+project["id"]
            cue = "1\n00:00:01,000 --> 00:00:04,000\nA sample transcript.\n"
            self.assertEqual(client.post(route+"/assets",data={"kind":"subtitles","rights":"true"},
                                         files={"file":("test.srt",cue)}).status_code,200)
            configured_provider()
            job = client.post(route+"/transcript-highlights",json={"consent":True,"externalProcessing":True})
            self.assertEqual(job.status_code,202)

            def recogniser(key, command, *_):
                self.assertEqual(command[3],"transcript")
                Path(command[command.index("--output")+1]).write_text(json.dumps({
                    "source":{"sha256":next(iter(LOCAL_ONLY_MEDIA))},"coverage":{"unread":[]},
                }),encoding="utf-8")
                return 0

            with patch("studio.worker.supervise",side_effect=recogniser) as supervise:
                work(once=True)
            self.assertEqual(supervise.call_count,1)
            status = client.get(route).json()["jobs"][0]
            self.assertEqual((status["state"],status["detail"]),("failed",LOCAL_ONLY_REASON))

    def test_job_builds_transcript_recommends_and_resumes(self):
        import json
        stamp = lambda t: f"00:{int(t)//60:02d}:{int(t)%60:02d},{int(t*1000)%1000:03d}"
        cues = "".join(f"{n+1}\n{stamp(n*5)} --> {stamp(n*5+4.5)}\nSentence number {n} ends here.\n\n" for n in range(40))
        answers = {"0":{"highlights":[
            dict(startRow="r00002",endRow="r00006",title="First moment",reason="Saved answer",topic="one",score=80),
            dict(startRow="r00020",endRow="r00025",title="Second moment",reason="Saved answer",topic="two",score=70),
            dict(startRow="r00030",endRow="r99999",title="No such row",reason="Saved answer",topic="three",score=99)]}}
        with tempfile.TemporaryDirectory() as tmp:
            saved = Path(tmp)/"answers.json"
            saved.write_text(json.dumps(answers),encoding="utf-8")
            with patch.dict(os.environ,{"CLIPR_STUDIO_DIR":str(Path(tmp)/"studio"),"CLIPR_STATE_DIR":str(Path(tmp)/"ai"),
                                        "CLIPR_STUDIO_HIGHLIGHT_ANSWERS":str(saved)}), TestClient(app) as client:
                project = client.post("/api/projects",json=dict(url="https://youtu.be/OHOpb2fS-cM",duration=200,config={"count":2})).json()
                route = "/api/projects/"+project["id"]
                self.assertEqual(client.post(route+"/transcript-highlights",json={"consent":True}).status_code,409)
                self.assertEqual(client.post(route+"/assets",data={"kind":"subtitles","rights":"true"},
                                             files={"file":("talk.srt",cues)}).status_code,200)
                first = client.post(route+"/transcript-highlights",json={"consent":True})
                self.assertEqual(first.status_code,202,first.text)
                self.assertEqual(client.post(route+"/transcript-highlights",json={"consent":True}).status_code,409)
                # A worker that died mid-job: the job continues instead of failing.
                with database() as db:
                    db.execute("UPDATE jobs SET state='running',stage='building-transcript' WHERE id=?",(first.json()["job"],))
                work(once=True)
                summary = client.get(route).json()
                job = summary["jobs"][0]
                self.assertEqual(job["state"],"completed",job)
                self.assertIn("2 of 2 recommended",job["detail"])
                stages = client.get("/api/jobs/"+job["id"]+"/events").text
                for stage in ("queued","building-transcript","finding-highlights","completed"):
                    self.assertIn(stage,stages)
                self.assertIn("Continuing after a worker restart",stages)
                clips = summary["clips"]
                self.assertEqual([clip["candidate"]["title"] for clip in clips],["First moment","Second moment"])
                self.assertEqual(clips[0]["candidate"]["transcriptGrounding"]["startRow"],"r00002")
                self.assertEqual(clips[0]["decision"],"pending")
                self.assertTrue(15<=clips[0]["timeline"]["endSeconds"]-clips[0]["timeline"]["startSeconds"]<=60)
                # The recommendation is an ordinary candidate: it can be edited and approved.
                edit = dict(clips[0]["timeline"],endSeconds=clips[0]["timeline"]["endSeconds"]-1)
                self.assertEqual(client.patch("/api/clips/"+clips[0]["id"],json=dict(decision="approved",revision=clips[0]["revision"],
                                                                                    timeline=edit)).status_code,200)
                # A second job reuses the stored transcript and answers and adds no duplicate candidate.
                again = client.post(route+"/transcript-highlights",json={"consent":True}).json()["job"]
                work(once=True)
                summary = client.get(route).json()
                self.assertEqual(summary["jobs"][0]["state"],"completed",summary["jobs"][0])
                self.assertIn("1 reused",summary["jobs"][0]["detail"])
                self.assertEqual(len(summary["clips"]),2)
                # A queued job can be cancelled, and the usual analysis route is still there.
                third = client.post(route+"/transcript-highlights",json={"consent":True}).json()["job"]
                self.assertEqual(client.post("/api/jobs/"+third+"/cancel").status_code,200)
                self.assertEqual(client.get(route).json()["jobs"][0]["state"],"cancelled")
                configured_provider()
                self.assertEqual(client.post(route+"/analysis",json={"consent":True}).status_code,202)

    def test_a_failed_part_is_named_left_alone_and_sent_again_only_when_the_owner_asks(self):
        """LFA-013 in Studio. Saved answers and a simulated provider failure stand in for the model."""
        import json
        stamp = lambda t: f"{int(t)//3600:02d}:{int(t)%3600//60:02d}:{int(t)%60:02d},000"
        cues = "".join(f"{n+1}\n{stamp(n*5)} --> {stamp(n*5+4)}\nSentence number {n} of the talk ends here.\n\n" for n in range(700))
        pick = lambda row, title, score: dict(startRow=f"r{row:05d}",endRow=f"r{row+4:05d}",title=title,reason="Saved answer",topic=title.lower(),score=score)
        good = {"0":{"highlights":[pick(10,"Opening idea",80)]},"1":{"highlights":[pick(400,"Middle idea",90)]},"2":{"highlights":[pick(690,"Closing idea",70)]}}
        failing = dict(good,**{"1":{"error":"Provider request failed (503)"}})
        with tempfile.TemporaryDirectory() as tmp:
            saved = Path(tmp)/"answers.json"
            with patch.dict(os.environ,{"CLIPR_STUDIO_DIR":str(Path(tmp)/"studio"),"CLIPR_STATE_DIR":str(Path(tmp)/"ai"),
                                        "CLIPR_STUDIO_HIGHLIGHT_ANSWERS":str(saved)}), TestClient(app) as client:
                project = client.post("/api/projects",json=dict(url="https://youtu.be/OHOpb2fS-cM",duration=3600,config={"count":3})).json()
                route = "/api/projects/"+project["id"]
                self.assertEqual(client.post(route+"/assets",data={"kind":"subtitles","rights":"true"},files={"file":("talk.srt",cues)}).status_code,200)
                def run(start):
                    job = start()
                    self.assertEqual(job.status_code,202,job.text)
                    work(once=True)
                    listed = next(item for item in client.get(route).json()["jobs"] if item["id"]==job.json()["job"])
                    found = json.loads((Path(tmp)/"studio"/"jobs"/listed["id"]/"highlights.json").read_text(encoding="utf-8"))
                    return listed, found
                fresh = lambda: client.post(route+"/transcript-highlights",json={"consent":True})
                saved.write_text(json.dumps(failing),encoding="utf-8")
                job, found = run(fresh)
                self.assertEqual(job["state"],"completed",job)
                self.assertEqual([window["state"] for window in found["windows"]],["read","failed","read"])
                self.assertRegex(job["detail"],r"some parts could not be read: 2 \(0:\d\d:\d\d to 0:\d\d:\d\d\)")
                self.assertEqual(len(client.get(route).json()["clips"]),2)
                job, found = run(fresh)                                   # the one further attempt, which fails as well
                self.assertEqual([window["state"] for window in found["windows"]],["reused","failed","reused"])
                saved.write_text(json.dumps(good),encoding="utf-8")       # the provider is well again
                job, found = run(fresh)                                   # but nobody has asked: the part stays unread
                self.assertEqual([window["state"] for window in found["windows"]],["reused","abandoned","reused"])
                self.assertEqual(found["requests"]["made"],0)
                self.assertIn("could not be read",job["detail"])
                unread = job["id"]
                job, found = run(lambda: client.post("/api/jobs/"+unread+"/retry",json={"failedParts":"retry"}))
                self.assertEqual([window["state"] for window in found["windows"]],["reused","read","reused"])
                self.assertEqual((found["requests"]["made"],found["requests"]["retried"],found["complete"]),(1,1,True))
                self.assertNotIn("could not be read",job["detail"])
                self.assertEqual(sorted(clip["candidate"]["title"] for clip in client.get(route).json()["clips"]),["Closing idea","Middle idea","Opening idea"])
                self.assertTrue((Path(tmp)/"studio"/"jobs"/job["id"]/"retry-highlights.granted").is_file())
                # A complete job has nothing to retry, and the grant is spent when the same job is run again.
                self.assertEqual(client.post("/api/jobs/"+job["id"]+"/retry",json={"failedParts":"retry"}).status_code,409)
                from studio.worker import run_transcript_highlights
                with database() as db:
                    row = dict(db.execute("SELECT * FROM jobs WHERE id=?",(job["id"],)).fetchone())
                with patch("studio.worker.supervise",side_effect=lambda key,command,*rest: self.assertNotIn("--retry-failed",command) or 4):
                    run_transcript_highlights(row)

    def test_a_running_stage_is_stopped_on_cancel_and_reports_progress(self):
        import sys
        import threading
        from studio.worker import supervise
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,{"CLIPR_STUDIO_DIR":str(Path(tmp)/"studio"),
                                                                             "CLIPR_STATE_DIR":str(Path(tmp)/"ai")}), TestClient(app) as client:
            project = client.post("/api/projects",json=dict(url="https://youtu.be/OHOpb2fS-cM",duration=200)).json()
            with database() as db:
                job = enqueue(db,project["id"],"transcript-highlights",{})
            self.assertEqual(claim()["id"],job)
            threading.Timer(1.5,lambda: client.post("/api/jobs/"+job+"/cancel")).start()
            started = time.monotonic()
            code = supervise(job,[sys.executable,"-c","import time; time.sleep(60)"],Path(tmp)/"stage.log","building-transcript",
                             lambda: "Transcript: 1 of 3 parts done")
            self.assertIsNone(code)
            self.assertLess(time.monotonic()-started,20)
            events = client.get("/api/projects/"+project["id"]).json()["jobs"][0]
            self.assertEqual(events["state"],"cancelling")
            with database() as db:
                details = [row["detail"] for row in db.execute("SELECT detail FROM events WHERE job=?",(job,))]
            self.assertIn("Transcript: 1 of 3 parts done",details)

    def test_a_project_says_where_export_captions_will_come_from(self):
        from studio.store import speech_model
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,{"CLIPR_STUDIO_DIR":str(Path(tmp)/"studio"),
                                                                             "CLIPR_STATE_DIR":str(Path(tmp)/"ai")}), TestClient(app) as client:
            os.environ.pop("CLIPR_STUDIO_WHISPER_MODEL",None)
            # The machine's .env may opt in to Sherpa; this test is about the Whisper default only.
            os.environ.pop("CLIPR_STUDIO_SHERPA_MODEL",None)
            english = client.post("/api/projects",json=dict(url="https://youtu.be/OHOpb2fS-cM",duration=200)).json()
            route = "/api/projects/"+english["id"]
            found = client.get(route).json()["captions"]
            self.assertEqual(found["source"],"none")
            self.assertIn("no captions",found["note"])
            # The installed model is the default for English only: it writes no usable Malayalam.
            model = Path(tmp)/"models"/"faster-whisper-small"
            model.mkdir(parents=True)
            (model/"model.bin").write_bytes(b"0")
            self.assertEqual(client.get(route).json()["captions"]["source"],"local-speech")
            self.assertEqual(Path(speech_model("en-US")).resolve(),model.resolve())
            self.assertIsNone(speech_model("ml"))
            malayalam = client.post("/api/projects",json=dict(url="https://youtu.be/OHOpb2fS-cM",duration=200,config={"language":"ml"})).json()
            self.assertEqual(client.get("/api/projects/"+malayalam["id"]).json()["captions"]["source"],"none")
            with patch.dict(os.environ,{"CLIPR_STUDIO_WHISPER_MODEL":str(model)}):
                self.assertEqual(speech_model("ml"),str(model))
            self.assertEqual(client.post(route+"/assets",data={"kind":"subtitles","rights":"true"},
                                         files={"file":("talk.srt","1\n00:00:00,500 --> 00:00:02,000\nA line.\n")}).status_code,200)
            self.assertEqual(client.get(route).json()["captions"]["source"],"subtitle-file")

