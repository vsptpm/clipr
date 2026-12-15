"use client";

// YouTube Discover (DSC-003 to DSC-005): search, filters, presets, watchlist and saved channels. Search and metadata
// only. Nothing here downloads a video, creates a YouTube project or starts analysis; "Use in Clipr" opens the
// local-file form after the owner confirms reuse rights and permission to hold the media.
import { useCallback, useEffect, useId, useRef, useState } from "react";
import { Bookmark, BookmarkCheck, ExternalLink, Film, Search, Trash2, X } from "lucide-react";
import { ConfirmDialog, EmptyState, LoadingState, type Confirmation } from "./studio-ui";

type Quota = {day: string; resetsAt: string; search: {used: number; budget: number; limit: number};
  units: {used: number; budget: number; limit: number}};
export type DiscoverStatus = {configured: boolean; sample: boolean; keyVariable: string; quota: Quota; retentionDays: number;
  cacheEntries: number; categories: Record<string, string>; languages: Record<string, string>; terms: string; privacy: string;
  accepted: {version: string; at: string} | null; termsVersion: string; live: boolean; liveVariable: string};
type Note = {id: string; text: string; written: number; archived: number; reason: string};
type Video = {id: string; url: string; title: string | null; channelId: string | null; channelTitle: string | null;
  channelUrl: string | null; thumbnail: {url: string; width?: number; height?: number} | null; publishedAt: string | null;
  durationSeconds: number | null; views: number | null; likes: number | null; comments: number | null;
  declaredAudioLanguage: string | null; declaredLanguage: string | null; license: "youtube" | "creativeCommon" | null;
  live: boolean; available: boolean; missing: string[]; project?: {id: string; title: string} | null; saved?: boolean};
type Page = {items: Video[]; nextPageToken: string | null; prevPageToken: string | null; totalResults: number | null;
  hiddenByDuration: number; cached: boolean; sample: boolean; source: string; quota: Quota};
type Watched = {id: string; url: string; saved: number; note: string; reviewed: boolean; details: Video | null;
  fetchedDaysAgo: number | null; expired: boolean; project: {id: string; title: string} | null};
type Channel = {id: string; url: string; note: string; details: {title: string | null; customUrl?: string | null;
  subscribers: number | null; videos: number | null} | null; fetchedDaysAgo: number | null; expired: boolean};
type Preset = {id: string; name: string; params: Partial<Filters>; builtin: boolean};
type Filters = {q: string; channelId: string; language: string; region: string; category: string; creativeCommons: boolean;
  recentDays: number | ""; publishedAfter: string; publishedBefore: string; minMinutes: number | ""; maxMinutes: number | "";
  order: "relevance" | "date" | "viewCount"};

const DEFAULTS: Filters = {q: "", channelId: "", language: "ml", region: "", category: "", creativeCommons: true,
  recentDays: 365, publishedAfter: "", publishedBefore: "", minMinutes: 5, maxMinutes: 60, order: "relevance"};
const REGIONS: [string, string][] = [["", "Any region"], ["IN", "India"], ["AE", "United Arab Emirates"], ["US", "United States"],
  ["GB", "United Kingdom"], ["CA", "Canada"], ["AU", "Australia"]];

async function call<T>(path: string, method = "GET", body?: object): Promise<T> {
  const response = await fetch("/api/discover/" + path, {method, cache: "no-store",
    headers: body ? {"Content-Type": "application/json"} : undefined, body: body ? JSON.stringify(body) : undefined});
  if (!response.ok) {
    const result = await response.json().catch(() => ({}));
    throw new Error(typeof result.detail === "string" ? result.detail : `Discover could not finish the request (error ${response.status}).`);
  }
  return response.json() as Promise<T>;
}

const count = (value: number | null) => value==null ? "Not available" : value.toLocaleString("en-IN");
const date = (value: string | null) => value ? new Date(value).toLocaleDateString(undefined, {day: "numeric", month: "short", year: "numeric"}) : "Date not available";
function length(seconds: number | null, live: boolean) {
  if (seconds==null) return live ? "Live or upcoming" : "Duration not available";
  const h = Math.floor(seconds/3600), m = Math.floor(seconds%3600/60), s = seconds%60;
  return h ? `${h}:${String(m).padStart(2,"0")}:${String(s).padStart(2,"0")}` : `${m}:${String(s).padStart(2,"0")}`;
}

