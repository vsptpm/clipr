"use client";

import { useEffect, useId, useRef, useState, useSyncExternalStore, type ReactNode } from "react";
import { Check, CircleAlert, Clock3, Film, LoaderCircle, Monitor, Moon, Sun, X } from "lucide-react";
import { useTheme } from "next-themes";

const states: Record<string, string> = {
  "waiting-for-quota": "Waiting for quota", "selecting-clips": "Analysing",
  "planning": "Planning", "building-transcript": "Building transcript", "finding-highlights": "Finding highlights", "rendering-media": "Rendering", queued: "Queued", running: "Processing",
  completed: "Completed", failed: "Failed", cancelled: "Cancelled", cancelling: "Cancelling",
  approved: "Approved", rejected: "Rejected", pending: "Needs review", draft: "Draft",
};

export function StatusPill({state, stage}: {state?: string; stage?: string}) {
  const key = stage && stage in states ? stage : state || "draft";
  const tone = key==="completed" || key==="approved" ? "success" : key==="failed" || key==="rejected" ? "danger" :
    key==="draft" || key==="cancelled" || key==="pending" ? "neutral" : "active";
  const Icon = tone==="success" ? Check : tone==="danger" ? CircleAlert : tone==="active" ? Clock3 : null;
  return <span className={`statusPill ${tone}`}>{Icon ? <Icon size={12}/> : null}{states[key] || key}</span>;
}

const appearances = [["light","Light",Sun],["dark","Dark",Moon],["system","System",Monitor]] as const;
const never = () => () => {};

/** Light, Dark or System. The stored choice is only known in the browser, so nothing is marked selected on the server. */
export function AppearanceSwitcher({labels = false}: {labels?: boolean}) {
  const {theme,setTheme} = useTheme();
  const mounted = useSyncExternalStore(never,() => true,() => false);
  return <div className="appearance" role="group" aria-label="Appearance">
    {appearances.map(([id,name,Icon]) => <button type="button" key={id} aria-pressed={mounted && theme===id}
      aria-label={labels ? undefined : `${name} appearance`} title={labels ? undefined : name} onClick={() => setTheme(id)}>
      <Icon size={15}/>{labels ? name : null}</button>)}
  </div>;
}

export function EmptyState({title, children}: {title: string; children?: ReactNode}) {
  return <div className="empty"><Film size={24}/><strong>{title}</strong>{children ? <span>{children}</span> : null}</div>;
}

export function LoadingState({label}: {label: string}) {
  return <div className="loadingState" role="status"><LoaderCircle size={17}/>{label}</div>;
}

export type Confirmation = {title: string; description: string; action: string; danger?: boolean; acknowledgment?: string; run: () => void};

export function ConfirmDialog({value, dismiss}: {value: Confirmation; dismiss: () => void}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const cancel = useRef<HTMLButtonElement>(null);
  const id = useId();
  const [acknowledged,setAcknowledged] = useState(false);
  // A modal dialog focuses its first control, which is Close. Start on the safe choice instead.
  useEffect(() => { dialog.current?.showModal(); cancel.current?.focus(); }, []);
  return <dialog ref={dialog} className="dialog" aria-labelledby={id} onClose={dismiss} onClick={event => {
    if (event.target===event.currentTarget) dialog.current?.close();
  }}>
    <div className="dialogBody">
      <header className="sectionHead"><h2 id={id}>{value.title}</h2>
        <button className="iconButton" title="Close" aria-label="Close" onClick={() => dialog.current?.close()}><X size={18}/></button></header>
      <p>{value.description}</p>
      {value.acknowledgment ? <label><input type="checkbox" checked={acknowledged}
        onChange={event => setAcknowledged(event.target.checked)}/> {value.acknowledgment}</label> : null}
      <div className="actions">
        <button ref={cancel} className="button" onClick={() => dialog.current?.close()}>Cancel</button>
        <button className={value.danger ? "button danger" : "primary"} disabled={!!value.acknowledgment && !acknowledged} onClick={() => {
          dialog.current?.close(); value.run();
        }}>{value.action}</button>
      </div>
    </div>
  </dialog>;
}

