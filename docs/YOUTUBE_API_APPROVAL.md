# YouTube written approval and audit: the official process (DSC-014)

December 11, 2026. Written for the owner. This is research only: **nothing has been submitted**, and no form has been opened with the owner's account. The facts below come from Google's public pages, read on December 11, 2026. Re-read them before acting, because they change.

## Where written approval comes from

- **YouTube API Services Developer Policies, III.G.1** says that requests for YouTube's prior written approval go through the YouTube API Services contact form: https://support.google.com/youtube/contact/yt_api_form
- **The same form is the "YouTube API Services – Audit and Quota Extension Form".** It is filed per API Client. It serves three purposes:
  - quota increases;
  - compliance audits;
  - approval requests.
- **There is no separate path for permission to download content (III.E.1).** A request like that would be made through this form, and would describe the use case in full.
- **Related forms:**
  - appeals: https://support.google.com/youtube/contact/yt_api_appeals
  - change of control: `yt_api_change_of_control_form`

## What the form asks for

- the legal name and address of the organisation or individual;
- a primary website (https);
- the API Client's primary access URL, i.e. where users reach it;
- a publicly accessible privacy policy URL;
- the terms of service shown to users;
- the Google Cloud project number that holds the API key;
- the use case, from a list that includes "Internal Company Tool";
- screenshots:
  - the privacy policy;
  - the home page, showing the privacy link and YouTube branding;
- for internal tools, an end-to-end screencast of the whole workflow. The form says static screenshots alone are not enough.

The form also asks for a description of every YouTube API feature used and how data is stored and deleted.

## What Clipr lacks today

| Requirement | State |
|---|---|
| Public https website and access URL | None. Clipr runs on `127.0.0.1` for one user. |
| Public privacy policy URL | The pages at `/terms` and `/privacy` exist but are local only (DSC-009). |
| Branding screenshots | The official asset is in the Discover header (DSC-007). The brand-site minimum size has not been checked (DSC-013). |
| Screencast | Not made. It would show live data, so it needs a live session and its own approval. |
| Clear statement of the downloader | Depends on DSC-010. The form would have to describe the yt-dlp path honestly. A request to keep it would ask YouTube to approve downloads. |

## Options for the owner

1. **Do not apply.** Use Discover only in sample mode, or not at all, and keep the downloader (DSC-010: no Discover).
2. **Local-files-only, without applying** ([LOCAL_FILES_ONLY.md](LOCAL_FILES_ONLY.md)): remove the non-API paths, then decide whether Discover may go live without written approval. Default quota does not normally need an audit.
3. **Apply for approval to keep the downloader beside Discover.** This needs:
   - a public website and privacy policy;
   - the Cloud project number;
   - a screencast;
   - an honest description of the download feature.

   Approval is at YouTube's discretion, and nothing suggests it is given for personal tools.
4. **A fully separate application** for Discover, with its own API Client, that never downloads.

## Approval still needed from the owner

Each step below needs the owner's explicit approval:

- submitting any form;
- creating a public website or privacy page;
- sharing the Cloud project number or personal details with Google;
- recording a screencast with live data.

Personal details (name, address, email) would come from the owner and would not be stored in this repository.
