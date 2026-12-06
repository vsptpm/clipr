# Podcast validation sources: candidates

December 6, 2026. Task EVL-011. **Nothing on this page has been downloaded or processed.** It is a shortlist for the owner to choose from before any download.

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
- **Video:** none of the two-speaker candidates has verified video, so speaker framing (RFM-002) stays untested.
- **Malayalam and mixed-language sources (P4, P5):** not searched in this pass.

## Suggested shortlist, for the owner to confirm

1. NASA 418 or 433: the reference transcript makes recognition and boundaries measurable.
2. This Week in Evolution 129: two hosts, 87 minutes, CC BY.
3. Going Linux 482: casual talk, the clearest licence.
4. LINUX Unplugged 695, if a multi-speaker case is wanted.

Before any download: read each licence page, confirm the choice, and record it in `examples/transcription-fixtures.json` with provenance and licence, as the existing fixtures are.
