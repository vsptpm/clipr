"use client";

import { useEffect, useEffectEvent, useImperativeHandle, useRef, useState, type Ref } from "react";
import { ArrowDown, ArrowUp, Copy, PanelLeft, PanelRight, Pause, Play, Plus, Redo2, RefreshCw, Trash2, TriangleAlert, Undo2 } from "lucide-react";
import { applyLayoutToCuts, AutoLayoutPlan, commandKey, cropPosition, LAYOUT_CHOICES, LayoutBadge, FaceDetectorNote, layoutHint, PANEL_LIMITS, planFor, ShortcutHelp, showsWholePicture, SplitPreview,
  Splitter, useCleanAtStart, useEditorShortcuts, useHistory, useLayoutPlan, usePanels, type PlanLayout, type RebuildCaptions, type SavedLayout } from "./editor-tools";
import { SegmentTrack, type Edge } from "./segment-track";
import { PlayerBar, PlayHint, TheatreClose, useTheatre } from "./player-bar";
import { CaptionCueList, CaptionPlacementNote, CaptionPositionSelect, CaptionReviewNotice, captionPosition, trimCue, useCaptionPlacement,
  type CaptionReview, type Cue, type PlaceCaptions, CaptionScreen, CaptionLayoutNotice, CaptionToggle, MalayalamFontSelect } from "./caption-review";
import { clock, EmptyState, InspectorTabs, LoadingState, TimeInput, TimeRuler } from "./studio-ui";

type Layout = "center" | "full-frame" | "fit" | "split" | "track" | "auto";
type Template = "minimal" | "karaoke" | "bold" | "dynamic";
type Segment = {
  id: string; sourceVideoId: string; startSeconds: number; endSeconds: number; playbackSpeed?: number;
  framing?: { mode: Layout; centre?: number; left?: number; right?: number; headroom?: number; keyframes?: [number, number][]; fitRanges?: [number, number][]; planned?: boolean };
  captions?: Cue[]; captionsEnabled?: boolean; captionAppearance?: { template: Template; position?: string; malayalamFont?: string };
  normaliseAudio?: boolean; audioFadeMs?: number; purpose?: string;
  directorDecision?: { subject?: string; regionOfInterest?: string };
  evidence?: Partial<Record<"speech" | "visual" | "audioEvent",string>>;
};
type Cut = {
  id: string; sourceStartSeconds: number; sourceEndSeconds: number; outputStartSeconds: number;
  outputEndSeconds: number; effectiveSpeed: number; durationSeconds: number;
};
type Mapping = { fps: number; durationSeconds: number; segments: Cut[] };
export type StoryTimeline = {
  title: string; segments: Segment[]; mapping?: Mapping;
  output?: { width?: number; height?: number; fps?: number; crf?: number };
};

const layouts = LAYOUT_CHOICES as [Layout, string, string][];
const seconds = (value: number) => value.toFixed(2) + " s";

type Seek = {time: number};
export type PlaybackHandle = {toggle: () => void};
// Shortest source range a trim handle will leave, and the shortest story the server accepts.
const MINIMUM_CUT = .5;
const MINIMUM_STORY = 1;

/** Widths and source labels before the server mapping returns. Playback and saving wait for the real mapping. */
function estimate(segments: Segment[]): Cut[] {
  let output = 0;
  return segments.map(item => {
    const speed = item.playbackSpeed || 1, length = Math.max(0,item.endSeconds-item.startSeconds)/speed;
    const cut = {id:item.id,sourceStartSeconds:item.startSeconds,sourceEndSeconds:item.endSeconds,
      outputStartSeconds:output,outputEndSeconds:output+length,effectiveSpeed:speed,durationSeconds:length};
    output += length;
    return cut;
  });
}


