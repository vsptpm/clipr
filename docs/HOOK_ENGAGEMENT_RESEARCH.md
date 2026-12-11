# Public hook and engagement detection: feasibility

December 11, 2026. Research only. No model was downloaded, nothing was installed, no Gemini call was made and no production code changed. EVL-020 is untouched. Tasks: EVD-035, EDT-033. [Roadmap](ROADMAP.md) · [Sprint 22](SPRINT_22.md)

The question: can public models or audience data give Clipr an independent hook or engagement signal that runs locally on the M4 MacBook Air (16 GB) and reduces repeated manual evaluation? The four external projects were checked by research agents from their repositories, model cards and papers; every claim below carries its source in those agents' reports and is summarised here. The YouTube heatmap was checked locally.

## Summary

| Technology | What it is | Licence | Download | Malayalam | M4, Python 3.13 | Evidence | Verdict |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **YouTube Most Replayed** (yt-dlp) | Audience replay intensity, 100 markers per video | yt-dlp: Unlicense; data comes from YouTube | none (already installed, 2026.12.06) | language-independent | yes, already in use | it is real audience behaviour, but not a measure of hook quality | **Recommended (1)** |
| **Reel Runbook** (opus-pro) | Claude Code plugin: hook rubric, 14 hook families, ffmpeg and stdlib analyser | MIT | none (no weights) | script checks English only; structure and audio checks language-independent | stdlib Python 3.9+ and ffmpeg | internal: Spearman 0.36 against views/subscribers on 14 Shorts | **Recommended (2): borrow ideas only** |
| Acliptic Clipworthy v2 | DeBERTa-v3-small text classifier (142 M params) | **not stated** | about 576 MB | **no**: English only; its normalisation deletes Malayalam script | likely CPU or MPS; Python 3.13 wheels not verified | self-reported AUC 0.95; picks in the top 20 % replayed 41 % of the time against 20 % at random, 14 videos | Evaluation only, for English podcasts; not now |
| SnapUGC engagement (ECCV 2024) | Multi-model video stack (EfficientNet, DOVER, mPLUG-2, YAMNet, T5…) | **not stated** (code, weights, data) | not stated; several networks | no: speech not used | **no**: Python 3.8, Torch 1.11, CUDA | SRCC about 0.68–0.70 on Snapchat short-video watch time | Reject |
| Lighthouse (LINE) | Query-based moment retrieval and highlight detection (CG-DETR etc.) | code Apache-2.0; weights CC BY 4.0, trained on CC BY-NC-SA data | 50–226 MB per checkpoint plus CLIP and others | no: English CLIP queries, visual only | **no**: Python 3.9, numpy ≤1.23.5, no MPS; 150 s window limit | QVHighlights HIT@1 about 64–67 (short captioned clips) | Reject for now (no change since our earlier audit) |

## 1. YouTube Most Replayed heatmap

**Extraction.**
- yt-dlp 2026.12.06 in `.venv` reads it from the watch page as `info["heatmap"]`: up to 100 markers of `{start_time, end_time, value}`, where `value` is YouTube's `intensityScoreNormalized` (0 to 1).
- It arrives with the metadata request Clipr already makes, with no media download.
- One metadata request took 2.2–2.9 s.

**Saved metadata.**
- None of our saved metadata holds a heatmap: `engine/download.py` calls `extract_info` but keeps only the language evidence.
- Capturing it later needs no extra request, only keeping that field. That is a production change, not made here.

**Availability, checked with one metadata-only request per existing project video** (`storage/validation/heatmap-research/`):

| Video | Views | Length | Heatmap |
| --- | ---: | ---: | --- |
| Fitness vlog `mH5PRZIwJ_I` | 33,121 | 49:52 | **none** |
| Paalukachal `Hd0DQzywopU` | 1,706,101 | 15:57 | 100 markers of 9.6 s |
| Singapore `oipMa_btYqY` | 653,820 | 14:01 | 100 markers of 8.4 s |

**What it can and cannot do.**
- **Independent nominations without a model: yes, where it exists.** Local peaks (Paalukachal: 77, 316, 450, 527, 613 and 824 s) can become a third proposal source in the Sprint 22 fusion. Those proposals would pass the same gates and boundary refinement as the others. Replay is never a score of its own.
- **Not a virality score.** Replays also come from seeking, skipping intros and looking for information. The first marker is inflated (0.54 and 0.61 here).
- **Coarse.** There are always 100 markers, so a 50-minute video gets 30 s markers: about the length of a clip. The heatmap can point to a region; the transcript must still place the cut.
- **Only for published videos with enough views.** Fresh uploads and smaller channels have none; the fitness vlog has none at 33k views. The next owner vlog (EVL-020) may also have none, so it cannot be the only route.
- **Diagnostic against owner decisions** (Paalukachal, 20 decided clips across two projects): no separation. The clips are 60–140 s long, so almost every one holds a peak. One rejected clip reaches the 99th percentile, while the approved, exported `141de907` sits at the 78th, between peaks. The sample is too small to show a signal either way.
- **Reduces manual evaluation, with care.** On older, well-watched videos, replay peaks can act as a weak automatic check: does a candidate fall in a high-replay region? That is the proxy Acliptic itself used. It stays a proxy, kept apart from owner ratings.

## 2. Reel Runbook: ideas worth borrowing

- MIT, stdlib Python and ffmpeg; no weights; v0.1.0, created in November 2026. Its OpusClip origin rests only on the organisation's name.
- Scoring relies on a hosted LLM agent, which is not usable locally at zero cost.
- **Worth borrowing as rules or checklist items, after the editorial freeze lifts:**
  - the 14-family hook taxonomy;
  - the "promise not kept" blocker, which matches our payoff gate;
  - the rehook gap of about 5–10 s;
  - late-first-word and dead-tail checks, which are language-independent audio and timing checks;
  - the cut-the-first-second and mute tests, as evaluation questions.
- **Not worth taking:** its English-only text checks, and its visual first-frame weight (40 %), which does not fit talking-head footage.

## 3. Not recommended now

- **Acliptic Clipworthy v2.**
  - Cheap to run (about 0.14 s per segment on CPU, about 1 GB) and a plausible signal for **English** podcasts.
  - Against it: no licence; English only (it deletes Malayalam script); training sources differ by class, so it may detect style rather than hooks; small self-reported validation; it is a new model, which needs a recorded decision.
  - Revisit only for the English podcast track, after the licence is clarified, measured against owner ratings.
- **SnapUGC.** It needs every candidate rendered and a CUDA-era multi-model stack, ignores speech, and is unlicensed. Its labels are Snapchat watch time of native 5–60 s videos, not excerpts from long videos.
- **Lighthouse.** Unchanged since our pin. It needs a query (English CLIP text), is visual only, limits input to 150 s windows whose scores are not comparable, and needs an older Python. For talking heads it would measure how visual a frame is, not the content.

## Recommendation (no more than two)

1. **YouTube Most Replayed as a third, optional proposal source in candidate fusion (EVD-035).**
   - No model, no install, no extra request at download time.
   - It never decides on its own: the boundaries and the ending and context gates still decide.
   - Where a video has no heatmap, nothing changes.
   - Needs approval for a small production change: keeping the field yt-dlp already returns.
2. **Reel Runbook's language-independent structural checks (EDT-033).**
   - The rehook gap, late first word, dead tail and "promise not kept" go into the editorial rules and the review sheet.
   - Waits for the owner's EVL-021 ratings, because the editorial rules are frozen until then.

Both are local, zero-cost and work for Malayalam. Neither replaces owner ratings, and replay intensity is never presented as a guaranteed virality score.
