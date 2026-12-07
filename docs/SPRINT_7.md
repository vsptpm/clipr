# Clipr Sprint 7 · Long-form English podcast workflow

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

The late court highlight first revealed a 66 ms picture start offset and two missing frames. On repeat after rebasing continuous highlights to the same first-frame clock as a Story cut, the 22 s video held 660 frames and started with the audio. It measured −16.3 LUFS and −2.0 dBTP. The court story measured −16.2 LUFS and −2.2 dBTP. Their render wall times were 11.21 and 15.44 s with sampled combined peaks of 440 and 532 MB. The silent generated fixture preserved silence and exported both clips with matching audio and video durations.

The authorised Mercatus recording was verified locally at 4,896.998 seconds. The 960-pixel MP4 derivative used for Studio ingest is 806,070,069 bytes and rounds to 4,897.008 seconds. It retains source-relative time. As a separate real-media check, an experimental 45-second selection produced three editable shots with centre, track and centre layouts. Planning took 10.73 s, used 153 MB peak RSS and 7.3 MB of temporary files. Export took 46.23 s and used 826 MB peak RSS. Its 1,350 video frames and audio both span 45.0 s with zero measured start offset. The output measured −16.1 LUFS and −2.9 dBTP. Independent speaker labels remain pending.

The real 82-minute recognition and full Studio replay are measured separately from deterministic editorial discovery. [Windows usage guide](PODCAST_STUDIO.md)
