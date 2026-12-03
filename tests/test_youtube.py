import json
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from engine.routing import Deferred, Router
from engine.youtube import CLIP_FIELDS, analyse, editorial_clips, trace, video_id, video_part
from engine.youtube_preview import write_preview

ID = "OHOpb2fS-cM"
URL = "https://www.youtube.com/watch?v="+ID


def example(start=30,end=60):
    clip = {key:"Text" for key in CLIP_FIELDS}
    return dict(clip,startSeconds=start,endSeconds=end,editorialScore=90,hashtags=["#film"])


class YoutubeTests(unittest.TestCase):
    def test_urls_video_options_and_trace(self):
        self.assertEqual(video_id("https://youtu.be/"+ID+"?t=52"),ID)
        for url in ("https://youtube.com.evil.example/watch?v="+ID,"https://evil@youtube.com/watch?v="+ID):
            with self.assertRaises(ValueError):
                video_id(url)
        self.assertEqual(video_part(URL,"agentic",(0,60))["processing"],"agentic")
        self.assertEqual(video_part(URL,"segment",(20,50))["processing"]["start_offset"],"20s")
        call = SimpleNamespace(type="processing_call",id="x")
        result = SimpleNamespace(type="processing_result",call_id="x")
        self.assertFalse(trace([call])["agenticVerified"])
        self.assertTrue(trace([call,result])["agenticVerified"])

    def test_validation_removes_bad_and_overlapping_candidates(self):
        args = Namespace(duration=100,min_duration=15,max_duration=60,clips=4,allow_excerpt=False)
        clips,rejected = editorial_clips(json.dumps({"clips":[example(),example(31,61),example(2,5)]}),
                                        args,(20,90),None)
        self.assertEqual(rejected,2)
        self.assertEqual(clips[0]["transcriptExcerpt"],"")

    def test_native_request_cache_and_duration_quota(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict("os.environ",{"CLIPR_STATE_DIR":temp}), \
                patch("engine.youtube.client") as client:
            router = Router()
            try:
                router.catalogue([SimpleNamespace(name="models/test",display_name="Gemini 3.1 Flash Lite",
                                                   supported_actions=[])])
                args = Namespace(url=URL,duration=100,segment=None,min_duration=15,max_duration=60,clips=3,
                                 allow_excerpt=False,language="en",version="v1",preferences="",model=None)
                api = client.return_value.__enter__.return_value
                api.interactions.create.return_value = SimpleNamespace(
                    output_text=json.dumps({"clips":[example()]}),status="completed",steps=[],usage=None)
                live = analyse(args,router,"low",None,[])
                self.assertEqual(live["requests"],1)
                self.assertEqual(api.interactions.create.call_args.kwargs["input"][1]["uri"],URL)
                self.assertTrue(analyse(args,router,"low",None,[])["cacheHit"])
                api.interactions.create.assert_called_once()
                self.assertEqual(router.db.execute("SELECT sum(seconds) FROM youtube_usage").fetchone()[0],100)
                with self.assertRaises(Deferred):
                    router.reserve("models/test",100,28800)
                path = Path(temp)/"preview.html"
                write_preview(path,live,15,60)
                self.assertIn("www.youtube.com/embed/",path.read_text(encoding="utf-8"))
            finally:
                router.db.close()
