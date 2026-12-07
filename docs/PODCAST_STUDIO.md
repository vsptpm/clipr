# Edit an English podcast in Clipr Studio

From the Clipr folder in Windows PowerShell, run `.\.venv\Scripts\python.exe -m studio`. The launcher opens Studio at `http://127.0.0.1:3011`. If Studio is already running, open that address directly.

On macOS, follow [native setup](MACOS_SETUP.md), then run `./start.sh` from the Clipr folder. The local address and editing steps are the same. The Mac uses a fresh database; no Windows projects are migrated. Supplied subtitles work now; local recognition needs the existing approved model transferred from Windows.

The Windows personal alpha is enabled. First-time local recognition is estimated at 20–30 minutes per source hour. Reusing attached subtitles or a matching cached transcript can avoid recognition. The ten-minute MVP performance target remains open. [Personal alpha status](PERSONAL_ALPHA.md)

1. Choose **Use a local podcast**. Pick an authorised MP4 or MOV, confirm you have permission, and create the project. Studio reads the source duration from the video when the browser supports the file. Enter it in seconds or `h:mm:ss` if needed. A public YouTube URL is optional for a local project.
2. Attach a timed SRT or WebVTT under **Source assets** if you have one. Otherwise Studio uses the installed English speech model when available. The application keeps completed transcript stages so retries can reuse work.
3. For local work, open **Source assets → Build local transcript**. When processing finishes, return to **Source assets** to download the timed JSON. **Import an existing analysis** opens a saved candidate report. These actions stay on your computer.
4. For an approved Gemini run, choose **Highlights from transcript** (under **Project actions** on a short YouTube project). Confirm permission to send the exact transcript to Gemini, including all speakers, audience contributions and third-party material. Studio sends the transcript text. Review the applicable data-use terms first. The Mercatus validation source remains local-only. No live validation run is currently approved. [Gemini unpaid-service terms](https://aistudio.google.com/docs/terms#unpaid-services)
5. Open **Processing** to check transcript and highlight progress. **Retry unread parts** retries failed windows. **Continue without failed parts** skips failed recognition chunks and identifies those unrecognised source intervals. A cancelled job can reuse completed stages when retried.
6. Preview a recommendation, open **Edit**, and adjust its source boundaries, framing and captions. Save, approve the clip and choose **Export MP4**. Play the finished file to check the cut, caption timing and audio before sharing.

The local transcript and additional consent controls are active in the running Windows alpha.

## Stories from saved roles

After building a transcript, open **Source assets → Assemble a story from saved sentence roles** and download the transcript rows. A saved role file has the same `transcriptFingerprint`, an optional `title`, and the saved `response` containing `complete` and the ordered `rows` array. Each role row has an `id`, `role`, `essential` and earlier prerequisite IDs in `needs`. IDs and timing are looked up against the matching saved transcript. Studio refuses missing essential roles, unresolved context, unread intervals and cuts beyond the selected story budget.

The default story budget is 60 seconds. To use 90 seconds, choose it in **Advanced analysis settings** during project setup. **Assemble story** adds an editable Story recommendation without a provider request. The existing highlight stays available.

## Experimental shot framing

With the existing local YuNet model configured through `CLIPR_FACE_MODEL`, open a highlight and choose **Plan shot framing (experimental)**. Clipr analyses only the selected range, up to two minutes, then opens an editable Story with a segment per shot. The Story editor retains the manual layout controls. Clips with more than eight detected shots need a shorter selected range. Check the final export preview for picture and caption placement.

## Duration and validation

The extended policy is controlled by `CLIPR_LONG_FORM=1`. English transcript projects and local media can run up to 240 minutes. Native YouTube analysis and non-English Studio projects stay at 60 minutes. Standard highlight duration settings stay the same. The standalone subtitle-import command keeps its existing four-hour ceiling. [Sprint 7 baseline](SPRINT_7.md) · [Alpha rollout](PERSONAL_ALPHA.md)

## Download a YouTube source

Create the YouTube project first, then open **Source assets → Download from YouTube**, choose a maximum resolution and confirm permission to download and edit it. Use **Processing** to cancel or retry. Once the video is attached, local transcripts and export use that copy. This action does not start AI analysis or confirm external-processing rights. [Limits, setup and verification](STUDIO.md#download-an-authorised-youtube-source-src-001). The downloader controls are active on the Mac after the approved restart. Other running installations need their own authorised update/restart.
