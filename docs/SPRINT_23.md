# Sprint 23: audience replay evidence, structural diagnostics and smart offline

December 11, 2026. Tasks: EVL-021, EVD-035, EDT-033, EDT-034, EDT-030, EVL-020 (M0; EVD-035 and EDT-033 M1). [Roadmap](ROADMAP.md) · [Sprint 22](SPRINT_22.md) · [Research](HOOK_ENGAGEMENT_RESEARCH.md)

## Summary

- **Sprint 22 owner ratings recorded (EVL-021, completed).** The six refined and fused clips averaged 4.33/5 for worth posting and 3.67/5 for the first three seconds. Five of six were understood alone and five of six ended on a finished thought. The ten Sprint 21 clips averaged 3.6/5 (density-v1) and 2.6/5 (editorial-v1) for worth posting, but these are different clips and both packs are small.
- **Frozen baseline kept.** The Sprint 22 engines are unchanged, or changed only additively. Run with its defaults, fusion gives a result identical to the saved Sprint 22 run. A manifest is kept for EVL-020.
- **Most Replayed is kept and used as nominations (EVD-035, offline verified).** The download keeps the heatmap from the metadata it already fetches, with no extra request. The heatmap is validated against the downloaded media and stored with its provenance; a missing one is normal. Its peaks propose places to look, and those proposals pass the same refinement and gates as every other candidate. Replay intensity is never a score.
- **Structural diagnostics built (EDT-033, offline verified, report-only).** Four checks: late first word (counting picture and sound), silence at the end, a long stretch without any change, and an opening promise not kept. They never gate, rank or change a clip. On the 16 owner-rated clips they raise one flag, on a clip the owner rated 5/5.
- **Smart offline added to Studio as an opt-in (sandbox verified, not live).** It is a new menu action next to "Highlights without AI". It runs both no-model pickers, fusion and refinement with one cut per clip, and uses Most Replayed when it was saved with the download. It is offered for Malayalam and mixed projects only, because the ending gate reads Malayalam sentence forms (EDT-034, new).
- **Feedback from normal use.** `python -m studio.feedback_summary` summarises the owner's decisions and rejection reasons per method. It opens the database read-only. No new review pack was made.
- **EVL-020 still pending.** No fresh owner vlog has been supplied. Its results must not refine the new features until that run is done against the frozen engines.
- **Activated after approval (same day).** One idle restart onto `52c19a7`; see section 8. The default offline selector is still density-v1. No Gemini request, model, dependency or infrastructure change was made.

## 1. Owner ratings of the Sprint 22 pack (EVL-021)

The sheet is stored at `storage/validation/sprint22/owner-ratings-sprint22-blind.json` (SHA-256 `4c0282f1…`, dated December 11; the reviewer field was left empty). The ratings are human evidence and are kept apart from every rule reading. Arms were matched from the developer key after rating.

| # | What it is | Source (s) | Worth | First 3 s | Alone | Finished | Note |
| ---: | --- | --- | ---: | ---: | --- | --- | --- |
| 1 | Fusion 60 s, refined Sprint 21 clip 10 | 354.662–391.494 | 4 | 4 | **no** | yes | |
| 2 | Fusion 60 s, refined Sprint 21 clip 1 | 1758.006–1814.444 | 4 | 4 | yes | yes | |
| 3 | Rule-rejected diagnostic of clip 9's moment | 2465.278–2523.182 | 4 | 4 | yes | **no** | "little bit tweak needed at the end, overall good" |
| 4 | Fusion 60 s, clip 9's moment | 2474.134–2523.182 | **5** | 4 | yes | yes | |
| 5 | Fusion 90 s, extended clip 5 | 824.334–894.46 | 4 | **2** | yes | yes | |
| 6 | Fusion 90 s, clip 9 whole | 2453.478–2523.182 | **5** | 4 | yes | yes | |

What it shows, on six clips only:

- **Clip 9's moment works at 60 s and at 90 s.** The 49 s version (4) and the whole 69.7 s version (6) both got 5/5 and were judged finished. The owner's question of 60 versus 90 s has no single answer here: both lengths worked.
- **The same end time can be judged finished or not.** Clips 3, 4 and 6 all end at 2523.182 s. Clip 3 starts 9 s earlier than clip 4, at a point the rules rejected, and the owner marked its ending as needing a tweak. The ending judgement depends on the whole clip, not on the end point alone.
- **Refinement helped clip 1** (Sprint 21 rating 2/5, refined 4/5). **Refining clip 10 cost "understood alone"**: the later start drops context the owner had rated as understandable.
- **Extending clip 5 to 90 s** raised worth from 3 to 4 but lowered the first-three-seconds rating from 3 to 2.

These ratings are not used to tune anything in this sprint. EDT-028 and EDT-029 stay in progress until an unseen source is rated.

