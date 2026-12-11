import { malayalamDisplay } from "./malayalam";
import { captionLines, needsMoreThanTwoLines, displayLinesAt, captionFit, captionScale, type CaptionFit, type CaptionMetrics } from "./caption-lines";
import metrics from "./caption-metrics.json";
import { type CSSProperties, useEffect, useState } from "react";
import { ChevronLeft, ChevronRight, LocateFixed, Trash2 } from "lucide-react";
import { TimeInput } from "./studio-ui";

export type CaptionMode = "verbatim" | "condensed" | "overlay";
type CaptionWord = { start: number; end: number; text: string; timing?: string };
export type Cue = { start: number; end: number; text: string; textMode?: CaptionMode; words?: CaptionWord[] };

/** Keep this source-boundary rule in sync with engine/captions.py. */
export function trimCue(cue: Cue, lower: number, upper: number): Cue | undefined {
  const start = Math.max(lower,cue.start), end = Math.min(upper,cue.end);
  if (start>=end) return;
  const epsilon = 1e-9;
  if (start<=cue.start+epsilon && end>=cue.end-epsilon) return cue;
  if (cue.textMode==="overlay") return {...cue,start,end,words:undefined};
  const words = cue.words;
  const compact = (text: string) => text.replace(/\s/gu,"");
  if (!words?.length || !words.every((word,index) => word && typeof word.text==="string" && word.text.trim()
    && (word.timing==="recognised" || word.timing==="audio-aligned")
    && Number.isFinite(word.start) && Number.isFinite(word.end) && word.start<word.end
    && word.start>=cue.start-epsilon && word.end<=cue.end+epsilon
    && (!index || words[index-1].end<=word.start+epsilon))
    || compact(words.map(word=>word.text).join(""))!==compact(cue.text)) return;
  const kept = words.filter(word=>word.start>=start-epsilon && word.end<=end+epsilon);
  if (kept.length) return {...cue,start:Math.max(start,kept[0].start),end:Math.min(end,kept[kept.length-1].end),
    words:kept,text:kept.map(word=>word.text.trim()).join(" ")};
}
export type CaptionReview = {
  reference: string;
  status: "review" | "matches-reference" | "unverified";
  findings: { kind: string; reference?: string[]; edited?: string[]; message?: string; reviewLevel?: string }[];
};

export function CaptionModeSelect({ mode, onChange }: {
  mode?: CaptionMode; onChange: (mode: CaptionMode) => void;
}) {
  return <select aria-label="Caption text mode" value={mode ?? "verbatim"}
    onChange={(event) => onChange(event.target.value as CaptionMode)}>
    <option value="verbatim">Verbatim dialogue</option>
    <option value="condensed">Condensed dialogue</option>
    <option value="overlay">Editorial overlay</option>
  </select>;
}

export function CaptionReviewNotice({ review }: { review?: CaptionReview | null }) {
  if (!review) return null;
  if (review.status==="unverified") return <p className="hint captionStatus" data-caption-wording="unverified">Wording unverified: attach a reference subtitle track to compare it.</p>;
  if (review.status==="matches-reference") return <p className="hint">Dialogue matches the supplied subtitle track. Source accuracy still needs review.</p>;
  return <details className="captionReview">
    <summary>Caption review · {review.findings.length} {review.findings.length===1 ? "finding" : "findings"}</summary>
    <p>Your caption edits are retained. {review.reference==="unavailable"
      ? "Review cue placement. No reference transcript is attached."
      : "Review the differences against the supplied reference."}</p>
    <ul>{review.findings.slice(0,12).map((finding,index) => <li key={index}>
      {finding.message || <>
        {finding.reviewLevel==="note" ? "Condensed dialogue · " : ""}
        {finding.kind.replaceAll("-"," ")}
        {finding.reference?.length ? ` · reference “${finding.reference.slice(0,16).join(" ")}”` : ""}
        {finding.edited?.length ? ` · edit “${finding.edited.slice(0,16).join(" ")}”` : ""}
      </>}
    </li>)}</ul>
    {review.findings.length>12 ? <p>{review.findings.length-12} more findings in the local review data.</p> : null}
  </details>;
}

