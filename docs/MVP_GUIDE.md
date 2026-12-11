# Clipr personal MVP guide

For the owner's daily use from December 14, 2026, on this Mac. Live build: `dc15cbc`. Technical background is in [STUDIO.md](STUDIO.md); task status is in [the roadmap](ROADMAP.md).

## Daily use

1. **Start:** in Terminal, run `cd ~/Projects/clipr && ./start.sh`. Studio opens at http://127.0.0.1:3011. Leave the Terminal window open. **Stop** with Ctrl+C in that window; projects and exports stay on disk.
2. **New project:**
   - Paste the YouTube URL. The title, channel and duration fill in.
   - Choose the **spoken language**. The form starts on your last choice. If it shows "Suggested: …", that comes from metadata saved by an earlier download, never from the title, and it changes nothing until you click it.
   - Choose the **content category** (Podcast, Interview or Daily vlog).
   - Press **Create project**. **Create & analyse** sends the video to Gemini (it asks first); offline use does not need it.
3. **Download:** Source assets → 480p (recommended) → confirm permission → **Download source video**.
4. **Find clips:** project menu (···) → **Smart offline highlights (opt-in)** → confirm.
   - It transcribes on this Mac first, then suggests up to the requested number of clips, only those that end on a finished thought and make sense alone. Fewer come back when fewer pass.
   - If Smart offline is greyed out, the tooltip says why (usually the spoken language). Fix it under Source assets › Change language.
   - If a **Check the spoken language** banner appears above the project tabs, the language on file disagrees with the video's evidence. Use its button to correct it; nothing changes on its own.
5. **Review:** approve, reject (pick a reason), or open the editor to trim, caption or reframe. Your decisions are the feedback; there is no rating sheet.
6. **Export:** approve, then export (1080 × 1920). Exports are kept under `storage/studio/jobs/`.
7. **Back up** at the end of a working day (below).

## Recommended settings

| Setting | English podcast | Malayalam vlog |
| --- | --- | --- |
| Download | 480p | 480p |
| Spoken language | English | Malayalam (Mixed if a lot of English is spoken) |
| Content category | Podcast or Interview | Daily vlog or Lifestyle |
| Requested clips | 5 | 5 |
| Clip duration | 15–60 s (default) | 15–60 s (default) |
| Layout | Automatic (default for new clips) | Automatic |
| Finder | Smart offline highlights | Smart offline highlights |
| Fallback finder | Highlights without AI (offline) | Highlights without AI (offline) |
| Captions | Karaoke (default) | Karaoke (default) |
| Audio | Normalised loudness (default) | Normalised loudness |

**Notes:**
- **Transcription time:** English is about 11 minutes per hour of audio on this Mac (66 min took 664.7 s, 1.78 GB). Malayalam uses the Sherpa backend; its time on a long vlog is not measured here.
- **Category:** Smart offline does not read the content category. It still sets the AI routes and clip building.
- **Source:** for podcasts, use the downloaded video rather than an uploaded subtitle file (EDT-036).
- **Length limits:** English sources up to 4 hours; other languages up to 60 minutes.

## Known limitations

- **Small evidence base:** Smart offline has 2 of 2 approved clips on one unseen Malayalam vlog, and no owner-rated English podcast yet (EVL-022 pending). This is not a reliability claim.
- **Languages:** Smart offline reads English and Malayalam (and Mixed) only. Hindi and others are refused with the reason; use Highlights without AI.
- **A finished sentence is not always a finished story** (EDT-035): an English clip can end on a sentence that sets up the next point.
- **Uploaded subtitle files are judged too leniently** (EDT-036): nearly every story passes, and introductions can be picked. Prefer the download-and-transcribe path.
- **Language suggestion:** it only appears for a video downloaded before (UIX-042, approved, not built). For a new video, check the language yourself; the conflict banner appears after download if it disagrees. The banner is not yet confirmed on a live project (UIX-039).
- **English transcription** is the slowest step (LFA-014, post-MVP).
- **No viral or hook prediction:** clips are judged on structure (ending, context, opening), not on predicted performance. Most Replayed peaks, when YouTube supplies them, only nominate regions; they never score a clip.
- **Captions:**
  - English uses Whisper Small (about 6.5 % word error on clear speech, much worse with overlapping talk);
  - Malayalam uses the experimental Sherpa model;
  - Mixed speech misses many English words; English loanwords in Malayalam captions can be wrong (LNG-002).
