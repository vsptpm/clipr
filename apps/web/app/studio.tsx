"use client";

import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { Activity, ArrowLeft, ArrowRight, ChevronRight, CirclePlay, Download, Film, FolderOpen,
  PanelsTopLeft, Link2, Plus, Scissors, Settings, Trash2, X } from "lucide-react";
import { StoryEditor, StoryPlayback, type StoryTimeline } from "./story-editor";
import { useSavedLayout, withPlan, type LayoutPlan, type SavedLayout } from "./editor-tools";
import { CaptionReviewNotice, type CaptionPlacement, type Cue, type CaptionReview } from "./caption-review";
import { AppearanceSwitcher, clock, ConfirmDialog, EmptyState, JobProgress, LoadingState, megabytes, StatusPill,
  type Confirmation, type Progress } from "./studio-ui";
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
};
type LanguageState = {
  choice: string; selected: string; applied: string; detected: string | null; status: string; evidenceStatus?: string;
  mixed: boolean; conflict?: boolean; legacy: boolean; reasons: string[]; names: Record<string,string>;
  recognition: { backend: string | null; experimental: boolean; available: boolean; reason: string };
  /** Which languages smart offline is offered for, from the API's own list (UIX-040), and why not when refused. */
  smartOffline?: { languages: string[]; offered: boolean; reason: string | null };
};
type Job = { id: string; kind: string; state: string; stage: string; detail: string; retryAt?: number; localOnly?: boolean;
  selector?: string | null; progress?: Progress };
