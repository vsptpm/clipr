"use client";

import { useEffect, useRef, useState } from "react";
import { Plus, Scissors } from "lucide-react";
import { CaptionCueList, CaptionReviewNotice, type Cue, type CaptionReview } from "./caption-review";
import { clock, InspectorTabs, TimeRuler } from "./studio-ui";

type Style = "minimal" | "karaoke" | "bold" | "dynamic";
export type Timeline = {
  title: string; startSeconds: number; endSeconds: number; captions?: Cue[];
  captionAppearance?: { template: Style; size?: number; position?: string; font?: string; color?: string; activeColor?: string; stroke?: number; shadow?: number; wrap?: string };
  framing?: { mode: "center" | "fit" | "split" | "track" | "auto" | "full-frame"; centre?: number; left?: number; right?: number };
  output?: { width: number; height: number; fps: number; crf?: number };
  normaliseAudio?: boolean;
};
export const styles: [Style, string][] = [
  ["minimal", "Minimal"], ["karaoke", "Karaoke"], ["bold", "Bold creator"], ["dynamic", "Dynamic emphasis"],
];

export function HighlightPlayback({source,timeline,seek,onPosition}: {
  source: string; timeline: Timeline;
  seek?: {time: number}; onPosition?: (time: number) => void;
}) {
  const media = useRef<HTMLVideoElement>(null);
  const [playing,setPlaying] = useState(false);
  const [error,setPlaybackError] = useState("");
  const [at,setAt] = useState(0);
  const {startSeconds,endSeconds} = timeline;
  const span = Math.max(0,endSeconds-startSeconds);

  useEffect(() => {
    const video = media.current;
    if (video && seek) video.currentTime=startSeconds+Math.min(span,Math.max(0,seek.time));
  },[seek,startSeconds,span]);

  useEffect(() => {
    const video = media.current;
    if (video && (video.currentTime<startSeconds || video.currentTime>=endSeconds)) {
      video.pause();
      video.currentTime=startSeconds;
    }
  },[startSeconds,endSeconds]);

  useEffect(() => {
    if (!playing) return;
    let frame = 0;
    function tick() {
      const video = media.current;
      if (!video || video.paused) return;
      if (!video.seeking && video.currentTime>=endSeconds) video.pause();
      else frame=requestAnimationFrame(tick);
    }
    frame=requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  },[playing,endSeconds]);

  function position(video: HTMLVideoElement) {
    const relative = Math.max(0,Math.min(span,video.currentTime-startSeconds));
    setAt(relative);
    onPosition?.(relative);
  }

  async function toggle() {
    const video = media.current;
    if (!video) return;
    if (!video.paused) { video.pause(); return; }
    if (video.currentTime<startSeconds || video.currentTime>=endSeconds) video.currentTime=startSeconds;
    try { await video.play(); }
    catch { setPlaybackError("The local source could not be played."); }
  }

  const captions = timeline.captions?.filter(cue=>cue.start<=at && at<cue.end);
  const spoken = captions?.find(cue=>cue.textMode!=="overlay");
  const overlay = captions?.find(cue=>cue.textMode==="overlay");
  return <div className="storyPlayback">
    <div className={`sourceMonitor framing-${timeline.framing?.mode ?? "center"}`}>
      <video ref={media} src={source} playsInline preload="metadata" aria-label="Source highlight preview"
        onLoadedMetadata={event => { event.currentTarget.currentTime=startSeconds; }}
        onTimeUpdate={event => position(event.currentTarget)} onSeeked={event => position(event.currentTarget)}
        onPlay={() => setPlaying(true)} onPause={() => setPlaying(false)}
        onError={() => setPlaybackError("The source video could not be opened.")}/>
      {spoken ? <p className={`sourceCaption caption-${timeline.captionAppearance?.position ?? "lower"}`}>{spoken.text}</p> : null}
      {overlay ? <p className="sourceCaption sourceOverlay">{overlay.text}</p> : null}
    </div>
    <div className="monitorControls"><button className="button" type="button" disabled={span<=0} onClick={() => void toggle()}>
      {playing ? "Pause" : "Play source highlight"}</button><span>{clock(at,true)} / {clock(span,true)}</span></div>
    {error ? <p className="error" role="alert">{error}</p> : null}
  </div>;
}

