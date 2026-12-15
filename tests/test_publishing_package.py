"""Publishing package (studio/package.py): file names, captions, upload text and the package itself. No media tools needed."""
import hashlib
import json
import re
import tempfile
import unicodedata
import unittest
import zipfile
from pathlib import Path
from urllib.parse import unquote

from studio import package

MALAYALAM = "ക്രിസ്മസ് സ്പെഷ്യൽ അഭിമുഖം"
VIRAMA, ZWJ, ZWNJ = "\u0d4d", "\u200d", "\u200c"
STAMP = re.compile(r"\d{2}:\d{2}:\d{2},\d{3} --> \d{2}:\d{2}:\d{2},\d{3}")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def document(**fields):
    return {"clip": {"title": "Working title", "durationSeconds": 42.4}, "platform": "youtube-shorts", "language": "ml",
            "fields": {"titles": ["First title", "ക്രിസ്മസ് അഭിമുഖം", "Third title"], "selectedTitle": 1,
                       "description": "A short description.\nSecond line.", "hashtags": ["#Shorts", "kerala"],
                       "tags": ["interview", "christmas"], "keywords": ["christmas interview malayalam"],
                       "pinnedComment": "Watch the full interview.", "thumbnailHeadlines": ["ക്രിസ്മസ് സ്പെഷ്യൽ"],
                       "attribution": "Clip from the original interview.", **fields},
            "source": {"title": "Full interview", "channel": "Example Channel", "url": "https://www.youtube.com/watch?v=abc"},
            "brand": {"channelName": "My Channel"}, "generated": None, "warnings": ["Check the title before uploading."],
            "files": {}}