## 2. Frozen Sprint 22 baseline

- `engine/editorial_refine.py`, `engine/local_discovery.py` and `engine/local_selector.py` are byte-identical to commit `8aad11c`.
- `engine/candidate_fusion.py` gained optional inputs (`replay`, `structure`, `visual`, `excluded`) and the smart route. Without them, re-running the vlog comparison gives a result identical to `storage/validation/sprint22/fusion-60.json`, apart from elapsed time and timings. A unit test checks the same on a synthetic source.
- `engine/highlights.py` gained only the `--smart` and `--heatmap` arguments.
- The manifest is at `storage/validation/evd035/frozen-baseline.json`. It lists the blob of each engine file at `8aad11c`, the frozen command and the identity check.

## 3. Most Replayed as candidate nominations (EVD-035)

**Acquisition** (`engine/download.py`, `engine/replay.py`):

- yt-dlp already returns `heatmap` in the metadata of the download's own `extract_info` call. Clipr now keeps it, so no request is added: the download test checks that there are still exactly two calls.
- Validation:
  - every value is a finite number;
  - each marker starts before it ends, never before 0;
  - intensity lies between 0 and 1;
  - markers are in order and do not overlap;
  - there are between 10 and 400 markers;
  - the first marker starts at the beginning;
  - the last marker ends at the probed duration of the downloaded file, within one marker or 2 s.
- Data that fails validation is refused, and the reason is kept.
- The stored record holds:
  - the source (`youtube-most-replayed`) and the extractor and its version;
  - the video ID and the retrieval time;
  - the note that no extra request was made, and the source duration;
  - the markers, and a note saying the data is not a virality score.
- A video without a heatmap gives `available: false` with the reason; the download still succeeds.
- The Studio worker copies the record into the source's metadata after checking it again against the published file.

**Peaks and nominations:**

- A peak is a local maximum that clears two thresholds: the video's own median plus two median absolute deviations, and 1.5 times the median. It must also stand at least 0.1 above the lowest point within five markers on each side.
- The opening marker is skipped, because every viewer starts there.
- There are at most eight peaks, at least 60 s apart.
- Each peak proposes two windows, of 30 s and 50 s, centred on it.
- A proposal carries no score and no selector credit:
  - it joins the existing story it overlaps by more than half, and never joins two stories together;
  - otherwise it forms a story of its own;
  - it then goes through the same boundary refinement and the same ending and context gates as everything else.
- The intensity is kept only for the report.

**Offline result.** This uses the saved research data for Paalukachal (`Hd0DQzywopU`, a development source, not a hold-out). Its saved transcript and authorised local copy were only read.

| Run | Picks (source s) | Stories refined / passing | Picks holding a peak |
| --- | --- | --- | --- |
| Smart offline, without heatmap | 208–234, 638–666, 400–452, 136–193, 523–554 | 35 / 20 | — |
| Smart offline, with heatmap | the same five, same order | 35 / 20 | 2 (638–666, 523–554) |

- The 8 peaks are at about 81, 168, 235, 321, 455, 532, 618 and 829 s. They made 16 nominations, which joined 11 stories.
- No replay-only story passed the gates, so the heatmap added no new pick here. It marked two existing picks as places viewers replayed.
- One rank value moved slightly (400–452 s: 50.1 to 48.8). A replay-proposed span can win its own story's refinement like any proposal, which shifts the shared content percentile. The intensity itself never enters the rank value; a test shows that a peak of 0.6 and one of 1.0 give identical rank values and picks.
- The fitness vlog (`mH5PRZIwJ_I`) has no heatmap, which is normal. Its smart run is unchanged.

**Limits:**

- The heatmap is coarse: about 100 markers whatever the length, so 9.6 s markers here and about 30 s on a 50-minute video.
- It exists only for published videos with enough views.
- Replays also come from skipping, searching and re-hearing.
- No owner rating yet compares clips with and without replay nominations. That is the open acceptance criterion.

## 4. Structural diagnostics (EDT-033)

`engine/structure.py`, report-only. Each check gives `ok`, `flag` or `unverified`, with its value and evidence:

| Check | Flag when | Accounts for |
| --- | --- | --- |
| Delayed opening speech | at least 1.5 s of quiet before the first word, and the picture does not change | A cut or motion in the opening seconds (ffmpeg scene scores at 160 px, read-only, list arguments); untranscribed sound heard before the first word. `unverified` when the picture was not read. |
| Trailing silence | at least 2 s heard as quiet after the last word | A kept reaction or laugh is sound, not silence; `unverified` without audio. |
| Long stretch without a change | the longest gap between change cues is over 20 s | Cues: a question, surprise or reaction word, a number, a beat after a pause of 1 s or more, a heard reaction, a clear change of loudness. The threshold is long on purpose: no hook every 5–10 s is demanded, and paced storytelling passes. |
| Opening promise not kept | a "why" question in the first 8 s with no "because" later in the clip, or an announcement ("I'll show you", "കാണിച്ചു തരാം") with under 8 s left | Anything else is `ok` or `unverified`; nothing is flagged without this evidence. |

