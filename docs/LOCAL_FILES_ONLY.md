# Local-files-only configuration (DSC-012)

December 11, 2026. Written for the owner, as one of the options for resolving DSC-010. It is not legal advice. Whether this configuration satisfies the YouTube API Services policies is the owner's call, or counsel's.

## Why

The YouTube API Services Developer Policies apply to the whole API Client, not just the Discover module. Two clauses matter here:

- **III.E.1:** no enabling downloads without YouTube's prior written approval.
- **III.I.14:** no technology other than the API Services to retrieve API data or audiovisual content.

Clipr has used yt-dlp and YouTube's public pages since before Discover. While those paths stay available, Discover with a live key probably cannot be used. Local-files-only mode is a hard switch that removes those paths from Studio.

## The configuration

Put these in `.env` (outside Git), then restart the Studio that should use them:

```
CLIPR_LOCAL_FILES_ONLY=1      # refuse every non-API YouTube access (this document)
# CLIPR_DISCOVER_LIVE=1       # leave unset: live Discover requests stay off until DSC-010 is decided
```

Both switches are off by default, so a Studio without them behaves as before. In local-files-only mode, Discover live requests stay off even if `CLIPR_DISCOVER_LIVE=1` is set. Using local-files-only mode together with live Discover would need a separate owner decision under DSC-010.

The running v0.1.0 live Studio (`dc15cbc`) does not have either switch. They exist only on `main` from this commit onwards. The v0.1.1 candidate `3e543f7` does not have them either.

## What is turned off

| Access | Where in the code | What it does | In local-files-only mode |
|---|---|---|---|
| Source download | `POST /api/projects/{key}/download` → `source-download` job → `studio/worker.py` `run_download` → `python -m engine download` (`engine/download.py`, yt-dlp) | Downloads the video and captions from YouTube. The replay heatmap (`engine/replay.py`) comes from the same yt-dlp metadata. | API answers 403. The worker also refuses jobs queued before the switch. |
| New project from a YouTube link | `POST /api/projects` with a `url` | Creates a project tied to a YouTube video ID. Its later steps would download or analyse from YouTube. | 403. Projects without a link (local recordings) are still created. |
| Title lookup | `GET /api/youtube/metadata` → `public_metadata` (YouTube's oEmbed endpoint) | Reads the title and channel name. This is not the Data API. | 403, and no request is sent. |
| Early language lookup (UIX-042) | `GET /api/youtube/language` → `lookup_language_metadata` (yt-dlp `extract_info(download=False)`) | Reads YouTube's watch page and player data for the language. | 403, and no request is sent. |
| Native analysis | `POST /api/projects/{key}/analysis` → worker `analysis` job → `engine/youtube.py` (watch URL passed to Gemini) | Gemini reads the video from its YouTube URL. | API answers 403. The worker refuses queued jobs. |
| Retry of the above | `POST /api/jobs/{key}/retry` | Restarts a failed download or analysis. | 403. |

**What keeps working:**
- creating a project from a recording on this Mac;
- local transcripts and Smart offline highlights;
- Gemini highlights from local media, when the owner consents per project as before;
- editing and rendering;
- Discover in sample mode;
- saved Discover items, presets and notes.

Existing YouTube projects whose source was already downloaded can still be edited and rendered from the local copy.

## Not covered by the switch

These are listed so the owner can decide on them. None of them retrieves audiovisual content from Clipr's server.

1. **Thumbnails and embedded players in the browser.**
   - Project cards for YouTube projects load `https://i.ytimg.com/vi/<id>/mqdefault.jpg` (`apps/web/app/studio.tsx`).
   - The segment preview and the editor use YouTube's official embedded player (`youtube.com/embed`, in `studio.tsx` and `highlight-editor.tsx`).
   - Embedding the official player is the permitted way to show YouTube content.
   - Without YouTube projects, none of these load. Delete or archive old YouTube projects if they should not appear.
2. **Command-line tools.** `python -m engine download …` and `python -m engine youtube …` still work when run by hand. The switch guards Studio only. Do not run them in this configuration.
3. **Discover** uses only the official Data API. It is controlled by its own switch, `CLIPR_DISCOVER_LIVE`.
4. **yt-dlp remains installed.** Removing the dependency would make the switch a build-level guarantee instead of a configuration. That change is larger and is not made here.

## Verification

`tests/test_local_files_and_expiry.py`:
- With the switch off, the title lookup still runs.
- With it on, all six routes answer 403 with the same message. The oEmbed and yt-dlp functions are never called, local projects are still created, and Discover live stays off.
- The worker refuses `source-download` and `analysis` jobs.

The Studio interface was not changed. The YouTube link field is still shown, and a refusal appears as the error message. Hiding the YouTube controls in this mode is DSC-012's remaining interface work.

## Rollback

Remove `CLIPR_LOCAL_FILES_ONLY` from `.env` and restart that Studio.
