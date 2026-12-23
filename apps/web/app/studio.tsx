"use client";

import { useCallback, useEffect, useEffectEvent, useRef, useState, type FormEvent } from "react";
import { Activity, ArrowLeft, ArrowRight, Check, ChevronDown, ChevronRight, ChevronUp, CirclePlay, CloudUpload, Copy, Download, Ellipsis, ExternalLink, Film, FolderOpen,
  PanelsTopLeft, Pause, Pencil, Play, Compass, Link2, Plus, RefreshCw, RotateCcw, Scissors, Search, Settings, Sparkles, Trash2, TriangleAlert, Undo2, X } from "lucide-react";
import { StoryEditor, StoryPlayback, type StoryTimeline } from "./story-editor";
import { useSavedLayout, withPlan, type LayoutPlan, type SavedLayout } from "./editor-tools";
import { CaptionReviewNotice, type CaptionPlacement, type Cue, type CaptionReview } from "./caption-review";
import { AppearanceSwitcher, clock, ConfirmDialog, EmptyState, JobProgress, LoadingState, megabytes, parseTime, StatusPill, TimeInput,
  WhereBadge, type Confirmation, type Progress } from "./studio-ui";
import { SystemPanel } from "./system-panel";
import { Discover, YouTubeSettings } from "./discover";
import { DefaultLayoutSettings, ProjectLayoutBatch } from "./layout-batch";
import { BrandProfiles, ExportFilename, PublishingPackage } from "./publishing";
import { HighlightEditor, HighlightPlayback, styles, type Timeline } from "./highlight-editor";

type Clip = {
  id: string; candidate: Timeline & {
    editorialScore?: number; rationale?: string; selectionSource?: string;
    generationOrigin?: string; editorialStatus?: "recommended" | "review"; editorialConcerns?: string[];
    recordedAt?: string; engineRevision?: string | null;
    multimodalEvidence?: Partial<Record<"speech" | "visual" | "audioEvent", string>>;
  };
  timeline: Timeline | StoryTimeline; decision: string; revision: number; hasMedia: boolean; mediaVersion: string | null;
  generatedCaptions: Cue[]; generatedSegmentCaptions: Record<string,Cue[]>;
  captionFidelity?: CaptionReview | null;
  captionLayout?: { screens: number; overTwoLines: number; longestSeconds: number; edited: boolean };
  feedback?: { reasons: string[]; note: string } | null;
  editorialCompleteness?: { status: string; reason: string };
  editorialRefinement?: { strategy: string; timeline: Timeline | StoryTimeline } | null;
  descriptionGrounding?: { status: string; verified: boolean; label: string } | null;
  exportLanguageStale?: boolean;
  /** RFM-013: the linked export was made before a batch layout change. */ exportLayoutStale?: boolean;
};
type LanguageState = {
  choice: string; selected: string; applied: string; detected: string | null; status: string; evidenceStatus?: string;
  mixed: boolean; conflict?: boolean; legacy: boolean; reasons: string[]; names: Record<string,string>;
  recognition: { backend: string | null; experimental: boolean; available: boolean; reason: string };
  /** Which languages smart offline is offered for, from the API's own list (UIX-040), and why not when refused. */
  smartOffline?: { languages: string[]; offered: boolean; reason: string | null };
};
type Job = { id: string; kind: string; state: string; stage: string; detail: string; retryAt?: number; localOnly?: boolean;
  selector?: string | null; progress?: Progress;
  /** A source download's resolution ceiling, and whether it replaces an attached source (SRC-006, SRC-007). */
  height?: number | null; replaces?: number | boolean | null };
type Project = {
  id: string; title: string; video: string; duration: number; clipCount: number; created: number;
  hasSource: boolean; hasSubtitles: boolean; clips: Clip[]; jobs: Job[];
  hasTranscript?: boolean; externalAnalysisAllowed?: boolean;
  /** UIX-057: the original YouTube address. From the video ID for a YouTube project ("source"); added by the owner for a
   *  project made from a local file ("owner"); null when there is none. */
  originalUrl?: string | null; originalUrlFrom?: "source" | "owner" | null;
  captions?: { source: string; note: string; backend?: string; experimental?: boolean };
  language?: LanguageState;
  selectionSummary?: { requested: number; nominated: number; rejected: number; shown: number; shortfall: number; sentence: string } | null;
  status: { state: string; stage: string } | null;
  /** A failed optional Gemini run on a project that still has its clips. Not the project's status. */
  providerIssue?: { kind: string; message: string } | null;
  // UIX-053: a failed or cancelled export is reported apart; it never sets the project status.
  exportIssue?: { state: string; message: string } | null;
  config?: { language?: string; language_choice?: string; content_category?: string | null; output_mode?: string };
  clipCounts?: { review: number; approved: number; exported: number; undecided?: number; rejected?: number }; updated?: number; activeJob?: boolean;
  sourceFile?: { name: string; bytes: number } | null;
  /** SRC-006: bytes of a stopped download kept on disk, which Resume continues. */
  partialDownload?: { height: number; bytes: number; totalBytes?: number | null } | null;
  sourceMetadata?: { width?: number; height?: number; duration?: number } | null;
};
type Status = {
  gemini: { ready: boolean; transcriptReady?: boolean; detail: string; state?: string; retryAt?: number }; worker: { active: boolean };
  localSelector?: { configured: boolean; ready: boolean; model?: string; detail: string };
  faceDetector?: { ready: boolean; detail: string };
  storage: { path: string; usedBytes: number; freeBytes: number };
  limits: {nativeSeconds: number; englishSeconds: number; otherSeconds: number; mediaSeconds: number};
};
/** languageSuggestion comes from YouTube metadata already on this computer (UIX-038), never the title. */
type Metadata = { videoId: string; title: string; author: string;
  languageSuggestion?: { language: string; name: string; reasons: string[]; source: string } | null };

/** The creation form starts on the owner's last explicit choice (UIX-041); English on first use. */
const LANGUAGE_MEMORY = "clipr.spokenLanguage";
const FORM_LANGUAGES = ["en","ml","hi","mixed","auto"];
function rememberedLanguage() {
  try { const saved = window.localStorage.getItem(LANGUAGE_MEMORY); return saved && FORM_LANGUAGES.includes(saved) ? saved : null; }
  catch { return null; }
}
function rememberLanguage(choice: string) {
  try { if (FORM_LANGUAGES.includes(choice)) window.localStorage.setItem(LANGUAGE_MEMORY,choice); } catch { /* Storage unavailable. */ }
}

/** Opens Source assets and puts the keyboard on the language control (UIX-039). */
function focusLanguageControl() {
  setTimeout(() => {
    const control = document.querySelector<HTMLSelectElement>("[data-language-change]");
    control?.scrollIntoView({block:"center"});
    control?.focus();
  },60);
}

const categories = [
  "daily-vlog", "lifestyle", "travel", "education", "gaming", "beauty", "food", "tech",
  "product-review", "reaction", "comedy", "behind-the-scenes", "podcast", "interview", "mixed",
];

async function request<T>(path: string, method = "GET", body?: object, signal?: AbortSignal): Promise<T> {
  const isForm = body instanceof FormData;
  // Media uploads go straight to the local API. The Next.js proxy only forwards the first 10 MB of a request.
  const base = isForm ? `http://${window.location.hostname}:${process.env.NEXT_PUBLIC_CLIPR_API_PORT || "8010"}/api/` : "/api/";
  const response = await fetch(base + path, {
    method,
    signal,
    cache: "no-store",
    headers: body && !isForm ? { "Content-Type": "application/json" } : undefined,
    body: isForm ? body : body ? JSON.stringify(body) : undefined,
  });
  if (!response.ok) {
    const result = await response.json().catch(() => ({}));
    // A server or proxy failure has no field to check (TST-011: a reset connection surfaced as a field error).
    throw new Error(typeof result.detail === "string" ? result.detail : response.status >= 500
      ? `The local Studio could not finish the request (error ${response.status}). Try again.`
      : "Check the submitted fields and try again.");
  }
  return response.json() as Promise<T>;
}

function LanguagePanel({state,working,onChange}: {state: LanguageState; working: boolean; onChange: (choice: string) => void}) {
  const name = (tag: string | null) => tag ? state.names[tag] ?? tag : "None";
  const evidence = state.evidenceStatus ?? state.status;
  return <section className="asset" aria-label="Spoken language" data-language-panel>
    <h3>Spoken language</h3>
    <dl className="facts">
      <div><dt>Choice</dt><dd>{name(state.choice)}{state.legacy ? " (set when the project was created)" : ""}</dd></div>
      <div><dt>Used for recognition and analysis</dt><dd data-language-applied>{name(state.applied)}</dd></div>
      <div><dt>Detected</dt><dd data-language-detected>{state.detected ? `${name(state.detected)} (${evidence})` :
        evidence==="uncertain" ? "Uncertain" : "No evidence yet"}</dd></div>
      <div><dt>Recogniser</dt><dd data-language-backend>{state.recognition.available ?
        `${state.recognition.backend}${state.recognition.experimental ? " (experimental)" : ""}` : "None available"}</dd></div>
    </dl>
    {state.conflict ? <p className="editorialWarning" data-language-conflict>The evidence points to {name(state.detected)}, but
      the project uses {name(state.applied)}. Change the language if the speech is not {name(state.applied)}.</p> : null}
    {state.applied==="und" ? <p className="editorialWarning" data-language-undetermined>Auto could not establish the spoken
      language. Choose it before building a transcript or analysing.</p> : null}
    {state.reasons.length ? <p className="hint">Evidence: {state.reasons.join("; ")}.</p> :
      <p className="hint">No language evidence on file. Downloading the source records YouTube's caption metadata; a local transcript adds speech detection. The title is never used.</p>}
    <p className="hint" data-language-recognition>{state.recognition.reason}</p>
    <label>Change language<select value={state.choice} disabled={working} data-language-change
      onChange={event => onChange(event.target.value)}>
      {["auto","en","ml","hi","mixed"].map(choice => <option key={choice} value={choice}>{name(choice)}</option>)}</select>
      <small className="hint">Keeps the downloaded source and your clips. Transcripts and analysis made in another language are no longer used.</small></label>
  </section>;
}

const parseDuration = parseTime;

function size(bytes: number) {
  return bytes>=1e9 ? (bytes/1e9).toFixed(1)+" GB" : Math.max(1,Math.round(bytes/1e6))+" MB";   // decimal, as file managers show (UIX-030)
}

function timestamp(n: number) {
  return clock(n);
}

function localRecognitionEstimate(seconds: number) {
  const low = Math.round(seconds/3600*20);
  const high = Math.round(seconds/3600*30);
  return `Allow roughly ${low}–${high} minutes for a first local transcription on this Windows setup. `
    +"Speech density and other activity can affect timing. Attached subtitles or a matching cached transcript skip recognition.";
}

const projectDate = new Intl.DateTimeFormat(undefined,{month:"short",day:"numeric",year:"numeric"});
const shortDate = new Intl.DateTimeFormat(undefined,{month:"short",day:"numeric"});
const clipDuration = (timeline: Clip["timeline"]) => "segments" in timeline ?
  timeline.mapping?.durationSeconds : timeline.endSeconds-timeline.startSeconds;
const mediaUrl = (clip: Clip) => `/api/clips/${clip.id}/media?v=${clip.mediaVersion}`;
/** Whether the edit carries captions of its own, which an export uses as written. */
const hasOwnCaptions = (timeline: Clip["timeline"]) => "segments" in timeline ?
  timeline.segments.some(segment => (segment.captions?.length ?? 0)>0) : ((timeline as {captions?: unknown[]}).captions?.length ?? 0)>0;
const isActive = (job: Job) => ["queued","running","cancelling"].includes(job.state);
/** Whether any caption's time was shared out by length rather than taken from word times (CAP-016). */
const estimatedCaptions = (timeline: Clip["timeline"]) => ("segments" in timeline ? timeline.segments : [timeline as {captions?: unknown[]}])
  .some(cut => ((cut as {captions?: {timing?: string}[]}).captions ?? []).some(cue => cue.timing==="estimated"));

const languageNames: Record<string,string> = {en:"English",ml:"Malayalam",hi:"Hindi",mixed:"Malayalam and English",auto:"Auto language",und:"Language not set"};
/** Development checks and evaluations are titled "[Sprint 24 live check] …" or "[Internal evaluation] …" (UIX-051). */
// Only known development prefixes: "[4K] Kochi vlog" is an owner project and keeps its full title.
const BRACKETED = /^\[((?:Sprint \d+|Internal evaluation|Dev|Development|Check|Test)\b[^\]]{0,60})\]\s*/i;
type ProjectSort = "recent" | "name" | "review";
type ProjectFilter = "all" | "owner" | "development" | "review";
const PROJECT_FILTERS: [ProjectFilter,string][] = [["all","All"],["owner","Your projects"],["development","Development checks"],["review","To review"]];
const toDecide = (project: Project) => project.clipCounts?.undecided ?? project.clipCounts?.review ?? 0;
/** Which person or method chose a clip. Owner-made clips carry no AI wording (UIX-020). */
const methodNames: Record<string,string> = {"local-ai":"Local AI","deterministic":"Rule, no model","gemini":"Gemini","saved-answers":"Saved answers",
  "owner":"You","local-visual":"Local vision","smart-offline":"Smart offline, no model"};
const ownerMade = (clip: Clip) => clip.candidate.selectionSource==="owner" || ["manual","manual-visual"].includes(clip.candidate.generationOrigin ?? "");
/** A clip the engine made before clips were stamped with when and by which revision they were built (UIX-032).
 * Decisions on these clips describe that earlier version, not the current engine. */
const earlierVersion = (clip: Clip) => !ownerMade(clip) && !clip.candidate.recordedAt;
/** Development check projects and clips, named "[Sprint N …]" by the sessions that made them. */
const DEVELOPMENT = /^\[Sprint \d+/;
/** Source interval a clip covers, for the card: "Source 1:02–1:40", plus the number of cuts for stories. */
function sourceSpan(timeline: Clip["timeline"]) {
  if (!("segments" in timeline)) return `Source ${clock(timeline.startSeconds)}–${clock(timeline.endSeconds)}`;
  const starts = timeline.segments.map(segment => segment.startSeconds), ends = timeline.segments.map(segment => segment.endSeconds);
  if (!starts.length) return "No cuts";
  return `Source ${clock(Math.min(...starts))}–${clock(Math.max(...ends))} · ${timeline.segments.length} ${timeline.segments.length===1 ? "cut" : "cuts"}`;
}
const jobName = (job: Job) => job.kind==="source-download" ? "Download YouTube source" : job.kind==="render" ? "Export MP4" :
  job.kind==="publishing-metadata" ? "Publishing text" :
  job.kind==="transcript-highlights" ? (job.localOnly ? "Build local transcript" : job.selector==="local" ? "Highlights with local AI" :
    job.selector==="deterministic" ? "Rule-based highlights" : job.selector==="editorial" ? "Local editorial highlights" :
    job.selector==="smart" ? "Smart offline highlights" : "Highlights from transcript") : "Analyse source";

function ClipPoster({clip,fallback}: {clip: Clip; fallback: React.ReactNode}) {
  const [failed,setFailed] = useState(false);
  const cut = "segments" in clip.timeline ? clip.timeline.segments[0] : clip.timeline;
  return failed || !cut ? <>{fallback}</> : <img src={`/api/clips/${clip.id}/poster?at=${cut.startSeconds}`} alt="" width={320} height={180}
    loading="lazy" onError={() => setFailed(true)}/>;
}

/** Puts text on the clipboard: the Clipboard API where the page may use it, else a selected hidden field. */
async function copyText(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    const field = document.createElement("textarea");
    field.value = text;
    field.setAttribute("readonly", "");
    field.style.position = "fixed";
    field.style.opacity = "0";
    document.body.appendChild(field);
    field.select();
    try { return document.execCommand("copy"); } catch { return false; } finally { field.remove(); }
  }
}

/** UIX-057: the original YouTube address in the project header: a link that opens in a new tab, and a copy button. */
function OriginalLink({url, onCopied}: {url: string; onCopied: (copied: boolean) => void}) {
  const shown = url.replace(/^https:\/\/(www\.)?/u, "");
  return <span className="originalLink" data-original-url={url}>
    <a href={url} target="_blank" rel="noopener noreferrer" title={`Open ${url} on YouTube`}><ExternalLink size={13} aria-hidden="true"/>{shown}</a>
    <button type="button" className="iconButton small" data-copy-original-url aria-label="Copy YouTube link" title="Copy YouTube link"
      onClick={() => void copyText(url).then(onCopied)}><Copy size={13}/></button>
  </span>;
}