/** YouTube is named as the source wherever results appear (YouTube API Services Developer Policies III.F.2.a). */
export function YouTubeAttribution({status}: {status: DiscoverStatus | null}) {
  return <p className="discoverAttribution">
    {status?.sample ? <><strong>Search results here are sample data for development, not from YouTube.</strong> Saved items may hold
      information from <a href="https://www.youtube.com" target="_blank" rel="noreferrer">YouTube</a> fetched earlier.</> :
      <>Video information from <a href="https://www.youtube.com" target="_blank" rel="noreferrer">YouTube</a>.</>}
    {" "}Search uses the YouTube Data API. <a href={status?.terms ?? "https://www.youtube.com/t/terms"} target="_blank" rel="noreferrer">YouTube Terms of Service</a>
    {" · "}<a href={status?.privacy ?? "https://policies.google.com/privacy"} target="_blank" rel="noreferrer">Google Privacy Policy</a>.
    {" "}YouTube details are kept on this computer for at most {status?.retentionDays ?? 30} days.
  </p>;
}

/** The official "Developed with YouTube" logo, unaltered, linking to YouTube; the dark logo on light pages and the white
 *  logo on dark pages, smaller than the page heading (YouTube Branding Guidelines). */
export function DevelopedWithYouTube() {
  return <a className="ytBrand" href="https://www.youtube.com" target="_blank" rel="noreferrer" aria-label="Developed with YouTube (opens YouTube)">
    <img className="ytBrandLight" src="/branding/developed-with-youtube-sentence-case-dark.png" alt="" width={179} height={64}/>
    <img className="ytBrandDark" src="/branding/developed-with-youtube-sentence-case-light.png" alt="" width={179} height={64}/>
  </a>;
}

function Thumb({video}: {video: Video}) {
  // Nothing is drawn over the thumbnail: YouTube's guide says it "must not be altered". The duration is listed below.
  return <a className="discoverThumb" href={video.url} target="_blank" rel="noreferrer" aria-label={`Open ${video.title ?? video.id} on YouTube`}>
    {video.thumbnail?.url ? <img src={video.thumbnail.url} alt="" loading="lazy" width={320} height={180}/> : <span><Film size={22}/></span>}
  </a>;
}

function Facts({video, languages}: {video: Video; languages: Record<string, string>}) {
  const declared = video.declaredAudioLanguage ?? video.declaredLanguage;
  return <dl className="discoverFacts">
    <div><dt>Duration</dt><dd>{length(video.durationSeconds, video.live)}</dd></div>
    <div><dt>Published</dt><dd>{date(video.publishedAt)}</dd></div>
    <div><dt>Views</dt><dd>{count(video.views)}</dd></div>
    <div><dt>Likes</dt><dd>{count(video.likes)}</dd></div>
    <div><dt>Comments</dt><dd>{count(video.comments)}</dd></div>
    <div title="Declared by the uploader. It is not proof of the spoken language."><dt>Declared language</dt>
      <dd>{declared ? languages[declared.split("-")[0]] ?? declared : "Not declared"}</dd></div>
    <div><dt>Licence</dt><dd>{video.license==="creativeCommon" ? "Creative Commons (CC BY)" : video.license==="youtube" ? "Standard YouTube licence" : "Not available"}</dd></div>
  </dl>;
}

