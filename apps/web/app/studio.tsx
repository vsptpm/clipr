"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Clapperboard, Film, PanelsTopLeft, Plus, Scissors, CirclePlay, Captions, Trash2 } from "lucide-react";
import { StoryEditor, StoryPlayback, type StoryTimeline } from "./story-editor";
import { CaptionModeSelect, CaptionReviewNotice, type Cue, type CaptionReview } from "./caption-review";

type Style = "minimal" | "karaoke" | "bold" | "dynamic";
type Timeline = {
  title: string; startSeconds: number; endSeconds: number; captions?: Cue[];
  captionAppearance?: { template: Style; size?: number; position?: string; font?: string; color?: string; activeColor?: string; stroke?: number; shadow?: number; wrap?: string };
  framing?: { mode: "center" | "fit" | "split" | "track" | "auto" | "full-frame"; centre?: number; left?: number; right?: number };
  output?: { width: number; height: number; fps: number; crf?: number };
  normaliseAudio?: boolean;
};
type Clip = {
  id: string; candidate: Timeline & {
    editorialScore?: number; rationale?: string;
    multimodalEvidence?: Partial<Record<"speech" | "visual" | "audioEvent", string>>;
  };
  timeline: Timeline | StoryTimeline; decision: string; revision: number; hasMedia: boolean; mediaVersion: string | null;
  generatedCaptions: Cue[]; generatedSegmentCaptions: Record<string,Cue[]>;
  captionFidelity?: CaptionReview | null;
  editorialCompleteness?: { status: string; reason: string };
  editorialRefinement?: { strategy: string; timeline: Timeline | StoryTimeline } | null;
};
type Job = { id: string; kind: string; state: string; stage: string; detail: string; retryAt?: number };
type Project = {
  id: string; title: string; video: string; duration: number; clipCount: number;
  hasSource: boolean; hasSubtitles: boolean; clips: Clip[]; jobs: Job[];
  status: { state: string } | null;
};
type Status = {
  gemini: { ready: boolean; detail: string }; worker: { active: boolean };
  storage: { path: string; usedBytes: number; freeBytes: number };
};
type Metadata = { videoId: string; title: string; author: string };

const styles: [Style, string][] = [
  ["minimal", "Minimal"], ["karaoke", "Karaoke"], ["bold", "Bold creator"], ["dynamic", "Dynamic emphasis"],
];
const categories = [
  "daily-vlog", "lifestyle", "travel", "education", "gaming", "beauty", "food", "tech",
  "product-review", "reaction", "comedy", "behind-the-scenes", "podcast", "interview", "mixed",
];

