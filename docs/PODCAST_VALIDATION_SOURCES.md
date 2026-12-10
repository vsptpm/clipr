# Podcast validation sources: candidates

December 6, 2026. Task EVL-011. **One source has been downloaded and processed: candidate 2, NASA episode 418, chosen by the owner.** Nothing else on this page has been downloaded. The rest is a shortlist for the owner to choose from before any download.

## How this list was made, and its limits

- Web pages only were read, by an automated search. Licence wording below is as relayed by a tool that summarises pages. **Someone must open each licence page and read it before a download.**
- Speaker counts come from show notes or transcript labels, not from listening.
- YouTube pages could not be read (bot check), so no YouTube upload's licence flag is verified. Only one candidate has a YouTube identifier at all. Studio creates a project from a YouTube link; the other candidates would go through the command line (`python -m engine transcript` on a local file) or need a matching YouTube upload.
- A licence that allows derivatives covers copyright. It does not cover a guest's publicity rights or third-party music in an intro. Clips made here are for internal evaluation.

## Wanted

English conversation, preferably two speakers, 60 to 120 minutes, a licence that allows excerpts (public domain, CC0, CC BY, CC BY-SA, CC BY-NC, CC BY-NC-SA; not NoDerivatives), and if possible an official transcript to score recognition against.

## Candidates