export function CaptionCueList({cues,selected,current,seek,change,remove,max,now}: {
  cues?: Cue[]; selected: number | null; current?: number | null; seek: (index: number, cue: Cue) => void;
  change: (index: number, patch: Partial<Cue>) => void; remove: (index: number) => void; max: number;
  /** The playhead in the cues' own time, when the preview can play: offers "set to playhead" (UIX-047). */
  now?: number;
}) {
  if (!cues?.length) return <p className="hint">No editable cues. Add a cue or load captions from the last export.</p>;
  const at = selected ?? current ?? -1;
  const go = (index: number) => {
    seek(index,cues[index]);
    document.getElementById(`cue-text-${index}`)?.closest(".cue")?.scrollIntoView({block:"nearest"});
  };
  const here = now===undefined ? undefined : Math.round(now*1000)/1000;
  return <div className="cueList">
    <div className="cueNav"><span>{at>=0 ? `Cue ${at+1} of ${cues.length}` : `${cues.length} ${cues.length===1 ? "cue" : "cues"}`}</span>
      <button type="button" className="button" disabled={at<=0} onClick={() => go(at-1)}><ChevronLeft size={13}/>Previous cue</button>
      <button type="button" className="button" disabled={at>=cues.length-1} onClick={() => go(at+1)}>Next cue<ChevronRight size={13}/></button></div>
    {cues.map((cue,index) => <div className="cue" data-active={selected===index} data-current={current===index || undefined}
      data-outside={cue.end<=0 || cue.start>=max || undefined} key={index}>
    <button type="button" className="cueSelect" aria-pressed={selected===index}
      aria-label={`Seek to cue ${index+1}`} onClick={() => seek(index,cue)}>{index+1}</button>
    <div className="cueContent">
      <label className="sr-only" htmlFor={`cue-text-${index}`}>Cue {index+1} text</label>
      <textarea id={`cue-text-${index}`} rows={2} value={cue.text} onChange={event => change(index,{text:event.target.value})}/>
      <div className="cueTimes">
        {(["start","end"] as const).map(key => <div className="cueTime" key={key}><label>{key==="start" ? "Start (s)" : "End (s)"}
          <TimeInput label={`Cue ${index+1} ${key} seconds`} min={0} max={max} value={cue[key]}
            onChange={seconds => { if (seconds!==null) change(index,{[key]:seconds}); }}/></label>
          {here!==undefined ? <button type="button" className="iconButton small" aria-label={`Set cue ${index+1} ${key} to the playhead`}
            title={`Set ${key} to the playhead (${here})`} onClick={() => change(index,{[key]:here})}><LocateFixed size={14}/></button> : null}
        </div>)}
      </div>
      <div className="cueFooter"><CaptionModeSelect mode={cue.textMode} onChange={textMode => change(index,{textMode})}/>
        <button className="iconButton small" type="button" aria-label={`Remove cue ${index+1}`} title="Remove cue" onClick={() => remove(index)}><Trash2 size={14}/></button></div>
      {cue.end<=0 || cue.start>=max ? <p className="hint">Outside the current cut. It is not exported.</p> : null}
    </div>
  </div>)}</div>;
}

/** Where the server's automatic placement puts each cue. A highlight has `cues`, a story has `segments` by id. */
export type CaptionPlacement = {
  cues?: (string | null)[]; segments?: Record<string,(string | null)[]>; approximate?: boolean;
};
export type PlaceCaptions = (timeline: object, signal: AbortSignal) => Promise<CaptionPlacement>;
export type CaptionAppearance = { template?: string; position?: string; size?: number; stroke?: number; shadow?: number;
  /** CAP-023: the font Malayalam is drawn in. A clip that has it is fitted by measured widths; one without is laid out as before. */
  malayalamFont?: string };

/* The Malayalam caption fonts (engine/caption_metrics.py FONTS) and which are installed on this computer. A chosen font
   that is not installed is drawn, and measured, as the installed one: the export does the same. */