export function InspectorTabs({panels}: {panels: {name: string; content: ReactNode}[]}) {
  const [selected,setSelected] = useState(0);
  const id = useId();
  return <>
    <div className="inspectorTabs" role="tablist" aria-label="Editing controls">
      {panels.map(({name},index) => <button type="button" role="tab" key={name}
        id={`${id}-tab-${index}`} aria-controls={`${id}-panel-${index}`}
        aria-selected={index===selected} tabIndex={index===selected ? 0 : -1}
        onClick={() => setSelected(index)} onKeyDown={event => {
          const order = ["ArrowLeft","ArrowRight","Home","End"].indexOf(event.key);
          if (order<0) return;
          event.preventDefault();
          const last = panels.length-1;
          const next = [index===0 ? last : index-1,index===last ? 0 : index+1,0,last][order];
          setSelected(next);
          document.getElementById(`${id}-tab-${next}`)?.focus();
        }}>{name}</button>)}
    </div>
    {panels.map(({name,content},index) => <div className="inspectorPanel" key={name}
      role="tabpanel" id={`${id}-panel-${index}`} aria-labelledby={`${id}-tab-${index}`}
      hidden={index!==selected}>{content}</div>)}
  </>;
}

export function clock(time: number, precise = false) {
  const safe = Math.max(0, Number.isFinite(time) ? time : 0);
  const divisor = precise ? 100 : 1;
  const rounded = Math.floor(safe*divisor+1e-7);
  const mins = Math.floor(rounded/(60*divisor));
  const secs = (rounded%(60*divisor))/divisor;
  return `${mins}:${secs.toFixed(precise ? 2 : 0).padStart(precise ? 5 : 2,"0")}`;
}

export function TimeRuler({duration, playhead, seek, children}: {
  duration: number; playhead: number; seek?: (time: number) => void; children?: ReactNode;
}) {
  const [zoom,setZoom] = useState(100);
  const tracks = useRef<HTMLDivElement>(null);
  function scrub(event: React.PointerEvent<HTMLDivElement>) {
    const bounds = tracks.current?.getBoundingClientRect();
    if (!seek || !bounds || duration<=0 || event.button!==0) return;
    const strip = event.currentTarget;
    const at = (x: number) => seek(Math.min(duration,Math.max(0,(x-bounds.left)/bounds.width*duration)));
    const move = (next: PointerEvent) => at(next.clientX);
    const stop = () => {
      strip.removeEventListener("pointermove",move);
      strip.removeEventListener("pointerup",stop);
      strip.removeEventListener("pointercancel",stop);
    };
    strip.setPointerCapture(event.pointerId);
    strip.addEventListener("pointermove",move);
    strip.addEventListener("pointerup",stop);
    strip.addEventListener("pointercancel",stop);
    at(event.clientX);
  }
  return <div className="timeRuler">
    <div className="rulerScroll" tabIndex={zoom>100 ? 0 : undefined} aria-label="Scrollable timeline">
      <div style={{width:`${zoom}%`}}>
        <div className="rulerLabels" aria-hidden="true" data-scrub={seek && duration>0 ? true : undefined}
          title={seek ? "Output time · drag to scrub" : "Output time"} onPointerDown={scrub}>{[0,.25,.5,.75,1].map(fraction => <span key={fraction}>{clock(duration*fraction)}</span>)}</div>
        <div className="rulerTracks" ref={tracks}>
          {children}
          <i aria-hidden="true" className="rulerPlayhead" style={{left: `${duration ? Math.min(100,100*playhead/duration) : 0}%`}}/>
        </div>
      </div>
    </div>
    <div className="rulerControl"><span>{clock(playhead,true)}</span><input aria-label="Timeline playhead" type="range" min={0}
      max={Math.max(duration,0)} step="any" disabled={!seek || duration<=0}
      value={Math.min(Math.max(playhead,0),Math.max(duration,0))} onChange={event => seek?.(event.target.valueAsNumber)}/>
      <span>{clock(duration,true)}</span>
      <select aria-label="Timeline zoom" value={zoom} onChange={event => setZoom(Number(event.target.value))}>
        {[100,150,200,300,400].map(value => <option value={value} key={value}>{value}%</option>)}</select></div>
  </div>;
}
