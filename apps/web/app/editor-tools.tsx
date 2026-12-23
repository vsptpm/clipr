"use client";

import { useCallback, useEffect, useEffectEvent, useRef, useState, type PointerEvent as ReactPointerEvent, type RefObject } from "react";
import { Keyboard } from "lucide-react";

/** Editor history. Calls that share a `group` merge into one undo step: every move of one drag
 *  (`drag:` groups), or keystrokes in one field within a short pause. */
export function useHistory<T>(initial: T, limit = 80) {
  const [state,setState] = useState({past:[] as T[],present:initial,future:[] as T[]});
  const last = useRef<{group: string; at: number} | null>(null);
  const set = useCallback((next: T | ((current: T) => T), group?: string) => {
    const now = Date.now();
    const merge = !!group && last.current?.group===group && (group.startsWith("drag:") || now-last.current.at<900);
    last.current = group ? {group,at:now} : null;
    setState(old => {
      const present = typeof next==="function" ? (next as (current: T) => T)(old.present) : next;
      if (present===old.present) return old;
      return merge ? {...old,present,future:[]} : {past:[...old.past.slice(1-limit),old.present],present,future:[]};
    });
  },[limit]);
  const undo = useCallback(() => {
    last.current = null;
    setState(old => old.past.length ? {past:old.past.slice(0,-1),present:old.past[old.past.length-1],future:[old.present,...old.future]} : old);
  },[]);
  const redo = useCallback(() => {
    last.current = null;
    setState(old => old.future.length ? {past:[...old.past,old.present],present:old.future[0],future:old.future.slice(1)} : old);
  },[]);
  return {present:state.present,set,undo,redo,canUndo:state.past.length>0,canRedo:state.future.length>0};
}

/** UIX-004: report when undo has brought the draft back to the very state the editor opened with, so the owner of the
 *  unsaved-changes flag can clear it. Undo restores the opening object itself, so identity is the test; retyping the
 *  old values by hand is still an edit. */
export function useCleanAtStart<T>(present: T, initial: T, onClean?: () => void) {
  const clean = useEffectEvent(() => onClean?.());
  useEffect(() => { if (present===initial) clean(); },[present,initial]);
}

/** Follow one pointer from press to release. `move` starts after a small threshold so a click stays a click. */
export function dragGesture(event: ReactPointerEvent<HTMLElement>, move: (dx: number, x: number) => void,
  end?: (moved: boolean) => void) {
  if (event.button!==0) return;
  const element = event.currentTarget, origin = event.clientX, pointer = event.pointerId;
  let moved = false;
  element.setPointerCapture(pointer);
  const onMove = (next: PointerEvent) => {
    if (next.pointerId!==pointer) return;
    if (Math.abs(next.clientX-origin)>4) moved = true;
    if (moved) move(next.clientX-origin,next.clientX);
  };
  const stop = (next: PointerEvent) => {
    if (next.pointerId!==pointer) return;
    element.removeEventListener("pointermove",onMove);
    element.removeEventListener("pointerup",stop);
    element.removeEventListener("pointercancel",stop);
    end?.(moved);
  };
  element.addEventListener("pointermove",onMove);
  element.addEventListener("pointerup",stop);
  element.addEventListener("pointercancel",stop);
}

type Actions = {
  toggle?: () => void; seekBy?: (seconds: number) => void; remove?: () => void;
  undo: () => void; redo: () => void; save: () => void;
};

