"""ASS styles with bounded values and portable font-family selection."""
import re

TEMPLATES = {
    "minimal": dict(size=60, stroke=4, shadow=2, position="lower", color="#ffffff", activeColor="#ffe174"),
    "karaoke": dict(size=66, stroke=4, shadow=2, position="lower", color="#ffffff", activeColor="#ffff00"),
    "bold": dict(size=80, stroke=6, shadow=3, position="middle", color="#ffffff", activeColor="#fbce61"),
    "dynamic": dict(size=72, stroke=5, shadow=2, position="lower", color="#ffffff", activeColor="#9effbf"),
}
# Readability over bright footage (UIX-035): a 4 px outline on Minimal and a 2 px drop shadow at 69% black on the
# light templates. Measured on real bright frames, the ring around the letters goes from luma 103 to 72; dark frames
# are unchanged. The editor preview draws the same outline and shadow (caption-review.tsx, studio.css).
SHADOW_ALPHA = "50"
POSITIONS = {"lower":(2,300), "middle":(2,655), "upper":(8,245)}
# Automatic placement may also use these. Each is (ASS alignment, vertical margin) on the 1080 x 1920 canvas.
# "seam" centres two lines on the join of a two-person split (y = 960), between the upper subject and the lower one.
PLACEMENTS = dict(POSITIONS,**{"lower-edge":(2,220), "upper-edge":(8,150), "raised":(2,480), "dropped":(8,420),
                               "seam":(2,885)})
# `malayalamFont` (CAP-023): the font Malayalam is drawn in ("noto" or "sangam", engine/caption_metrics.py). A style that
# has it is fitted by measured widths; a style without it is laid out as before.
STYLE_FIELDS = {"template","font","size","stroke","shadow","position","color","activeColor","wrap","malayalamFont"}
MALAYALAM_FONTS = ("noto","sangam")


def settings(value):
    if value is None:
        value = {}
    if not isinstance(value, dict) or set(value)-STYLE_FIELDS:
        raise ValueError("Invalid caption styling fields")
    template = value.get("template","karaoke")
    if not isinstance(template,str) or template not in TEMPLATES:
        raise ValueError("Unknown caption template")
    style = dict(TEMPLATES[template],template=template,font="Arial",wrap="smart") | value
    if not isinstance(style["font"], str) or not re.fullmatch(r"[\w -]{1,70}",style["font"]):
        raise ValueError("Invalid caption font family")
    if style["position"] not in (*POSITIONS,"auto") or style["wrap"] not in ("smart","even"):
        raise ValueError("Invalid caption position or wrapping")
    if "malayalamFont" in style and style["malayalamFont"] not in MALAYALAM_FONTS:
        raise ValueError("Unknown Malayalam caption font")
    for name,lo,hi in (("size",24,105),("stroke",0,12),("shadow",0,10)):
        if type(style[name]) is not int or not lo<=style[name]<=hi:
            raise ValueError(f"Invalid caption {name}")
    for field in ("color","activeColor"):
        if not isinstance(style[field],str) or not re.fullmatch(r"#[0-9a-fA-F]{6}",style[field]):
            raise ValueError("Caption colours must be #RRGGBB")
    return style


def bgr(color):
    return (color[5:7]+color[3:5]+color[1:3]).upper()


def header(style):
    # "auto" is decided per cue. The style itself keeps the template's own position as the fallback.
    align,margin = POSITIONS[TEMPLATES[style["template"]]["position"] if style["position"]=="auto" else style["position"]]
    bold = -1 if style["template"] in ("bold","dynamic") else 0
    wrap = 0 if style["wrap"]=="smart" else 3
    return f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: {wrap}
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Clipr,{style['font']},{style['size']},&H00{bgr(style['color'])},&H00{bgr(style['activeColor'])},&H00101010,&H{SHADOW_ALPHA}000000,{bold},0,0,0,100,100,0,0,1,{style['stroke']},{style['shadow']},{align},115,170,{margin},1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