export const MALAYALAM_FONTS: [string, string][] = [["noto","Noto Sans Malayalam SemiBold"], ["sangam","Malayalam Sangam MN Bold"]];
type FontState = { installed: Record<string, boolean>; default: string };
let fontState: FontState = { installed: {noto: true, sangam: true}, default: "noto" };
let fontRequest: Promise<FontState> | null = null;
/** Which Malayalam caption fonts are installed here, asked once from the local API. */
export function useCaptionFonts(): FontState {
  const [state, setState] = useState(fontState);
  useEffect(() => {
    fontRequest ??= fetch("/api/settings/caption-fonts", {cache: "no-store"}).then(response => response.ok ? response.json() : fontState)
      .then((value: FontState) => (fontState = value)).catch(() => fontState);
    let current = true;
    void fontRequest.then(value => { if (current) setState(value); });
    return () => { current = false; };
  }, []);
  return state;
}
function resolvedFont(appearance: CaptionAppearance | undefined, fonts: FontState): string | null {
  const chosen = appearance?.malayalamFont;
  if (chosen!=="noto" && chosen!=="sangam") return null;
  if (fonts.installed[chosen]) return chosen;
  return ["sangam","noto"].find(other => fonts.installed[other]) ?? chosen;
}
const fitCache = new Map<string, CaptionFit>();
function fitFor(font: string | null, size: number, bold: boolean): CaptionFit | undefined {
  if (!font) return undefined;
  const key = `${font}:${size}:${bold}`;
  let fit = fitCache.get(key);
  if (!fit) fitCache.set(key, fit = captionFit(metrics as unknown as CaptionMetrics, size, font, bold));
  return fit;
}

/** Caption settings: the Malayalam font. Choosing one also turns on fitting by measured widths for the clip. */
export function MalayalamFontSelect({ value, onChange }: { value?: string; onChange: (font: string) => void }) {
  const fonts = useCaptionFonts();
  return <label>Malayalam font<select data-malayalam-font value={value ?? ""} onChange={event => { if (event.target.value) onChange(event.target.value); }}>
    {value ? null : <option value="">Malayalam Sangam MN Bold · earlier line fitting</option>}
    {MALAYALAM_FONTS.map(([id,label]) => <option key={id} value={id} disabled={!fonts.installed[id]}>
      {label}{fonts.installed[id] ? "" : " (not installed)"}</option>)}
  </select>
  <small className="hint">Lines are fitted to the real width of the chosen font, inside the caption margins. Caption text is not changed.</small></label>;
}

// Mirrors engine/caption_styles.py TEMPLATES (size, outline, shadow), so the preview draws what the export burns in.
const TEMPLATE_STYLE: Record<string,{size:number,stroke:number,shadow:number,bold:boolean}> = {
  minimal:{size:60,stroke:4,shadow:2,bold:false}, karaoke:{size:66,stroke:4,shadow:2,bold:false},
  bold:{size:80,stroke:6,shadow:3,bold:true}, dynamic:{size:72,stroke:5,shadow:2,bold:true},
};

/** One caption screen drawn as the export burns it in: the template's size and outline scaled to the monitor, the
 * export's margins, and the export's own break into two lines (sprint 19). */
export function CaptionScreen({ text, appearance, position, cue, at }: { text: string; appearance?: CaptionAppearance; position: string;
  cue?: Cue; at?: number }) {
  const own = TEMPLATE_STYLE[appearance?.template ?? "karaoke"] ?? TEMPLATE_STYLE.karaoke;
  const size = typeof appearance?.size==="number" ? appearance.size : own.size;
  const stroke = typeof appearance?.stroke==="number" ? appearance.stroke : own.stroke;
  const shadow = typeof appearance?.shadow==="number" ? appearance.shadow : own.shadow;
  // A cue too long for two lines is shown as the export shows it: consecutive two-line screens (CAP-018).
  const fonts = useCaptionFonts();
  const font = resolvedFont(appearance,fonts);
  const fit = fitFor(font,size,own.bold);
  const lines = ((cue && at!==undefined ? displayLinesAt(cue,at,size,fit) : null) ?? captionLines(text,size,fit)).map(malayalamDisplay);
  // One word wider than the safe area cannot be broken: only that screen is drawn smaller, as the export does (CAP-023).
  const drawn = Math.trunc(size*captionScale(lines,fit));
  return <p className={`sourceCaption caption-${position}${font ? ` caption-ml-${font}` : ""}`} data-caption-lines={lines.length}
    data-caption-font={font ?? "earlier"} data-caption-drawn-size={drawn}
    style={{"--caption-size":String(drawn),"--caption-stroke":String(stroke),"--caption-shadow":String(shadow),fontWeight:own.bold ? 700 : undefined} as CSSProperties}>
    {lines.join("\n")}</p>;
}
/** CC on the preview monitor (UIX-034). Hides captions in this preview only: nothing is saved, and the export still
 * burns in whatever the clip's caption settings say. */
