"use client";

import { useEffect, useId, useRef, useState, useSyncExternalStore, type ReactNode } from "react";
import { Check, CircleAlert, Clock3, Film, LoaderCircle, Monitor, Moon, Sun, X } from "lucide-react";
import { useTheme } from "next-themes";

const states: Record<string, string> = {
  "waiting-for-quota": "Waiting for quota", "selecting-clips": "Analysing",
  "planning": "Planning", "building-transcript": "Building transcript", "finding-highlights": "Finding highlights", "rendering-media": "Rendering",
  "downloading-source": "Downloading", "building-clips": "Building clips", queued: "Queued", running: "Processing",
  completed: "Completed", failed: "Failed", cancelled: "Cancelled", cancelling: "Cancelling",
  approved: "Approved", rejected: "Rejected", pending: "Undecided", draft: "Draft",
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

export const stageName = (stage: string) => states[stage] ?? stage.replaceAll("-"," ");

export type Progress = {
  startedAt: number | null; endedAt: number | null; elapsedSeconds: number | null;
  stages: {stage: string; startedAt: number; endedAt: number | null}[];
  units: {label: string; done: number; total: number; unit: string} | null; percent: number | null;
  stagedBytes: number | null; bytesPerSecond: number | null; remainingSeconds: number | null; reused: number | null;
};

export function megabytes(bytes: number) {
  // Decimal units, as Finder and Explorer show file sizes (UIX-030).
  return bytes>=1e9 ? (bytes/1e9).toFixed(2)+" GB" : (bytes/1e6).toFixed(bytes>=100e6 ? 0 : 1)+" MB";
}

/** Spoken length such as "1 h 4 min", "3 min 05 s" or "42 s". */
export function span(seconds: number) {
  const s = Math.max(0,Math.round(seconds));
  if (s>=3600) return `${Math.floor(s/3600)} h ${Math.floor(s%3600/60)} min`;
  if (s>=60) return `${Math.floor(s/60)} min ${String(s%60).padStart(2,"0")} s`;
  return `${s} s`;
}

/** "2 of 4 parts", "20.0 MB of 80.4 MB downloaded" or "0:14 of 0:56 rendered". */
export function unitText(units: NonNullable<Progress["units"]>) {
  if (units.unit==="MiB") return `${megabytes(units.done*2**20)} of ${megabytes(units.total*2**20)} downloaded`;
  if (units.unit==="seconds") {
    const clock = (s: number) => `${Math.floor(s/60)}:${String(Math.floor(s%60)).padStart(2,"0")}`;
    return `${clock(units.done)} of ${clock(units.total)} rendered`;
  }
  return `${units.label}: ${units.done} of ${units.total} ${units.unit}`;
}

/** A job's measured progress (UIX-017). Values come from the job's stored events only: a stage without a measure
 *  shows an indeterminate bar, never an invented percentage. The elapsed time ticks locally while the job runs. */
export function JobProgress({progress, state, stage, compact = false}: {progress?: Progress; state: string; stage: string; compact?: boolean}) {
  const running = ["running","cancelling"].includes(state);
  const [now,setNow] = useState(() => Date.now()/1000);
  useEffect(() => {
    if (!running) return;
    const timer = setInterval(() => setNow(Date.now()/1000),1000);
    return () => clearInterval(timer);
  },[running]);
  if (!progress) return null;
  const elapsed = progress.startedAt===null ? null : running ? Math.max(0,now-progress.startedAt) : progress.elapsedSeconds;
  const determinate = progress.percent!==null && running;
  const label = state==="queued" ? (stage==="waiting-for-quota" ? "Waiting for quota" : "Queued") : stageName(stage);
  const facts = [
    // A finished job may have done its last parts between progress reports: a stale count would mislead.
    progress.units && running ? unitText(progress.units) : null,
    progress.stagedBytes!==null && progress.units?.unit!=="MiB" ? (progress.stagedBytes>0 ? `${megabytes(progress.stagedBytes)} downloaded` : running ? "Preparing download" : null) : null,
    progress.bytesPerSecond && running ? `${megabytes(progress.bytesPerSecond)}/s` : null,
    elapsed!==null ? `${span(elapsed)} elapsed` : null,
    progress.remainingSeconds!==null && running ? `about ${span(progress.remainingSeconds)} left (estimate)` : null,
    progress.reused ? `${progress.reused} cached ${progress.reused===1 ? "part" : "parts"} reused` : null,
  ].filter(Boolean);
  return <div className={compact ? "jobProgress compact" : "jobProgress"} data-job-progress={determinate ? "determinate" : running ? "indeterminate" : state}>
    {running || state==="queued" ? <div className="progressTrack" role="progressbar" aria-label={label}
      aria-valuemin={determinate ? 0 : undefined} aria-valuemax={determinate ? 100 : undefined}
      aria-valuenow={determinate ? progress.percent ?? undefined : undefined}
      aria-valuetext={determinate ? `${progress.percent}%` : state==="queued" ? "Waiting to start" : "In progress, length unknown"}>
      <i style={determinate ? {width:`${progress.percent}%`} : undefined} data-indeterminate={!determinate && running ? true : undefined}/>
    </div> : null}
    <div className="progressFacts">{determinate ? <strong>{progress.percent}%</strong> : null}<span>{facts.join(" · ")}</span></div>
    {!compact && (progress.stages.length>1 || running && progress.stages.length) ? <ol className="stageList" aria-label="Stages">{progress.stages.map((item,index) => {
      const done = item.endedAt!==null && (index<progress.stages.length-1 || state==="completed");
      return <li key={item.stage+index} data-done={done || undefined} data-current={!done && running || undefined}>
        {done ? <Check size={12}/> : running && index===progress.stages.length-1 ? <LoaderCircle size={12}/> : <CircleAlert size={12}/>}
        {stageName(item.stage)}{item.endedAt!==null ? <small>{span(item.endedAt-item.startedAt)}</small> : null}</li>;
    })}</ol> : null}
  </div>;
}
