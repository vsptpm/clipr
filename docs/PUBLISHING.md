# Publishing package

Tasks: PUB-001 to PUB-008 in [ROADMAP.md](ROADMAP.md). Built December 15, 2026 on the Windows computer.

**State: implemented and offline verified.** No request has been sent to Gemini with this prompt yet (PUB-007). Nothing here has been reviewed by the owner.

The publishing package covers the work between a finished clip and a manual upload to YouTube Shorts: the text, a thumbnail, and one set of files with one name. Clipr does not upload, does not sign in to YouTube and has no search or trend data.

## Use it

1. Export the clip as usual.
2. In the export preview choose **Publishing package**. The text can also be prepared before an export; the thumbnail and the package need one.
3. Choose the language and the brand profile, then **Write text with Gemini**. Clipr asks first: the clip's words and the source title are sent to Google in one request.
4. Edit anything. Edits are saved as you type and marked "Edited by you".
5. Pick a frame, type or choose a headline, **Make thumbnail**.
6. **Download package (ZIP)** or **Save to a folder**.

Brand profiles are under Settings.

## What is written, and from what

One request per generation (`engine/publishing.py`, prompt version `publishing-v1`), on the same Gemini route and ledger as transcript highlights.

| Sent to the model | Not sent |
| --- | --- |
| The words spoken in each kept part of the edit, in output order | Parts the edit removed |
| The source video's recorded title and the channel name, when known | The source URL, the clip title, the project title |
| The channel name and default hashtags of the brand profile | Video or audio |

The words are the clip's own captions, which the owner may have corrected. A part without captions is read from the project's stored transcript. A clip with neither is refused: there is nothing to write from.

| Field | Rule |
| --- | --- |
| Titles | Exactly three, 100 characters at most, each with a supporting phrase from the clip |
| Description | The model's body, then the credit line, the brand footer and the hashtags, added by code; 5,000 characters at most |
| Hashtags | Model hashtags, then the brand's defaults; 15 at most |
| Tags | 500 characters in total, commas included |
| Suggested search phrases | Suggestions only. Clipr has no search-volume data and never claims any |
| Pinned comment | 1,000 characters at most |
| Thumbnail headlines | Three, 40 characters at most, each with a supporting phrase |
| Source attribution | Written by code from the brand's format and the recorded source details. Never written by the model |

Languages: Malayalam, English, or the Malayalam and English mix a Malayalam channel writes in.

## Grounding checks

The model is told to use only the supplied material. The answer is then checked by code:

- A title or headline whose supporting phrase is not in the clip's words gets a warning.
- A number of two or more digits that the material does not contain gets a warning.
- Links and @handles the material does not contain are removed, with a warning.
- Sentences that claim permission, a licence or copyright are removed from the description and the pinned comment, and flagged in titles.
- Tags, phrases and hashtags that claim popularity ("trending", "most searched") are dropped.
- Text in the wrong script for the chosen language gets a warning.
- An answer over a limit is asked for once more; after that it is cut at a word and flagged.

Warnings are shown under "Check before publishing" and travel in the package. **These checks are narrow.** A supporting phrase shows that the words are in the clip, not that the title follows from them. The number and phrase checks are literal. Read the text before publishing.

Attribution credits the source. It is not permission to use the material, and the package's text file says so.

## Edits, regeneration and stale text

- A field you changed is yours. Writing again offers **Keep my edits** or **Replace my edits**; nothing is replaced silently.
- Text is stored per clip in the Studio database and survives restarts.
- The stored text remembers what it was written from: the kept parts and their words. When those change, the text is marked out of date and kept. A change of layout, captions' appearance or title does not mark it.
- A saved answer is reused, with no request, when the edit revision, the kept content, the language, the platform, the brand and the prompt version are all the same. Asking again for an edit that already has text sends a new request, because the point is new wording.

## Thumbnails

`studio/thumbnail.py`. A thumbnail is a frame of the exported video, so it shows what the viewer will see.

- Candidate frames: 48 samples scored for exposure, sharpness and steadiness. Near-black frames, frames within 0.35 s of a cut between kept parts and frames in the middle of a dissolve are avoided. Any time can be chosen by hand.
- The headline is drawn by libass through FFmpeg with complex shaping, the same path as burned captions, so Malayalam conjuncts are joined. No image service is used and no dependency was added.
- Fonts come from the computer. On this Windows computer Malayalam is drawn with Nirmala UI.
- Output: 1080 × 1920 JPEG. The brand profile supplies colours, position, size and an optional PNG logo.

## Brand profiles

Stored in the database: channel name, default language, default hashtags, description footer, attribution format (`{title}`, `{channel}`, `{url}`), thumbnail style and logo. The first profile, Second Cut Studio, is written once as ordinary data. It can be edited or deleted, and nothing in the code refers to it afterwards.

## The package

`studio/package.py`. Files share one stem:

| File | Content |
| --- | --- |
| `<name>.mp4` | The exported video, copied byte for byte. Nothing is rendered |
| `<name>.jpg` | The thumbnail, when one was made |
| `<name>.srt` | The captions as exported, in output time, when the clip has any |
| `<name>.json` | Every field, the source details, warnings, and how the text was generated |
| `<name>.txt` | The same for pasting into YouTube |

A ZIP is downloaded through the browser. A folder is written to `CLIPR_EXPORT_DIR`, or to `exports` in Studio's storage folder when that is not set. A folder that exists is never overwritten: the next one is `-v2`, `-v3`.

A clip without an export is refused. Changing text, the thumbnail or the file name never re-exports the video and never changes the clip's revision or stored media path.

## File names

The default name is the chosen publishing title, else the clip's title, else the project's title. Characters that file systems refuse are removed, Malayalam is kept whole, and clips of one project with the same title get `-v2`, `-v3`. The owner can type a name in the export preview or the workspace. **Download MP4** now saves under this name instead of `media.mp4`; the address used for playback is unchanged.

## Usage and time

| | Figure | Kind |
| --- | --- | --- |
| Gemini requests made while building | 0 | Recorded: tests and sandbox used saved answers, and the sandbox ledger was empty |
| Requests per generation | 1, or 2 when the first answer breaks a limit | By design |
| Reservation for about 60 s of speech | about 3,900 tokens Malayalam, 2,600 English | Estimate from prompt size, not measured |
| Candidate frames, 30 s 1080 × 1920 clip | 0.9–1.2 s, 4.9 s on a cold first call | Measured on a generated test clip |
| Thumbnail render | 0.4–0.9 s | Measured on the same clip |

Actual tokens and seconds of each generation are stored with the text and shown in the workspace and on the Processing tab.

## Limitations

- The prompt has never met a live model (PUB-007).
- One text job per project at a time.
- The description is composed once. Editing hashtags or the credit afterwards does not change it.
- The source channel is not recorded by Clipr and must be typed for the credit line to name it.
- The export folder cannot be chosen in the interface.
- Malayalam headline widths are estimated for Nirmala UI, so long headlines wrap a little early.
- Only YouTube Shorts limits are known.

## Tests

```powershell
python -m unittest tests.test_publishing_metadata tests.test_publishing_package tests.test_publishing_thumbnail tests.test_publishing_studio
python tests/run_browser_regression.py publishing
```

`CLIPR_STUDIO_PUBLISHING_ANSWERS` names a JSON file of saved answers, keyed by language, used instead of any provider. It exists for tests and the browser sandbox.