/** UIX-057: the original YouTube address of a project made from a local file. Only the link is saved: the project stays
 *  local, and nothing is fetched from YouTube. */
function OriginalUrlField({value, working, onSave}: {value: string; working: boolean; onSave: (url: string) => void}) {
  const [url, setUrl] = useState(value);
  return <form className="originalUrlForm" data-original-url-form onSubmit={event => { event.preventDefault(); onSave(url.trim()); }}>
    <label htmlFor="original-url">Original YouTube URL <small className="hint">Optional. Shown in the project header with a copy button. The video stays the local file.</small></label>
    <div className="actions">
      <input id="original-url" type="url" value={url} placeholder="https://youtu.be/…" onChange={event => setUrl(event.target.value)}/>
      <button className="button" disabled={working || url.trim()===value}>Save link</button>
      {value ? <button type="button" className="button" disabled={working} onClick={() => onSave("")}>Remove</button> : null}
    </div>
  </form>;
}

function ProjectPoster({project}: {project: Project}) {
  const [failed,setFailed] = useState(false);
  return failed || (!project.hasSource && project.video.startsWith("local-")) ? <Film size={24} aria-label="Source image unavailable"/> :
    <img src={project.hasSource ? `/api/projects/${project.id}/poster` :
      `https://i.ytimg.com/vi/${project.video}/mqdefault.jpg`} alt="" width={480} height={270} loading="lazy" onError={() => setFailed(true)}/>;
}

/** Smart offline's languages come from the API (UIX-040, EDT-034); the API refuses other languages too. */
function smartLanguageOk(project: { language?: LanguageState }) {
  const applied = project.language?.applied?.toLowerCase().split(/[-_]/)[0];
  return !!applied && (project.language?.smartOffline?.languages ?? []).includes(applied);
}

// EDT-015: the approved local selector model is English-only; the API refuses other languages too.

function localLanguageOk(project: { language?: LanguageState }) {
  const applied = project.language?.applied;
  return !applied || applied.toLowerCase().split(/[-_]/)[0]==="en";
}

// UIX-008: deep links. The open project and its tab are kept in the URL hash, as #project=<id>&tab=<source|activity>.
type ProjectTab = "clips" | "source" | "activity";
type ProjectLink = { id: string | null; tab: ProjectTab };

/** What the address names. An empty hash is the dashboard; any other hash that names no project (the skip link's
 *  #main-content) is not a link and gives null. */