class SafeStem(unittest.TestCase):
    def test_malayalam_title_survives_as_a_real_file_name(self):
        title = MALAYALAM+" ന്‍ ക്‌ഷ"                          # with a ZWJ and a ZWNJ inside words
        stem = package.safe_stem(title)
        self.assertEqual(stem, unicodedata.normalize("NFC", title))
        self.assertIn(ZWJ, stem)
        self.assertIn(ZWNJ, stem)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/(stem+".txt")
            path.write_text("x", encoding="utf-8")
            self.assertEqual([unicodedata.normalize("NFC", item.name) for item in Path(folder).iterdir()], [stem+".txt"])
            self.assertEqual(path.read_text(encoding="utf-8"), "x")

    def test_other_scripts_digits_and_decomposed_input(self):
        self.assertEqual(package.safe_stem("Cafe\u0301 2024 日本語 Привет"), "Café 2024 日本語 Привет")
        self.assertEqual(package.safe_stem("My custom file-name_01"), "My custom file-name_01")

    def test_illegal_characters_never_survive(self):
        stem = package.safe_stem('  a<b>c:d"e/f\\g|h?i*j\x00\x1f\tk\r\nl\u202e  ')
        self.assertEqual(stem, "a b c d e f g h i j k l")
        for title in ("../../etc/passwd", "..\\..\\windows\\system32", "a/../b", "...", "a..b", "what?", ".hidden.", " . . "):
            stem = package.safe_stem(title)
            self.assertFalse(set(stem) & set('<>:"/\\|?*'), title)
            self.assertNotIn("..", stem)
            self.assertFalse(stem.startswith((".", " ")) or stem.endswith((".", " ")), repr(stem))
            self.assertTrue(stem)
        self.assertEqual(package.safe_stem("../../etc/passwd"), "etc passwd")

    def test_empty_results_use_the_fallback(self):
        for title in ("", "   ", "???", "\u200d", None, 12, "..."):
            self.assertEqual(package.safe_stem(title), "clip")
        self.assertEqual(package.safe_stem("///", fallback="short 3"), "short 3")
        self.assertEqual(package.safe_stem("", fallback="<>"), "clip")

    def test_windows_reserved_names(self):
        for name in ("CON", "con", "Prn", "AUX", "nul", "COM1", "com9", "LPT1", "lpt9", "COM\u00b9"):
            stem = package.safe_stem(name)
            self.assertNotIn(stem.upper(), package.RESERVED, name)
            self.assertTrue(stem.lower().startswith(name.lower()), stem)
        self.assertEqual(package.safe_stem("CON.final"), "CON_.final")
        self.assertEqual(package.safe_stem("nul . txt"), "nul_. txt")
        self.assertEqual(package.safe_stem("Console"), "Console")
        self.assertEqual(package.safe_stem("COM10"), "COM10")

    def test_long_malayalam_title_is_cut_on_a_whole_cluster(self):
        title = " ".join([MALAYALAM]*12)
        stem = package.safe_stem(title)
        self.assertLessEqual(len(stem), 120)
        self.assertLessEqual(len(stem.encode("utf-8")), 200)
        self.assertTrue(title.startswith(stem))
        self.assertTrue(len(stem) == len(title) or title[len(stem)] == " ", "cut inside a word")
        unspaced = "ക്ഷ്മ്യാ"*60                                   # no word break to fall back on: every cut is inside a conjunct
        for limit in range(1, 60):
            cut = package.safe_stem(unspaced, limit=limit)
            if limit < 8:
                self.assertEqual(cut, "clip"[:limit], "not even one whole cluster fits: the fallback, never a broken letter")
                continue
            self.assertLessEqual(len(cut), limit)
            self.assertEqual(len(cut) % 8, 0)
            self.assertTrue(unspaced.startswith(cut))
            following = unspaced[len(cut)]
            self.assertNotEqual(unicodedata.category(following)[0], "M", f"limit {limit} separated a mark from its letter")
            self.assertNotIn(cut[-1], VIRAMA+ZWJ+ZWNJ, f"limit {limit} ends on a joining character")
        self.assertLessEqual(len(package.safe_stem("ക"*500, limit=400).encode("utf-8")), 200)
        self.assertEqual(package.safe_stem("word "*100, limit=12), "word word")
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder)/(stem+"-v12.json")).write_text("{}", encoding="utf-8")

    def test_stem_is_stable_when_applied_twice(self):
        for title in (MALAYALAM, "CON", "a..b", "  x  y  ", " ".join([MALAYALAM]*12), "A/B: test?"):
            once = package.safe_stem(title)
            self.assertEqual(package.safe_stem(once), once)