export function CaptionToggle({ on, onChange }: { on: boolean; onChange: (on: boolean) => void }) {
  return <button type="button" className="ccToggle" data-cc-toggle aria-pressed={on} onClick={() => onChange(!on)}
    title={on ? "Hide captions in this preview. The export is not changed." : "Show captions in this preview."}
    aria-label="CC: captions in this preview">CC</button>;
}
const positionNames: Record<string,string> = {
  lower: "lower safe area", "lower-edge": "lower edge", upper: "upper safe area", "upper-edge": "upper edge",
  raised: "above the lower area", dropped: "below the upper area", middle: "middle",
};

/** The position the export uses for a cue: a named choice, the template's own, or the automatic one. */
export function captionPosition(appearance: CaptionAppearance | undefined, placed?: string | null, layout?: string) {
  // Export puts split-screen captions on the join between the two people unless a position was chosen (RFM-008).
  if (layout==="split" && !appearance?.position) return "seam";
  const own = appearance?.template==="bold" ? "middle" : "lower";
  if (appearance?.position==="auto") return placed || own;
  return appearance?.position || own;
}

export function CaptionPositionSelect({ value, onChange }: { value?: string; onChange: (value?: string) => void }) {
  return <label>Position<select value={value || ""} onChange={event => onChange(event.target.value || undefined)}>
    <option value="">Template default</option><option value="auto">Automatic, avoid the picture</option>
    <option value="upper">Upper safe area</option><option value="middle">Middle</option>
    <option value="lower">Lower safe area</option></select></label>;
}

/** Asks the server where automatic placement puts the cues of a draft. Export measures the same way. */
export function useCaptionPlacement(wanted: boolean, timeline: object, place?: PlaceCaptions) {
  const key = wanted && place ? JSON.stringify(timeline) : "";
  const [result,setResult] = useState<{key: string; placement?: CaptionPlacement; failed?: boolean}>({key:""});
  useEffect(() => {
    if (!key || !place) return;
    const controller = new AbortController();
    const timer = setTimeout(() => {
      place(JSON.parse(key) as object,controller.signal).then(placement => setResult({key,placement}))
        .catch(() => { if (!controller.signal.aborted) setResult({key,failed:true}); });
    },350);
    return () => { clearTimeout(timer); controller.abort(); };
  },[key,place]);
  const current = result.key===key ? result : undefined;
  return {placement:key ? current?.placement : undefined, working:Boolean(key) && !current, failed:Boolean(current?.failed)};
}

export function CaptionPlacementNote({ state, positions }: {
  state: ReturnType<typeof useCaptionPlacement>; positions?: (string | null)[];
}) {
  const used = [...new Set((positions ?? []).filter(Boolean) as string[])];
  return <p className="hint" role="status" data-placement={state.working ? "working" : state.failed ? "failed" : used.join(" ")}>
    {state.working ? "Measuring the picture…" : state.failed ? "Placement could not be measured. Export uses the template position."
      : used.length ? `Automatic: ${used.map(name => positionNames[name] ?? name).join(", then ")}.${state.placement?.approximate ? " Estimated until export sets the layout." : ""}`
      : "Automatic placement applies when the clip has captions."}</p>;
}

/** In the Captions tab: captions too long for one two-line screen, and whether the times are estimated (sprint 19). */
export function CaptionLayoutNotice({ cues, appearance }: { cues?: Cue[]; appearance?: CaptionAppearance }) {
  const own = TEMPLATE_STYLE[appearance?.template ?? "karaoke"] ?? TEMPLATE_STYLE.karaoke;
  const size = typeof appearance?.size==="number" ? appearance.size : own.size;
  const spoken = (cues ?? []).filter(cue => cue.text && cue.textMode!=="overlay");
  const fonts = useCaptionFonts();
  const fit = fitFor(resolvedFont(appearance,fonts),size,own.bold);
  const walls = spoken.filter(cue => needsMoreThanTwoLines(cue.text,size,fit)).length;
  const estimated = spoken.some(cue => (cue as Cue & {timing?: string}).timing==="estimated");
  if (!walls && !estimated) return null;
  return <div className="captionLayoutNotice">
    {walls ? <p className="captionWall" data-caption-wall={walls}><strong>{walls} of {spoken.length} captions are too long for one two-line screen.</strong>{" "}
      The preview and export show each as several two-line screens, with times shared by length. Rebuild captions times the screens to the speech; edited text is only replaced if you confirm.</p> : null}
    {estimated ? <p className="hint captionStatus" data-caption-timing="estimated" title="Each caption's time is shared out by the length of its phrase. Check it against the speech before exporting.">Timing estimated from phrase length, not aligned to words.</p> : null}
  </div>;
}
