"""Thumbnails (studio/thumbnail.py): frame choice and the rendered JPEG, on small clips generated here with FFmpeg."""
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from studio import thumbnail

FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))
MALAYALAM_FONT = any(font["malayalam"] and font["available"] for font in thumbnail.fonts())
VISION = thumbnail._vision() is not None
SMALL_WIDTH, SMALL_HEIGHT = 270, 480           # pictures are compared at a quarter of the thumbnail's size
MALAYALAM = "മലയാളം തലക്കെട്ട്"


def generate(path, inputs, graph):
    arguments = [item for source in inputs for item in ("-f", "lavfi", "-i", source)]
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", *arguments, "-filter_complex", graph+",format=yuv420p[v]", "-map", "[v]",
                    "-c:v", "libx264", "-preset", "ultrafast", str(path)], check=True)


def dimensions(path):
    stream = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(path)], check=True, capture_output=True).stdout)["streams"][0]
    return stream["width"], stream["height"], stream["codec_name"]


def grey(path):
    """The picture as 270 x 480 grey bytes."""
    return subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-vf", f"scale={SMALL_WIDTH}:{SMALL_HEIGHT}:flags=area,format=gray",
                           "-f", "rawvideo", "-"], check=True, capture_output=True).stdout


def changed(first, second, left=0, top=0, right=SMALL_WIDTH, bottom=SMALL_HEIGHT):
    """How many pixels of the region clearly differ between two pictures."""
    return sum(abs(a-b) > 24 for y in range(top, bottom)
               for a, b in zip(first[y*SMALL_WIDTH+left:y*SMALL_WIDTH+right], second[y*SMALL_WIDTH+left:y*SMALL_WIDTH+right]))


def rows(first, second):
    """The first and last row that differ."""
    found = [y for y in range(SMALL_HEIGHT) if changed(first, second, top=y, bottom=y+1)]
    return (found[0], found[-1]) if found else None


