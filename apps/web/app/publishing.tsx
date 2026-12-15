"use client";

/* Publishing package (PUB-003): what a finished clip needs before it is uploaded by hand. The text is written by one
 * Gemini request the owner confirms each time, and every field stays editable; a thumbnail is a frame of the exported
 * video with a headline; the package is the exported MP4 as it is with the thumbnail, captions and text under one file
 * name. Nothing here renders video or changes the clip, its revision or its export. */
import { useCallback, useEffect, useId, useRef, useState, type ReactNode } from "react";
import { Check, Copy, Download, FolderOpen, LoaderCircle, Plus, RefreshCw, Sparkles, Trash2, TriangleAlert, X } from "lucide-react";
import { clock, LoadingState, megabytes, stageName } from "./studio-ui";

type Request = <T>(path: string, method?: string, body?: object) => Promise<T>;
type Language = "ml" | "en" | "mixed";
type ThumbnailStyle = {
  font: string; textColour: string; accentColour: string; outlineColour: string; position: "top" | "middle" | "bottom";
  size: "small" | "medium" | "large"; band: boolean; uppercase: boolean;
  logoPosition: "top-left" | "top-right" | "bottom-left" | "bottom-right";
};
type Brand = {
  id: string; name: string; channelName: string; defaultLanguage: Language; defaultHashtags: string[];
  descriptionFooter: string; attributionFormat: string; thumbnail: ThumbnailStyle; isDefault: boolean; hasLogo: boolean;
};
type Fields = {
  titles: string[]; description: string; hashtags: string[]; tags: string[]; keywords: string[]; pinnedComment: string;
  thumbnailHeadlines: string[]; attribution: string;
};
type Generated = {
  at: number; model: string | null; cacheHit: boolean; usage: {input?: number; output?: number; total?: number} | null;
  seconds: number; warnings: string[]; kept?: string[];
};
type SavedThumbnail = {frameSeconds: number; headline: string; style: ThumbnailStyle | null; media: string | null; at: number};
type Package = {
  platform: string; language: Language; brand: string; fields: Fields; selectedTitle: number; edited: string[];
  sourceChannel: string; filename: string; thumbnail: SavedThumbnail | null; generated: Generated | null;
};
type Filename = {stem: string; default: string; custom: string};
type PublishingState = {
  clip: string; project: string; title: string; revision: number; kind: string; durationSeconds: number;
  hasMedia: boolean; mediaVersion: string | null;
  export: {width?: number; height?: number; durationSeconds?: number; bytes: number} | null;
  package: Package; brandProfile: Brand;
  stale: {metadata: boolean; reason: string; thumbnail: boolean};
  job: {id: string; state: string; stage: string; detail: string} | null;
  provider: {ready: boolean; detail: string}; hasText: boolean; canGenerate: {ok: boolean; reason: string};
  filename: Filename; source: {title: string | null; channel: string | null; url: string | null};
  hasThumbnail: boolean; hasCaptions: boolean;
};
type Platform = {
  id: string; label: string; titleMax: number; descriptionMax: number; tagsMaxChars: number; hashtagsMax: number;
  pinnedCommentMax: number; headlineMax: number;
};
type Font = {id: string; label: string; family?: string; malayalam?: boolean; available?: boolean};
type Options = {platforms: Platform[]; languages: {id: Language; label: string}[]; fonts: Font[]};
type Frame = {index: number; seconds: number; recommended?: boolean; poor?: boolean};
type Built = {format: string; stem: string; files: string[]; bytes: number; url?: string; name?: string; folder?: string};

/** The text as the owner types it. Lists are kept as one line (or one phrase per line) and split when saved. */
type Draft = {
  titles: string[]; description: string; hashtags: string; tags: string; keywords: string; pinnedComment: string;
  thumbnailHeadlines: string[]; attribution: string; sourceChannel: string;
};
type DraftKey = keyof Draft;

const ACTIVE = ["queued","running","cancelling"];
const FALLBACK_LIMITS: Platform = {id:"youtube-shorts",label:"YouTube Shorts",titleMax:100,descriptionMax:5000,tagsMaxChars:500,
  hashtagsMax:15,pinnedCommentMax:1000,headlineMax:40};
const FALLBACK_LANGUAGES: {id: Language; label: string}[] = [{id:"ml",label:"Malayalam"},{id:"en",label:"English"},
  {id:"mixed",label:"Malayalam and English mixed"}];
const FIELD_NAMES: Record<string,string> = {titles:"Titles",description:"Description",hashtags:"Hashtags",tags:"Tags",
  keywords:"Suggested search phrases",pinnedComment:"Pinned comment",thumbnailHeadlines:"Thumbnail headlines",attribution:"Source attribution"};
const DEFAULT_STYLE: ThumbnailStyle = {font:"",textColour:"#FFFFFF",accentColour:"#FFD400",outlineColour:"#000000",position:"bottom",
  size:"medium",band:true,uppercase:false,logoPosition:"top-left"};
const NOT_PERMISSION = "Attribution credits the source. It is not permission to use the material.";

