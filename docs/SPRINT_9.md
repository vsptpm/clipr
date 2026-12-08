# Sprint 9: fixes from real-world use

December 8, 2026, on the MacBook Air M4 (arm64, 16 GB, macOS 26.3.1). Sprint 9 worked on defects the owner hit while clipping a Malayalam lifestyle vlog (`Hd0DQzywopU`, 15:58, downloaded at 480p by choice), and kept the English podcast workflow as it was.

Constraints held throughout: no Gemini request, no model or runtime download, no paid service. The running Studio was not restarted or interrupted, existing projects and downloaded media were not changed, and the held-out EVL-006 source was not touched. Provider ledger: 16 calls before and after the sprint. The sandbox reported provider usage `[]` and 0 YouTube seconds.

**About the owner's vlog.** This sprint uses it as a development diagnostic only. The boil-over time was found by looking at the footage, so that time is not a discovery input. The vlog can no longer serve as independent holdback evidence.

## What the export showed

The exported clip (595–653 s, 1080×1920, 58.0 s) was technically sound. Loudness was −16.0 LUFS, peaks −2.9 dBFS, with no black, frozen or silent stretches. Its problems:

| Symptom | Measured cause | Evidence |
| --- | --- | --- |
| One recommendation from a request for five | The provider nominated only 2. Local validation correctly rejected 1 of them, placed at **1016–1076 s on a 958 s source**. The rejected one was the milk boil-over, so this is EVD-024. Deduplication removed 0. Studio showed only "Recommended highlight". | Saved report `analysis-4c4572b4…json`, `rejectionReasons`; `engine/timeline.py:43` |
| Milk boil-over missing | Same cause: the provider found the event but gave it an impossible time. In the footage, milk is poured at about 788 s, the pot is boiling at 862–871 s, the milk reaches the rim at 876–877 s, and clapping follows at 878–879 s. The cut ends at 653 s. | Diagnostic frames (scratchpad); this time is not a discovery input |
| Description doesn't match the footage ("tour of living room, kitchen, bedrooms") | The candidate has `observations: {}` and no timestamped evidence. The default full schema runs no grounding, so the summary is unchecked model text. Same family as BUG-002. | `youtube.py:434-461`; `temporal_evidence.ground` runs only when temporal evidence is enabled |
| No captions | Two causes. (1) No speech model exists on this Mac: `storage/models` is absent, and Sherpa is not installed. (2) The saved edit had `captions: []`, and an explicit empty list stops captions from being generated. The project language was English, the default left in place: the selector was inside "Advanced analysis settings". | `studio/store.py` `speech_model`; `engine/project.py` caption path |
| People too small | Framing policy, not failed detection. The provider recommended `fit` with tracking `none`. The worker tracks only for `auto` or `track`. `fit` puts the 854×480 picture in 31.6% of the frame height, so the median face is 7.5% of the output height, against 23.8% in a 9:16 crop. The YuNet face weights are absent on this Mac, so detection never ran. | `engine/director.py:111-124`, `studio/worker.py:202-204`, `engine/media.py:185-189` |

## Changes in this sprint (implemented and offline verified)

**1. Spoken-language choice (LNG-001, new).**
- **Choices:** Auto, English, Malayalam, Hindi and Mixed (Malayalam and English) now sit in the main project form, no longer hidden in the advanced settings. English remains the default, so the podcast workflow is unchanged.
- **How Auto decides:**
  - It uses only the uploader's declared language, the original-language (`-orig`) caption tracks YouTube lists, the uploaded subtitle tracks, and the language a local recogniser reported.
  - It never reads the title.
  - It applies a language only when the evidence agrees and is strong enough. Otherwise the project's language is `und` (undetermined), and transcript and analysis requests return 409 asking the owner to choose.
- **Evidence capture:**
  - Downloads now save the language metadata yt-dlp already fetched. This adds no request and keeps no URLs.
  - Projects created earlier have no such evidence, and it can't be added without downloading again.
- **Source assets** shows four things: the language chosen, the language in use, the language detected and how sure it is, and the recogniser. When evidence contradicts a manual choice, it shows a conflict warning.
- **Changing the language** (`PUT /api/projects/{id}/language`):
  - The downloaded source, the clips and the owner's caption edits are all kept.
  - Transcripts made under another language are no longer used. They stay on disk.
  - Analysis and caption caches already include the language in their keys.
  - Retrying a job queued under the old language is refused.
  - Exports made under the old language are marked for re-export.
  - The change is refused while jobs are active.
- **Mixed** uses Malayalam as the recognition language and says that English words are usually missed.

**2. Experimental Malayalam backend (CAP-012).** `sherpa-int8` is registered for transcripts and for export captions.
- **Opt-in:** it runs only when the owner sets `CLIPR_STUDIO_SHERPA_MODEL` and `sherpa-onnx==1.12.38` can be imported by `CLIPR_SHERPA_PYTHON`.
- **Integrity and isolation:** the artifacts are pinned by size and SHA-256 and checked again in an isolated worker process (`python -I engine/sherpa_worker.py`).
- **Speech gating:** speech is gated by the Silero voice detector that ships inside faster-whisper; no download is needed. Silence is never decoded, and a test asserts it.
- **Timing:** segments run from one detected speech region to the next, at most 12 s each. Token emission points are kept as `native` evidence, labelled `recognised-token-point`, and are not turned into word times. Captions therefore have no word highlighting, and splits inside a segment are estimated from text length.
- **Not a language detector:** Sherpa transcribes whatever it hears as Malayalam, so it reports no detected language.
- **English is unchanged:** it still uses Whisper Small.