function readLink(): ProjectLink | null {
  const hash = window.location.hash.replace(/^#/,"");
  if (!hash) return {id:null,tab:"clips"};
  const fields = new URLSearchParams(hash);
  const id = fields.get("project");
  if (!id) return null;
  const tab = fields.get("tab");
  return {id,tab:tab==="source" || tab==="activity" ? tab : "clips"};
}

function linkUrl(id: string | null, tab: ProjectTab) {
  const fields = new URLSearchParams();
  if (id) { fields.set("project",id); if (tab!=="clips") fields.set("tab",tab); }
  return window.location.pathname+window.location.search+(id ? "#"+fields.toString() : "");
}

export default function Studio() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
  const [detail, setDetail] = useState<Project | null>(null);
  const [error, setError] = useState("");
  const [working, setWorking] = useState(false);
  const [buildClips, setBuildClips] = useState(false);
  const [starterUrl, setStarterUrl] = useState("");
  const [starterTitle, setStarterTitle] = useState("");
  const [adding, setAdding] = useState(false);
  const [editing, setEditing] = useState<Clip | null>(null);
  const [draftDirty,setDraftDirty] = useState(false);
  /** UIX-004: a timeline the editor was opened on that is itself not saved (a payoff edit, a conversion to a story).
   *  Undoing every edit made on top of it does not make the draft saved. */
  const unsavedStart = useRef<object | null>(null);
  /** PUB-003: the clip whose publishing package is open. It takes the place of the project view, as the editor does. */
  const [publishing,setPublishing] = useState<string | null>(null);
  const [previewId, setPreview] = useState<string | null>(null);
  const [exportedIds,setExportedIds] = useState<Set<string>>(() => new Set());
  const [view,setView] = useState<"projects"|"settings"|"discover">("projects");
  const [projectTab,setProjectTab] = useState<ProjectTab>("clips");
  /** The Find clips panel (UIX-044): open on request, otherwise open while the project has no clips. */
  const [modesOpen,setModesOpen] = useState<boolean | null>(null);
  /** Fast review (UIX-050): which decisions the clip list shows, and whether a decision moves on to the next clip. */
  const [reviewFilter,setReviewFilter] = useState<ReviewFilter>("all");
  /** Dashboard (UIX-051): search, sort and filter the project list. Nothing is hidden by default. */
  const [projectQuery,setProjectQuery] = useState("");
  const [projectSort,setProjectSort] = useState<ProjectSort>("recent");
  const [projectFilter,setProjectFilter] = useState<ProjectFilter>("all");
  const [autoAdvance,setAutoAdvance] = useState(false);
  useEffect(() => { setAutoAdvance(localStorage.getItem(AUTO_ADVANCE_KEY)==="on"); },[]);
  function changeAutoAdvance(on: boolean) {
    setAutoAdvance(on);
    localStorage.setItem(AUTO_ADVANCE_KEY,on ? "on" : "off");
  }
  const [confirmation,setConfirmation] = useState<Confirmation | null>(null);
  const [toast,setToast] = useState("");
  const [usage, setUsage] = useState<{
    youtubeSecondsReserved: number; youtubeSecondsLimit: number;
    cacheHits: number; providerRetries: number; jobRetries: number;
  } | null>(null);
  const [loading, setLoading] = useState(true);
  const [status, setStatus] = useState<Status | null>(null);
  const latestRequest = useRef(0);
  const preview = detail?.clips.find((clip) => clip.id===previewId);
  const projectId = detail?.id;
  const mapStory = useCallback((story: Timeline | StoryTimeline, signal?: AbortSignal) =>
    request<StoryTimeline>("projects/"+projectId+"/story-map","POST",story,signal),[projectId]);
  const planLayout = useCallback((timeline: object, refresh = false) =>
    request<{plans: Record<string,LayoutPlan>; elapsedSeconds: number}>("projects/"+projectId+"/layout-plan"+(refresh ? "?refresh=true" : ""),"POST",timeline),[projectId]);
  const savedLayout = useCallback((timeline: object) =>
    request<{plans: Record<string,LayoutPlan>}>("projects/"+projectId+"/layout-plan/saved","POST",timeline),[projectId]);
  const placeCaptions = useCallback((timeline: object, signal: AbortSignal) =>
    request<CaptionPlacement>("projects/"+projectId+"/caption-placement","POST",timeline,signal),[projectId]);

  const refresh = useCallback(async () => {
    const sequence = ++latestRequest.current;
    const [rows, project] = await Promise.all([
      request<Project[]>("projects"),
      selected ? request<Project>("projects/" + selected) : Promise.resolve(null),
    ]);
    if (sequence!==latestRequest.current) return;
    setProjects(rows);
    setDetail(project);
    const exported = project?.clips.filter(clip => clip.hasMedia).map(clip => clip.id) ?? [];
    if (exported.length) setExportedIds(previous => exported.some(id=>!previous.has(id)) ?
      new Set([...previous,...exported]) : previous);
    setLoading(false);
  }, [selected]);

  useEffect(() => {
    let active = true;
    async function load() {
      try { await refresh(); }
      catch (failure) {
        if (active) {
          setError(failure instanceof Error ? failure.message : "Studio API unavailable");
          setLoading(false);
        }
      }
    }
    void load();
    const id = setInterval(() => { void load(); }, 3500);
    return () => { active = false; latestRequest.current++; clearInterval(id); };
  }, [refresh]);

  useEffect(() => {
    let active = true;
    const load = () => request<Status>("status").then((value) => { if (active) setStatus(value); }).catch(() => {});
    void load();
    const id = setInterval(() => { void load(); }, 10000);
    return () => { active = false; clearInterval(id); };
  }, []);

  useEffect(() => {
    if (!toast) return;
    const timer = setTimeout(() => setToast(""),4500);
    return () => clearTimeout(timer);
  }, [toast]);

  useEffect(() => {
    if (!draftDirty) return;
    const warn = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener("beforeunload",warn);
    return () => window.removeEventListener("beforeunload",warn);
  },[draftDirty]);

  /** UIX-004: undo brought the open draft back to the timeline the editor opened with. That is the saved revision
   *  unless the editor was opened on an unsaved timeline. */
  function cleanDraft() {
    if (editing && editing.timeline!==unsavedStart.current) setDraftDirty(false);
  }

  function leaveEditor(run: () => void) {
    if (!draftDirty) { run(); return; }
    setConfirmation({title:"Discard unsaved changes?",description:"Your saved revision will remain in the project.",
      action:"Discard changes",danger:true,run:() => {setDraftDirty(false); run();}});
  }

  // `reload` is off when the action leaves the open project: the selection change loads the dashboard itself.
  async function act(action: () => Promise<unknown>, message?: string, reload = true) {
    setWorking(true);
    setError("");
    try { await action(); if (reload) await refresh(); if (message) setToast(message); }
    catch (failure) { setError(failure instanceof Error ? failure.message : "Action failed"); }
    finally { setWorking(false); }
  }

  /** Rebuild a clip's captions from the saved transcript (CAP-016), from inside the editor (UIX-022). The rebuilt
   *  clip is a new revision, so the editor reopens on it; unsaved editor changes must be saved first. */
  function rebuildCaptions(clip: Clip) {
    return act(async () => {
      try { await request(`clips/${clip.id}/captions`,"POST",{}); }
      catch (error) {
        if (!(error instanceof Error) || !error.message.includes("edited") ||
            !window.confirm("These captions were edited. Replace your edits with captions rebuilt from the transcript?")) throw error;
        await request(`clips/${clip.id}/captions`,"POST",{replaceEdited:true});
      }
      const project = await request<Project>("projects/"+projectId);
      const fresh = project.clips.find(item => item.id===clip.id);
      if (fresh) { setDraftDirty(false); setEditing(fresh); }
    },"Captions rebuilt as two-line screens. Export again to use them.");
  }

  function saveTimeline(timeline: Timeline | StoryTimeline) {
    return act(async () => {
      if (!editing) return;
      await request("clips/"+editing.id,"PATCH",{revision:editing.revision,timeline,decision:editing.decision});
      setDraftDirty(false);
      setEditing(null);
    },"Changes saved");
  }

  function create(form: FormData, duration: number, source: File | null, generate: boolean) {
    const run = () => void act(async () => {
      const project = await request<Project>("projects", "POST", {
        url: form.get("url"), title: form.get("title"), duration,
        config: {
          count: Number(form.get("count")), minimum: Number(form.get("minimum")), maximum: Number(form.get("maximum")),
          mode: form.get("mode"), caption: form.get("caption"), audio: form.get("audio"),
          // The server fills `language` from the choice: the chosen tag, Malayalam for Mixed, or undetermined for Auto.
          language: ["en","ml","hi"].includes(String(form.get("language"))) ? form.get("language") : "en",
          language_choice: form.get("language"),
          instructions: form.get("instructions"), content_category: form.get("content_category") || null,
          output_mode: form.get("output_mode"), pacing: form.get("pacing"),
          target_duration: form.get("target_duration") ? Number(form.get("target_duration")) : null,
          story_budget: Number(form.get("story_budget")),
        },
      });
      setSelected(project.id);
      setProjectTab("source");
      setAdding(false);
      setStarterUrl("");
      if (source) {
        const upload = new FormData();
        upload.set("file",source); upload.set("kind","source"); upload.set("rights","true");
        try { await request("projects/"+project.id+"/assets","POST",upload); }
        catch (failure) {
          throw new Error("Project created, but the local video was not attached: "+(failure instanceof Error ? failure.message : "upload failed"));
        }
      }
      if (generate) {
        try { await request("projects/"+project.id+"/analysis","POST",{consent:true}); }
        catch (failure) {
          throw new Error("Project created, but analysis could not start: "+(failure instanceof Error ? failure.message : "request failed"));
        }
        setProjectTab("activity");
      }
    },generate ? "Project created and analysis queued" : "Project created");
    if (generate) setConfirmation({title:"Create project and analyse?",action:"Start analysis",
      description:"Clipr will create the project and send the public video to Google Gemini (the configured Gemini project) for analysis.",run});
    else run();
  }

  function navigate(id: string | null) {
    setSelected(id);
    setDetail(null);
    setPreview(null);
    setEditing(null);
    setPublishing(null);
    setDraftDirty(false);
    setAdding(false);
    setView("projects");
    setProjectTab("clips");
    setModesOpen(null);
    setReviewFilter("all");
    setError("");
  }

  // ---- UIX-008: deep links -------------------------------------------------------------------------------------
  /** False until the address the page was opened with has been followed; nothing is written to the address before. */
  const [linkReady,setLinkReady] = useState(false);
  const linkRequest = useRef(0);
  /** Show what a link names, as a click on the project would. Unsaved editor changes are asked about first. */
  const applyLink = useEffectEvent((id: string | null, tab: ProjectTab) => {
    if (id===selected) { if (id && tab!==projectTab) setProjectTab(tab); return; }
    // Until the owner answers, the address keeps naming what is on the screen.
    if (draftDirty) window.history.replaceState(null,"",linkUrl(selected,selected ? projectTab : "clips"));
    leaveEditor(() => { navigate(id); if (id) setProjectTab(tab); });
  });
  /** Follow a link from the address bar or from Back and Forward. The id is checked against the server's list first,
   *  so an unknown or deleted project lands on the dashboard, with a clean address and no error. */
  const followLink = useEffectEvent(async (link: ProjectLink) => {
    const sequence = ++linkRequest.current;
    let known = false;
    if (link.id) {
      try { known = (await request<Project[]>("projects")).some(project => project.id===link.id); }
      catch { known = false; }
      if (sequence!==linkRequest.current) return;
      if (!known) window.history.replaceState(null,"",linkUrl(null,"clips"));
    }
    applyLink(known ? link.id : null,link.tab);
    setLinkReady(true);
  });
  useEffect(() => {
    const opened = readLink();
    if (opened?.id) void followLink(opened); else setLinkReady(true);
    const moved = () => { const link = readLink(); if (link) void followLink(link); };
    window.addEventListener("popstate",moved);
    return () => { window.removeEventListener("popstate",moved); linkRequest.current++; };
  },[]);
  // Opening another project adds a history entry, so Back returns to where the owner was; a tab change replaces it.
  useEffect(() => {
    if (!linkReady) return;
    const shown = readLink() ?? {id:null,tab:"clips"};
    const tab = selected ? projectTab : "clips";
    if (shown.id===selected && shown.tab===tab) return;
    if (shown.id===selected) window.history.replaceState(null,"",linkUrl(selected,tab));
    else window.history.pushState(null,"",linkUrl(selected,tab));
  },[linkReady,selected,projectTab]);

  function openUsage() {
    navigate(null);
    setView("settings");
    void act(async () => setUsage(await request("usage")));
  }

  function choosePreview(clip: Clip, edit = false) {
    setPreview(clip.id);
    setEditing(edit ? clip : null);
  }

  /** One decision on a clip, from its card, the preview or a review key. */
  function decide(clip: Clip, decision: "approved" | "rejected" | "pending", then?: () => void) {
    lastDecision.current = {id:clip.id,decision,at:Date.now()};
    return act(async () => {
      // A decision that was not saved takes a review key waiting behind it with it (UIX-060).
      try { await request("clips/"+clip.id,"PATCH",{revision:clip.revision,timeline:clip.timeline,decision}); }
      catch (failure) { queuedReviewKey.current = null; lastDecision.current = null; throw failure; }
      then?.();
    },
      decision==="approved" ? "Clip approved" : decision==="rejected" ? "Clip rejected. Add a reason on its card if you like." : "Decision cleared");
  }

  /** Preview a clip and bring its card into view, opening the Rejected section when it is there (UIX-048). */
  function showClip(clip: Clip) {
    setPreview(clip.id);
    setTimeout(() => {
      const element = document.querySelector(`[data-clip-id="${clip.id}"]`);
      const section = element?.closest("details");
      if (section && !section.open) section.open = true;
      element?.scrollIntoView({block:"nearest"});
    },0);
  }

  function askAnalysis(project: Project) {
    setConfirmation({title:"Analyse this video?",description:"Clipr will send the public video or permitted captions to Google Gemini (the configured Gemini project).",
      action:"Start analysis",run:() => {
        void act(() => request("projects/"+project.id+"/analysis","POST",{consent:true}),"Analysis queued");
        setProjectTab("activity");
      }});
  }

  function askTranscriptHighlights(project: Project) {
    const estimate = status && project.duration>status.limits.nativeSeconds && !project.hasSubtitles
      ? " "+localRecognitionEstimate(project.duration) : "";
    setConfirmation({title:"Find highlights from the transcript?",
      description:"Clipr builds a timed transcript of the whole source on this computer, or reads the attached subtitles, and sends the transcript text to the configured Gemini project. No video or audio is sent."+estimate,
      acknowledgment:"I have permission to send this transcript to Gemini, including all speakers and third-party material.",
      action:"Find highlights",run:() => {
        void act(() => request("projects/"+project.id+"/transcript-highlights","POST",{consent:true,externalProcessing:true,buildClips}),"Transcript highlights queued");
        setProjectTab("activity");
      }});
  }

  function askLocalHighlights(project: Project) {
    const estimate = status && project.duration>status.limits.nativeSeconds && !project.hasSubtitles
      ? " "+localRecognitionEstimate(project.duration) : "";
    setConfirmation({title:"Find highlights with the local AI model?",
      description:"Experimental. Clipr builds a timed transcript on this computer and a language model on this computer chooses the highlights. "+
        "Nothing is sent to Gemini or anywhere else. It can take several minutes and uses about 3 GB of memory; its choices have not been independently rated."+estimate,
      action:"Find highlights locally",run:() => {
        void act(() => request("projects/"+project.id+"/transcript-highlights","POST",{consent:true,selector:"local",buildClips}),"Local AI highlights queued");
        setProjectTab("activity");
      }});
  }

  // Sprint 13 local fallback: works for every language and needs no provider; its picks are never marked verified.
  function askRuleHighlights(project: Project) {
    setConfirmation({title:"Find highlights without AI?",
      description:"Clipr builds a timed transcript on this computer and picks passages by rule. Nothing is sent anywhere. "+
        "No language model checks these picks, so with clip building on they appear under Needs review.",
      action:"Find highlights locally",run:() => {
        void act(() => request("projects/"+project.id+"/transcript-highlights","POST",{consent:true,selector:"deterministic",buildClips}),"Rule-based highlights queued");
        setProjectTab("activity");
      }});
  }

  // Smart offline (opt-in, EVD-035 and EDT-033): both no-model selectors fused, boundaries refined, only clips whose ending and
  // context pass are suggested. YouTube Most Replayed, when saved with the download, only adds places to look.
  function askSmartHighlights(project: Project) {
    setConfirmation({title:"Find highlights with smart offline?",
      description:"Opt-in. Clipr builds a timed transcript on this computer, runs both no-model pickers, tidies each clip's start and end, "+
        "and suggests only clips that end on a finished thought and make sense on their own. Fewer clips come back when fewer pass. "+
        "If YouTube's Most Replayed data came with the download, those parts are also looked at; replays never score or approve a clip. "+
        "Nothing is sent anywhere, and no language model is used.",
      action:"Find highlights offline",run:() => {
        void act(() => request("projects/"+project.id+"/transcript-highlights","POST",{consent:true,selector:"smart",buildClips}),"Smart offline highlights queued");
        setProjectTab("activity");
      }});
  }

  const transcriptPending = detail?.jobs.some(job => job.kind==="transcript-highlights" && isActive(job));
  const transcriptOnly = !!detail && (detail.video.startsWith("local-") || !!status && detail.duration>status.limits.nativeSeconds);
  const renderPending = detail?.jobs.some(job => job.kind==="render" && isActive(job));
  const rebuildOption = editing && detail?.hasTranscript && hasOwnCaptions(editing.timeline) ?
    {blocked: draftDirty, run: () => void rebuildCaptions(editing)} : undefined;
  const analysisPending = detail?.jobs.find(job => job.kind==="analysis" && isActive(job));
  const analysisLabel = analysisPending?.stage==="waiting-for-quota" ? "Waiting for quota" :
    analysisPending?.state==="running" ? "Analysis in progress" :
      analysisPending?.state==="cancelling" ? "Cancelling analysis" : analysisPending ? "Analysis queued" : "Analyse";
  const source = detail?.hasSource ? "/api/projects/"+detail.id+"/source" : undefined;

  // Clip groups, in the order the list shows them: recommended and approved, then Needs review, then Rejected.
  const isDecided = (clip: Clip) => clip.decision==="approved" || clip.decision==="rejected";
  const groups = detail ? {
    toReview: detail.clips.filter(clip => !isDecided(clip) && clip.candidate.editorialStatus==="review"),
    recommended: detail.clips.filter(clip => !isDecided(clip) && clip.candidate.editorialStatus!=="review"),
    approved: detail.clips.filter(clip => clip.decision==="approved"),
    rejected: detail.clips.filter(clip => clip.decision==="rejected"),
    // Approved clips keep their place in the main list, so a card does not jump away when it is approved.
    main: detail.clips.filter(clip => clip.decision==="approved" || (!isDecided(clip) && clip.candidate.editorialStatus!=="review")),
  } : null;
  const filtered = detail && reviewFilter!=="all" ? detail.clips.filter(clip => reviewFilter==="pending" ? !isDecided(clip) : clip.decision===reviewFilter) : null;
  const reviewOrder = filtered ?? (groups ? [...groups.main,...groups.toReview,...groups.rejected] : []);
  const previewIndex = preview ? reviewOrder.findIndex(clip => clip.id===preview.id) : -1;

  /** Decide from the preview or a review key. With auto-advance on, an approval or rejection moves to the next undecided clip
   *  after this one (or the next clip in the list), chosen before the list changes. */
  function reviewDecide(clip: Clip, decision: "approved" | "rejected" | "pending") {
    const at = reviewOrder.findIndex(item => item.id===clip.id);
    const after = at<0 ? [] : reviewOrder.slice(at+1);
    const next = autoAdvance && decision!=="pending" ? after.find(item => !isDecided(item)) ?? after[0] : undefined;
    void decide(clip,decision,next ? () => showClip(next) : undefined);
  }

  /** UIX-060: the latest A or R pressed while a save was running. It is applied once, when the save ends, to the clip
   *  previewed then, as if it had been pressed then. Leaving the project or the Clips tab, or moving the preview by hand, drops it. */
  const queuedReviewKey = useRef<{decision: "approved" | "rejected"; project: string; at: number} | null>(null);
  /** The decision last sent, so a queued key waits for the project that shows it and never saves over an older revision. */
  const lastDecision = useRef<{id: string; decision: string; at: number} | null>(null);
  const applyQueuedReviewKey = useEffectEvent(() => {
    if (working) return;
    // The save has ended, but the project on screen may not show it yet (a background reload can replace the save's own).
    const sent = lastDecision.current;
    const unseen = !!sent && Date.now()-sent.at<10000 && !!detail?.clips.some(clip => clip.id===sent.id && clip.decision!==sent.decision);
    if (!unseen) lastDecision.current = null;
    const queued = queuedReviewKey.current;
    if (!queued) return;
    if (editing || publishing || view!=="projects" || projectTab!=="clips" || detail?.id!==queued.project || !preview ||
        Date.now()-queued.at>10000 || document.querySelector("dialog[open],details.menu[open]")) { queuedReviewKey.current = null; return; }
    if (unseen) return;   // wait for the copy that shows the saved decision; this runs again when it arrives
    queuedReviewKey.current = null;
    if (preview.decision!==queued.decision) reviewDecide(preview,queued.decision);
  });
  useEffect(() => { applyQueuedReviewKey(); },[working,detail,editing,publishing,view,projectTab]);

  // Review keys (UIX-048): only on the Clips tab, never in the editor, a dialog or a field. The editor keeps its own keys.
  const reviewKey = useEffectEvent((event: KeyboardEvent) => {
    if (editing || publishing || view!=="projects" || !detail || projectTab!=="clips" || event.defaultPrevented) return;
    if (event.metaKey || event.ctrlKey || event.altKey || document.querySelector("dialog[open]")) return;
    const target = event.target instanceof HTMLElement ? event.target : null;
    if (target?.closest("input,textarea,select,[contenteditable=true]") || !reviewOrder.length || !preview) return;
    const key = event.key.length===1 ? event.key.toLowerCase() : event.key;
    // An open menu or popover takes the keys: Esc closes it, not the preview.
    const menu = document.querySelector<HTMLDetailsElement>("details.menu[open]");
    if (menu || document.querySelector("[role=menu],[role=listbox],:popover-open")) {
      if (key==="Escape" && menu) { event.preventDefault(); menu.open = false; menu.querySelector("summary")?.focus(); }
      return;
    }
    if (key==="Escape") { event.preventDefault(); queuedReviewKey.current = null; setPreview(null); return; }
    // Controls with their own keys keep them: buttons, disclosures, links, media and widgets.
    if (target?.closest("button,summary,a[href],video,audio,iframe,[role=slider],[role=separator],[role=tab],[role=menuitem],[role=option]")) return;
    // Review keys act only while a clip is previewed, so ↑ ↓ scroll the page as usual otherwise.
    if (key==="ArrowDown" || key==="ArrowUp") {
      event.preventDefault();
      queuedReviewKey.current = null;
      const next = previewIndex<0 ? 0 : Math.min(reviewOrder.length-1,Math.max(0,previewIndex+(key==="ArrowDown" ? 1 : -1)));
      showClip(reviewOrder[next]);
    }
    else if ((key==="a" || key==="r") && working) {
      // UIX-060: a save is running. Keep the latest key and apply it when the save ends.
      event.preventDefault();
      queuedReviewKey.current = {decision:key==="a" ? "approved" : "rejected",project:detail.id,at:Date.now()};
    }
    else if (key==="a" && preview.decision!=="approved") { event.preventDefault(); reviewDecide(preview,"approved"); }
    else if (key==="r" && preview.decision!=="rejected") { event.preventDefault(); reviewDecide(preview,"rejected"); }
    else if (key==="e") { event.preventDefault(); queuedReviewKey.current = null; choosePreview(preview,true); }
  });
  useEffect(() => {
    const listener = (event: KeyboardEvent) => reviewKey(event);
    window.addEventListener("keydown",listener);
    return () => window.removeEventListener("keydown",listener);
  },[]);

  /** The ways to find clips (UIX-044): what each does and whether it runs on this computer or sends anything to Google Gemini. */
  function findClips(project: Project) {
    const material = project.hasSource || project.hasSubtitles;
    const busy = working || !!transcriptPending;
    const localReason = !material ? "Needs the source video or a subtitle file. Add one under Source assets." :
      transcriptPending ? "A highlight job is running. Its progress is shown above." : null;
    const smartReason = localReason ?? (smartLanguageOk(project) ? null :
      project.language?.smartOffline?.reason ?? "Smart offline is not offered for this project's spoken language. Change it under Source assets › Change language.");
    const geminiReady = status?.gemini.ready!==false;
    const transcriptReady = (status?.gemini.transcriptReady ?? status?.gemini.ready)!==false;
    const geminiReason = !geminiReady || !transcriptReady ? status?.gemini.detail ?? "Gemini is not available." : null;
    const local = status?.localSelector;
    const localAiReason = !local?.ready ? `Not set up on this computer. ${local?.detail ?? ""}`.trim() : localReason ??
      (localLanguageOk(project) ? null : "The local highlight model is approved for English transcripts only. Change the spoken language if this video is in English.");
    // Open while there are no clips. Only a choice that differs from that default is kept, so the panel opened by
    // default for an empty project closes once its clips arrive.
    const byDefault = project.clips.length===0;
    const open = modesOpen ?? byDefault;
    return <details className="findClips" open={open} onToggle={event => { const now = event.currentTarget.open; setModesOpen(now===byDefault ? null : now); }} data-find-clips>
      <summary><Sparkles size={16}/><strong>Find clips</strong>
        <span className="findClipsHint">Fast offline and Smart offline run on this computer. Gemini-assisted sends the video or transcript to Google.</span>
        <span className="disclosureLabel" aria-hidden="true">{open ? "Hide" : "Choose a method"}</span>
        <ChevronDown size={16} className="disclosureIcon"/></summary>
      <div className="modeGrid">
        <article className="modeCard" data-mode="fast">
          <header><h3>Fast offline</h3><WhereBadge where="local"/></header>
          <p>Builds a transcript on this computer and picks passages by rule. Works in every language. No model checks the picks, so they need your review.</p>
          <div className="modeFoot">
            <button className="button" data-rule-highlights disabled={busy || !material}
              title="Works offline in every language: rule-based picks from the local transcript, checked by no model"
              onClick={() => askRuleHighlights(project)}><Scissors size={15}/> Start fast offline</button>
            {localReason ? <p className="modeReason">{localReason}</p> : null}</div>
        </article>
        <article className="modeCard" data-mode="smart">
          <header><h3>Smart offline <span className="tag">Opt-in</span></h3><WhereBadge where="local"/></header>
          <p>Combines both rule pickers, tidies each clip&apos;s start and end, and suggests only clips that finish a thought. English, Malayalam or mixed.</p>
          <div className="modeFoot">
            <button className="button" data-smart-highlights disabled={busy || !material || !smartLanguageOk(project)}
              title={smartLanguageOk(project) ? "Opt-in, offline, no model: both rule pickers combined, clip edges tidied, only finished, self-contained clips suggested" :
                project.language?.smartOffline?.reason ?? "Smart offline is not offered for this project's spoken language. Change it under Source assets › Change language."}
              onClick={() => askSmartHighlights(project)}><Scissors size={15}/> Start smart offline</button>
            {smartReason ? <p className="modeReason" data-smart-reason>{smartReason}</p> : null}</div>
        </article>
        <article className="modeCard" data-mode="gemini">
          <header><h3>Gemini-assisted</h3></header>
          {project.externalAnalysisAllowed===false ? <p className="modeReason">Local evaluation only: this project never sends anything to Gemini.</p> : <>
          <div className="modeRoute">
            <WhereBadge where="video"/>
            <button className="button" data-gemini-analysis disabled={working || !!analysisPending || !geminiReady || transcriptOnly}
              title={transcriptOnly ? "Local and long sources use the transcript route." : "Gemini watches the public video and suggests clips. Asks before sending."}
              onClick={() => askAnalysis(project)}><CirclePlay size={15}/>{analysisLabel==="Analyse" ? "Analyse video" : analysisLabel}</button></div>
          <div className="modeRoute">
            <WhereBadge where="transcript"/>
            <button className="button" data-transcript-highlights disabled={busy || !transcriptReady || !material}
              title={material ? "Opt-in: whole-source transcript, then highlights chosen from it" : "Attach the local video or a subtitle file first"}
              onClick={() => askTranscriptHighlights(project)}><Scissors size={15}/>{transcriptPending ? "Transcript highlights in progress" : "Highlights from transcript"}</button></div>
          {geminiReason ? <p className="modeReason" data-gemini-reason>{geminiReason}</p> :
            transcriptOnly ? <p className="modeReason">This source is local or long, so only the transcript is sent.</p> :
            <p className="modeReason">Each run asks for your confirmation before anything is sent.</p>}</>}
        </article>
      </div>
      <div className="findClipsFoot">
        <label className="check" data-build-clips title="The chosen moments are built into complete clips or stories on this computer. Moments that cannot become valid clips are left out; uncertain ones are listed for your review.">
          <input type="checkbox" checked={buildClips} onChange={event => setBuildClips(event.target.checked)}/> Build complete clips locally
          <small>For the transcript modes (not Analyse video).</small></label>
        <details className="advancedModes"><summary>Advanced</summary>
          <article className="modeCard" data-mode="local-ai">
            <header><h3>Experimental local AI</h3><WhereBadge where="local"/></header>
            <p>A language model on this computer chooses highlights from the local transcript. Uses about 3 GB of memory. Its choices have not been independently rated.</p>
            <div className="modeFoot">
              {local?.ready ? <button className="button" data-local-highlights disabled={busy || !material || !localLanguageOk(project)}
                title={localLanguageOk(project) ? "Experimental: a language model on this computer chooses highlights from the local transcript. Nothing is sent anywhere." :
                  "The local highlight model is approved for English transcripts only. Change the spoken language if this video is in English."}
                onClick={() => askLocalHighlights(project)}><Scissors size={15}/> Start local AI</button> : null}
              {localAiReason ? <p className="modeReason">{localAiReason}</p> : null}</div>
          </article>
        </details>
      </div>
    </details>;
  }

  /** One clip in the review list (UIX-020): picture, title, one status line, source interval, then details on request. */
  function card(clip: Clip) {
    if (!detail) return null;
    const story = "segments" in clip.timeline;
    const length = clipDuration(clip.timeline);
    // The checker's status describes the clip as built. Once the owner decides, the decision is the clip's status and
    // the checker's concerns stay readable as its original notes.
    const checkerReview = clip.candidate.editorialStatus==="review";
    const undecided = clip.decision!=="approved" && clip.decision!=="rejected";
    const review = checkerReview && undecided;
    const layout = clip.captionLayout;
    const owner = ownerMade(clip);
    const method = clip.candidate.selectionSource ? methodNames[clip.candidate.selectionSource] ?? clip.candidate.selectionSource :
      owner ? "You" : null;
    const estimated = estimatedCaptions(clip.timeline);
    const hasDetails = !!(clip.candidate.rationale || clip.candidate.multimodalEvidence || (!owner && clip.descriptionGrounding && !clip.descriptionGrounding.verified));
    return <article className={`panel candidate ${previewId===clip.id ? "candidateSelected" : ""}`} key={clip.id} data-review={review || undefined}
      aria-current={previewId===clip.id ? "true" : undefined}
      data-clip-id={clip.id}>
      <button className="candidateMedia" aria-label={`${length!==undefined ? clock(length,true)+" " : ""}Preview ${clip.timeline.title}`} onClick={() => choosePreview(clip)}
        onMouseEnter={event => { const video = event.currentTarget.querySelector("video"); if (video) void video.play().catch(() => {}); }}
        onMouseLeave={event => { const video = event.currentTarget.querySelector("video"); if (video) { video.pause(); video.currentTime = 0; } }}>
        {clip.hasMedia ? <video key={clip.mediaVersion} src={mediaUrl(clip)} preload="metadata" muted playsInline/> :
          detail.hasSource ? <ClipPoster clip={clip} fallback={<ProjectPoster project={detail}/>}/> : <ProjectPoster project={detail}/>}
        <span className="candidatePlay"><CirclePlay size={22}/></span>
        {length!==undefined ? <span className="durationTag">{clock(length,true)}</span> : null}
      </button>
      <div className="candidateBody">
        <h3>{clip.timeline.title}</h3>
        <div className="candidateMeta"><span className="clipKind">{story ? "Story" : "Highlight"}</span><StatusPill state={clip.decision}/>
          {method ? <span className="score" title="Who chose this clip">{method}</span> : null}
          {review ? <span className="tag review" data-editorial-status="review" title="Technically valid, editorially uncertain. Not verified.">Needs review</span> :
            clip.candidate.generationOrigin==="local-construction" && !checkerReview ? <span className="tag" data-editorial-status="recommended" title="Built on this computer from the chosen moment">Built locally</span> : null}
          {clip.candidate.generationOrigin==="manual-visual" ? <span className="tag" data-visual-origin="manual" title="Marked by you in the full video. Captions start off.">Visual moment · marked by you</span> :
            clip.candidate.generationOrigin==="local-evidence" ? <span className="tag" data-visual-origin="automatic" title="Found from frames on this computer. Not reviewed by a person.">Visual moment · found locally</span> : null}
          {DEVELOPMENT.test(detail.title ?? "") || DEVELOPMENT.test(clip.timeline.title) ?
            <span className="tag origin" data-clip-origin="development" title="Made during a development check, not by you.">Development check</span> :
            earlierVersion(clip) ? <span className="tag origin" data-clip-origin="earlier" title="Made by an earlier version of Clipr. Its approval or rejection describes that version, not the current engine.">Earlier version</span> :
            !ownerMade(clip) && clip.candidate.recordedAt ? <span className="tag origin" data-clip-origin="current"
              title={`Built ${new Date(clip.candidate.recordedAt).toLocaleString()}${clip.candidate.engineRevision ? ` by revision ${clip.candidate.engineRevision}` : ""}.`}>New</span> : null}
          {clip.hasMedia ? <span className="tag done">Exported</span> : null}</div>
        <p className="clipFacts">{sourceSpan(clip.timeline)}{estimated ? <> · <span data-caption-timing="estimated"
          title="Caption times are estimated from the length of each phrase, not aligned to the words. Check them in the editor.">caption timing estimated</span></> : null}</p>
        {layout?.overTwoLines ? <p className="captionWall" data-caption-wall={layout.overTwoLines}>
          <strong>Old captions:</strong> {layout.overTwoLines} of {layout.screens} captions are too long for one two-line screen. They are shown as several two-line screens; rebuilding times them to the speech.
          {layout.edited ? " They were edited, so Clipr will not replace them unless you confirm in the editor." : " Rebuild captions in the editor makes two-line screens from the transcript."}</p> : null}
        <div className="disclosures">
        {checkerReview && clip.candidate.editorialConcerns?.length ? <details className="concernDetails" data-editorial-concerns>
          <summary>{undecided ? "Why it needs review" : "Checker's notes"} <span>{clip.candidate.editorialConcerns.length}</span></summary>
          <ul className="concerns">{clip.candidate.editorialConcerns.map(concern => <li key={concern}>{concern}</li>)}</ul></details> : null}
        {/* Once the owner decides, the payoff warning becomes one of the checker's notes, as the concerns above do. */}
        {!owner && !checkerReview && clip.editorialCompleteness && clip.editorialCompleteness.status!=="payoff-included" ? undecided ?
          <p className="editorialWarning cardWarning"><TriangleAlert size={14} aria-hidden="true"/>{clip.editorialCompleteness.reason}</p> :
          <details className="concernDetails" data-editorial-completeness><summary>Checker&apos;s notes <span>1</span></summary>
            <ul className="concerns"><li>{clip.editorialCompleteness.reason}</li></ul></details> : null}
        {clip.exportLanguageStale ? <p className="hint" data-export-language-stale>Exported before the language was changed.
          Re-export to refresh its captions.</p> : null}
        {clip.exportLayoutStale ? <p className="hint" data-export-layout-stale>Exported before its layout was changed.
          The exported video is kept; export again to use the new layout.</p> : null}
        {checkerReview ? null : <CaptionReviewNotice review={clip.captionFidelity}/>}
        {hasDetails || checkerReview ? <details className="cardDetails"><summary>Details</summary>
          {checkerReview ? <CaptionReviewNotice review={clip.captionFidelity}/> : null}
          {checkerReview && clip.editorialCompleteness && clip.editorialCompleteness.status!=="payoff-included" ?
            <p>{clip.editorialCompleteness.reason}</p> : null}
          {!owner && clip.descriptionGrounding && !clip.descriptionGrounding.verified ?
            <p data-description-grounding={clip.descriptionGrounding.status}>{clip.descriptionGrounding.label}</p> : null}
          {clip.candidate.rationale ? <p>{clip.candidate.rationale}</p> : null}
          {Object.entries(clip.candidate.multimodalEvidence ?? {}).map(([key,value]) =>
            <p key={key}><strong>{{speech:"Speech",visual:"Picture",audioEvent:"Sound"}[key]}:</strong> {value}</p>)}
        </details> : null}
        </div>
        <div className="cardActions">
          <div className="actions">
            <button className="button" onClick={() => choosePreview(clip)}><CirclePlay size={15}/>Preview</button>
            <button className="button" onClick={() => choosePreview(clip,true)}><Pencil size={14}/>Edit</button>
            {clip.editorialRefinement ? <button className="button" onClick={() => {
              const timeline = clip.editorialRefinement?.timeline ?? clip.timeline;
              unsavedStart.current = timeline;
              choosePreview({...clip,timeline},true);
              setDraftDirty(true);
            }}>Review payoff edit</button> : null}
          </div>
          <div className="actions">
            {/* The current decision shows as the status tag; only the other decision and Undecide are offered. */}
            {(["approved","rejected"] as const).filter(decision => decision!==clip.decision).map(decision => <button
              className={decision==="approved" ? "button approve" : "button reject"} key={decision}
              disabled={working} onClick={() => void decide(clip,decision)}>
              {decision==="approved" ? <><Check size={15}/>Approve</> : <><X size={15}/>Reject</>}</button>)}
            {clip.decision==="approved" || clip.decision==="rejected" ? <button className="button" disabled={working}
              onClick={() => void decide(clip,"pending")}><Undo2 size={14}/>Undecide</button> : null}
            {clip.decision==="approved" && detail.hasSource ? <button className="primary" onClick={() => choosePreview(clip)}>
              <Download size={15}/> Export options</button> : null}
          </div>
        </div>
        {clip.decision==="rejected" ? <RejectionReasons clip={clip} busy={working}
          save={(reasons,note) => void act(() => request("clips/"+clip.id+"/feedback","PUT",{reasons,note}),"Reason saved")}/> : null}
      </div>
    </article>;
  }

  return <div className={editing ? "shell editingShell" : "shell"}>
    <a className="skipLink" href="#main-content">Skip to content</a>
    <aside className="sidebar" aria-label="Studio sidebar">
      <button className="brand" aria-label="Clipr projects" onClick={() => leaveEditor(() => navigate(null))}>
        <span><Scissors size={19}/></span><strong translate="no">Clipr</strong>
      </button>
      <nav aria-label="Studio">
        <button className="nav" aria-current={view==="projects" ? "page" : undefined} onClick={() => leaveEditor(() => navigate(null))}>
          <PanelsTopLeft size={18}/> Projects
        </button>
        <button className="nav" aria-current={view==="discover" ? "page" : undefined} onClick={() => leaveEditor(() => { navigate(null); setView("discover"); })}>
          <Compass size={18}/> Discover
        </button>
        <button className="nav" aria-current={view==="settings" ? "page" : undefined} onClick={() => leaveEditor(openUsage)}>
          <Settings size={18}/> Settings
        </button>
      </nav>
      <AppearanceSwitcher/>
      <p className="legalLinks"><a href="/terms">Terms</a> · <a href="/privacy">Privacy</a></p>
      <div className="local"><i data-ready={status?.worker.active===true}/><span>Local Studio<small>
        {status ? status.worker.active ? "Worker online" : "Worker offline" : "Connecting…"}
      </small></span></div>
    </aside>
    <main id="main-content" tabIndex={-1}>
      <header className="top">
        <nav className="breadcrumbs" aria-label="Breadcrumb">
          {selected ? <><button onClick={() => leaveEditor(() => navigate(null))}>Projects</button><ChevronRight size={14}/>
            {editing ? <><button className="crumbTitle" onClick={() => leaveEditor(() => setEditing(null))}>{detail?.title.replace(BRACKETED,"") || "Project"}</button>
              <ChevronRight size={14}/><strong>Editor</strong></> : publishing && detail ? <>
              <button className="crumbTitle" onClick={() => setPublishing(null)}>{detail.title.replace(BRACKETED,"") || "Project"}</button>
              <ChevronRight size={14}/><strong>Publishing</strong></> : <strong className="crumbTitle">{detail?.title.replace(BRACKETED,"") || "Project"}</strong>}</> :
            <strong>{view==="settings" ? "Settings" : view==="discover" ? "Discover" : "Projects"}</strong>}
        </nav>
        {editing ? <button className="button" onClick={() => leaveEditor(() => setEditing(null))}><ArrowLeft size={16}/> Back to clips</button> :
          publishing && detail ? <button className="button" data-publishing-back onClick={() => setPublishing(null)}><ArrowLeft size={16}/> Back to clips</button> :
          <button className="primary" onClick={() => { navigate(null); setStarterTitle(""); setAdding(true); }}><Plus size={17}/> New project</button>}
      </header>
      <div className={editing ? "content editingContent" : "content"}>
        {error ? <div role="alert" className="error"><span>{error}</span><button className="iconButton" aria-label="Dismiss error"
          onClick={() => setError("")}><X size={16}/></button></div> : null}
        {status && !status.worker.active ? <p className="notice">The local worker is offline. Analysis and exports will wait until Studio is started with <code>start.cmd</code>.</p> : null}
        {view==="settings" ? <section className="settings">
          <div className="sectionHead"><div><h1>Settings</h1><p className="hint">Services, storage and provider usage on this computer.</p></div>
            <button className="button" disabled={working} onClick={() => void act(async () => setUsage(await request("usage")))}>Refresh usage</button></div>
          <div className="settingsGrid">
            <div className="panel"><h2>Local services</h2>{status ? <dl className="metrics">
              <div><dt>Processing worker</dt><dd>{status.worker.active ? "Online" : "Offline"}</dd></div>
              <div><dt>Gemini routing</dt><dd>{status.gemini.state==="cooldown" ? "Requests paused" : status.gemini.ready ? "Configured · availability unverified" : "Needs setup"}</dd></div>
              <div><dt>Face detector</dt><dd data-face-detector>{status.faceDetector ? status.faceDetector.ready ? "Ready" : `Not set up · ${status.faceDetector.detail}` : "Unknown"}</dd></div>
              <div><dt>Experimental local AI</dt><dd>{status.localSelector?.ready ? "Ready" : status.localSelector?.configured ? "Configured · not ready" : "Not set up"}</dd></div>
              <div><dt>Local storage</dt><dd>{size(status.storage.usedBytes)} used · {size(status.storage.freeBytes)} free</dd></div>
            </dl> : <LoadingState label="Loading services"/>}{status && !status.gemini.ready ? <p className="hint">{status.gemini.detail}</p> : null}</div>
            <div className="panel"><h2>Analysis usage</h2>{usage ? <dl className="metrics">
              <div><dt>Daily YouTube allowance reserved</dt><dd>{clock(usage.youtubeSecondsReserved)} / {clock(usage.youtubeSecondsLimit)}</dd></div>
              <div><dt>Analysis cache hits</dt><dd>{usage.cacheHits}</dd></div>
              <div><dt>Provider retries</dt><dd>{usage.providerRetries}</dd></div>
              <div><dt>Job retries</dt><dd>{usage.jobRetries}</dd></div>
            </dl> : working ? <LoadingState label="Loading usage"/> : <p className="hint">Usage is unavailable. Try refreshing.</p>}</div>
            <div className="panel"><h2>Appearance</h2><AppearanceSwitcher labels/>
              <p className="hint">System follows this computer. The choice affects the Studio interface only, never exported video.</p></div>
            <div className="panel"><h2>Where work happens</h2><dl className="metrics">
              <div><dt>Fast offline, Smart offline, transcripts, editing, export</dt><dd><WhereBadge where="local"/></dd></div>
              <div><dt>Gemini-assisted: Analyse video</dt><dd><WhereBadge where="video"/></dd></div>
              <div><dt>Gemini-assisted: Highlights from transcript</dt><dd><WhereBadge where="transcript"/></dd></div></dl>
              <p className="hint">Gemini runs only after you confirm each request.</p></div>
            <DefaultLayoutSettings request={request} faceReady={status?.faceDetector?.ready}/>
            <BrandProfiles request={request}/>
            <YouTubeSettings/>
          </div>
          <SystemPanel/>
        </section> : view==="discover" && !selected ? <Discover onOpenProject={id => navigate(id)}
          onUseLocal={title => { navigate(null); setStarterUrl(""); setStarterTitle(title); setAdding(true); }}/> : !selected ? <>
          {adding ? <ProjectForm starterUrl={starterUrl} starterTitle={starterTitle} working={working} canAnalyse={status?.gemini.ready!==false} limits={status?.limits}
            onCreate={create} onCancel={() => setAdding(false)}/> :
            <section className="intro">
              <div><h1>Start a new edit</h1>
              <p>Turn a podcast or vlog into vertical highlights or a multi-cut story. Everything runs on this computer unless you choose Gemini.</p></div>
              <form className="urlbar" onSubmit={event => {
                event.preventDefault();
                setStarterUrl(String(new FormData(event.currentTarget).get("starter") ?? starterUrl)); setStarterTitle("");
                setAdding(true);
              }}>
                <Link2 size={20}/><input name="starter" placeholder="Paste a public YouTube URL" aria-label="Public YouTube URL"
                  value={starterUrl} onChange={event => setStarterUrl(event.target.value)} required type="url"/>
                <button className="primary" type="submit">Set up project <ArrowRight size={17}/></button>
              </form>
              <p className="introAlt">Have the video on this computer?
                <button className="linkButton" onClick={()=>{setStarterUrl("");setStarterTitle("");setAdding(true);}}>Use a local video</button></p>
            </section>}
          <section aria-labelledby="recent-projects">
            {(() => {
              const development = (project: Project) => BRACKETED.test(project.title);
              const query = projectQuery.trim().toLowerCase();
              const shown = projects.filter(project => (projectFilter==="all" || (projectFilter==="owner" ? !development(project) :
                  projectFilter==="development" ? development(project) : toDecide(project)>0)) &&
                (!query || project.title.toLowerCase().includes(query))).sort((a,b) => projectSort==="name" ?
                  a.title.replace(BRACKETED,"").localeCompare(b.title.replace(BRACKETED,""),undefined,{sensitivity:"base"}) :
                  projectSort==="review" ? toDecide(b)-toDecide(a) || (b.updated ?? b.created)-(a.updated ?? a.created) :
                  (b.updated ?? b.created)-(a.updated ?? a.created));
              const totalClips = projects.reduce((sum,project) => sum+project.clipCount,0);
              const waiting = projects.reduce((sum,project) => sum+toDecide(project),0);
              return <>
            <div className="sectionHead"><h2 id="recent-projects">Recent projects</h2>
              {projects.length ? <span data-project-total>{shown.length===projects.length ? "" : `${shown.length} of `}{projects.length} {projects.length===1 ? "project" : "projects"}
                {projects.length>=50 ? " (the 50 most recent)" : ""} · {totalClips} {totalClips===1 ? "clip" : "clips"} · {waiting} undecided</span> : null}</div>
            {projects.length ? <div className="projectTools" data-project-tools>
              <label className="projectSearch"><Search size={15} aria-hidden="true"/><input type="search" placeholder="Search projects" aria-label="Search projects"
                value={projectQuery} onChange={event => setProjectQuery(event.target.value)}/></label>
              <div className="reviewFilter" role="group" aria-label="Show projects">{PROJECT_FILTERS.map(([value,label]) =>
                <button key={value} type="button" className="filterChip" aria-pressed={projectFilter===value} data-project-filter={value}
                  onClick={() => setProjectFilter(value)}>{label}</button>)}</div>
              <label className="projectSort">Sort <select aria-label="Sort projects" value={projectSort} onChange={event => setProjectSort(event.target.value as ProjectSort)}>
                <option value="recent">Recently updated</option><option value="name">Name</option><option value="review">Clips to review</option></select></label>
            </div> : null}
            {projects.length && !shown.length ? <p className="hint" data-project-none>No projects match. <button className="linkButton" type="button"
              onClick={() => { setProjectQuery(""); setProjectFilter("all"); }}>Clear search and filters</button></p> : null}
            {shown.length ? <div className="projects">{shown.map(project =>
              <button className={development(project) ? "projectCard projectCardDev" : "projectCard"} key={project.id} onClick={() => navigate(project.id)}
                title={`Open ${project.title}`} data-development={development(project) || undefined}>
                <div className="projectPoster"><ProjectPoster project={project}/><span className="durationTag">{timestamp(project.duration)}</span>
                  {development(project) ? <span className="posterTag">{BRACKETED.exec(project.title)?.[1]}</span> : null}</div>
                <span className="projectInfo"><strong title={project.title}>{project.title.replace(BRACKETED,"")}</strong>
                  <span className="projectFacts">{languageNames[project.config?.language_choice ?? project.config?.language ?? ""] ?? "Language not set"}
                    {project.config?.content_category ? " · "+project.config.content_category.replaceAll("-"," ") : ""}
                    {" · "}{project.hasSource ? "Source on this computer" : project.hasSubtitles ? "Subtitles only" : "No local source"}</span>
                  <span className="projectFacts" data-project-counts>{project.clipCount} {project.clipCount===1 ? "clip" : "clips"}
                    {project.clipCounts?.undecided ? ` · ${project.clipCounts.undecided} undecided` : ""}
                    {project.clipCounts?.review ? ` · ${project.clipCounts.review} to review` : ""}
                    {project.clipCounts?.approved ? ` · ${project.clipCounts.approved} approved` : ""}
                    {project.clipCounts?.exported ? ` · ${project.clipCounts.exported} exported` : ""}</span>
                  {project.providerIssue ? <span className="projectFacts" data-provider-issue>{project.providerIssue.message}</span> : null}
                  {project.exportIssue ? <span className="projectFacts" data-export-issue>{project.exportIssue.message}</span> : null}
                  <span className="projectFooter"><StatusPill state={project.status?.state} stage={project.status?.stage}/>
                    <span title={projectDate.format((project.updated ?? project.created)*1000)}>Updated {shortDate.format((project.updated ?? project.created)*1000)}</span></span>
                </span>
              </button>)}</div> : projects.length ? null : loading ? <div className="projectSkeletons" role="status" aria-label="Loading projects">
                {[1,2,3].map(index => <div key={index}/>)}</div> :
              error ? <button className="button" onClick={() => void act(async () => {})}>Retry loading projects</button> :
                <EmptyState title="No projects yet">Paste a public YouTube URL to get started.</EmptyState>}
              </>; })()}
          </section>
        </> : !detail ? <div className="projectSkeleton" role="status" aria-label="Loading project">
          <div className="skeletonHead"><i/><div><b/><b/></div></div><div className="skeletonTabs"><b/><b/><b/></div>
          <div className="clipSkeletons">{[1,2,3].map(index => <div key={index}><i/><b/><b/></div>)}</div></div> : editing ? <>
          {"segments" in editing.timeline ?
            <StoryEditor key={editing.id+editing.revision} initial={editing.timeline} duration={detail.duration}
              source={source} existingCaptions={editing.generatedSegmentCaptions} mapStory={mapStory} placeCaptions={placeCaptions}
              review={editing.captionFidelity} warning={editing.editorialCompleteness?.reason} onDirty={() => setDraftDirty(true)}
              onClean={cleanDraft}
              rebuild={rebuildOption} planLayout={planLayout} savedLayout={savedLayout} onSave={saveTimeline} busy={working}
              faceReady={status?.faceDetector?.ready}/>
            : <HighlightEditor key={editing.id+editing.revision} initial={editing.timeline} generatedCaptions={editing.generatedCaptions}
              source={source} videoId={detail.video} review={editing.captionFidelity} warning={editing.editorialCompleteness?.reason}
              placeCaptions={placeCaptions} duration={detail.duration} busy={working} onDirty={() => setDraftDirty(true)}
              onClean={cleanDraft}
              faceReady={status?.faceDetector?.ready}
              rebuild={rebuildOption} planLayout={planLayout} savedLayout={savedLayout} onSave={saveTimeline} onStory={draft => act(async () => {
                const timeline = await mapStory(draft);
                unsavedStart.current = timeline;
                setDraftDirty(true);
                setEditing({...editing,timeline});
              })} onShots={draft=>act(async()=>{
                const timeline = await request<StoryTimeline>(`projects/${detail.id}/shot-framing`,"POST",draft);
                unsavedStart.current = timeline;
                setDraftDirty(true);
                setEditing({...editing,timeline});
              },"Shot framing ready to review")}/>}
        </> : publishing ? <PublishingPackage key={publishing} clipId={publishing} request={request}
          onClose={() => setPublishing(null)} onToast={setToast}/> : <>
          <div className="workHead">
            <div className="projectIdentity"><div className="projectPoster"><ProjectPoster project={detail}/></div>
              <div><div className="projectMeta"><span>{timestamp(detail.duration)} source</span><StatusPill state={detail.status?.state}
                stage={detail.status?.stage}/>{BRACKETED.test(detail.title) ? <span className="tag" data-development>{BRACKETED.exec(detail.title)?.[1]}</span> : null}
                {detail.sourceFile ? <span>Source on this computer</span> : null}
                {detail.language ? <span>{languageNames[detail.language.choice] ?? detail.language.names[detail.language.applied] ?? detail.language.applied}</span> : null}
                {detail.originalUrl ? <OriginalLink url={detail.originalUrl} onCopied={copied => setToast(copied ? "YouTube link copied" : "Copy failed: select the link and copy it")}/> :
                  detail.video.startsWith("local-") ? <button type="button" className="linkButton" data-add-original-url onClick={() => {
                    setProjectTab("source");
                    setTimeout(() => document.getElementById("original-url")?.focus(),50);
                  }}>Add YouTube link</button> : null}</div>
                <h1 title={detail.title}>{detail.title.replace(BRACKETED,"")}</h1></div></div>
            <div className="actions">
              <details className="menu"><summary className="iconButton" aria-label="Project actions" title="Project actions"><Ellipsis size={18}/></summary>
                <div onClick={event => { if ((event.target as HTMLElement).closest("button:not(.danger)")) event.currentTarget.closest("details")?.removeAttribute("open"); }}>
                  <button className="button" onClick={() => { setModesOpen(true); setProjectTab("clips"); }}><Sparkles size={15}/> Find clips…</button>
                  <button className="button danger" disabled={working} onClick={() => setConfirmation({
                  title:"Delete project?",description:"This permanently deletes the project and its local uploads and exports.",
                  action:"Delete project",danger:true,run:() => void act(async () => {
                    await request("projects/"+detail.id,"DELETE"); navigate(null);
                  },"Project deleted",false)})}><Trash2 size={15}/> Delete project</button></div></details>
            </div>
          </div>
          {detail.jobs.some(isActive) ? <div className="activeJobs" aria-label="Running jobs">{detail.jobs.filter(isActive).map(job =>
            <div className="activeJob" key={job.id}><strong>{jobName(job)}</strong>
              <JobProgress compact progress={job.progress} state={job.state} stage={job.stage}/>
              <button className="button" onClick={() => setProjectTab("activity")}>Details</button></div>)}</div> : null}
          {detail.language?.conflict ? <p className="notice callout" role="alert" data-language-conflict-banner>
            <strong>Check the spoken language</strong>
            <span>This project is set to {detail.language.names[detail.language.applied] ?? detail.language.applied}, but
              the evidence on file points to {detail.language.names[detail.language.detected ?? ""] ?? detail.language.detected}
              {detail.language.reasons.length ? ` (${detail.language.reasons.join("; ")})` : ""}. Transcripts, highlights and
              captions use the project's language. Nothing changes until you choose.</span>
            <button className="button" data-language-conflict-fix onClick={() => { setProjectTab("source"); focusLanguageControl(); }}>
              Change language</button></p> : null}
          {status && detail.duration>status.limits.nativeSeconds ? <p className="notice">
            {detail.hasSubtitles ? "Long-form transcript analysis will try the attached subtitles first." : localRecognitionEstimate(detail.duration)}
          </p> : null}
          {/* Gemini not being set up is stated in the Gemini-assisted card; a pause or outage is news, so it stays a callout. */}
          {status && !status.gemini.ready && status.gemini.state!=="configuration-error" ? <p className="notice callout" data-provider-callout><strong>{
            status.gemini.state==="cooldown" ? "Gemini paused" : "Gemini unavailable"}</strong>
            <span>{status.gemini.detail}</span></p> : null}
          {detail.providerIssue ? <p className="hint" data-provider-issue>{detail.providerIssue.message}
            {" "}See Processing for details.</p> : null}
          {detail.exportIssue ? <p className="hint" data-export-issue>{detail.exportIssue.message}
            {" "}See Processing for details.</p> : null}
          {status?.gemini.state==="cooldown" && status.gemini.retryAt ? <p className="hint">
            Cooldown until {new Date(status.gemini.retryAt*1000).toLocaleTimeString()}. This is a retry limit, not a recovery estimate.
          </p> : null}
          {findClips(detail)}
          <div className="projectTabs" role="group" aria-label="Project view">
            <button aria-pressed={projectTab==="clips"} onClick={() => setProjectTab("clips")}>Clips <span>{detail.clipCount}</span></button>
            <button aria-pressed={projectTab==="source"} onClick={() => setProjectTab("source")}>Source assets</button>
            <button aria-pressed={projectTab==="activity"} onClick={() => setProjectTab("activity")}><Activity size={15}/> Processing</button>
          </div>
          {projectTab==="clips" && detail.selectionSummary && detail.selectionSummary.shortfall>0 ?
            <p className="hint listNote" data-selection-summary>{detail.selectionSummary.sentence}. Gaps are not filled with guesses;
              mark missing moments yourself under Source assets.</p> : null}
          {projectTab==="source" ? <section className="panel assets">
            <h2>Source assets</h2>
            {source ? <SourcePlayback key={source} source={source} duration={detail.duration} working={working}
              file={detail.sourceFile ?? null} metadata={detail.sourceMetadata ?? null}
              origin={detail.jobs.find(job => job.kind==="source-download" && job.state==="completed") ? "Downloaded from YouTube" : "Attached from this computer"}
              onReveal={() => act(() => request(`projects/${detail.id}/source/reveal`,"POST"),"Shown in the file manager")}
              onMark={(title,start,end,kind) => act(async () => {
                await request(`projects/${detail.id}/${kind==="visual" ? "visual-clips" : "manual-clips"}`,"POST",{title,startSeconds:start,endSeconds:end});
                setProjectTab("clips");
              },kind==="visual" ? "Visual moment added" : "Manual clip created")}/> : <div className="sourceEmpty" data-source-empty>
                <Film size={22}/><div><strong>No local video yet</strong><p className="hint">Download the YouTube video below or attach
                a matching file to watch it here, mark moments and export.</p></div></div>}
            {detail.video.startsWith("local-") ? <OriginalUrlField key={detail.originalUrl ?? ""} value={detail.originalUrl ?? ""} working={working}
              onSave={url => act(() => request(`projects/${detail.id}/original-url`,"PUT",{url}),url ? "YouTube link saved" : "YouTube link removed")}/> : null}
            {!detail.video.startsWith("local-") ? <YouTubeDownload working={working} hasSource={detail.hasSource}
              currentHeight={detail.sourceMetadata?.height} partial={detail.partialDownload ?? null}
              busyElsewhere={detail.jobs.some(job => job.kind!=="source-download" && isActive(job))}
              job={detail.jobs.find(job => job.kind==="source-download")}
              onDownload={(height,rights,options) => act(() => request(`projects/${detail.id}/download`,"POST",{height,rights,...options}),
                options.replace ? "New download queued. The current source stays until it is complete." : "Source download queued")}
              onPause={job => act(() => request("jobs/"+job.id+"/cancel","POST"),"Pausing the download")}
              onResume={job => act(() => request("jobs/"+job.id+"/retry","POST"),"Download resumed")}
              onDiscard={() => act(() => request(`projects/${detail.id}/download`,"DELETE"),"Partial download discarded")}/> : null}
            {detail.language ? <LanguagePanel state={detail.language} working={working || detail.jobs.some(isActive)}
              onChange={choice => { rememberLanguage(choice); void act(() => request(`projects/${detail.id}/language`,"PUT",{choice}),"Language updated"); }}/> : null}
            <Asset project={detail} kind="source" onUpload={form => act(() => request("projects/"+detail.id+"/assets","POST",form),"Video attached")}/>
            <Asset project={detail} kind="subtitles" onUpload={form => act(() => request("projects/"+detail.id+"/assets","POST",form),"Subtitles attached")}/>
            <div className="actions">
              <button className="button" disabled={working || !!transcriptPending || !(detail.hasSource || detail.hasSubtitles)}
                onClick={() => {
                  void act(() => request(`projects/${detail.id}/transcript-highlights`,"POST",{consent:true,localOnly:true}),"Local transcript queued");
                  setProjectTab("activity");
                }}>Build local transcript</button>
              {detail.hasTranscript ? <a className="button" href={`/api/projects/${detail.id}/transcript`} download="transcript.json">Download transcript</a> : null}
            </div>
{!source ?             <form className="asset" aria-label="Create manual clip" onSubmit={event => {
              event.preventDefault();
              const form = new FormData(event.currentTarget);
              void act(async () => {
                await request(`projects/${detail.id}/manual-clips`,"POST",{title:String(form.get("title")),
                  startSeconds:parseTime(String(form.get("start"))),endSeconds:parseTime(String(form.get("end")))});
                setProjectTab("clips");
              },"Manual clip created");
            }}>
              <label>Manual clip title<input name="title" required maxLength={200} placeholder="My clip"/></label>
              <ManualTime name="start" label="Start (seconds or m:ss)" max={detail.duration}/>
              <ManualTime name="end" label="End (seconds or m:ss)" max={detail.duration}/>
              <p className="hint">Choose a 1–180 second range. No AI request or AI score. Attach the source to watch, mark moments from the player, preview and export.</p>
              <button className="button" disabled={working}>Create manual clip</button>
            </form> : null}
            <details><summary>Import an existing analysis</summary>
              <form className="asset" onSubmit={event => {
                event.preventDefault();
                const file = new FormData(event.currentTarget).get("report");
                if (file instanceof File) void act(async () => {
                  if (file.size>2_000_000) throw new Error("Analysis report exceeds 2 MB");
                  await request("projects/"+detail.id+"/candidates","POST",JSON.parse(await file.text()));
                  setProjectTab("clips");
                },"Candidates imported");
              }}><label>Saved analysis report<input name="report" type="file" accept=".json" required/></label>
                <button className="button" disabled={working}>Import candidates</button>
              </form></details>
            {detail.hasTranscript ? <details>
              <summary>Assemble a story from saved sentence roles</summary>
              <p className="hint">Use roles for this transcript revision. Clipr checks the spoken sequence and the project’s story budget locally.</p>
              <a className="button" href={`/api/projects/${detail.id}/narrative-rows`} download="transcript-rows.json">Download transcript rows</a>
              <form className="asset" onSubmit={event=>{
                event.preventDefault();
                const file = new FormData(event.currentTarget).get("roles");
                if (file instanceof File) void act(async()=>{
                  if (file.size>500_000) throw new Error("Sentence role file exceeds 500 KB.");
                  await request(`projects/${detail.id}/narrative`,"POST",JSON.parse(await file.text()));
                  setProjectTab("clips");
                },"Story assembled");
              }}><label>Saved sentence roles<input name="roles" type="file" accept=".json" required/></label>
                <button className="button" disabled={working}>Assemble story</button>
              </form>
            </details> : null}
          </section> : projectTab==="activity" ? <section className="panel jobs"><h2>Processing</h2>
            {detail.jobs.length ? detail.jobs.map(job => <div className="job" key={job.id} data-job-state={job.state}>
              <strong>{jobName(job)}{job.kind==="source-download" && job.height ? ` · ${job.height}p` : ""}
                {job.progress?.startedAt ? <time className="jobWhen" data-job-when dateTime={new Date(job.progress.startedAt*1000).toISOString()}>
                  {new Date(job.progress.startedAt*1000).toLocaleString(undefined,{month:"short",day:"numeric",hour:"numeric",minute:"2-digit"})}</time> : null}</strong>
              <StatusPill state={job.state} stage={job.stage}/>
              <div className="jobActions">
              {isActive(job) && job.state!=="cancelling" ? <button className="button" disabled={working}
                onClick={() => void act(() => request("jobs/"+job.id+"/cancel","POST"),job.kind==="source-download" ? "Pausing the download" : "Cancellation requested")}>
                {job.kind==="source-download" ? "Pause" : "Cancel"}</button> : null}
              {["cancelled","failed"].includes(job.state) ? <button className="button" disabled={working ||
                (job.kind==="analysis" && status?.gemini.ready===false || job.kind==="transcript-highlights" && !job.localOnly && !job.selector?.match(/^(local|deterministic|editorial|smart)$/) &&
                  (status?.gemini.transcriptReady ?? status?.gemini.ready)===false)}
                onClick={() => void act(() => request("jobs/"+job.id+"/retry","POST"),job.kind==="source-download" ? "Download resumed" : "Retry queued")}>
                {job.kind==="source-download" && detail.partialDownload ? "Resume" : "Retry"}</button> : null}
              {job.kind==="transcript-highlights" && job.state==="completed" && job.detail.includes("could not be read") ? <button className="button" disabled={working || !job.localOnly && !job.selector?.match(/^(local|deterministic|editorial|smart)$/) && (status?.gemini.transcriptReady ?? status?.gemini.ready)===false}
                onClick={() => void act(() => request("jobs/"+job.id+"/retry","POST",{failedParts:"retry"}),"Unread parts queued")}>Retry unread parts</button> : null}
              {job.kind==="transcript-highlights" && job.state==="failed" && job.detail.includes("Recognition failed") ? <button className="button" disabled={working}
                onClick={() => void act(() => request("jobs/"+job.id+"/retry","POST",{failedParts:"skip"}),"Continuing without the failed parts")}>Continue without failed parts</button> : null}
              </div>
              <JobProgress progress={job.progress} state={job.state} stage={job.stage}/>
              {job.detail && !MEASURED_DETAIL.test(job.detail) ? <p>{job.detail}</p> : null}
              {["cancelled","failed"].includes(job.state) && job.kind==="transcript-highlights" ? <p className="hint">Retry continues from the finished parts; nothing already read is sent again.</p> : null}
              {job.retryAt ? <p>Next eligible attempt <time dateTime={new Date(job.retryAt*1000).toISOString()}>
                {new Date(job.retryAt*1000).toLocaleString(undefined,{dateStyle:"medium",timeStyle:"short"})}</time></p> : null}
            </div>) : <EmptyState title="No processing history">Analysis and export jobs will appear here.</EmptyState>}
          </section> : <div className={preview ? "reviewGrid withPreview" : "reviewGrid"} data-review-grid>
            <section className="clipsList">
              <div className="sectionHead"><h2>Generated clips</h2>{analysisPending ? <button className="button"
                onClick={() => setProjectTab("activity")}>View processing <ChevronRight size={15}/></button> : null}</div>
              {detail.clips.length && groups ? (() => {
                const {toReview,recommended,approved,rejected,main} = groups;
                const walls = detail.clips.filter(clip => clip.captionLayout?.overTwoLines && !clip.captionLayout.edited && !clip.hasMedia);
                return <>
                <p className="clipCounts" data-clip-counts>
                  <span data-count="recommended">{recommended.length} recommended</span>
                  <span data-count="review">{toReview.length} need review</span>
                  <span data-count="approved">{approved.length} approved</span>
                  <span data-count="rejected">{rejected.length} rejected</span></p>
                <div className="reviewFilter" role="group" aria-label="Show clips" data-review-filter>
                  {REVIEW_FILTERS.map(([value,label]) => { const count = value==="all" ? detail.clips.length :
                    detail.clips.filter(clip => value==="pending" ? !isDecided(clip) : clip.decision===value).length;
                    return <button key={value} type="button" className="filterChip" aria-pressed={reviewFilter===value} data-filter={value}
                      onClick={() => setReviewFilter(value)}>{label} <span>{count}</span></button>; })}</div>
                {(() => {
                  const earlier = detail.clips.filter(clip => earlierVersion(clip) || DEVELOPMENT.test(detail.title ?? "") || DEVELOPMENT.test(clip.timeline.title));
                  // Decisions on earlier clips are history. They are not a measure of the engine now (UIX-032).
                  return earlier.length ? <p className="hint listNote" data-earlier-clips={earlier.length}>
                    {earlier.length===1 && detail.clips.length===1 ? "This clip was" : earlier.length===detail.clips.length ? `All ${earlier.length} clips were` :
                      `${earlier.length} of ${detail.clips.length} clips were`} made
                    by an earlier version of Clipr or during a development check. Decisions on them are history,
                    not how the current engine performs.</p> : null;
                })()}
                {walls.length ? <div className="captionWall" data-rebuild-old>
                  <span>{walls.length} {walls.length===1 ? "clip has" : "clips have"} old captions too long for one two-line screen.</span>
                  <button className="button" disabled={working} onClick={() => void act(async () => {
                    const result = await request(`projects/${detail.id}/captions/rebuild-old`,"POST") as {rebuilt:unknown[];skipped:unknown[]};
                    return result;
                  },"Old captions rebuilt as two-line screens")}>Rebuild old captions</button>
                  <small>Edited captions and exported clips are left alone. Decisions are kept.</small></div> : null}
                <ProjectLayoutBatch project={detail.id} request={request} act={act} disabled={working}
                  automaticClips={detail.clips.filter(clip => ("segments" in clip.timeline ? clip.timeline.segments : [clip.timeline])
                    .some(cut => cut.framing?.mode==="auto")).length}/>
                {filtered ? filtered.length ? <div className="cardList" data-filtered={reviewFilter}>{filtered.map(card)}</div> :
                  <p className="hint" data-filter-empty>No {reviewFilter==="pending" ? "undecided" : reviewFilter} clips. <button className="linkButton" type="button"
                    onClick={() => setReviewFilter("all")}>Show all clips</button></p> : <>
                <div className="cardList">{main.map(card)}</div>
                {toReview.length ? <section className="reviewSection" aria-labelledby="needs-review">
                  <div className="sectionHead"><h2 id="needs-review">Needs review <span>{toReview.length}</span></h2></div>
                  <p className="hint">Valid clips the local checker was unsure about. Nothing here is verified: watch each one before approving it.</p>
                  <div className="cardList">{toReview.map(card)}</div>
                </section> : null}
                {rejected.length ? <details className="decidedSection rejectedSection" data-rejected-clips>
                  <summary><h2>Rejected <span>{rejected.length}</span></h2><small>Kept, not deleted. Open to review or restore.</small></summary>
                  <div className="cardList">{rejected.map(card)}</div>
                </details> : null}</>}
              </>; })() : <EmptyState title={analysisPending ? "Finding clips" : "No clips yet"}>{analysisPending ?
                <>Clip suggestions appear here when the analysis finishes. <button className="linkButton" type="button" onClick={() => setProjectTab("activity")}>See its progress</button></> :
                detail.hasSource ? <>Use <strong>Find clips</strong> above, or mark a moment yourself while watching the video.{" "}
                  <button className="linkButton" type="button" onClick={() => setProjectTab("source")}>Open the video</button></> :
                <>Download the video or attach a matching file first; then find clips or mark moments yourself. Local work needs no Gemini.{" "}
                  <button className="linkButton" type="button" onClick={() => setProjectTab("source")}>Go to Source assets</button></>}</EmptyState>}
            </section>
            {preview ? <ExportPreview clip={preview} project={detail} source={source} savedLayout={savedLayout} rendering={!!renderPending} job={detail.jobs.find(job => job.kind==="render" && isActive(job))} wasExported={exportedIds.has(preview.id)}
              busy={working} close={() => setPreview(null)} position={previewIndex>=0 ? {index:previewIndex,total:reviewOrder.length} : null}
              onStep={offset => { const next = reviewOrder[previewIndex+offset]; if (next) showClip(next); }}
              onDecide={decision => reviewDecide(preview,decision)} onEdit={() => choosePreview(preview,true)}
              onPublishing={() => setPublishing(preview.id)}
              autoAdvance={autoAdvance} onAutoAdvance={changeAutoAdvance}
              reasons={preview.decision==="rejected" ? <RejectionReasons clip={preview} busy={working}
                save={(reasons,note) => void act(() => request("clips/"+preview.id+"/feedback","PUT",{reasons,note}),"Reason saved")}/> : null}
              onExport={() => {
                setConfirmation({title:exportedIds.has(preview.id) ? "Re-export this clip?" : "Export this clip?",
                  description:"Render the approved edit using the attached local video. Confirm that you have permission to export it."+
                    (detail.captions?.source==="none" && !hasOwnCaptions(preview.timeline) ? " "+detail.captions.note : ""),
                  action:"Render MP4",run:() => void act(() => request("clips/"+preview.id+"/render","POST",{consent:true}),"Export queued")});
              }}/> : null}
          </div>}
        </>}
      </div>
    </main>
    {confirmation ? <ConfirmDialog value={confirmation} dismiss={() => setConfirmation(null)}/> : null}
    {toast ? <div className="toast" role="status">{toast}</div> : null}
  </div>;
}


