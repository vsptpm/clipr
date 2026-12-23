"""Publishing Package through Studio's API and worker (PUB-001…PUB-006): storage, the owner's edits, stale text,
filenames, thumbnails and the package. No provider is reached: answers come from a saved file."""
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

SPOKEN = "The river rises every monsoon and the village moves uphill"
MALAYALAM = "\u0d2e\u0d34\u0d15\u0d4d\u0d15\u0d3e\u0d32\u0d24\u0d4d\u0d24\u0d4d \u0d2a\u0d41\u0d34 \u0d15\u0d30\u0d15\u0d35\u0d3f\u0d2f\u0d41\u0d02"


def answer(first="Why the village moves uphill", support="village moves uphill"):
    return dict(titles=[dict(text=first,support=support),dict(text="The river that rises every monsoon",support="river rises every monsoon"),
                        dict(text="A village and its river",support="the village")],
                description="The river rises every monsoon, so the village moves uphill.",hashtags=["#river","#monsoon"],
                tags=["river","monsoon","village"],keywords=["village moves uphill"],pinnedComment="Would you move uphill every monsoon?",
                thumbnailHeadlines=[dict(text="The river rises",support="river rises"),dict(text="Moving uphill",support="moves uphill"),
                                    dict(text="Every monsoon",support="every monsoon")])