function UseInClipr({video, onUse, dismiss}: {video: {id: string; title: string | null; url: string}; onUse: (title: string) => void; dismiss: () => void}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const id = useId();
  const [reuse, setReuse] = useState(false);
  const [media, setMedia] = useState(false);
  useEffect(() => { dialog.current?.showModal(); }, []);
  return <dialog ref={dialog} className="dialog" aria-labelledby={id} onClose={dismiss}>
    <div className="dialogBody">
      <header className="sectionHead"><h2 id={id}>Use in Clipr</h2>
        <button className="iconButton" aria-label="Close" onClick={() => dialog.current?.close()}><X size={18}/></button></header>
      <p>Discover does not download YouTube videos. To edit this video, create a project from a copy of the file you already hold, such as one the creator gave you.</p>
      <p className="hint">A Creative Commons licence, popularity or the title does not by itself establish either permission.</p>
      <label className="check"><input type="checkbox" checked={reuse} onChange={event => setReuse(event.target.checked)}/>
        I have permission to reuse this video in my edits.</label>
      <label className="check"><input type="checkbox" checked={media} onChange={event => setMedia(event.target.checked)}/>
        I have the video file and permission to hold and process it on this computer.</label>
      <div className="actions">
        <button className="button" onClick={() => dialog.current?.close()}>Cancel</button>
        <button className="primary" disabled={!reuse || !media} onClick={() => { dialog.current?.close(); onUse(video.title ?? ""); }}>
          Choose the local file</button>
      </div>
    </div>
  </dialog>;
}