/** Details the progress bar already shows as a measurement (UIX-025, UIX-026). */
const MEASURED_DETAIL = /^(Downloaded|Rendered): [\d.]+ of [\d.]+ (MiB|s)$/;

type ReviewFilter = "all" | "pending" | "approved" | "rejected";
const REVIEW_FILTERS: [ReviewFilter,string][] = [["all","All"],["pending","Undecided"],["approved","Approved"],["rejected","Rejected"]];
const AUTO_ADVANCE_KEY = "clipr-review-auto-advance";

const REJECTION_REASONS: [string,string][] = [["poor-opening","Poor opening"],["poor-ending","Poor ending"],["missing-context","Missing context"],
  ["caption-issue","Caption issue"],["framing-issue","Framing issue"],["uninteresting","Uninteresting moment"],["other","Other"]];

/** Optional reasons for a rejection, kept apart from the clip (its edit and export do not change). */
function RejectionReasons({clip,busy,save}: {clip: Clip; busy: boolean; save: (reasons: string[], note: string) => void}) {
  const [reasons,setReasons] = useState<string[]>(clip.feedback?.reasons ?? []);
  const [note,setNote] = useState(clip.feedback?.note ?? "");
  useEffect(() => { setReasons(clip.feedback?.reasons ?? []); setNote(clip.feedback?.note ?? ""); },[clip.feedback]);
  const saved = JSON.stringify([clip.feedback?.reasons ?? [],clip.feedback?.note ?? ""])===JSON.stringify([reasons,note.trim()]);
  return <fieldset className="rejectionReasons" data-rejection-reasons>
    <legend>Why was it rejected? <small>Optional</small></legend>
    <div>{REJECTION_REASONS.map(([value,label]) => <label key={value} className="check">
      <input type="checkbox" checked={reasons.includes(value)} onChange={event => setReasons(event.target.checked ?
        REJECTION_REASONS.map(([v]) => v).filter(v => v===value || reasons.includes(v)) : reasons.filter(v => v!==value))}/> {label}</label>)}</div>
    {reasons.includes("other") || note ? <label>Note<input value={note} maxLength={300} onChange={event => setNote(event.target.value)}/></label> : null}
    <button className="button" type="button" disabled={busy || saved} onClick={() => save(reasons,note)}>{saved && clip.feedback ? "Saved" : "Save reason"}</button>
  </fieldset>;
}