class PublishingStudio(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)   # Windows keeps the worker's database open (TST-013)
        base = Path(self.folder.name)
        self.answers = base/"answers.json"
        self.answers.write_text(json.dumps(dict(en=answer(),mixed=answer(),ml=dict(answer(),titles=[
            dict(text=MALAYALAM,support=MALAYALAM)]*1+[dict(text=MALAYALAM+" 2",support=MALAYALAM),dict(text=MALAYALAM+" 3",support=MALAYALAM)]))),
            encoding="utf-8")
        self.env = patch.dict(os.environ,{"CLIPR_STUDIO_DIR":str(base/"studio"),"CLIPR_STATE_DIR":str(base/"ai"),"GEMINI_API_KEY":"",
                                          "CLIPR_STUDIO_PUBLISHING_ANSWERS":str(self.answers),"CLIPR_EXPORT_DIR":str(base/"exports")})
        self.env.start()
        from studio.api import app
        from studio.store import database, root
        self.app, self.database, self.root = app, database, root
        self.client = TestClient(app).__enter__()
        self.project = self.client.post("/api/projects",json=dict(url="",title="River film",duration=60,config={"count":3})).json()["id"]
        self.clip("c1","Village by the river",SPOKEN)

    def tearDown(self):
        self.client.__exit__(None,None,None)
        self.env.stop()
        self.folder.cleanup()

    def clip(self, key, title, text, start=5, end=15):
        edit = dict(title=title,startSeconds=start,endSeconds=end,captions=[dict(start=0,end=4,text=text)] if text else [])
        with self.database() as db:
            db.execute("INSERT INTO clips(id,project,candidate,edit,decision,revision,media) VALUES(?,?,?,?,'approved',1,NULL)",
                       (key,self.project,json.dumps(dict(title=title)),json.dumps(edit)))

    def export(self, key="c1", real=False):
        target = self.root()/"jobs"/("job-"+key)/"run-1"/"clip-01.mp4"
        target.parent.mkdir(parents=True,exist_ok=True)
        if real:
            subprocess.run(["ffmpeg","-nostdin","-v","error","-y","-f","lavfi","-i","testsrc2=s=270x480:r=30","-t","3","-c:v","libx264",
                            "-pix_fmt","yuv420p",str(target)],check=True)
        else:
            target.write_bytes(b"not really an mp4 "+key.encode())
        with self.database() as db:
            edit = json.loads(db.execute("SELECT edit FROM clips WHERE id=?",(key,)).fetchone()[0])
            db.execute("UPDATE clips SET media=? WHERE id=?",(f"job-{key}/run-1/clip-01.mp4",key))
        target.with_name("timeline.json").write_text(json.dumps(dict(clips=[edit])),encoding="utf-8")
        return target

    def state(self, key="c1"):
        reply = self.client.get(f"/api/clips/{key}/publishing")
        self.assertEqual(reply.status_code,200,reply.text)
        return reply.json()

    def generate(self, key="c1", expect="completed", **body):
        from studio.worker import work
        reply = self.client.post(f"/api/clips/{key}/publishing/generate",json=dict(consent=True,**body))
        self.assertEqual(reply.status_code,202,reply.text)
        work(once=True)
        state = self.state(key)
        self.assertEqual(state["job"]["state"],expect,state["job"])
        return state

    def provider_calls(self):
        from engine.routing import Router
        router = Router()
        try:
            return router.db.execute("SELECT COUNT(*) FROM calls").fetchone()[0]
        finally:
            router.db.close()

    # ------------------------------------------------------------------------------------------------- brand profiles
    def test_brand_profile_starts_as_second_cut_studio_and_is_only_configuration(self):
        brands = self.client.get("/api/publishing/brands").json()["brands"]
        self.assertEqual([(b["id"],b["name"],b["isDefault"]) for b in brands],[("second-cut-studio","Second Cut Studio",True)])
        changed = dict(name="My channel",channelName="My channel",defaultLanguage="en",defaultHashtags=["#mine"," "],
                       descriptionFooter="Subscribe for more.",attributionFormat="From {title}",isDefault=True,
                       thumbnail=dict(textColour="#00FF00",position="top"))
        saved = self.client.put("/api/publishing/brands/second-cut-studio",json=changed).json()
        self.assertEqual((saved["name"],saved["defaultHashtags"],saved["thumbnail"]["position"]),("My channel",["#mine"],"top"))
        self.assertEqual(self.client.put("/api/publishing/brands/second-cut-studio",json=dict(changed,thumbnail=dict(textColour="red"))).status_code,422)
        other = self.client.post("/api/publishing/brands",json=dict(name="Second",isDefault=True)).json()
        flags = {b["id"]:b["isDefault"] for b in self.client.get("/api/publishing/brands").json()["brands"]}
        self.assertEqual(flags,{"second-cut-studio":False,other["id"]:True})
        for key in flags:
            self.assertEqual(self.client.delete("/api/publishing/brands/"+key).status_code,200)
        # Deleting the starting profile is respected: it is not written again.
        self.assertEqual(self.client.get("/api/publishing/brands").json()["brands"],[])
        self.assertEqual(self.state()["brandProfile"]["id"],"")

    def test_logo_must_be_a_small_png(self):
        self.client.get("/api/publishing/brands")
        route = "/api/publishing/brands/second-cut-studio/logo"
        self.assertEqual(self.client.post(route,files={"file":("logo.png",b"GIF89a")}).status_code,422)
        self.assertEqual(self.client.post(route,files={"file":("logo.png",b"\x89PNG\r\n\x1a\n"+b"0"*32)}).status_code,200)
        self.assertTrue(self.client.get("/api/publishing/brands").json()["brands"][0]["hasLogo"])
        self.assertEqual(self.client.delete(route).json(),{"hasLogo":False})

    # ----------------------------------------------------------------------------------------- generation and storage
    def test_generation_needs_consent_and_words_to_write_from(self):
        self.assertEqual(self.client.post("/api/clips/c1/publishing/generate",json={}).status_code,422)
        self.clip("silent","No words","")
        state = self.state("silent")
        self.assertFalse(state["canGenerate"]["ok"])
        self.assertIn("nothing to write from",state["canGenerate"]["reason"])
        self.assertEqual(self.client.post("/api/clips/silent/publishing/generate",json=dict(consent=True)).status_code,409)

    def test_generated_text_is_stored_and_survives_a_restart(self):
        state = self.generate(language="en")
        fields = state["package"]["fields"]
        self.assertEqual(fields["titles"][0],"Why the village moves uphill")
        self.assertIn("#shorts",fields["hashtags"])                     # the brand's default hashtag
        self.assertEqual(state["package"]["generated"]["revision"],1)
        self.assertFalse(state["stale"]["metadata"])
        self.assertEqual(self.provider_calls(),0)
        self.client.__exit__(None,None,None)                            # a new application over the same folder
        self.client = TestClient(self.app).__enter__()
        self.assertEqual(self.state()["package"]["fields"],fields)

    def test_malayalam_is_requested_and_kept_as_written(self):
        state = self.generate(language="ml")
        self.assertEqual(state["package"]["language"],"ml")
        self.assertEqual(state["package"]["fields"]["titles"][0],MALAYALAM)

    def test_owner_edits_are_kept_unless_replacement_is_asked_for(self):
        self.generate(language="en")
        titles = ["My own title","The river that rises every monsoon","A village and its river"]
        saved = self.client.put("/api/clips/c1/publishing",json=dict(fields=dict(titles=titles,description="Mine."),selectedTitle=0)).json()
        self.assertEqual(sorted(saved["package"]["edited"]),["description","titles"])
        # Saving the same text again does not mark anything new as edited.
        again = self.client.put("/api/clips/c1/publishing",json=dict(fields=dict(pinnedComment=saved["package"]["fields"]["pinnedComment"]))).json()
        self.assertEqual(sorted(again["package"]["edited"]),["description","titles"])
        self.answers.write_text(json.dumps(dict(en=answer("A newer title about the village","the village"))),encoding="utf-8")
        with self.database() as db:                                     # a new revision so the saved answer is not reused
            db.execute("UPDATE clips SET revision=2 WHERE id='c1'")
        kept = self.generate(language="en")
        self.assertEqual((kept["package"]["fields"]["titles"],kept["package"]["fields"]["description"]),(titles,"Mine."))
        self.assertEqual(sorted(kept["package"]["generated"]["kept"]),["description","titles"])
        self.assertIn("kept your edits",kept["job"]["detail"])
        replaced = self.generate(language="en",replaceEdited=True)
        self.assertEqual(replaced["package"]["fields"]["titles"][0],"A newer title about the village")
        self.assertEqual(replaced["package"]["edited"],[])

    def test_same_edit_language_and_brand_reuses_the_saved_text(self):
        first = self.generate(language="en")
        self.assertFalse(first["package"]["generated"]["cacheHit"])
        self.answers.write_text("this is not an answer",encoding="utf-8")       # would fail if it were read again
        second = self.generate(language="en")
        self.assertTrue(second["package"]["generated"]["cacheHit"])
        self.assertIn("no request",second["job"]["detail"])

    def test_failed_generation_says_why_and_a_retry_works(self):
        good = self.answers.read_text(encoding="utf-8")
        self.answers.write_text(json.dumps(dict(en=dict(titles=[]))),encoding="utf-8")
        failed = self.generate(language="en",expect="failed")
        self.assertTrue(failed["job"]["detail"])
        self.assertNotIn("Worker error",failed["job"]["detail"])
        self.assertIsNone(failed["package"]["generated"])
        self.answers.write_text(good,encoding="utf-8")
        self.assertEqual(self.generate(language="en")["package"]["fields"]["titles"][0],"Why the village moves uphill")

    def test_text_goes_stale_when_the_kept_part_changes_and_nothing_is_lost(self):
        self.generate(language="en")
        self.client.put("/api/clips/c1/publishing",json=dict(fields=dict(description="Mine.")))
        with self.database() as db:                                     # a layout-only edit: same words, new revision
            edit = json.loads(db.execute("SELECT edit FROM clips WHERE id='c1'").fetchone()[0])
            db.execute("UPDATE clips SET edit=?,revision=2 WHERE id='c1'",(json.dumps(dict(edit,framing={"mode":"fit"})),))
        self.assertFalse(self.state()["stale"]["metadata"])
        with self.database() as db:                                     # the cut now keeps a different part
            db.execute("UPDATE clips SET edit=?,revision=3 WHERE id='c1'",(json.dumps(dict(edit,startSeconds=6,captions=[
                dict(start=0,end=3,text="the village moves uphill")])),))
        state = self.state()
        self.assertTrue(state["stale"]["metadata"])
        self.assertIn("changed after this text was written",state["stale"]["reason"])
        self.assertEqual(state["package"]["fields"]["description"],"Mine.")

    def test_limits_of_the_platform_are_enforced_on_saved_text(self):
        titles = ["x"*101,"b","c"]
        self.assertEqual(self.client.put("/api/clips/c1/publishing",json=dict(fields=dict(titles=titles))).status_code,422)
        self.assertEqual(self.client.put("/api/clips/c1/publishing",json=dict(fields=dict(tags=["t"*300,"u"*300]))).status_code,422)
        self.assertEqual(self.client.put("/api/clips/c1/publishing",json=dict(fields=dict(titles=["a","b"]))).status_code,422)

    def test_a_read_that_overlaps_the_worker_never_shows_a_completed_job_without_its_text(self):
        # PUB-009: the status read takes the package and the job in separate snapshots, with a probe of the export
        # between them. A reply that says "completed" beside the text from before it stops the page from polling.
        from studio import publishing
        from studio.worker import close_reader, work
        self.assertEqual(self.client.post("/api/clips/c1/publishing/generate",json=dict(consent=True,language="en")).status_code,202)
        real, ran = publishing.context, []
        def racing(*args, **kwargs):
            if not ran:
                ran.append(1)
                work(once=True)                                         # the worker finishes while this read is half done
                close_reader()      # this runs on the request's thread: do not leave the worker's connection bound to it
            return real(*args, **kwargs)
        with patch.object(publishing,"context",racing):
            state = self.state()
        self.assertEqual(ran,[1])
        self.assertFalse(state["job"]["state"]=="completed" and not state["package"]["generated"],state["job"])
        after = self.state()
        self.assertEqual(after["job"]["state"],"completed")
        self.assertTrue(after["package"]["generated"])

    def test_publishing_never_changes_the_clip_or_its_export(self):
        video = self.export()
        with self.database() as db:
            before = tuple(db.execute("SELECT edit,revision,media,decision FROM clips WHERE id='c1'").fetchone())
        digest = hashlib.sha256(video.read_bytes()).hexdigest()
        self.generate(language="en")
        self.client.put("/api/clips/c1/publishing",json=dict(filename="A new name",fields=dict(description="Mine.")))
        self.assertEqual(self.client.post("/api/clips/c1/publishing/package",json=dict(format="zip")).status_code,200)
        with self.database() as db:
            self.assertEqual(tuple(db.execute("SELECT edit,revision,media,decision FROM clips WHERE id='c1'").fetchone()),before)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM jobs WHERE kind='render'").fetchone()[0],0)
        self.assertEqual(hashlib.sha256(video.read_bytes()).hexdigest(),digest)

    # ------------------------------------------------------------------------------------------------------ filenames
    def disposition(self, key="c1"):
        reply = self.client.get(f"/api/clips/{key}/media?download=1")
        self.assertEqual(reply.status_code,200)
        return reply.headers["content-disposition"]

    def test_download_is_named_after_the_clip_then_the_chosen_title_then_the_owner(self):
        self.export()
        self.assertNotIn("content-disposition",self.client.get("/api/clips/c1/media").headers)      # playback is unchanged
        self.assertIn('filename="Village by the river.mp4"',self.disposition())
        self.generate(language="en")
        self.assertIn("Why the village moves uphill.mp4",self.disposition())
        self.client.put("/api/clips/c1/publishing",json=dict(selectedTitle=1))
        self.assertIn("The river that rises every monsoon.mp4",self.disposition())
        named = self.client.put("/api/clips/c1/publishing",json=dict(filename=' my: "final" cut?.mp4 ')).json()
        self.assertNotRegex(named["filename"]["stem"],r'[:"?]')
        self.assertIn(named["filename"]["stem"],self.disposition())
        cleared = self.client.put("/api/clips/c1/publishing",json=dict(filename="")).json()
        self.assertEqual(cleared["filename"]["stem"],cleared["filename"]["default"])

    def test_unicode_names_and_duplicate_titles(self):
        from urllib.parse import quote
        self.clip("ml",MALAYALAM,MALAYALAM)
        self.export("ml")
        self.assertIn("filename*=UTF-8''"+quote(MALAYALAM+".mp4"),self.disposition("ml"))
        self.clip("c2","Village by the river",SPOKEN)
        self.clip("c3","village BY the river",SPOKEN)
        stems = [self.state(key)["filename"]["stem"] for key in ("c1","c2","c3")]
        self.assertEqual(stems[0],"Village by the river")
        self.assertEqual(len({stem.casefold() for stem in stems}),3,stems)
        self.assertTrue(stems[1].endswith("-v2") and stems[2].endswith("-v3"),stems)

    # ------------------------------------------------------------------------------------------- thumbnail and package
    def test_package_needs_an_export_and_never_makes_one(self):
        reply = self.client.post("/api/clips/c1/publishing/package",json=dict(format="zip"))
        self.assertEqual(reply.status_code,409)
        self.assertIn("Export the clip first",reply.json()["detail"])
        self.assertEqual(self.client.get("/api/clips/c1/publishing/frames").status_code,409)

    def test_zip_and_folder_share_one_stem_and_repeats_do_not_overwrite(self):
        video = self.export()
        self.generate(language="en")
        self.client.put("/api/clips/c1/publishing",json=dict(fields=dict(attribution="Source: River film")))
        built = self.client.post("/api/clips/c1/publishing/package",json=dict(format="zip")).json()
        stem = "Why the village moves uphill"
        self.assertEqual(built["stem"],stem)
        reply = self.client.get(built["url"])
        self.assertIn(stem+".zip",reply.headers["content-disposition"])
        archive = Path(self.folder.name)/"package.zip"
        archive.write_bytes(reply.content)
        with zipfile.ZipFile(archive) as packed:
            names = sorted(Path(name).name for name in packed.namelist() if not name.endswith("/"))
            self.assertEqual(names,sorted(stem+suffix for suffix in (".json",".mp4",".srt",".txt")))
            member = next(name for name in packed.namelist() if name.endswith(".mp4"))
            self.assertEqual(packed.read(member),video.read_bytes())
            record = json.loads(packed.read(next(name for name in packed.namelist() if name.endswith(".json"))))
            text = packed.read(next(name for name in packed.namelist() if name.endswith(".txt"))).decode("utf-8")
            captions = packed.read(next(name for name in packed.namelist() if name.endswith(".srt"))).decode("utf-8")
        self.assertEqual(record["fields"]["titles"][record["fields"]["selectedTitle"]],stem)
        self.assertEqual(record["files"]["video"],stem+".mp4")
        self.assertIn("It is not permission",text)
        self.assertIn(SPOKEN,captions)
        first = self.client.post("/api/clips/c1/publishing/package",json=dict(format="folder")).json()
        second = self.client.post("/api/clips/c1/publishing/package",json=dict(format="folder")).json()
        self.assertNotEqual(first["folder"],second["folder"])
        self.assertTrue(second["folder"].endswith("-v2"),second)
        self.assertTrue((Path(first["folder"])/(stem+".mp4")).is_file())
        self.assertEqual(self.client.post("/api/clips/c1/publishing/package/reveal",json=dict(folder=self.folder.name)).status_code,404)

    @unittest.skipUnless(shutil.which("ffmpeg"),"FFmpeg is not installed")
    def test_thumbnail_from_a_frame_of_the_export_joins_the_package(self):
        self.export(real=True)
        found = self.client.get("/api/clips/c1/publishing/frames").json()["frames"]
        self.assertTrue(found)
        self.assertEqual(self.client.get("/api/clips/c1/publishing/frames/0").headers["content-type"],"image/jpeg")
        self.assertEqual(self.client.get("/api/clips/c1/publishing/frames/99").status_code,404)
        made = self.client.post("/api/clips/c1/publishing/thumbnail",json=dict(frameSeconds=found[0]["seconds"],headline="The river rises"))
        self.assertEqual(made.status_code,200,made.text)
        self.assertTrue(made.json()["hasThumbnail"])
        picture = self.client.get("/api/clips/c1/publishing/thumbnail?download=1")
        self.assertIn("Village by the river.jpg",picture.headers["content-disposition"])
        target = Path(self.folder.name)/"t.jpg"
        target.write_bytes(picture.content)
        size = subprocess.run(["ffprobe","-v","error","-select_streams","v:0","-show_entries","stream=width,height","-of","csv=p=0",str(target)],
                              capture_output=True,text=True,check=True).stdout.strip()
        self.assertEqual(size,"1080,1920")
        built = self.client.post("/api/clips/c1/publishing/package",json=dict(format="zip")).json()
        self.assertIn("Village by the river.jpg",built["files"])
        # A new export makes the thumbnail one of an older video.
        with self.database() as db:
            db.execute("UPDATE clips SET media='job-new/run-1/clip-01.mp4' WHERE id='c1'")
        self.assertTrue(self.state()["stale"]["thumbnail"])

    def test_deleting_the_project_removes_its_publishing_rows_and_files(self):
        self.export()
        self.generate(language="en")
        self.client.post("/api/clips/c1/publishing/package",json=dict(format="zip"))
        folder = self.root()/"publishing"/"c1"
        self.assertTrue(folder.is_dir())
        self.assertEqual(self.client.delete("/api/projects/"+self.project).status_code,200)
        with self.database() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM publishing").fetchone()[0],0)
        self.assertFalse(folder.exists())


if __name__ == "__main__":
    unittest.main()
