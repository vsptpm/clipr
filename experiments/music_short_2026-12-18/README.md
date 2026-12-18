# How the Eastern New Year Chicken Song Short was made

> Reference material from an experiment outside Clipr (December 18, 2026). Nothing in Clipr imports these scripts. They contain values fitted to one film and must not be copied into production code. The source video, the exports and the title badge are not in the repository. Audit: [ADAPTIVE_VISUAL_MUSIC_AUDIT.md](../../docs/ADAPTIVE_VISUAL_MUSIC_AUDIT.md).

Method notes for the two vertical cuts of `chicken song part 1.mp4` (2880×2160, 4:3, 30 fps, 89.8 s), written so the techniques can be reused in Clipr. Made December 18, 2026. The source file was only read; its SHA-256 before and after is `1ee71d73…92be59c`.

## Files here

| File | What it is |
| --- | --- |
| `analyse.py` | Tempo and beat phase, shot cuts, main face position per shot, frames with burned-in lyric text. Writes `analysis.json`. |
| `analysis.json` | Its output for this film (61 shots). |
| `render_v1.py` | The original cut: a fixed full-screen window per shot, one FFmpeg command. |
| `render_refined.py` | The refined cut: the window widens smoothly while lyric words are on screen. |
| `refined-geometry.json` | The window width and centre of every frame of the refined cut. |
| `badge.png` | The title badge cut from the film's title card. Not copied into the repository; `render_refined.py` rebuilds it from the source. |

Run order:

```sh
python analyse.py "chicken song part 1.mp4" work/
python render_v1.py "chicken song part 1.mp4" work/analysis.json badge.png short.mp4
python render_refined.py "chicken song part 1.mp4" work/analysis.json short-refined.mp4
```

Needs FFmpeg with VideoToolbox (the Homebrew `ffmpeg-full` keg), Python with `numpy` and `opencv-python`, and the YuNet face model already in `~/Clipr/models`. No other model and no network.

## 1. Choosing the section

1. **Look first.** A contact sheet of one frame every 3 s, then every 1 s and 0.5 s in the interesting parts:
   ```sh
   ffmpeg -i SRC -vf "fps=1/3,scale=480:-1,drawtext=text='%{pts\:hms}':x=8:y=8:fontsize=28:fontcolor=yellow:box=1:boxcolor=black@0.6,tile=6x5" -frames:v 1 sheet.jpg
   ```
2. **Loudness.** RMS level per half second of the 16 kHz mono audio (`loudness()` in `analyse.py`). It showed a quiet skit to 0:10, the song building at about −15 dB, the drop at 0:46 (−10 dB) and the music ending at about 1:23.
3. **Beat grid** (below). The lyric word NAMUKKONNU returns every 16 beats, which marks 4-bar phrases; four of them make the 16-bar chorus.

Result: frames 1398 to 2205, 46.600 s to 73.500 s, 807 frames, 26.9 s. Both ends are on a bar line (beats 111 and 175, off by 23 ms and 5 ms) and on a cut of the film.

## 2. Beat detection

`onset_envelope()` and `beat_grid()` in `analyse.py`.

1. **Onset envelope:** spectral flux. Frames of 20 ms every 5 ms, Hann window, magnitude spectrum, `log(1 + 50·|X|)`, positive difference between consecutive frames summed over frequency.
2. **Tempo:** for each candidate from 120 to 160 bpm in steps of 0.05, project the mean-removed envelope onto a complex sinusoid of that beat period. The largest magnitude wins: **142.90 bpm**, beat 0.4199 s, bar 1.6795 s.
3. **Phase:** the angle of the winning projection gives the time of beat 0: 0.017 s. Beat *k* is at `0.017 + k × 0.4199`.
4. Only a steady section is used (45 s to 82.5 s here), so the quiet intro does not disturb the estimate.
5. **Bar lines** are not found by the code. They were set from evidence: the drop, the phrase length of the lyric text, and the film's own cuts on beats 111, 115, 123, 135, 175 and 183, which are all 4 apart.

Limits: a first autocorrelation estimate at 10 ms resolution gave 142.86 bpm, too coarse to place beat 175 reliably; the projection method fixed that. A tempo that drifts would need a tracking method instead. The loop point was chosen from these measurements and was not auditioned by ear.

## 3. Shot detection

`detect_cuts()` in `analyse.py`, on a 720×540 proxy.

1. FFmpeg scene score: `select='gt(scene,0.255)',showinfo`.
2. Cuts closer than 0.15 s are merged (flash frames score twice).
3. Each cut is snapped to the frame with the largest mean grey-level change within ±3 frames, which gives the first frame of the new shot.

The threshold is tuned to this film: its weakest real cut scores 0.26 and its strongest whip pan 0.25. Any other footage needs the result checked against a contact sheet. The first shot of the chorus opens with a one-frame flash, so the detector reports 1399; 1398 is used.

## 4. Crop positioning

`face_positions()` in `analyse.py`.

- A 9:16 window of a 4:3 frame is 42.2% of its width (1216 of 2880 px).
- Per shot, YuNet runs on every second proxy frame. The horizontal centre of the **largest** face is collected and the **median** over the shot is the window centre. One fixed position per shot: no tracking inside a shot, so nothing wobbles.
- Fewer than 30% of frames with a face: use the picture centre.
- Median outside 0.36 to 0.64: use the picture centre. In crowd shots the largest face is often a bystander at the edge, and in this film the lead is always near the middle. That rule is specific to centre-framed footage.
- Every shot was then checked on a sheet of three cropped frames (start, middle, end).

## 5. Burned-in lyric text

`lyric_frames()` in `analyse.py`, then keyframes by hand in `render_refined.py`.

