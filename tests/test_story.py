import hashlib
import json
import struct
import subprocess
import sys
import tempfile
import unittest
from argparse import ArgumentParser
from pathlib import Path
from unittest.mock import patch

from engine import project
from engine.media import probe, render, rendered_streams
from engine.timeline import migrate_highlight, story_mapping, validate


def scene(key, start, end, **options):
    return dict(id=key,sourceVideoId="fixture",startSeconds=start,endSeconds=end,**options)


def fixture(path):
    """Original generated fixture, safe to reproduce locally without provider access."""
    inputs = []
    for colour, tone in (("red",440),("green",550),("blue",880)):
        inputs.extend(["-f","lavfi","-i",f"color={colour}:s=320x180:r=30:d=1.5",
                       "-f","lavfi","-i",f"sine=frequency={tone}:sample_rate=48000:duration=1.5"])
    subprocess.run(["ffmpeg","-v","error",*inputs,"-filter_complex",
                    "[0:v][1:a][2:v][3:a][4:v][5:a]concat=n=3:v=1:a=1[v][a]",
                    "-map","[v]","-map","[a]","-c:v","libx264","-c:a","aac",str(path)],check=True)


class TimelineMappingTests(unittest.TestCase):
    def test_repeats_overlap_reverse_and_word_timing(self):
        first = scene("first",4,6,playbackSpeed=2)
        second = scene("second",4,6)
        third = scene("third",3,5)
        clip = dict(title="Repeated source",segments=[first,second,third])
        mapping = story_mapping(clip,10)
        self.assertEqual(mapping.cuts["first"].to_output(5),0.5)
        self.assertEqual(mapping.cuts["second"].to_output(5),2)
        self.assertEqual(mapping.to_source(1),("second",4))
        self.assertEqual(mapping.to_source(3),("third",3))
        word = {"start":4,"end":4.5,"text":"Word","timing":"audio-aligned"}
        cues = [{"start":3.9,"end":4.5,"text":"Corrected शब्द","words":[word]},
                {"start":4.5,"end":5,"text":"മലയാളം"}]
        mapped = list(mapping.cuts["first"].captions(cues))
        self.assertEqual([row["text"] for row in mapped],["മലയാളം"])
        verified = dict(start=3.5,end=4.5,text="Before Word",sourceStart=3.5,sourceEnd=4.5,
                        words=[dict(start=3.5,end=4,text="Before",timing="recognised"),word])
        retained, = mapping.cuts["first"].captions([verified])
        self.assertEqual((retained["start"],retained["end"],retained["text"]),(0,.25,"Word"))
        self.assertEqual(retained["words"],[dict(word,start=0,end=.25)])
        self.assertEqual(retained["sourceStart"],3.5)
        framing = {"keyframes":[[3,0],[5,1],[7,0]]}
        self.assertEqual(mapping.cuts["first"].framing(framing)["keyframes"],[[0,.5],[.5,1],[1,.5]])
        self.assertEqual(story_mapping(dict(clip,segments=[third,second,first]),10).cuts["first"].first_frame,120)

    def test_invalid_story_and_highlight_migration(self):
        segment = scene("one",0,1)
        for bad in ([],[segment,segment],[scene("bad",-1,0)],[scene("bad",2,1)],
                    [scene("bad",0,1,playbackSpeed=0)], [dict(segment,sourceVideoId="elsewhere")]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                validate(dict(version=3,youtubeId="fixture",clips=[dict(title="Story",segments=bad)]),8,1,6)
        original = dict(title="Single",startSeconds=2,endSeconds=4,captions=[dict(start=.5,end=1,text="Corrected")])
        validate(dict(version=2,clips=[original]),8,1,6)
        migrated = migrate_highlight(original,"fixture")
        validate(dict(version=3,clips=[migrated]),8,1,6)
        self.assertEqual(migrated["segments"][0]["captions"],[dict(start=2.5,end=3,text="Corrected")])


class StoryMediaTests(unittest.TestCase):
    def test_two_cut_and_reordered_mp4(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root/"source.mp4"
            fixture(source)
            source_digest = hashlib.sha256(source.read_bytes()).digest()
            red = scene("red",.25,1.25,framing={"mode":"center"},
                        captions=[dict(start=.45,end=.95,text="Corrected cue മലയാളം शब्द")])
            blue = scene("blue",3.25,4.25,framing={"mode":"full-frame"},captionsEnabled=False)
            for ordered in ([red,blue],[blue,red]):
                with self.subTest(order=[segment["id"] for segment in ordered]):
                    plan = root/"story.json"
                    plan.write_text(json.dumps(dict(version=3,clips=[dict(title="Two cuts",segments=ordered)])),encoding="utf-8")
                    output = Path(subprocess.check_output([sys.executable,"-m","engine","process",
                        "--input",str(source),"--timeline",str(plan),"--language","en",
                        "--cache",str(root/"cache.sqlite3"),"--output",str(root),"--confirm-rights"],text=True).strip())
                    exported = output/"clip-01.mp4"
                    info = rendered_streams(exported)
                    self.assertEqual((info["width"],info["height"],info["frameCount"]),(1080,1920,60))
                    self.assertAlmostEqual(info["videoDurationSeconds"],2,delta=1/30)
                    self.assertLessEqual(info["avDurationDifferenceSeconds"],1/30)
                    self.assertLessEqual(info["avStartOffsetSeconds"],1/30)
                    saved = json.loads((output/"timeline.json").read_text(encoding="utf-8"))["clips"][0]
                    self.assertEqual(saved["segments"],ordered)
                    report = json.loads((output/"report.json").read_text(encoding="utf-8"))
                    self.assertEqual(report["geminiTokens"]["total"],0)
                    self.assertEqual(report["localTranscribedSeconds"],0)
                    for index,segment in enumerate(ordered):
                        self.assertEqual(saved["mapping"]["segments"][index]["outputStartFrame"],index*30)
                        self.assertEqual(saved["mapping"]["segments"][index]["outputEndFrame"],(index+1)*30)
                        red_segment = segment["id"]=="red"
                        frame = subprocess.check_output(["ffmpeg","-v","error","-ss",str(index+.45),"-i",str(exported),
                            "-frames:v","1","-vf","format=rgb24","-f","rawvideo","-"])
                        rgb = frame[(960*1080+540)*3:][:3]
                        self.assertGreater(rgb[0 if red_segment else 2],180)
                        has_white = any(min(frame[i:i+3])>180 for i in range(0,len(frame),3))
                        self.assertEqual(has_white,red_segment)
                        pcm = subprocess.check_output(["ffmpeg","-v","error","-ss",str(index+.3),"-i",str(exported),
                            "-t","0.25","-vn","-ac","1","-ar","8000","-f","s16le","-"])
                        samples = [v for (v,) in struct.iter_unpack("<h",pcm)]
                        crossings = sum(a<0<=b for a,b in zip(samples,samples[1:]))
                        self.assertAlmostEqual(crossings*4,440 if red_segment else 880,delta=12)
            self.assertEqual(source_digest,hashlib.sha256(source.read_bytes()).digest())

    def test_automatic_layout_without_a_safe_crop_uses_the_blurred_whole_picture(self):
        """RFM-008: a story cut that cannot be cropped safely gets the blurred surround, not black bars."""
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root/"source.mp4"
            fixture(source)
            plan = root/"story.json"
            plan.write_text(json.dumps(dict(version=3,clips=[dict(title="Auto",segments=[
                scene("green",1.75,2.75,framing={"mode":"auto"},captionsEnabled=False)])])),encoding="utf-8")
            output = Path(subprocess.check_output([sys.executable,"-m","engine","process","--input",str(source),
                "--timeline",str(plan),"--language","en","--output",str(root),"--confirm-rights"],text=True).strip())
            saved = json.loads((output/"timeline.json").read_text(encoding="utf-8"))["clips"][0]["segments"][0]
            frame = subprocess.check_output(["ffmpeg","-v","error","-ss","0.5","-i",str(output/"clip-01.mp4"),
                "-frames:v","1","-vf","format=rgb24","-f","rawvideo","-"])
        self.assertEqual(saved["framing"]["mode"],"fit")
        top = frame[(100*1080+540)*3:][:3]                      # well above the picture: surround, not a bar
        self.assertGreater(top[1],60,"the surround is the blurred picture, not black")

    def test_no_audio_and_fractional_speed(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source, output = root/"source.mp4", root/"video.mp4"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","testsrc2=s=128x128:r=25:d=2",
                            "-c:v","libx264",str(source)],check=True)
            clip = dict(title="Silent",output={"fps":24},segments=[
                scene("one",.15,.8,playbackSpeed=1.5,framing={"mode":"fit"},captionsEnabled=False),
                scene("two",1.2,1.75,framing={"mode":"split"},captionsEnabled=False)])
            details = render(source,probe(source),clip,output,root)
            info = rendered_streams(output)
            self.assertEqual(details["mapping"]["frames"],23)
            self.assertEqual(info["frameCount"],23)
            self.assertIsNone(info["audioDurationSeconds"])

    def test_interrupted_story_does_not_publish_partial_output(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source, timeline, exports = root/"source.mp4", root/"story.json", root/"exports"
            fixture(source)
            clip = dict(title="Interrupted",segments=[scene("one",0,1,captionsEnabled=False)])
            timeline.write_text(json.dumps(dict(version=3,clips=[clip])),encoding="utf-8")
            parser = ArgumentParser()
            project.arguments(parser)
            args = parser.parse_args(["--input",str(source),"--timeline",str(timeline),"--output",str(exports),
                                      "--language","en","--cache",str(root/"captions.db"),"--confirm-rights"])

            def interrupt(_source, _metadata, _clip, output, _work):
                output.write_bytes(b"incomplete MP4")
                raise subprocess.TimeoutExpired("ffmpeg",1)

            with patch("engine.project.render",side_effect=interrupt), self.assertRaises(subprocess.TimeoutExpired):
                project.process(args)
            self.assertEqual(list(exports.iterdir()),[])