**Bug found and fixed during validation.** The "why" list was built by splitting "എന്ത് കൊണ്ട്" into words, so "കൊണ്ട്" (with, by, in) counted as "why" on its own. It is now matched only as a pair, and a test pins it.

**On the 16 owner-rated clips** (10 from Sprint 21, 6 from Sprint 22; cached loudness and reactions, picture read from the local source). Development data, so this is a consistency check, not a validation:

- 15 clips have no flag. The longest stretch without a change is 4–10.5 s on every clip, so no flat-stretch flag.
- Trailing silence is at most 0.8 s, so no flag.
- One "why" question was resolved inside the clip (Sprint 21 #8). Two announcements are `unverified`.
- **Sprint 21 #4 (owner 5/5/yes/yes) is flagged "first word comes late".** The first transcribed word comes 3.1 s in, with 1.9 s heard as quiet and an almost still picture (scene score at most 0.055). The owner rated the opening 5/5. This is a disagreement and it is recorded. The threshold was not changed to remove it.
- **No separation:** the diagnostics do not distinguish the low-rated clips (2/5) from the high ones on this sample. They describe structure; they do not predict the owner's rating. Saved at `storage/validation/evd035/structure-16-rated.json`, script `structure_table.py` alongside.

## 5. Smart offline in Studio (opt-in)

- **API:** `selector: "smart"` on the transcript-highlights request. It is refused with a plain message unless the project language is Malayalam or mixed (EDT-034).
- **Worker:**
  - runs `engine highlights --smart`, adding `--source` when the media is attached and `--heatmap` when usable Most Replayed evidence is saved with that source;
  - cuts captions with the phrase track, as for editorial-v1;
  - the job reads "Smart offline highlights (no model, opt-in)". It gives the number of stories refined and passing, and says when Most Replayed peaks were used as extra places to look.
- **Clips:** one cut each, at most the project's maximum length (60 s by default). Each is labelled "Smart offline, no model". Replay peaks and diagnostics are stored with the clip's grounding; they are not displayed as scores and do not gate anything.
- **UI:** the menu action "Smart offline highlights (opt-in)" asks for confirmation. The dialog explains what runs and states that replays never score or approve a clip.
- **Not live.** The running Studio is still `ddec42b`. Activating smart offline needs an approved idle restart.

## 6. Editorial feedback from normal use

`python -m studio.feedback_summary [--output file]` reads the Studio database with `mode=ro` and reports, per selection method:

- the clips, approved, rejected, undecided and exported counts;
- the rejection reasons and the notes;
- for smart offline, decisions with and without a replay peak.

Development projects ("[Sprint N …]") are left out by default.

Live database, December 11, read-only:

| Method | Clips | Approved | Rejected | Undecided | Exported | Rejection reasons |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Rule, no model (density-v1) | 13 | 4 | 9 | 0 | 2 | none given |
| Local AI | 5 | 0 | 0 | 5 | 0 | — |
| Owner-made | 1 | 0 | 1 | 0 | 1 | none given |

These counts are too small to judge any method. No smart offline clip exists yet: it is not live.

## 7. EVL-020: unseen validation

Pending. No fresh owner vlog has been supplied, and nothing was chosen or analysed.

When one is supplied:

1. Run the frozen engines with their defaults, following `frozen-baseline.json`.
2. Record time, memory and coverage.
3. Collect owner decisions through normal Studio use.
4. Only after that, use the results to refine replay nominations or the diagnostics.

EVL-006 stays untouched.

## 8. Live rollout (owner approved, December 11)

- **Restart:**
  - the queue was idle; snapshot taken (integrity ok);
  - the launcher task was stopped gracefully ("Clipr Studio stopped"), with no process left;
  - the database after shutdown was identical to the snapshot (10 tables);
  - Studio was started on `52c19a7` with the same launcher and request limit 3, and the web interface was rebuilt.
- **Preserved:**
  - after the start, the 10 tables are identical to the snapshot and integrity is ok;
  - all 31 clips are unchanged (decision, revision, media, edit, candidate);
  - all 82 owner files hash the same: sources, subtitles, exports and saved job results, including the 55 tracked at the previous restart.
  - The checks below changed nothing, and no job was created (24 before and after).
- **Verified live** (read-only; headless Chrome on the live port; the API refusal creates nothing):
  - Smart offline is enabled on both Malayalam projects (Thiruvananthapuram Push Day, Paalukachal). Its confirmation opens, says replays never score or approve a clip, and cancels cleanly. Mixed projects apply Malayalam and are accepted by the same rule, which the browser suite tests; there is no live mixed project.
  - English projects cannot invoke it. The button is disabled with the reason, and a direct API request is refused with 409 on both English projects.
  - "Highlights without AI (offline)" (density-v1) is unchanged and remains the offline default.
  - Missing heatmap: none of the 5 existing sources has Most Replayed data, and their projects load and process normally (Completed, clips listed, no page error). A source without it simply has no `--heatmap`.
  - No additional metadata request: no download was made during the rollout. The code keeps the heatmap from the download's own second `extract_info` call, and the unit test pins exactly two calls.
  - The feedback summary runs on the live database read-only.
- **Evidence:** `storage/validation/sprint23/restart-52c19a7/`:
  - snapshots and manifests;
  - `live-check.mjs` and `live-check.json`;
  - `english-refusal.txt` and `feedback-summary.json`;
  - screenshots.
- **Next:** EVL-020 on the owner's fresh Malayalam vlog, supplied through normal use, comparing the frozen engines before any rule change; then EDT-034.

## 9. Kochi vlog: language fix and the EVL-020 run (December 11)

**Eligibility issue (root cause).**
- "A Day in My Life in Kochi" (`4Xm_oTR58Jo`, 295.2 s, 480p) was created with the form's English default (`language_choice: en`).
- The download's metadata is confident evidence of Malayalam: the uploader declared Malayalam, and YouTube's original-language captions are Malayalam.
- An explicit choice is never overridden, so the project kept English and showed the conflict only in Source assets. Smart offline correctly refused English, but its tooltip did not say why.
- With the owner's approval the language was corrected to Malayalam through the existing control. That keeps the source and the earlier clip; old-language results are not reused. No download, Gemini request or rule change was made.
- Four usability tasks were added: UIX-038 (recommend the language from metadata at creation), UIX-039 (prominent conflict warning), UIX-040 (explain the language in the smart offline tooltip), UIX-041 (remember the last language).

**EVL-020 run (frozen engines; the English-language analysis and its clip are excluded):**

| | Result |
| --- | --- |
| Transcript | Fresh local Malayalam (Sherpa IndicConformer), 23 segments, 84 % speech, no unread interval |
| Live smart offline (Studio job, 60 s) | 2 of 5: 38.8–91.3 s (52.5 s, ending extended) and 151.1–182.9 s (31.8 s, flagged "starts on a connective"); 7 stories, 3 pass the gates; no structural flag; no Most Replayed data offered |
| Frozen fusion, 60 s and 90 s (offline, same transcript) | The same 2 clips; the third passing story (124.2–182.9 s) repeats the second |
| density-v1 picks | 0–36, 99.9–141, 269–295.5, 60–91, 151.1–182.5 s |
| editorial-v1 picks | 269–295.3, 112.4–141.5, 231.3–266.4, 38.8–84.2, 151.1–182.9 s |
| Time and memory | 1.5 s total from source (audio 1.2 s), peak 0.85 GB |

- Fewer clips came back because few pass the ending and context gates. On a 5-minute vlog, two distinct clips is the frozen rules' answer; nothing was forced.
- The source checksum (`d2538570…`) is unchanged.
- In the database, only the project's language and the 2 new clips changed.
- Owner feedback comes through normal approvals, rejections, edits and exports; no review pack. EVL-020 stays in progress until then.
- Evidence: `storage/validation/evl020/`.

## Constraints kept

- No Gemini request, and no metadata or media request: the replay work used saved research data.
- No model downloaded or run, and no new dependency.
- No broad benchmark and no infrastructure change.
- No restart or interruption of the live Studio. Its database was only read, in read-only mode.
- No owner project, clip, decision or export was changed.
- The default selector is unchanged, and smart offline is opt-in.

## Verification

- Backend: `python -m unittest discover -s tests`, 572/572 (`storage/validation/evd035/unit-tests.log`). New tests are in `tests/test_replay_structure.py` (21), `tests/test_feedback_summary.py` (1), 2 in `tests/test_studio_local_selector.py` and 1 in `tests/test_download.py`.
- TypeScript: `npx tsc --noEmit` clean.
- Browser: 187/187 in 14 suites, sandbox provider usage none, 0 YouTube seconds (`storage/validation/evd035/browser-regression.log`). A new `language` check covers the smart offline action: refused for English, offered for Malayalam, confirmation shown, nothing queued on cancel. It first failed on its own test data and passed after the fix; the `language` suite was re-run on its own, 5/5.
- Provider usage before and after: none.

## Needs the owner

1. **A fresh vlog for EVL-020**, never analysed during development.
2. **Approval for an idle restart** to make smart offline available in the live Studio (opt-in; the default stays density-v1).
3. **Optional:** use smart offline and give rejection reasons in normal use. The feedback summary then compares methods on real decisions.