/** Editor shortcuts. Typing in a field keeps the browser's own behaviour, except Save. */
export function useEditorShortcuts(actions: Actions) {
  const handle = useEffectEvent((event: KeyboardEvent) => {
    if (event.defaultPrevented) return;
    const target = event.target instanceof HTMLElement ? event.target : null;
    const key = event.key.toLowerCase();
    const command = event.ctrlKey || event.metaKey;
    const modal = document.querySelector("dialog[open]");
    // The browser's own Save Page is never wanted here, even while a dialog holds the editor.
    if (command && key==="s") { event.preventDefault(); if (!modal) actions.save(); return; }
    if (modal) return;
    if (target?.closest("input:not([type=checkbox]):not([type=radio]):not([type=range]),textarea,select,[contenteditable=true]")) return;
    if (command && (key==="z" || key==="y")) {
      event.preventDefault();
      if (key==="y" || event.shiftKey) actions.redo(); else actions.undo();
      return;
    }
    if (command || event.altKey) return;
    // A focused control keeps Space and the arrows for itself.
    const control = target?.closest("button,a,summary,input,[role=tab],[role=slider],[role=separator]");
    if (key==="k" || key===" " && !control) { event.preventDefault(); actions.toggle?.(); }
    // UIX-003: the arrows seek only from the page itself, never while a button, link, summary or other control has focus.
    else if ((key==="arrowleft" || key==="arrowright") && !control) {
      event.preventDefault();
      actions.seekBy?.((key==="arrowleft" ? -1 : 1)*(event.shiftKey ? 5 : 1));
    } else if (key==="delete" && actions.remove &&
      // Delete acts on the selection only from the page or from the selected segment itself, never from another control.
      (!control || target?.closest(".storySegments button[aria-pressed=true],.segmentBlock[data-selected=true] .segmentBody"))) {
      event.preventDefault(); actions.remove();
    }
  });
  useEffect(() => {
    const listener = (event: KeyboardEvent) => handle(event);
    window.addEventListener("keydown",listener);
    return () => window.removeEventListener("keydown",listener);
  },[]);
}

export const commandKey = () => typeof navigator!=="undefined" && /Mac|iPhone|iPad/.test(navigator.platform) ? "⌘" : "Ctrl";

export function ShortcutHelp({story}: {story: boolean}) {
  const command = commandKey();
  const rows: [string,string][] = [
    ["Space or K","Play or pause"],["← →","Seek 1 s (Shift: 5 s)"],
    [`${command}+Z`,"Undo"],[`${command}+Shift+Z`,"Redo"],[`${command}+S`,"Save changes"],
    ...(story ? [["Delete","Remove selected segment"] as [string,string]] : []),
    ["← → on a trim handle","Trim 0.1 s (Shift: 1 s)"],
  ];
  return <details className="menu shortcuts">
    <summary className="iconButton" aria-label="Keyboard shortcuts" title="Keyboard shortcuts"><Keyboard size={17}/></summary>
    <div><dl>{rows.map(([keys,action]) => <div key={keys}><dt><kbd>{keys}</kbd></dt><dd>{action}</dd></div>)}</dl>
      <p className="hint">Shortcuts pause while you type in a field.</p></div>
  </details>;
}

type Panels = {rail: boolean; inspector: boolean; railWidth: number; inspectorWidth: number};
const PANEL_DEFAULTS: Panels = {rail:true,inspector:true,railWidth:220,inspectorWidth:340};
/** Width limits for the resizable side panels, in pixels (UIX-046). */
export const PANEL_LIMITS = {railWidth:[150,380],inspectorWidth:[285,600]} as const;

/** The preview keeps at least this width beside the side panels; the editor chrome (sidebar, handles) takes about CHROME. */
export const MONITOR_MIN = 360;
const CHROME = 70+14+8;
const STACKED = 850;        // at or below this width the inspector moves under the preview (studio.css)

/** Fit the remembered widths into the window: shrink the inspector, then the rail, never below their minimums. */
export function fitPanels(panels: Panels, viewport: number) {
  const open = (name: "rail" | "inspector") => panels[name];
  const [railLow,railHigh] = PANEL_LIMITS.railWidth, [inspectorLow,inspectorHigh] = PANEL_LIMITS.inspectorWidth;
  let rail = Math.min(railHigh,Math.max(railLow,panels.railWidth)), inspector = Math.min(inspectorHigh,Math.max(inspectorLow,panels.inspectorWidth));
  if (viewport>STACKED) {
    const budget = viewport-CHROME-MONITOR_MIN;
    let over = (open("rail") ? rail : 0)+(open("inspector") ? inspector : 0)-budget;
    if (over>0 && open("inspector")) { const cut = Math.min(over,inspector-inspectorLow); inspector -= cut; over -= cut; }
    if (over>0 && open("rail")) rail -= Math.min(over,rail-railLow);
  }
  const room = (other: number) => viewport>STACKED ? viewport-CHROME-MONITOR_MIN-other : Infinity;
  return {...panels,railWidth:rail,inspectorWidth:inspector,
    railMax:Math.max(railLow,Math.min(railHigh,room(open("inspector") ? inspector : 0))),
    inspectorMax:Math.max(inspectorLow,Math.min(inspectorHigh,room(open("rail") ? rail : 0)))};
}

