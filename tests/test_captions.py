import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, Mock, patch

from engine.captions import Track, choose, cue, normalize, parse, project
from engine.media import caption_lines
from engine.metrics import evaluate
from engine.providers import Cache, SubtitleFileProvider, WhisperCaptionProvider, WordAlignmentProvider, YouTubeCaptionProvider
from engine.selection import analysis_input, select
from engine.routing import Router
from urllib.error import HTTPError


class CaptionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)
        self.cache = Cache(self.path/"cache.db")
        self.addCleanup(self.cache.db.close)

    def test_files_and_cache(self):
        for extension,timing in [("srt","00:00:00,000 --> 00:00:02,000"),("vtt","00:00.000 --> 00:02.000 align:start")]:
            file = self.path/f"sample.{extension}"
            file.write_text(("WEBVTT\n\n" if extension=="vtt" else "")+"1\n"+timing+"\n<i>Hello</i>\nworld")
            provider = SubtitleFileProvider(file,"en",False,self.cache)
            first = list(provider.tracks(0,2))
            self.assertEqual(first[0].cues[0].text,"Hello world")
            with patch("engine.providers.parse",side_effect=AssertionError):
                self.assertEqual(first,list(provider.tracks(0,2)))

    def test_projection_and_preference(self):
        track = Track("creator","en",False,[cue(0,3,"Hello"),cue(0,3,"Hello"),cue(2,5,"Goodbye")])
        auto = Track("auto","en",True,[cue(0,6,"Automatic")])
        wrong = Track("wrong","ml",False,auto.cues)
        self.assertIsNone(choose([wrong,auto,track],"en",1,4,0.6))
        selected = choose([wrong,auto,track],"en",0,6,0.6)
        out = project(selected,0,6)
        self.assertEqual([(c["start"],c["end"],c["sourceStart"],c["sourceEnd"]) for c in out],
                         [(0,2,0,3),(2,5,2,5)])
        self.assertIsNone(choose([track],"en",0,20,0.6))
        self.assertIsNone(choose([Track("noise","en",False,[cue(0,6,"[Music]")])],"en",0,6,0.6))
        self.assertEqual(analysis_input(track,6,False)[0],"transcript")
        self.assertEqual(analysis_input(track,6,True),("video",None))
        self.assertEqual(analysis_input(None,6,False),("video",None))

    def test_projection_uses_only_contained_words(self):
        words = [(0.5,1.2,"First"),(1.2,1.8,"middle"),(1.8,2.2,"last")]
        track = Track("local","en",True,[cue(0.5,2.2,"First middle last",words)])
        row, = project(track,1,2)
        self.assertEqual((row["text"],row["start"],row["end"]),("middle",.2,.8))
        self.assertEqual((row["sourceStart"],row["sourceEnd"]),(.5,2.2))
        self.assertEqual(row["words"],[dict(text="middle",start=.2,end=.8,timing="recognised")])

    @patch.dict("os.environ",{"CLIPR_YOUTUBE_TOKEN":"test-only"})
    def test_youtube_permission_and_cache(self):
        warnings = []
        provider = YouTubeCaptionProvider("12345678901","en",self.cache,warnings)
        denied = HTTPError("https://www.googleapis.com",403,"denied",{},None)
        self.addCleanup(denied.close)
        listing = json.dumps({"items":[{"id":"track","snippet":{"language":"en","status":"serving","trackKind":"standard"}}]})
        with patch.object(provider,"fetch",side_effect=[listing,denied]):
            self.assertEqual(list(provider.tracks(0,5)),[])
        self.assertTrue(warnings)
        with patch.object(provider,"fetch",side_effect=[listing,"WEBVTT\n\n00:00.000 --> 00:02.000\nhi"]):
            self.assertFalse(list(provider.tracks(0,5))[0].automatic)
        with patch.object(provider,"fetch",side_effect=[listing]) as fetch:
            self.assertEqual(len(list(provider.tracks(0,5))),1)
            self.assertEqual(fetch.call_count,1)

    def test_audio_alignment_and_manual_correction(self):
        source = self.path/"a.mp4"
        model = self.path/"m.pt"
        source.touch()
        model.touch()
        aligner = WordAlignmentProvider(source,model,self.path,self.cache)
        aligner.loaded = Mock()
        aligner.loaded.align.return_value.segments = [Mock(words=[Mock(word=" hi",start=0.2,end=0.5)])]
        cap = dict(start=1,end=2,text="hi")
        with patch("engine.providers.extract_audio") as extract:
            cap["words"] = aligner.align(cap,10,"en")
            self.assertEqual(extract.call_args.args[1:3],(11,12))
        self.assertEqual(cap["words"][0]["start"],1.2)
        self.assertTrue(any("FFFF" in line for line in caption_lines(cap)))
        ref = [[dict(text="hi",start=1.2,end=1.5)]]
        metrics = evaluate([dict(captions=[cap])],ref)
        self.assertEqual(metrics["wordBoundaryMaeSeconds"],0)
        cap["text"] = "bye"
        self.assertEqual(len(list(caption_lines(cap))),1)
        self.assertEqual(evaluate([dict(captions=[cap])],ref)["wordErrorRate"],1)

    def test_selected_clip_transcription_is_cached(self):
        model = self.path / "local-model"
        model.mkdir()
        source = self.path / "source.mp4"
        source.touch()
        stats = dict(localTranscribedSeconds=0,transcriptionWallSeconds=0)
        whisper = WhisperCaptionProvider(source,model,"en",self.path,self.cache,stats)
        package = Mock()
        package.WhisperModel.return_value.transcribe.return_value = ([Mock(start=0.1,end=1.0,text="Hello")],Mock(language="en"))
        with patch.dict("sys.modules",{"faster_whisper":package}), patch("engine.providers.extract_audio") as audio:
            first = list(whisper.tracks(130,135))
            self.assertEqual(first,list(whisper.tracks(130,135)))
            audio.assert_called_once_with(source,130,135,self.path/"selected.wav")
        self.assertEqual(first[0].cues[0].start,130.1)
        self.assertEqual(stats["localTranscribedSeconds"],5)

    def test_recognised_times_are_plain_numbers_on_the_first_uncached_run(self):
        """With the voice filter the recogniser returns NumPy numbers, which the timeline check refuses."""
        import numpy
        model = self.path / "local-model"
        model.mkdir()
        source = self.path / "source.mp4"
        source.touch()
        stats = dict(localTranscribedSeconds=0,transcriptionWallSeconds=0)
        whisper = WhisperCaptionProvider(source,model,"en",self.path,self.cache,stats)
        word = Mock(start=numpy.float64(0.1),end=numpy.float64(0.6),word=" Hello")
        package = Mock()
        package.WhisperModel.return_value.transcribe.return_value = (
            [Mock(start=numpy.float64(0.1),end=numpy.float64(1.0),text="Hello",words=[word])],Mock(language="en"))
        with patch.dict("sys.modules",{"faster_whisper":package}), patch("engine.providers.extract_audio"):
            cue = list(whisper.tracks(130,135))[0].cues[0]
        self.assertEqual([type(cue.start),type(cue.end),type(cue.words[0][0])],[float,float,float])
        options = package.WhisperModel.return_value.transcribe.call_args.kwargs
        self.assertTrue(options["vad_filter"] and options["word_timestamps"])

    @patch.dict("os.environ",{"CLIPR_GEMINI_FREE_PROJECT":"1","CLIPR_GEMINI_MODEL":"test",
                              "GEMINI_API_KEY":"test","CLIPR_GEMINI_DAILY_REQUESTS":"2"})
    def test_gemini_input_cache_and_usage(self):
        env = patch.dict("os.environ",{"CLIPR_STATE_DIR":str(self.path/"state")})
        env.start()
        self.addCleanup(env.stop)
        registry = Router()
        registry.db.execute("INSERT INTO models VALUES('models/test','Gemini 3.1 Flash Lite',1,'[]')")
        registry.record("models/test","json",True,{})
        registry.record("models/test","video-json",True,{})
        registry.db.close()
        google = MagicMock()
        client = google.genai.Client.return_value.__enter__.return_value
        response = client.models.generate_content.return_value
        response.text = '{"version":1,"clips":[{"title":"Excerpt","startSeconds":0,"endSeconds":3}]}'
        response.usage_metadata.total_token_count = 12
        response.usage_metadata.prompt_token_count = 10
        response.usage_metadata.candidates_token_count = 2
        source = self.path/"source.mp4"
        source.touch()
        transcript = [[0,3,"sample"]]
        stats = {}
        with patch.dict("sys.modules",{"google":google,"google.genai":google.genai}):
            select(source,5,"transcript",transcript,1,5,self.cache,stats)
            self.assertEqual(client.models.generate_content.call_args.kwargs["contents"],json.dumps(transcript))
            self.assertEqual(stats["geminiTokens"]["total"],12)
            client.files.upload.assert_not_called()
            select(source,5,"transcript",transcript,1,5,self.cache,stats)
            client.models.generate_content.assert_called_once()
            client.files.upload.return_value.state.name = "ACTIVE"
            select(source,5,"video",None,1,5,self.cache,stats)
            client.files.delete.assert_called_once()
            with self.assertRaisesRegex(ValueError,"Daily"):
                select(source,5,"transcript",[[0,4,"other"]],1,5,self.cache,stats)