- **When:** a colour mask for the saturated yellow lettering (OpenCV HSV: hue 20 to 34, saturation above 150, value above 170), 3×3 opening, at least 500 pixels spanning more than 20% of the width. This reliably finds the frames where words are on screen.
- **How wide:** the mask's extents are noisy (glow, the outlined fly-in letters, warm lights), so the widths were read off enlarged frames:

  | Word | Extent of the frame width | Window used (width, centre) |
  | --- | --- | --- |
  | NAMUKKONNU | 0.08 to 0.89 | 0.84, 0.485 |
  | KOODANDE? | 0.25 to 0.75 | 0.56, 0.50 |
  | HAPPY / NEW YEAR | 0.18 to 0.80 | 0.66, 0.49 |

- None fits the 42.2% full-screen window, so complete words need a wider window, which cannot fill a 9:16 screen. The picture is then 1080 wide and less tall (964, 1446 and 1228 px), centred on a blurred, darkened copy of the same frame.
- **Rules for changing the window** (the `EVENTS` list):
  1. If a word starts with a shot, the shot starts wide: the change is hidden by the film's own cut.
  2. If a word starts inside a shot, the window eases out over 10 to 12 frames, ending before the word settles.
  3. When the last word of a group goes, the window eases back over 14 frames, or simply returns on the next cut if that is near.
  4. Between two words in a row the window moves straight from one width to the other; it does not return to full screen in between.
  5. Easing is smoothstep. There are no instant changes inside a shot.
- Two details found by checking frames: NAMUKKONNU lingers 2 frames past the cut at 1615, and NEW YEAR 2 frames past the cut at 1743, so the window holds across those cuts.
- Result: 447 of 807 frames (55%) are full screen; in the rest every settled word is complete. The fly-in animation of NAMUKKONNU is wider than the frame in the source itself for its first frames.

## 6. Rendering

- **Original cut** (`render_v1.py`): `crop` with a per-frame `x` expression (a sum of `x·between(n,first,last)` terms), `scale=1080:1920:flags=lanczos`, badge overlay.
- **Refined cut** (`render_refined.py`): FFmpeg's `crop` cannot change size per frame, so frames are piped as raw BGR through Python, which crops, resizes and composes each one, and back to FFmpeg. Decode uses `-hwaccel videotoolbox`.
- **Both:** `h264_videotoolbox`, High profile, `-b:v 10M -maxrate 12M -bufsize 20M`, 30 fps, BT.709 tags; AAC 192 kbps, 48 kHz; `+faststart`. Measured video bitrate 8.4 Mbps.
- **Audio:** the original, one continuous piece, with 8 ms fades at each end against clicks. No cut inside it, so picture and sound cannot drift.
- **Badge:** a circle cut from the title card frame at 13.30 s (centre 1440,1120, radius 868 in source pixels, 3 px soft edge), 250 px, at 44,150.
- **Alternate full-width cut** (fixed layout, one command):
  ```sh
  ffmpeg -ss 46.6 -t 26.9 -i SRC -i badge_330.png -filter_complex "[0:v]split[a][b];[a]crop=1216:2160:832:0,scale=270:480,boxblur=12:2,eq=brightness=-0.18:saturation=0.9,scale=1080:1920:flags=bicubic[bg];[b]crop=2304:2160:246:0,scale=1080:1012:flags=lanczos[fg];[bg][fg]overlay=0:454[c];[c][1:v]overlay=(W-w)/2:92,format=yuv420p[v];[0:a]afade=t=in:d=0.008,afade=t=out:st=26.892:d=0.008[au]" -map "[v]" -map "[au]" -c:v h264_videotoolbox -profile:v high -b:v 10M -maxrate 12M -bufsize 20M -r 30 -g 30 -c:a aac -b:a 192k -ar 48000 -movflags +faststart alt.mp4
  ```
- **Thumbnail and contact sheets:**
  ```sh
  ffmpeg -ss 25.20 -i short.mp4 -frames:v 1 -q:v 1 thumbnail.jpg
  ffmpeg -i short.mp4 -vf "fps=2:start_time=0.2,scale=200:-1,tile=14x4:padding=3:color=white" -frames:v 1 contact-sheet.jpg
  ```

Reproduction check: `render_v1.py` with this `analysis.json` gives the same edit as the delivered original, but window positions differ by up to about 14 output pixels in some shots (PSNR 35.5 dB), because the delivered file used cut times typed in by hand before frame snapping existed. Full-screen frames of the refined cut match the delivered original at 43.2 dB.

## 7. Santa as the opening: evaluated, not used

The Santa shot starts at 48.33 s, one bar into the chorus. Two ways to open on it:

- **Move the picture only.** Rejected: the dance would no longer match the music.
- **Start the loop one bar later** (48.33 s to 75.23 s, also on cuts and bar lines). The audio stays continuous, but the loop would end on the bar *after* the chorus. A log-spectrum comparison of that bar with chorus bar 1 gives a correlation of 0.50; bars in the same position inside the chorus give 0.65 to 0.77 against each other. So it is different music, and the loop would also split the "Namukkonnu koodande?" line between its end and its start.

Conclusion: the original opening keeps the loop clean, and Santa arrives 1.7 s in. This is a measurement, not a listening test.

## 8. What would need work before this goes into Clipr

- Bar-line and phrase detection is manual.
- The scene threshold, the centre-fallback rule and the yellow text mask are tuned to this film.
- Lyric widths and the `EVENTS` keyframes are hand-set; an automatic version needs text detection that ignores glow and fly-in frames.
- The refined render pipes 18.7 MB raw frames through Python: fine for 27 s, slow for long clips.