export function StoryPlayback({ source, mapping, segments, seek, onPosition, placed, ref }: {
  placed?: Record<string,(string | null)[]>;
  source: string; mapping: Mapping; segments: Segment[]; seek?: Seek; onPosition?: (output: number) => void;
  ref?: Ref<PlaybackHandle>;
}) {
  const video = useRef<HTMLVideoElement>(null);
  const backdrop = useRef<HTMLCanvasElement>(null);
  const index = useRef(0);
  const playing = useRef(false);
  const [active, setActive] = useState<number | null>(null);
  const [failure, setFailure] = useState("");
  const [aspect,setAspect] = useState(16/9);
  const [showCaptions,setShowCaptions] = useState(true);
  const [sourceTime,setSourceTime] = useState(mapping.segments[0].sourceStartSeconds);
  const [outputTime,setOutputTime] = useState(0);
  const [theatre,setTheatre] = useTheatre();
  const cuts = mapping.segments;
  const running = active!==null;
  const sequence = useEffectEvent(() => cuts);
  const jumpTo = useEffectEvent((time: number) => jump(time));

  function updatePosition(media: HTMLVideoElement) {
    const cut = cuts[index.current];
    if (!cut || media.seeking) return;
    setSourceTime(media.currentTime);
    const output = Math.min(cut.outputEndSeconds,Math.max(cut.outputStartSeconds,
      cut.outputStartSeconds+(media.currentTime-cut.sourceStartSeconds)/cut.effectiveSpeed));
    setOutputTime(output);
    onPosition?.(output);
  }

  function jump(time: number) {
    const media = video.current;
    if (!media) return;
    const next = cuts.findIndex(cut => time<cut.outputEndSeconds);
    index.current = next<0 ? cuts.length-1 : next;
    const cut = cuts[index.current];
    media.currentTime = Math.min(cut.sourceEndSeconds,cut.sourceStartSeconds+(Math.max(time,cut.outputStartSeconds)-cut.outputStartSeconds)*cut.effectiveSpeed);
    media.playbackRate = cut.effectiveSpeed;
    setSourceTime(media.currentTime);
    if (playing.current) setActive(index.current);
    setOutputTime(time);
    onPosition?.(time);
  }

  useEffect(() => { if (seek) jumpTo(seek.time); }, [seek]);

  useEffect(() => {
    if (!running) return;
    let animation = 0;
    const media = video.current;
    function tick() {
      const cuts = sequence();
      const cut = cuts[index.current];
      if (media && playing.current && !media.seeking && media.currentTime >= cut.sourceEndSeconds) {
        if (index.current+1 < cuts.length) {
          index.current += 1;
          const next = cuts[index.current];
          media.currentTime = next.sourceStartSeconds;
          media.playbackRate = next.effectiveSpeed;
          setActive(index.current);
          if (media.paused) void media.play().catch(() => {
            playing.current = false;
            setActive(null);
            setFailure("Playback stopped. Try playing the sequence again.");
          });
        } else {
          playing.current = false;
          media.pause();
          setActive(null);
        }
      }
      if (playing.current) animation = requestAnimationFrame(tick);
    }
    animation = requestAnimationFrame(tick);
    return () => {
      playing.current = false;
      media?.pause();
      cancelAnimationFrame(animation);
    };
  }, [running]);

  async function play() {
    const media = video.current;
    if (!media) return;
    setFailure("");
    if (playing.current) {
      playing.current = false;
      media.pause();
      setActive(null);
      return;
    }
    try {
      const cut = cuts[index.current];
      if (media.currentTime<cut.sourceStartSeconds || media.currentTime>=cut.sourceEndSeconds) jump(0);
      playing.current = true;
      await media.play();
      setActive(index.current);
    } catch {
      playing.current = false;
      setFailure("The local video could not be played in this browser.");
    }
  }

  useImperativeHandle(ref,() => ({toggle:() => void play()}));

  const segment = segments.find(item => item.id===cuts[index.current]?.id);
  const fitted = showsWholePicture(segment?.framing,sourceTime);
  useEffect(()=>{
    const canvas = backdrop.current, media = video.current;
    if (!fitted || !canvas || !media) return;
    const draw = () => {
      const context = canvas.getContext("2d");
      if (!context || media.readyState<2 || !media.videoHeight) return;
      const scale = Math.max(canvas.width/media.videoWidth,canvas.height/media.videoHeight);
      const width = media.videoWidth*scale, height = media.videoHeight*scale;
      context.drawImage(media,(canvas.width-width)/2,(canvas.height-height)/2,width,height);
    };
    draw();
    // RFM-015: a paused seek changes the time before the frame is decoded, so draw again when the frame arrives.
    media.addEventListener("seeked",draw); media.addEventListener("loadeddata",draw);
    return () => { media.removeEventListener("seeked",draw); media.removeEventListener("loadeddata",draw); };
  },[fitted,sourceTime,aspect]);
  const visible = segment && segment.captionsEnabled!==false ? segment.captions?.flatMap((cue,index)=>{
    const trimmed = trimCue(cue,segment.startSeconds,segment.endSeconds);
    return trimmed && trimmed.start<=sourceTime && sourceTime<trimmed.end ? [{cue:trimmed,index}] : [];
  }) : undefined;
  const spoken = visible?.find(({cue})=>cue.textMode!=="overlay");
  const caption = spoken?.cue.text;
  const position = captionPosition(segment?.captionAppearance,
    segment && spoken ? placed?.[segment.id]?.[spoken.index] : undefined,segment?.framing?.mode);
  const overlay = visible?.find(({cue})=>cue.textMode==="overlay")?.cue.text;
  return <div className={theatre ? "storyPlayback theatre" : "storyPlayback"} data-theatre={theatre || undefined}>
    {theatre ? <TheatreClose onClose={() => setTheatre(false)}/> : null}
    <div className="monitorStage"><div className={`sourceMonitor framing-${segment?.framing?.mode ?? "full-frame"}`}>
      {fitted ? <canvas ref={backdrop} className="fitBackdrop" width={90} height={160} aria-hidden="true"/> : null}
      {segment?.framing?.mode==="split" ? <SplitPreview media={video} framing={segment.framing}/> : null}
      <LayoutBadge framing={segment?.framing} cut={segment ? `Segment ${index.current+1} of ${cuts.length}` : undefined}/>
      <video ref={video} src={source} preload="metadata" playsInline aria-label="Source sequence preview" onClick={() => void play()}
      style={{objectPosition:fitted ? undefined : cropPosition(segment?.framing,sourceTime,aspect),
        objectFit:fitted ? "contain" : segment?.framing?.keyframes?.length ? "cover" : undefined}}
      onLoadedMetadata={event => {
        const {videoWidth,videoHeight}=event.currentTarget;
        if (videoHeight) setAspect(videoWidth/videoHeight);
        jump(seek?.time ?? 0);
      }} onSeeked={event => updatePosition(event.currentTarget)}
      onTimeUpdate={event => updatePosition(event.currentTarget)}
      onError={() => setFailure("The source video could not be opened. Check the local attachment.")}
      onEnded={() => {
        if (index.current+1===cuts.length) {
          playing.current = false;
          setActive(null);
        }
      }}/>{segments.some(item => item.captionsEnabled!==false && item.captions?.some(cue => cue.textMode!=="overlay")) ?
        <CaptionToggle on={showCaptions} onChange={setShowCaptions}/> : null}
      {caption && showCaptions ? <CaptionScreen text={caption} cue={spoken?.cue} at={sourceTime} appearance={segment?.captionAppearance} position={position}/> : null}
      {overlay ? <p className="sourceCaption sourceOverlay">{overlay}</p> : null}
      <PlayHint show={active===null}/></div></div>
    <PlayerBar media={video} playing={active!==null} at={outputTime} length={mapping.durationSeconds} playLabel="Play source sequence"
      status={active===null ? "Source preview" : `Playing segment ${active+1} of ${cuts.length}`}
      onToggle={() => void play()} onSeek={jump} theatre={theatre} onTheatre={setTheatre}/>
    {failure ? <p role="alert">{failure}</p> : null}
  </div>;
}

