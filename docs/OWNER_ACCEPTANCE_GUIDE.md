# Owner acceptance guide · December 14 personal MVP

December 10, 2026, after sprint 20. This guide is for the owner. It covers the live Studio, how to use it day to day, what to try during acceptance testing, its known limits and the decisions that are still open. [Sprint 20](SPRINT_20.md) · [Sprint 18](SPRINT_18.md) · [Roadmap](ROADMAP.md) · [Release plan](MVP_RELEASE_PLAN.md)

## Where it runs

- **Studio:** http://127.0.0.1:3011 (API on port 8010, plus a background worker). It runs build `1c8d833` (sprints 19 and 20 plus the final UI polish), started on December 10 after an approved restart, and its health was checked then.
- **Start it after a reboot** from the project folder:
  - macOS: `./start.sh`
  - Windows: `start.cmd`

  The first start after an update rebuilds the web interface, which takes about a minute.
- **Stop it** with Ctrl+C in the launcher window. Wait until the Processing tab shows no running job first.
- **Data** lives in `storage/studio/`, outside Git: the database, downloaded sources and exports. A backup taken after the latest shutdown is at `storage/validation/polish/restart-1c8d833/studio-after-shutdown.sqlite3`, and one taken before the caption rebuild at `storage/validation/sprint20/activation/studio-before-caption-rebuild.sqlite3`.

## Daily use in brief

1. **New project.** Paste a YouTube link and choose the spoken language. Use Malayalam for your vlogs, or Auto.
2. **Get the source.**
   - On the Source assets tab, tick the permission box and click Download. 480p is the recommended working copy.
   - The bar shows the percentage, MB downloaded, speed and time left. While yt-dlp prepares, it shows "Preparing download" instead.
   - You can also attach a matching file you already have.
3. **Watch and mark.**
   - The player shows the whole source with its position, resolution and file size. Sizes use decimal MB, as Finder and Explorer do.
   - **Mark a moment** takes the current time range and creates one of two clip types:
     - **Visual moment:** no captions.
     - **Clip with captions:** captions come from the transcript.
4. **Analyse.**
   - **Analyse** finds highlights.
   - With Gemini it asks for consent first and uses the free tier.
   - With **Build complete clips locally** ticked, no provider is called.
   - Clips that need a human decision appear under **Needs review**. Expand "Concerns" on a card to see why.
5. **Edit.** Open a clip. The editor has four tabs:
   - **Video:** title, and start and end in source time.
   - **Layout:** Automatic, Crop, Whole picture (blurred background) or Split screen.
     - The crop position slider is here.
     - **Split screen** previews the two stacked panels.
     - **Automatic** shows "Automatic layout not calculated · whole picture shown" until you click **Preview automatic layout**. The preview then shows what the export will do: a crop that follows people, the whole picture, or a split.
   - **Captions:**
     - edit the text and timing;
     - **Rebuild captions** recreates them from the transcript and keeps your manual edits where it can;
     - estimated timing is marked on the clip card.
   - **Audio:** loudness normalisation and soft cuts.
6. **Approve and export.**
   - Approve the clip, then **Export**.
   - The bar shows the percentage, the seconds rendered of the total, and time left.
   - The finished MP4 is 1080 × 1920 and can be downloaded or shown in its folder.
7. **Undo.**
   - Exports and downloads can be cancelled and retried from the Processing tab.
   - Rejecting a clip can be undone with Undecide or Approve on its card.
   - Source files are never changed.

## What to try during acceptance

- A new podcast or vlog from URL to export, using the steps above.
- **Paalukachal** (your project): two of its clips were rejected on December 10 after the restart, from a browser session before the acceptance run. That looks like your own review. If it was not, both can be restored: "[Sprint 15 check] Visual moment" `7812a008` and clip `10525240`.
- Automatic layout on a vlog cut with two people: preview it, then export, and compare.
- Rebuilding captions on a Malayalam clip.
- The acceptance check project **"[Sprint 18 acceptance check] 2026-12-10T11:36"** is a test project created by the workflow script. You can delete it from the project menu.

## Pages that need your input

All three pages are local files. Open them in a browser straight from the project folder.

| Page | Path | What it needs |
| --- | --- | --- |
| Blind review, 22 English v2 candidates (EDT-018) | `storage/validation/sprint14/blind-review/review.html` | Rate each excerpt without seeing which system made it. This calibrates the verifier. |
| Blind review, hybrid 90 s candidates (EDT-018, EVL-016) | `storage/validation/sprint14/blind-review-hybrid/review.html` | 15 excerpts: 2 recommended, 10 review, 3 held back, shown blind |
| Malayalam reference transcription (CAP-012) | `storage/validation/reference/vlog-730ee996/transcribe.html` | Type what is said in three short excerpts, starting from the recogniser's draft if you like. It saves `reference.txt`, which is the first independent measure of Malayalam accuracy. |

The excerpts come from NASA HWHAP 418 and are for internal evaluation only.

## Fresh acceptance test (sprint 20)

The live Studio now runs sprints 19 and 20 plus the final UI polish (`1c8d833`). The six old Paalukachal caption sequences were rebuilt with your approval. Your decisions, exports and the approved clip are unchanged.