@unittest.skipUnless(FFMPEG, "FFmpeg and ffprobe are needed")
class Media(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        cls.folder = Path(cls.temporary.name)
        size = "s=270x480:r=30"
        # Black for the first second, sharp from 1 s to 3 s, the same picture blurred from 3 s to 5 s.
        cls.mixed = cls.folder/"mixed.mp4"
        generate(cls.mixed, [f"color=black:{size}:d=1", f"testsrc2={size}:d=2", f"testsrc2={size}:d=2,gblur=sigma=6"], "[0:v][1:v][2:v]concat=n=3:v=1:a=0")
        # One picture dissolving into another between 1.5 s and 2.5 s of a 4 s clip.
        cls.fade = cls.folder/"fade.mp4"
        generate(cls.fade, [f"testsrc2={size}:d=2.5", f"mandelbrot={size},trim=duration=2.5,setpts=PTS-STARTPTS"], "[0:v][1:v]xfade=transition=fade:duration=1:offset=1.5")
        cls.black = cls.folder/"black.mp4"
        generate(cls.black, [f"color=black:{size}:d=2"], "[0:v]null")
        cls.tall = cls.folder/"tall.mp4"                      # a still, so two thumbnails differ only by what was drawn on them
        generate(cls.tall, [f"color=c=0x35507a:{size}:d=2"], "[0:v]null")
        cls.wide = cls.folder/"wide.mp4"
        generate(cls.wide, ["testsrc2=s=480x270:r=30:d=2"], "[0:v]null")
        cls.logo = cls.folder/"logo.png"
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i", "color=c=yellow:s=64x32", "-frames:v", "1", "-update", "1", str(cls.logo)], check=True)
        cls.out = cls.folder/"out"
        cls.plain_path = thumbnail.render(cls.tall, 1, cls.out/"plain.jpg")
        cls.plain = grey(cls.plain_path)

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def drawn(self, name, **options):
        return grey(thumbnail.render(self.tall, 1, self.out/f"{name}.jpg", **options))


class CandidateFrames(Media):
    def test_black_frames_are_never_offered(self):
        frames = thumbnail.candidate_frames(self.mixed)
        self.assertTrue(frames)
        self.assertTrue(all(frame["seconds"] >= 1 and frame["brightness"] > 60 and "poor" not in frame for frame in frames), frames)
        recommended = [frame for frame in frames if frame.get("recommended")]
        self.assertEqual(len(recommended), 1)
        self.assertTrue(1 <= recommended[0]["seconds"] < 3, "the recommended frame is from the sharp section")
        self.assertEqual(recommended[0]["score"], max(frame["score"] for frame in frames))
        for frame in frames:
            self.assertEqual(set(frame)-{"recommended"}, {"seconds", "score", "sharpness", "brightness"})
            self.assertTrue(0 <= frame["score"] <= 1)

    def check_blur_scores_lower(self):
        frames = thumbnail.candidate_frames(self.mixed, count=24)
        sharp = [frame for frame in frames if 1.1 <= frame["seconds"] <= 2.9]
        blurred = [frame for frame in frames if frame["seconds"] >= 3.1]
        self.assertTrue(len(sharp) >= 3 and len(blurred) >= 3, frames)
        self.assertLess(max(frame["score"] for frame in blurred), min(frame["score"] for frame in sharp))
        self.assertLess(max(frame["sharpness"] for frame in blurred), min(frame["sharpness"] for frame in sharp))

    @unittest.skipUnless(VISION, "OpenCV is not installed")
    def test_blurred_section_scores_below_the_sharp_one(self):
        self.check_blur_scores_lower()

    def test_fallback_without_opencv_orders_frames_the_same_way(self):
        with patch.object(thumbnail, "_vision", lambda: None):
            self.check_blur_scores_lower()
            frames = thumbnail.candidate_frames(self.mixed)
            self.assertTrue(all(frame["seconds"] >= 1 for frame in frames), "black frames are rejected without OpenCV too")
            self.assertEqual(frames, thumbnail.candidate_frames(self.mixed))

    def test_frames_inside_a_dissolve_score_lower(self):
        frames = thumbnail.candidate_frames(self.fade, count=24)
        inside = [frame["score"] for frame in frames if 1.8 <= frame["seconds"] <= 2.2]
        outside = [frame["score"] for frame in frames if frame["seconds"] <= 1.4 or frame["seconds"] >= 2.8]
        self.assertTrue(inside and len(outside) >= 6, frames)
        self.assertLess(max(inside), min(outside))
        recommended = next(frame for frame in frames if frame.get("recommended"))
        self.assertFalse(1.5 <= recommended["seconds"] <= 2.5)

    def test_frames_near_avoided_times_are_left_out(self):
        near = lambda frames, at: [frame["seconds"] for frame in frames if abs(frame["seconds"]-at) < 0.35]
        everything = thumbnail.candidate_frames(self.mixed, count=24)
        self.assertTrue(near(everything, 2.0) and near(everything, 4.0), "the check needs frames there to begin with")
        frames = thumbnail.candidate_frames(self.mixed, count=24, avoid=[2.0, 4.0, float("nan"), "x"])
        self.assertTrue(frames)
        self.assertEqual(near(frames, 2.0)+near(frames, 4.0), [])
        self.assertTrue(all(0.3 <= frame["seconds"] <= 4.7 for frame in everything), "the first and last 0.3 s are left out")

    def test_count_order_and_spacing(self):
        for count in (1, 3, 8):
            frames = thumbnail.candidate_frames(self.fade, count=count)
            times = [frame["seconds"] for frame in frames]
            self.assertTrue(1 <= len(frames) <= count)
            self.assertEqual(times, sorted(times))
            self.assertEqual(sum(1 for frame in frames if frame.get("recommended")), 1)
            if count == 8:
                self.assertEqual(len(frames), 8)
                self.assertGreaterEqual(min(b-a for a, b in zip(times, times[1:])), 0.2, "near-identical neighbours are not offered")
                self.assertGreater(times[-1]-times[0], 2, "the frames are spread across the clip")

    def test_same_file_gives_the_same_answer(self):
        self.assertEqual(thumbnail.candidate_frames(self.fade), thumbnail.candidate_frames(self.fade))
        self.assertEqual(thumbnail.candidate_frames(self.mixed, count=5, avoid=[2]), thumbnail.candidate_frames(self.mixed, count=5, avoid=[2]))

    def test_an_all_black_clip_still_returns_frames_marked_poor(self):
        frames = thumbnail.candidate_frames(self.black, count=4)
        self.assertTrue(1 <= len(frames) <= 4)
        self.assertTrue(all(frame.get("poor") is True and frame["brightness"] < 24 for frame in frames), frames)
        self.assertEqual(sum(1 for frame in frames if frame.get("recommended")), 1)

    def test_missing_video_is_a_plain_error(self):
        with self.assertRaises(ValueError):
            thumbnail.candidate_frames(self.folder/"missing.mp4")


class Render(Media):
    def test_thumbnail_is_1080_by_1920_from_tall_and_wide_clips(self):
        before = hashlib.sha256(self.tall.read_bytes()).hexdigest()
        self.assertEqual(dimensions(self.plain_path), (1080, 1920, "mjpeg"))
        wide = thumbnail.render(self.wide, 1, self.out/"wide.jpg", headline="Wide source")
        self.assertEqual(dimensions(wide), (1080, 1920, "mjpeg"))
        self.assertEqual(wide.read_bytes()[:2], b"\xff\xd8")
        self.assertLess(wide.stat().st_size, 2*2**20)
        self.assertEqual(sorted(item.name for item in self.out.iterdir() if item.name in ("plain.jpg", "wide.jpg")), ["plain.jpg", "wide.jpg"])
        self.assertFalse([item.name for item in self.out.iterdir() if len(item.stem) == 32], "no temporary picture is left behind")
        self.assertEqual(hashlib.sha256(self.tall.read_bytes()).hexdigest(), before, "the clip is only read")

    def test_rendering_again_replaces_the_picture(self):
        target = self.out/"again.jpg"
        first = thumbnail.render(self.tall, 1, target, headline="One").read_bytes()
        second = thumbnail.render(self.tall, 1, target, headline="Two words").read_bytes()
        self.assertNotEqual(first, second)
        self.assertEqual(dimensions(target)[:2], (1080, 1920))

    def test_frame_jpeg_keeps_the_shape(self):
        self.assertEqual(dimensions(thumbnail.frame_jpeg(self.tall, 0.5, self.out/"frame.jpg"))[:2], (1080, 1920))
        self.assertEqual(dimensions(thumbnail.frame_jpeg(self.wide, 2.0, self.out/"frame-wide.jpg", width=320))[:2], (320, 180))
        with self.assertRaises(ValueError):
            thumbnail.frame_jpeg(self.tall, 0.5, self.out/"frame-bad.jpg", width=0)

    def test_headline_at_the_top_changes_only_the_top(self):
        picture = self.drawn("top", headline="Top headline", style={"position": "top"})
        self.assertGreater(changed(self.plain, picture, bottom=160), 300)
        self.assertEqual(changed(self.plain, picture, top=160), 0)

    def test_headline_in_the_middle(self):
        picture = self.drawn("middle", headline="Middle headline", style={"position": "middle", "size": "small"})
        self.assertGreater(changed(self.plain, picture, top=160, bottom=320), 200)
        self.assertEqual(changed(self.plain, picture, bottom=160)+changed(self.plain, picture, top=320), 0)

    def test_headline_at_the_bottom_stays_clear_of_the_shorts_interface(self):
        picture = self.drawn("bottom", headline="Bottom headline that needs more than one line", style={"position": "bottom", "size": "large"})
        self.assertGreater(changed(self.plain, picture, top=200, bottom=384), 300)
        self.assertEqual(changed(self.plain, picture, top=384), 0, "the bottom fifth is left free")
        self.assertEqual(changed(self.plain, picture, left=228), 0, "the right edge is left free")
        self.assertEqual(changed(self.plain, picture, bottom=160), 0)

    def test_band_and_colours_change_the_picture(self):
        plain_text = self.drawn("no-band", headline="Band")
        band = self.drawn("band", headline="Band", style={"band": True})
        self.assertGreater(changed(self.plain, band), changed(self.plain, plain_text)*1.5, "the band darkens the area around the text")
        self.assertEqual(changed(self.plain, band, top=160), 0)
        dark = self.drawn("dark", headline="Band", style={"textColour": "#101010", "outlineColour": "#FFFFFF"})
        self.assertGreater(changed(plain_text, dark, bottom=160), 100)

    def test_accent_colours_one_line_of_several(self):
        accented = self.drawn("accent", headline="First line\nSecond line")
        none = self.drawn("accent-none", headline="First line\nSecond line", style={"accent": "none"})
        first = self.drawn("accent-first", headline="First line\nSecond line", style={"accent": "first"})
        last_rows, first_rows = rows(none, accented), rows(none, first)
        self.assertTrue(last_rows and first_rows)
        self.assertGreater(last_rows[0], first_rows[1], "the accent is on the last line by default, on the first when asked")

    @unittest.skipUnless(MALAYALAM_FONT, "no Malayalam font is installed")
    def test_malayalam_headline_is_drawn_in_a_malayalam_font(self):
        family = thumbnail.FONTS[thumbnail._malayalam_font()]["family"]
        line = thumbnail.subtitle_script(MALAYALAM, {"size": "small"}).strip().split("\n")[-1]
        self.assertIn("{\\fn%s\\b1}%s{\\fnArial\\b1}" % (family, MALAYALAM), line)
        picture = self.drawn("malayalam", headline=MALAYALAM)
        self.assertGreater(changed(self.plain, picture, bottom=160), 400)
        self.assertEqual(changed(self.plain, picture, top=160), 0)
        latin_only = self.drawn("latin-box", headline="x")
        self.assertGreater(changed(self.plain, picture), changed(self.plain, latin_only)*4, "more than a missing-glyph box was drawn")

    @unittest.skipUnless(MALAYALAM_FONT, "no Malayalam font is installed")
    def test_mixed_language_headline(self):
        family = thumbnail.FONTS[thumbnail._malayalam_font()]["family"]
        script = thumbnail.subtitle_script("Kerala മലയാളം News", {"uppercase": True, "size": "small"})
        line = script.strip().split("\n")[-1]
        self.assertIn("Kerala {\\fn%s\\b1}മലയാളം{\\fnArial\\b1} News" % family, line, "uppercase is ignored beside Malayalam")
        self.assertIn("Style: Headline,Arial,", script)
        picture = self.drawn("mixed", headline="Kerala മലയാളം News")
        english = self.drawn("mixed-english", headline="Kerala News")
        self.assertGreater(changed(self.plain, picture, bottom=160), changed(self.plain, english, bottom=160))
        chosen = self.drawn("mixed-chosen", headline="Kerala മലയാളം News", style={"font": thumbnail._malayalam_font()})
        self.assertGreater(changed(self.plain, chosen, bottom=160), 300)
        self.assertNotIn("\\fn", thumbnail.subtitle_script("Kerala മലയാളം News", {"font": thumbnail._malayalam_font()}).split("\n")[-2])

    def test_malayalam_display_repair_is_applied(self):
        lines, _ = thumbnail.headline_lines("ചിി വന്നു")              # a doubled vowel sign the recogniser produces: drawn once
        self.assertEqual(lines, ["ചി വന്നു"])

    def test_long_headline_wraps_inside_the_margins(self):
        headline = "This is a much longer headline than usual and it has to wrap"
        lines, size = thumbnail.headline_lines(headline)
        self.assertEqual(" ".join(lines), headline)
        self.assertTrue(2 <= len(lines) <= 3)
        self.assertTrue(thumbnail.MINIMUM_SIZE <= size <= thumbnail.SIZES["medium"])
        picture = self.drawn("long", headline=headline)
        first, last = rows(self.plain, picture)
        self.assertGreater(last-first, 40, "more than one line was drawn")
        self.assertEqual(changed(self.plain, picture, right=12), 0, "nothing in the left margin")
        self.assertEqual(changed(self.plain, picture, left=258), 0, "nothing in the right margin")
        self.assertEqual(changed(self.plain, picture, top=160), 0)
        self.assertEqual(thumbnail.headline_lines("Short")[0], ["Short"])
        self.assertEqual(thumbnail.headline_lines("One\nTwo\nThree\nFour")[0], ["One", "Two", "Three Four"], "never more than three lines")
        self.assertEqual(thumbnail.headline_lines("shout", {"uppercase": True})[0], ["SHOUT"])
        with self.assertRaisesRegex(ValueError, "does not fit on three lines"):
            thumbnail.headline_lines("word "*39)
        with self.assertRaisesRegex(ValueError, "too long"):
            thumbnail.headline_lines("x"*201)
        with self.assertRaisesRegex(ValueError, "does not fit"):
            thumbnail.headline_lines("Supercalifragilisticexpialidocious"*2)

    @unittest.skipUnless(MALAYALAM_FONT, "no Malayalam font is installed")
    def test_long_malayalam_headline_stays_inside_the_margins(self):
        headline = "ക്രിസ്മസ് സ്പെഷ്യൽ അഭിമുഖം ഇന്ന് രാത്രി എട്ട് മണിക്ക്"
        self.assertLessEqual(len(thumbnail.headline_lines(headline)[0]), 3)
        picture = self.drawn("long-malayalam", headline=headline, style={"size": "large"})
        self.assertGreater(changed(self.plain, picture, bottom=200), 800)
        self.assertEqual(changed(self.plain, picture, right=12)+changed(self.plain, picture, left=258), 0)
        self.assertEqual(changed(self.plain, picture, top=200), 0, "three lines at most")

    def test_override_tags_in_the_headline_are_drawn_as_text(self):
        for headline in ("{\\fs300}A", "{\\pos(540,1800)}B", "{\\an2}C", "a\\Nb", "{\\p1}m 0 0 l 1080 0 1080 1920 0 1920{\\p0}"):
            line = thumbnail.subtitle_script(headline).strip().split("\n")[-1].split(",", 9)[9]
            blocks = re.findall(r"(?<!\\)\{[^}]*\}", line)
            self.assertTrue(blocks and all(re.fullmatch(r"\{\\1c&H[0-9A-F]{6}&\}", block) for block in blocks), line)
        self.assertTrue(thumbnail.subtitle_script("a\\Nb").strip().endswith("&}a\\⁠Nb"), "a typed backslash-N is not a line break")
        big = self.drawn("inject-size", headline="{\\fs300}A")
        first, last = rows(self.plain, big)
        self.assertLess(last, 85, "the text is one ordinary line, not 300 px tall")
        self.assertGreater(changed(self.plain, big, bottom=85), changed(self.plain, self.drawn("inject-letter", headline="A"), bottom=85)*2,
                           "the braces and the tag are drawn as characters")
        for name, headline in (("inject-pos", "{\\pos(540,1800)}B"), ("inject-align", "{\\an2}C"), ("inject-draw", "{\\p1}m 0 0 l 1080 0 1080 1920 0 1920{\\p0}")):
            picture = self.drawn(name, headline=headline)
            self.assertGreater(changed(self.plain, picture, bottom=160), 100)
            self.assertEqual(changed(self.plain, picture, top=200), 0, headline)
        one_line = rows(self.plain, self.drawn("inject-break", headline="a\\Nb"))
        two_lines = rows(self.plain, self.drawn("real-break", headline="a\nb"))
        self.assertGreater(two_lines[1]-two_lines[0], (one_line[1]-one_line[0])*1.5, "only a real newline breaks the line")

    def test_invalid_styles_are_refused(self):
        for colour in ("red", "#FFF", "#GGGGGG", "FFFFFF", "&H00FFFFFF", "#FFFFFF}{\\fs200", "#ffffff\n", 16777215, ""):
            for key in ("textColour", "accentColour", "outlineColour"):
                with self.assertRaisesRegex(ValueError, "#RRGGBB", msg=repr(colour)):
                    thumbnail.render(self.tall, 1, self.out/"refused.jpg", headline="x", style={key: colour})
        for style in ({"position": "left"}, {"size": "huge"}, {"font": "Comic Sans"}, {"font": "Arial,100"}, {"logoPosition": "centre"}, {"band": "yes"},
                      {"uppercase": 1}, {"accent": "all"}, {"colour": "#FFFFFF"}, "top"):
            with self.assertRaises(ValueError, msg=repr(style)):
                thumbnail.render(self.tall, 1, self.out/"refused.jpg", headline="x", style=style)
        with self.assertRaises(ValueError):
            thumbnail.render(self.tall, 1, self.out/"refused.jpg", headline=12)
        self.assertFalse((self.out/"refused.jpg").exists())
        thumbnail.render(self.tall, 1, self.out/"lowercase.jpg", headline="x", style={"textColour": "#ff00aa", "font": None})

    def test_times_outside_the_clip_are_refused(self):
        for seconds in (-1, float("nan"), float("inf"), "1", None, True, 60):
            with self.assertRaises(ValueError, msg=repr(seconds)):
                thumbnail.render(self.tall, seconds, self.out/"refused-time.jpg")
        self.assertEqual(dimensions(thumbnail.render(self.tall, 2.0, self.out/"last.jpg"))[:2], (1080, 1920), "the very end gives the last frame")
        with self.assertRaises(ValueError):
            thumbnail.render(self.folder/"missing.mp4", 1, self.out/"refused-time.jpg")

    def test_logo_changes_only_its_corner(self):
        # A 64 x 32 logo is drawn 220 x 110, 56 px from the edges: at a quarter size 55 x 28, 14 from the edges.
        corners = {"top-left": (14, 14), "top-right": (270-14-55, 14), "bottom-left": (14, 480-14-28), "bottom-right": (270-14-55, 480-14-28)}
        for position, (left, top) in corners.items():
            picture = self.drawn("logo-"+position, logo=self.logo, style={"logoPosition": position})
            inside = changed(self.plain, picture, left-2, top-2, left+57, top+30)
            self.assertGreater(inside, 55*28*0.8, position)
            self.assertEqual(changed(self.plain, picture), inside, f"{position}: something changed outside the logo's corner")
        default = self.drawn("logo-default", logo=self.logo)
        self.assertEqual(changed(default, self.drawn("logo-top-right", logo=self.logo, style={"logoPosition": "top-right"})), 0)
        both = self.drawn("logo-headline", headline="With a logo", logo=self.logo, style={"logoPosition": "bottom-left"})
        self.assertGreater(changed(self.plain, both, bottom=160), 200)
        self.assertGreater(changed(self.plain, both, top=400, right=80), 1000)

    def test_logo_must_be_a_png(self):
        fake = self.folder/"fake.png"
        fake.write_text("ffconcat version 1.0\nfile 'tall.mp4'\n", encoding="utf-8")
        for logo in (fake, self.folder/"missing.png", self.tall):
            with self.assertRaisesRegex(ValueError, "logo"):
                thumbnail.render(self.tall, 1, self.out/"refused-logo.jpg", logo=logo)


class Fonts(unittest.TestCase):
    def test_fonts_are_only_available_when_their_file_exists(self):
        listed = thumbnail.fonts()
        self.assertEqual({font["id"] for font in listed}, {"arial", "noto", "sangam", "nirmala"})
        for font in listed:
            self.assertEqual(set(font), {"id", "label", "family", "malayalam", "available"})
            exists = any((folder/name).is_file() for folder in thumbnail.caption_metrics.font_folders() for name in thumbnail.FONTS[font["id"]]["files"])
            self.assertIs(font["available"], exists, font["id"])
        self.assertEqual({font["id"] for font in listed if font["malayalam"]}, {"noto", "sangam", "nirmala"})
        with tempfile.TemporaryDirectory() as folder:
            with patch.object(thumbnail.caption_metrics, "font_folders", lambda: [Path(folder)]):
                self.assertFalse(any(font["available"] for font in thumbnail.fonts()))
                (Path(folder)/"Nirmala.ttc").write_bytes(b"")
                self.assertEqual([font["id"] for font in thumbnail.fonts() if font["available"]], ["nirmala"])
                self.assertEqual(thumbnail._malayalam_font(), "nirmala")
                self.assertEqual(thumbnail._malayalam_font("sangam"), "nirmala", "a chosen font that is not installed falls back to one that is")
                (Path(folder)/"NotoSansMalayalam-SemiBold.ttf").write_bytes(b"")
                self.assertEqual(thumbnail._malayalam_font(), "noto")
                self.assertEqual(thumbnail._malayalam_font("nirmala"), "nirmala")

    def test_empty_headline_has_no_script(self):
        for headline in ("", "   ", "\n\n", "​"):
            self.assertIsNone(thumbnail.subtitle_script(headline))


if __name__ == "__main__":
    unittest.main()
