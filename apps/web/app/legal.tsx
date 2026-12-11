// Clipr terms of use and privacy policy (DSC-009, YouTube API Services Developer Policies III.A). Version 2026-12-11.
// Shown at /terms and /privacy, linked from every page, and accepted in Discover before any YouTube request.
import type { ReactNode } from "react";

export const LEGAL_VERSION = "2026-12-11";

function Page({title, children}: {title: string; children: ReactNode}) {
  return <main className="legalPage">
    <p><a href="/">← Back to Clipr Studio</a></p>
    <h1>{title}</h1>
    <p className="hint">Version {LEGAL_VERSION}. Clipr runs on this computer for its owner.</p>
    {children}
    <p className="hint"><a href="/terms">Terms of use</a> · <a href="/privacy">Privacy policy</a></p>
  </main>;
}

export function Terms() {
  return <Page title="Clipr terms of use">
    <h2>YouTube</h2>
    <p>Clipr&apos;s Discover feature uses the YouTube API Services. <strong>By using Clipr, you agree to be bound by the{" "}
      <a href="https://www.youtube.com/t/terms" target="_blank" rel="noreferrer">YouTube Terms of Service</a>.</strong></p>
    <p>Discover shows YouTube&apos;s own information about videos and channels and links to YouTube to watch them. It does not
      download, store or play YouTube videos, and it does not hand search results to any download feature.</p>
    <h2>Your responsibilities</h2>
    <ul>
      <li>Edit only footage you have the right to use. A Creative Commons licence, a video&apos;s popularity or its title does not by
        itself give permission to reuse it or to obtain a copy.</li>
      <li>Keep your YouTube Data API key private. It stays in the <code>.env</code> file on this computer.</li>
      <li>Stay within YouTube&apos;s quota. Clipr counts requests against a daily budget you set and stops before it is exceeded.</li>
    </ul>
    <h2>No warranty</h2>
    <p>Clipr is provided as is, without warranty. YouTube information can be incomplete or out of date; declared languages
      and licences are the uploader&apos;s statements.</p>
    <h2>Changes</h2>
    <p>If these terms change, Discover asks you to accept the new version before it sends another request to YouTube.</p>
  </Page>;
}

export function Privacy() {
  return <Page title="Clipr privacy policy">
    <h2>Summary</h2>
    <p>Clipr runs on this computer. It has no Clipr server, no account, no analytics, no advertising and no tracking cookies.</p>
    <h2>What Discover sends to Google</h2>
    <p>Discover uses the YouTube API Services. When you press Search, test the connection, refresh saved videos or look up a
      channel, this computer sends your search words and filters (or the video and channel IDs) and your API key to Google.
      Google also receives this computer&apos;s IP address, as with any internet request. Google handles that data under the{" "}
      <a href="https://policies.google.com/privacy" target="_blank" rel="noreferrer">Google Privacy Policy</a>. Discover never
      signs in to a Google account and never accesses your YouTube account data.</p>
    <p>Gemini features are separate: they send data to Google only after you confirm each request, as the Studio explains
      where they appear.</p>
    <h2>What is stored on this computer</h2>
    <ul>
      <li><strong>YouTube information</strong> (titles, channels, thumbnail links, dates, durations, counts, declared language,
        licence): cached for up to 24 hours. Saved videos and channels, including their IDs, are kept for at most 30 days
        unless you refresh them, then deleted.</li>
      <li><strong>Your own data:</strong> notes, the Already reviewed status, search presets, the daily budget and quota counts,
        and the date you accepted these terms. Notes on a saved item that is deleted are kept separately without any YouTube
        information until you remove them.</li>
      <li>Nothing is shared with anyone other than Google as described above.</li>
    </ul>
    <h2>Deleting your data</h2>
    <p>Remove single items in Discover, or use <strong>Delete all Discover data</strong> in Settings › YouTube Data API. Deleting
      the file <code>discover.sqlite3</code> in the Studio folder removes everything Discover stores.</p>
    <h2>Contact</h2>
    <p>Clipr is operated by its owner on this computer. Questions about Google&apos;s handling of data go to Google through the
      Google Privacy Policy.</p>
  </Page>;
}