/** Which side panels are open and how wide they are. Remembered in this browser; shown fitted to the window. */
export function usePanels() {
  const [panels,setPanels] = useState<Panels>(() => {
    try { return {...PANEL_DEFAULTS,...JSON.parse(localStorage.getItem("clipr-editor-panels") || "{}")}; }
    catch { return PANEL_DEFAULTS; }
  });
  const [viewport,setViewport] = useState(() => typeof window==="undefined" ? 1440 : window.innerWidth);
  useEffect(() => {
    const measure = () => setViewport(window.innerWidth);
    measure();
    window.addEventListener("resize",measure);
    return () => window.removeEventListener("resize",measure);
  },[]);
  const store = (next: Panels) => { try { localStorage.setItem("clipr-editor-panels",JSON.stringify(next)); } catch { /* Private browsing. */ } };
  const toggle = (name: "rail" | "inspector") => setPanels(old => {
    const next = {...old,[name]:!old[name]};
    store(next);
    return next;
  });
  const fitted = fitPanels(panels,viewport);
  const resize = (name: "railWidth" | "inspectorWidth", width: number) => setPanels(old => {
    const [low] = PANEL_LIMITS[name];
    const high = name==="railWidth" ? fitted.railMax : fitted.inspectorMax;
    const next = {...old,railWidth:fitted.railWidth,inspectorWidth:fitted.inspectorWidth,[name]:Math.round(Math.min(high,Math.max(low,width)))};
    store(next);
    return next;
  });
  return [fitted,toggle,resize] as const;
}

/** A drag or keyboard handle between two editor panels (UIX-046). Arrow keys move it 16 px, Shift 64 px. */
export function Splitter({label, value, min, max, onResize, invert = false, hidden}: {
  label: string; value: number; min: number; max: number; onResize: (width: number) => void; invert?: boolean; hidden?: boolean;
}) {
  return <div className="splitter" role="separator" aria-orientation="vertical" aria-label={label} tabIndex={0} hidden={hidden}
    aria-valuenow={value} aria-valuemin={min} aria-valuemax={max} title={`${label}: drag, or use the arrow keys`}
    onPointerDown={event => {
      const origin = value;
      dragGesture(event,dx => onResize(origin+(invert ? -dx : dx)));
    }}
    onKeyDown={event => {
      // Home and End go to the narrowest and widest the window allows.
      if (event.key==="Home" || event.key==="End") { event.preventDefault(); onResize(event.key==="Home" ? min : max); return; }
      const direction = event.key==="ArrowLeft" ? -1 : event.key==="ArrowRight" ? 1 : 0;
      if (!direction) return;
      event.preventDefault();
      onResize(value+(invert ? -direction : direction)*(event.shiftKey ? 64 : 16));
    }}/>;
}

/** Layout choices in the words the owner uses, with what each does to the people in the shot (sprint 16). */
export const LAYOUT_CHOICES: [string, string, string][] = [
  ["auto","Automatic crop","Crops only where everyone in the shot fits; otherwise shows the whole picture over a blurred background, or a split for two people far apart."],
  ["fit","Blurred background","The whole picture, nobody cropped out, over a blurred copy of itself. No black bars."],
  ["split","Split screen","Two people stacked, one per half. Captions sit on the join so they cover neither face."],
  ["full-frame","Full picture","The whole picture with black bars above and below."],
  ["center","Manual crop","A fixed portrait crop at the position you choose. People outside it are cut out."],
  ["track","Follow one face","The crop follows the main face. Others may be cut out."],
];
/** RFM-013: the clip's cuts with `framing` applied to each. Cuts on a layout chosen by hand (anything but Automatic)
 *  keep it unless `replaceManual`. Automatic is applied as `{mode: "auto"}` only, so every cut is planned from its own
 *  shots and nothing is copied as coordinates. Returns the new cuts and how many changed. */