type Project = {
  id: string; title: string; video: string; duration: number; clipCount: number; created: number;
  hasSource: boolean; hasSubtitles: boolean; clips: Clip[]; jobs: Job[];
  hasTranscript?: boolean; externalAnalysisAllowed?: boolean;
  captions?: { source: string; note: string; backend?: string; experimental?: boolean };
  language?: LanguageState;
  selectionSummary?: { requested: number; nominated: number; rejected: number; shown: number; shortfall: number; sentence: string } | null;
  status: { state: string; stage: string } | null;
  /** A failed optional Gemini run on a project that still has its clips. Not the project's status. */
  providerIssue?: { kind: string; message: string } | null;
  config?: { language?: string; language_choice?: string; content_category?: string | null; output_mode?: string };
  clipCounts?: { review: number; approved: number; exported: number }; updated?: number; activeJob?: boolean;
  sourceFile?: { name: string; bytes: number } | null;
  sourceMetadata?: { width?: number; height?: number; duration?: number } | null;
};
type Status = {
  gemini: { ready: boolean; transcriptReady?: boolean; detail: string; state?: string; retryAt?: number }; worker: { active: boolean };
  localSelector?: { configured: boolean; ready: boolean; model?: string; detail: string };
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
    throw new Error(typeof result.detail === "string" ? result.detail : "Check the submitted fields and try again.");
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

function parseDuration(text: string) {
  const parts = text.trim().split(":").map((part) => part.trim()==="" ? NaN : Number(part));
  if (!parts.length || parts.length>3 || parts.some((n) => !Number.isFinite(n) || n<0)) return NaN;
  return parts.reduce((total,n) => total*60+n,0);
}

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
const INTERNAL = /^\[Internal evaluation\]\s*/;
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
  job.kind==="transcript-highlights" ? (job.localOnly ? "Build local transcript" : job.selector==="local" ? "Highlights with local AI" :
    job.selector==="deterministic" ? "Rule-based highlights" : job.selector==="editorial" ? "Local editorial highlights" :
    job.selector==="smart" ? "Smart offline highlights" : "Highlights from transcript") : "Analyse source";

function ClipPoster({clip,fallback}: {clip: Clip; fallback: React.ReactNode}) {
  const [failed,setFailed] = useState(false);
  const cut = "segments" in clip.timeline ? clip.timeline.segments[0] : clip.timeline;
  return failed || !cut ? <>{fallback}</> : <img src={`/api/clips/${clip.id}/poster?at=${cut.startSeconds}`} alt="" width={320} height={180}
    loading="lazy" onError={() => setFailed(true)}/>;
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

export default function Studio() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
  const [detail, setDetail] = useState<Project | null>(null);
  const [error, setError] = useState("");
  const [working, setWorking] = useState(false);
  const [buildClips, setBuildClips] = useState(false);
  const [starterUrl, setStarterUrl] = useState("");
  const [adding, setAdding] = useState(false);
  const [editing, setEditing] = useState<Clip | null>(null);
  const [draftDirty,setDraftDirty] = useState(false);
  const [previewId, setPreview] = useState<string | null>(null);
  const [exportedIds,setExportedIds] = useState<Set<string>>(() => new Set());
  const [view,setView] = useState<"projects"|"settings">("projects");
  const [projectTab,setProjectTab] = useState<"clips"|"source"|"activity">("clips");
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
  const planLayout = useCallback((timeline: object) =>
    request<{plans: Record<string,LayoutPlan>; elapsedSeconds: number}>("projects/"+projectId+"/layout-plan","POST",timeline),[projectId]);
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
      description:"Clipr will send the public video to the configured Gemini project.",run});
    else run();
  }

  function navigate(id: string | null) {
    setSelected(id);
    setDetail(null);
    setPreview(null);
    setEditing(null);
    setDraftDirty(false);
    setAdding(false);
    setView("projects");
    setProjectTab("clips");
    setError("");
  }

  function openUsage() {
    navigate(null);
    setView("settings");
    void act(async () => setUsage(await request("usage")));
  }

  function choosePreview(clip: Clip, edit = false) {
    setPreview(clip.id);
    setEditing(edit ? clip : null);
  }

  function askAnalysis(project: Project) {
    setConfirmation({title:"Analyse this video?",description:"Clipr will send the public video or permitted captions to the configured Gemini project.",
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
    return <article className={`panel candidate ${previewId===clip.id ? "candidateSelected" : ""}`} key={clip.id} data-review={review || undefined}>
      <button className="candidateMedia" aria-label={`${length!==undefined ? clock(length,true)+" " : ""}Preview ${clip.timeline.title}`} onClick={() => choosePreview(clip)}>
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
          <p className="editorialWarning">{clip.editorialCompleteness.reason}</p> :
          <details className="concernDetails" data-editorial-completeness><summary>Checker&apos;s notes <span>1</span></summary>
            <ul className="concerns"><li>{clip.editorialCompleteness.reason}</li></ul></details> : null}
        {clip.exportLanguageStale ? <p className="hint" data-export-language-stale>Exported before the language was changed.
          Re-export to refresh its captions.</p> : null}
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
            <button className="button" onClick={() => choosePreview(clip)}>Preview</button>
            <button className="button" onClick={() => choosePreview(clip,true)}>Edit</button>
            {clip.editorialRefinement ? <button className="button" onClick={() => {
              choosePreview({...clip,timeline:clip.editorialRefinement?.timeline ?? clip.timeline},true);
              setDraftDirty(true);
            }}>Review payoff edit</button> : null}
          </div>
          <div className="actions">
            {/* The current decision shows as the status tag; only the other decision and Undecide are offered. */}
            {["approved","rejected"].filter(decision => decision!==clip.decision).map(decision => <button className="button" key={decision}
              disabled={working} onClick={() => void act(() => request("clips/"+clip.id,"PATCH",
                {revision:clip.revision,timeline:clip.timeline,decision}),decision==="approved" ? "Clip approved" : "Clip rejected")}>
              {decision==="approved" ? "Approve" : "Reject"}</button>)}
            {clip.decision==="approved" || clip.decision==="rejected" ? <button className="button" disabled={working}
              onClick={() => void act(() => request("clips/"+clip.id,"PATCH",{revision:clip.revision,timeline:clip.timeline,decision:"pending"}),
                "Decision cleared")}>Undecide</button> : null}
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
        <button className="nav" aria-current={view==="settings" ? "page" : undefined} onClick={() => leaveEditor(openUsage)}>
          <Settings size={18}/> Settings
        </button>
      </nav>
      <AppearanceSwitcher/>
      <div className="local"><i data-ready={status?.worker.active===true}/><span>Local Studio<small>
        {status ? status.worker.active ? "Worker online" : "Worker offline" : "Connecting…"}
      </small></span></div>
    </aside>
    <main id="main-content" tabIndex={-1}>
      <header className="top">
        <nav className="breadcrumbs" aria-label="Breadcrumb">
          {selected ? <><button onClick={() => leaveEditor(() => navigate(null))}>Projects</button><ChevronRight size={14}/>
            {editing ? <><button className="crumbTitle" onClick={() => leaveEditor(() => setEditing(null))}>{detail?.title.replace(INTERNAL,"") || "Project"}</button>
              <ChevronRight size={14}/><strong>Editor</strong></> : <strong className="crumbTitle">{detail?.title.replace(INTERNAL,"") || "Project"}</strong>}</> :
            <strong>{view==="settings" ? "Settings" : "Projects"}</strong>}
        </nav>
        {editing ? <button className="button" onClick={() => leaveEditor(() => setEditing(null))}><ArrowLeft size={16}/> Back to clips</button> :
          <button className="primary" onClick={() => { navigate(null); setAdding(true); }}><Plus size={17}/> New project</button>}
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
          </div>
        </section> : !selected ? <>
          {adding ? <ProjectForm starterUrl={starterUrl} working={working} canAnalyse={status?.gemini.ready!==false} limits={status?.limits}
            onCreate={create} onCancel={() => setAdding(false)}/> :
            <section className="intro">
              <h1>Start a new edit</h1>
              <p>Turn a podcast or YouTube video into vertical highlights or a multi-cut story.</p>
              <form className="urlbar" onSubmit={event => {
                event.preventDefault();
                setStarterUrl(String(new FormData(event.currentTarget).get("starter") ?? starterUrl));
                setAdding(true);
              }}>
                <Link2 size={20}/><input name="starter" placeholder="Paste a public YouTube URL" aria-label="Public YouTube URL"
                  value={starterUrl} onChange={event => setStarterUrl(event.target.value)} required type="url"/>
                <button className="primary" type="submit">Set up project <ArrowRight size={17}/></button>
              </form>
              <p className="introAlt">Have the video on this computer?
                <button className="button" onClick={()=>{setStarterUrl("");setAdding(true);}}>Use a local podcast</button></p>
            </section>}
          <section aria-labelledby="recent-projects">
            <div className="sectionHead"><h2 id="recent-projects">Recent projects</h2>
              {projects.length ? <span>{projects.length} {projects.length===1 ? "project" : "projects"}</span> : null}</div>
            {projects.length ? <div className="projects">{projects.map(project =>
              <button className="projectCard" key={project.id} onClick={() => navigate(project.id)} title={`Open ${project.title}`}>
                <div className="projectPoster"><ProjectPoster project={project}/><span className="durationTag">{timestamp(project.duration)}</span>
                  {INTERNAL.test(project.title) ? <span className="posterTag">Internal evaluation</span> : null}</div>
                <span className="projectInfo"><strong title={project.title}>{project.title.replace(INTERNAL,"")}</strong>
                  <span className="projectFacts">{languageNames[project.config?.language_choice ?? project.config?.language ?? ""] ?? "Language not set"}
                    {project.config?.content_category ? " · "+project.config.content_category.replaceAll("-"," ") : ""}
                    {" · "}{project.hasSource ? "Source on this computer" : project.hasSubtitles ? "Subtitles only" : "No local source"}</span>
                  <span className="projectFacts" data-project-counts>{project.clipCount} {project.clipCount===1 ? "clip" : "clips"}
                    {project.clipCounts?.review ? ` · ${project.clipCounts.review} to review` : ""}
                    {project.clipCounts?.approved ? ` · ${project.clipCounts.approved} approved` : ""}
                    {project.clipCounts?.exported ? ` · ${project.clipCounts.exported} exported` : ""}</span>
                  {project.providerIssue ? <span className="projectFacts" data-provider-issue>{project.providerIssue.message}</span> : null}
                  <span className="projectFooter"><StatusPill state={project.status?.state} stage={project.status?.stage}/>
                    <span title={projectDate.format((project.updated ?? project.created)*1000)}>Updated {shortDate.format((project.updated ?? project.created)*1000)}</span></span>
                </span>
              </button>)}</div> : loading ? <div className="projectSkeletons" role="status" aria-label="Loading projects">
                {[1,2,3].map(index => <div key={index}/>)}</div> :
              error ? <button className="button" onClick={() => void act(async () => {})}>Retry loading projects</button> :
                <EmptyState title="No projects yet">Paste a public YouTube URL to get started.</EmptyState>}
          </section>
        </> : !detail ? <div className="projectSkeleton" role="status" aria-label="Loading project">
          <div className="skeletonHead"><i/><div><b/><b/></div></div><div className="skeletonTabs"><b/><b/><b/></div>
          <div className="clipSkeletons">{[1,2,3].map(index => <div key={index}><i/><b/><b/></div>)}</div></div> : editing ? <>
          {"segments" in editing.timeline ?
            <StoryEditor key={editing.id+editing.revision} initial={editing.timeline} duration={detail.duration}
              source={source} existingCaptions={editing.generatedSegmentCaptions} mapStory={mapStory} placeCaptions={placeCaptions}
              review={editing.captionFidelity} warning={editing.editorialCompleteness?.reason} onDirty={() => setDraftDirty(true)}
              rebuild={rebuildOption} planLayout={planLayout} savedLayout={savedLayout} onSave={saveTimeline} busy={working}/>
            : <HighlightEditor key={editing.id+editing.revision} initial={editing.timeline} generatedCaptions={editing.generatedCaptions}
              source={source} videoId={detail.video} review={editing.captionFidelity} warning={editing.editorialCompleteness?.reason}
              placeCaptions={placeCaptions} duration={detail.duration} busy={working} onDirty={() => setDraftDirty(true)}
              rebuild={rebuildOption} planLayout={planLayout} savedLayout={savedLayout} onSave={saveTimeline} onStory={draft => act(async () => {
                const timeline = await mapStory(draft);
                setDraftDirty(true);
                setEditing({...editing,timeline});
              })} onShots={draft=>act(async()=>{
                const timeline = await request<StoryTimeline>(`projects/${detail.id}/shot-framing`,"POST",draft);
                setDraftDirty(true);
                setEditing({...editing,timeline});
              },"Shot framing ready to review")}/>}
        </> : <>
          <div className="workHead">
            <div className="projectIdentity"><div className="projectPoster"><ProjectPoster project={detail}/></div>
              <div><div className="projectMeta"><span>{timestamp(detail.duration)} source</span><StatusPill state={detail.status?.state}
                stage={detail.status?.stage}/>{INTERNAL.test(detail.title) ? <span className="tag">Internal evaluation</span> : null}
                {detail.sourceFile ? <span>Source on this computer</span> : null}</div>
                <h1 title={detail.title}>{detail.title.replace(INTERNAL,"")}</h1></div></div>
            <div className="actions">
              <div className="analyseGroup">
              {detail.externalAnalysisAllowed===false ? <span className="hint">Local evaluation only</span> :
                transcriptOnly ? <button className="primary" disabled={working || !!transcriptPending || !(detail.hasSource || detail.hasSubtitles)}
                onClick={()=>askTranscriptHighlights(detail)}><Scissors size={15}/>{transcriptPending ? "Transcript highlights in progress" : "Highlights from transcript"}</button> :
                <button className="primary" disabled={working || !!analysisPending || status?.gemini.ready===false}
                  onClick={() => askAnalysis(detail)}><CirclePlay size={17}/>{analysisLabel}</button>}
              <label className="check" data-build-clips title="The chosen moments are built into complete clips or stories on this computer. Moments that cannot become valid clips are left out; uncertain ones are listed for your review.">
                <input type="checkbox" checked={buildClips} onChange={event => setBuildClips(event.target.checked)}/> Build complete clips locally</label>
              </div>
              <details className="menu"><summary className="iconButton" aria-label="Project actions" title="Project actions">···</summary>
                <div onClick={event => { if ((event.target as HTMLElement).closest("button:not(.danger)")) event.currentTarget.closest("details")?.removeAttribute("open"); }}>{!transcriptOnly && detail.externalAnalysisAllowed!==false ? <button className="button" disabled={working || !!transcriptPending || (status?.gemini.transcriptReady ?? status?.gemini.ready)===false || !(detail.hasSource || detail.hasSubtitles)}
                  title={detail.hasSource || detail.hasSubtitles ? "Opt-in: whole-source transcript, then highlights chosen from it" :
                    "Attach the local video or a subtitle file first"}
                  onClick={() => askTranscriptHighlights(detail)}><Scissors size={15}/> {transcriptPending ? "Transcript highlights in progress" : "Highlights from transcript"}</button> : null}
                  {status?.localSelector?.ready ? <button className="button" data-local-highlights
                    disabled={working || !!transcriptPending || !(detail.hasSource || detail.hasSubtitles) || !localLanguageOk(detail)}
                    title={localLanguageOk(detail) ? "Experimental: a language model on this computer chooses highlights from the local transcript. Nothing is sent anywhere." :
                      "The local highlight model is approved for English transcripts only. Change the spoken language if this video is in English."}
                    onClick={() => askLocalHighlights(detail)}><Scissors size={15}/> Highlights with local AI (experimental)</button> : null}
                  <button className="button" data-rule-highlights disabled={working || !!transcriptPending || !(detail.hasSource || detail.hasSubtitles)}
                    title="Works offline in every language: rule-based picks from the local transcript, checked by no model"
                    onClick={() => askRuleHighlights(detail)}><Scissors size={15}/> Highlights without AI (offline)</button>
                  <button className="button" data-smart-highlights disabled={working || !!transcriptPending || !(detail.hasSource || detail.hasSubtitles) || !smartLanguageOk(detail)}
                    title={smartLanguageOk(detail) ? "Opt-in, offline, no model: both rule pickers combined, clip edges tidied, only finished, self-contained clips suggested" :
                      detail.language?.smartOffline?.reason ?? "Smart offline is not offered for this project's spoken language. Change it under Source assets › Change language."}
                    onClick={() => askSmartHighlights(detail)}><Scissors size={15}/> Smart offline highlights (opt-in)</button>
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
          {status && !status.gemini.ready ? <p className="notice callout" data-provider-callout><strong>{
            status.gemini.state==="cooldown" ? "Gemini paused" : status.gemini.state==="configuration-error" ? "Gemini not set up" : "Gemini unavailable"}</strong>
            <span>{status.gemini.detail}</span></p> : null}
          {detail.providerIssue ? <p className="hint" data-provider-issue>{detail.providerIssue.message}
            {" "}See Processing for details.</p> : null}
          {status?.gemini.state==="cooldown" && status.gemini.retryAt ? <p className="hint">
            Cooldown until {new Date(status.gemini.retryAt*1000).toLocaleTimeString()}. This is a retry limit, not a recovery estimate.
          </p> : null}
          <div className="projectTabs" role="group" aria-label="Project view">
            <button aria-pressed={projectTab==="clips"} onClick={() => setProjectTab("clips")}>Clips <span>{detail.clipCount}</span></button>
            <button aria-pressed={projectTab==="source"} onClick={() => setProjectTab("source")}>Source assets</button>
            <button aria-pressed={projectTab==="activity"} onClick={() => setProjectTab("activity")}><Activity size={15}/> Processing</button>
          </div>
          {projectTab==="clips" && detail.selectionSummary && detail.selectionSummary.shortfall>0 ?
            <p className="hint" data-selection-summary>{detail.selectionSummary.sentence}. Clipr does not fill the gap with
              moments it cannot establish; create manual clips for anything missing.</p> : null}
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
            {!detail.hasSource && !detail.video.startsWith("local-") ? <YouTubeDownload working={working}
              job={detail.jobs.find(job => job.kind==="source-download" && isActive(job))}
              onDownload={(height,rights) => act(() => request(`projects/${detail.id}/download`,"POST",{height,rights}),"Source download queued")}/> : null}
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
                  startSeconds:Number(form.get("start")),endSeconds:Number(form.get("end"))});
                setProjectTab("clips");
              },"Manual clip created");
            }}>
              <label>Manual clip title<input name="title" required maxLength={200} placeholder="My clip"/></label>
              <label>Start in seconds<input name="start" type="number" min="0" max={detail.duration} step="0.001" required/></label>
              <label>End in seconds<input name="end" type="number" min="0.001" max={detail.duration} step="0.001" required/></label>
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
              <strong>{jobName(job)}</strong>
              <StatusPill state={job.state} stage={job.stage}/>
              <div className="jobActions">
              {isActive(job) && job.state!=="cancelling" ? <button className="button" disabled={working}
                onClick={() => void act(() => request("jobs/"+job.id+"/cancel","POST"),"Cancellation requested")}>Cancel</button> : null}
              {["cancelled","failed"].includes(job.state) ? <button className="button" disabled={working ||
                (job.kind==="analysis" && status?.gemini.ready===false || job.kind==="transcript-highlights" && !job.localOnly && !job.selector?.match(/^(local|deterministic|editorial|smart)$/) &&
                  (status?.gemini.transcriptReady ?? status?.gemini.ready)===false)}
                onClick={() => void act(() => request("jobs/"+job.id+"/retry","POST"),"Retry queued")}>Retry</button> : null}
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
          </section> : <div className={preview ? "reviewGrid withPreview" : "reviewGrid"}>
            <section className="clipsList">
              <div className="sectionHead"><h2>Generated clips</h2>{analysisPending ? <button className="button"
                onClick={() => setProjectTab("activity")}>View processing <ChevronRight size={15}/></button> : null}</div>
              {detail.clips.length ? (() => {
                const decided = (clip: Clip) => clip.decision==="approved" || clip.decision==="rejected";
                const toReview = detail.clips.filter(clip => !decided(clip) && clip.candidate.editorialStatus==="review");
                const recommended = detail.clips.filter(clip => !decided(clip) && clip.candidate.editorialStatus!=="review");
                const approved = detail.clips.filter(clip => clip.decision==="approved");
                const rejected = detail.clips.filter(clip => clip.decision==="rejected");
                // Approved clips keep their place in the main list, so a card does not jump away when it is approved.
                const main = detail.clips.filter(clip => clip.decision==="approved" || (!decided(clip) && clip.candidate.editorialStatus!=="review"));
                const walls = detail.clips.filter(clip => clip.captionLayout?.overTwoLines && !clip.captionLayout.edited && !clip.hasMedia);
                return <>
                <p className="clipCounts" data-clip-counts>
                  <span data-count="recommended">{recommended.length} recommended</span>
                  <span data-count="review">{toReview.length} need review</span>
                  <span data-count="approved">{approved.length} approved</span>
                  <span data-count="rejected">{rejected.length} rejected</span></p>
                {(() => {
                  const earlier = detail.clips.filter(clip => earlierVersion(clip) || DEVELOPMENT.test(detail.title ?? "") || DEVELOPMENT.test(clip.timeline.title));
                  // Decisions on earlier clips are history. They are not a measure of the engine now (UIX-032).
                  return earlier.length ? <p className="hint" data-earlier-clips={earlier.length}>
                    {earlier.length===detail.clips.length ? `All ${earlier.length} clips` : `${earlier.length} of ${detail.clips.length} clips`} were made
                    by an earlier version of Clipr or during a development check. Their approvals and rejections describe that work,
                    not how the current engine performs. Clips you make now are marked New.</p> : null;
                })()}
                {walls.length ? <div className="captionWall" data-rebuild-old>
                  <span>{walls.length} {walls.length===1 ? "clip has" : "clips have"} old captions too long for one two-line screen.</span>
                  <button className="button" disabled={working} onClick={() => void act(async () => {
                    const result = await request(`projects/${detail.id}/captions/rebuild-old`,"POST") as {rebuilt:unknown[];skipped:unknown[]};
                    return result;
                  },"Old captions rebuilt as two-line screens")}>Rebuild old captions</button>
                  <small>Edited captions and exported clips are left alone. Decisions are kept.</small></div> : null}
                {main.map(card)}
                {toReview.length ? <section className="reviewSection" aria-labelledby="needs-review">
                  <div className="sectionHead"><h2 id="needs-review">Needs review <span>{toReview.length}</span></h2></div>
                  <p className="hint">Valid clips the local checker was unsure about. Nothing here is verified: watch each one before approving it.</p>
                  {toReview.map(card)}
                </section> : null}
                {rejected.length ? <details className="decidedSection rejectedSection" data-rejected-clips>
                  <summary><h2>Rejected <span>{rejected.length}</span></h2><small>Kept, not deleted. Open to review or restore.</small></summary>
                  {rejected.map(card)}
                </details> : null}
              </>; })() : <EmptyState title={analysisPending ? "Finding clips" : "No clips yet"}>{analysisPending ?
                <>Clip suggestions appear here when the analysis finishes. <button className="linkButton" type="button" onClick={() => setProjectTab("activity")}>See its progress</button></> :
                detail.hasSource ? <>Use <strong>Analyse</strong> above, or mark a moment yourself while watching the video.{" "}
                  <button className="linkButton" type="button" onClick={() => setProjectTab("source")}>Open the video</button></> :
                <>Download the video or attach a matching file first; then analyse it or mark moments yourself. Local work needs no Gemini.{" "}
                  <button className="linkButton" type="button" onClick={() => setProjectTab("source")}>Go to Source assets</button></>}</EmptyState>}
            </section>
            {preview ? <ExportPreview clip={preview} project={detail} source={source} savedLayout={savedLayout} rendering={!!renderPending} job={detail.jobs.find(job => job.kind==="render" && isActive(job))} wasExported={exportedIds.has(preview.id)}
              busy={working} close={() => setPreview(null)} onExport={() => {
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

function ExportPreview({clip,project,source,savedLayout,rendering,job,wasExported,busy,close,onExport}: {
  clip: Clip; project: Project; source?: string; savedLayout?: SavedLayout; rendering: boolean; job?: Job; wasExported: boolean; busy: boolean;
  close: () => void; onExport: () => void;
}) {
  const [loaded,setLoaded] = useState<{version: string | null; width: number; height: number; seconds: number}>();
  const [failed,setFailed] = useState<string | null>();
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
  return <aside className="panel preview" aria-label="Clip preview">
    <div className="sectionHead"><div><h2>{clip.hasMedia ? "Export preview" : "Clip preview"}</h2><p className="hint">{timeline.title}</p></div>
      <button className="iconButton" aria-label="Close preview" title="Close preview" onClick={close}><X size={18}/></button></div>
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
    <div className="exportMeta"><span>{clip.hasMedia ? "MP4" : "Planned MP4"}</span>
      {metadata ? <span>{metadata.width} × {metadata.height}</span> :
        !clip.hasMedia ? <span>{timeline.output?.width ?? 1080} × {timeline.output?.height ?? 1920}</span> : null}
      {length!==undefined && Number.isFinite(length) ? <span>{clock(length,true)}</span> : null}
      {rendering ? <StatusPill state="running" stage="rendering-media"/> : clip.hasMedia ? <StatusPill state="completed"/> : null}</div>
    {job ? <div data-export-progress><JobProgress compact progress={job.progress} state={job.state} stage={job.stage}/>
      {job.detail && !MEASURED_DETAIL.test(job.detail) ? <p className="hint">{job.detail}</p> : null}</div> : null}
    <div className="actions"><button className="primary" disabled={busy || !!blocker} onClick={onExport}>
      <Download size={16}/>{wasExported ? "Re-export MP4" : "Export MP4"}</button>
      {clip.hasMedia ? <a className="button" href={mediaUrl(clip)} download>Download MP4</a> : null}</div>
    {blocker || (wasExported && !clip.hasMedia) ?
      <p className="hint">{blocker || "Render a new MP4 to include the saved changes."}</p> : null}
    {project.captions?.source==="none" && !hasOwnCaptions(timeline) ? <p className="hint" data-caption-notice>{project.captions.note}</p> : null}
    <p className="hint" data-audio-notice={audioState}>{audioState==="normalised" ? "Export audio: normalised to -16 LUFS." :
      audioState==="mixed" ? "Export audio: normalised on some segments, source level on others." : "Export audio: original source level."}
      {clip.hasMedia ? "" : " The preview plays the source level."}</p>
  </aside>;
}

function ProjectForm({ starterUrl, working, canAnalyse, limits, onCreate, onCancel }: {
  starterUrl: string; working: boolean; canAnalyse: boolean;
  limits?: Status["limits"];
  onCreate: (form: FormData, duration: number, source: File | null, generate: boolean) => void; onCancel: () => void;
}) {
  const [url, setUrl] = useState(starterUrl);
  const [title, setTitle] = useState("");
  const [titleEdited, setTitleEdited] = useState(false);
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
    <div className="sectionHead"><div><h1>New project</h1><p className="hint">Choose the source and the kind of edit you want.</p></div>
      <button type="button" className="iconButton" aria-label="Close project setup" onClick={onCancel}><X size={19}/></button></div>
    <div className="formGrid">
      <label className="wide">Public YouTube URL (optional for local sources)<input name="url" type="url" value={url} onChange={(event) => setUrl(event.target.value)}/>
        {metadata ? <small className="hint">{metadata.title} · {metadata.author}</small> : lookup ? <small className="hint">{lookup}</small> : null}</label>
      <label>Project name<input name="title" placeholder="Uses the YouTube title" maxLength={150} value={shownTitle}
        onChange={(event) => { setTitleEdited(true); setTitle(event.target.value); }}/></label>
      <label>Source duration (seconds or m:ss)<input name="duration" inputMode="decimal" required placeholder="e.g. 1:56" value={duration}
        onChange={(event) => { durationEdited.current = true; setDuration(event.target.value); setDurationOrigin(""); }}/>
        {durationOrigin ? <small className="hint">{durationOrigin}</small> : null}</label>
      {limits && language==="en" && parseDuration(duration)>limits.nativeSeconds && parseDuration(duration)<=limits.englishSeconds
        ? <p className="hint wide">{localRecognitionEstimate(parseDuration(duration))}</p> : null}
      <label>Spoken language<select name="language" value={language} onChange={event=>chooseLanguage(event.target.value)} data-language-choice>
        <option value="en">English</option><option value="ml">Malayalam</option><option value="hi">Hindi</option>
        <option value="mixed">Mixed (Malayalam and English)</option><option value="auto">Auto (from YouTube metadata and speech)</option></select>
        <small className="hint">{language==="auto" ? "Studio decides from caption metadata and local speech detection, never the title, and asks you when unsure."
          : language==="mixed" ? "Recognised with the experimental Malayalam backend when installed. English words are often missed."
          : "You can correct it later without downloading the source again."}
          {languageRemembered ? " Starts on your last chosen language." : ""}</small>
        {suggestion && suggestion.language!==language ? <small className="hint" data-language-suggestion={suggestion.language}>
          Suggested: {suggestion.name}, from {suggestion.source}: {suggestion.reasons.join("; ")}. The title is not used.{" "}
          <button type="button" className="button" data-language-suggestion-apply onClick={() => chooseLanguage(suggestion.language)}>
            Use {suggestion.name}</button></small> : null}</label>
      <fieldset className="wide outputOptions"><legend>Output</legend>
        {[["auto","Auto","Let Clipr choose"],["highlight","Highlight","One continuous cut"],["story","Story","A sequence of cuts"]].map(
          ([id,name,description]) => <label key={id}><input type="radio" name="output_mode" value={id} defaultChecked={id==="auto"}/>
            <span><strong>{name}</strong><small>{description}</small></span></label>)}</fieldset>
      <label className="wide">Editorial instructions<textarea name="instructions" placeholder="Describe the moments or angle you want (optional)" maxLength={2000}/></label>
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
      <details className="wide formDisclosure" open={starterUrl ? undefined : true}><summary>Local source video</summary>
      <label>Matching local video (optional, needed for export)
        <input type="file" accept=".mp4,.mov" onChange={(event) => measure(event.target.files?.[0] ?? null)}/>
        <small className="hint">Attach a copy you are allowed to edit, or create the YouTube project and download an authorised copy under Source assets.</small></label>
      {mismatch ? <p role="alert" className="error wide">This file runs {timestamp(fileSeconds ?? 0)} but the YouTube video runs {timestamp(playerSeconds ?? 0)}.
        It is a different edit, so suggested cuts would land on the wrong moments. Choose a matching copy.</p> : null}
      {source ? <label className="check wide"><input type="checkbox" required/> I have permission to use this file</label> : null}</details>
      <details className="wide formDisclosure"><summary>Advanced analysis settings</summary><div className="formGrid">
        <label>Analysis mode<select name="mode"><option value="auto">Automatic</option><option value="transcript">Transcript-first</option><option value="hybrid">Hybrid</option><option value="visual-first">Visual-first</option><option value="audio-visual">Audio and visual</option></select></label>
      <label>Story budget<select name="story_budget"><option value="60">60 seconds</option><option value="90">90 seconds (opt-in)</option></select></label>
      <label>Requested clips<input name="count" type="number" min="1" max="10" defaultValue="5"/></label>
      <label>Minimum clip duration<input name="minimum" type="number" min="1" max="180" defaultValue="15"/></label>
      <label>Maximum clip duration<input name="maximum" type="number" min="1" max="180" defaultValue="60"/></label>
      </div></details>
    </div>
    {invalid ? <p role="alert">{invalid}</p> : null}
    <div className="actions"><button className="button" disabled={working}>Create project</button>
      <button className="primary" disabled={working || !canAnalyse || !url.trim() || !limits || parseDuration(duration)>limits.nativeSeconds} value="generate">Create &amp; analyse <ArrowRight size={16}/></button>
      <button type="button" className="button" onClick={onCancel}>Cancel</button></div>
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
        <div className="markPoint"><label>Start (s)<input type="number" min="0" max={duration} step="0.001" required value={mark.start}
          onChange={event => setMark({...mark,start:event.target.value})}/></label>
          <button className="button" type="button" data-mark-start onClick={() => setMark({...mark,start:here()})}>Start here</button></div>
        <div className="markPoint"><label>End (s)<input type="number" min="0.001" max={duration} step="0.001" required value={mark.end}
          onChange={event => setMark({...mark,end:event.target.value})}/></label>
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

function YouTubeDownload({working,job,onDownload}: {working: boolean; job?: Job;
  onDownload: (height: number,rights: boolean) => Promise<void>}) {
  const [rights,setRights] = useState(false);
  // 480p is the intended working resolution: smaller files and faster local processing (exports are 1080 × 1920).
  const [height,setHeight] = useState(480);
  return <form className="asset" onSubmit={event => {event.preventDefault(); void onDownload(height,rights);}}>
    <h3>Download from YouTube</h3>
    <p className="hint">Download this project's public video for local editing. This does not start AI analysis.
      Private, protected and live videos are not supported.</p>
    <label>Maximum download resolution<select value={height} onChange={event=>setHeight(Number(event.target.value))}>
      <option value={480}>480p · recommended working copy</option><option value={720}>720p</option><option value={1080}>1080p</option>
    </select></label>
    <label className="check"><input type="checkbox" checked={rights} onChange={event=>setRights(event.target.checked)}/>
      I have permission to download and edit this video</label>
    <button className="button" disabled={working || !!job || !rights}>{job ? "Download queued or running" : "Download source video"}</button>
    <small className="hint">{job ? "Download progress is shown above. Cancel or retry under Processing." :
      "Progress, cancellation and retry appear above and under Processing. A size limit and free-space reserve apply."}</small>
  </form>;
}

function Asset({ project, kind, onUpload }: { project: Project; kind: "source" | "subtitles"; onUpload: (data: FormData) => Promise<void> }) {
  const attached = kind==="source" ? project.hasSource : project.hasSubtitles;
  return <form className="asset" onSubmit={(event) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    form.set("kind",kind);
    void onUpload(form);
  }}>
    <label>{kind==="source" ? "Matching local video" : "Permitted subtitles"} {attached ? "· Attached" : ""}
      <input name="file" type="file" required accept={kind==="source" ? ".mp4,.mov" : ".srt,.vtt"}/></label>
    <label className="check"><input type="checkbox" name="rights" value="true" required/> I have permission to use this file</label>
    <button>Attach</button>
  </form>;
}
