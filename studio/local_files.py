"""Local-files-only mode (DSC-012): `CLIPR_LOCAL_FILES_ONLY=1` turns off every way Clipr reaches YouTube outside the
official API. Off by default, so existing behaviour is unchanged.

When on, Studio refuses: new projects from a YouTube link; source downloads (yt-dlp); the title lookup (YouTube's
oEmbed endpoint); the early language lookup (yt-dlp reading the watch page); and native analysis, which hands a
YouTube URL to Gemini. The worker refuses the same jobs if they were queued earlier. Local recordings, local
transcripts, highlights from local media, editing and rendering keep working. See docs/LOCAL_FILES_ONLY.md.
"""
import os

ENV = "CLIPR_LOCAL_FILES_ONLY"
REASON = ("Clipr is in local-files-only mode: YouTube links, downloads and lookups are turned off. "
          "Open a recording from this computer instead.")


def enabled():
    return os.environ.get(ENV) == "1"
