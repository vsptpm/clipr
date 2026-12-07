"""Local-only fixture identities from the Mercatus acquisition manifest."""
from engine import highlights

LOCAL_ONLY_VIDEO = "lIRr6C62Hzk"
LOCAL_ONLY_MEDIA = {
    "9c31d8dd000aadc1844844c24b8a79299955eaf4465ef374c4fff35999056246",
    "5520defa2fb49513397e4c8af1100f0ee4e4d8788c9b20dff1530550fe38ff6d",
}
LOCAL_ONLY_ROWS = "2b4d4d5991bb61203df77991"
LOCAL_ONLY_REASON = "This recording is available for local evaluation only. Choose Build local transcript."


def restricted_transcript(document):
    return (document.get("source", {}).get("sha256") in LOCAL_ONLY_MEDIA
            or highlights.fingerprint(highlights.rows(document)) == LOCAL_ONLY_ROWS)