export function StoryEditor({ initial, duration, source, existingCaptions, mapStory, review, warning, onDirty, onClean, onSave, busy, placeCaptions, rebuild, planLayout, savedLayout, faceReady }: {
  faceReady?: boolean; placeCaptions?: PlaceCaptions; rebuild?: RebuildCaptions; planLayout?: PlanLayout; savedLayout?: SavedLayout;
  initial: StoryTimeline; duration: number; source?: string; existingCaptions: Record<string,Cue[]>;
  mapStory: (story: StoryTimeline, signal?: AbortSignal) => Promise<StoryTimeline>;
  review?: CaptionReview | null; warning?: string;
  onDirty: () => void;
  /** Undo has returned the draft to the timeline the editor opened with (UIX-004). */
  onClean?: () => void;
  onSave: (story: StoryTimeline) => Promise<void>; busy: boolean;
}) {
  const history = useHistory(initial);
  const draft = history.present;
  useCleanAtStart(draft,initial,onClean);
  const [selected, setSelected] = useState(initial.segments[0].id);
  const [panels,togglePanel,resizePanel] = usePanels();
  const player = useRef<PlaybackHandle>(null);
  const [mapped, setMapped] = useState<{ draft: StoryTimeline; mapping?: Mapping }>();
  const [invalid, setInvalid] = useState("");
  const [seek,setSeek] = useState<Seek>();
  const [playhead,setPlayhead] = useState(0);
  const [selectedCue,setSelectedCue] = useState<number | null>(null);
  const [replaceManual,setReplaceManual] = useState(false);
  const segment = draft.segments.find((item) => item.id===selected) ?? draft.segments[0];
  const segmentIndex = draft.segments.indexOf(segment);
  const mapping = mapped?.draft===draft ? mapped.mapping : draft.mapping;
  // Only what placement depends on is sent, so unrelated edits do not measure again.
  const layoutPlan = useLayoutPlan(planLayout,savedLayout,initial);
  const placement = useCaptionPlacement(Boolean(source) && Boolean(mapping) && draft.segments.some(item =>
    item.captionAppearance?.position==="auto" && item.captionsEnabled!==false && item.captions?.length),
    {title:draft.title,output:draft.output,segments:draft.segments.map(item => ({id:item.id,sourceVideoId:item.sourceVideoId,
      startSeconds:item.startSeconds,endSeconds:item.endSeconds,playbackSpeed:item.playbackSpeed,framing:item.framing,
      captionsEnabled:item.captionsEnabled,captionAppearance:item.captionAppearance,
      captions:item.captions?.map(({start,end,text,textMode}) => ({start,end,text,textMode}))}))},placeCaptions);

  useEffect(() => {
    if (draft.mapping) return;
    const controller = new AbortController();
    const timer = setTimeout(() => {
      void mapStory(draft,controller.signal).then((result) => {
        setMapped({draft,mapping:result.mapping});
        setInvalid("");
      }).catch((error: Error) => {
        if (!controller.signal.aborted) setInvalid(error.message);
      });
    },180);
    return () => { clearTimeout(timer); controller.abort(); };
  }, [draft,mapStory]);

  // `group` merges one drag, or one field's quick keystrokes, into a single undo step.
  function change(next: StoryTimeline, remap = true, group?: string) {
    onDirty();
    history.set({...next,mapping:remap ? undefined : mapping},group);
    setInvalid("");
  }
  function edit(patch: Partial<Segment>, group?: string) {
    change({...draft,segments:draft.segments.map((item) => item.id===segment.id ? {...item,...patch} : item)},
      Object.keys(patch).some(key => ["startSeconds","endSeconds","playbackSpeed"].includes(key)),group);
  }
  function reorder(from: number, to: number) {
    if (from===to || to<0 || to>=draft.segments.length) return;
    const segments = [...draft.segments];
    segments.splice(to,0,...segments.splice(from,1));
    setSeek(undefined);
    setPlayhead(0);
    change({...draft,segments});
  }
  const move = (offset: number) => reorder(segmentIndex,segmentIndex+offset);
  function trim(id: string, edge: Edge, value: number, group: string) {
    onDirty();
    setInvalid("");
    history.set(current => {
      const item = current.segments.find(entry => entry.id===id);
      if (!item) return current;
      const rounded = Math.round(value*100)/100;
      // The other segments may not cover the minimum story length, so this one keeps what is missing.
      const speed = item.playbackSpeed || 1;
      const others = current.segments.reduce((sum,entry) => entry.id===id ? sum :
        sum+Math.max(0,entry.endSeconds-entry.startSeconds)/(entry.playbackSpeed || 1),0);
      const least = Math.max(MINIMUM_CUT,Math.ceil((MINIMUM_STORY-others)*speed*100)/100);
      const next = edge==="start" ? Math.max(0,Math.min(rounded,item.endSeconds-least)) :
        Math.min(duration,Math.max(rounded,item.startSeconds+least));
      const key = edge==="start" ? "startSeconds" : "endSeconds";
      return next===item[key] ? current : {...current,mapping:undefined,
        segments:current.segments.map(entry => entry.id===id ? {...entry,[key]:next} : entry)};
    },group);
  }
  function remove() {
    if (draft.segments.length<2) return;
    setSelectedCue(null);
    setSelected(draft.segments[segmentIndex ? segmentIndex-1 : 1].id);
    change({...draft,segments:draft.segments.filter(item => item.id!==segment.id)});
  }
  function undo() { if (!history.canUndo) return; onDirty(); setInvalid(""); history.undo(); }
  function redo() { if (!history.canRedo) return; onDirty(); setInvalid(""); history.redo(); }
  function save() {
    if (!draft.title.trim() || draft.segments.some(item=>item.captions?.some(cue=>!cue.text.trim() || cue.start>=cue.end))) {
      setInvalid("Add a title and complete the caption text and timing before saving.");
      return;
    }
    if (!mapping) { setInvalid("Wait for the timeline to validate before saving."); return; }
    if (mapping.durationSeconds<MINIMUM_STORY) { setInvalid("A story must run for at least 1 second."); return; }
    if (!busy) void onSave({...draft,mapping});
  }
  function add(duplicate: boolean) {
    const id = crypto.randomUUID();
    const item = duplicate ? {...segment,id} : {
      id,sourceVideoId:segment.sourceVideoId,startSeconds:0,endSeconds:Math.min(3,duration),
      framing:{mode:"full-frame" as const},
    };
    const segments = [...draft.segments];
    segments.splice(segmentIndex+1,0,item);
    change({...draft,segments});
    setSelected(id);
    setSelectedCue(null);
  }
  function editCue(index: number, patch: Partial<Cue>) {
    edit({captions:segment.captions?.map((cue,i) => i===index ? {...cue,...patch,words:undefined} : cue)},
      `cue:${segment.id}:${index}:${Object.keys(patch).join()}`);
  }

  const cuts = mapping?.segments ?? estimate(draft.segments);
  const total = mapping?.durationSeconds ?? cuts.reduce((sum,cut) => sum+cut.durationSeconds,0);
  const cutAt = cuts.find(cut => playhead<cut.outputEndSeconds) ?? cuts[cuts.length-1];
  const sourceAt = cutAt ? Math.min(cutAt.sourceEndSeconds,cutAt.sourceStartSeconds+
    Math.max(0,playhead-cutAt.outputStartSeconds)*cutAt.effectiveSpeed) : 0;
  const currentCue = cutAt?.id===segment.id && segment.captionsEnabled!==false ?
    segment.captions?.findIndex(cue => {
      const trimmed = trimCue(cue,cutAt.sourceStartSeconds,cutAt.sourceEndSeconds);
      return trimmed && trimmed.start<=sourceAt && sourceAt<trimmed.end;
    }) ?? -1 : -1;
  const command = commandKey();

  function scrub(time: number) {
    setPlayhead(time);
    setSeek({time});
  }

  function select(id: string) {
    setSelected(id);
    setSelectedCue(null);
    const cut = mapping?.segments.find(item => item.id===id);
    if (cut) scrub(cut.outputStartSeconds);
  }

  useEditorShortcuts({
    toggle:() => player.current?.toggle(),
    seekBy:delta => { if (source && mapping) scrub(Math.min(mapping.durationSeconds,Math.max(0,playhead+delta))); },
    remove,undo,redo,save,
  });

  // Preview only (UIX-029): Automatic cuts show the layout the export planned for them, once calculated.
  const previewSegments = draft.segments.map(item => {
    const plan = item.framing?.mode==="auto" ? planFor(layoutPlan.plans,item.id,item.startSeconds,item.endSeconds) : undefined;
    return plan ? {...item,framing:{...plan.framing,mode:plan.framing.mode as Layout,planned:true}} : item;
  });
  const layoutControls = <><label>Layout<select value={segment.framing?.mode ?? "full-frame"}
    onChange={event => edit({framing:{mode:event.target.value as Layout}})}>
    {layouts.map(([id,label]) => <option key={id} value={id}>{label}</option>)}
  </select></label>
    {segment.framing?.mode==="center" ? <label>Horizontal crop position<input type="range" min="0" max="1" step=".01"
      data-crop-centre value={segment.framing.centre ?? .5}
      onChange={event => edit({framing:{mode:"center",centre:event.target.valueAsNumber}})}/></label> : null}
    {segment.framing?.mode==="split" ? <><label>Top subject<input type="range" min="0" max="1" step=".01" data-split-top
      value={segment.framing.left ?? .25} onChange={event => edit({framing:{mode:"split",left:event.target.valueAsNumber,right:segment.framing?.right}},`split-top:${segment.id}`)}/></label>
      <label>Bottom subject<input type="range" min="0" max="1" step=".01" data-split-bottom
        value={segment.framing.right ?? .75} onChange={event => edit({framing:{mode:"split",left:segment.framing?.left,right:event.target.valueAsNumber}},`split-bottom:${segment.id}`)}/></label></> : null}
    <p className="hint" data-layout-hint>{layoutHint(segment.framing?.mode ?? "full-frame")}</p>
    <FaceDetectorNote mode={segment.framing?.mode ?? "full-frame"} ready={faceReady}/>
    {draft.segments.length>1 ? (() => {
      // RFM-013: this cut's layout for every cut of the clip. One undo step; times, captions and edits are unchanged.
      const batch = applyLayoutToCuts(draft.segments,segment.framing ?? {mode:"full-frame"},replaceManual);
      return <div className="layoutBatch" data-layout-apply-clip>
        <button className="button" type="button" data-layout-apply-all disabled={!batch.changed}
          onClick={() => change({...draft,segments:batch.cuts})}>
          {batch.changed ? `Use this layout for ${batch.changed} other ${batch.changed===1 ? "segment" : "segments"}` : "All segments use this layout"}</button>
        <label className="check"><input type="checkbox" data-layout-replace-manual checked={replaceManual}
          onChange={event => setReplaceManual(event.target.checked)}/> Also replace layouts chosen by hand</label>
        {batch.kept ? <p className="hint" data-layout-kept={batch.kept}>{batch.kept} {batch.kept===1 ? "segment keeps its" : "segments keep their"} hand-chosen layout.</p> : null}
        {segment.framing?.mode==="auto" ? <p className="hint">Automatic is worked out for each segment from its own shots.</p> : null}
      </div>;
    })() : null}
    {segment.framing?.mode==="auto" && source ? <AutoLayoutPlan planned={planFor(layoutPlan.plans,segment.id,segment.startSeconds,segment.endSeconds)}
      subject={`Segment ${draft.segments.findIndex(item => item.id===segment.id)+1}`}
      state={layoutPlan.state} error={layoutPlan.error} available={layoutPlan.available}
      onPlan={() => void layoutPlan.run({...draft,segments:[segment]},true)} onPlanAll={() => void layoutPlan.run(draft,true)}/> : null}</>;
  const captions = <>
    <CaptionReviewNotice review={review}/>
    <CaptionLayoutNotice cues={segment.captions} appearance={segment.captionAppearance}/>
    {rebuild ? <div className="rebuildCaptions">
      <button className="button" type="button" data-rebuild-captions disabled={busy || rebuild.blocked} onClick={rebuild.run}
        title="Cuts the captions into two-line screens again from the saved transcript. Their timing is estimated.">
        <RefreshCw size={14}/> Rebuild captions from transcript</button>
      {rebuild.blocked ? <p className="hint">Save your changes first: rebuilding replaces the saved captions with a new revision.</p> : null}</div> : null}
    <label className="check"><input type="checkbox" checked={segment.captionsEnabled!==false}
      onChange={event => edit({captionsEnabled:event.target.checked})}/> Show captions</label>
    {segment.captionsEnabled!==false ? <>
      <label>Caption template<select value={segment.captionAppearance?.template ?? "karaoke"}
        onChange={event => edit({captionAppearance:{...segment.captionAppearance,template:event.target.value as Template}})}>
        <option value="minimal">Minimal</option><option value="karaoke">Karaoke</option>
        <option value="bold">Bold creator</option><option value="dynamic">Dynamic emphasis</option>
      </select></label>
      <CaptionPositionSelect value={segment.captionAppearance?.position}
        onChange={position => edit({captionAppearance:{...segment.captionAppearance,template:segment.captionAppearance?.template ?? "karaoke",position}})}/>
      {/* CAP-023: one Malayalam font for the whole clip. Only the appearance changes: cues, times and text stay. */}
      <MalayalamFontSelect value={segment.captionAppearance?.malayalamFont}
        onChange={malayalamFont => change({...draft,segments:draft.segments.map(item => ({...item,
          captionAppearance:{...item.captionAppearance,template:item.captionAppearance?.template ?? "karaoke",malayalamFont}}))},false)}/>
      {segment.captionAppearance?.position==="auto" ? <CaptionPlacementNote state={placement} positions={placement.placement?.segments?.[segment.id]}/> : null}
      <p className="hint">Cue times refer to the source video.</p>
      <CaptionCueList cues={segment.captions} max={duration} now={source && cutAt?.id===segment.id ? sourceAt : undefined} selected={selectedCue} current={currentCue<0 ? null : currentCue} change={editCue} remove={index => {
        setSelectedCue(null);
        edit({captions:segment.captions?.filter((_,i) => i!==index)});
      }} seek={(index,cue) => {
        setSelectedCue(index);
        const cut = mapping?.segments.find(item => item.id===segment.id);
        if (cut) scrub(Math.min(cut.outputEndSeconds,cut.outputStartSeconds+
          Math.max(0,cue.start-cut.sourceStartSeconds)/cut.effectiveSpeed));
      }}/>
      <div className="actions">
        {!segment.captions && existingCaptions[segment.id]?.length ? <button className="button" type="button"
          onClick={() => edit({captions:existingCaptions[segment.id].map(cue => ({
            ...cue,start:Math.round(cue.start*1000)/1000,end:Math.round(cue.end*1000)/1000}))})}>Load rendered captions</button> : null}
        <button className="button" type="button" disabled={Math.max(segment.startSeconds,segment.captions?.at(-1)?.end ?? 0)>=segment.endSeconds}
          onClick={() => {
            const start = Math.max(segment.startSeconds,segment.captions?.at(-1)?.end ?? 0);
            if (start<segment.endSeconds) edit({captions:[...(segment.captions ?? []),{start,end:Math.min(start+2,segment.endSeconds),text:""}]});
          }}><Plus size={15}/> Add cue</button>
      </div>
    </> : null}
  </>;

  return <form className="editorWorkspace editor storyEditor" noValidate onSubmit={event => { event.preventDefault(); save(); }}>
    <div className="editorBar"><div><h1>{draft.title || "Untitled story"}</h1><span>Story · {draft.segments.length} segments</span></div>
      <div className="actions">
        <button className="iconButton" type="button" title="Segments panel" aria-label="Segments panel" aria-pressed={panels.rail}
          onClick={() => togglePanel("rail")}><PanelLeft size={17}/></button>
        <button className="iconButton" type="button" title="Inspector panel" aria-label="Inspector panel" aria-pressed={panels.inspector}
          onClick={() => togglePanel("inspector")}><PanelRight size={17}/></button>
        <ShortcutHelp story/>
        <button className="iconButton" type="button" title={`Undo (${command}+Z)`} aria-label="Undo" aria-keyshortcuts="Control+Z"
          disabled={!history.canUndo} onClick={undo}><Undo2 size={17}/></button>
        <button className="iconButton" type="button" title={`Redo (${command}+Shift+Z)`} aria-label="Redo" aria-keyshortcuts="Control+Shift+Z"
          disabled={!history.canRedo} onClick={redo}><Redo2 size={17}/></button>
        <button className="primary" disabled={busy || !mapping} aria-keyshortcuts="Control+S"
          title={!mapping ? "The timeline must validate before saving." : `Save changes (${command}+S)`}>Save changes</button>
      </div>
    </div>
    {invalid ? <p role="alert" className="error">{invalid}</p> : null}
    <div className="editorPanels" data-rail={panels.rail ? undefined : "closed"} data-inspector={panels.inspector ? undefined : "closed"}
      style={{"--rail":`${panels.railWidth}px`,"--inspector":`${panels.inspectorWidth}px`} as React.CSSProperties}>
      <aside className="segmentRail" aria-label="Segments" hidden={!panels.rail}>
        <h2>Segments</h2>
        <ol className="storySegments">{draft.segments.map((item,i) => {
          const cut = cuts.find(entry => entry.id===item.id);
          return <li key={item.id}>
            <button type="button" aria-pressed={item.id===segment.id} onClick={() => select(item.id)}>
              <span>{i+1}</span><div><strong>{item.purpose || `Segment ${i+1}`}</strong>
                <small>Source {clock(item.startSeconds,true)}–{clock(item.endSeconds,true)}</small>
                {cut ? <small>Output {seconds(cut.durationSeconds)}{item.playbackSpeed && item.playbackSpeed!==1 ? ` at ${item.playbackSpeed}×` : ""}</small> : null}</div>
            </button>
          </li>;
        })}</ol>
        <div className="segmentActions">
          <button className="button" type="button" disabled={draft.segments.length>=8} onClick={() => add(false)}><Plus size={15}/> Add segment</button>
          <button className="button" type="button" disabled={draft.segments.length>=8} onClick={() => add(true)}><Copy size={15}/> Duplicate</button>
        </div>
        <div className="actions">
          <button className="iconButton" type="button" title="Move earlier" aria-label="Move earlier" disabled={segmentIndex===0}
            onClick={() => move(-1)}><ArrowUp size={16}/></button>
          <button className="iconButton" type="button" title="Move later" aria-label="Move later" disabled={segmentIndex===draft.segments.length-1}
            onClick={() => move(1)}><ArrowDown size={16}/></button>
          <button className="iconButton" type="button" title="Remove segment (Delete)" aria-label="Remove segment" aria-keyshortcuts="Delete"
            disabled={draft.segments.length===1} onClick={remove}><Trash2 size={16}/></button>
        </div>
      </aside>
      <Splitter label="Resize segments panel" hidden={!panels.rail} value={panels.railWidth} min={PANEL_LIMITS.railWidth[0]} max={panels.railMax}
        onResize={width => resizePanel("railWidth",width)}/>
      <section className="editMonitor" aria-label="Draft preview">
        <header><h2>Preview</h2><span>9:16 · 1080 × 1920</span></header>
        {source && mapping ? <StoryPlayback ref={player} key={JSON.stringify(mapping)} source={source} mapping={mapping}
          segments={previewSegments} seek={seek} onPosition={setPlayhead} placed={placement.placement?.segments}/> :
          !source ? <EmptyState title="No local source">Attach the matching video to preview the sequence.</EmptyState> :
          <LoadingState label={invalid ? "Preview unavailable for these cut times" : "Updating the timeline"}/>}
      </section>
      <Splitter label="Resize inspector" hidden={!panels.inspector} invert value={panels.inspectorWidth} min={PANEL_LIMITS.inspectorWidth[0]}
        max={panels.inspectorMax} onResize={width => resizePanel("inspectorWidth",width)}/>
      <aside className="inspector" aria-label="Inspector" hidden={!panels.inspector}>
        <InspectorTabs panels={[
          {name:"Video",content:<><label>Story title<input value={draft.title}
            onChange={event => change({...draft,title:event.target.value},false,"title")}/></label>
            <h3 className="inspectorGroup">Selected segment <span>{segment.purpose || `Segment ${segmentIndex+1}`}</span></h3>
            <div className="formGrid">{(["startSeconds","endSeconds"] as const).map(key =>
              <label key={key}>{{startSeconds:"Source start (s)",endSeconds:"Source end (s)"}[key]}
                <TimeInput min={0} max={duration} value={segment[key]}
                  onChange={seconds => { if (seconds!==null) edit({[key]:seconds},`field:${segment.id}:${key}`); }}/></label>)}
              <label>Playback speed<input type="number" step="any" min={.5} max={2}
                  value={segment.playbackSpeed ?? 1} onChange={event => {
                    if (Number.isFinite(event.target.valueAsNumber)) edit({playbackSpeed:event.target.valueAsNumber},`field:${segment.id}:playbackSpeed`);
                  }}/></label></div>
            {warning ? <p className="editorialWarning cardWarning"><TriangleAlert size={14} aria-hidden="true"/>{warning}</p> : null}
            {segment.evidence && Object.keys(segment.evidence).length ? <details><summary>Segment evidence</summary>
              {Object.entries(segment.evidence).map(([key,value]) => <p key={key}>{value}</p>)}</details> : null}</>},
          {name:"Layout",content:<>{layoutControls}{segment.directorDecision?.regionOfInterest ?
            <p className="hint">Keep in frame · {segment.directorDecision.regionOfInterest}</p> : null}</>},
          {name:"Captions",content:captions},
          {name:"Audio",content:<><label className="check"><input type="checkbox" checked={!!segment.normaliseAudio}
            onChange={event => edit({normaliseAudio:event.target.checked})}/> Normalise audio on export (-16 LUFS). Off keeps the source level</label>
            <label className="check"><input type="checkbox" checked={!!segment.audioFadeMs}
              onChange={event => edit({audioFadeMs:event.target.checked ? 12 : 0})}/> Soften discontinuous audio cuts</label></>},
        ]}/>
      </aside>
    </div>
    <section className="timelinePanel">
      <h2 title="Block widths show output time. Labels and trim handles show source time. Drag a block to reorder, or an edge to trim.">Timeline <small>{seconds(total)} output</small>
        <span className="timeReadout">Output {clock(playhead,true)} · Source {clock(sourceAt,true)}</span></h2>
      <TimeRuler duration={total} playhead={playhead} seek={source && mapping ? scrub : undefined}>
        <SegmentTrack selected={segment.id} sourceDuration={duration} onSelect={select} onTrim={trim} onReorder={reorder}
          blocks={cuts.map((cut,i) => ({id:cut.id,label:`${i+1} ${draft.segments.find(item=>item.id===cut.id)?.purpose || "Segment"}`,
            sourceStart:cut.sourceStartSeconds,sourceEnd:cut.sourceEndSeconds,speed:cut.effectiveSpeed,duration:cut.durationSeconds}))}/>
        <div className="captionTrack" role="group" aria-label="Caption track">
          {total>0 ? cuts.flatMap(cut => {
            const item = draft.segments.find(value => value.id===cut.id);
            return (item?.captionsEnabled===false ? [] : item?.captions ?? []).map((cue,index) => {
              const trimmed = trimCue(cue,cut.sourceStartSeconds,cut.sourceEndSeconds);
              if (!trimmed) return null;
              const {start,end,text} = trimmed;
              const offset = cut.outputStartSeconds+(start-cut.sourceStartSeconds)/cut.effectiveSpeed;
              const width = (end-start)/cut.effectiveSpeed;
              return <i key={`${cut.id}-${index}`} title={text} style={{
                left:`${100*offset/total}%`,width:`${100*width/total}%`}}/>;
            });
          }) : null}
        </div>
      </TimeRuler>
    </section>
  </form>;
}