async function request<T>(path: string, method = "GET", body?: object, signal?: AbortSignal): Promise<T> {
  const isForm = body instanceof FormData;
  // Media uploads go straight to the local API. The Next.js proxy only forwards the first 10 MB of a request.
  const base = isForm ? `http://${window.location.hostname}:8010/api/` : "/api/";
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

function parseDuration(text: string) {
  const parts = text.trim().split(":").map((part) => part.trim()==="" ? NaN : Number(part));
  if (!parts.length || parts.length>3 || parts.some((n) => !Number.isFinite(n) || n<0)) return NaN;
  return parts.reduce((total,n) => total*60+n,0);
}

function size(bytes: number) {
  return bytes>=2**30 ? (bytes/2**30).toFixed(1)+" GB" : Math.max(1,Math.round(bytes/2**20))+" MB";
}

function timestamp(n: number) {
  return Math.floor(n / 60) + ":" + String(Math.floor(n % 60)).padStart(2, "0");
}

export default function Studio() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
  const [detail, setDetail] = useState<Project | null>(null);
  const [error, setError] = useState("");
  const [working, setWorking] = useState(false);
  const [starterUrl, setStarterUrl] = useState("");
  const [adding, setAdding] = useState(false);
  const [editing, setEditing] = useState<Clip | null>(null);
  const [previewId, setPreview] = useState<string | null>(null);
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

  const refresh = useCallback(async () => {
    const sequence = ++latestRequest.current;
    const [rows, project] = await Promise.all([
      request<Project[]>("projects"),
      selected ? request<Project>("projects/" + selected) : Promise.resolve(null),
    ]);
    if (sequence!==latestRequest.current) return;
    setProjects(rows);
    setDetail(project);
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

  async function act(action: () => Promise<unknown>) {
    setWorking(true);
    setError("");
    try { await action(); await refresh(); }
    catch (failure) { setError(failure instanceof Error ? failure.message : "Action failed"); }
    finally { setWorking(false); }
  }

  function saveTimeline(timeline: Timeline | StoryTimeline) {
    return act(async () => {
      if (!editing) return;
      await request("clips/"+editing.id,"PATCH",{revision:editing.revision,timeline,decision:editing.decision});
      setEditing(null);
    });
  }

  function create(form: FormData, duration: number, source: File | null) {
    void act(async () => {
      const project = await request<Project>("projects", "POST", {
        url: form.get("url"), title: form.get("title"), duration,
        config: {
          count: Number(form.get("count")), minimum: Number(form.get("minimum")), maximum: Number(form.get("maximum")),
          mode: form.get("mode"), language: form.get("language"), caption: form.get("caption"),
          instructions: form.get("instructions"), content_category: form.get("content_category") || null,
          output_mode: form.get("output_mode"), pacing: form.get("pacing"),
          target_duration: form.get("target_duration") ? Number(form.get("target_duration")) : null,
        },
      });
      setSelected(project.id);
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
    });
  }

  function navigate(id: string | null) {
    setSelected(id);
    setDetail(null);
    setPreview(null);
    setEditing(null);
    setAdding(false);
  }

  return <div className="shell">
    <aside className="sidebar">
      <button className="brand" onClick={() => navigate(null)}><span><Scissors size={24}/></span>Clipr</button>
      <button className="nav chosen" onClick={() => navigate(null)}><PanelsTopLeft size={19}/> Projects</button>
      <button className="nav" onClick={() => void act(async () => setUsage(await request("usage")))}><Film size={19}/> Usage</button>
      {usage ? <div className="quota">YouTube quota reserved<br/><strong>{Math.floor(usage.youtubeSecondsReserved/60)} / {Math.floor(usage.youtubeSecondsLimit/60)} min</strong><br/>
        {usage.cacheHits} cache hits<br/>{usage.providerRetries} provider retries<br/>{usage.jobRetries} job retries
        {status ? <><br/>Local storage used<br/><strong>{size(status.storage.usedBytes)}</strong> · {size(status.storage.freeBytes)} free</> : null}</div> : null}
      <div className="local"><i/> Local workspace</div>
    </aside>
    <main>
      <header className="top"><div><span>Studio</span><span className="sep">/</span><strong>{selected ? detail?.title || "Project" : "Projects"}</strong></div>
        <button className="primary compact" onClick={() => { navigate(null); setAdding(true); }}><Plus size={18}/> New project</button>
      </header>
      <div className="content">
        {error ? <p role="alert" className="error">{error}</p> : null}
        {status && !status.gemini.ready ? <p className="notice">Gemini analysis is not configured. {status.gemini.detail}</p> : null}
        {status && !status.worker.active ? <p className="notice">The processing worker is not running, so analysis and export jobs will wait. Start Clipr with <code>start.cmd</code> or run <code>python -m studio</code>.</p> : null}
        {!selected ? <>
          <section className="intro">
            <div className="introCopy"><h1>Start a new edit.</h1><p>Find highlights in a YouTube video and turn them into vertical clips.</p>
              {!adding ? <form className="urlbar" onSubmit={(event) => {
                event.preventDefault();
                // Read the field itself: text typed before the page finished loading never reached React state.
                setStarterUrl(String(new FormData(event.currentTarget).get("starter") ?? starterUrl));
                setAdding(true);
              }}>
                <Clapperboard size={20}/><input name="starter" placeholder="Paste a public YouTube URL" aria-label="Public YouTube URL"
                  value={starterUrl} onChange={(event) => setStarterUrl(event.target.value)} required type="url"/>
                <button className="primary" type="submit">Set up project</button>
              </form> : null}
            </div>
            <div className="introArt" aria-hidden="true"><div className="tape a"/><div className="tape b"/><div className="tape c"/><div className="playhead"/></div>
          </section>
          {adding ? <ProjectForm starterUrl={starterUrl} working={working} onCreate={create} onCancel={() => setAdding(false)}/> : null}
          <section><div className="sectionHead"><h2>Recent projects</h2><span>{projects.length} {projects.length===1 ? "project" : "projects"}</span></div>
          {projects.length ? <div className="projects">{projects.map((project) => <button className="projectCard" key={project.id} onClick={() => navigate(project.id)}>
            <img src={project.hasSource ? "/api/projects/"+project.id+"/poster" : "https://i.ytimg.com/vi/"+project.video+"/mqdefault.jpg"} alt="" loading="lazy"/>
            <span className="projectInfo"><strong>{project.title}</strong><span>{project.clipCount} clips · {project.status?.state || "Draft"}</span></span>
          </button>)}</div> : <div className="empty"><Film size={30}/><strong>{loading ? "Loading projects…" : "No projects yet"}</strong><span>{loading ? "" : "Start with a public YouTube video."}</span></div>}
          </section>
        </> : detail ? <>
          <div className="sectionHead workHead"><div><h1>{detail.title}</h1><p>{timestamp(detail.duration)} source · {detail.clipCount} candidates</p></div>
            <button className="primary" disabled={working} onClick={() => {
              if (window.confirm("Send the public video or attached captions to the configured Gemini project?"))
                void act(() => request("projects/"+detail.id+"/analysis","POST",{consent:true}));
            }}><CirclePlay size={18}/> Analyse</button>
            <button className="button danger" disabled={working} title="Delete this project and its local files" onClick={() => {
              if (window.confirm("Delete this project with its uploaded video, subtitles and exports from this computer? This cannot be undone."))
                void act(async () => { await request("projects/"+detail.id,"DELETE"); navigate(null); });
            }}><Trash2 size={16}/> Delete</button>
          </div>
          <div className="workGrid">
            <section>
              {editing ? <>
                <button className="button back" onClick={() => setEditing(null)}>Back to clips</button>
                <CaptionReviewNotice review={editing.captionFidelity}/>
                {"segments" in editing.timeline ?
                  <StoryEditor key={editing.id+editing.revision} initial={editing.timeline} duration={detail.duration}
                    source={detail.hasSource ? "/api/projects/"+detail.id+"/source" : undefined}
                    existingCaptions={editing.generatedSegmentCaptions} mapStory={mapStory} onSave={saveTimeline} busy={working}/> :
                  <Editor key={editing.id+editing.revision} initial={editing.timeline} generatedCaptions={editing.generatedCaptions}
                    duration={detail.duration} busy={working} onSave={saveTimeline}
                    onStory={(draft) => act(async () => {
                      const timeline = await mapStory(draft);
                      setEditing({...editing,timeline});
                    })}/>}
              </> : <>
              <div className="panel assets"><h2>Source assets</h2><Asset project={detail} kind="source" onUpload={(form) => act(() => request("projects/"+detail.id+"/assets","POST",form))}/><Asset project={detail} kind="subtitles" onUpload={(form) => act(() => request("projects/"+detail.id+"/assets","POST",form))}/></div>
              <div className="sectionHead"><h2>Generated clips</h2></div>
              <form className="asset" onSubmit={(event) => {
                event.preventDefault();
                const file = new FormData(event.currentTarget).get("report");
                if (file instanceof File) void act(async () => {
                  if (file.size>2_000_000) throw new Error("Analysis report exceeds 2 MB");
                  await request("projects/"+detail.id+"/candidates","POST",JSON.parse(await file.text()));
                });
              }}>
                <label>Saved analysis report<input name="report" type="file" accept=".json" required/></label>
                <button disabled={working}>Import candidates</button>
              </form>
              {detail.clips.length ? detail.clips.map((clip) => <article className="panel candidate" key={clip.id}>
                <small>{"segments" in clip.timeline ? `${clip.timeline.segments.length} segments` :
                  `${timestamp(clip.timeline.startSeconds)} – ${timestamp(clip.timeline.endSeconds)}`} · {clip.decision}</small>
                <h3>{clip.timeline.title}</h3>
                <p>{clip.candidate.rationale}</p>
                {clip.editorialCompleteness ? <p className="hint">{clip.editorialCompleteness.reason}</p> : null}
                <CaptionReviewNotice review={clip.captionFidelity}/>
                {clip.candidate.multimodalEvidence ? <details><summary>AI selection evidence</summary>
                  {clip.candidate.multimodalEvidence.speech ? <p>Speech · {clip.candidate.multimodalEvidence.speech}</p> : null}
                  {clip.candidate.multimodalEvidence.visual ? <p>Picture · {clip.candidate.multimodalEvidence.visual}</p> : null}
                  {clip.candidate.multimodalEvidence.audioEvent ? <p>Sound · {clip.candidate.multimodalEvidence.audioEvent}</p> : null}
                </details> : null}
                {typeof clip.candidate.editorialScore==="number" ? <p className="score">AI editorial score {clip.candidate.editorialScore}/100</p> : null}
                <div className="actions"><button onClick={() => {setPreview(clip.id); setEditing(null);}}>Preview</button>
                <button onClick={() => {setEditing(clip); setPreview(clip.id);}}>Edit</button>
                {clip.editorialRefinement ? <button onClick={() => {
                  setEditing({...clip,timeline:clip.editorialRefinement?.timeline ?? clip.timeline});
                  setPreview(clip.id);
                }}>Review payoff edit</button> : null}
                {["approved","rejected"].map((decision) => <button key={decision} disabled={working || clip.decision===decision}
                  onClick={() => void act(() => request("clips/"+clip.id,"PATCH",{revision:clip.revision,timeline:clip.timeline,decision}))}>{decision==="approved" ? "Approve" : "Reject"}</button>)}</div>
              </article>) : <div className="empty"><Captions size={28}/>Candidates appear after analysis.</div>}
              </>}
            </section>
            <section>
              {preview ? <div className="panel preview"><h2>{preview.timeline.title}</h2>
                {preview.hasMedia ? <video className="vertical" key={preview.id+preview.mediaVersion} src={"/api/clips/"+preview.id+"/media?v="+preview.mediaVersion} controls playsInline preload="metadata"/> :
                  "segments" in preview.timeline ? (detail.hasSource && preview.timeline.mapping ?
                    <StoryPlayback key={preview.id+preview.revision} source={"/api/projects/"+detail.id+"/source"} mapping={preview.timeline.mapping}
                      segments={preview.timeline.segments}/> :
                    <p>Attach the matching local video to preview the story sequence.</p>) :
                    <iframe title="Source segment" allowFullScreen src={"https://www.youtube.com/embed/"+detail.video+"?start="+Math.floor(preview.timeline.startSeconds)+"&end="+Math.ceil(preview.timeline.endSeconds)}/>}
                <button className="primary" disabled={working || !detail.hasSource || preview.decision!=="approved"}
                  onClick={() => void act(() => request("clips/"+preview.id+"/render","POST",{consent:true}))}>Export MP4</button>
                {!detail.hasSource ? <p className="hint">Attach the matching local video under Source assets to export.</p> :
                  preview.decision!=="approved" ? <p className="hint">Approve this clip to enable export.</p> :
                  detail.jobs.some((job) => job.kind==="render" && ["queued","running"].includes(job.state)) ? <p className="hint">Export in progress…</p> : null}
                {preview.hasMedia ? <a className="button download" href={"/api/clips/"+preview.id+"/media?v="+preview.mediaVersion} download>Download MP4</a> : null}
              </div> : null}
              <div className="panel jobs"><h2>Processing</h2>
                {detail.jobs.length ? detail.jobs.map((job) => <div className="job" key={job.id}>
                  <strong>{job.kind}</strong><span>{job.stage.replaceAll("-"," ")}</span>
                  {job.detail ? <p>{job.detail}</p> : null}
                  {job.retryAt ? <p>Retry after {new Date(job.retryAt*1000).toLocaleString()}</p> : null}
                  {["queued","running"].includes(job.state) ? <button onClick={() => void act(() => request("jobs/"+job.id+"/cancel","POST"))}>Cancel</button> : null}
                  {["cancelled","failed"].includes(job.state) ? <button onClick={() => void act(() => request("jobs/"+job.id+"/retry","POST"))}>Retry</button> : null}
                </div>) : <p>No jobs yet.</p>}
              </div>
            </section>
          </div>
        </> : <p>Loading project…</p>}
      </div>
    </main>
  </div>;
}


function ProjectForm({ starterUrl, working, onCreate, onCancel }: {
  starterUrl: string; working: boolean;
  onCreate: (form: FormData, duration: number, source: File | null) => void; onCancel: () => void;
}) {
  const [url, setUrl] = useState(starterUrl);
  const [title, setTitle] = useState("");
  const [titleEdited, setTitleEdited] = useState(false);
  const [metadata, setMetadata] = useState<Metadata | null>(null);
  const [lookup, setLookup] = useState("");
  const [duration, setDuration] = useState("");
  const [durationOrigin, setDurationOrigin] = useState("");
  const [source, setSource] = useState<File | null>(null);
  const [invalid, setInvalid] = useState("");
  const [playerSeconds, setPlayerSeconds] = useState<number | null>(null);
  const [fileSeconds, setFileSeconds] = useState<number | null>(null);
  const durationEdited = useRef(false);
  // A local copy must be the same edit as the YouTube upload. Players round, so allow two seconds.
  const mismatch = playerSeconds!==null && fileSeconds!==null && Math.abs(playerSeconds-fileSeconds)>2;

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
  return <form className="panel config" onSubmit={(event) => {
    event.preventDefault();
    const seconds = parseDuration(duration);
    if (!(seconds>0 && seconds<=3600)) { setInvalid("Enter the video duration as seconds or m:ss, up to 60 minutes."); return; }
    if (mismatch) { setInvalid("Choose a local video that matches the YouTube upload, or remove the file to continue without one."); return; }
    setInvalid("");
    onCreate(new FormData(event.currentTarget),seconds,source);
  }}>
    <h2>Project configuration</h2>
    <div className="formGrid">
      <label className="wide">Public YouTube URL<input name="url" type="url" required value={url} onChange={(event) => setUrl(event.target.value)}/>
        {metadata ? <small className="hint">{metadata.title} · {metadata.author}</small> : lookup ? <small className="hint">{lookup}</small> : null}</label>
      <label>Project name<input name="title" placeholder="Uses the YouTube title" maxLength={150} value={shownTitle}
        onChange={(event) => { setTitleEdited(true); setTitle(event.target.value); }}/></label>
      <label>Source duration (seconds or m:ss)<input name="duration" inputMode="decimal" required placeholder="e.g. 1:56" value={duration}
        onChange={(event) => { durationEdited.current = true; setDuration(event.target.value); setDurationOrigin(""); }}/>
        {durationOrigin ? <small className="hint">{durationOrigin}</small> : null}</label>
      <label className="wide">Matching local video (optional, needed for export)
        <input type="file" accept=".mp4,.mov" onChange={(event) => measure(event.target.files?.[0] ?? null)}/>
        <small className="hint">Clipr never downloads from YouTube. Attach a copy you are allowed to edit; its duration fills the field above.</small></label>
      {mismatch ? <p role="alert" className="error wide">This file runs {timestamp(fileSeconds ?? 0)} but the YouTube video runs {timestamp(playerSeconds ?? 0)}.
        It is a different edit, so suggested cuts would land on the wrong moments. Choose a matching copy.</p> : null}
      {source ? <label className="check wide"><input type="checkbox" required/> I have permission to use this file</label> : null}
      <label>Requested clips<input name="count" type="number" min="1" max="10" defaultValue="5"/></label>
      <label>Minimum clip duration<input name="minimum" type="number" min="1" max="180" defaultValue="15"/></label>
      <label>Maximum clip duration<input name="maximum" type="number" min="1" max="180" defaultValue="60"/></label>
      <label>Output<select name="output_mode"><option value="auto">Auto</option>
        <option value="highlight">Continuous highlight</option><option value="story">Story</option></select></label>
      <label>Pacing<select name="pacing"><option value="auto">Auto</option><option value="natural">Natural</option>
        <option value="cinematic">Cinematic</option><option value="fast-paced">Fast-paced</option>
        <option value="educational">Educational</option><option value="minimal">Minimal</option></select></label>
      <label>Preferred output duration (seconds)<input name="target_duration" type="number" min="1" max="180" step="any"/></label>
      <details><summary>Advanced analysis settings</summary>
        <label>Content category<select name="content_category"><option value="">Detect automatically</option>
          {categories.map((category) => <option key={category} value={category}>{category.replaceAll("-", " ")}</option>)}
        </select></label>
        <label>Analysis mode<select name="mode"><option value="auto">Automatic</option><option value="transcript">Transcript-first</option><option value="hybrid">Hybrid</option><option value="visual-first">Visual-first</option><option value="audio-visual">Audio and visual</option></select></label>
      </details>
      <label>Language<select name="language"><option value="en">English</option><option value="ml">Malayalam</option><option value="hi">Hindi</option></select></label>
      <label>Caption template<select name="caption">{styles.map(([id, name]) => <option key={id} value={id}>{name}</option>)}</select></label>
      <label className="wide">Editorial instructions<textarea name="instructions" placeholder="Optional" maxLength={2000}/></label>
    </div>
    {invalid ? <p role="alert">{invalid}</p> : null}
    <div className="actions"><button className="primary" disabled={working}>Create project</button>
      <button type="button" className="button" onClick={onCancel}>Cancel</button></div>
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

function Editor({ initial, generatedCaptions, duration, busy, onSave, onStory }: {
  initial: Timeline; generatedCaptions: Cue[]; duration: number; busy: boolean;
  onSave: (timeline: Timeline) => Promise<void>; onStory: (timeline: Timeline) => Promise<void>;
}) {
  const [draft, setDraft] = useState(initial);
  const [invalid, setInvalid] = useState("");
  const change = (patch: Partial<Timeline>) => setDraft((old) => ({...old,...patch}));
  const appearance = draft.captionAppearance || {template:"karaoke" as const};
  const setAppearance = (patch: Partial<NonNullable<Timeline["captionAppearance"]>>) =>
    change({captionAppearance:{...appearance,...patch}});
  function setCue(index: number, patch: Partial<Cue>) {
    change({ captions: draft.captions?.map((cue,i) => i===index ? { ...cue,...patch,words:undefined } : cue) });
  }
  const span = draft.endSeconds-draft.startSeconds;
  function submit(action: (timeline: Timeline) => Promise<void>) {
    const changedTrim = draft.startSeconds!==initial.startSeconds || draft.endSeconds!==initial.endSeconds;
    const offset = draft.startSeconds-initial.startSeconds;
    const captions = changedTrim && draft.captions===initial.captions ? draft.captions?.flatMap((cue) => {
      const start = Math.max(0,cue.start-offset), end = Math.min(span,cue.end-offset);
      return start<end ? [{...cue,start,end,words:undefined}] : [];
    }) : draft.captions;
    if (!(span>0) || captions?.some((cue) => !Number.isFinite(cue.start) || !Number.isFinite(cue.end) ||
        cue.start<0 || cue.end>span+1e-9 || cue.start>=cue.end)) {
      setInvalid("Set valid clip and caption times before saving."); return;
    }
    setInvalid("");
    const framing = changedTrim && draft.framing?.mode==="track" ? {mode:"track" as const} : draft.framing;
    void action({...draft,captions,framing});
  }
  return <form className="panel editor" onSubmit={(event) => {event.preventDefault(); submit(onSave);}}>
    <h2>Edit clip</h2>
    <label>Title<input required value={draft.title} onChange={(e) => change({title:e.target.value})}/></label>
    <div className="formGrid">
      <label>Start (s)<input type="number" min={0} max={duration} step="any" value={draft.startSeconds} onChange={(e) => {
        if (Number.isFinite(e.target.valueAsNumber)) change({startSeconds:e.target.valueAsNumber});
      }}/></label>
      <label>End (s)<input type="number" min={0} max={duration} step="any" value={draft.endSeconds} onChange={(e) => {
        if (Number.isFinite(e.target.valueAsNumber)) change({endSeconds:e.target.valueAsNumber});
      }}/></label>
      <label>Template<select value={appearance.template} onChange={(e) => setAppearance({template:e.target.value as Style})}>
        {styles.map(([id,name]) => <option key={id} value={id}>{name}</option>)}</select></label>
      <label>Layout<select value={draft.framing?.mode || "center"} onChange={(e) => change({framing:{mode:e.target.value as NonNullable<Timeline["framing"]>["mode"]}})}>
        <option value="center">Centre crop</option><option value="full-frame">Full frame</option><option value="fit">Blurred fit</option><option value="split">Two-person split</option><option value="track">Track one face</option><option value="auto">Automatic layout</option></select></label>
    </div>
    <details>
      <summary>Caption styling</summary>
      <div className="formGrid">
        <label>Font family<input value={appearance.font ?? ""} placeholder="Default font" onChange={(e) => setAppearance({font:e.target.value || undefined})}/></label>
        <label>Font size<input type="number" min={24} max={105} value={appearance.size ?? ""} placeholder="Template default" onChange={(e) => setAppearance({size:e.target.value ? e.target.valueAsNumber : undefined})}/></label>
        <label>Position<select value={appearance.position || ""} onChange={(e) => setAppearance({position:e.target.value || undefined})}><option value="">Template default</option><option value="upper">Upper safe area</option><option value="middle">Middle</option><option value="lower">Lower safe area</option></select></label>
        <label>Line wrapping<select value={appearance.wrap || "smart"} onChange={(e) => setAppearance({wrap:e.target.value})}><option value="smart">Smart</option><option value="even">Balanced lower line</option></select></label>
        <label>Text colour<input type="color" value={appearance.color || "#ffffff"} onChange={(e) => setAppearance({color:e.target.value})}/></label>
        <label>Active word colour<input type="color" value={appearance.activeColor || "#ffff00"} onChange={(e) => setAppearance({activeColor:e.target.value})}/></label>
        <label>Stroke<input type="number" min={0} max={12} value={appearance.stroke ?? ""} placeholder="Template default" onChange={(e) => setAppearance({stroke:e.target.value ? e.target.valueAsNumber : undefined})}/></label>
        <label>Shadow<input type="number" min={0} max={10} value={appearance.shadow ?? ""} placeholder="Template default" onChange={(e) => setAppearance({shadow:e.target.value ? e.target.valueAsNumber : undefined})}/></label>
      </div>
    </details>
    {draft.framing?.mode==="split" ? <><label>Top subject<input type="range" min="0" max="1" step=".01" value={draft.framing.left ?? .25} onChange={(e) => change({framing:{mode:"split",left:e.target.valueAsNumber,right:draft.framing?.right}})}/></label>
      <label>Bottom subject<input type="range" min="0" max="1" step=".01" value={draft.framing.right ?? .75} onChange={(e) => change({framing:{mode:"split",left:draft.framing?.left,right:e.target.valueAsNumber}})}/></label></> :
      !draft.framing || draft.framing.mode==="center" ?
      <label>Horizontal crop centre<input type="range" min="0" max="1" step=".01" value={draft.framing?.centre ?? .5} onChange={(e) => change({framing:{mode:"center",centre:e.target.valueAsNumber}})}/></label> : null}
    <label className="check"><input type="checkbox" checked={!!draft.normaliseAudio} onChange={(e) => change({normaliseAudio:e.target.checked})}/> Normalise audio</label>
    <h3>Caption cues</h3>
    {!draft.captions && generatedCaptions.length ?
      <div className="actions"><button type="button" onClick={() => change({captions:generatedCaptions.map((cue) => ({
        // Millisecond precision without binary floating-point noise such as 6.100000000000001.
        ...cue,start:Math.round(cue.start*1000)/1000,end:Math.round(cue.end*1000)/1000}))})}>Load rendered captions</button></div> : null}
    {draft.captions?.map((cue,index) => <div className="cue" key={index}>
      <div><input aria-label={"Caption "+(index+1)} value={cue.text} required onChange={(e) => setCue(index,{text:e.target.value})}/>
        <CaptionModeSelect mode={cue.textMode} onChange={(textMode) => setCue(index,{textMode})}/></div>
      <input aria-label="Cue start seconds" type="number" step="any" min="0" value={cue.start} onChange={(e) => setCue(index,{start:e.target.valueAsNumber})}/>
      <input aria-label="Cue end seconds" type="number" step="any" min="0" value={cue.end} onChange={(e) => setCue(index,{end:e.target.valueAsNumber})}/>
      <button type="button" onClick={() => change({captions:draft.captions?.filter((_,i) => i!==index)})}>Remove</button>
    </div>)}
    <div className="actions"><button type="button" onClick={() => {
      const at=draft.captions?.at(-1)?.end || 0;
      change({captions:[...(draft.captions || []),{start:at,end:Math.min(at+2,span),text:""}]});
    }}>Add cue</button><button type="button" disabled={busy} onClick={() => submit(onStory)}>Convert to story</button>
      <button className="primary" disabled={busy}>Save changes</button></div>
    {invalid ? <p role="alert">{invalid}</p> : null}
  </form>;
}
