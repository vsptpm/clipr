"use client";

import { useEffect, useImperativeHandle, useRef, useState, type Ref } from "react";
import { PanelLeft, PanelRight, Pause, Play, Plus, Redo2, RefreshCw, Scissors, TriangleAlert, Undo2 } from "lucide-react";
import { AutoLayoutPlan, commandKey, cropPosition, LAYOUT_CHOICES, LayoutBadge, FaceDetectorNote, layoutHint, PANEL_LIMITS, planFor, ShortcutHelp, showsWholePicture, SplitPreview,
  Splitter, useCleanAtStart, useEditorShortcuts, useHistory, useLayoutPlan, usePanels, type PlanLayout, type RebuildCaptions, type SavedLayout } from "./editor-tools";
import { SegmentTrack, type Edge } from "./segment-track";
import { PlayerBar, PlayHint, TheatreClose, useTheatre } from "./player-bar";
import { CaptionCueList, CaptionPlacementNote, CaptionPositionSelect, CaptionReviewNotice, captionPosition, trimCue, useCaptionPlacement,
  type Cue, type CaptionReview, type PlaceCaptions, CaptionScreen, CaptionLayoutNotice, CaptionToggle, MalayalamFontSelect } from "./caption-review";
import { clock, InspectorTabs, TimeInput, TimeRuler } from "./studio-ui";

type Style = "minimal" | "karaoke" | "bold" | "dynamic";
export type Timeline = {
  title: string; startSeconds: number; endSeconds: number; captions?: Cue[];
  captionAppearance?: { template: Style; size?: number; position?: string; font?: string; malayalamFont?: string; color?: string; activeColor?: string; stroke?: number; shadow?: number; wrap?: string };
  framing?: { mode: "center" | "fit" | "split" | "track" | "auto" | "full-frame"; centre?: number; left?: number; right?: number;
    headroom?: number; keyframes?: [number, number][]; fitRanges?: [number, number][]; planned?: boolean };
  output?: { width: number; height: number; fps: number; crf?: number };
  normaliseAudio?: boolean;
};
export const styles: [Style, string][] = [
  ["minimal", "Minimal"], ["karaoke", "Karaoke"], ["bold", "Bold creator"], ["dynamic", "Dynamic emphasis"],
];

// The server refuses a highlight shorter than one second.
const MINIMUM_CUT = 1;

/** Cues are timed from the start of the cut. Only the part inside the cut is shown and exported. */
function cuesInCut(cues: Cue[] | undefined, span: number) {
  return cues?.flatMap(cue => {
    const trimmed = trimCue(cue,0,span);
    return trimmed ? [trimmed] : [];
  });
}

