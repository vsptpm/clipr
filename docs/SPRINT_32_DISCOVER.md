# Sprint 32: YouTube Discover module (DSC-001 to DSC-009)

December 11, 2026. Owner-requested. **Implemented, unit tested and verified in the sandbox and the isolated dev Studio with sample data only. Not live, and no request has been sent to YouTube.** The v0.1.1 release candidate stays `3e543f7`; Discover is built on top of it and is not part of it.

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

- **Live use needs the owner (DSC-008).** It needs a key in `.env` and approval for live requests. The estimated cost of a first live check:
  - 1 unit for the connection test;
  - then 1 search call plus 1 unit per search page;
  - 1 unit per 50 saved videos refreshed;
  - 1 unit per channel lookup.
- **IDs beyond 30 days (DSC-009):** the policy text read does not name IDs, so keeping a saved video's ID and the owner's note past 30 days is an interpretation. Owner decision needed.
- **Own terms and privacy policy (DSC-009):** III.A asks API clients to have users agree to a privacy policy and terms. Whether that applies to a private single-user tool is a question for the owner or counsel.
- **Official branding badge (DSC-007):** the "Developed with YouTube" logo file is not bundled, because downloading the asset needs approval. Text attribution is used instead.
- **Unverified API details:**
  - The error reason strings are handled from the known response shape, but the errors reference was not fetched.
  - The `videoDuration` bucket boundaries (4 and 20 minutes) were not confirmed, so the exact range is always applied to the returned details, and a bucket is requested only when the whole range sits inside one.
- **Hard-coded lists:** categories and regions are built-in short lists. Assignable categories vary by region; `videoCategories.list` (1 unit) could replace the list later.
- **Quota counting:** a request that fails on the network is still counted against the local budget (conservative).
- **No ranking (DSC-006, deferred):** no ranking beyond YouTube's own ordering until a compliant and empirically validated method exists. Local editorial analysis stays separate from API metadata.
- **No YouTube reference on projects:** a project created through "Use in Clipr" does not record the YouTube URL as its reference.

## Rollback

Discover adds tables only to its own `discover.sqlite3`, and the Studio database is unchanged. Rolling back to `3e543f7` or `v0.1.0-mvp` ignores that file. Deleting it removes every Discover record, including the watchlist, channels, presets, quota counts and cache.