**3. Recommendation shortfall (EDT-006).**
- Analysis completion and the Clips tab now show where the requested clips went, taken from the saved report. For the owner's project: "Provider nominated 2 of 5 clips requested · 1 rejected by local validation (Clip 1016–1076 s: Clip exceeds source or requested duration bounds) · 1 shown".
- Studio says plainly that it does not invent clips to reach five.

**4. Description grounding label (BUG-003, new).**
- An AI clip with no timestamped observation in its range now says: "AI description, not checked against the footage". A transcript excerpt supports the spoken words only.
- Observations that came from the model are labelled as needing review.

**5. Coverage map (EVD-026, new).** Tolerance raised from 0.5 to 0.75 s. Before this, every downloaded source failed with `duration-mismatch`, because YouTube rounds durations to whole seconds (958.0 s against a 957.498 s file). A 1 s difference is still refused.

**6. Empty caption list (CAP-015, new).** When a clip is saved with no captions, the editor now says so and offers **Generate captions on export**.

## Verified on this machine

- Malayalam text burned in through the export caption path (libass, default Arial style) renders with correct conjuncts through macOS system font fallback (`.SF Malayalam`, Malayalam Sangam MN). Windows rendering was not checked here.
- 341 backend tests (321 before, 20 new language/backend/reporting tests). TypeScript clean. The isolated sandbox production build passes. 155 browser checks: 151 existing and 4 new in the `language` suite.
- The `language` suite failed once because the test clicked a tab by its full label ("Clips 1"). It passed after the test was fixed.

## Not verified

- **Sherpa recognition on this Mac.** The model, `tokens.txt` and the runtime are all absent. Requirements, which need owner approval (about 220 MB):
  - `model.int8.onnx`: 197,595,555 bytes, SHA-256 `dcbdfa9f…3f0c2`
  - `tokens.txt`: 67,605 bytes, SHA-256 `ee609676…2dfb2`
  - The arm64 `sherpa-onnx` 1.12.38 wheel and its core wheel
- **Malayalam caption editing, preview and export with real recognised text.** Unicode rendering is verified; recognition is not.
- **Accuracy on conversational Malayalam, code-switching and word alignment.** No claim is made. The only figures are from read speech that may overlap training data: 22.09% WER, 5.68% CER, 0.102× real time, on Windows.
- **Owner-facing behaviour on the running Studio.** It is not restarted. A restart needs approval.

## Framing (RFM-006, new)

The diagnostic used OpenCV's bundled Haar cascades, for diagnosis only.
- Over the 19 shots of 595–653 s, faces were found in 47 of 116 samples, and two or more faces in 16.
- All faces fit in one 9:16 window in 35 of the 47 samples.
- A crop at each shot's median face kept every face in only 18 of 47 samples, and in none of the samples with several faces.
- Developer assessment, not a rating: cropping fills the frame for single people, cuts off the second person in two-shots, and loses context on shots of the hob.

The fix proposed but not built in this sprint:
- When the subject is people, pass `auto` with `fit` as the fallback.
- Centre each crop on all the faces in a sample, and keep `fit` when they cannot all fit.

It needs a detector the owner approves: the pinned YuNet weights (a model download) or a recorded decision to use the bundled Haar cascades. Manual framing controls are unchanged, and the 480p choice stands.

## Offline highlights and outages (EDT-013, PRV-010)

- **What works without Gemini:** manual clips, editing, preview and export; local transcripts where a recogniser exists; and saved-report import.
- **Not implemented this sprint:** a deterministic local recommender. With no transcript on this Mac (no speech model), it would have nothing grounded to rank. Ranking by shot density, loudness or motion would claim importance the signals don't support: the boil-over ranked 29th of 940 windows by cut density, 1,630th of 1,916 by audio transients, and was only slightly above average for motion.
- **Local LLM:** [LOCAL_LLM_FEASIBILITY.md](LOCAL_LLM_FEASIBILITY.md) proposes an opt-in Ollama child process running `qwen3:4b-instruct-2507-q4_K_M` (2.50 GB, Apache-2.0) for English with a 4k context. JSON-schema `enum` would restrict output to the offered candidate IDs. For Malayalam, tokenizers would be measured first. Nothing was downloaded.

## Next controlled visual discovery experiment (prepared, not run)

Run it on rights-cleared EVL-014 fixtures, not on this vlog.

**Arms:**
- Control: the existing full plan at 0.25 fps, low resolution.
- Test: opt-in temporal evidence, keeping numeric timestamps plus the clock-string diagnostic label.

**Measures:**
- Number of nominations
- Rows outside the source (EVD-024)
- Rows in range that point at the wrong footage (BUG-002), checked against annotated events
- Payoff recall

**Estimate:** about 42 input tokens per source second plus a 3k prompt. Two 180 s fixtures with two requests per arm come to 4 requests, about 42k input tokens and 720 YouTube seconds. An optional pass of six 20 s windows per fixture adds about 12 requests of about 4k tokens each. It needs explicit approval.