function ExportPreview({clip,project,source,savedLayout,rendering,job,wasExported,busy,close,onExport,onPublishing,position,onStep,onDecide,onEdit,autoAdvance,onAutoAdvance,reasons}: {
  clip: Clip; project: Project; source?: string; savedLayout?: SavedLayout; rendering: boolean; job?: Job; wasExported: boolean; busy: boolean;
  close: () => void; onExport: () => void;
  /** PUB-003: open this clip's publishing package (text, thumbnail, files). Offered before an export too. */ onPublishing: () => void;
  /** Review from the preview (UIX-048): where the clip sits in the list, step to its neighbours, decide and edit. */
  position: {index: number; total: number} | null; onStep: (offset: number) => void;
  onDecide: (decision: "approved" | "rejected" | "pending") => void; onEdit: () => void;
  /** Fast review (UIX-050): move on after a decision; the optional rejection reasons for a rejected clip. */
  autoAdvance: boolean; onAutoAdvance: (on: boolean) => void; reasons: React.ReactNode;
}) {
  const [loaded,setLoaded] = useState<{version: string | null; width: number; height: number; seconds: number}>();
  const [failed,setFailed] = useState<string | null>();
  const [revealed,setRevealed] = useState("");
  const timeline = clip.timeline;
  // An Automatic layout saved when it was last calculated is shown while it matches the cuts (RFM-010); nothing is tracked here.
  const saved = useSavedLayout(clip.hasMedia || !source ? undefined : savedLayout,timeline);
  const metadata = loaded?.version===clip.mediaVersion ? loaded : undefined;
  const length = metadata?.seconds ?? clipDuration(timeline);
  const levelled = "segments" in timeline ? timeline.segments.map(segment => !!segment.normaliseAudio) : [!!timeline.normaliseAudio];
  const audioState = levelled.every(Boolean) ? "normalised" : levelled.some(Boolean) ? "mixed" : "original";
  const blocker = !source ? "Attach the matching local video under Source assets to export." :
    clip.decision!=="approved" ? "Approve the clip to enable export." :
    rendering ? "A video export is already in progress." : "";
  // UIX-058: the panel is tall; bring all of it into the window when it opens or moves to another clip.
  const panel = useRef<HTMLElement>(null);
  useEffect(() => { panel.current?.scrollIntoView({block:"nearest",behavior:"smooth"}); },[clip.id]);
  return <aside className="panel preview" aria-label="Clip preview" ref={panel}>
    <div className="sectionHead"><div><h2>{clip.hasMedia ? "Export preview" : "Clip preview"}</h2><p className="hint">{timeline.title}</p></div>
      <div className="previewNav">
        {position ? <span className="previewCount">{position.index+1} of {position.total}</span> : null}
        <button className="iconButton" aria-label="Previous clip" title="Previous clip (↑)" disabled={!position || position.index<=0}
          onClick={() => onStep(-1)}><ChevronUp size={17}/></button>
        <button className="iconButton" aria-label="Next clip" title="Next clip (↓)" disabled={!position || position.index>=position.total-1}
          onClick={() => onStep(1)}><ChevronDown size={17}/></button>
        <button className="iconButton" aria-label="Close preview" title="Close preview (Esc)" onClick={close}><X size={18}/></button></div></div>
    <div className="previewWell">
      {clip.hasMedia ? <video className="vertical" key={mediaUrl(clip)} src={mediaUrl(clip)} controls playsInline preload="metadata"
        onLoadedMetadata={event => {
          const video = event.currentTarget;
          setLoaded({version:clip.mediaVersion,width:video.videoWidth,height:video.videoHeight,seconds:video.duration});
        }} onError={() => setFailed(clip.mediaVersion)}/> :
        "segments" in timeline ? (source && timeline.mapping ?
          <StoryPlayback key={clip.id+clip.revision} source={source} mapping={timeline.mapping}
            segments={timeline.segments.map(segment => withPlan(segment,saved,segment.id))}/> :
          <EmptyState title="Local video required">Attach the matching file to play the story sequence.</EmptyState>) :
          source ? <HighlightPlayback source={source} timeline={withPlan(timeline,saved,"highlight")}/> :
            <iframe title="YouTube segment preview" allowFullScreen src={`https://www.youtube.com/embed/${project.video}?start=${Math.floor(timeline.startSeconds)}&end=${Math.ceil(timeline.endSeconds)}`}/>}
    </div>
    {clip.hasMedia && failed===clip.mediaVersion ? <p role="alert" className="error">The export could not be played. Download it to open it locally.</p> : null}
    <div className="reviewBar" role="group" aria-label="Decision">
      <StatusPill state={clip.decision}/>
      {clip.decision!=="approved" ? <button className="button approve" disabled={busy} aria-keyshortcuts="A" title="Approve (A)"
        onClick={() => onDecide("approved")}><Check size={15}/>Approve</button> : null}
      {clip.decision!=="rejected" ? <button className="button reject" disabled={busy} aria-keyshortcuts="R" title="Reject (R)"
        onClick={() => onDecide("rejected")}><X size={15}/>Reject</button> : null}
      {clip.decision==="approved" || clip.decision==="rejected" ? <button className="button" disabled={busy}
        onClick={() => onDecide("pending")}><Undo2 size={14}/>Undecide</button> : null}
      <button className="button" aria-keyshortcuts="E" title="Edit (E)" onClick={onEdit}><Pencil size={14}/>Edit</button>
      <label className="check autoAdvance" title="After Approve or Reject, open the next undecided clip"><input type="checkbox" data-auto-advance
        checked={autoAdvance} onChange={event => onAutoAdvance(event.target.checked)}/> Auto-advance</label>
    </div>
    <p className="clipFacts" data-preview-source>{sourceSpan(timeline)}</p>
    {clip.candidate.editorialConcerns?.length || (clip.editorialCompleteness && clip.editorialCompleteness.status!=="payoff-included") ?
      <details className="concernDetails" data-preview-notes><summary>Checker&apos;s notes <span>{(clip.candidate.editorialConcerns?.length ?? 0)+
        (clip.editorialCompleteness && clip.editorialCompleteness.status!=="payoff-included" ? 1 : 0)}</span></summary>
        <ul className="concerns">{clip.candidate.editorialConcerns?.map(concern => <li key={concern}>{concern}</li>)}
          {clip.editorialCompleteness && clip.editorialCompleteness.status!=="payoff-included" ? <li>{clip.editorialCompleteness.reason}</li> : null}</ul></details> : null}
    {reasons}
    <div className="exportMeta"><span>{clip.hasMedia ? "MP4" : "Planned MP4"}</span>
      {metadata ? <span>{metadata.width} × {metadata.height}</span> :
        !clip.hasMedia ? <span>{timeline.output?.width ?? 1080} × {timeline.output?.height ?? 1920}</span> : null}
      {length!==undefined && Number.isFinite(length) ? <span>{clock(length,true)}</span> : null}
      {rendering ? <StatusPill state="running" stage="rendering-media"/> : clip.hasMedia ? <StatusPill state="completed"/> : null}</div>
    {job ? <div data-export-progress><JobProgress compact progress={job.progress} state={job.state} stage={job.stage}/>
      {job.detail && !MEASURED_DETAIL.test(job.detail) ? <p className="hint">{job.detail}</p> : null}</div> : null}
    <div className="actions"><button className="primary" disabled={busy || !!blocker} onClick={onExport}>
      <Download size={16}/>{wasExported ? "Re-export MP4" : "Export MP4"}</button>
      {clip.hasMedia ? <a className="button" href={mediaUrl(clip)+"&download=1"} download>Download MP4</a> : null}
      {clip.hasMedia ? <button className="button" type="button" data-reveal-export onClick={() => {
        setRevealed(""); request(`clips/${clip.id}/media/reveal`,"POST").then(() => setRevealed("Shown in the file manager."),
          (failure: Error) => setRevealed(failure.message)); }}><FolderOpen size={15}/> Show in folder</button> : null}
      <button className="button" type="button" data-open-publishing title="Titles, description, hashtags, thumbnail and files for uploading this clip"
        onClick={onPublishing}><CloudUpload size={15}/> Publishing package</button></div>
    {revealed ? <p className="hint" role="status">{revealed}</p> : null}
    {clip.hasMedia ? <ExportFilename key={clip.id} clipId={clip.id} request={request}/> : null}
    {job && (job.state==="failed" || job.state==="cancelled") ? <p className="hint" data-export-outcome>{
      job.state==="failed" ? "This export failed." : "This export was cancelled."}{clip.hasMedia ? " The earlier MP4 is kept." : ""}</p> : null}
    {blocker || (wasExported && !clip.hasMedia) ?
      <p className="hint">{blocker || "Render a new MP4 to include the saved changes."}</p> : null}
    {project.captions?.source==="none" && !hasOwnCaptions(timeline) ? <p className="hint" data-caption-notice>{project.captions.note}</p> : null}
    <p className="hint" data-audio-notice={audioState}>{audioState==="normalised" ? "Export audio: normalised to -16 LUFS." :
      audioState==="mixed" ? "Export audio: normalised on some segments, source level on others." : "Export audio: original source level."}
      {clip.hasMedia ? "" : " The preview plays the source level."}</p>
    <p className="reviewKeys" aria-hidden="true"><kbd>↑</kbd><kbd>↓</kbd> clips · <kbd>A</kbd> approve · <kbd>R</kbd> reject · <kbd>E</kbd> edit · <kbd>Esc</kbd> close</p>
  </aside>;
}