export function HighlightEditor({ initial, generatedCaptions, duration, source, videoId, review, warning, busy, onDirty, onSave, onStory }: {
  initial: Timeline; generatedCaptions: Cue[]; duration: number; busy: boolean;
  source?: string; videoId: string; review?: CaptionReview | null; warning?: string;
  onDirty: () => void;
  onSave: (timeline: Timeline) => Promise<void>; onStory: (timeline: Timeline) => Promise<void>;
}) {
  const [draft, setDraft] = useState(initial);
  const [invalid, setInvalid] = useState("");
  const [playhead,setPlayhead] = useState(0);
  const [seek,setSeek] = useState<{time:number}>();
  const [selectedCue,setSelectedCue] = useState<number | null>(null);
  const change = (patch: Partial<Timeline>) => {
    onDirty();
    setDraft(old => ({...old,...patch}));
  };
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
    if (!draft.title.trim() || !(span>0 && draft.startSeconds>=0 && draft.endSeconds<=duration) ||
        captions?.some((cue) => !cue.text.trim() || !Number.isFinite(cue.start) || !Number.isFinite(cue.end) ||
        cue.start<0 || cue.end>span+1e-9 || cue.start>=cue.end)) {
      setInvalid("Set valid clip and caption times before saving."); return;
    }
    setInvalid("");
    const framing = changedTrim && draft.framing?.mode==="track" ? {mode:"track" as const} : draft.framing;
    void action({...draft,captions,framing});
  }
  const scrub = (time: number) => { setPlayhead(time); setSeek({time}); };
  const lastCueEnd = draft.captions?.at(-1)?.end || 0;
  const layout = <><label>Layout<select value={draft.framing?.mode || "center"}
    onChange={event => change({framing:{mode:event.target.value as NonNullable<Timeline["framing"]>["mode"]}})}>
    <option value="center">Centre crop</option><option value="full-frame">Full frame</option><option value="fit">Blurred fit</option>
    <option value="split">Two-person split</option><option value="track">Track one face</option><option value="auto">Automatic layout</option></select></label>
    {draft.framing?.mode==="split" ? <><label>Top subject<input type="range" min="0" max="1" step=".01" value={draft.framing.left ?? .25}
      onChange={event => change({framing:{mode:"split",left:event.target.valueAsNumber,right:draft.framing?.right}})}/></label>
      <label>Bottom subject<input type="range" min="0" max="1" step=".01" value={draft.framing.right ?? .75}
        onChange={event => change({framing:{mode:"split",left:draft.framing?.left,right:event.target.valueAsNumber}})}/></label></> :
      !draft.framing || draft.framing.mode==="center" ? <label>Horizontal crop centre<input type="range" min="0" max="1" step=".01"
        value={draft.framing?.centre ?? .5} onChange={event => change({framing:{mode:"center",centre:event.target.valueAsNumber}})}/></label> : null}
    <p className="hint">Tracking, split layout and other render treatments are applied during export.</p></>;
  const captions = <>
    <CaptionReviewNotice review={review}/>
    <label>Template<select value={appearance.template} onChange={event => setAppearance({template:event.target.value as Style})}>
      {styles.map(([id,name]) => <option key={id} value={id}>{name}</option>)}</select></label>
    <label>Position<select value={appearance.position || ""} onChange={event => setAppearance({position:event.target.value || undefined})}>
      <option value="">Template default</option><option value="upper">Upper safe area</option>
      <option value="middle">Middle</option><option value="lower">Lower safe area</option></select></label>
    <details className="formDisclosure">
      <summary>Advanced caption styling</summary><div className="formGrid">
        <label>Font family<input value={appearance.font ?? ""} placeholder="Default"
          onChange={event => setAppearance({font:event.target.value || undefined})}/></label>
        <label>Font size<input type="number" min={24} max={105} value={appearance.size ?? ""} placeholder="Default"
          onChange={event => setAppearance({size:event.target.value ? event.target.valueAsNumber : undefined})}/></label>
        <label>Line wrapping<select value={appearance.wrap || "smart"} onChange={event => setAppearance({wrap:event.target.value})}>
          <option value="smart">Smart</option><option value="even">Balanced lower line</option></select></label>
        <label>Text colour<input type="color" value={appearance.color || "#ffffff"} onChange={event => setAppearance({color:event.target.value})}/></label>
        <label>Active word colour<input type="color" value={appearance.activeColor || "#ffff00"}
          onChange={event => setAppearance({activeColor:event.target.value})}/></label>
        <label>Stroke<input type="number" min={0} max={12} value={appearance.stroke ?? ""} placeholder="Default"
          onChange={event => setAppearance({stroke:event.target.value ? event.target.valueAsNumber : undefined})}/></label>
        <label>Shadow<input type="number" min={0} max={10} value={appearance.shadow ?? ""} placeholder="Default"
          onChange={event => setAppearance({shadow:event.target.value ? event.target.valueAsNumber : undefined})}/></label>
      </div>
    </details>
    <CaptionCueList cues={draft.captions} max={Math.max(span,0)} selected={selectedCue} change={setCue}
      seek={(index,cue) => { setSelectedCue(index); scrub(cue.start); }}
      remove={index => { setSelectedCue(null); change({captions:draft.captions?.filter((_,i) => i!==index)}); }}/>
    <div className="actions">
      {!draft.captions && generatedCaptions.length ? <button className="button" type="button"
        onClick={() => change({captions:generatedCaptions.map(cue => ({
          ...cue,start:Math.round(cue.start*1000)/1000,end:Math.round(cue.end*1000)/1000}))})}>Load rendered captions</button> : null}
      <button className="button" type="button" disabled={lastCueEnd>=span} onClick={() =>
        change({captions:[...(draft.captions || []),{start:lastCueEnd,end:Math.min(lastCueEnd+2,span),text:""}]})}>
        <Plus size={15}/> Add cue</button>
    </div>
  </>;

  return <form className="editorWorkspace editor highlightEditor" noValidate onSubmit={event => {event.preventDefault(); submit(onSave);}}>
    <div className="editorBar"><div><h1>{draft.title || "Untitled highlight"}</h1><span>Highlight · {clock(span,true)}</span></div>
      <div className="actions"><button className="button" type="button" disabled={busy} onClick={() => submit(onStory)}>Convert to story</button>
        <button className="primary" disabled={busy}>Save changes</button></div>
    </div>
    {invalid ? <p className="error" role="alert">{invalid}</p> : null}
    <div className="editorPanels">
      <aside className="segmentRail" aria-label="Segments"><h2>Source cut</h2>
        <div className="singleSegment"><Scissors size={16}/><div><strong>Highlight</strong>
          <small>{clock(draft.startSeconds,true)}–{clock(draft.endSeconds,true)}</small></div></div>
      </aside>
      <section className="editMonitor" aria-label="Draft preview">
        <header><h2>Preview</h2><span>9:16</span></header>
        {source ? <HighlightPlayback source={source} timeline={draft} seek={seek} onPosition={setPlayhead}/> :
          <iframe title="YouTube segment preview" allowFullScreen src={`https://www.youtube.com/embed/${videoId}?start=${Math.floor(draft.startSeconds)}&end=${Math.ceil(draft.endSeconds)}`}/>}
      </section>
      <aside className="inspector" aria-label="Inspector">
        <InspectorTabs panels={[
          {name:"Video",content:<><label>Title<input value={draft.title} onChange={event => change({title:event.target.value})}/></label>
            <div className="formGrid">{(["startSeconds","endSeconds"] as const).map(key => <label key={key}>
              {key==="startSeconds" ? "Start (s)" : "End (s)"}<input type="number" min={0} max={duration} step="any"
                value={draft[key]} onChange={event => {
                  if (Number.isFinite(event.target.valueAsNumber)) change({[key]:event.target.valueAsNumber});
                }}/></label>)}</div>
            {warning ? <p className="editorialWarning">{warning}</p> : null}</>},
          {name:"Layout",content:layout},
          {name:"Captions",content:captions},
          {name:"Audio",content:<label className="check"><input type="checkbox" checked={!!draft.normaliseAudio}
            onChange={event => change({normaliseAudio:event.target.checked})}/> Normalise audio</label>},
        ]}/>
      </aside>
    </div>
    <section className="timelinePanel"><h2>Timeline <small>{clock(span,true)}</small></h2>
      <TimeRuler duration={Math.max(0,span)} playhead={playhead} seek={source ? scrub : undefined}>
        <div className="storyTrack"><div className="highlightTrack"><Scissors size={16}/> Highlight</div></div>
        <div className="captionTrack" role="group" aria-label="Caption track">{span>0 ? draft.captions?.map((cue,index) =>
          <i key={index} title={cue.text} style={{left:`${100*cue.start/span}%`,width:`${100*(cue.end-cue.start)/span}%`}}/>) : null}</div>
      </TimeRuler>
    </section>
  </form>;
}