export function applyLayoutToCuts<T extends {framing?: Framing}>(cuts: T[], framing: Framing, replaceManual: boolean): {cuts: T[]; changed: number; kept: number} {
  const {planned: _shown, ...chosen} = framing;
  const target: Framing = framing.mode==="auto" ? {mode:"auto"} : chosen;
  let changed = 0, kept = 0;
  const next = cuts.map(cut => {
    const mode = cut.framing?.mode;
    const same = JSON.stringify(cut.framing ?? {})===JSON.stringify(target);
    if (same) return cut;
    if (mode && mode!=="auto" && !replaceManual) { kept += 1; return cut; }
    changed += 1;
    return {...cut, framing:{...target}};
  });
  return {cuts:next, changed, kept};
}
export const layoutHint = (mode: string) => LAYOUT_CHOICES.find(([id]) => id===mode)?.[2] ?? "";

/** Automatic crop and Follow one face need the local face detector. Without it both export the whole picture over a
 *  blurred background, so say so where the layout is chosen instead of leaving it to be discovered (RFM-017). */
export function FaceDetectorNote({mode, ready}: {mode: string; ready?: boolean}) {
  if (ready!==false || mode!=="auto" && mode!=="track") return null;
  return <p className="notice" role="status" data-face-detector-note>The face detector is not set up on this computer, so this
    layout exports the whole picture over a blurred background. Choose Manual crop to pick the crop yourself.</p>;
}

/** The split-screen layout as the export builds it (UIX-027): each half scales the source to cover a 1080 × 960
 *  panel and crops around the chosen subject (`left` for the top half, `right` for the bottom), with the export's
 *  vertical headroom. Drawn from the one preview video, so sound and time stay with it. */
export function SplitPreview({media, framing}: {media: RefObject<HTMLVideoElement | null>; framing?: {left?: number; right?: number; headroom?: number}}) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const left = framing?.left ?? .25, right = framing?.right ?? .75, headroom = framing?.headroom ?? .4;
  useEffect(() => {
    const video = media.current;
    if (!video) return;
    let frame = 0;
    const draw = () => {
      const target = canvas.current, context = target?.getContext("2d");
      if (!target || !context || video.readyState<2 || !video.videoWidth) return;
      const width = target.width, height = target.height/2;
      for (const [index,centre] of [left,right].entries()) {
        const scale = Math.max(width/video.videoWidth,height/video.videoHeight);
        const sw = width/scale, sh = height/scale;
        const sx = Math.min(Math.max(video.videoWidth*centre-sw/2,0),video.videoWidth-sw);
        const sy = (video.videoHeight-sh)*headroom;
        context.drawImage(video,sx,sy,sw,sh,0,index*height,width,height);
      }
    };
    const loop = () => { draw(); if (!video.paused && !video.ended) frame = requestAnimationFrame(loop); };
    const start = () => { cancelAnimationFrame(frame); frame = requestAnimationFrame(loop); };
    const events = ["loadeddata","seeked","timeupdate"] as const;
    events.forEach(name => video.addEventListener(name,draw));
    video.addEventListener("play",start);
    draw();
    if (!video.paused) start();
    return () => {
      cancelAnimationFrame(frame);
      events.forEach(name => video.removeEventListener(name,draw));
      video.removeEventListener("play",start);
    };
  },[media,left,right,headroom]);
  return <canvas ref={canvas} className="splitPreview" width={360} height={640} data-split-preview
    role="img" aria-label="Split screen preview: the top and bottom halves as they will be exported"/>;
}

/** Rebuild captions from the saved transcript, offered inside the editor's Captions tab (UIX-022). */
export type RebuildCaptions = {blocked: boolean; run: () => void};

/** A framing as saved or as the export plans it. Story keyframes and whole-picture ranges are in source seconds;
 *  a highlight's are relative to its start. */
export type Framing = { mode: string; centre?: number; left?: number; right?: number; headroom?: number;
  keyframes?: [number, number][]; fitRanges?: [number, number][]; planned?: boolean };