| # | Show and episode | Length | Speakers | Licence as stated, and where | Covers the audio? | Transcript | Suitability and risks |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | This Week in Evolution 129, "How avocados do it", August 31, 2026. [Page](https://www.microbe.tv/twievo/twievo-129/). Alternates: 131 (75 min), 130 (74 min) | 87 min | 2 co-hosts | "Content on this site is licensed by MicrobeTV, Inc under a Creative Commons Attribution 3.0 License", footer of [microbe.tv](https://www.microbe.tv/) | Probably. Audio is not named | None found | Two-host science discussion in the middle of the wanted length. Theme music is by a commercial band: leave out the intro and outro. Needs attribution |
| 2 | NASA, Houston We Have a Podcast 418, "Ascension: Looking Back at the Space Shuttle", April 17, 2026. [Page](https://www.nasa.gov/podcasts/houston-we-have-a-podcast/ascension-looking-back-at-the-space-shuttle/) | 66 min | 2: host and guest | No Creative Commons licence. [NASA media guidelines](https://www.nasa.gov/nasa-brand-center/images-and-media/): NASA content "generally are not subject to copyright in the United States" | In principle. A general policy, not a statement per episode | **Official, with speaker labels, on the episode page** | The best reference transcript of the set. Music cues may be third-party. No NASA insignia or implied endorsement |
| 3 | NASA, Houston We Have a Podcast 433, "Callsign White Flight", August 14, 2026. [Page](https://www.nasa.gov/podcasts/houston-we-have-a-podcast/callsign-white-flight/) | 66 min | 2: host and guest | As 2 | As 2 | Official, with speaker labels | An interview with long answers. The guest is a retired private individual: internal use only |
| 4 | Going Linux 482, "Listener Feedback", October 19, 2026. [Page](https://goinglinux.com/episode-482-listener-feedback/) | 61 min | 2 co-hosts | "Going Linux Podcast by Larry Bushey is licensed under a Creative Commons Attribution 4.0 International License", site and feed | Yes: names the podcast | None. A timed topic list | The clearest licence wording. Casual co-host talk. Only just 60 minutes |
| 5 | Self-Hosted 145, "The Great Plexodus", March 21, 2025. [Page](https://www.jupiterbroadcasting.com/show/self-hosted/145/). Alternate: 143 | 60 min | 2 co-hosts | "Our shows are licensed under Creative Commons BY-SA 4.0", footer of [jupiterbroadcasting.com](https://www.jupiterbroadcasting.com/) | Yes: "our shows" | None | Contains sponsor reads. ShareAlike applies to clips. A YouTube playlist is linked from the show page; its contents and licence flag are unverified |
| 6 | LINUX Unplugged 695, "Crouching Echo, Hidden Mouse", November 30, 2026. [Page](https://www.jupiterbroadcasting.com/show/linux-unplugged/695/) | about 78 min | 4 or more | As 5 | Yes | VTT and SRT files, probably machine-made | **Not two speakers.** A multi-speaker case with timed text. Inserted adverts may shift timing between audio and transcript |
| 7 | Emacs Chat 31 (Sacha Chua), October 2, 2026. [Post](https://sachachua.com/blog/2026/10/oct-2-emacs-chat-31-pedro-a-aranda-gutierrez/). YouTube `aEnacESU-DU` | about 60 min | 3 | "Please feel free to reuse or share stuff under a Creative Commons Attribution license unless otherwise noted", blog footer | **Unclear.** Informal, no version, does not name video or the guest's part | VTT and text on the post | The only candidate with a YouTube identifier. Screen sharing, so parts are visual. Ask the author before use |
| 8 | FOSS and Crafts 61, "A Textile Historian's Survival Guide", December 10, 2023. [Page](https://fossandcrafts.org/episodes/061-textile-historians-survival-guide.html) | 74 min | 2 or 3, unverified | "Licensed under CC BY-SA 4.0 International", feed and site | Yes | None | A non-technical topic for variety |
| 9 | This Week in Virology 1375, "One Virus is Not Enough", November 15, 2026. [Page](https://www.microbe.tv/twiv/twiv-1375/) | 109 min | 3 | As 1 | As 1 | None | Fills the upper end of the length range. A panel, not two speakers |

## Selected: NASA, Houston We Have a Podcast 418

Chosen by the owner on December 6 as the first conversational audio benchmark, for local internal evaluation. Fixture `nasa-hwhap-418` in `examples/transcription-fixtures.json`.

| | |
| --- | --- |
| Episode | "Ascension: Looking Back at the Space Shuttle", published April 17, 2026, recorded March 13, 2026. Host Leah Cheshier, guest Steven Hirshorn |
| Media file | The MP3 linked from the episode page, served by nasa.gov. 47,235,340 bytes, 3,935.9 s. SHA-256 `ba5c3f64c63f46e83ca00bfa27413a16a06ee72ff54cfe01fbb39c39ead58e27` |
| Rights as read | NASA media guidelines: NASA content is generally not subject to copyright in the United States. No licence is stated on the episode page itself. The guest is a NASA employee speaking in that role |
| Third-party material | Intro and outro music, with no credit on the page. **Excluded:** 89.7 to 112.6 s and 3,831.6 to 3,851.7 s. No other third-party material is named on the page |
| Re-checked | December 10, 2026, before the audio was downloaded again on the Mac (same SHA-256). The episode page is unchanged and states no licence or music credit. The guidelines page (updated October 27, 2026) adds a section, "Super Intelligence (SI) Applications": no attribution of model output to NASA, no insignia with SI-generated imagery or in training, no implied NASA review or endorsement. It does not forbid processing NASA content. Sending the spoken transcript to Gemini for internal highlight selection fits within it, with the music spans left out. [SPRINT_14.md](SPRINT_14.md) |
| Conditions kept | Internal evaluation only. No NASA insignia, no implied endorsement, clips not published. Media and transcripts stay outside Git |
| Reference | The official transcript on the episode page: 32 turns, two speakers, 8,859 words, music cues marked |
| What it cannot show | Speaker framing (audio only). Fast turn-taking: 32 turns in 66 minutes, the guest speaking 88% of the time |

Result: [BENCHMARKS.md](BENCHMARKS.md#podcast-transcription--nasa-episode-418--local). Draft sentence and turn annotations: `storage/validation/transcription/annotations/nasa-hwhap-418.annotations.json`, made by `python tests/podcast_annotations.py nasa-hwhap-418`.

## Two-speaker video, for speaker framing

Searched on December 6 by a web-only agent. **Nothing was downloaded and no frame was seen.** Licences are as stated on the Wikimedia Commons file page or the DVIDS page; YouTube pages were not read. "Reviewed" means the Commons page records that a reviewer confirmed the licence on YouTube on that date. **The picture layout is unverified for every one**: someone must look at a frame before any is used, since a single wide shot, a cut between cameras and a split screen test different things.

| # | Video | Length | Speakers | Licence as stated | Transcript | Risks |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Kareem Abdul-Jabbar with Tyler Cowen, Mercatus Center, February 2, 2016. [Commons](https://commons.wikimedia.org/wiki/File:Kareem_Abdul-Jabbar_with_Tyler_Cowen_at_the_Mercatus_Center,_February_2016.webm) | 82 min, 1080p | 2 | CC BY 3.0, reviewed March 22, 2016. Credit Mercatus Center | External, not opened | May be a live event with audience shots. Guest publicity rights |
| 2 | Pretty Big Deal with Ashley Graham: Whitney Cummings, November 26, 2019. [Commons](https://commons.wikimedia.org/wiki/File:Pretty_Big_Deal_with_Ashley_Graham_-_Whitney_Cummings_Breaks_Down_Codependency.webm) | 48 min, 720p | 2 | CC BY 3.0, reviewed March 27, 2020 | None | Celebrity publicity rights, branded intro, possible cutaways. Under 60 minutes |
| 3 | The LOGSTAT Video Podcast 64, August 6, 2026. [DVIDS](https://www.dvidshub.net/video/1017775/sustainment-transformation-with-amc) | 38 min | 2 | Marked public domain, subject to the DVIDS copyright page | Captions and transcript offered | Download needs a DVIDS account. Publicity rights not waived, a non-endorsement notice for commercial use. Short |
| 4 | The LOGSTAT Video Podcast 69, September 10, 2026. [DVIDS](https://www.dvidshub.net/video/1022396/strong-sergeants-strong-soldiers-strong-squads) | 35 min | 2 | As 3 | Captions and transcript offered | As 3 |
| 5 | Conversations in Science: Dan Rather and Jennifer Doudna, February 8, 2017. [Commons](https://commons.wikimedia.org/wiki/File:Conversations_in_Science_with_Dan_Rather_%26_Jennifer_Doudna_-_CRISPR.webm) | 38 min, 1080p | 2 | CC BY 3.0, reviewed October 14, 2021 | None | A produced programme: graphics, music and cutaways likely |
| 6 | Richard Stallman on Free Software, Singularity Weblog, April 1, 2016. [Commons](https://commons.wikimedia.org/wiki/File:Richard_Stallman_on_Free_Software-_Freedom_is_Worth_the_Inconvenience.webm) | 65 min, 1080p | 2 | CC BY 3.0, reviewed February 7, 2017 | None | In person or a video call is not stated |
| 7 | Joshua Rifkin interviewed by Denise Gallo, Library of Congress, 2006. [Commons](https://commons.wikimedia.org/wiki/File:Joshua_Rifkin_in_an_interview_with_Denise_Gallo_(Library_of_Congress,_2006).webm) | 55 min, 480p | 2 | Public domain claimed as a federal work, not reviewed | None | The guest is not a federal employee, so the claim is weaker. Low resolution. The interviewer may be off camera |
| 8 | Reza Aslan, Conversations with Tyler, October 12, 2022. [Commons](https://commons.wikimedia.org/wiki/File:Reza_Aslan_on_Martyrdom,_Islam,_and_Revolution_-_Conversations_with_Tyler.webm) | 60 min, 720p | 2, captioned left and right | CC BY 3.0 claimed, **not reviewed** | None | Licence unconfirmed |

### Preflight of candidate 1, December 6

Checked directly, without downloading the video. The Commons file page and its API record, the YouTube watch page as served that day, and 25 still thumbnails from the Commons thumbnail service, one every 200 s, were read. The stills were looked at and not kept in the project.

| Question | Finding |
| --- | --- |
| Original and exact video | YouTube `lIRr6C62Hzk`, channel Mercatus Center, published February 2, 2016, 4,897 s. Now titled "Kareem Abdul-Jabbar on Fighting Bruce Lee, Growing Up in Harlem, and Basketball". The Commons file is a copy of it made with video2commons: 1,406,466,954 bytes, WebM (VP8, Vorbis), 1920x1080, 4,897.0 s, SHA-1 `a81ce33724d7374344d7af50b80330746b1df275` |
| Licence on the recording | The YouTube page itself shows "Creative Commons Attribution license (reuse allowed)" on December 6, 2026. Commons records CC BY 3.0, confirmed by a reviewer on March 22, 2016. Attribution to Mercatus Center is required |
| Third-party content | A stage event with an audience: heads in the wide shot, and the last ten minutes look like audience questions, so other people's voices. A book with its cover on the table. Mercatus Center branding on the set. The licence covers Mercatus's recording, not the guest's publicity rights. Audio was not heard, so music at the start or end is unknown |
| Both speakers on screen | Only in the wide stage shot: 7 of 25 stills, and there each person is about a twelfth of the frame width. 18 of 25 stills are a close shot of one person (9 each) |
| Cuts and framing | Three cameras with live cuts: a wide shot and one close shot per speaker. Not a static two-shot and not a split screen |
| Authorised way to get it | The Commons file, by direct download from upload.wikimedia.org under its licence. Commons also serves 480p and 240p versions. It is 82 minutes, over Studio's 60-minute limit, so today it would go through the command line or as an excerpt |
| Transcript | Mercatus publishes one, linked from the page. Not opened |

**Suitability for RFM-002: partial.** It tests camera cuts, a face that disappears when the director cuts away, and choosing between two small faces in the wide shot. It does not test the common podcast picture, two people side by side in one static shot, where choosing the speaker is the whole problem: here the director has already chosen. **Not downloaded at the time of this preflight.** The owner approved the download later the same day: [acquired](#acquired-candidate-1-december-6). A static two-shot source is still wanted. The proposed evaluation is in [SPEAKER_FRAMING_EVALUATION.md](SPEAKER_FRAMING_EVALUATION.md).

### Acquired: candidate 1, December 6

The owner approved acquisition for internal evaluation. Record: `examples/speaker-framing-fixtures.json`, key `cowen-abdul-jabbar-2016`.

| | |
| --- | --- |
| Source | Wikimedia Commons, [file page](https://commons.wikimedia.org/wiki/File:Kareem_Abdul-Jabbar_with_Tyler_Cowen_at_the_Mercatus_Center,_February_2016.webm), fetched from upload.wikimedia.org. Original: YouTube `lIRr6C62Hzk`, Mercatus Center |
| Attribution | Mercatus Center, "Kareem Abdul-Jabbar (full) \| Conversations with Tyler", CC BY 3.0, via Wikimedia Commons |
| Licence | Creative Commons Attribution 3.0 Unported. Read again from the Commons API on the day of the download: CC BY 3.0, attribution required, artist Mercatus Center |
| File | 1,406,466,954 bytes. WebM, VP8 1920×1080 at 29.97 frames a second, Vorbis stereo 44.1 kHz, 4,896.998 s, stream timebase 1/1000 |
| Checksums | SHA-1 `a81ce33724d7374344d7af50b80330746b1df275`, equal to the Commons record. SHA-256 `9c31d8dd000aadc1844844c24b8a79299955eaf4465ef374c4fff35999056246` |
| Where | `storage/validation/video/raw/cowen-abdul-jabbar-2016.webm`, outside Git, set read-only. Excerpts are cut to temporary files; the original is never edited and no proxy is kept, so every time below is an absolute source second |
| Disk | 141 GB free before the download, 1.4 GB used |
| Left out | The first 15 s (a location caption) and everything from 3,780 s, where audience questions begin and members of the audience are shown in close-up. Set branding and a book cover are in most shots and cannot be cut around |

The first attempt stopped at 185 MB with a transfer error and a wrong checksum. It was resumed, not restarted, and the finished file matches.

**What the recording holds, by detector.** `tests/speaker_excerpt_scout.py` decoded it once at one frame a second with the YuNet model already on disk (no new model) and FFmpeg's scene score. Between 15 s and 3,780 s: 263 camera cuts, 4.2 a minute. 196 close shots (3,001 s, median 10.8 s, 119 framed right of centre and 77 left), 63 wide shots (715 s, median 9.8 s), 3 shots with no face found (22 s). In the wide shot the tallest face is a median 5.8% of the frame height, against 28.5% in a close shot, so **"wide shot" and "small faces" are the same shots here**. The picture cannot say who is speaking: a cut from one close-up to the other is where a handoff is likely and nothing more.

**Excerpts.** Ten of 60 s, chosen by rule from that pass and looked at on contact sheets: three with the most cuts, three around a cut from one close-up to the other, three around the longest wide shots, one around a shot with no face found. They are in `storage/validation/video/scout/manifest-unfilled.json`, in the shape `tests/speaker_framing_benchmark.py` reads, with empty turns, cuts and faces and no annotator. **They are not annotated.** The detector's boxes and cuts are kept apart in `scout.json` and must not be copied into the manifest: a detector cannot be scored against itself. Speaker `a` is on the left of the wide shot.

**Dry run of both framing methods, no score.** `tests/speaker_framing_dry_run.py` framed each excerpt, and the three longest close shots and three longest wide shots on their own, with today's method and with the opt-in speaker prototype of the open-source research session (`CLIPR_ACTIVE_SPEAKER=1`) and compared the crop paths. It says what each did. It does not say which was right: that needs the annotations.

| Excerpt | Source time | What it is | Detected cuts | Today's framing | Crop travel | Prototype: windows with a vote | Prototype changed the crop | Seconds: today, prototype |
| --- | --- | --- | ---: | --- | ---: | --- | --- | --- |
| e01 | 10:30 to 11:30 | close-up to other close-up | 4 | declined | 0.00 | 0 of 121 | no | 3.1, 11.2 |
| e02 | 12:04 to 13:04 | face loss | 3 | declined | 0.00 | 0 of 122 | no | 3.3, 8.7 |
| e03 | 21:33 to 22:33 | close-up to other close-up | 3 | declined | 0.00 | 0 of 120 | no | 3.2, 8.9 |
| e04 | 26:48 to 27:48 | small faces | 5 | declined | 0.00 | 0 of 121 | no | 3.4, 8.5 |
| e05 | 32:30 to 33:30 | camera cuts | 8 | declined | 0.00 | 0 of 123 | no | 3.5, 8.9 |
| e06 | 36:10 to 37:10 | small faces | 3 | declined | 0.00 | 0 of 121 | no | 3.3, 8.2 |
| e07 | 39:30 to 40:30 | camera cuts | 8 | declined | 0.00 | 0 of 123 | no | 3.3, 8.5 |
| e08 | 45:08 to 46:08 | small faces | 3 | declined | 0.00 | 0 of 121 | no | 3.2, 8.1 |
| e09 | 54:51 to 55:51 | close-up to other close-up | 3 | declined | 0.00 | 0 of 121 | no | 3.5, 9.2 |
| e10 | 57:45 to 58:45 | camera cuts | 9 | declined | 0.00 | 0 of 121 | no | 3.6, 10.0 |
| c1 | 42:23 to 43:23 | one close shot, no cut | 0 | 61 keyframes | 0.55 | 0 of 120 | no | 3.4, 9.6 |
| c2 | 43:54 to 44:54 | one close shot, no cut | 0 | 61 keyframes | 0.88 | 0 of 120 | no | 3.5, 9.9 |
| c3 | 46:47 to 47:47 | one close shot, no cut | 0 | 61 keyframes | 0.67 | 0 of 120 | no | 3.6, 9.5 |
| s1 | 27:04 to 27:31 | one wide shot, no cut | 0 | declined | 0.00 | 0 of 54 | no | 1.6, 3.8 |
| s2 | 36:22 to 36:58 | one wide shot, no cut | 0 | declined | 0.00 | 0 of 73 | no | 2.0, 4.7 |
| s3 | 45:15 to 45:59 | one wide shot, no cut | 0 | declined | 0.00 | 0 of 90 | no | 2.4, 6.0 |

Today's framing declined all 10 of ten 60 s excerpts that contain cuts ("Insufficient single-face coverage"), which leaves the export on its default framing; it tracked the face in 3 of three single close shots with no cut (crop travel 0.55 to 0.88 of the frame width) and declined 3 of three single wide shots. The speaker prototype cast 0 votes in 1,791 half-second windows and changed the crop on 0 of 16 runs. Framing a 60 s excerpt took 3.1 to 3.6 s today and 8.1 to 11.2 s with the prototype on. Crop travel is the summed sideways movement of the crop centre as a share of the frame width. A window is the prototype's unit of decision.

What this does and does not show. Neither method frames this recording as it is cut. Reading the code for why, which was not tested separately: today's tracker wants exactly one face in at least 60% of its sampled frames with no gap over 1.5 s across the whole clip, and a clip that crosses into the wide shot breaks that; the prototype wants two faces of at least 24 pixels in an analysis frame 320 pixels wide, and in the wide shot a face is about 6% of the frame height, near 10 pixels, while a close shot has one face. So the prototype abstains everywhere, which is its safe behaviour and also means it adds nothing here. Tracking shot by shot, so that a wide shot does not cancel the close shots around it, is the gap this recording exposes in today's method. Whether a tracked close shot keeps the speaker fully in frame is unmeasured. The accuracy run belongs to `tests/speaker_framing_benchmark.py` and waits for a person's annotations. This remains a multi-camera stage recording: nothing here is evidence about a static two-shot.

Candidate 1 is the strongest on paper: a reviewed licence, 1080p, 82 minutes, two named speakers. Only candidates 1 and 6 are over 60 minutes with a reviewed licence. Set aside: other Conversations with Tyler files (licence review pending), event recordings with an audience, panels of three or more, and anything under 30 minutes. Not searched: the Internet Archive, NIH VideoCast, conference archives.

## Looked at and set aside

| Source | Why |
| --- | --- |
| Security Now and other TWiT shows | NoDerivatives licence: "Nor may you create derivatives of our shows" |
| 80,000 Hours Podcast | All rights reserved. A good fit otherwise, so written permission would be needed |
| The Changelog | Terms forbid modification |
| Software Engineering Radio, Mindscape, Rationally Speaking, AXRP | No licence that allows excerpts was found |
| Late Night Linux, Sustain, Coder Radio, Free as in Freedom | Licence allows excerpts, but episodes are well under 60 minutes or have about four hosts |
| Hacker Public Radio | CC BY-SA, but no two-person episode of the right length was found |

Not reached or not checked: Open Source Security Podcast, Destination Linux, Ubuntu Podcast, Library of Congress, NIH, LibriVox, Wikimedia Commons.

## Gaps against the release plan

- **Two speakers, 60 to 120 minutes, clear licence, official transcript:** only the two NASA episodes meet all four, and they are at the short end.
- **Speaker turns and sentence boundaries:** no candidate has annotated boundaries. A reviewer would have to mark them (EVL-011's acceptance criterion).
- **Video:** eight two-speaker videos with a stated licence are listed above, none with a verified layout and none downloaded, so speaker framing (RFM-002) stays untested.
- **Malayalam and mixed-language sources (P4, P5):** not searched in this pass.

## Suggested shortlist, for the owner to confirm

1. NASA 418 or 433: the reference transcript makes recognition and boundaries measurable.
2. This Week in Evolution 129: two hosts, 87 minutes, CC BY.
3. Going Linux 482: casual talk, the clearest licence.
4. LINUX Unplugged 695, if a multi-speaker case is wanted.

Before any download: read each licence page, confirm the choice, and record it in `examples/transcription-fixtures.json` with provenance and licence, as the existing fixtures are.
