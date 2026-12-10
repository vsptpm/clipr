"""The editor preview draws captions with the export's size, outline and shadow (UIX-035).

caption-review.tsx keeps its own copy of the template table and studio.css the shadow colour; this pins both to
engine/caption_styles.py so a change to one cannot leave the preview drawing something the export does not burn in.
"""
import re
import unittest
from pathlib import Path

from engine.caption_styles import SHADOW_ALPHA, TEMPLATES, header, settings

WEB = Path(__file__).resolve().parents[1]/"apps"/"web"/"app"


class CaptionStyleParityTests(unittest.TestCase):
    def test_preview_template_table_matches_the_export(self):
        source = (WEB/"caption-review.tsx").read_text(encoding="utf-8")
        table = source[source.index("const TEMPLATE_STYLE"):]
        table = table[:table.index("};")]
        found = {name: dict(size=int(size), stroke=int(stroke), shadow=int(shadow))
                 for name, size, stroke, shadow in re.findall(r"(\w+):\{size:(\d+),stroke:(\d+),shadow:(\d+)", table)}
        self.assertEqual(found, {name: {k: t[k] for k in ("size", "stroke", "shadow")} for name, t in TEMPLATES.items()})

    def test_preview_shadow_colour_is_the_export_shadow(self):
        css = (WEB/"studio.css").read_text(encoding="utf-8")
        colour = re.search(r"--canvas-caption-drop:\s*#000000([0-9a-fA-F]{2})", css).group(1)
        # ASS alpha counts transparency; CSS alpha counts opacity.
        self.assertEqual(int(colour, 16), 255-int(SHADOW_ALPHA, 16))
        self.assertIn(f"&H{SHADOW_ALPHA}000000", header(settings({"template": "minimal"})))

    def test_minimal_keeps_its_look_with_a_firmer_edge(self):
        minimal = TEMPLATES["minimal"]
        self.assertEqual((minimal["size"], minimal["position"], minimal["color"]), (60, "lower", "#ffffff"))
        self.assertEqual((minimal["stroke"], minimal["shadow"]), (4, 2))


if __name__ == "__main__":
    unittest.main()
