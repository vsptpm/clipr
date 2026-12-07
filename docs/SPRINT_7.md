# Clipr Sprint 7 · Long-form English podcast workflow

The release decision below describes the Sprint 7 checkpoint. The owner subsequently approved the Windows personal alpha while keeping the original performance criterion open. [Personal alpha rollout](PERSONAL_ALPHA.md)

Baseline `98e1439`. Scope covers LFA-005, LFA-009, LFA-013, EDT-012, RFM-002 and EVL-012. The work keeps Windows and the existing installed models. Tests use isolated Studio storage, jobs and provider state.

## Implemented workflow

The shared policy keeps native YouTube analysis at 60 minutes. An opt-in switch enables Studio English transcript projects and local media up to 240 minutes. Other Studio languages keep their 60-minute limit and standard highlight lengths are unchanged. Native video routes reject long and uploaded-only projects before provider admission. The user can create an authorised local project without a YouTube URL. Source upload checks length and reserves free disk space. Recognition checks chunk and temporary-file budgets. Studio bounds stage runtime and monitors its subprocess memory.

Studio reuses whole-source transcript cues in selected highlights and assembled stories. Saved role imports require the matching transcript fingerprint and ordered row IDs. A structurally incomplete moment or one that drops a needed qualification is refused. The Story budget offers 60 or opt-in 90 seconds. The layout experiment converts a selected highlight to editable per-shot Story segments and leaves manual layouts available. It uses the installed YuNet model and abstains from speaker attribution when evidence is uncertain.

## Initial isolated measurements

| Fixture | Duration | Transcript route | Windows | First Studio job | Repeat |
| --- | ---: | --- | ---: | ---: | ---: |
| Court | 7,745.07 s | Supplied timed cues from the earlier real recognition run | 5 | 2.68 s | 2.23 s, all windows reused |
| Generated limit fixture | 14,400 s | Generated timed cues with silent media | 9 | 2.27 s | 1.85 s, all windows reused |

The courtroom and generated titles and chosen moments came from deterministic saved answers. The court's last row reached 7,744.12 s, and the synthetic source's last row reached 14,213 s. Their final-third highlights and multi-cut stories used the normal Studio worker after the API accepted the source and edits.

The late court highlight first revealed a 66 ms picture start offset and two missing frames. On repeat after rebasing continuous highlights to the same first-frame clock as a Story cut, the 22 s video held 660 frames and started with the audio. The final court highlight and two-cut Story both measured −16.2 LUFS and −2.2 dBTP. Their final render wall times were 16.98 and 13.58 s with sampled combined peaks of 468 and 531 MB. The silent generated fixture preserved silence and exported both clips with matching audio and video durations in 10.19 and 13.26 seconds.

The authorised Mercatus recording was verified locally at 4,896.998 seconds. The 960-pixel MP4 derivative used for Studio ingest is 806,070,069 bytes and rounds to 4,897.008 seconds. It retains source-relative time. As a separate real-media check, an experimental 45-second selection produced three editable shots with centre, track and centre layouts. Planning took 10.73 s, used 153 MB peak RSS and 7.3 MB of temporary files. Export took 46.23 s and used 826 MB peak RSS. Its 1,350 video frames and audio both span 45.0 s with zero measured start offset. The output measured −16.1 LUFS and −2.9 dBTP. Independent speaker labels remain pending.

## Full podcast validation and release decision

The existing Whisper Small model recognised all nine chunks of the Mercatus MP4. The transcript has 1,282 segments and 849 sentence rows with recognised word timings. Its last speech was at 4,884.525 seconds and it reported no unread intervals. Wall time was 1,517.4 seconds, about 18.6 minutes per source hour. The initial process ran alone until two isolated helpers joined the same stage cache. Four chunks came from those helpers. Sampled peak RSS for the original recognition process and its children was 714 MB after monitoring began. Combined recognition temporary files peaked at 57 MB. The RSS sample does not include the two independent helpers. The stand-alone source copy consumes 806 MB and a second copy is required by Studio. The ingest benchmark used the upload handler with a local file handle, so its memory figure excludes browser multipart spooling.

The isolated Studio created the local project, ingested the video in 1.84 seconds, reused the completed transcript and read three saved answer windows in 2.33 seconds. The repeat took 2.79 seconds and reused all three windows. One of the three deterministic nominations survived semantic deduplication and began at 3,706.765 seconds. This tests late-source routing and persistence. Independent editorial relevance and diversity are open. A separate Chrome byte-range check sought and played at 3,290, 3,707 and 4,750 seconds in 108–145 ms. The Studio browser suite separately verifies edits at the end of a four-hour source.