function ProjectForm({ starterUrl, starterTitle = "", working, canAnalyse, limits, onCreate, onCancel }: {
  starterUrl: string; starterTitle?: string; working: boolean; canAnalyse: boolean;
  limits?: Status["limits"];
  onCreate: (form: FormData, duration: number, source: File | null, generate: boolean) => void; onCancel: () => void;
}) {
  const [url, setUrl] = useState(starterUrl);
  const [title, setTitle] = useState(starterTitle);
  const [titleEdited, setTitleEdited] = useState(!!starterTitle);
  const [metadata, setMetadata] = useState<Metadata | null>(null);
  const [lookup, setLookup] = useState("");
  const [duration, setDuration] = useState("");
  const [durationOrigin, setDurationOrigin] = useState("");
  const [source, setSource] = useState<File | null>(null);
  const [language,setLanguage] = useState("en");
  const [languageRemembered,setLanguageRemembered] = useState(false);
  useEffect(() => { const saved = rememberedLanguage(); if (saved) { setLanguage(saved); setLanguageRemembered(saved!=="en"); } },[]);
  const suggestion = metadata?.languageSuggestion;
  const chooseLanguage = (choice: string) => { setLanguage(choice); setLanguageRemembered(false); rememberLanguage(choice); };
  const [invalid, setInvalid] = useState("");
  const [playerSeconds, setPlayerSeconds] = useState<number | null>(null);
  const [fileSeconds, setFileSeconds] = useState<number | null>(null);
  const durationEdited = useRef(false);
  // A local copy must be the same edit as the YouTube upload. Players round, so allow two seconds.
  const mismatch = !!url && playerSeconds!==null && fileSeconds!==null && Math.abs(playerSeconds-fileSeconds)>2;

  useEffect(() => {
    if (!/^https:\/\/[^ ]+$/.test(url.trim())) return;
    const controller = new AbortController();
    const timer = setTimeout(() => {
      setLookup("Looking up the video…");
      request<Metadata>("youtube/metadata?url="+encodeURIComponent(url.trim()),"GET",undefined,controller.signal)
        .then((value) => { setMetadata(value); setLookup(""); })
        .catch((failure: Error) => { if (!controller.signal.aborted) { setMetadata(null); setLookup(failure.message); } });
    },350);
    return () => { clearTimeout(timer); controller.abort(); };
  }, [url]);

  // UIX-042: a video never downloaded here gets its suggestion from one metadata lookup, asked once per video after
  // the preflight. It is only shown as a suggestion; the chosen language is never changed by it.
  const languageAnswers = useRef(new Map<string,Metadata["languageSuggestion"]>());
  useEffect(() => {
    const id = metadata?.videoId;
    if (!id || metadata?.languageSuggestion) return;
    const apply = (found: Metadata["languageSuggestion"]) => {
      if (found) setMetadata(current => current?.videoId===id ? {...current,languageSuggestion:found} : current);
    };
    // Returning to an earlier URL reuses its answer; nothing is asked again.
    if (languageAnswers.current.has(id)) { apply(languageAnswers.current.get(id) ?? null); return; }
    let cancelled = false, retry: ReturnType<typeof setTimeout> | undefined;
    const ask = (again: boolean) => request<{videoId: string; languageSuggestion: Metadata["languageSuggestion"]; lookup?: string}>(
      "youtube/language?url="+encodeURIComponent("https://www.youtube.com/watch?v="+id))
      .then(found => {
        // Another request is looking this video (or another one) up: ask once more shortly, which reads its cache.
        if ((found.lookup==="pending" || found.lookup==="busy") && !again) { if (!cancelled) retry = setTimeout(() => void ask(true),5000); return; }
        languageAnswers.current.set(id,found.languageSuggestion ?? null);
        if (!cancelled) apply(found.languageSuggestion);
      })
      .catch(() => {});
    void ask(false);
    return () => { cancelled = true; if (retry) clearTimeout(retry); };
  }, [metadata]);

  // The embedded player reports the public duration without a key. Manual entry remains available.
  const videoId = metadata?.videoId;
  useEffect(() => {
    setPlayerSeconds(null);
    if (!videoId) return;
    const frame = document.createElement("iframe");
    frame.src = "https://www.youtube.com/embed/"+videoId+"?enablejsapi=1&origin="+encodeURIComponent(location.origin);
    frame.style.cssText = "position:absolute;width:320px;height:180px;left:-9999px;top:0;border:0";
    frame.setAttribute("aria-hidden","true");
    frame.tabIndex = -1;
    const listen = () => frame.contentWindow?.postMessage(JSON.stringify({event:"listening",id:"clipr",channel:"widget"}),"https://www.youtube.com");
    function receive(event: MessageEvent) {
      if (event.origin!=="https://www.youtube.com" || event.source!==frame.contentWindow || typeof event.data!=="string") return;
      try {
        const seconds = JSON.parse(event.data)?.info?.duration;
        if (typeof seconds==="number" && seconds>0) {
          setPlayerSeconds(seconds);
          if (!durationEdited.current) {
            setDuration(String(seconds));
            setDurationOrigin("Read from the YouTube player");
          }
        }
      } catch { /* Unrelated player message. */ }
    }
    frame.addEventListener("load",listen);
    window.addEventListener("message",receive);
    document.body.appendChild(frame);
    const retry = setInterval(listen,1000);
    const stop = setTimeout(() => clearInterval(retry),8000);
    return () => { clearInterval(retry); clearTimeout(stop); window.removeEventListener("message",receive); frame.remove(); };
  }, [videoId]);

  function measure(file: File | null) {
    setSource(file);
    setFileSeconds(null);
    if (!file) return;
    const probe = document.createElement("video");
    const address = URL.createObjectURL(file);
    probe.preload = "metadata";
    probe.onloadedmetadata = () => {
      if (Number.isFinite(probe.duration) && probe.duration>0) {
        const measured = Math.round(probe.duration*1000)/1000;
        setFileSeconds(measured);
        if (playerSeconds===null || Math.abs(playerSeconds-measured)<=2) {
          durationEdited.current = true;
          setDuration(String(measured));
          setDurationOrigin("Measured from the local video");
        }
      }
      URL.revokeObjectURL(address);
    };
    probe.onerror = () => {
      setDurationOrigin("This browser could not read the file's duration. Enter it manually.");
      URL.revokeObjectURL(address);
    };
    probe.src = address;
  }

  const shownTitle = titleEdited ? title : metadata?.title ?? "";
  return <form className="panel config" onSubmit={(event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const seconds = parseDuration(duration);
    const ceiling = language==="en" ? limits?.englishSeconds : limits?.otherSeconds;
    if (!ceiling) { setInvalid("Studio is still loading its source limits."); return; }
    if (!(seconds>0 && seconds<=ceiling && (!source || seconds<=(limits?.mediaSeconds ?? ceiling)))) {
      setInvalid(`Enter a duration within the ${Math.min(ceiling,source ? limits?.mediaSeconds ?? ceiling : ceiling)/60}-minute limit.`); return;
    }
    if (!url.trim() && !source) { setInvalid("Choose an authorised local source or enter a YouTube URL."); return; }
    if (mismatch) { setInvalid("Choose a local video that matches the YouTube upload, or remove the file to continue without one."); return; }
    setInvalid("");
    const submitter = (event.nativeEvent as SubmitEvent).submitter;
    onCreate(new FormData(event.currentTarget),seconds,source,submitter?.getAttribute("value")==="generate");
  }}>
    <div className="sectionHead"><div><h1>New project</h1><p className="hint">Creating a project runs nothing and sends nothing. You choose how to find clips afterwards.</p></div>
      <button type="button" className="iconButton" aria-label="Close project setup" onClick={onCancel}><X size={19}/></button></div>
    <fieldset className="formSection"><legend>Source</legend><div className="formGrid">
      <label className="wide">Public YouTube URL (optional for local sources)<input name="url" type="url" value={url} placeholder="https://youtu.be/…" onChange={(event) => setUrl(event.target.value)}/>
        {metadata ? <small className="hint">{metadata.title} · {metadata.author}</small> : lookup ? <small className="hint">{lookup}</small> : null}</label>
      <label className="wide">Matching local video (optional, needed for export)
        <input type="file" accept=".mp4,.mov" onChange={(event) => measure(event.target.files?.[0] ?? null)}/>
        <small className="hint">Attach a copy you are allowed to edit, or create the YouTube project and download an authorised copy under Source assets.</small></label>
      {mismatch ? <p role="alert" className="error wide">This file runs {timestamp(fileSeconds ?? 0)} but the YouTube video runs {timestamp(playerSeconds ?? 0)}.
        It is a different edit, so suggested cuts would land on the wrong moments. Choose a matching copy.</p> : null}
      {source ? <label className="check wide"><input type="checkbox" required/> I have permission to use this file</label> : null}
      <label>Project name<input name="title" placeholder="Uses the YouTube title" maxLength={150} value={shownTitle}
        onChange={(event) => { setTitleEdited(true); setTitle(event.target.value); }}/></label>
      <label>Source duration (seconds or m:ss)<input name="duration" inputMode="decimal" required placeholder="e.g. 1:56" value={duration}
        onChange={(event) => { durationEdited.current = true; setDuration(event.target.value); setDurationOrigin(""); }}/>
        {durationOrigin ? <small className="hint">{durationOrigin}</small> : null}</label>
      {limits && language==="en" && parseDuration(duration)>limits.nativeSeconds && parseDuration(duration)<=limits.englishSeconds
        ? <p className="hint wide">{localRecognitionEstimate(parseDuration(duration))}</p> : null}
    </div></fieldset>
    <fieldset className="formSection"><legend>Language</legend>
      <label className="languageField">Spoken language<select name="language" value={language} onChange={event=>chooseLanguage(event.target.value)} data-language-choice>
        <option value="en">English</option><option value="ml">Malayalam</option><option value="hi">Hindi</option>
        <option value="mixed">Mixed (Malayalam and English)</option><option value="auto">Auto (from YouTube metadata and speech)</option></select>
        <small className="hint">{language==="auto" ? "Studio decides from caption metadata and local speech detection, never the title, and asks you when unsure."
          : language==="mixed" ? "Recognised with the experimental Malayalam backend when installed. English words are often missed."
          : "Used for transcripts, captions and highlights. You can correct it later without downloading the source again."}
          {languageRemembered ? " Starts on your last chosen language." : ""}</small>
        {suggestion && suggestion.language!==language ? <small className="hint" data-language-suggestion={suggestion.language}>
          Suggested: {suggestion.name}, from {suggestion.source}: {suggestion.reasons.join("; ")}. The title is not used.{" "}
          <button type="button" className="button" data-language-suggestion-apply onClick={() => chooseLanguage(suggestion.language)}>
            Use {suggestion.name}</button></small> : null}</label>
    </fieldset>
    <fieldset className="formSection"><legend>Edit</legend><div className="formGrid">
      <fieldset className="wide outputOptions"><legend>Output</legend>
        {[["auto","Auto","Let Clipr choose"],["highlight","Highlight","One continuous cut"],["story","Story","A sequence of cuts"]].map(
          ([id,name,description]) => <label key={id}><input type="radio" name="output_mode" value={id} defaultChecked={id==="auto"}/>
            <span><strong>{name}</strong><small>{description}</small></span></label>)}</fieldset>
      <label>Preferred duration (seconds)<input name="target_duration" type="number" min="1" max="180" step="any" placeholder="Automatic"/></label>
      <label>Content category<select name="content_category"><option value="">Detect automatically</option>
        {categories.map(category => <option key={category} value={category}>{category.replaceAll("-"," ")}</option>)}
      </select></label>
      <label>Pacing<select name="pacing"><option value="auto">Auto</option><option value="natural">Natural</option>
        <option value="cinematic">Cinematic</option><option value="fast-paced">Fast-paced</option>
        <option value="educational">Educational</option><option value="minimal">Minimal</option></select></label>
      <label>Caption template<select name="caption">{styles.map(([id,name]) => <option key={id} value={id}>{name}</option>)}</select></label>
      <label>Export audio<select name="audio" defaultValue="normalised"><option value="normalised">Normalised loudness (recommended)</option>
        <option value="original">Original source level</option></select>
        <small className="hint">Sets each new clip. Change it per clip under Audio in the editor.</small></label>
      <label className="wide">Editorial instructions<textarea name="instructions" placeholder="Describe the moments or angle you want (optional)" maxLength={2000}/></label>
    </div></fieldset>
    <details className="formDisclosure"><summary>Advanced analysis settings</summary><div className="formGrid">
        <label>Analysis mode<select name="mode"><option value="auto">Automatic</option><option value="transcript">Transcript-first</option><option value="hybrid">Hybrid</option><option value="visual-first">Visual-first</option><option value="audio-visual">Audio and visual</option></select></label>
      <label>Story budget<select name="story_budget"><option value="60">60 seconds</option><option value="90">90 seconds (opt-in)</option></select></label>
      <label>Requested clips<input name="count" type="number" min="1" max="10" defaultValue="5"/></label>
      <label>Minimum clip duration<input name="minimum" type="number" min="1" max="180" defaultValue="15"/></label>
      <label>Maximum clip duration<input name="maximum" type="number" min="1" max="180" defaultValue="60"/></label>
      </div></details>
    {invalid ? <p role="alert" className="error">{invalid}</p> : null}
    <div className="formActions">
      <div className="actions"><button className="primary" disabled={working}>Create project <ArrowRight size={16}/></button>
        <button className="button" data-create-analyse disabled={working || !canAnalyse || !url.trim() || !limits || parseDuration(duration)>limits.nativeSeconds}
          value="generate" title="Creates the project, then asks before sending the public video to Google Gemini"><CloudUpload size={15}/> Create &amp; analyse with Gemini</button>
        <button type="button" className="button" onClick={onCancel}>Cancel</button></div>
      <p className="hint">Create project keeps everything on this computer. Create &amp; analyse sends the public video to Google Gemini after you confirm.
        {canAnalyse ? "" : " Gemini is not set up, so only Create project is available."}</p>
    </div>
  </form>;
}