export function HighlightPlayback({source,timeline,seek,onPosition,placed,ref}: {
  placed?: (string | null)[];
  source: string; timeline: Timeline;
  seek?: {time: number}; onPosition?: (time: number) => void; ref?: Ref<{toggle: () => void}>;
}) {
  const media = useRef<HTMLVideoElement>(null);
  const [playing,setPlaying] = useState(false);
  const [error,setPlaybackError] = useState("");
  const [showCaptions,setShowCaptions] = useState(true);
  const [at,setAt] = useState(0);
  const [theatre,setTheatre] = useTheatre();
  // Blurred background preview, as in the story editor: a small canvas of the current frame behind the picture.
  const backdrop = useRef<HTMLCanvasElement>(null);
  const [aspect,setAspect] = useState(16/9);
  // Planned Automatic layouts (UIX-029) are cut-relative: whole-picture shots and the crop follow the output time.
  const fitted = showsWholePicture(timeline.framing,at);
  // UIX-062: a Manual crop follows its position slider, as the story editor's preview and the export do.
  const crop = fitted ? undefined : cropPosition(timeline.framing?.keyframes?.length || timeline.framing?.mode==="center" ? timeline.framing : undefined,at,aspect);
  useEffect(()=>{
    const canvas = backdrop.current, video = media.current;
    if (!fitted || !canvas || !video) return;
    const draw = () => {
      const context = canvas.getContext("2d");
      if (!context || video.readyState<2 || !video.videoHeight) return;
      const scale = Math.max(canvas.width/video.videoWidth,canvas.height/video.videoHeight);
      const width = video.videoWidth*scale, height = video.videoHeight*scale;
      context.drawImage(video,(canvas.width-width)/2,(canvas.height-height)/2,width,height);
    };
    draw();
    // RFM-015: a paused seek changes the time before the frame is decoded, so draw again when the frame arrives.
    video.addEventListener("seeked",draw); video.addEventListener("loadeddata",draw);
    return () => { video.removeEventListener("seeked",draw); video.removeEventListener("loadeddata",draw); };
  },[fitted,at]);
  const shown = useRef(0);
  const {startSeconds,endSeconds} = timeline;
  const span = Math.max(0,endSeconds-startSeconds);

  useEffect(() => {
    const video = media.current;
    if (video && seek) video.currentTime=startSeconds+Math.min(span,Math.max(0,seek.time));
  },[seek,startSeconds,span]);

  useEffect(() => {
    const video = media.current;
    if (!video) return;
    if (video.paused) {
      // The playhead is an output time. When the cut moves under it, the picture follows, as the readout does.
      const target = startSeconds+Math.min(Math.max(0,endSeconds-startSeconds),shown.current);
      if (Math.abs(video.currentTime-target)>.001) video.currentTime=target;
    } else if (video.currentTime<startSeconds || video.currentTime>=endSeconds) {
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
    // Subtracting the cut start leaves binary noise (22.34+1.2-22.34 < 1.2), which would put a cue's own start outside it.
    const relative = Math.max(0,Math.min(span,Math.round((video.currentTime-startSeconds)*1e6)/1e6));
    shown.current = relative;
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

  useImperativeHandle(ref,() => ({toggle:() => void toggle()}));

  function scrub(time: number) {
    const video = media.current;
    if (video) video.currentTime = startSeconds+Math.min(span,Math.max(0,time));
  }

  const captions = timeline.captions?.flatMap((cue,index)=>{
    const trimmed = trimCue(cue,0,span);
    return trimmed && trimmed.start<=at && at<trimmed.end ? [{cue:trimmed,index}] : [];
  });
  const spoken = captions?.find(({cue})=>cue.textMode!=="overlay");
  const overlay = captions?.find(({cue})=>cue.textMode==="overlay");
  return <div className={theatre ? "storyPlayback theatre" : "storyPlayback"} data-theatre={theatre || undefined}>
    {theatre ? <TheatreClose onClose={() => setTheatre(false)}/> : null}
    <div className="monitorStage"><div className={`sourceMonitor framing-${timeline.framing?.mode ?? "center"}`}>
      {fitted ? <canvas ref={backdrop} className="fitBackdrop" width={90} height={160} aria-hidden="true"/> : null}
      {timeline.framing?.mode==="split" ? <SplitPreview media={media} framing={timeline.framing}/> : null}
      <LayoutBadge framing={timeline.framing}/>
      <video ref={media} src={source} playsInline preload="metadata" aria-label="Source highlight preview"
        style={crop ? {objectFit:"cover",objectPosition:crop} : fitted ? {objectFit:"contain"} : undefined}
        onLoadedMetadata={event => { const {videoWidth,videoHeight} = event.currentTarget; if (videoHeight) setAspect(videoWidth/videoHeight);
          event.currentTarget.currentTime=startSeconds; }}
        onTimeUpdate={event => position(event.currentTarget)} onSeeked={event => position(event.currentTarget)}
        onPlay={() => setPlaying(true)} onPause={() => setPlaying(false)} onClick={() => void toggle()}
        onError={() => setPlaybackError("The source video could not be opened.")}/>
      <PlayHint show={!playing && span>0}/>
      {timeline.captions?.some(cue => cue.textMode!=="overlay") ? <CaptionToggle on={showCaptions} onChange={setShowCaptions}/> : null}
      {spoken && showCaptions ? <CaptionScreen text={spoken.cue.text} cue={spoken.cue} at={at} appearance={timeline.captionAppearance}
        position={captionPosition(timeline.captionAppearance,placed?.[spoken.index],timeline.framing?.mode)}/> : null}
      {overlay ? <p className="sourceCaption sourceOverlay">{overlay.cue.text}</p> : null}
    </div></div>
    <PlayerBar media={media} playing={playing} at={at} length={span} playLabel="Play source highlight" disabled={span<=0}
      onToggle={() => void toggle()} onSeek={scrub} theatre={theatre} onTheatre={setTheatre}/>
    {error ? <p className="error" role="alert">{error}</p> : null}
  </div>;
}

export function HighlightEditor({ initial, generatedCaptions, duration, source, videoId, review, warning, busy, onDirty, onClean, onSave, onStory, onShots, placeCaptions, rebuild, planLayout, savedLayout, faceReady }: {
  faceReady?: boolean; placeCaptions?: PlaceCaptions; rebuild?: RebuildCaptions; planLayout?: PlanLayout; savedLayout?: SavedLayout;
  initial: Timeline; generatedCaptions: Cue[]; duration: number; busy: boolean;
  source?: string; videoId: string; review?: CaptionReview | null; warning?: string;
  onDirty: () => void;
  /** Undo has returned the draft to the timeline the editor opened with (UIX-004). */
  onClean?: () => void;
  onSave: (timeline: Timeline) => Promise<void>; onStory: (timeline: Timeline) => Promise<void>;
  onShots?: (timeline: Timeline) => Promise<void>;
}) {
  const history = useHistory(initial);
  const draft = history.present;
  useCleanAtStart(draft,initial,onClean);
  const [panels,togglePanel,resizePanel] = usePanels();
  const player = useRef<{toggle: () => void}>(null);
  const [invalid, setInvalid] = useState("");
  const [playhead,setPlayhead] = useState(0);
  const [seek,setSeek] = useState<{time:number}>();
  const [selectedCue,setSelectedCue] = useState<number | null>(null);
  // `group` merges one drag, or one field's quick keystrokes, into a single undo step.
  const change = (patch: Partial<Timeline>, group?: string) => {
    onDirty();
    history.set(old => {
      const next = {...old,...patch};
      // Cues are timed from the start of the cut. Moving the start keeps each cue on the same source moment,
      // so the preview, the caption track and the export stay in step. Nothing is discarded until export.
      const shift = next.startSeconds-old.startSeconds;
      if (shift && Number.isFinite(shift) && !("captions" in patch) && old.captions) {
        const relative = (time: number) => Math.round((time-shift)*1e9)/1e9;
        next.captions = old.captions.map(cue=>({...cue,start:relative(cue.start),end:relative(cue.end),
          words:cue.words?.map(word=>({...word,start:relative(word.start),end:relative(word.end)}))}));
      }
      return next;
    },group);
  };
  const appearance = draft.captionAppearance || {template:"karaoke" as const};
  const setAppearance = (patch: Partial<NonNullable<Timeline["captionAppearance"]>>) =>
    change({captionAppearance:{...appearance,...patch}},`appearance:${Object.keys(patch).join()}`);
  function setCue(index: number, patch: Partial<Cue>) {
    change({ captions: draft.captions?.map((cue,i) => i===index ? { ...cue,...patch,words:undefined } : cue) },
      `cue:${index}:${Object.keys(patch).join()}`);
  }
  const span = draft.endSeconds-draft.startSeconds;
  const shown = cuesInCut(draft.captions,Math.max(0,span));
  // Only what placement depends on is sent, so unrelated edits do not measure again.
  const layoutPlan = useLayoutPlan(planLayout,savedLayout,initial);
  const placement = useCaptionPlacement(appearance.position==="auto" && Boolean(source) && Boolean(shown?.length) && span>=MINIMUM_CUT,
    {title:draft.title,startSeconds:draft.startSeconds,endSeconds:draft.endSeconds,framing:draft.framing,
      captionAppearance:appearance,captions:shown?.map(({start,end,text,textMode}) => ({start,end,text,textMode}))},placeCaptions);
  function submit(action: (timeline: Timeline) => Promise<void>) {
    const changedTrim = draft.startSeconds!==initial.startSeconds || draft.endSeconds!==initial.endSeconds;
    if (!draft.title.trim() || !(span>0 && draft.startSeconds>=0 && draft.endSeconds<=duration) ||
        shown?.some((cue) => !cue.text.trim() || !Number.isFinite(cue.start) || !Number.isFinite(cue.end) || cue.start>=cue.end)) {
      setInvalid("Set valid clip and caption times before saving."); return;
    }
    setInvalid("");
    const framing = changedTrim && draft.framing?.mode==="track" ? {mode:"track" as const} : draft.framing;
    if (!busy) void action({...draft,captions:shown,framing});
  }
  const scrub = (time: number) => { setPlayhead(time); setSeek({time}); };
  function trim(_: string, edge: Edge, value: number, group: string) {
    const rounded = Math.round(value*100)/100;
    if (edge==="start") change({startSeconds:Math.max(0,Math.min(rounded,draft.endSeconds-MINIMUM_CUT))},group);
    else change({endSeconds:Math.min(duration,Math.max(rounded,draft.startSeconds+MINIMUM_CUT))},group);
  }
  function undo() { if (!history.canUndo) return; onDirty(); setInvalid(""); history.undo(); }
  function redo() { if (!history.canRedo) return; onDirty(); setInvalid(""); history.redo(); }
  const currentCue = draft.captions?.findIndex(cue => {
    const trimmed = trimCue(cue,0,span);
    return trimmed && trimmed.start<=playhead && playhead<trimmed.end;
  }) ?? -1;
  const command = commandKey();
  useEditorShortcuts({
    toggle:() => player.current?.toggle(),
    seekBy:delta => { if (source) scrub(Math.min(Math.max(0,span),Math.max(0,playhead+delta))); },
    undo,redo,save:() => submit(onSave),
  });
  const lastCueEnd = draft.captions?.at(-1)?.end || 0;
  const highlightPlan = draft.framing?.mode==="auto" ? planFor(layoutPlan.plans,"highlight",draft.startSeconds,draft.endSeconds) : undefined;
  const previewFraming = highlightPlan ? {...highlightPlan.framing,mode:highlightPlan.framing.mode as NonNullable<Timeline["framing"]>["mode"],planned:true} : draft.framing;
  const layout = <><label>Layout<select value={draft.framing?.mode || "center"}
    onChange={event => change({framing:{mode:event.target.value as NonNullable<Timeline["framing"]>["mode"]}})}>
    {LAYOUT_CHOICES.map(([id,label]) => <option key={id} value={id}>{label}</option>)}</select></label>
    <p className="hint" data-layout-hint>{layoutHint(draft.framing?.mode || "center")}</p>
    <FaceDetectorNote mode={draft.framing?.mode || "center"} ready={faceReady}/>
    {draft.framing?.mode==="split" ? <><label>Top subject<input type="range" min="0" max="1" step=".01" value={draft.framing.left ?? .25}
      onChange={event => change({framing:{mode:"split",left:event.target.valueAsNumber,right:draft.framing?.right}},"split-top")}/></label>
      <label>Bottom subject<input type="range" min="0" max="1" step=".01" value={draft.framing.right ?? .75}
        onChange={event => change({framing:{mode:"split",left:draft.framing?.left,right:event.target.valueAsNumber}},"split-bottom")}/></label></> :
      !draft.framing || draft.framing.mode==="center" ? <label>Horizontal crop centre<input type="range" min="0" max="1" step=".01"
        value={draft.framing?.centre ?? .5} onChange={event => change({framing:{mode:"center",centre:event.target.valueAsNumber}},"crop-centre")}/></label> : null}
    {draft.framing?.mode==="auto" && source ? <AutoLayoutPlan planned={planFor(layoutPlan.plans,"highlight",draft.startSeconds,draft.endSeconds)}
      state={layoutPlan.state} error={layoutPlan.error} available={layoutPlan.available} onPlan={() => void layoutPlan.run(draft,true)}/> :
      <p className="hint">Following a face is worked out during export. Split screen and blurred background are previewed as they will be exported.</p>}
    {source && onShots ? <details className="formDisclosure" data-advanced-framing>
      <summary>Advanced framing</summary>
      <p className="hint">Experimental: plans a crop for each shot from the faces on this computer and turns the highlight into a story to review.
        Up to 120 s.</p>
      <button className="button" type="button" disabled={busy || span>120} onClick={() => submit(onShots)}>Plan shot framing (experimental)</button>
    </details> : null}</>;
  const captions = <>
    <CaptionReviewNotice review={review}/>
    <CaptionLayoutNotice cues={draft.captions} appearance={draft.captionAppearance}/>
    {rebuild ? <div className="rebuildCaptions">
      <button className="button" type="button" data-rebuild-captions disabled={busy || rebuild.blocked} onClick={rebuild.run}
        title="Cuts the captions into two-line screens again from the saved transcript. Their timing is estimated.">
        <RefreshCw size={14}/> Rebuild captions from transcript</button>
      {rebuild.blocked ? <p className="hint">Save your changes first: rebuilding replaces the saved captions with a new revision.</p> : null}</div> : null}
    <label>Template<select value={appearance.template} onChange={event => setAppearance({template:event.target.value as Style})}>
      {styles.map(([id,name]) => <option key={id} value={id}>{name}</option>)}</select></label>
    <CaptionPositionSelect value={appearance.position} onChange={position => setAppearance({position})}/>
    {appearance.position==="auto" ? <CaptionPlacementNote state={placement} positions={placement.placement?.cues}/> : null}
    <MalayalamFontSelect value={appearance.malayalamFont} onChange={malayalamFont => setAppearance({malayalamFont})}/>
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
    <CaptionCueList cues={draft.captions} max={Math.max(span,0)} now={source ? playhead : undefined} selected={selectedCue} current={currentCue<0 ? null : currentCue} change={setCue}
      seek={(index,cue) => { setSelectedCue(index); scrub(cue.start); }}
      remove={index => { setSelectedCue(null); change({captions:draft.captions?.filter((_,i) => i!==index)}); }}/>
    <div className="actions">
      {!draft.captions && generatedCaptions.length ? <button className="button" type="button"
        onClick={() => change({captions:generatedCaptions.map(cue => ({
          ...cue,start:Math.round(cue.start*1000)/1000,end:Math.round(cue.end*1000)/1000}))})}>Load rendered captions</button> : null}
      <button className="button" type="button" disabled={lastCueEnd>=span} onClick={() =>
        change({captions:[...(draft.captions || []),{start:lastCueEnd,end:Math.min(lastCueEnd+2,span),text:""}]})}>
        <Plus size={15}/> Add cue</button>
      {draft.captions && draft.captions.length===0 ? <button className="button" type="button" data-caption-automatic
        onClick={() => change({captions:undefined})}>Generate captions on export</button> : null}
    </div>
    {draft.captions && draft.captions.length===0 ? <p className="hint" data-caption-empty>This clip is saved with no captions, so
      export will not add any. Choose Generate captions on export to let Clipr caption it from a subtitle file or local speech.</p> : null}
  </>;

  return <form className="editorWorkspace editor highlightEditor" noValidate onSubmit={event => {event.preventDefault(); submit(onSave);}}>
    <div className="editorBar"><div><h1>{draft.title || "Untitled highlight"}</h1><span>Highlight · {clock(span,true)}</span></div>
      <div className="actions">
        <button className="iconButton" type="button" title="Source cut panel" aria-label="Source cut panel" aria-pressed={panels.rail}
          onClick={() => togglePanel("rail")}><PanelLeft size={17}/></button>
        <button className="iconButton" type="button" title="Inspector panel" aria-label="Inspector panel" aria-pressed={panels.inspector}
          onClick={() => togglePanel("inspector")}><PanelRight size={17}/></button>
        <ShortcutHelp story={false}/>
        <button className="iconButton" type="button" title={`Undo (${command}+Z)`} aria-label="Undo" aria-keyshortcuts="Control+Z"
          disabled={!history.canUndo} onClick={undo}><Undo2 size={17}/></button>
        <button className="iconButton" type="button" title={`Redo (${command}+Shift+Z)`} aria-label="Redo" aria-keyshortcuts="Control+Shift+Z"
          disabled={!history.canRedo} onClick={redo}><Redo2 size={17}/></button>
        <button className="button" type="button" disabled={busy} onClick={() => submit(onStory)}>Convert to story</button>
        <button className="primary" disabled={busy} aria-keyshortcuts="Control+S" title={`Save changes (${command}+S)`}>Save changes</button></div>
    </div>
    {invalid ? <p className="error" role="alert">{invalid}</p> : null}
    <div className="editorPanels" data-rail={panels.rail ? undefined : "closed"} data-inspector={panels.inspector ? undefined : "closed"}
      style={{"--rail":`${panels.railWidth}px`,"--inspector":`${panels.inspectorWidth}px`} as React.CSSProperties}>
      <aside className="segmentRail" aria-label="Segments" hidden={!panels.rail}><h2>Source cut</h2>
        <div className="singleSegment"><Scissors size={16}/><div><strong>Highlight</strong>
          <small>Source {clock(draft.startSeconds,true)}–{clock(draft.endSeconds,true)}</small>
          <small>Output {clock(Math.max(0,span),true)}</small></div></div>
      </aside>
      <Splitter label="Resize source cut panel" hidden={!panels.rail} value={panels.railWidth} min={PANEL_LIMITS.railWidth[0]} max={panels.railMax}
        onResize={width => resizePanel("railWidth",width)}/>
      <section className="editMonitor" aria-label="Draft preview">
        <header><h2>Preview</h2><span>9:16 · 1080 × 1920</span></header>
        {source ? <HighlightPlayback ref={player} source={source} timeline={{...draft,captions:shown,framing:previewFraming}} seek={seek} onPosition={setPlayhead}
          placed={placement.placement?.cues}/> :
          <iframe title="YouTube segment preview" allowFullScreen src={`https://www.youtube.com/embed/${videoId}?start=${Math.floor(draft.startSeconds)}&end=${Math.ceil(draft.endSeconds)}`}/>}
      </section>
      <Splitter label="Resize inspector" hidden={!panels.inspector} invert value={panels.inspectorWidth} min={PANEL_LIMITS.inspectorWidth[0]}
        max={panels.inspectorMax} onResize={width => resizePanel("inspectorWidth",width)}/>
      <aside className="inspector" aria-label="Inspector" hidden={!panels.inspector}>
        <InspectorTabs panels={[
          {name:"Video",content:<><label>Title<input value={draft.title} onChange={event => change({title:event.target.value},"title")}/></label>
            <div className="formGrid">{(["startSeconds","endSeconds"] as const).map(key => <label key={key}>
              {key==="startSeconds" ? "Source start (s)" : "Source end (s)"}<TimeInput min={0} max={duration}
                value={draft[key]} onChange={seconds => { if (seconds!==null) change({[key]:seconds},`field:${key}`); }}/></label>)}</div>
            <p className="hint">Type seconds or m:ss, or use ↑ ↓ in a field to step 0.1 s.</p>
            {warning ? <p className="editorialWarning cardWarning"><TriangleAlert size={14} aria-hidden="true"/>{warning}</p> : null}</>},
          {name:"Layout",content:layout},
          {name:"Captions",content:captions},
          {name:"Audio",content:<label className="check"><input type="checkbox" checked={!!draft.normaliseAudio}
            onChange={event => change({normaliseAudio:event.target.checked})}/> Normalise audio on export (-16 LUFS). Off keeps the source level</label>},
        ]}/>
      </aside>
    </div>
    <section className="timelinePanel"><h2 title="Labels and trim handles show source time. Drag an edge to trim. Captions stay on the same source moment.">Timeline <small>{clock(Math.max(0,span),true)} output</small>
      <span className="timeReadout">Output {clock(playhead,true)} · Source {clock(draft.startSeconds+playhead,true)}</span></h2>
      <TimeRuler duration={Math.max(0,span)} playhead={Math.min(playhead,Math.max(0,span))} seek={source ? scrub : undefined}>
        <SegmentTrack selected="highlight" sourceDuration={duration} onSelect={() => scrub(0)} onTrim={trim} blocks={[{id:"highlight",label:"Highlight",
          sourceStart:draft.startSeconds,sourceEnd:draft.endSeconds,speed:1,duration:Math.max(0,span)}]}/>
        <div className="captionTrack" role="group" aria-label="Caption track">{span>0 ? shown?.map((cue,index) =>
          <i key={index} title={cue.text} style={{left:`${100*cue.start/span}%`,width:`${100*(cue.end-cue.start)/span}%`}}/>) : null}</div>
      </TimeRuler>
    </section>
  </form>;
}
