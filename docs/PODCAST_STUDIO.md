# Edit an English podcast in Clipr Studio

From the Clipr folder in Windows PowerShell, run `.\.venv\Scripts\python.exe -m studio`. The launcher opens Studio at `http://127.0.0.1:3011`. If Studio is already running, open that address directly.

The Windows personal alpha is enabled. First-time local recognition is estimated at 20–30 minutes per source hour. Reusing attached subtitles or a matching cached transcript can avoid recognition. The ten-minute MVP performance target remains open. [Personal alpha status](PERSONAL_ALPHA.md)

1. Choose **Use a local podcast**. Pick an authorised MP4 or MOV, confirm you have permission, and create the project. Studio reads the source duration from the video when the browser supports the file. Enter it in seconds or `h:mm:ss` if needed. A public YouTube URL is optional for a local project.
2. Attach a timed SRT or WebVTT under **Source assets** if you have one. Otherwise Studio uses the installed English speech model when available. The application keeps completed transcript stages so retries can reuse work.
3. Choose **Highlights from transcript**. On a short YouTube project this is in **Project actions**. In a configured live project the consent dialog explains what goes to Gemini. To work entirely offline, use **Import an existing analysis** to open a saved candidate report.
4. Open **Processing** to check transcript and highlight progress. **Retry unread parts** retries failed highlight windows. **Continue without failed parts** skips failed recognition chunks and identifies those unrecognised source intervals. A cancelled job can reuse completed stages when retried.
5. Preview a recommendation, open **Edit**, and adjust its source boundaries or captions. Approve the result and choose **Export MP4**. The edited captions and audio settings are used for that export.

## Stories from saved roles

After the transcript highlight job completes, open **Source assets → Assemble a story from saved sentence roles** and download the transcript rows. A saved role file has the same `transcriptFingerprint`, an optional `title`, and the saved `response` containing `complete` and the ordered `rows` array. Each role row has an `id`, `role`, `essential` and earlier prerequisite IDs in `needs`. IDs and timing are looked up against the matching saved transcript. Studio refuses missing essential roles, unresolved context, unread intervals and cuts beyond the selected story budget.

The default story budget is 60 seconds. To use 90 seconds, choose it in **Advanced analysis settings** during project setup. **Assemble story** adds an editable Story recommendation without a provider request. The existing highlight stays available.

## Experimental shot framing

With the existing local YuNet model configured through `CLIPR_FACE_MODEL`, open a highlight and choose **Plan shot framing (experimental)**. Clipr analyses only the selected range, up to two minutes, then opens an editable Story with a segment per shot. The Story editor retains the manual layout controls. Clips with more than eight detected shots need a shorter selected range. Check the final export preview for picture and caption placement.

## Duration and validation

The extended policy is controlled by `CLIPR_LONG_FORM=1`. English transcript projects and local media can run up to 240 minutes. Native YouTube analysis and non-English Studio projects stay at 60 minutes. Standard highlight duration settings stay the same. The standalone subtitle-import command keeps its existing four-hour ceiling. [Sprint 7 baseline](SPRINT_7.md) · [Alpha rollout](PERSONAL_ALPHA.md)