export function Discover({onUseLocal, onOpenProject}: {onUseLocal: (title: string) => void; onOpenProject: (id: string) => void}) {
  const [status, setStatus] = useState<DiscoverStatus | null>(null);
  const [tab, setTab] = useState<"search" | "watchlist" | "channels">("search");
  const [filters, setFilters] = useState<Filters>(DEFAULTS);
  const [presets, setPresets] = useState<Preset[]>([]);
  const [activePreset, setActivePreset] = useState("");
  const [page, setPage] = useState<Page | null>(null);
  const [pageNumber, setPageNumber] = useState(1);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [watch, setWatch] = useState<Watched[] | null>(null);
  const [channels, setChannels] = useState<Channel[] | null>(null);
  const [channelInput, setChannelInput] = useState("");
  const [confirmation, setConfirmation] = useState<Confirmation | null>(null);
  const [using, setUsing] = useState<{id: string; title: string | null; url: string} | null>(null);
  const [archived, setArchived] = useState<Note[]>([]);
  const [agree, setAgree] = useState(false);
  const languages = status?.languages ?? {ml: "Malayalam", en: "English"};
  const inflight = useRef("");

  const refresh = useCallback(async () => {
    try {
      const [s, p, w, c, n] = await Promise.all([call<DiscoverStatus>("status"), call<Preset[]>("presets"),
        call<Watched[]>("watchlist"), call<Channel[]>("channels"), call<Note[]>("notes")]);
      setStatus(s); setPresets(p); setWatch(w); setChannels(c); setArchived(n);
    } catch (problem) { setError(problem instanceof Error ? problem.message : String(problem)); }
  }, []);
  useEffect(() => { void refresh(); }, [refresh]);
  useEffect(() => { // start from the first preset (the owner's default: Malayalam daily vlogs); never search automatically
    if (presets.length && !activePreset && !filters.q) applyPreset(presets[0]);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [presets]);

  function applyPreset(preset: Preset) {
    setActivePreset(preset.id);
    setFilters({...DEFAULTS, ...preset.params} as Filters);
  }

  async function run(token = "", number = 1) {
    const body = {...filters, recentDays: filters.recentDays || null, minMinutes: filters.minMinutes==="" ? null : filters.minMinutes,
      maxMinutes: filters.maxMinutes==="" ? null : filters.maxMinutes, pageToken: token};
    const signature = JSON.stringify(body);
    if (inflight.current===signature) return;          // a second click while the same search runs sends nothing
    inflight.current = signature;
    setLoading(true); setError("");
    try {
      const result = await call<Page>("search", "POST", body);
      setPage(result); setPageNumber(number);
      setStatus(current => current ? {...current, quota: result.quota} : current);
    } catch (problem) { setError(problem instanceof Error ? problem.message : String(problem)); }
    finally { setLoading(false); inflight.current = ""; }
  }

  async function act(work: () => Promise<unknown>) {
    setError("");
    try { await work(); await refresh(); } catch (problem) { setError(problem instanceof Error ? problem.message : String(problem)); }
  }

  const set = <K extends keyof Filters>(key: K, value: Filters[K]) => { setActivePreset(""); setFilters(current => ({...current, [key]: value})); };
  const number = (text: string): number | "" => text==="" ? "" : Number(text);
  const savedIds = new Set((watch ?? []).map(item => item.id));
  const liveOff = !!status && status.configured && !status.sample && !status.live;
  const unconfigured = (status && !status.configured && !status.sample) || liveOff;

  return <section className="discover" data-discover>
    <div className="sectionHead"><div><h1>Discover</h1>
      <p className="hint">Find promising source videos before processing them. Results show YouTube&apos;s own information; Clipr adds no score or prediction.</p></div>
      <div className="discoverHeadSide">{status ? <p className="hint discoverQuota" data-discover-quota>Today: {status.quota.search.used} of {status.quota.search.budget} searches
        · {status.quota.units.used} of {status.quota.units.budget} units</p> : null}<DevelopedWithYouTube/></div>
    </div>
    {status && !status.accepted ? <div className="panel discoverAccept" data-discover-accept>
      <h2>Before you use Discover</h2>
      <p>Discover searches YouTube with the YouTube API Services. Read Clipr&apos;s <a href="/terms" target="_blank">terms of use</a> and{" "}
        <a href="/privacy" target="_blank">privacy policy</a>. By using Clipr you agree to be bound by the{" "}
        <a href="https://www.youtube.com/t/terms" target="_blank" rel="noreferrer">YouTube Terms of Service</a>; Google handles requests under the{" "}
        <a href="https://policies.google.com/privacy" target="_blank" rel="noreferrer">Google Privacy Policy</a>.</p>
      <label className="check"><input type="checkbox" checked={agree} onChange={event => setAgree(event.target.checked)}/>
        I have read and accept Clipr&apos;s terms of use and privacy policy, including the YouTube Terms of Service.</label>
      <div className="actions"><button className="primary" disabled={!agree} onClick={() => void act(() => call("accept", "POST", {version: status.termsVersion}))}>Accept and continue</button></div>
    </div> : null}
    {status?.sample ? <p className="notice" data-discover-sample>Sample mode: results are made-up examples for development. No request is sent to YouTube.</p> : null}
    {liveOff ? <p className="notice" data-discover-live-off>Live YouTube requests are turned off until the download policy question (DSC-010) is resolved. Saved videos, channels and presets still work.</p> : null}
    {unconfigured && !liveOff ? <p className="notice" data-discover-unconfigured>YouTube search is not set up. Add <code>{status.keyVariable}</code> to <code>.env</code> and restart Studio. Saved videos, channels and presets still work.</p> : null}
    {error ? <div role="alert" className="error"><span>{error}</span><button className="iconButton" aria-label="Dismiss error" onClick={() => setError("")}><X size={16}/></button></div> : null}
    {status?.accepted ? <>
    <div className="projectTabs" role="group" aria-label="Discover views">
      <button aria-pressed={tab==="search"} onClick={() => setTab("search")}>Search</button>
      <button aria-pressed={tab==="watchlist"} onClick={() => setTab("watchlist")}>Watchlist <span>{watch?.length ?? 0}</span></button>
      <button aria-pressed={tab==="channels"} onClick={() => setTab("channels")}>Channels <span>{channels?.length ?? 0}</span></button>
    </div>

    {tab==="search" ? <>
      <div className="discoverPresets" role="group" aria-label="Search presets">
        {presets.map(preset => <span key={preset.id} className="presetChip">
          <button type="button" className="filterChip" aria-pressed={activePreset===preset.id} onClick={() => applyPreset(preset)}>{preset.name}</button>
          {!preset.builtin ? <button type="button" className="iconButton" aria-label={`Delete preset ${preset.name}`}
            onClick={() => void act(() => call(`presets/${preset.id}`, "DELETE"))}><X size={13}/></button> : null}
        </span>)}
      </div>
      <form className="discoverSearch" onSubmit={event => { event.preventDefault(); void run(); }}>
        <label className="discoverQuery"><span>Search YouTube</span>
          <input value={filters.q} maxLength={200} placeholder="Words to search for" onChange={event => set("q", event.target.value)}/></label>
        <button className="primary" disabled={loading || !!unconfigured || (!filters.q.trim() && !filters.channelId)}><Search size={16}/> Search</button>
        <button type="button" className="button" disabled={!filters.q.trim() && !filters.channelId} onClick={() => {
          const name = window.prompt("Name this search preset");
          if (name) void act(async () => { const made = await call<Preset>("presets", "POST", {name, params: filters}); setActivePreset(made.id); });
        }}>Save as preset</button>
      </form>
      <fieldset className="discoverFilters">
        <legend>Filters</legend>
        <label>Language relevance<select value={filters.language} onChange={event => set("language", event.target.value)}>
          <option value="">Any language</option>{Object.entries(languages).map(([code, name]) => <option key={code} value={code}>{name}</option>)}</select></label>
        <label>Region<select value={filters.region} onChange={event => set("region", event.target.value)}>
          {REGIONS.map(([code, name]) => <option key={code} value={code}>{name}</option>)}</select></label>
        <label>YouTube category<select value={filters.category} onChange={event => set("category", event.target.value)}>
          <option value="">Any category</option>{Object.entries(status?.categories ?? {}).map(([id, name]) => <option key={id} value={id}>{name}</option>)}</select></label>
        <label>Channel<select value={filters.channelId} onChange={event => set("channelId", event.target.value)}>
          <option value="">Any channel</option>{(channels ?? []).map(channel => <option key={channel.id} value={channel.id}>{channel.details?.title ?? channel.id}</option>)}</select></label>
        <label>Uploaded<select value={filters.publishedAfter || filters.publishedBefore ? "custom" : String(filters.recentDays)} onChange={event => {
          const value = event.target.value;
          setActivePreset("");
          setFilters(current => value==="custom" ? {...current, recentDays: ""} : {...current, recentDays: value ? Number(value) : "", publishedAfter: "", publishedBefore: ""});
        }}><option value="">Any time</option><option value="7">Last 7 days</option><option value="30">Last 30 days</option>
          <option value="90">Last 3 months</option><option value="365">Last year</option><option value="custom">Between dates</option></select></label>
        {filters.recentDays==="" ? <><label>From<input type="date" value={filters.publishedAfter} onChange={event => set("publishedAfter", event.target.value)}/></label>
          <label>To<input type="date" value={filters.publishedBefore} onChange={event => set("publishedBefore", event.target.value)}/></label></> : null}
        <label>Shortest (min)<input type="number" min={0} max={1440} value={filters.minMinutes} onChange={event => set("minMinutes", number(event.target.value))}/></label>
        <label>Longest (min)<input type="number" min={0} max={1440} value={filters.maxMinutes} onChange={event => set("maxMinutes", number(event.target.value))}/></label>
        <label>Sort by<select value={filters.order} onChange={event => set("order", event.target.value as Filters["order"])}>
          <option value="relevance">Relevance</option><option value="date">Upload date</option><option value="viewCount">View count</option></select></label>
        <label className="check"><input type="checkbox" checked={filters.creativeCommons} onChange={event => set("creativeCommons", event.target.checked)}/>
          Creative Commons only</label>
        <p className="hint">Language relevance ranks results for a language; it does not prove the spoken language. A licence filter is a starting point, not permission.</p>
      </fieldset>

      {loading ? <LoadingState label="Searching"/> : page ? page.items.length ? <>
        <p className="hint" data-discover-summary>Page {pageNumber}{page.totalResults!=null ? ` · about ${page.totalResults.toLocaleString("en-IN")} results` : ""}
          {page.hiddenByDuration ? ` · ${page.hiddenByDuration} on this page outside ${filters.minMinutes || 0}–${filters.maxMinutes || "any"} min hidden` : ""}
          {page.cached ? " · from the local cache, no request sent" : ""}</p>
        <div className="discoverGrid">{page.items.map(video => <article key={video.id} className="discoverCard" data-discover-video={video.id}>
          <Thumb video={video}/>
          <div className="discoverBody">
            <h3><a href={video.url} target="_blank" rel="noreferrer">{video.title ?? "Title not available"}</a></h3>
            <p className="hint">{video.channelUrl ? <a href={video.channelUrl} target="_blank" rel="noreferrer">{video.channelTitle ?? "Channel"}</a> : video.channelTitle ?? "Channel not available"}</p>
            {!video.available ? <p className="tag review">Details unavailable on YouTube</p> : null}
            {video.project ? <button className="tag done" onClick={() => onOpenProject(video.project!.id)}>Already a project: {video.project.title}</button> : null}
            <Facts video={video} languages={languages}/>
            <div className="actions">
              <a className="button" href={video.url} target="_blank" rel="noreferrer"><ExternalLink size={14}/> Open on YouTube</a>
              {savedIds.has(video.id) ? <span className="tag done"><BookmarkCheck size={13}/> In watchlist</span> :
                <button className="button" onClick={() => void act(() => call(`watchlist/${video.id}`, "POST"))}><Bookmark size={14}/> Save to watchlist</button>}
            </div>
          </div>
        </article>)}</div>
        <nav className="actions discoverPager" aria-label="Result pages">
          <button className="button" disabled={!page.prevPageToken || loading} onClick={() => void run(page.prevPageToken ?? "", pageNumber-1)}>Previous</button>
          <span className="hint">Page {pageNumber}</span>
          <button className="button" disabled={!page.nextPageToken || loading} onClick={() => void run(page.nextPageToken ?? "", pageNumber+1)}>Next</button>
        </nav>
      </> : <EmptyState title="No videos match these filters">Try fewer filters, a wider duration or a longer upload period.
        {page.hiddenByDuration ? ` ${page.hiddenByDuration} results on this page were outside the duration range.` : ""}</EmptyState>
        : <EmptyState title="Choose a preset or type a search">Nothing is sent to YouTube until you press Search. Each search uses 1 of today&apos;s searches.</EmptyState>}
    </> : null}

    {tab==="watchlist" ? watch==null ? <LoadingState label="Loading watchlist"/> : watch.length ? <>
      <div className="actions"><button className="button" disabled={!!unconfigured} onClick={() => setConfirmation({
        title: "Refresh saved videos?", action: "Refresh",
        description: `Fetches current YouTube details for ${watch.length} saved video${watch.length===1 ? "" : "s"} (${Math.ceil(watch.length/50)} request${watch.length>50 ? "s" : ""}, 1 unit each). Videos no longer available lose their stored details.`,
        run: () => void act(() => call("watchlist/refresh", "POST", {confirm: true}))})}>Refresh details</button>
        <span className="hint">Saved videos not refreshed for {status?.retentionDays ?? 30} days are deleted, ID included; your notes are kept separately.</span></div>
      <div className="cardList">{watch.map(item => <article key={item.id} className="discoverCard watchCard" data-watch-video={item.id}>
        {item.details ? <Thumb video={item.details}/> : <a className="discoverThumb" href={item.url} target="_blank" rel="noreferrer" aria-label={`Open YouTube video ${item.id}`}><span><Film size={22}/></span></a>}
        <div className="discoverBody">
          <h3><a href={item.url} target="_blank" rel="noreferrer">{item.details?.title ?? `YouTube video ${item.id}`}</a></h3>
          {item.details ? <p className="hint">{item.details.channelTitle ?? "Channel not available"} · fetched {item.fetchedDaysAgo! < 1 ? "today" : `${Math.round(item.fetchedDaysAgo!)} days ago`}</p> :
            <p className="tag review">YouTube details expired or unavailable. Refresh to fetch them again.</p>}
          {item.project ? <button className="tag done" onClick={() => onOpenProject(item.project!.id)}>Already a project: {item.project.title}</button> : null}
          {item.details ? <Facts video={item.details} languages={languages}/> : null}
          <label>Notes<textarea defaultValue={item.note} maxLength={2000} rows={2} placeholder="Your notes (kept on this computer)"
            onBlur={event => { if (event.target.value!==item.note) void act(() => call(`watchlist/${item.id}`, "POST", {note: event.target.value})); }}/></label>
          <div className="actions">
            <label className="check"><input type="checkbox" checked={item.reviewed} onChange={event => void act(() => call(`watchlist/${item.id}`, "POST", {reviewed: event.target.checked}))}/> Already reviewed</label>
            <a className="button" href={item.url} target="_blank" rel="noreferrer"><ExternalLink size={14}/> Open on YouTube</a>
            <button className="button" onClick={() => setUsing({id: item.id, title: item.details?.title ?? null, url: item.url})}>Use in Clipr…</button>
            <button className="iconButton" aria-label="Remove from watchlist" onClick={() => void act(() => call(`watchlist/${item.id}`, "DELETE"))}><Trash2 size={15}/></button>
          </div>
        </div>
      </article>)}</div>
    </> : <EmptyState title="Your watchlist is empty">Save videos from search results to come back to them without searching again.</EmptyState> : null}

    {tab==="watchlist" && archived.length ? <section className="discoverNotes" data-archived-notes>
      <h2>Kept notes</h2>
      <p className="hint">Notes from saved items that were deleted after 30 days or are no longer on YouTube. They hold no YouTube information.</p>
      <div className="cardList">{archived.map(note => <div key={note.id} className="panel discoverChannel">
        <div><p>{note.text}</p><p className="hint">{note.reason} · {new Date(note.archived*1000).toLocaleDateString()}</p></div>
        <button className="iconButton" aria-label="Delete note" onClick={() => void act(() => call(`notes/${note.id}`, "DELETE"))}><Trash2 size={15}/></button>
      </div>)}</div>
    </section> : null}

    {tab==="channels" ? <>
      <form className="discoverSearch" onSubmit={event => { event.preventDefault(); const query = channelInput.trim(); if (!query) return;
        setConfirmation({title: "Look up this channel?", action: "Look up", description: "Sends one request to YouTube (1 quota unit) to find the channel and save it here.",
          run: () => void act(async () => { await call("channels", "POST", {query, confirm: true}); setChannelInput(""); })}); }}>
        <label className="discoverQuery"><span>Save a channel</span>
          <input value={channelInput} placeholder="@handle, channel link or channel ID" onChange={event => setChannelInput(event.target.value)}/></label>
        <button className="primary" disabled={!channelInput.trim() || !!unconfigured}>Save channel</button>
      </form>
      {channels==null ? <LoadingState label="Loading channels"/> : channels.length ? <div className="cardList">{channels.map(channel =>
        <article key={channel.id} className="panel discoverChannel" data-channel={channel.id}>
          <div><h3><a href={channel.url} target="_blank" rel="noreferrer">{channel.details?.title ?? `YouTube channel ${channel.id}`}</a></h3>
            <p className="hint">{channel.details ? `${count(channel.details.subscribers)} subscribers · ${count(channel.details.videos)} videos` : "Details unavailable. Save the channel again to refresh them."}</p>
            <label>Notes<textarea defaultValue={channel.note} maxLength={2000} rows={2} onBlur={event => {
              if (event.target.value!==channel.note) void act(() => call(`channels/${channel.id}`, "POST", {note: event.target.value})); }}/></label></div>
          <div className="actions">
            <button className="button" onClick={() => { setActivePreset(""); setFilters(current => ({...current, channelId: channel.id})); setTab("search"); }}>Search this channel</button>
            <button className="iconButton" aria-label="Remove channel" onClick={() => void act(() => call(`channels/${channel.id}`, "DELETE"))}><Trash2 size={15}/></button>
          </div>
        </article>)}</div> : <EmptyState title="No saved channels">Save creators you return to, then search within a channel.</EmptyState>}
    </> : null}

    </> : null}
    <YouTubeAttribution status={status}/>
    {confirmation ? <ConfirmDialog value={confirmation} dismiss={() => setConfirmation(null)}/> : null}
    {using ? <UseInClipr video={using} onUse={onUseLocal} dismiss={() => setUsing(null)}/> : null}
  </section>;
}

/** Settings › YouTube Data API: status, quota and budget, and an owner-approved connection test. Never shows the key. */
export function YouTubeSettings() {
  const [status, setStatus] = useState<DiscoverStatus | null>(null);
  const [budget, setBudget] = useState({search: "", units: ""});
  const [message, setMessage] = useState("");
  const [confirmation, setConfirmation] = useState<Confirmation | null>(null);
  const load = useCallback(async () => {
    try {
      const value = await call<DiscoverStatus>("status");
      setStatus(value); setBudget({search: String(value.quota.search.budget), units: String(value.quota.units.budget)});
    } catch (problem) { setMessage(problem instanceof Error ? problem.message : String(problem)); }
  }, []);
  useEffect(() => { void load(); }, [load]);
  const state = !status ? "" : status.sample ? "Sample mode" : !status.configured ? "Not configured"
    : status.live ? "Configured" : "Configured, live requests off";
  return <div className="panel" data-youtube-settings><h2>YouTube Data API</h2>
    {status ? <dl className="metrics">
      <div><dt>Discover search</dt><dd data-youtube-state={state}>{state}</dd></div>
      <div><dt>Searches today</dt><dd>{status.quota.search.used} / {status.quota.search.budget} <small>(YouTube allows {status.quota.search.limit})</small></dd></div>
      <div><dt>Other requests today</dt><dd>{status.quota.units.used} / {status.quota.units.budget} units <small>(of {status.quota.units.limit.toLocaleString("en-IN")})</small></dd></div>
      <div><dt>Terms accepted</dt><dd>{status.accepted ? new Date(status.accepted.at).toLocaleDateString() : "Not yet (accept in Discover)"}</dd></div>
      <div><dt>Resets</dt><dd>{new Date(status.quota.resetsAt).toLocaleString(undefined, {hour: "numeric", minute: "2-digit", day: "numeric", month: "short"})} (midnight Pacific)</dd></div>
    </dl> : <LoadingState label="Loading YouTube settings"/>}
    {status && status.configured && !status.sample && !status.live ? <p className="hint" data-youtube-live-off>Live requests stay off until DSC-010 is resolved; the owner turns them on with <code>{status.liveVariable}=1</code>.</p> : null}
    {status && !status.configured ? <p className="hint">Add <code>{status.keyVariable}</code> to <code>.env</code> and restart Studio. The key stays on this computer and is never shown here.</p> : null}
    {status ? <form className="budgetForm" onSubmit={event => { event.preventDefault(); void (async () => {
      try { await call("settings", "POST", {searchBudget: Number(budget.search), unitBudget: Number(budget.units)}); setMessage("Budget saved."); await load(); }
      catch (problem) { setMessage(problem instanceof Error ? problem.message : String(problem)); } })(); }}>
      <label>Daily search budget<input type="number" min={1} max={status.quota.search.limit} value={budget.search} onChange={event => setBudget({...budget, search: event.target.value})}/></label>
      <label>Daily unit budget<input type="number" min={1} max={status.quota.units.limit} value={budget.units} onChange={event => setBudget({...budget, units: event.target.value})}/></label>
      <div className="actions"><button className="button">Save budget</button>
        <button type="button" className="button" disabled={status.sample ? false : !status.configured || !status.live} onClick={() => setConfirmation({
          title: "Test the YouTube connection?", action: "Send test request",
          description: "Sends one request to YouTube (1 quota unit) to check that the API key works. No video data is fetched.",
          run: () => void (async () => {
            try { const result = await call<{ok: boolean; sample: boolean}>("test", "POST", {confirm: true});
              setMessage(result.sample ? "Sample mode: no request was sent." : "YouTube answered. The key works."); await load(); }
            catch (problem) { setMessage(problem instanceof Error ? problem.message : String(problem)); } })()})}>Test connection</button>
        <button type="button" className="button danger" onClick={() => setConfirmation({title: "Delete all Discover data?", action: "Delete", danger: true,
          description: "Removes saved videos, saved channels, your presets, kept notes and cached YouTube information from this computer. Today's quota count and the budget stay.",
          run: () => void (async () => { try { await call("delete-all", "POST", {confirm: true}); setMessage("Discover data deleted."); await load(); }
            catch (problem) { setMessage(problem instanceof Error ? problem.message : String(problem)); } })()})}>Delete all Discover data</button></div>
    </form> : null}
    <p className="hint"><a href="/terms" target="_blank">Clipr terms of use</a> · <a href="/privacy" target="_blank">Clipr privacy policy</a></p>
    {message ? <p className="hint" role="status">{message}</p> : null}
    {confirmation ? <ConfirmDialog value={confirmation} dismiss={() => setConfirmation(null)}/> : null}
  </div>;
}