- **Framing:** there is no active-speaker selection (RFM-002); a group crop can cut off a person the detector misses (RFM-007).
- **Silent moments:** silent visual payoffs (a reveal with no speech) are not found by the offline finders.
- **Gemini transcript route:** blocked since sprint 15 (PRV-012). Everything above works without Gemini.
- **No automatic backup:** run the backup below.

## Backup

Studio's data is the database `storage/studio/studio.sqlite3` plus the files under `storage/studio/` (sources, uploads, timelines, exports). The snapshot tool takes a consistent copy while Studio runs and never locks the queue.

**Daily** (about a minute; Studio may be running):

```sh
cd ~/Projects/clipr
B=~/CliprBackups/$(date +%Y-%m-%d); mkdir -p "$B"
.venv/bin/python -m studio.backup snapshot "$B/studio.sqlite3"        # consistent copy plus a manifest, integrity checked
rsync -a --exclude 'studio.sqlite3*' storage/studio/ ~/CliprBackups/studio-files/   # files mirror, never deletes
rsync -a storage/ai/ ~/CliprBackups/ai/                                 # provider ledger and caches (small)
```

**Once, and after installing anything:**
- copy `storage/models/` (8.8 GB: the Whisper, Sherpa and YuNet models; reinstalling them needs approval);
- copy `.env`, which holds the Gemini key. Keep that copy private and never put it in Git or a shared folder.

**Off this Mac:** copy `~/CliprBackups` to an external drive weekly. The database snapshot is under 1 MB; the files mirror is about 0.9 GB today.

**Check a backup:** `.venv/bin/python -m studio.backup compare ~/CliprBackups/<date>/studio.sqlite3` reports whether the live database still matches it.

## Recovery

**Studio will not start, or a port is in use:**
- Run `./start.sh --check` to see what fails.
- A second launch is refused while ports 8010 or 3011 are in use: close the other Terminal window running Studio, or wait for it to stop.
- Logs are in `storage/studio/logs/`.

**A job is stuck:** cancel it in the project's Activity tab. Never delete database files while Studio runs.

**Restore the database from a snapshot:**
1. Stop Studio with Ctrl+C and wait for "Clipr Studio stopped".
2. Move the current files aside. Do not delete them, and move all three: the `-wal` and `-shm` files belong to the old database and would corrupt the restored one.
   ```sh
   cd ~/Projects/clipr
   A=storage/studio/replaced-$(date +%Y%m%d-%H%M); mkdir -p "$A"
   mv storage/studio/studio.sqlite3 storage/studio/studio.sqlite3-wal storage/studio/studio.sqlite3-shm "$A"/ 2>/dev/null
   cp ~/CliprBackups/<date>/studio.sqlite3 storage/studio/studio.sqlite3
   ```
3. Start Studio and check: `.venv/bin/python -m studio.backup compare ~/CliprBackups/<date>/studio.sqlite3` should say `"same": true`.

**Restore files:** `rsync -a ~/CliprBackups/studio-files/ storage/studio/`. This adds missing files back and deletes nothing.

## Rollback to the previous build

The previous live build is `52c19a7` (sprint 23: Smart offline for Malayalam and Mixed only, without the language improvements). The database schema did not change between `52c19a7` and `dc15cbc`, so projects, clips and exports stay readable either way. Clips made by English Smart offline remain as ordinary clips.

1. Back up (above), then stop Studio with Ctrl+C.
2. `git switch --detach 52c19a7`
3. `./start.sh`. It rebuilds the web interface because the sources changed, which takes a few minutes the first time.

**Return to the release:** stop Studio, run `git switch main`, then `./start.sh`.

If something goes wrong in a session with Claude, ask for a restart or rollback explicitly; Claude does not restart Studio without approval.
