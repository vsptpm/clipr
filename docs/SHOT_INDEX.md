# Local shot index

December 4, 2026 · EVD-018 · Baseline `4986b61` · Zero provider requests

The shot index records where the picture changes in a source file. It is measured locally with FFmpeg, saved in its own cache and reused until the file or the detection settings change. It gives exact source times that do not depend on Gemini.

**A boundary is not an event.** It says the picture changed at that time. It does not say the moment is interesting, and nothing in Clipr treats it that way. The index is not used by analysis, planning or rendering. The [coverage map](EVIDENCE_COVERAGE.md) reads it (EVD-022). Targeted checks are a later task (EVD-021).

## Use

```
python -m engine.shot_index SOURCE [--video-id ID] [--revision TAG] [--threads N] [--refresh] [--output FILE]
```

In code, `shot_index.load(source, video_id, revision)` returns a saved index or builds one. `shot_at(index, seconds)` returns the shot that contains a time and `boundaries_near(index, seconds, tolerance)` lists nearby boundaries.

## How it measures

One FFmpeg pass decodes the video, shrinks every frame to 160 pixels wide and writes three small series:

- the scene score of every frame against the one before it,
- the mean luma of every frame,
- a second scene score between frames at least half a second apart, the lag score.

Every sample carries the presentation timestamp of its own frame, so times are exact. The index stores each time as a timestamp count in the stream's time base and as seconds to six decimals.

| Kind | Rule | Why |
| --- | --- | --- |
| Hard cut | Frame score of 0.30 or more, or a score of 0.10 or more that is at least three times every other score within half a second | A cut is one isolated spike. Comparing with the neighbours finds cuts in dark footage, where the absolute change is small. |
| Gradual change | Lag score of 0.20 or more, at least three times the median lag score within five seconds, with no hard cut inside the sample. Weaker neighbours down to 0.10 join the run. | A dissolve or fade spreads its change over many frames, so no single frame spikes. The median test ignores steady camera motion. |
| Collapse | Boundaries closer than 0.25 s become the strongest one. A cut outranks a gradual change. | Flash frames and duplicated detections. |
| Black shot | Mean luma of 18 or less across the shot | Leaders, fades through black and end cards. |

Each hard cut is graded. **High** means isolated and 0.30 or more. **Medium** means isolated and below 0.30, which is typical of dark footage and jump cuts. **Low** means 0.30 or more inside other change. Gradual changes are **medium** at a lag score of 0.50 or more and **low** otherwise. The raw scores are stored beside the grade so that a later consumer can apply its own threshold.

For a gradual change the boundary time is the frame of greatest change inside the strongest lag sample. The index also stores where the transition starts and ends, which is accurate to about half a second.

## What the index holds

| Part | Fields |
| --- | --- |
| `source` | SHA-256 and size of the file, optional video ID and revision tag, stream time base, frame rate, size, start and duration |
| `settings`, `settingsDigest` | Every threshold above and the index version |
| `boundaries` | Time in seconds and timestamp units, frame number, kind, grade, frame score, neighbour score, lag score, luma before and after, transition start and end for gradual changes |
| `shots` | Start and end, frame count, mean luma, black flag, motion (the median frame score inside the shot), the highest inner score, and how the shot begins |
| `summary` | Frames, shots, cuts, gradual changes, collapsed boundaries, black shots, completeness, elapsed time and temporary bytes |

The last shot ends one frame after the last decoded frame and is marked `final`. If decoding fails, the boundary limit is reached or the decoded picture ends more than half a second before the stream's stated end, the index is marked incomplete and is not saved.

## Cache

The cache is `shot-index.sqlite3` in the state folder. It shares nothing with the provider ledger, the analysis cache or Studio's project database.

- **Key:** the file hash and size, the video ID, the revision tag, the settings and the index version.
- **Reuse:** an identical file with identical settings returns the saved index. On the one-hour test file this took 0.46 s, nearly all of it hashing.
- **Invalidation:** a miss names its reason: `no-index`, `source-changed`, `settings-changed`, `refresh-requested` or `incomplete-or-unreadable-index`. A new index version misses every older entry.
- **Replacement:** saving an index for a new file revision deletes the entries of the old revision under the same video ID or path.
- **Bounds:** four settings variants per source and 500 entries in total, oldest removed first.

## Limits on resources

| Bound | Value |
| --- | --- |
| Decoder threads | 2 by default, 1 to 8 on request |
| Memory | Frames are never held. Measurements are three numbers per frame. |
| Temporary storage | About 145 bytes per frame, deleted after parsing |
| Source length | 4 hours |
| Boundaries | 20,000 |
| Timeout | 3,600 s, or `CLIPR_SHOT_TIMEOUT_SECONDS` |

## Measured accuracy

The reference was built by one developer. Every reported boundary was checked on the decoded frame before and after it. Misses were searched for among every undetected lag sample of 0.10 or more, every undetected isolated spike of 0.05 or more and contact sheets at one to three seconds. A cut that leaves no trace in any of these would not be counted. These are not independent annotations.