export type LayoutPlan = { framing: Framing; startSeconds: number; endSeconds: number; note?: string | null };
export type PlanLayout = (timeline: object, refresh?: boolean) => Promise<{ plans: Record<string, LayoutPlan>; elapsedSeconds: number }>;
/** Reads Automatic plans saved when they were calculated; never tracks faces (RFM-010). */
export type SavedLayout = (timeline: object) => Promise<{ plans: Record<string, LayoutPlan> }>;

/** Horizontal crop position of a 9:16 window for a centre or keyframed crop, as an object-position value. */
export function cropPosition(framing: Framing | undefined, time: number, aspect: number) {
  if (!framing || !["center","track"].includes(framing.mode)) return undefined;
  const points = framing.keyframes;
  let centre = framing.centre ?? .5;
  if (points?.length) {
    const next = points.findIndex(([at])=>time<at);
    if (next===-1) centre = points[points.length-1][1];
    else if (next===0) centre = points[0][1];
    else {
      const [[a,x],[b,y]] = points.slice(next-1,next+1);
      centre = x+(y-x)*(time-a)/(b-a);
    }
  }
  const width = Math.min(1,(9/16)/aspect);
  return width<1 ? `${100*Math.max(0,Math.min(1,(centre-width/2)/(1-width)))}% 50%` : "center";
}

/** True where the planned layout shows the whole picture over a blurred background at this time. */
export function showsWholePicture(framing: Framing | undefined, time: number) {
  return framing?.mode==="fit" || !!framing?.fitRanges?.some(([a,b]) => a<=time && time<b);
}

/** The plan for one cut, only while the cut still has the times it was planned for. */
export function planFor(plans: Record<string, LayoutPlan>, key: string, start: number, end: number) {
  const plan = plans[key];
  return plan && Math.abs(plan.startSeconds-start)<1e-6 && Math.abs(plan.endSeconds-end)<1e-6 ? plan : undefined;
}

export function describePlan(framing: Framing) {
  if (framing.mode==="split") return "Split screen: two people, one per half";
  if (framing.mode==="fit") return "Blurred background: no crop keeps everyone in frame";
  if (framing.mode==="track" && framing.fitRanges?.length)
    return `Crop that follows the group, with the whole picture in ${framing.fitRanges.length} ${framing.fitRanges.length===1 ? "shot" : "shots"}`;
  if (framing.mode==="track") return "Crop that follows the face";
  return "Centre crop";
}

type AutomaticCuts = { framing?: { mode: string }; segments?: { framing?: { mode: string } }[] };

/** True when a highlight, or any cut of a story, is saved as Automatic. */
export function hasAutomatic(timeline: AutomaticCuts) {
  return timeline.segments ? timeline.segments.some(segment => segment.framing?.mode==="auto") : timeline.framing?.mode==="auto";
}

/** The saved Automatic plans that still match this timeline's cuts (RFM-010), read once per timeline. Nothing is calculated:
 *  a cut without a matching saved plan stays "not calculated". */
export function useSavedLayout(savedLayout: SavedLayout | undefined, timeline: AutomaticCuts | undefined) {
  const [loaded,setLoaded] = useState<{key: string; plans: Record<string, LayoutPlan>}>();
  const key = savedLayout && timeline && hasAutomatic(timeline) ? JSON.stringify(timeline) : "";
  useEffect(() => {
    if (!key || !savedLayout) return;
    let live = true;
    savedLayout(JSON.parse(key)).then(result => { if (live) setLoaded({key,plans:result.plans}); }, () => {});
    return () => { live = false; };
  },[key,savedLayout]);
  return key && loaded?.key===key ? loaded.plans : {};
}

/** A highlight or story cut with its Automatic plan drawn in place, while the plan matches its times. Preview only. */
export function withPlan<T extends { framing?: object; startSeconds: number; endSeconds: number }>(item: T,
  plans: Record<string, LayoutPlan>, key: string): T {
  const plan = (item.framing as Framing | undefined)?.mode==="auto" ? planFor(plans,key,item.startSeconds,item.endSeconds) : undefined;
  return plan ? {...item,framing:{...plan.framing,planned:true}} : item;
}

/** Asks the API what Automatic will do for the draft's cuts (UIX-029). Plans are kept per cut and times. Plans saved for
 *  the opened timeline are shown as well (RFM-010); a new calculation takes their place. */