class UniqueNames(unittest.TestCase):
    def test_duplicate_titles_get_versions(self):
        self.assertEqual(package.unique_stem("Title", []), "Title")
        self.assertEqual(package.unique_stem("Title", ["title"]), "Title-v2")
        self.assertEqual(package.unique_stem("Title", ["TITLE", "Title-V2"]), "Title-v3")
        self.assertEqual(package.unique_stem("Title", ["Title.zip", "title-v2.mp4", "Other"]), "Title-v3")
        self.assertEqual(package.unique_stem("Cafe\u0301", ["Caf\u00e9"]), "Cafe\u0301-v2")
        self.assertEqual(package.unique_stem(MALAYALAM, iter([MALAYALAM, MALAYALAM+"-v2"])), MALAYALAM+"-v3")
        self.assertEqual(package.unique_stem("Title", ["Title-v2"]), "Title")

    def test_unique_path_skips_existing_files_and_folders(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            self.assertEqual(package.unique_path(folder, "Clip", ".zip"), folder/"Clip.zip")
            (folder/"Clip.zip").write_bytes(b"")
            (folder/"Clip-v2.zip").write_bytes(b"")
            self.assertEqual(package.unique_path(folder, "Clip", ".zip"), folder/"Clip-v3.zip")
            self.assertEqual(package.unique_path(folder, "Clip"), folder/"Clip")
            (folder/"Clip").mkdir()
            self.assertEqual(package.unique_path(folder, "Clip"), folder/"Clip-v2")
            self.assertFalse((folder/"Clip-v2").exists(), "unique_path must not create anything")


class ContentDisposition(unittest.TestCase):
    def parts(self, value):
        found = re.fullmatch(r"attachment; filename=\"([^\"\\]*)\"; filename\*=UTF-8''([A-Za-z0-9%._~-]+)", value)
        self.assertTrue(found, value)
        self.assertTrue(value.isascii())
        return found[1], unquote(found[2])

    def test_ascii_name(self):
        self.assertEqual(package.content_disposition("My clip.zip"), "attachment; filename=\"My clip.zip\"; filename*=UTF-8''My%20clip.zip")

    def test_malayalam_name_keeps_its_extension_in_the_fallback(self):
        plain, real = self.parts(package.content_disposition(MALAYALAM+".zip"))
        self.assertEqual(real, MALAYALAM+".zip")
        self.assertEqual(plain, "download.zip")
        plain, real = self.parts(package.content_disposition("Onam ഓണം 2024.mp4"))
        self.assertEqual((plain, real), ("Onam 2024.mp4", "Onam ഓണം 2024.mp4"))
        self.assertEqual(self.parts(package.content_disposition("Café.srt"))[0], "Cafe.srt")

    def test_quotes_and_line_breaks_cannot_inject_a_header(self):
        value = package.content_disposition('evil"\r\nSet-Cookie: a=b; x="y".zip')
        self.assertNotIn("\r", value)
        self.assertNotIn("\n", value)
        self.assertEqual(value.count('"'), 2)
        plain, real = self.parts(value)
        self.assertTrue(plain.endswith(".zip"))
        self.assertNotIn(";", plain)
        self.assertEqual(real, 'evil"Set-Cookie: a=b; x="y".zip')

    def test_empty_and_odd_names(self):
        for name in ("", "...", "\r\n", '"'):
            plain, _ = self.parts(package.content_disposition(name))
            self.assertTrue(plain.strip(" ."), repr(name))
        self.assertEqual(self.parts(package.content_disposition("a/b\\c.txt"))[0], "a b c.txt")


class Captions(unittest.TestCase):
    def test_highlight_cues_are_already_in_output_time(self):
        clip = {"startSeconds": 100, "endSeconds": 110, "captions": [
            {"start": 0, "end": 1.5, "text": "Hello there", "words": [{"text": "Hello", "start": 0, "end": 1}]},
            {"start": 1.5, "end": 3.25, "text": MALAYALAM},
            {"start": 3.5, "end": 3.5001, "text": "Blink"},
            {"start": 4, "end": 5, "text": "   "},
            {"start": 9.5, "end": 12, "text": "Runs past the end"},
            {"start": 20, "end": 21, "text": "After the clip"}]}
        self.assertEqual(package.srt(clip), (
            "1\n00:00:00,000 --> 00:00:01,500\nHello there\n\n"
            f"2\n00:00:01,500 --> 00:00:03,250\n{MALAYALAM}\n\n"
            "3\n00:00:03,500 --> 00:00:03,501\nBlink\n\n"
            "4\n00:00:09,500 --> 00:00:10,000\nRuns past the end\n"))

    def test_timestamps_have_the_subrip_shape(self):
        text = package.srt({"captions": [{"start": 3599.9996, "end": 3725.0415, "text": "Late"}, {"start": 0.0004, "end": 0.0006, "text": "Tiny"}]})
        self.assertIn("01:00:00,000 --> 01:02:05,042", text)
        self.assertIn("00:00:00,000 --> 00:00:00,001", text)
        self.assertTrue(text.endswith("Tiny\n"))
        for block in text.strip().split("\n\n"):
            number, stamp, *lines = block.split("\n")
            self.assertTrue(number.isdigit() and STAMP.fullmatch(stamp) and lines, block)

    def test_story_cues_are_mapped_through_the_render_mapping(self):
        # The plan browser regression exports: the middle segment runs at half speed (tests/browser/export.mjs).
        story = {"segments": [
            {"id": "segment-0", "startSeconds": 10, "endSeconds": 14, "captions": [{"start": 10.5, "end": 12, "text": "First"}]},
            {"id": "segment-1", "startSeconds": 25, "endSeconds": 27, "playbackSpeed": 0.5,
             "captions": [{"start": 25.5, "end": 26.5, "text": "CLIPR STORY CUE"}, {"start": 26.5, "end": 30, "text": "Cut short by the segment"}]},
            {"id": "segment-2", "startSeconds": 40, "endSeconds": 42, "captionsEnabled": False, "captions": [{"start": 40.5, "end": 41, "text": "Hidden"}]},
            {"id": "segment-3", "startSeconds": 5, "endSeconds": 7, "playbackSpeed": 2, "captions": [{"start": 5, "end": 7, "text": MALAYALAM}]}],
            "mapping": {"segments": [
                {"id": "segment-0", "sourceStartSeconds": 10, "sourceEndSeconds": 14, "outputStartSeconds": 0, "outputEndSeconds": 4, "effectiveSpeed": 1.0},
                {"id": "segment-1", "sourceStartSeconds": 25, "sourceEndSeconds": 27, "outputStartSeconds": 4, "outputEndSeconds": 8, "effectiveSpeed": 0.5},
                {"id": "segment-2", "sourceStartSeconds": 40, "sourceEndSeconds": 42, "outputStartSeconds": 8, "outputEndSeconds": 10, "effectiveSpeed": 1.0},
                {"id": "segment-3", "sourceStartSeconds": 5, "sourceEndSeconds": 7, "outputStartSeconds": 10, "outputEndSeconds": 11, "effectiveSpeed": 2.0}]}}
        expected = ("1\n00:00:00,500 --> 00:00:02,000\nFirst\n\n"
                    "2\n00:00:05,000 --> 00:00:07,000\nCLIPR STORY CUE\n\n"
                    "3\n00:00:07,000 --> 00:00:08,000\nCut short by the segment\n\n"
                    f"4\n00:00:10,000 --> 00:00:11,000\n{MALAYALAM}\n")
        self.assertEqual(package.srt(story), expected)
        self.assertNotIn("Hidden", package.srt(story))
        without = {key: value for key, value in story.items() if key != "mapping"}
        self.assertEqual(package.srt(without), expected, "without a mapping the output starts are accumulated")
        removed = dict(without, segments=[segment for segment in story["segments"] if segment["id"] != "segment-0"])
        self.assertEqual(package.srt(removed).split("\n")[1], "00:00:01,000 --> 00:00:03,000", "a removed segment moves later cues earlier")

    def test_accumulated_mapping_matches_the_renderer(self):
        from engine.story import TimelineMap
        segments = [{"id": "a", "startSeconds": 0.15, "endSeconds": 0.8, "playbackSpeed": 1.5},
                    {"id": "b", "startSeconds": 1.2, "endSeconds": 1.75, "captions": [{"start": 1.3, "end": 1.7, "text": "Later"}]}]
        cut = TimelineMap(segments, 30).cuts["b"]
        expected = [round(float(cut.to_output(at))*1000) for at in (1.3, 1.7)]
        stamp = package.srt({"segments": segments}).split("\n")[1]
        self.assertEqual(stamp, " --> ".join("00:00:%02d,%03d" % divmod(value, 1000) for value in expected))

    def test_no_cues_gives_none(self):
        for timeline in ({}, None, {"captions": []}, {"startSeconds": 0, "endSeconds": 5, "captions": [{"start": 1, "end": 2, "text": " "}]},
                         {"segments": []}, {"segments": [{"id": "a", "startSeconds": 0, "endSeconds": 2, "captionsEnabled": False,
                                                          "captions": [{"start": 0, "end": 1, "text": "Hidden"}]}]},
                         {"captions": [{"start": "1", "end": 2, "text": "Bad time"}, {"start": 2, "end": 1, "text": "Backwards"}]}):
            self.assertIsNone(package.srt(timeline), timeline)

    def test_overlay_titles_can_be_left_out(self):
        clip = {"startSeconds": 0, "endSeconds": 5, "captions": [{"start": 0, "end": 2, "text": "Title card", "textMode": "overlay"},
                                                                 {"start": 1, "end": 2, "text": "Speech"}]}
        self.assertIn("Title card", package.srt(clip))
        self.assertEqual(package.srt(clip, overlays=False), "1\n00:00:01,000 --> 00:00:02,000\nSpeech\n")


class PublishingText(unittest.TestCase):
    def test_sections_in_order(self):
        filled = dict(document(), files={"video": "x.mp4", "thumbnail": "x.jpg", "captions": None, "metadata": "x.json", "text": "x.txt"})
        text = package.publishing_text(filled)
        headings = [line for line in text.split("\n") if line and line.isascii() and line == line.upper() and line[0].isalpha()]
        self.assertEqual(headings, ["TITLE", "ALTERNATIVE TITLES", "DESCRIPTION", "HASHTAGS", "TAGS", "SUGGESTED SEARCH PHRASES", "PINNED COMMENT",
                                    "THUMBNAIL HEADLINE", "SOURCE ATTRIBUTION", "DETAILS", "FILES", "WARNINGS"])
        self.assertTrue(text.startswith("TITLE\nക്രിസ്മസ് അഭിമുഖം\n\nALTERNATIVE TITLES\n- First title\n- Third title\n"))
        self.assertIn("HASHTAGS\n#Shorts #kerala\n", text)
        self.assertIn("TAGS\ninterview, christmas\n", text)
        self.assertIn("SUGGESTED SEARCH PHRASES\nSuggestions only. These are not verified search volume.\n- christmas interview malayalam\n", text)
        self.assertIn("A short description.\nSecond line.", text)
        self.assertIn("Attribution credits the source. It is not permission to use the material.", text)
        self.assertIn("Link: https://www.youtube.com/watch?v=abc", text)
        self.assertLess(text.index("https://www.youtube.com"), text.index("It is not permission"))
        self.assertIn("FILES\n- Video: x.mp4\n- Thumbnail: x.jpg\n- Metadata: x.json\n- Text: x.txt\n", text)
        self.assertNotIn("Captions:", text)
        self.assertIn("WARNINGS\n- Check the title before uploading.\n", text)
        self.assertTrue(text.endswith("\n") and not text.endswith("\n\n"))

    def test_empty_sections_and_missing_keys(self):
        self.assertEqual(package.publishing_text({}), "")
        self.assertEqual(package.publishing_text(None), "")
        self.assertEqual(package.publishing_text({"clip": {"title": "Only a title"}}), "TITLE\nOnly a title\n")
        sparse = package.publishing_text({"fields": {"titles": ["One"], "selectedTitle": 7, "hashtags": [], "tags": None, "description": "  ",
                                                     "keywords": "not a list"}, "source": None, "warnings": [{"message": "From a dict"}, "", 3]})
        self.assertEqual(sparse, "TITLE\nOne\n\nWARNINGS\n- From a dict\n")
        self.assertNotIn(package.ATTRIBUTION_NOTICE, sparse, "no attribution section without anything to attribute")


class Build(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.folder = Path(self.temporary.name)
        self.video = self.folder/"in"/"clip-01.mp4"
        self.video.parent.mkdir()
        self.video.write_bytes(bytes(range(256))*4096)            # 1 MiB that is not valid video: it must never be decoded
        self.thumbnail = self.folder/"in"/"thumb.jpg"
        self.thumbnail.write_bytes(b"\xff\xd8\xff\xe0"+b"picture"*500)
        self.captions = f"1\n00:00:00,000 --> 00:00:01,000\n{MALAYALAM}\n"
        self.out = self.folder/"out"
        self.addCleanup(self.temporary.cleanup)

    def test_zip_holds_one_stem_and_the_untouched_video(self):
        before = digest(self.video.read_bytes())
        result = package.build(self.out, MALAYALAM, video=self.video, thumbnail=self.thumbnail, captions=self.captions, document=document())
        names = [f"{MALAYALAM}.{extension}" for extension in ("mp4", "jpg", "srt", "json", "txt")]
        self.assertEqual(result, {"path": str(self.out/(MALAYALAM+".zip")), "stem": MALAYALAM, "files": names,
                                  "bytes": (self.out/(MALAYALAM+".zip")).stat().st_size, "archive": True})
        self.assertEqual([item.name for item in self.out.iterdir()], [MALAYALAM+".zip"], "nothing temporary is left behind")
        with zipfile.ZipFile(result["path"]) as bundle:
            self.assertIsNone(bundle.testzip())
            self.assertEqual(sorted(bundle.namelist()), sorted(f"{MALAYALAM}/{name}" for name in names))
            info = {Path(item.filename).suffix: item for item in bundle.infolist()}
            self.assertEqual([info[key].compress_type for key in (".mp4", ".jpg")], [zipfile.ZIP_STORED]*2)
            self.assertEqual([info[key].compress_type for key in (".srt", ".json", ".txt")], [zipfile.ZIP_DEFLATED]*3)
            self.assertTrue(all(item.flag_bits & 0x800 for item in bundle.infolist()), "names are stored as UTF-8")
            self.assertEqual(digest(bundle.read(f"{MALAYALAM}/{MALAYALAM}.mp4")), before)
            self.assertEqual(bundle.read(f"{MALAYALAM}/{MALAYALAM}.jpg"), self.thumbnail.read_bytes())
            self.assertEqual(bundle.read(f"{MALAYALAM}/{MALAYALAM}.srt").decode("utf-8"), self.captions)
            raw = bundle.read(f"{MALAYALAM}/{MALAYALAM}.json").decode("utf-8")
            written = json.loads(raw)
            self.assertIn("ക്രിസ്മസ്", raw, "Malayalam is written as itself, not as escapes")
            self.assertEqual(written["files"], dict(zip(("video", "thumbnail", "captions", "metadata", "text"), names)))
            self.assertEqual(written["fields"], document()["fields"])
            self.assertEqual(bundle.read(f"{MALAYALAM}/{MALAYALAM}.txt").decode("utf-8"), package.publishing_text(written))
        self.assertEqual(digest(self.video.read_bytes()), before, "the exported video itself is untouched")

    def test_repeated_exports_never_overwrite(self):
        first = package.build(self.out, "Same Title", video=self.video, document=document())
        kept = Path(first["path"]).read_bytes()
        second = package.build(self.out, "same title", video=self.video, document=document())
        third = package.build(self.out, "Same Title", video=self.video, document=document())
        self.assertEqual([first["stem"], third["stem"]], ["Same Title", "Same Title-v3"])
        self.assertEqual(second["stem"].lower(), "same title-v2")
        self.assertEqual(Path(first["path"]).read_bytes(), kept)
        self.assertEqual(len(list(self.out.iterdir())), 3)
        with zipfile.ZipFile(third["path"]) as bundle:
            self.assertEqual(sorted(bundle.namelist()), [f"Same Title-v3/Same Title-v3.{extension}" for extension in ("json", "mp4", "txt")])
            self.assertEqual(json.loads(bundle.read("Same Title-v3/Same Title-v3.json"))["files"]["video"], "Same Title-v3.mp4")

    def test_folder_package_and_its_versions(self):
        source = document()
        first = package.build(self.out, "Folder clip", video=self.video, thumbnail=self.thumbnail, captions=self.captions, document=source, archive=False)
        self.assertEqual(source["files"], {}, "the caller's document is not changed")
        folder = Path(first["path"])
        self.assertTrue(folder.is_dir())
        self.assertEqual(folder, self.out/"Folder clip")
        self.assertEqual(sorted(item.name for item in folder.iterdir()), sorted(first["files"]))
        self.assertEqual(first["files"], [f"Folder clip.{extension}" for extension in ("mp4", "jpg", "srt", "json", "txt")])
        self.assertEqual((folder/"Folder clip.mp4").read_bytes(), self.video.read_bytes())
        self.assertEqual(first["bytes"], sum(item.stat().st_size for item in folder.iterdir()))
        self.assertFalse(first["archive"])
        self.assertEqual((folder/"Folder clip.srt").read_bytes(), self.captions.encode("utf-8"), "no line ending translation")
        (folder/"Folder clip.mp4").write_bytes(b"edited by the owner")
        self.assertEqual(len(self.video.read_bytes()), 256*4096, "editing the package copy never reaches the export")
        second = package.build(self.out, "Folder clip", video=self.video, document=document(), archive=False)
        self.assertEqual(second["stem"], "Folder clip-v2")
        self.assertEqual(second["files"], ["Folder clip-v2.mp4", "Folder clip-v2.json", "Folder clip-v2.txt"])
        self.assertEqual((folder/"Folder clip.mp4").read_bytes(), b"edited by the owner", "the first package is left alone")
        self.assertEqual(sorted(item.name for item in self.out.iterdir()), ["Folder clip", "Folder clip-v2"])
        archived = package.build(self.out, "Folder clip", video=self.video, document=document())
        self.assertEqual(Path(archived["path"]).name, "Folder clip.zip", "a ZIP and a folder of the same name can sit side by side")

    def test_package_without_thumbnail_or_captions(self):
        result = package.build(self.out, "Bare", video=self.video, captions="  ", document={"clip": {"title": "Bare"}})
        self.assertEqual(result["files"], ["Bare.mp4", "Bare.json", "Bare.txt"])
        with zipfile.ZipFile(result["path"]) as bundle:
            written = json.loads(bundle.read("Bare/Bare.json"))
            self.assertEqual(written["files"], {"video": "Bare.mp4", "thumbnail": None, "captions": None, "metadata": "Bare.json", "text": "Bare.txt"})
            self.assertEqual(bundle.read("Bare/Bare.txt").decode("utf-8"), "TITLE\nBare\n\nFILES\n- Video: Bare.mp4\n- Metadata: Bare.json\n- Text: Bare.txt\n")

    def test_custom_and_unsafe_file_names(self):
        custom = package.build(self.out, "My custom name 01", video=self.video, document=document())
        self.assertEqual(Path(custom["path"]).name, "My custom name 01.zip")
        unsafe = package.build(self.out, "..\\..\\escape/CON", video=self.video, document=document(), archive=False)
        self.assertEqual(Path(unsafe["path"]).parent, self.out)
        self.assertEqual(unsafe["stem"], "escape CON")
        reserved = package.build(self.out, "NUL", video=self.video, document=document())
        self.assertEqual(reserved["stem"], "NUL_")
        self.assertEqual(sorted(item.name for item in self.folder.iterdir()), ["in", "out"], "nothing is written outside the destination")

    def test_missing_inputs_are_plain_errors(self):
        with self.assertRaisesRegex(ValueError, "exported video is missing"):
            package.build(self.out, "Gone", video=self.folder/"gone.mp4", document=document())
        with self.assertRaisesRegex(ValueError, "thumbnail image is missing"):
            package.build(self.out, "Gone", video=self.video, thumbnail=self.folder/"gone.jpg", document=document())
        with self.assertRaises(ValueError):
            package.build(self.out, "Gone", video=self.video, document=None)
        self.assertFalse(self.out.exists() and list(self.out.iterdir()), "a refused package leaves nothing behind")


if __name__ == "__main__":
    unittest.main()