/** Characters as the API counts them (code points, not UTF-16 units). */
const count = (text: string) => [...text].length;
const hashtagList = (text: string) => text.split(/\s+/).map(word => word.replace(/^#+/,"")).filter(Boolean).map(word => "#"+word);
const commaList = (text: string) => text.split(",").map(item => item.trim()).filter(Boolean);
const lineList = (text: string) => text.split("\n").map(item => item.trim()).filter(Boolean);
const message = (failure: unknown, fallback: string) => failure instanceof Error && failure.message ? failure.message : fallback;

function draftOf(pack: Package): Draft {
  const fields = pack.fields;
  return {titles:[0,1,2].map(index => fields.titles?.[index] ?? ""),description:fields.description ?? "",
    hashtags:(fields.hashtags ?? []).join(" "),tags:(fields.tags ?? []).join(", "),keywords:(fields.keywords ?? []).join("\n"),
    pinnedComment:fields.pinnedComment ?? "",thumbnailHeadlines:[...(fields.thumbnailHeadlines ?? [])],
    attribution:fields.attribution ?? "",sourceChannel:pack.sourceChannel ?? ""};
}

/** The PUT body for the changed parts of the draft: only those fields travel. */
function payload(keys: DraftKey[], draft: Draft) {
  const fields: Partial<Fields> = {};
  const body: {fields?: Partial<Fields>; sourceChannel?: string} = {};
  for (const key of keys) {
    if (key==="sourceChannel") body.sourceChannel = draft.sourceChannel.trim();
    else if (key==="titles") fields.titles = draft.titles.map(title => title.trim());
    else if (key==="hashtags") fields.hashtags = hashtagList(draft.hashtags);
    else if (key==="tags") fields.tags = commaList(draft.tags);
    else if (key==="keywords") fields.keywords = lineList(draft.keywords);
    else if (key==="thumbnailHeadlines") fields.thumbnailHeadlines = draft.thumbnailHeadlines.map(line => line.trim()).filter(Boolean);
    else fields[key] = draft[key];
  }
  if (Object.keys(fields).length) body.fields = fields;
  return body;
}

/** Fields the API would refuse; they are held back (and said so) instead of failing the whole save. */
function overLimit(draft: Draft, limits: Platform): DraftKey[] {
  const over: DraftKey[] = [];
  if (draft.titles.some(title => count(title.trim())>limits.titleMax)) over.push("titles");
  if (count(draft.description)>limits.descriptionMax) over.push("description");
  if (count(commaList(draft.tags).join(","))>limits.tagsMaxChars) over.push("tags");
  return over;
}

async function copyText(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    const field = document.createElement("textarea");
    field.value = text;
    field.setAttribute("readonly","");
    field.style.position = "fixed";
    field.style.opacity = "0";
    document.body.appendChild(field);
    field.select();
    try { return document.execCommand("copy"); } catch { return false; } finally { field.remove(); }
  }
}

function CopyButton({name, label, text, all = false}: {name: string; label: string; text: string; all?: boolean}) {
  const [copied,setCopied] = useState<boolean | null>(null);
  useEffect(() => {
    if (copied===null) return;
    const timer = setTimeout(() => setCopied(null),1800);
    return () => clearTimeout(timer);
  },[copied]);
  const attributes = all ? {"data-publishing-copy-all":true} : {"data-publishing-copy":name};
  return <button type="button" className={all ? "button" : "button pubCopy"} {...attributes} data-copied={copied || undefined}
    aria-label={all ? undefined : copied ? `${label} copied` : `Copy ${label}`} aria-live="polite"
    title={all ? "Copy the selected title, description, hashtags, tags and pinned comment" : `Copy ${label}`}
    disabled={!text.trim()} onClick={() => void copyText(text).then(setCopied)}>
    {copied ? <><Check size={13}/> Copied</> : copied===false ? "Copy failed" : <><Copy size={13}/> {all ? "Copy all" : "Copy"}</>}</button>;
}

function Counter({used, max}: {used: number; max: number}) {
  return <span className="pubCount" data-over={used>max || undefined} title={used>max ? "Over the limit" : undefined}>{used} / {max}</span>;
}

function Field({name, label, id, hint, counter, edited, copy, children}: {
  name: string; label: string; id: string; hint?: ReactNode; counter?: ReactNode; edited: boolean; copy: string; children: ReactNode;
}) {
  return <div className="pubField">
    <div className="pubFieldHead"><label htmlFor={id}>{label}</label>
      {edited ? <span className="tag" data-publishing-edited={name} title="A new generation keeps this text unless you choose to replace it">Edited by you</span> : null}
      <span className="pubSpacer"/>{counter}<CopyButton name={name} label={label.toLowerCase()} text={copy}/></div>
    {children}
    {hint ? <p className="hint">{hint}</p> : null}
  </div>;
}

/** Thumbnail text style: used for one thumbnail in the workspace and as a brand profile's default. */
function StyleControls({value, onChange, fonts, disabled = false}: {
  value: ThumbnailStyle; onChange: (next: ThumbnailStyle) => void; fonts: Font[]; disabled?: boolean;
}) {
  const set = (patch: Partial<ThumbnailStyle>) => onChange({...value,...patch});
  const offered = fonts.filter(font => font.available!==false);
  const chosen = offered.some(font => font.id===value.font) ? value.font : "";
  return <div className="pubStyle" data-thumbnail-style>
    <label>Position<select value={value.position} disabled={disabled} data-style-position
      onChange={event => set({position:event.target.value as ThumbnailStyle["position"]})}>
      <option value="top">Top</option><option value="middle">Middle</option><option value="bottom">Bottom</option></select></label>
    <label>Size<select value={value.size} disabled={disabled} data-style-size
      onChange={event => set({size:event.target.value as ThumbnailStyle["size"]})}>
      <option value="small">Small</option><option value="medium">Medium</option><option value="large">Large</option></select></label>
    <label>Font<select value={chosen} disabled={disabled} data-style-font onChange={event => set({font:event.target.value})}>
      <option value="">Automatic</option>
      {offered.map(font => <option key={font.id} value={font.id}>{font.label}{font.malayalam ? " · Malayalam" : ""}</option>)}</select></label>
    <label>Text colour<input type="color" value={value.textColour.toLowerCase()} disabled={disabled} data-style-text-colour
      onChange={event => set({textColour:event.target.value.toUpperCase()})}/></label>
    <label>Accent colour<input type="color" value={value.accentColour.toLowerCase()} disabled={disabled} data-style-accent-colour
      onChange={event => set({accentColour:event.target.value.toUpperCase()})}/></label>
    <label className="check"><input type="checkbox" checked={value.band} disabled={disabled} data-style-band
      onChange={event => set({band:event.target.checked})}/> Band behind the text</label>
  </div>;
}

/** The file name (without extension) shared by the MP4, thumbnail, captions and text files of one clip. */
function FilenameField({clipId, request, value, onSaved, attribute, label = "File name", hint}: {
  clipId: string; request: Request; value: Filename; onSaved: (next: PublishingState) => void;
  attribute: "data-publishing-filename" | "data-export-filename"; label?: string; hint: string;
}) {
  const id = useId();
  const [text,setText] = useState<string | null>(null);
  const [note,setNote] = useState("");
  const latest = useRef<string | null>(null);
  const input = useRef<HTMLInputElement>(null);
  const current = useRef(value);
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const mounted = useRef(true);
  useEffect(() => { current.current = value; },[value]);
  const save = useCallback((final: boolean) => {
    clearTimeout(timer.current);
    const wanted = latest.current;
    if (wanted===null) return;
    // Once saved, the field shows the name as stored (tidied by the API), unless the owner is still typing in it.
    const settle = () => {
      if ((final || document.activeElement!==input.current) && latest.current===wanted && mounted.current) { latest.current = null; setText(null); }
    };
    // The default name is not a custom one: typing it back, or clearing the field, follows the title again.
    const name = wanted.trim()===current.current.default ? "" : wanted.trim();
    if (name===current.current.custom) { settle(); return; }
    if (mounted.current) setNote("Saving…");
    request<PublishingState>(`clips/${clipId}/publishing`,"PUT",{filename:name}).then(next => {
      current.current = next.filename;
      if (!mounted.current) return;
      onSaved(next);
      setNote(next.filename.custom ? "Saved." : "Saved. Using the default name.");
      settle();
    },(failure: Error) => { if (mounted.current) setNote(failure.message); });
  },[clipId,request,onSaved]);
  useEffect(() => { mounted.current = true; return () => { mounted.current = false; save(false); }; },[save]);
  const attributes = {[attribute]:value.stem};
  return <div className="pubFilename">
    <label htmlFor={id}>{label}</label>
    <div className="pubFilenameRow">
      <input id={id} ref={input} type="text" {...attributes} value={text ?? value.stem} placeholder={value.default} maxLength={200} spellCheck={false}
        autoComplete="off" onChange={event => {
          latest.current = event.target.value;
          setText(event.target.value); setNote("");
          clearTimeout(timer.current);
          timer.current = setTimeout(() => save(false),800);
        }} onBlur={() => save(true)} onKeyDown={event => { if (event.key==="Enter") { event.preventDefault(); save(true); } }}/>
      <span className="pubExtension" aria-hidden="true">.mp4</span>
      {value.custom ? <button type="button" className="button" data-filename-default title={`Use ${value.default}`} onClick={() => {
        latest.current = ""; setText(""); save(true); }}>Use default</button> : null}
    </div>
    <p className="hint" data-filename-note>{note ? note+" " : ""}{hint}</p>
  </div>;
}

/** The download name of a clip's MP4, shown with the export actions. Changing it never re-exports. */
export function ExportFilename({clipId, request}: {clipId: string; request: Request}) {
  const [value,setValue] = useState<Filename | null>(null);
  useEffect(() => {
    let current = true;
    request<PublishingState>(`clips/${clipId}/publishing`).then(next => { if (current) setValue(next.filename); }).catch(() => {});
    return () => { current = false; };
  },[clipId,request]);
  const saved = useCallback((next: PublishingState) => setValue(next.filename),[]);
  return value ? <FilenameField clipId={clipId} request={request} value={value} onSaved={saved} attribute="data-export-filename"
    label="Download file name" hint="Used when you download the MP4. Changing it does not re-export the video."/> : null;
}

function GenerateDialog({edited, again, run, dismiss}: {edited: string[]; again: boolean; run: (replaceEdited: boolean) => void; dismiss: () => void}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const cancel = useRef<HTMLButtonElement>(null);
  const id = useId();
  useEffect(() => { dialog.current?.showModal(); cancel.current?.focus(); },[]);
  const choose = (replaceEdited: boolean) => { dialog.current?.close(); run(replaceEdited); };
  return <dialog ref={dialog} className="dialog" aria-labelledby={id} data-publishing-generate-dialog onClose={dismiss} onClick={event => {
    if (event.target===event.currentTarget) dialog.current?.close();
  }}>
    <div className="dialogBody">
      <header className="sectionHead"><h2 id={id}>{again ? "Write the text again with Gemini?" : "Write the text with Gemini?"}</h2>
        <button className="iconButton" title="Close" aria-label="Close" onClick={() => dialog.current?.close()}><X size={18}/></button></header>
      <p>Clipr sends this clip&apos;s words and the source video&apos;s title to Google Gemini (the configured Gemini project) to write
        the titles, description, hashtags, tags, pinned comment and thumbnail headlines. One request. No video or audio is sent.</p>
      {edited.length ? <p data-publishing-generate-edited>You edited: <strong>{edited.map(name => FIELD_NAMES[name] ?? name).join(", ")}</strong>.
        Keep your edits and write only the other fields, or replace your edits with the new text.</p> : null}
      <div className="actions">
        <button ref={cancel} className="button" onClick={() => dialog.current?.close()}>Cancel</button>
        {edited.length ? <>
          <button className="button danger" data-publishing-generate-replace onClick={() => choose(true)}>Replace my edits</button>
          <button className="primary" data-publishing-generate-keep onClick={() => choose(false)}>Keep my edits</button>
        </> : <button className="primary" data-publishing-generate-confirm onClick={() => choose(false)}>Send and write text</button>}
      </div>
    </div>
  </dialog>;
}

export function PublishingPackage({clipId, request, onClose, onToast}: {
  clipId: string; request: Request; onClose: () => void; onToast: (message: string) => void;
}) {
  const id = useId();
  const [state,setState] = useState<PublishingState | null>(null);
  const [options,setOptions] = useState<Options | null>(null);
  const [brands,setBrands] = useState<Brand[]>([]);
  const [problem,setProblem] = useState("");
  const [draft,setDraft] = useState<Draft | null>(null);
  const [saving,setSaving] = useState<"saved" | "unsaved" | "saving" | "error">("saved");
  const [saveError,setSaveError] = useState("");
  const [dialog,setDialog] = useState(false);
  const [starting,setStarting] = useState(false);
  const [failure,setFailure] = useState("");
  // Thumbnail choices. `null` means "not chosen here yet": the saved thumbnail, else the suggestion, is shown.
  const [frames,setFrames] = useState<{version: string | null; list: Frame[]; error: string} | null>(null);
  const [frameTry,setFrameTry] = useState(0);
  const [pick,setPick] = useState<{index: number | null; seconds: number} | null>(null);
  const [headline,setHeadline] = useState<string | null>(null);
  const [style,setStyle] = useState<ThumbnailStyle | null>(null);
  const [making,setMaking] = useState(false);
  const [thumbnailProblem,setThumbnailProblem] = useState("");
  const [building,setBuilding] = useState("");
  const [built,setBuilt] = useState<Built | null>(null);
  const [packageNote,setPackageNote] = useState("");

  const draftRef = useRef<Draft | null>(null);
  const limitsRef = useRef<Platform>(FALLBACK_LIMITS);
  const dirty = useRef(new Set<DraftKey>());
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const chain = useRef<Promise<unknown>>(Promise.resolve());
  const mounted = useRef(true);
  const toast = useRef(onToast);
  const video = useRef<HTMLVideoElement>(null);
  const anchor = useRef<HTMLAnchorElement>(null);
  useEffect(() => { toast.current = onToast; },[onToast]);

  const limits = options?.platforms.find(platform => platform.id===state?.package.platform) ?? options?.platforms[0] ?? FALLBACK_LIMITS;
  useEffect(() => { limitsRef.current = limits; },[limits]);

  /** Save what changed since the last save, with any choice made just now, as one request. Saves run in order. */
  const flush = useCallback((extra: Record<string,unknown> = {}) => {
    clearTimeout(timer.current);
    const run = async (): Promise<PublishingState | null> => {
      const current = draftRef.current;
      const held = current ? overLimit(current,limitsRef.current) : [];
      const keys = current ? [...dirty.current].filter(key => !held.includes(key)) : [];
      if (!keys.length && !Object.keys(extra).length) return null;
      for (const key of keys) dirty.current.delete(key);
      if (mounted.current) setSaving("saving");
      try {
        const next = await request<PublishingState>(`clips/${clipId}/publishing`,"PUT",{...(current ? payload(keys,current) : {}),...extra});
        if (mounted.current) { setState(next); setSaveError(""); setSaving(dirty.current.size ? "unsaved" : "saved"); }
        return next;
      } catch (error) {
        for (const key of keys) dirty.current.add(key);
        if (mounted.current) { setSaveError(message(error,"The changes could not be saved.")); setSaving("error"); }
        return null;
      }
    };
    const result = chain.current.then(run,run);
    chain.current = result;
    return result;
  },[clipId,request]);

  // Edits made in the last moment before leaving are saved on the way out.
  useEffect(() => { mounted.current = true; return () => { mounted.current = false; void flush(); }; },[flush]);

  const adopt = useCallback((next: PublishingState) => {
    setState(next);
    const fresh = draftOf(next.package);
    draftRef.current = fresh;
    dirty.current.clear();
    setDraft(fresh);
    setSaving("saved");
  },[]);

  useEffect(() => {
    let current = true;
    Promise.all([request<PublishingState>(`clips/${clipId}/publishing`),request<Options>("publishing/options"),
      request<{brands: Brand[]}>("publishing/brands")]).then(([next,choices,profiles]) => {
      if (!current) return;
      setOptions(choices); setBrands(profiles.brands); adopt(next);
      // A request that failed while the workspace was closed is still news when nothing was ever written.
      if (next.job?.state==="failed" && !next.package.generated) setFailure(next.job.detail || "The text could not be written. Try again.");
    }).catch(error => { if (current) setProblem(message(error,"The publishing package could not be loaded.")); });
    return () => { current = false; };
  },[clipId,request,adopt]);

  /** A generation ended: show what it wrote, or why it did not. */
  const finish = useCallback((next: PublishingState) => {
    adopt(next);
    if (next.job?.state==="completed") {
      setFailure("");
      const kept = next.package.generated?.kept?.length ?? 0;
      toast.current(next.package.generated?.cacheHit ? "Saved text reused. No request was sent." :
        kept ? "Publishing text written. Your edits were kept." : "Publishing text written");
    } else if (next.job?.state==="failed") setFailure(next.job.detail || "The text could not be written. Try again.");
    else if (next.job?.state==="cancelled") setFailure("Writing was cancelled. Nothing was changed.");
  },[adopt]);

  const jobActive = !!state?.job && ACTIVE.includes(state.job.state);
  useEffect(() => {
    if (!jobActive) return;
    let current = true;
    const poll = setInterval(() => {
      request<PublishingState>(`clips/${clipId}/publishing`).then(next => {
        if (!current) return;
        if (next.job && ACTIVE.includes(next.job.state)) setState(previous => previous ? {...previous,job:next.job} : next);
        else finish(next);
      }).catch(() => { /* The next poll tries again. */ });
    },1500);
    return () => { current = false; clearInterval(poll); };
  },[jobActive,clipId,request,finish]);

  const mediaVersion = state?.hasMedia ? state.mediaVersion : null;
  useEffect(() => {
    if (!mediaVersion) return;
    let current = true;
    request<{mediaVersion: string | null; frames: Frame[]}>(`clips/${clipId}/publishing/frames`).then(found => {
      if (current) setFrames({version:mediaVersion,list:found.frames,error:""});
    }).catch(error => { if (current) setFrames({version:mediaVersion,list:[],error:message(error,"The frames could not be read.")}); });
    return () => { current = false; };
  },[clipId,request,mediaVersion,frameTry]);

  const saved = useCallback((next: PublishingState) => setState(next),[]);

  if (problem) return <section className="publishing" data-publishing={clipId} data-publishing-state="idle">
    <div role="alert" className="error"><span>{problem}</span><button className="button" onClick={onClose}>Back to clips</button></div></section>;
  if (!state || !draft) return <section className="publishing" data-publishing={clipId} data-publishing-state="idle" data-publishing-loading>
    <LoadingState label="Loading the publishing package"/></section>;

  const pack = state.package;
  const malayalam = pack.language!=="en";
  const lang = malayalam ? "ml" : undefined;
  const text = malayalam ? "pubMl" : undefined;
  const writing = starting || jobActive;
  const phase = writing ? "writing" : failure ? "failed" : "idle";
  const held = overLimit(draft,limits);
  const blocked = !state.canGenerate.ok ? state.canGenerate.reason : !state.provider.ready ? state.provider.detail || "Gemini is not available." : "";
  const languages = options?.languages.length ? options.languages : FALLBACK_LANGUAGES;
  const platforms = options?.platforms.length ? options.platforms : [FALLBACK_LIMITS];
  const fonts = options?.fonts ?? [];
  const media = state.hasMedia ? `/api/clips/${clipId}/media?v=${state.mediaVersion}` : null;
  const duration = state.export?.durationSeconds ?? state.durationSeconds ?? 0;
  const lastTime = Math.max(0,Math.floor(duration*10)/10);

  function edit<K extends DraftKey>(key: K, value: Draft[K]) {
    const next = {...draft!,[key]:value} as Draft;
    draftRef.current = next;
    dirty.current.add(key);
    setDraft(next);
    setSaving("unsaved");
    clearTimeout(timer.current);
    timer.current = setTimeout(() => void flush(),800);
  }
  /** A choice (platform, language, brand, selected title) is shown at once and saved with any pending text. */
  function choose(patch: Partial<Package>) {
    setState(previous => previous ? {...previous,package:{...previous.package,...patch}} : previous);
    return flush(patch);
  }
  const editTitle = (index: number, value: string) => edit("titles",draft.titles.map((title,at) => at===index ? value : title));
  const editHeadline = (index: number, value: string) => edit("thumbnailHeadlines",draft.thumbnailHeadlines.map((line,at) => at===index ? value : line));
  const tidy = (key: "hashtags" | "tags") => {
    const neat = key==="hashtags" ? hashtagList(draft.hashtags).join(" ") : commaList(draft.tags).join(", ");
    if (neat!==draft[key]) { const next = {...draft,[key]:neat}; draftRef.current = next; setDraft(next); }
  };

  async function generate(replaceEdited: boolean) {
    setDialog(false); setFailure(""); setStarting(true);
    try {
      await flush();
      if (dirty.current.size) throw new Error("Your latest edits are not saved yet, so nothing was sent. Fix the field over its limit, then try again.");
      await request(`clips/${clipId}/publishing/generate`,"POST",{consent:true,replaceEdited,fresh:!!pack.generated,language:pack.language,platform:pack.platform,brand:pack.brand});
      const next = await request<PublishingState>(`clips/${clipId}/publishing`);
      if (!mounted.current) return;
      if (next.job && ACTIVE.includes(next.job.state)) setState(next); else finish(next);
    } catch (error) {
      if (mounted.current) setFailure(message(error,"The text could not be written. Try again."));
    } finally {
      if (mounted.current) setStarting(false);
    }
  }

  // Thumbnail: the frame, the headline and the style shown are the owner's choice here, else the saved thumbnail
  // (when it is of this export), else the suggestion.
  const savedPicture = pack.thumbnail && !state.stale.thumbnail ? pack.thumbnail : null;
  const candidates = frames?.version===state.mediaVersion ? frames.list : [];
  const framesLoading = !!media && frames?.version!==state.mediaVersion;
  const suggested = candidates.find(frame => frame.recommended) ?? candidates[0];
  const savedMatch = savedPicture ? candidates.find(frame => Math.abs(frame.seconds-savedPicture.frameSeconds)<.051) : undefined;
  const chosen = pick ?? (savedPicture ? {index:savedMatch ? savedMatch.index : null,seconds:savedPicture.frameSeconds} :
    suggested ? {index:suggested.index,seconds:suggested.seconds} : {index:null,seconds:0});
  const headlineText = headline ?? pack.thumbnail?.headline ?? pack.fields.thumbnailHeadlines?.find(line => line.trim()) ?? "";
  const styleNow: ThumbnailStyle = {...DEFAULT_STYLE,...(style ?? pack.thumbnail?.style ?? state.brandProfile.thumbnail ?? {})};
  const seek = (seconds: number) => {
    const player = video.current;
    if (!player) return;
    player.pause();
    try { player.currentTime = seconds; } catch { /* Not seekable yet; the choice is still kept. */ }
  };
  const pickTime = (value: number) => {
    if (!Number.isFinite(value)) return;
    const seconds = Math.min(lastTime,Math.max(0,Math.round(value*10)/10));
    setPick({index:null,seconds});
    seek(seconds);
  };

  async function makeThumbnail() {
    setMaking(true); setThumbnailProblem("");
    try {
      const next = await request<PublishingState>(`clips/${clipId}/publishing/thumbnail`,"POST",
        {frameSeconds:chosen.seconds,headline:headlineText.trim(),style:styleNow});
      if (!mounted.current) return;
      setState(next);
      toast.current("Thumbnail made");
    } catch (error) {
      if (mounted.current) setThumbnailProblem(message(error,"The thumbnail could not be made."));
    } finally {
      if (mounted.current) setMaking(false);
    }
  }

  async function build(format: "zip" | "folder") {
    setBuilding(format); setPackageNote(""); setBuilt(null);
    try {
      await flush();
      const result = await request<Built>(`clips/${clipId}/publishing/package`,"POST",{format});
      if (!mounted.current) return;
      setBuilt(result);
      if (result.url && anchor.current) { anchor.current.href = result.url; anchor.current.click(); }
    } catch (error) {
      if (mounted.current) setPackageNote(message(error,"The package could not be made."));
    } finally {
      if (mounted.current) setBuilding("");
    }
  }

  const title = draft.titles[pack.selectedTitle]?.trim() || draft.titles.find(item => item.trim())?.trim() || "";
  const everything = [["Title",title],["Description",draft.description.trim()],["Hashtags",hashtagList(draft.hashtags).join(" ")],
    ["Tags",commaList(draft.tags).join(", ")],["Pinned comment",draft.pinnedComment.trim()]]
    .filter(([,value]) => value).map(([heading,value]) => `${heading}\n${value}`).join("\n\n");
  const generated = pack.generated;
  const stem = state.filename.stem;
  const contents = [[stem+".mp4","Video, as exported"],...(state.hasThumbnail ? [[stem+".jpg","Thumbnail"]] : []),
    ...(state.hasCaptions ? [[stem+".srt","Captions"]] : []),[stem+".json","Text and details, for tools"],[stem+".txt","Text, ready to paste"]];
  const generateLabel = writing ? "Writing…" : generated ? "Write again" : "Write text with Gemini";

  return <section className="publishing" data-publishing={clipId} data-publishing-state={phase}>
    <header className="pubHead">
      <div className="pubHeadTitle"><h1>Publishing package</h1>
        <p className="hint" title={state.title}>{state.title || "Untitled clip"} · {state.kind==="story" ? "Story" : "Highlight"} · revision {state.revision}</p></div>
      <div className="pubSelectors">
        <label>Platform<select value={pack.platform} data-publishing-platform onChange={event => void choose({platform:event.target.value})}>
          {platforms.map(platform => <option key={platform.id} value={platform.id}>{platform.label}</option>)}</select></label>
        <label>Language<select value={pack.language} data-publishing-language disabled={writing}
          onChange={event => void choose({language:event.target.value as Language})}>
          {languages.map(language => <option key={language.id} value={language.id}>{language.label}</option>)}</select></label>
        <label>Brand profile<select value={pack.brand} data-publishing-brand disabled={writing} onChange={event => {
          const brand = event.target.value;
          // The thumbnail style follows the brand that was just chosen.
          void choose({brand}).then(next => { if (next && mounted.current) setStyle({...DEFAULT_STYLE,...next.brandProfile.thumbnail}); });
        }}>
          {brands.some(brand => brand.id===pack.brand) ? null : <option value={pack.brand}>{state.brandProfile.name || "No brand"}</option>}
          {brands.map(brand => <option key={brand.id} value={brand.id}>{brand.name}{brand.isDefault ? " (default)" : ""}</option>)}</select></label>
      </div>
    </header>

    <div className="pubGrid">
      <div className="pubSide">
        <section className="panel pubVideo" aria-label="Exported video">
          <div className="previewWell pubWell">
            {media ? <video ref={video} className="pubPlayer" key={media} src={media} controls playsInline preload="metadata" data-publishing-video/> :
              <p className="pubNoMedia" data-publishing-no-media><strong>Export the clip first</strong>
                <span>The thumbnail and the package use the exported MP4. You can prepare the text now.</span></p>}
          </div>
          {state.hasMedia ? <dl className="pubFacts" data-publishing-export>
            {state.export?.width && state.export.height ? <div><dt>Resolution</dt><dd>{state.export.width} × {state.export.height}</dd></div> : null}
            {duration ? <div><dt>Duration</dt><dd>{clock(duration,true)}</dd></div> : null}
            {state.export ? <div><dt>Size</dt><dd>{megabytes(state.export.bytes)}</dd></div> : null}
            <div><dt>Revision</dt><dd>{state.revision}</dd></div>
          </dl> : null}
        </section>

        <section className="panel pubThumbnail" aria-labelledby={id+"-thumbnail"} data-publishing-thumbnail-section>
          <h2 id={id+"-thumbnail"}>Thumbnail</h2>
          {!state.hasMedia ? <p className="hint" data-publishing-needs-export>Export the clip first. A thumbnail is a frame of the exported video.</p> : <>
            {state.stale.thumbnail ? <p className="notice" data-publishing-thumbnail-stale>This thumbnail was made from an older export. Make it again to match the current video.</p> : null}
            <p className="pubLabel">Frame</p>
            {framesLoading ? <p className="pubBusy" role="status" data-publishing-frames="loading"><LoaderCircle size={15} className="pubSpin"/> Finding good frames…</p> :
              frames?.error ? <p className="hint" role="alert" data-publishing-frames="error">{frames.error}{" "}
                <button type="button" className="linkButton" onClick={() => { setFrames(null); setFrameTry(value => value+1); }}>Try again</button></p> :
              candidates.length ? <div className="pubFrames" role="radiogroup" aria-label="Thumbnail frame" data-publishing-frames="ready">
                {candidates.map(frame => <button type="button" role="radio" key={frame.index} className="pubFrame" aria-checked={chosen.index===frame.index}
                  data-publishing-frame={frame.index} data-recommended={frame.recommended || undefined}
                  title={`${clock(frame.seconds,true)}${frame.recommended ? " · recommended" : ""}`}
                  onClick={() => { setPick({index:frame.index,seconds:frame.seconds}); seek(frame.seconds); }}>
                  <img src={`/api/clips/${clipId}/publishing/frames/${frame.index}?v=${state.mediaVersion}`} alt={`Frame at ${clock(frame.seconds,true)}`}
                    width={90} height={160} loading="lazy"/>
                  <span>{clock(frame.seconds,true)}</span>
                  {frame.recommended ? <small>Recommended</small> : null}</button>)}
              </div> : <p className="hint" data-publishing-frames="none">No frame suggestions for this video. Pick a time below.</p>}
            <div className="pubTime">
              <label htmlFor={id+"-time"}>Or pick a time</label>
              <input id={id+"-time"} type="range" min={0} max={lastTime} step={.1} value={Math.min(chosen.seconds,lastTime)} data-publishing-frame-slider
                aria-valuetext={clock(chosen.seconds,true)} onChange={event => pickTime(event.target.valueAsNumber)}/>
              <input type="number" min={0} max={lastTime} step={.1} value={chosen.seconds} aria-label="Thumbnail time in seconds" data-publishing-frame-seconds
                onChange={event => pickTime(event.target.valueAsNumber)}/>
              <button type="button" className="button" title="Use the moment the player above is showing"
                onClick={() => pickTime(video.current?.currentTime ?? chosen.seconds)}>Use player time</button>
            </div>
            <p className="hint" data-publishing-frame-chosen={chosen.seconds}>{chosen.index===null ? "Your own time" : "Suggested frame"} at {clock(chosen.seconds,true)}.
              {chosen.index===null ? " The player above shows it." : ""}</p>
            <label>Headline<input type="text" data-publishing-headline value={headlineText} maxLength={120} lang={lang} className={text}
              placeholder="Leave empty for a frame without text" onChange={event => setHeadline(event.target.value)}/></label>
            <p className="hint">Up to about {limits.headlineMax} characters reads well. Click a suggestion in the text column to use it.</p>
            <StyleControls value={styleNow} onChange={setStyle} fonts={fonts} disabled={making}/>
            {state.brandProfile.hasLogo ? <p className="hint">The logo of {state.brandProfile.name} is added.</p> : null}
            <div className="actions">
              <button type="button" className="primary" data-publishing-make-thumbnail disabled={making || framesLoading} onClick={() => void makeThumbnail()}>
                {making ? <><LoaderCircle size={15} className="pubSpin"/> Making…</> : state.hasThumbnail ? "Make thumbnail again" : "Make thumbnail"}</button>
              {state.hasThumbnail ? <a className="button" href={`/api/clips/${clipId}/publishing/thumbnail?download=1`} download data-publishing-thumbnail-download>
                <Download size={15}/> Download JPEG</a> : null}
            </div>
            {thumbnailProblem ? <p role="alert" className="error" data-publishing-thumbnail-error><span>{thumbnailProblem}</span></p> : null}
            {state.hasThumbnail && pack.thumbnail ? <figure className="pubResult">
              <img data-publishing-thumbnail src={`/api/clips/${clipId}/publishing/thumbnail?v=${pack.thumbnail.at}`} width={1080} height={1920}
                alt={pack.thumbnail.headline ? `Thumbnail: ${pack.thumbnail.headline}` : "Thumbnail"}/>
              <figcaption className="hint">Frame at {clock(pack.thumbnail.frameSeconds,true)} · 1080 × 1920 JPEG</figcaption></figure> : null}
          </>}
        </section>

        <section className="panel pubFiles" aria-labelledby={id+"-files"}>
          <h2 id={id+"-files"}>Files</h2>
          <FilenameField clipId={clipId} request={request} value={state.filename} onSaved={saved} attribute="data-publishing-filename"
            hint="Used for the MP4, thumbnail, captions and text files. Changing it does not re-export the video."/>
          <p className="pubLabel">The package holds</p>
          <ul className="pubContents" data-publishing-contents>{contents.map(([name,what]) => <li key={name}><code>{name}</code><span>{what}</span></li>)}</ul>
          {!state.hasThumbnail && state.hasMedia ? <p className="hint">No thumbnail yet, so the package has none.</p> : null}
          <div className="actions">
            <button type="button" className="primary" data-publishing-zip disabled={!state.hasMedia || !!building} onClick={() => void build("zip")}>
              <Download size={15}/> {building==="zip" ? "Preparing…" : "Download package (ZIP)"}</button>
            <button type="button" className="button" data-publishing-folder disabled={!state.hasMedia || !!building} onClick={() => void build("folder")}>
              <FolderOpen size={15}/> {building==="folder" ? "Saving…" : "Save to a folder"}</button>
          </div>
          <a ref={anchor} hidden download tabIndex={-1} aria-hidden="true" data-publishing-download-link/>
          {!state.hasMedia ? <p className="hint" data-publishing-package-blocked>Export the clip first. The package uses the exported MP4 as it is.</p> : null}
          {packageNote ? <p role="alert" className="error" data-publishing-package-error><span>{packageNote}</span></p> : null}
          {built ? <div className="pubBuilt" role="status" data-publishing-package-result={built.format} data-package-stem={built.stem}>
            {built.folder ? <><p>Saved to <code data-publishing-package-folder>{built.folder}</code></p>
              <button type="button" className="button" data-publishing-reveal onClick={() => {
                request(`clips/${clipId}/publishing/package/reveal`,"POST",{folder:built.folder}).then(() => setPackageNote(""),
                  (error: Error) => setPackageNote(error.message)); }}><FolderOpen size={15}/> Show in folder</button></> :
              <p>Package ready: <code>{built.name ?? built.stem+".zip"}</code> · {megabytes(built.bytes)} · {built.files.length} files.{" "}
                {built.url ? <a href={built.url} download>Download again</a> : null}</p>}
          </div> : null}
        </section>
      </div>

      <section className="panel pubText" aria-labelledby={id+"-text"}>
        <div className="pubTextHead">
          <div><h2 id={id+"-text"}>Text for {limits.label}</h2>
            <p className="pubSaved" role="status" data-publishing-saved={saving}>{saving==="saving" ? "Saving…" : saving==="unsaved" ?
              held.length ? "Not saved: a field is over its limit" : "Unsaved changes" : saving==="error" ? <>Not saved: {saveError}{" "}
                <button type="button" className="linkButton" onClick={() => void flush()}>Try again</button></> : <><Check size={13}/> Saved</>}</p></div>
          <div className="actions">
            <CopyButton all name="all" label="All text" text={everything}/>
            <button type="button" className="primary" data-publishing-generate disabled={writing || !!blocked} onClick={() => setDialog(true)}>
              {generated ? <RefreshCw size={15}/> : <Sparkles size={15}/>} {generateLabel}</button>
          </div>
        </div>
        {blocked ? <p className="hint" data-publishing-generate-reason>{blocked}</p> :
          !generated && !writing ? <p className="hint">Gemini writes from this clip&apos;s words only, after you confirm. You can also write every field yourself.</p> : null}
        {writing ? <p className="pubBusy pubWriting" role="status" data-publishing-writing><LoaderCircle size={16} className="pubSpin"/>
          Writing… {state.job && jobActive ? state.job.state==="cancelling" ? "Cancelling" : state.job.state==="queued" ?
            state.job.stage==="waiting-for-quota" ? "Waiting for quota" : "Queued" : stageName(state.job.stage) : "Sending the request"}
          {state.job && jobActive && state.job.state!=="cancelling" ? <button type="button" className="linkButton" data-publishing-cancel
            onClick={() => { request(`jobs/${state.job?.id}/cancel`,"POST").catch(() => {}); }}>Cancel</button> : null}</p> : null}
        {failure ? <div role="alert" className="error" data-publishing-error><span><TriangleAlert size={14} aria-hidden="true"/> {failure}</span>
          <button type="button" className="button" data-publishing-retry disabled={writing} onClick={() => setDialog(true)}>Try again</button></div> : null}
        {state.stale.metadata ? <div className="notice pubStale" data-publishing-stale><span>{state.stale.reason}</span>
          <button type="button" className="button" data-publishing-generate-stale disabled={writing || !!blocked} onClick={() => setDialog(true)}>
            <RefreshCw size={14}/> Write again</button></div> : null}
        {generated?.warnings.length ? <div className="notice" data-publishing-warnings><strong>Check before publishing</strong>
          <ul>{generated.warnings.map(warning => <li key={warning}>{warning}</li>)}</ul></div> : null}

        <fieldset className="pubFields" disabled={writing} aria-busy={writing}>
          <div className="pubField" role="group" aria-labelledby={id+"-titles"}>
            <div className="pubFieldHead"><span className="pubLegend" id={id+"-titles"}>Titles</span>
              {pack.edited.includes("titles") ? <span className="tag" data-publishing-edited="titles"
                title="A new generation keeps this text unless you choose to replace it">Edited by you</span> : null}
              <span className="pubSpacer"/><small className="hint">Choose the one to publish</small></div>
            {draft.titles.map((value,index) => <div className="pubTitle" key={index} data-selected={pack.selectedTitle===index || undefined}>
              <input type="radio" name={id+"-title"} checked={pack.selectedTitle===index} aria-label={`Publish title ${index+1}`}
                data-publishing-title-choice={index} onChange={() => void choose({selectedTitle:index})}/>
              <input type="text" data-publishing-title={index} aria-label={`Title ${index+1}`} value={value} lang={lang} className={text}
                placeholder={`Title ${index+1}`} onChange={event => editTitle(index,event.target.value)}/>
              <Counter used={count(value.trim())} max={limits.titleMax}/>
              <CopyButton name={`title-${index}`} label={`title ${index+1}`} text={value.trim()}/>
            </div>)}
          </div>

          <Field name="description" label="Description" id={id+"-description"} edited={pack.edited.includes("description")} copy={draft.description.trim()}
            counter={<Counter used={count(draft.description)} max={limits.descriptionMax}/>}>
            <textarea id={id+"-description"} data-publishing-field="description" rows={8} value={draft.description} lang={lang} className={text}
              onChange={event => edit("description",event.target.value)}/>
          </Field>

          <Field name="hashtags" label="Hashtags" id={id+"-hashtags"} edited={pack.edited.includes("hashtags")} copy={hashtagList(draft.hashtags).join(" ")}
            counter={<Counter used={hashtagList(draft.hashtags).length} max={limits.hashtagsMax}/>} hint="Separate with spaces. Each one starts with #.">
            <input id={id+"-hashtags"} type="text" data-publishing-field="hashtags" value={draft.hashtags} lang={lang} className={text} spellCheck={false}
              placeholder="#shorts" onChange={event => edit("hashtags",event.target.value)} onBlur={() => tidy("hashtags")}/>
          </Field>

          <Field name="tags" label="Tags" id={id+"-tags"} edited={pack.edited.includes("tags")} copy={commaList(draft.tags).join(", ")}
            counter={<Counter used={count(commaList(draft.tags).join(","))} max={limits.tagsMaxChars}/>} hint="Separate with commas.">
            <textarea id={id+"-tags"} data-publishing-field="tags" rows={2} value={draft.tags} lang={lang} className={text}
              onChange={event => edit("tags",event.target.value)} onBlur={() => tidy("tags")}/>
          </Field>

          <Field name="keywords" label="Suggested search phrases" id={id+"-keywords"} edited={pack.edited.includes("keywords")}
            copy={lineList(draft.keywords).join("\n")} hint="Suggestions only. Clipr has no search-volume data. One phrase per line.">
            <textarea id={id+"-keywords"} data-publishing-field="keywords" rows={4} value={draft.keywords} lang={lang} className={text}
              onChange={event => edit("keywords",event.target.value)}/>
          </Field>

          <Field name="pinnedComment" label="Pinned comment" id={id+"-pinned"} edited={pack.edited.includes("pinnedComment")} copy={draft.pinnedComment.trim()}
            counter={<Counter used={count(draft.pinnedComment)} max={limits.pinnedCommentMax}/>}>
            <textarea id={id+"-pinned"} data-publishing-field="pinnedComment" rows={3} value={draft.pinnedComment} lang={lang} className={text}
              onChange={event => edit("pinnedComment",event.target.value)}/>
          </Field>

          <div className="pubField">
            <div className="pubFieldHead"><span className="pubLegend">Thumbnail headline suggestions</span>
              {pack.edited.includes("thumbnailHeadlines") ? <span className="tag" data-publishing-edited="thumbnailHeadlines"
                title="A new generation keeps this text unless you choose to replace it">Edited by you</span> : null}</div>
            {draft.thumbnailHeadlines.length ? draft.thumbnailHeadlines.map((line,index) => <div className="pubTitle pubHeadlineRow" key={index}
              data-selected={!!line.trim() && line.trim()===headlineText.trim() || undefined}>
              <input type="text" data-publishing-headline-suggestion={index} aria-label={`Thumbnail headline ${index+1}`} value={line} lang={lang} className={text}
                onChange={event => editHeadline(index,event.target.value)}/>
              <Counter used={count(line.trim())} max={limits.headlineMax}/>
              <button type="button" className="button pubCopy" data-publishing-use-headline={index} disabled={!line.trim()}
                title="Use this as the thumbnail headline" onClick={() => setHeadline(line.trim())}>Use</button>
            </div>) : <p className="hint">Suggestions appear here when the text is written. You can type a headline in the thumbnail section at any time.</p>}
          </div>

          <Field name="attribution" label="Source attribution" id={id+"-attribution"} edited={pack.edited.includes("attribution")} copy={draft.attribution.trim()}
            hint={NOT_PERMISSION}>
            <input id={id+"-attribution"} type="text" data-publishing-field="attribution" value={draft.attribution} maxLength={500} lang={lang} className={text}
              onChange={event => edit("attribution",event.target.value)}/>
          </Field>

          <Field name="sourceChannel" label="Source channel name" id={id+"-channel"} edited={false} copy={draft.sourceChannel.trim()}
            hint="Clipr does not know the source channel unless you type it here. It is used in the attribution the next time the text is written.">
            <input id={id+"-channel"} type="text" data-publishing-field="sourceChannel" value={draft.sourceChannel} maxLength={120} lang={lang} className={text}
              placeholder={state.source.title ? `Channel of “${state.source.title}”` : "Channel the video came from"}
              onChange={event => edit("sourceChannel",event.target.value)}/>
          </Field>
        </fieldset>

        {generated ? <p className="pubGenerated" data-publishing-generated={generated.cacheHit ? "reused" : "written"} data-generated-at={generated.at}>
          {[generated.cacheHit ? "Reused saved text · no request" : null,generated.model,
            !generated.cacheHit && generated.usage?.total ? `${generated.usage.total.toLocaleString()} tokens` : null,
            !generated.cacheHit && generated.seconds ? `${generated.seconds.toFixed(1)} s` : null,
            generated.at ? `written ${new Date(generated.at*1000).toLocaleString(undefined,{month:"short",day:"numeric",hour:"numeric",minute:"2-digit"})}` : null,
            generated.kept?.length ? `kept your edits to ${generated.kept.map(name => (FIELD_NAMES[name] ?? name).toLowerCase()).join(", ")}` : null,
          ].filter(Boolean).join(" · ")}</p> : null}
      </section>
    </div>
    {dialog ? <GenerateDialog edited={pack.edited} again={!!generated} run={replaceEdited => void generate(replaceEdited)}
      dismiss={() => setDialog(false)}/> : null}
  </section>;
}

type BrandDraft = Omit<Brand,"id" | "hasLogo" | "defaultHashtags"> & {id: string | null; hasLogo: boolean; hashtags: string};
const brandDraft = (brand: Brand): BrandDraft => ({id:brand.id,name:brand.name,channelName:brand.channelName ?? "",
  defaultLanguage:brand.defaultLanguage ?? "ml",hashtags:(brand.defaultHashtags ?? []).join(" "),descriptionFooter:brand.descriptionFooter ?? "",
  attributionFormat:brand.attributionFormat ?? "",thumbnail:{...DEFAULT_STYLE,...brand.thumbnail},isDefault:!!brand.isDefault,hasLogo:!!brand.hasLogo});
const NEW_BRAND: BrandDraft = {id:null,name:"",channelName:"",defaultLanguage:"ml",hashtags:"#shorts",descriptionFooter:"",
  attributionFormat:"Source: {title} · {channel} · {url}",thumbnail:DEFAULT_STYLE,isDefault:false,hasLogo:false};

/** Settings: the channels the owner publishes under. A profile supplies the default language, hashtags, description
 *  footer, attribution line and thumbnail style of a clip's publishing package. */
export function BrandProfiles({request}: {request: Request}) {
  const id = useId();
  const [brands,setBrands] = useState<Brand[] | null>(null);
  const [fonts,setFonts] = useState<Font[]>([]);
  const [draft,setDraft] = useState<BrandDraft | null>(null);
  const [note,setNote] = useState("");
  const [failed,setFailed] = useState(false);
  const [busy,setBusy] = useState(false);
  const [confirmDelete,setConfirmDelete] = useState(false);
  const [logoVersion,setLogoVersion] = useState(0);

  /** Read the profiles again and open `select` (or the default one). */
  const load = useCallback(async (select?: string) => {
    const found = (await request<{brands: Brand[]}>("publishing/brands")).brands;
    setBrands(found);
    const open = found.find(brand => brand.id===select) ?? found.find(brand => brand.isDefault) ?? found[0];
    setDraft(open ? brandDraft(open) : {...NEW_BRAND});
  },[request]);
  useEffect(() => {
    load().catch((failure: Error) => { setFailed(true); setNote(failure.message); });
    request<Options>("publishing/options").then(options => setFonts(options.fonts ?? [])).catch(() => {});
  },[load,request]);

  const act = async (action: () => Promise<string>) => {
    setBusy(true); setNote(""); setFailed(false);
    try { setNote(await action()); }
    catch (failure) { setFailed(true); setNote(message(failure,"The profile could not be saved.")); }
    finally { setBusy(false); }
  };
  const set = (patch: Partial<BrandDraft>) => { setDraft(previous => previous ? {...previous,...patch} : previous); setNote(""); setFailed(false); };
  const save = () => draft ? act(async () => {
    const body = {name:draft.name.trim(),channelName:draft.channelName.trim(),defaultLanguage:draft.defaultLanguage,
      defaultHashtags:hashtagList(draft.hashtags),descriptionFooter:draft.descriptionFooter,attributionFormat:draft.attributionFormat.trim(),
      thumbnail:draft.thumbnail,isDefault:draft.isDefault};
    const stored = draft.id ? await request<Brand>(`publishing/brands/${draft.id}`,"PUT",body) : await request<Brand>("publishing/brands","POST",body);
    await load(stored.id);
    return "Saved.";
  }) : Promise.resolve();

  return <div className="panel brandProfiles" data-brand-profiles><h2>Brand profiles</h2>
    <p className="hint">A profile holds a channel&apos;s defaults for the publishing package: language, hashtags, description footer,
      attribution line and thumbnail style. Each clip can choose its profile.</p>
    {!brands || !draft ? failed ? <p className="hint" role="alert">{note}</p> : <LoadingState label="Loading brand profiles"/> : <>
      <div className="brandPick">
        <label>Profile<select value={draft.id ?? ""} data-brand-select disabled={busy} onChange={event => {
          const chosen = brands.find(brand => brand.id===event.target.value);
          if (chosen) { setDraft(brandDraft(chosen)); setNote(""); setFailed(false); setConfirmDelete(false); }
        }}>
          {draft.id===null ? <option value="">New profile (not saved yet)</option> : null}
          {brands.map(brand => <option key={brand.id} value={brand.id}>{brand.name}{brand.isDefault ? " (default)" : ""}</option>)}</select></label>
        <button type="button" className="button" data-brand-new disabled={busy || draft.id===null} onClick={() => {
          setDraft({...NEW_BRAND,isDefault:!brands.length}); setNote(""); setFailed(false); setConfirmDelete(false); }}><Plus size={15}/> New profile</button>
      </div>
      <form className="brandForm" onSubmit={event => { event.preventDefault(); void save(); }}>
        <label>Profile name<input type="text" data-brand-name required maxLength={80} value={draft.name} onChange={event => set({name:event.target.value})}/></label>
        <label>Channel name<input type="text" data-brand-channel maxLength={120} value={draft.channelName} onChange={event => set({channelName:event.target.value})}/></label>
        <label>Default language<select data-brand-language value={draft.defaultLanguage} onChange={event => set({defaultLanguage:event.target.value as Language})}>
          {FALLBACK_LANGUAGES.map(language => <option key={language.id} value={language.id}>{language.label}</option>)}</select></label>
        <label>Default hashtags<input type="text" data-brand-hashtags value={draft.hashtags} spellCheck={false} placeholder="#shorts"
          onChange={event => set({hashtags:event.target.value})}/>
          <small className="hint">Added to every clip&apos;s hashtags. Separate with spaces; 15 at most.</small></label>
        <label className="brandWide">Description footer<textarea data-brand-footer rows={3} maxLength={1500} value={draft.descriptionFooter}
          onChange={event => set({descriptionFooter:event.target.value})}/>
          <small className="hint">Added under every description, as you write it here.</small></label>
        <label className="brandWide">Attribution format<input type="text" data-brand-attribution maxLength={300} value={draft.attributionFormat}
          onChange={event => set({attributionFormat:event.target.value})}/>
          <small className="hint">Placeholders: <code>{"{title}"}</code> <code>{"{channel}"}</code> <code>{"{url}"}</code>. A placeholder with no
            value is left out. {NOT_PERMISSION}</small></label>
        <fieldset className="brandWide brandStyle"><legend>Thumbnail style</legend>
          <StyleControls value={draft.thumbnail} onChange={thumbnail => set({thumbnail})} fonts={fonts}/></fieldset>
        <div className="brandWide brandLogo" data-brand-logo={draft.hasLogo ? "set" : "none"}>
          <span className="pubLabel" id={id+"-logo"}>Logo</span>
          {draft.id===null ? <p className="hint">Save the profile first, then add its logo.</p> : <>
            {draft.hasLogo ? <img src={`/api/publishing/brands/${draft.id}/logo?v=${logoVersion}`} alt={`Logo of ${draft.name}`} width={56} height={56}/> : null}
            <input type="file" accept="image/png,.png" aria-labelledby={id+"-logo"} data-brand-logo-file disabled={busy} onChange={event => {
              const file = event.target.files?.[0];
              const field = event.target;
              if (!file || !draft.id) return;
              const profile = draft.id;
              void act(async () => {
                const form = new FormData();
                form.set("file",file);
                try { await request(`publishing/brands/${profile}/logo`,"POST",form); } finally { field.value = ""; }
                setLogoVersion(value => value+1);
                setDraft(previous => previous && previous.id===profile ? {...previous,hasLogo:true} : previous);
                return "Logo added.";
              });
            }}/>
            {draft.hasLogo ? <button type="button" className="button" data-brand-logo-remove disabled={busy} onClick={() => {
              const profile = draft.id;
              void act(async () => {
                await request(`publishing/brands/${profile}/logo`,"DELETE");
                setDraft(previous => previous && previous.id===profile ? {...previous,hasLogo:false} : previous);
                return "Logo removed.";
              });
            }}><Trash2 size={14}/> Remove logo</button> : null}
            <p className="hint">A PNG of 2 MB or less. It is drawn in a corner of the thumbnail.</p></>}
        </div>
        <label className="check brandWide"><input type="checkbox" data-brand-default checked={draft.isDefault}
          onChange={event => set({isDefault:event.target.checked})}/> Use by default for new publishing packages</label>
        <div className="actions brandWide">
          <button className="primary" data-brand-save disabled={busy || !draft.name.trim()}>{draft.id===null ? "Create profile" : "Save profile"}</button>
          {draft.id!==null ? confirmDelete ? <span className="actions" data-brand-delete-confirm>
            <span>Delete “{draft.name}”? Clips that used it fall back to the default profile.</span>
            <button type="button" className="button danger" data-brand-delete-yes disabled={busy} onClick={() => {
              const profile = draft.id;
              setConfirmDelete(false);
              void act(async () => { await request(`publishing/brands/${profile}`,"DELETE"); await load(); return "Profile deleted."; });
            }}>Delete</button>
            <button type="button" className="button" onClick={() => setConfirmDelete(false)}>Cancel</button></span> :
            <button type="button" className="button danger" data-brand-delete disabled={busy} onClick={() => setConfirmDelete(true)}><Trash2 size={14}/> Delete</button> :
            <button type="button" className="button" disabled={busy || !brands.length} onClick={() => void load().catch(() => {})}>Cancel</button>}
          {note ? <span className={failed ? "brandNote failed" : "brandNote"} role={failed ? "alert" : "status"} data-brand-note>{note}</span> : null}
        </div>
      </form>
    </>}
  </div>;
}
