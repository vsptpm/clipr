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
    const control = target?.closest("button,a,summary,input,[role=tab],[role=slider]");
    if (key==="k" || key===" " && !control) { event.preventDefault(); actions.toggle?.(); }
    else if ((key==="arrowleft" || key==="arrowright") && !target?.closest("input,[role=tab],[role=slider]")) {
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

type Panels = {rail: boolean; inspector: boolean};

/** Which side panels are open. Remembered in this browser. */
export function usePanels() {
  const [panels,setPanels] = useState<Panels>(() => {
    try { return {rail:true,inspector:true,...JSON.parse(localStorage.getItem("clipr-editor-panels") || "{}")}; }
    catch { return {rail:true,inspector:true}; }
  });
  const toggle = (name: keyof Panels) => setPanels(old => {
    const next = {...old,[name]:!old[name]};
    try { localStorage.setItem("clipr-editor-panels",JSON.stringify(next)); } catch { /* Private browsing. */ }
    return next;
  });
  return [panels,toggle] as const;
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
export const layoutHint = (mode: string) => LAYOUT_CHOICES.find(([id]) => id===mode)?.[2] ?? "";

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