| Fixture | Content | True boundaries | Found | Missed | False |
| --- | --- | ---: | ---: | ---: | ---: |
| Travel, 115.9 s, 1080p60 | Hard cuts, much dark forest | 22 | 22 | 0 | 3 |
| Food, 178.0 s, 480p25 | Hard cuts and jump cuts, burnt-in subtitles | 30 | 29 | 1 | 2 |
| Gaming, 103.5 s, 720p25 | Fades through white, moving camera, titles | 15 | 12 | 3 | 6 |
| Education, 80.9 s, 720p30 | Animation with slow fades | 5 | 4 | 1 | 3 |
| **Total** | | **72** | **67** | **5** | **14** |

That is 93% of the known boundaries found, and 83% of the 81 reported boundaries true.

**By kind.** 54 hard cuts were reported and 50 are true. All 27 high-grade cuts are true. The four false cuts are medium grade. 27 gradual changes were reported and 17 are true.

**Timing.** Every true hard cut is exact to the frame: the frame before belongs to the old shot and the frame at the boundary to the new one. Gradual boundaries fall inside or within about one second of the visible transition.

**Reviewed payoff events.** All three reference events begin at a high-grade cut. No event time is written anywhere in the code or the settings.

| Event | Reviewed start | Boundary |
| --- | --- | --- |
| Travel rock arch | Between 102.50 and 102.75 s | 102.533 s |
| Food plating | Between 150 and 153 s | 152.40 s |
| Food finished dish | Between 162 and 165 s | 163.72 s |

**Dark footage.** The eight medium-grade travel cuts are the dark forest cuts that a fixed threshold of 0.30 misses. All eight are true. The weakest scored 0.12 against neighbours below 0.01.

**Dissolves and fades.** The gaming trailer has no hard cut. A fixed threshold finds nothing in it. The lag score found 12 of its 15 scene changes. The three misses are two quick flashes between similar buildings, with lag scores of 0.13 and 0.16, and one fade between dark title cards.

**Motion.** Steady motion does not produce boundaries: the gaming fly-overs and the travel walking shots stay whole. A sudden burst does. The five false gradual changes in travel and food are a change of light through trees, a blurred turn of the hiker, a sun flare, a pour and a wok being lifted. All are low grade.

**Where it is wrong.**

- Animated logos and title cards read as gradual changes: five across gaming and education.
- A periodic one-frame flicker in the gaming trailer, about once a second for three seconds, gives three false medium cuts scoring 0.11 to 0.12. True dark cuts score the same, so the score alone cannot separate them.
- The start of a fade can look like a weak cut: one in education.
- A jump cut inside a busy shot can be missed: one in food at 131.80 s.
- Subtitle changes score up to 0.09, just under the 0.10 floor. A source with larger captions could cross it.
- Slow fades between dark frames can be missed.

**The thresholds.** The floor of 0.10 was chosen after looking at travel and food, where true cuts score 0.10 or more and subtitle changes 0.09 or less. Gaming and education were measured afterwards with the same settings. Four fixtures do not establish these values for other material, and the margin at the floor is narrow.

## Measured cost

Windows, two decoder threads, the development machine.

| Source | Frames | Wall time | CPU time | Peak memory | Temporary | Index size |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Travel, 115.9 s, 1080p60 | 6,950 | 14.6 s | — | — | 1.0 MB | 16 KB |
| Food, 178.0 s, 480p25 | 4,432 | 5.3 s | — | — | 0.6 MB | 19 KB |
| Gaming, 103.5 s, 720p25 | 2,586 | 8.5 s | — | — | 0.4 MB | 12 KB |
| Education, 80.9 s, 720p30 | 2,422 | 4.4 s | — | — | 0.3 MB | 6 KB |
| Food looped to 59.1 min, 480p25 | 88,640 | 66.3 s | 172 s | 72 MiB | 12.9 MB | 229 KB |
| Travel looped to 15.4 min, 1080p60 | 55,600 | 123.2 s | 271 s | 109 MiB | 8.1 MB | 74 KB |

Decoding dominates. At this rate an hour of 1080p60 would take about eight minutes. The looped food file produced 640 shots, exactly 20 times the 32 of the single file, so detection is the same on every pass. The cache held all six indexes in 356 KB. Resource figures were sampled only for the long runs.

## Verification

- `tests/test_shot_index.py`: 12 tests. Detection on synthetic series (exact times, grades, dark cuts, collapse, gradual changes, steady motion, black shots, incomplete endings, lookups), the cache (reuse, every miss reason, revision replacement, variant limit, version change, incomplete indexes, separate file) and one generated clip decoded through FFmpeg with two cuts, a fade and a black leader.
- Backend suite: 99 of 99.
- Provider ledger before and after: 77 calls, 363,183 input and 20,297 output tokens, 24,359.115 reserved YouTube seconds. Unchanged.
- All measurements used a separate state folder. Studio's state folder holds no shot index, and Studio and its worker were not touched.
- No frontend file and no existing engine file changed, so the browser suite was not rerun.

Review sheets and the four fixture indexes are in `storage/validation/shot-index`, which Git ignores.