| Mercatus export | Render wall time | Combined sampled peak RSS | Loudness | True peak |
| --- | ---: | ---: | ---: | ---: |
| 17.43 s continuous highlight | 21.40 s | 506 MB | −16.7 LUFS | −2.9 dBTP |
| 17.40 s, six shot-framed segments | 30.60 s | 1,112 MB | −16.7 LUFS | −2.8 dBTP |
| 15.70 s, two narrative cuts | 13.70 s | 694 MB | −15.9 LUFS | −2.9 dBTP |

All three started with zero measured audio/video offset. The continuous highlight initially had a 72 ms audio tail. Rounding its audio sample count to the planned video frame count reduced the gap to 0.33 ms. The two Story exports have matching audio and video durations. Eight measurable cut starts showed 0–6 ms envelope offset against the source. The 0.4-second first shot was too short for the comparison. The contact sheet showed the close-up retained and captions readable across fit transitions. It also showed audience footage a minute before the previously estimated 3,780-second cutoff. Treat these exports as internal evidence and recheck what can be shown or sent before any external review. This does not establish speaker attribution or independent caption accuracy.

Two original saved NASA Gemini role answers passed the Studio import at 82.71 and 73.50 seconds. One omitted context and one split a sentence between roles, and Studio refused both. The longer two-cut Story exported in 32.04 seconds and measured −16.7 LUFS and −1.7 dBTP. Its starts matched and streams differed by 18.7 ms. The Mercatus and court role fixtures are synthetic, separate from this NASA replay.

The browser recovery fixture seeded one completed and one exhausted recognition chunk. Studio then used its existing stage store and worker. The initial job failed with a source range. **Continue without failed parts** retained the completed chunk and clearly reported 30–60 s as unread. The browser also checked failed-window retry, scheduled cancellation and resume. A separate isolated process test terminated a stage at the timeout and when it exceeded a configured memory ceiling. Duration regressions confirmed an oversized native analysis exits before constructing a provider client.

**Live rollout stays off.** The 25-minute recognition run exceeded the [MVP target](MVP_RELEASE_PLAN.md#acceptance-criteria) of ten minutes of local work for each source hour even with the helper processes. The sandbox verifies English transcript and local media processing up to four hours. The live Studio is still on its prior 60-minute policy. Cold-recognition performance, independent editorial scores and speaker labels remain open. Under the sprint's release condition, the verified work remains committed locally and live Studio was left running.

## Withdrawn first live video podcast experiment

**December 7 decision:** the Mercatus experiment was cancelled before execution. Its transcript and recordings remain local. The following figures are the historical plan. A future experiment needs a different cleared source and fresh approval. [Personal alpha record](PERSONAL_ALPHA.md#cancelled-mercatus-experiment)

For an independently rights-cleared full 82-minute transcript, use the currently verified Gemini 3.1 Flash Lite text route with the existing three-window plan. The saved transcript produces 87,889 UTF-8 bytes of prompt text and instructions. The current reserve estimator gives 36,700 input tokens in total and 12,687 for the largest request. Budget about 27,000–37,000 input and up to 1,500 output tokens for planning. These are estimates from the previous English runs. Recompute for the authorised transcript and check availability, cooldown and shared RPM, TPM and daily room before making any request. Use at most three requests, zero retries and zero YouTube seconds. Record actual usage, late coverage and independently scored editorial results. Repeating the identical plan should reuse the stage cache. A filtered excerpt study can only go ahead after the allowed intervals have been confirmed. This proposal has made no calls.

## Final verification

At clean code commit `ee0ce14`, 294 Windows backend tests, 141 browser checks across all eight suites, TypeScript and the isolated Next.js production build passed. The separate Chrome range check passed all four checks. The final Studio exports were also rechecked for all three long sources.

Sprint Gemini use was zero. The shared ledger was at 105 calls, 676,400 metered input and 35,277 output tokens before and after. The loopback API and frontend returned HTTP 200, the worker heartbeat was current, and SQLite quick and foreign-key checks passed. Live Studio contained eight projects, 13 clips and 29 terminal jobs. The release gate keeps publication and restart pending review.

Local evidence is in `storage/validation/sprint7/`, including `podcast-verified/report.json`, `podcast-source-comparison.json`, `podcast-preview-playback/long-source-preview/preview.json`, `court-final/report.json`, and `four-hours-final/report.json`. [Windows usage guide](PODCAST_STUDIO.md)