function SourcePlayback({source,duration,working,file,metadata,origin,onReveal,onMark}: {source: string; duration: number; working: boolean;
  file: {name: string; bytes: number} | null; metadata: {width?: number; height?: number} | null; origin: string;
  onReveal: () => Promise<void>; onMark: (title: string,start: number,end: number,kind: "visual" | "captioned") => Promise<void>}) {
  const player = useRef<HTMLVideoElement>(null);
  const [mark,setMark] = useState<{start: string; end: string; title: string}>({start:"",end:"",title:""});
  const [kind,setKind] = useState<"visual" | "captioned">("visual");
  const [now,setNow] = useState(0);
  const [size,setSize] = useState<{width: number; height: number; length: number} | null>(null);
  const here = () => String(Math.round((player.current?.currentTime ?? 0)*1000)/1000);
  const asNumber = (seconds: number | null) => seconds===null ? "" : String(seconds);
  useEffect(() => {
    const video = player.current;
    if (video && !video.getAttribute("src")) video.setAttribute("src",source);
    return () => {
      // Leaving the tab or project releases playback and the local media connection.
      if (video) { video.pause(); video.removeAttribute("src"); video.load(); }
    };
  },[source]);
  const width = metadata?.width ?? size?.width, height = metadata?.height ?? size?.height;
  const start = Number(mark.start), end = Number(mark.end);
  const span = mark.start!=="" && mark.end!=="" && end>start ? end-start : null;
  return <section className="sourcePlayback" aria-label="Full video playback">
    <div className="sectionHead"><h3>Full video</h3>
      <button className="button" type="button" onClick={() => void onReveal()} disabled={working} data-reveal-source>
        <FolderOpen size={15}/> Show file</button></div>
    <div className="sourceLayout">
    <video ref={player} src={source} controls playsInline preload="metadata" aria-label="Full source video"
      onTimeUpdate={event => setNow(event.currentTarget.currentTime)}
      onLoadedMetadata={event => setSize({width:event.currentTarget.videoWidth,height:event.currentTarget.videoHeight,length:event.currentTarget.duration})}/>
    <div className="sourceSide">
    <dl className="sourceFacts" data-source-facts>
      <div><dt>Position</dt><dd data-source-position>{clock(now)} / {clock(size && Number.isFinite(size.length) ? size.length : duration)}</dd></div>
      <div><dt>Resolution</dt><dd>{width && height ? `${width} × ${height}` : "Reading…"}</dd></div>
      <div><dt>File size</dt><dd>{file ? megabytes(file.bytes) : "Unknown"}</dd></div>
      <div><dt>Status</dt><dd>{origin}</dd></div>
    </dl>
    <form className="markMoment" aria-label="Mark a visual moment" data-visual-moment onSubmit={event => {
      event.preventDefault();
      void onMark(mark.title.trim(),start,end,kind).then(() => setMark({start:"",end:"",title:""}));
    }}>
      <h3>Mark a moment</h3>
      <div className="markRow">
        <div className="markPoint"><label>Start (s)<TimeInput required max={duration} value={mark.start==="" ? null : Number(mark.start)}
          onChange={seconds => setMark(old => ({...old,start:asNumber(seconds)}))}/></label>
          <button className="button" type="button" data-mark-start onClick={() => setMark({...mark,start:here()})}>Start here</button></div>
        <div className="markPoint"><label>End (s)<TimeInput required max={duration} value={mark.end==="" ? null : Number(mark.end)}
          onChange={seconds => setMark(old => ({...old,end:asNumber(seconds)}))}/></label>
          <button className="button" type="button" data-mark-end onClick={() => setMark({...mark,end:here()})}>End here</button></div>
        <label className="markTitle">Title<input value={mark.title} required maxLength={200} placeholder="Milk boils over"
          onChange={event => setMark({...mark,title:event.target.value})}/></label>
      </div>
      <fieldset className="markKind" data-mark-kind><legend>Create as</legend>
        <label className="check"><input type="radio" name="markKind" value="visual" checked={kind==="visual"} onChange={() => setKind("visual")}/>
          Visual moment</label>
        <label className="check"><input type="radio" name="markKind" value="captioned" checked={kind==="captioned"} onChange={() => setKind("captioned")}/>
          Clip with captions</label></fieldset>
      <div className="actions"><button className="primary" disabled={working}>{kind==="visual" ? "Add visual moment" : "Create clip"}</button>
        <span className="hint">{span!==null ? `${clock(start,true)}–${clock(end,true)} · ${span.toFixed(1)} s. ` : ""}{kind==="visual" ?
          "Captions start off and the original sound is kept." : "Captions come from the transcript or subtitles when there are any. 1–180 s."} Marked
          by you: no AI request and no score.</span></div>
    </form>
    </div></div>
  </section>;
}

