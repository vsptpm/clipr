# Sprint 32: YouTube Discover module (DSC-001 to DSC-009)

December 11, 2026. Owner-requested. **Implemented and verified in the sandbox and the isolated dev Studio. One owner-approved live check was run (see Follow-up). Not live in the Studio.** The v0.1.1 release candidate stays `3e543f7`; Discover is built on top of it and is not part of it.

## What it does

Discover helps the owner find promising source videos before spending time processing them. It is a separate module: search and metadata only.

- **Backend** (`studio/discover.py`): the official YouTube Data API v3 through the Python standard library (no new dependency).
  - **Search filters:** keyword, channel, publication dates (or "recent N days"), duration range, language relevance, region, official category, Creative Commons licence, and sorting by relevance, date or view count.
  - **Pagination:** page tokens.
  - **Video details:** title, channel, thumbnail, publication date, duration, views, likes, comments, declared language, licence and the YouTube URL. Anything YouTube does not return is shown as "Not available" or "Not declared".
- **Storage:** its own `discover.sqlite3` in the Studio folder. The Studio database schema is unchanged, so v0.1.0 and v0.1.1 compatibility is unaffected.
- **Settings › YouTube Data API:**
  - shows whether search is configured, with no key shown;
  - shows searches and units used today against an owner-set daily budget;
  - shows the reset time (midnight Pacific);
  - offers a connection test that runs only after confirmation and costs 1 unit.
- **Discover** in the main navigation:
  - search field, filter panel and presets;
  - compact result cards, with loading and empty states and pagination;
  - Open on YouTube and Save to watchlist;
  - YouTube attribution, with links to the YouTube Terms of Service and the Google Privacy Policy.
- **Watchlist and channels:**
  - saved videos, with personal notes and an "Already reviewed" status;
  - duplicate project detection (videos already used by a Clipr project);
  - saved channels, with "Search this channel";
  - user-defined presets.
- **Owner defaults:**
  - five presets: Malayalam lifestyle vlogs, Malayalam fitness, English podcasts, English lifestyle vlogs and English fitness;
  - each preset is Creative Commons only, last 30 days, 5–60 minutes;
  - fitness and podcasts are presets, not inferred YouTube categories;
  - nothing is searched until the owner presses Search.

## Terms review and the resulting design

Read from developers.google.com on December 11, 2026: the Developer Policies, the API Services Terms of Service, the Branding Guidelines and the quota pages.

| Policy | What Discover does |
|---|---|
| III.E.1: API clients must not "encourage, enable, or require others to download … YouTube audiovisual content without YouTube's prior written approval" | **No handoff to the downloader.** Discover never fetches media, never creates a YouTube-URL project and never starts analysis. "Use in Clipr…" requires two confirmations: reuse permission, and having the file with permission to hold and process it. It then opens only the local-file form, with the title filled in and no URL. |
| III.E.4.b and III.E.4.d: Non-Authorized Data (API-key use) kept at most 30 days, then deleted or refreshed | Caches expire after 6 h (searches) or 24 h (details). Saved items lose every YouTube field after 30 days and keep only the ID plus the owner's own note and status. **Refresh details** re-fetches them, after confirmation. |
| III.E.4.h: no derived metrics | Counts are shown exactly as returned. There is no ratio, score or prediction; a unit test pins the exact field list. |
| III.F.2.a and III.C.5: YouTube must be clear as the source; no modified results | Attribution appears on every Discover view. Titles and thumbnails are shown unmodified, and every card links back to YouTube. |
| III.A: link to the YouTube Terms of Service and the Google Privacy Policy | Links are shown in Discover. The client's own terms and privacy-policy obligations are open (DSC-009). |
| III.D.4: do not disclose credentials | The key is read from `CLIPR_YOUTUBE_API_KEY` (`.env`). It is sent only in the `X-Goog-Api-Key` header, never in a URL, and is never returned, logged or stored. Tests check the responses, the error messages and the database file. |
| Quota: `search.list` has its own daily allowance (100 calls); other methods use 10,000 units; resets at midnight PT | Two budgets, by default 50 searches and 1,000 units, both changeable in Settings. A request is refused before it is sent once the budget is spent. Identical concurrent requests are sent once. YouTube's own quota error gets a clear message. |

## Verification

Every check below used sample data or a fake transport, and provider usage was none. No request reached YouTube: the sandbox and the dev copy run with `CLIPR_YOUTUBE_API_KEY=` blank and `CLIPR_YOUTUBE_MOCK=1`.