1. **Paalukachal clip list.** Check the counts (1 approved, 9 rejected) and that **Rejected** is collapsed. Open it, give reasons on a rejected clip if you wish, and use **Undecide** to bring one back.
2. **Rebuilt captions.** Open a rebuilt clip, such as "വെൽക്കം ടോ…" or "പ്ലാന ഒന്നും…", in the editor. Every caption should be one or two lines, placed as in the approved clip.
3. **Fresh clips.** Analyse a project with **Build complete clips locally**, or make a manual clip. These are built by the current engine, and they are the clips to judge it by. Look at their endings and captions. Paalukachal's 1-of-10 result describes clips built before the sprint 19 fixes.
4. **Reject with reasons** where something is wrong. The reasons are kept apart from the clip.
5. **CC and labels.** Use **CC** on the preview to hide captions while watching. New clips are marked **New** and start on Automatic layout.

## After sprint 20 (live)

- **Never more than two lines.** A caption too long for two lines is shown as several two-line screens in the preview and the export. The saved text is not changed. Exceptions: a single word wider than two lines, text with its own line breaks, and overlay text.
- **Automatic layout for new clips.** Newly built clips start on Automatic layout. Change it in the editor's Layout tab. Existing clips keep the layout they have.
- **CC in the preview.** A **CC** button on the preview monitor hides or shows captions while you watch. It saves nothing and does not change the export. An exported MP4 has its captions burned in.
- **New and earlier clips.** Cards say **New** for clips built by the current version, **Earlier version** for clips built before it, and **Development check** for test work. A note above the list says when decisions on earlier clips should not be read as how the current engine performs.
- **Caption readability.** Captions now have a slightly firmer dark edge, so they stay readable over bright scenes. Size, colour and position are unchanged. Exported MP4s you already have keep the old look; a re-export uses the new edge. The preview now draws captions at exactly the export's size.

## After sprint 19 (live since sprint 20)

- **Old captions.** Six rejected Paalukachal clips still hold captions from before two-line screens. A banner offers **Rebuild old captions**. It never touches edited captions, exported clips or decisions. A single clip can be rebuilt from its editor.
- **What you see is what you export.** The editor preview draws captions at the export's size, position and line break. A screen on two lines in the preview is two lines in the MP4.
- **Rejecting.** A rejected clip can carry optional reasons (Poor opening, Poor ending, Missing context, Caption issue, Framing issue, Uninteresting moment, Other). Rejected clips are collapsed under **Rejected** and never deleted. **Undecide** brings one back.
- **Counts** above the list: recommended, need review, approved, rejected. An approved clip no longer says "Needs review"; the checker's original notes stay under "Checker's notes".
- **Endings** of newly built clips stop where speech pauses. A clip that still ends mid-sentence says so on its card.

## Known limitations

- **Gemini analysis is unreliable at the moment.** The free-tier capability check answered 503 twice (PRV-012). Local analysis with "Build complete clips locally" always works, but it finds fewer and plainer clips.
- **Late payoffs are often missed.** Clipr cannot yet reliably find a late reveal, such as the finished dish or the boil-over, without help. Mark those moments by hand. Without a model, a clip can stop just before the visual event it leads to (EDT-023).
- **Topic changes at the end.** A clip can close on the first words of the next topic (EDT-024). A clip can only end at the end of a recogniser row, even where the row has a long pause inside it (EDT-022).
- **Malayalam accuracy is unmeasured on your speech.** Recognition uses Sherpa locally. Caption timing is estimated per line, not per word, and is marked as estimated.
- **Automatic layout is previewed only on request.** Automatic is planned when you click Preview, which takes a few seconds per cut. The plan is not saved with the clip. A changed cut is planned again, and the export plans for itself in the same way.
- **The download total can differ slightly from the final file.** It comes from YouTube's format sizes: 83.9 MB shown against an 84.3 MB file after merging. Sources without exact sizes show "Preparing download" and the MB staged, with no percentage.
- **Editor tabs were not regrouped (UIX-022).** Sprint 18 reviewed the four tabs. They are consistent across both editors and hold related controls, so they were left as they are. Captions already saved with estimated timing carry the note on the clip card, but not in the Captions tab. Say if any control is hard to find.
- **No AI score is shown on cards on purpose.** The method and the review reason are shown instead. AI readings are not human ratings.
- **Windows** is supported by `start.cmd` and list-based subprocess calls, but sprint 18 was verified on macOS only.

## Release-critical decisions for the owner

1. **Gemini (PRV-012).** Approve a fresh capability check, 1 request with a 2,000-token reservation, when the free tier recovers. The NASA run behind it is a separate approval: 3 requests and up to 27,500 input tokens. Alternatively, accept local-only analysis for the personal release.
2. **Hybrid route.** Decide whether "Gemini nominates, local constructs" is acceptable as the default.
3. **Blind ratings (EDT-018).** Complete the blind pages above. Without them the verifier's calibration rests only on AI readings.
4. **Malayalam references (CAP-012).** Complete the transcription page. Without it Malayalam captions stay unmeasured.
5. **Editor tabs (UIX-022).** Keep the current four tabs (Video, Layout, Captions, Audio), rename them Cut, Picture, Captions and Sound as planned, or name the controls to move.
6. **Further restarts.** Any fix found during acceptance needs another approved idle restart to go live.