const RESOLUTIONS: [number, string][] = [[480,"480p · smallest, fastest to process"],[720,"720p · balanced"],[1080,"1080p · best picture"]];

/** Download, pause, resume and download again (SRC-006, SRC-007). A stopped transfer keeps its bytes on this computer;
 *  Resume continues them. Downloading again replaces the attached copy only once the new one is complete and checked. */
function YouTubeDownload({working,hasSource,currentHeight,partial,busyElsewhere,job,onDownload,onPause,onResume,onDiscard}: {working: boolean;
  hasSource: boolean; currentHeight?: number; partial: NonNullable<Project["partialDownload"]> | null; busyElsewhere: boolean; job?: Job;
  onDownload: (height: number,rights: boolean,options: {replace?: boolean; fresh?: boolean}) => Promise<void>;
  onPause: (job: Job) => Promise<void>; onResume: (job: Job) => Promise<void>; onDiscard: () => Promise<void>}) {
  const [rights,setRights] = useState(false);
  // 480p is the intended working resolution for a first copy; a second download is usually for a sharper picture.
  const [height,setHeight] = useState(hasSource ? 1080 : 480);
  const active = job && isActive(job) ? job : undefined;
  const stopped = job && (job.state==="failed" || job.state==="cancelled") ? job : undefined;
  const share = partial?.totalBytes ? Math.min(100,Math.round(partial.bytes/partial.totalBytes*100)) : null;
  const form = (replace: boolean) => <form className="downloadForm" onSubmit={event => {event.preventDefault(); void onDownload(height,rights,{replace});}}>
    <fieldset className="resolutionChoice" data-download-resolution><legend>Resolution</legend>
      {RESOLUTIONS.map(([value,label]) => <label key={value} className={height===value ? "on" : ""}>
        <input type="radio" name="downloadHeight" value={value} checked={height===value} onChange={() => setHeight(value)}/>
        <strong>{label.split(" · ")[0]}</strong><span>{label.split(" · ")[1]}</span></label>)}</fieldset>
    <label className="check"><input type="checkbox" checked={rights} onChange={event=>setRights(event.target.checked)}/>
      I have permission to download and edit this video</label>
    <div className="actions"><button className="primary" data-download-start disabled={working || !rights || (replace && busyElsewhere)}>
      <Download size={15}/>{replace ? `Download again at ${height}p` : `Download ${height}p`}</button>
      {replace && busyElsewhere ? <span className="hint">Wait for this project&apos;s running work to finish first.</span> : null}</div>
  </form>;
  return <section className="downloadCard" data-download-card data-download-state={active ? "active" : partial ? "paused" : hasSource ? "attached" : "idle"}>
    {active ? <>
      <div className="sectionHead"><div><h3>{active.replaces ? "Downloading a new copy" : "Downloading from YouTube"}{active.height ? ` · ${active.height}p` : ""}</h3>
        <p className="hint">{active.state==="queued" ? "Waiting for the worker." : active.state==="cancelling" ? "Pausing…" :
          active.replaces ? "The current source stays in place until this one is complete." : "You can leave this page; the download carries on."}</p></div>
        <button className="button" data-download-pause disabled={working || active.state==="cancelling"} onClick={() => void onPause(active)}>
          <Pause size={15}/>Pause</button></div>
      <JobProgress progress={active.progress} state={active.state} stage={active.stage}/>
      {active.detail && !MEASURED_DETAIL.test(active.detail) ? <p className="hint">{active.detail}</p> : null}
    </> : partial ? <>
      <div className="sectionHead"><div><h3>Download paused · {partial.height}p</h3>
        <p className="hint" data-download-kept>{megabytes(partial.bytes)}{partial.totalBytes ? ` of ${megabytes(partial.totalBytes)}` : ""} kept on this computer.
          Resume continues from there; nothing is downloaded twice.</p></div></div>
      {share!==null ? <div className="keptBar" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={share}
        aria-label="Downloaded so far"><span style={{width:share+"%"}}/><b>{share}%</b></div> : null}
      {stopped?.state==="failed" && stopped.detail ? <p className="notice" role="status">{stopped.detail}</p> : null}
      {!stopped ? <label className="check"><input type="checkbox" checked={rights} onChange={event=>setRights(event.target.checked)}/>
        I have permission to download and edit this video</label> : null}
      <div className="actions">
        {stopped ? <button className="primary" data-download-resume disabled={working} onClick={() => void onResume(stopped)}><Play size={15}/>Resume download</button> :
          <button className="primary" data-download-resume disabled={working || !rights} onClick={() => void onDownload(partial.height,rights,{replace:hasSource})}>
            <Play size={15}/>Resume download</button>}
        <button className="button" disabled={working || (!stopped && !rights)} data-download-restart
          onClick={() => void onDownload(partial.height,true,{replace:hasSource,fresh:true})} title="Throw away the kept part and download from the beginning">
          <RotateCcw size={14}/>Start over</button>
        <button className="button" disabled={working} data-download-discard onClick={() => void onDiscard()}><Trash2 size={14}/>Discard</button></div>
    </> : hasSource ? <details className="redownload" data-redownload>
      <summary><RefreshCw size={15}/><span><strong>Download again from YouTube</strong>
        <small>{currentHeight ? `The attached copy is ${currentHeight}p. ` : ""}Get a sharper or smaller one without losing your clips.</small></span></summary>
      {stopped?.state==="failed" && stopped.detail ? <p className="notice" role="status">Last attempt: {stopped.detail}</p> : null}
      <p className="hint">The copy you have stays in place until the new one is complete and checked, then it is replaced.
        Clips, edits and transcripts are kept. MP4s exported earlier keep their old picture until you export them again.</p>
      {form(true)}
    </details> : <>
      <div className="sectionHead"><div><h3>Download from YouTube</h3>
        <p className="hint">Saves this project&apos;s public video on this computer for editing. No AI analysis starts.
          A download that stops can be resumed. Private, protected and live videos are not supported.</p></div></div>
      {stopped?.state==="failed" && stopped.detail ? <p className="notice" role="status">Last attempt: {stopped.detail}</p> : null}
      {form(false)}
    </>}
  </section>;
}

function Asset({ project, kind, onUpload }: { project: Project; kind: "source" | "subtitles"; onUpload: (data: FormData) => Promise<void> }) {
  const attached = kind==="source" ? project.hasSource : project.hasSubtitles;
  return <form className="asset" onSubmit={(event) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    form.set("kind",kind);
    void onUpload(form);
  }}>
    <h3>{kind==="source" ? "Video file from this computer" : "Subtitle file"}{attached ? <span className="tag">Attached</span> : null}</h3>
    <label><span className="srOnly">{kind==="source" ? "Matching local video" : "Permitted subtitles"}</span>
      <input name="file" type="file" required accept={kind==="source" ? ".mp4,.mov" : ".srt,.vtt"}/>
      <small className="hint">{kind==="source" ? (attached ? "Attaching another file replaces the current one. MP4 or MOV, the same length as the project." :
        "MP4 or MOV, the same length as the project.") : "SRT or VTT. Used for captions and highlights instead of local recognition."}</small></label>
    <label className="check"><input type="checkbox" name="rights" value="true" required/> I have permission to use this file</label>
    <button className="button"><CloudUpload size={15}/>{attached ? "Replace" : "Attach"}</button>
  </form>;
}

/** A seconds-or-m:ss field for a plain form: the typed text is submitted and read with parseTime. */
function ManualTime({name, label, max}: {name: string; label: string; max: number}) {
  const [value,setValue] = useState<number | null>(null);
  return <label>{label}<TimeInput name={name} required max={max} value={value} onChange={setValue}/></label>;
}