- **Unit tests, 26 in `tests/test_discover.py`:**
  - search and pagination; filter mapping; the duration post-filter; missing metadata;
  - no derived metric; the key only in the header and never returned or stored; not configured;
  - invalid key; YouTube's quota error; the local budget refusing before sending; network failure (not cached); non-JSON answers;
  - cache hit and cache expiry; five concurrent identical requests sending one; 30-day deletion;
  - watchlist with duplicate project detection; refresh and connection test both needing confirmation;
  - channels; presets with the owner defaults;
  - no download route, no project and no job; the Studio schema untouched; cross-site requests refused; sample mode sending nothing.
- **Full unit suite:** 677/677 OK.
- **Browser suite `discover`, 9 checks:**
  - navigation, labelling and attribution, with nothing sent on open;
  - the owner defaults;
  - YouTube fields and missing metadata on the cards;
  - pagination and the cache;
  - watchlist notes and status, and the Use in Clipr rights step leading to the local form with no project created;
  - presets and channels; the empty state;
  - the Settings panel with no key shown, budget save and the confirmed connection test;
  - axe WCAG A and AA, which found and fixed one defect: the thumbnail link's name now includes its visible duration.
- **Full browser regression:** 203/203 checks in 15 suites; sandbox provider usage none, 0 YouTube seconds.
- **Visual check:** headed Chrome on the dev Studio (http://127.0.0.1:3020), light and dark, with 0 console errors and 0 failed requests. Screenshots are in `storage/validation/sprint32/visual/` (outside Git).

## Known limitations and open decisions

- **Live use (DSC-008):** one live check done (see Follow-up). Regular live use, and rolling `main` out to the live Studio, wait for DSC-010.
- **IDs beyond 30 days (DSC-009):** resolved conservatively (deleted with the item after 30 days); see Follow-up.
- **Own terms and privacy policy:** minimal pages added with local acceptance; see Follow-up.
- **Official branding (DSC-007):** the official logo is now used; see Follow-up.
- **Unverified API details:**
  - The errors reference documents `quotaExceeded` (403) and `authError` (401), and both are handled. The "API key not valid" response (400) is handled from the known response shape.
  - The `videoDuration` bucket boundaries (4 and 20 minutes) were not confirmed, so the exact range is always applied to the returned details, and a bucket is requested only when the whole range sits inside one.
- **Hard-coded lists:** categories and regions are built-in short lists. Assignable categories vary by region; `videoCategories.list` (1 unit) could replace the list later.
- **Quota counting:** a request that fails on the network is still counted against the local budget (conservative).
- **No ranking (DSC-006, deferred):** no ranking beyond YouTube's own ordering until a compliant and empirically validated method exists. Local editorial analysis stays separate from API metadata.
- **No YouTube reference on projects:** a project created through "Use in Clipr" does not record the YouTube URL as its reference.

## Rollback

Discover adds tables only to its own `discover.sqlite3`, and the Studio database is unchanged. Rolling back to `3e543f7` or `v0.1.0-mvp` ignores that file. Deleting it removes every Discover record, including the watchlist, channels, presets, quota counts and cache.

## Follow-up (December 11, owner-approved): live check, branding, terms, retention and compliance review

### First live check (DSC-008)

**Approved scope:** one connection test, and one search page with one batched video-details request.

**What ran:**
- Done through the dev API (8020), with the key loaded from `.env`. Requests were sent with `curl`; nothing was clicked in the interface.
- The dev API was returned to sample mode immediately afterwards.
- There was no retry and no second page.
- The terms acceptance step did not exist yet at the time of this check; it was added afterwards.

**Search parameters:** "Malayalam lifestyle vlog"; region IN; relevance language ml; last 30 days; 5–60 min; Creative Commons; order viewCount; maxResults 50.

| Measure | Result |
|---|---|
| Connection test | OK (`i18nLanguages.list` answered with 83 languages) |
| Returned by YouTube on the page | **4** (maxResults was 50; YouTube's `totalResults` estimate said 798; no next page) |
| Remaining after local filters | **2**. The other 2 were 1:13 and 2:27 long, correctly hidden by the 5–60 min range |
| Relevance to Malayalam lifestyle content | Of the 2 kept, **1** is clearly a Malayalam lifestyle (travel) vlog. The other is a 45-minute Tamil-language chat video tagged #malayalam. Of the 4 returned, 3 are Malayalam family or lifestyle vlogs by title, and 2 of those 3 are shorts |
| Licence metadata | All 4 `creativeCommon`; the filter worked |
| Language metadata | Inconsistent. Declared audio: Tamil, none, none, Malayalam. Default language: Swahili (sic), Malayalam, English, Malayalam. **Not usable as evidence of spoken language**, as expected |
| Publication dates | All within the last 30 days (28 Nov to 8 Dec) |
| Sort order | Views in descending order |
| Missing statistics | None in this sample: all 4 had views, likes and comments |
| Thumbnails | All 5 sizes returned; the medium image rendered in the watchlist (headed Chrome) |
| Watchlist | Saving, a note and "Already reviewed" worked with real data, with no API request (details reused from the local cache) |
| Duplicate detection | A temporary dev-copy project given a returned video ID was matched in the watchlist; the project was then deleted |
| Quota (local count) | **1 `search.list` call and 2 units** (1 connection test plus 1 `videos.list`), as documented. Not yet cross-checked against the Google Cloud console |
| Key exposure | The key is not in the evidence files, the dev API or web logs, or `discover.sqlite3` (checked by comparison, never printed) |

**Problems found:**
- **Few results:** this filter combination returns very few videos. Creative Commons together with the last 30 days narrows hard, and `relevanceLanguage` ranks results rather than filtering them.
- **Unreliable metadata:** declared language metadata is unreliable.
- **Hashtag-heavy titles:** some results are tagged with unrelated hashtags.
- **Thumbnail overlay, fixed:** the interface drew the duration over the thumbnail, so the duration was moved below it.
- **Misleading sample label, fixed:** in sample mode the banner said all data was sample data, although saved items held real data. It now says so accurately.
- **Key file permissions:** `.env` permissions are now `-rw-r--r--`; the release backup check had recorded 600. The owner may want to run `chmod 600 .env`.

Evidence is in `storage/validation/sprint32/live/` (outside Git) and must be deleted by 2027-01-10 (DSC-011). Video titles and IDs are deliberately not written into Git.

### Branding (DSC-007)

The official "Developed with YouTube" PNGs (sentence case) were downloaded from developers.google.com (owner-approved) into `apps/web/public/branding/` and are used unaltered:
- The dark logo is shown on the light theme and the white logo on the dark theme.
- It sits in the Discover header next to the API results and links to youtube.com.
- It is smaller than the page heading.
- Its margins were trimmed visually by CSS; the file itself is not changed. (Changed in the maintenance pass below: the margins are now kept as clear space.)

The minimum size on the YouTube brand site was not checked.

### Terms and privacy (III.A)

- **Pages:**
  - `/terms` states that by using Clipr users agree to be bound by the YouTube Terms of Service.
  - `/privacy` covers what is sent to Google, what is stored locally and for how long, how to delete it, and the Google Privacy Policy link.
  - Both are linked from every Studio page (sidebar) and from Settings.
- **Acceptance:** Discover shows an acceptance step first. The version and time of acceptance are recorded in `discover.sqlite3`, and every YouTube request is refused (403) until the current version is accepted.
- **Delete all Discover data:** added in Settings.
- **No personal-use exemption is assumed.** These pages are minimal and have not been reviewed by a lawyer.

### Retention of IDs (DSC-009)

**Finding:** the policies define API Data as "data, content … and information provided to API Clients" and Non-Authorized Data as data "accessible by an API Client without User Credentials". **No text read names video or channel IDs** or allows keeping them beyond 30 days (III.E.4.d).

**Conservative behaviour, now implemented:**
- A saved video or channel not refreshed for 30 days is **deleted entirely, ID included**, and so is a saved video that YouTube no longer returns.
- Cached answers last 6 h or 24 h.
- Presets never store a channel ID.
- The owner's notes are moved to a separate "Kept notes" list with no ID or YouTube data, and stay until the owner deletes them.

**Unresolved:**
- whether IDs alone may be kept longer;
- whether the owner's free-text notes count as owner data even when they describe a video (treated as owner data);
- whether a private single-user tool needs more than the minimal terms and privacy pages.

### Discover and the YouTube downloader in one application (DSC-010)

**Finding: separating the modules in the code is probably not enough.** Owner decision needed.

**Why:**
- The policies bind the "API Client", defined as "a website or software application … that accesses or uses the YouTube API Services". Once Discover holds a key, the API Client is Clipr as a whole, not only the Discover screen.
- III.E.1: an API client must not "encourage, enable, or require others to … download … YouTube audiovisual content without YouTube's prior written approval". A rights holder's permission is not YouTube's approval.
- III.I.14: an API client must not "use any technology other than YouTube API Services to access or retrieve API Data, including to access any portion of any YouTube audiovisual content".
- Clipr already retrieves YouTube media and metadata with yt-dlp:
  - the URL download;
  - `/api/youtube/metadata`;
  - the UIX-042 language lookup.
- Separately from the API policies, the YouTube Terms of Service already restrict downloading to what is "expressly authorized by the Service" or done "with prior written permission from YouTube and, if applicable, the respective rights holders", and restrict automated access. That applies to the existing downloader whether or not Discover exists.

**Options:**
- **A:** a Clipr build with Discover is local-file-only. YouTube URL download and the yt-dlp lookups are disabled whenever a YouTube API key is configured (a hard server-side guard).
- **B:** keep the downloader and do not enable Discover.
- **C:** ask YouTube for written approval.
- **D:** a separate discovery application with its own API project, with no handoff, kept fully apart from the downloading app. Whether that suffices is itself uncertain.

**Interim:**
- Discover stays out of the live Studio.
- `main` should not be rolled out to live until this is decided. The v0.1.1 candidate `3e543f7` has no Discover code.
- Nothing was changed in the downloader.

This is an engineering reading of the policy text, not legal advice.


## Maintenance (December 11, after owner acceptance of Sprint 32 and the live test report)

The owner accepted the implementation and the live test report. Discover stays disabled for live use until DSC-010 is resolved, and the code is kept. This pass made **no live API requests**, made no Gemini requests and added no dependency. The live Studio (`dc15cbc`) was not touched, and the v0.1.1 candidate stays `3e543f7`, which has no Discover code.

### Credentials

- `.env` was restored to mode 600 (`-rw-------`). It is ignored by Git, has never been tracked, and is absent from history.
- Neither key value appears in:
  - tracked files or Git history;
  - the dev, validation, studio or regression storage files;
  - Discover's database;
  - logs.

  The values were searched for without printing them.
- The backup copy `config/.env` is also mode 600.

### Live requests switched off (DSC-010 interim)

- A new switch, `CLIPR_DISCOVER_LIVE`, is off unless set to `1`.
- While it is off, every live call is refused with 403 before anything is sent, even when `CLIPR_YOUTUBE_API_KEY` is in `.env`. This covers the connection test, search, refresh and channel lookup.
- Sample mode is unaffected.
- Discover and Settings say "Configured, live requests off" and name DSC-010. The search, refresh, channel and test buttons are disabled.
- Unit test: `test_live_requests_refused_without_the_live_switch` (status 403, message names DSC-010, key absent, no transport call).

### Branding size and spacing (DSC-007, DSC-013)

- **What the guidelines say.** YouTube's API Branding Guidelines say the logo "must meet the minimum size requirements provided on the YouTube brand site" (`https://www.youtube.com/yt/brand/using-logo.html`). They also say it must be:
  - unaltered, and resized only proportionally;
  - placed next to the API feature;
  - not the most prominent element;
  - linked to YouTube.
- **What could not be read.** Every brand-site address now redirects to the brand.youtube gallery, and no figure for minimum size or clear space could be read from it. So the exact minimum is **not verified** (DSC-013). The owner should open that page in a browser.
- **What changed.**
  - The negative margins that trimmed the file's transparent border were removed. That border (104 px on each side and about 94 px above and below, in the 700×250 file) is now kept as clear space.
  - The image is drawn 64 px tall, so the artwork itself is about 127×16 px, up from about 99×12 px.
  - It is still smaller than the page heading.
- The browser test checks that there is no margin, that the image is at least 60 px tall, and that the artwork is smaller than the heading.

### Presets: 365-day window, targeted keywords (DSC-004)

There are now 18 built-in presets, seeded by version: raising `PRESETS_VERSION` replaces the built-in rows once and leaves the owner's own presets alone. All have Creative Commons on and cover the last 365 days.

- **Malayalam** (language `ml`, region `IN`):
  - Malayalam daily vlogs (the default);
  - family vlogs;
  - day in my life;
  - Kerala travel vlogs;
  - cooking vlogs;
  - fitness;
  - gym vlogs;
  - vlogs searched in Malayalam script;
  - podcasts and interviews (10 to 120 minutes);
  - podcasts searched in Malayalam script (10 to 120 minutes).
- **English** (language `en`):
  - podcasts, full episodes (10 to 120 minutes);
  - interview podcasts (10 to 120 minutes);
  - day in my life;
  - travel vlogs;
  - fitness vlogs;
  - gym workout vlogs;
  - healthy lifestyle vlogs.

Vlogs keep the 5 to 60 minute range. **None of these keywords has been tried against the live API.** They are starting points to refine once live use is allowed. Each still costs one search call when used.

### Automatic expiry of live test evidence (DSC-011)

`studio/expiry.py` keeps a registry of the live-check evidence and deletes each item from 2027-01-09, a day before the 30-day deadline of 2027-01-10. The registry covers:
- `storage/validation/sprint32/live`;
- `storage/validation/sprint32/live-ui`;
- `live-ui.log`.

It also purges the dev copy's Discover store a day early. That store holds two saved videos and cache rows from the live check, last fetched on 2026-12-11.

Deletion is guarded:
- Only paths inside `storage/validation` are touched.
- Symbolic links, and paths that pass through one, are refused.
- `..` and absolute paths are refused.
- Every deletion is appended to `storage/validation/expiry-log.txt`.

**When it runs:**
- The Studio worker runs it once an hour, but only in a Studio built from `main` at or after this commit. The live v0.1.0 Studio does not have it.
- If no such Studio runs on or after January 9, the owner runs it by hand: `.venv/bin/python -m studio.expiry`. `--check` lists the entries without deleting anything.

Tests cover:
- keeping items until they are due, then deleting and logging them;
- the registry dates against the deadline;
- refusing paths outside `storage/validation`, links and escapes;
- the store purge, which keeps the owner's notes.

### Local-files-only configuration (DSC-012)

[LOCAL_FILES_ONLY.md](LOCAL_FILES_ONLY.md) documents the configuration and lists every non-API YouTube access in Clipr.

- **The switch.** `CLIPR_LOCAL_FILES_ONLY=1` is a new switch, off by default.
- **What it refuses (403).** It refuses YouTube-link projects, source downloads (yt-dlp), the oEmbed title lookup, the yt-dlp language lookup, native analysis from a YouTube URL, and retries of these. The worker refuses jobs queued earlier. It also keeps Discover live requests off.
- **What it does not cover.** Thumbnails and official embedded players for existing YouTube projects, the command-line tools, and the installed yt-dlp package are listed as not covered.
- **Interface.** It is unchanged; refusals appear as error messages.

### Written approval (DSC-014)

[YOUTUBE_API_APPROVAL.md](YOUTUBE_API_APPROVAL.md) records the official process: the YouTube API Services Audit and Quota Extension Form, per Developer Policies III.G.1. It lists what the form asks for and what Clipr lacks. Clipr is missing a public website and privacy policy URL, the Cloud project number, and an end-to-end screencast. **Nothing was submitted.**

### Verification

See [WORK_LOG.md](WORK_LOG.md) for the December 11 maintenance entry and its test counts.

## Sprint closed (December 11, owner decision)

The owner accepted the maintenance report and closed the sprint with these decisions:

- **DSC-010 decision:** live Discover activation is deferred.
  - The implementation stays in sample mode, and `CLIPR_DISCOVER_LIVE` stays off.
  - There will be no further Discover development for now.
  - The local-files-only configuration ([LOCAL_FILES_ONLY.md](LOCAL_FILES_ONLY.md)) stays available for a future compliant deployment.
- **Branding, as recorded by the owner** (not independently verified in this sprint):
  - Google's API branding guidelines suggest the standard YouTube logo is more appropriate for a feature inside an independently useful application such as Clipr. The current Discover header uses the "Developed with YouTube" badge, which is unchanged because there is no further Discover development.
  - Archived YouTube branding guidelines specify a 20 dp minimum digital height for the standard logo.
  - The current minimum could not be verified from the official brand site. DSC-013 stays open.
- **Evidence expiry:** the live API evidence still expires from 2027-01-09 (DSC-011). Use `studio/expiry.py`, or run `.venv/bin/python -m studio.expiry` by hand if no `main`-based worker is running.
- **Constraints:** no further live API requests, Gemini requests, dependencies, infrastructure changes or production restarts.
- **Release candidate:** the v0.1.1 candidate `3e543f7` is preserved and has no Discover code.
- **Roadmap status:** DSC-001 to DSC-005, DSC-007 to DSC-010, DSC-012 and DSC-014 are deferred. DSC-011 is in progress and DSC-013 is pending.