export function useLayoutPlan(planLayout?: PlanLayout, savedLayout?: SavedLayout, initial?: AutomaticCuts) {
  const [calculated,setPlans] = useState<Record<string, LayoutPlan>>({});
  const [opened] = useState(initial);
  const saved = useSavedLayout(savedLayout,opened);
  const plans = {...saved,...calculated};
  const [state,setState] = useState<"idle" | "loading" | "error">("idle");
  const [error,setError] = useState("");
  const run = useCallback(async (timeline: object, refresh = false) => {
    if (!planLayout) return;
    setState("loading"); setError("");
    try {
      const result = await planLayout(timeline,refresh);
      setPlans(previous => ({...previous,...result.plans}));
      setState("idle");
    } catch (failure) {
      setState("error");
      setError(failure instanceof Error ? failure.message : "The automatic layout could not be planned");
    }
  },[planLayout]);
  return {plans,state,error,run,available:!!planLayout};
}

/** Under the Layout choice when it is Automatic: calculate the plan, or say what it will be. */
export function AutoLayoutPlan({planned, state, error, available, onPlan, onPlanAll, subject}: {planned?: LayoutPlan;
  state: "idle" | "loading" | "error"; error: string; available: boolean; onPlan: () => void;
  /** Story editors: recalculate every Automatic segment of the clip (RFM-012). */ onPlanAll?: () => void;
  /** Which cut this describes, e.g. "Segment 5". The panel follows the selected cut, not the playhead (RFM-011). */ subject?: string}) {
  return <div className="autoPlan" data-auto-plan={planned ? "planned" : state==="loading" ? "loading" : "not-planned"}>
    <p className="hint">{subject ? <strong data-auto-plan-subject>{subject}: </strong> : null}{planned ? <>{subject ? "planned" : "Planned"} for export as <strong>{describePlan(planned.framing)}</strong>.
      The preview shows it. Change the cut and it is planned again.</> :
      "Automatic layout is worked out from the faces in each shot. It has not been calculated for this cut yet, so the preview shows the whole picture."}</p>
    {available ? <div className="actions">
      <button className="button" type="button" data-plan-layout disabled={state==="loading"} onClick={onPlan}>
        {state==="loading" ? "Calculating layout…" : planned ? `Recalculate ${subject ? subject.toLowerCase() : "layout"}` : "Preview automatic layout"}</button>
      {onPlanAll ? <button className="button" type="button" data-plan-layout-all disabled={state==="loading"} onClick={onPlanAll}>
        Recalculate all automatic segments</button> : null}
    </div> : null}
    {planned || onPlanAll ? <p className="hint">Recalculating only re-reads the faces in the video. Captions, cut times, edits and approval stay as they are.</p> : null}
    {state==="error" ? <p className="error" role="alert">{error}</p> : null}
  </div>;
}

/** Badge names for layouts chosen by hand: the same words as the Layout choice. */
const MANUAL_LAYOUT: Record<string,string> = Object.fromEntries(LAYOUT_CHOICES.map(([id,label]) => [id,label]));

/** The layout shown at the playhead (RFM-011): which cut it belongs to and whether it is Automatic (planned or not
 *  calculated) or chosen by hand. `cut` names the segment at the playhead in a story, e.g. "Segment 6 of 6". */
export function LayoutBadge({framing, cut}: {framing?: Framing; cut?: string}) {
  const where = cut ? `${cut} · ` : "";
  if (framing?.mode==="auto") return <p className="layoutBadge" data-layout-unplanned data-playhead-layout="auto" title="Automatic layout has not been calculated for this cut. The preview shows the whole picture; calculate it under Layout.">{where}Automatic · not calculated</p>;
  if (framing?.planned) return <p className="layoutBadge" data-layout-planned data-playhead-layout={framing.mode}>{where}Automatic · {describePlan(framing).split(":")[0]}</p>;
  if (!cut) return null;
  const mode = framing?.mode ?? "full-frame";
  return <p className="layoutBadge" data-playhead-layout={mode}>{where}{MANUAL_LAYOUT[mode] ?? mode} (chosen)</p>;
}
