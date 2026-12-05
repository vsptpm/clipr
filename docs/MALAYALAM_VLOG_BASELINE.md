# Malayalam lifestyle vlog baseline · preflight stop

December 5, 2026. Source: https://www.youtube.com/watch?v=r2nlcsUDopQ, the held-out fixture of EVL-006.

An exploratory baseline run was requested on this source with one approved provider request. The run stopped at preflight. **No provider request was sent, no media was downloaded and no part of the source was analysed.** The source is still unseen and stays the held-out fixture under EVL-006.

## What was read

Only public page metadata, through the Studio metadata endpoint and the public watch page.

| Item | Finding |
| --- | --- |
| Channel | A family vlog channel, third party |
| Published | November 26, 2026, public |
| Duration | 11,441 s (3 h 10 min 41 s) |
| Caption tracks | One: Malayalam, auto-generated. No manual track and no English track |
| Licence | Standard YouTube licence. No Creative Commons marker |
| Build | `0bade32`, clean tree. Studio API and web answered 200, worker active |
| Quota at the time | 1,676.290 of 23,040 YouTube seconds used for the day. No cooldown on the default model |

## Why it stopped

1. **Duration limit.** Studio accepts sources up to 3,600 s and the engine refuses longer ones. The source is 3.2 times that. The production-default analysis cannot run on it without a code change, and the benchmark forbade changes before testing.
2. **Cost if the limit were lifted.** At the engine's own estimate of 53 tokens per second for low-resolution video, one native request would carry about 606,000 input tokens. The configured allowance is 250,000 tokens per minute with a 0.8 margin, so the request could not be reserved. It would also reserve 11,441 YouTube seconds, half the daily allowance. These are estimates. Nothing was sent.
3. **No authorised media.** The video is not openly licensed and belongs to a third party. Clipr has no downloader, and no local file with confirmed permission exists. Exports, timestamp checks against footage, framing and caption evaluation all need one.
4. **Captions.** The only track is auto-generated Malayalam. Clipr retrieves YouTube captions through the official API with the owner's authorisation, which is not available for a third-party video. A transcript would need local speech recognition on an authorised file.

## What it shows

- A family vlog can be more than three hours long. Sources over 60 minutes are a release requirement for the MVP, not an edge case. [Long-form analysis design](LONG_FORM_ANALYSIS.md)
- Before this source can be run as the final acceptance test, three things must exist: long-form analysis, an authorised local copy, and a transcript route for Malayalam that does not depend on the channel owner.

## Not done

No recommendation, export, review pack or rating sheet exists for this source, because nothing was analysed. None was fabricated.
