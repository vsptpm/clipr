"use client";

import { useEffect, useEffectEvent, useRef, useState } from "react";
import { ArrowDown, ArrowUp, Copy, Plus, Redo2, Trash2, Undo2 } from "lucide-react";
import { CaptionCueList, CaptionReviewNotice, type CaptionReview, type Cue } from "./caption-review";
import { clock, EmptyState, InspectorTabs, LoadingState, TimeRuler } from "./studio-ui";

type Layout = "center" | "full-frame" | "fit" | "split" | "track" | "auto";
type Template = "minimal" | "karaoke" | "bold" | "dynamic";
type Segment = {
  id: string; sourceVideoId: string; startSeconds: number; endSeconds: number; playbackSpeed?: number;
  framing?: { mode: Layout; centre?: number; left?: number; right?: number };
  captions?: Cue[]; captionsEnabled?: boolean; captionAppearance?: { template: Template };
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

const layouts: [Layout, string][] = [
  ["full-frame","Full frame"], ["center","Centre crop"], ["fit","Blurred fit"],
  ["track","Track one face"], ["split","Two-person split"], ["auto","Automatic layout"],
];
const seconds = (value: number) => value.toFixed(2) + " s";

type Seek = {time: number};

export function StoryPlayback({ source, mapping, segments, seek, onPosition }: {
  source: string; mapping: Mapping; segments: Segment[]; seek?: Seek; onPosition?: (output: number) => void;
}) {
  const video = useRef<HTMLVideoElement>(null);
  const index = useRef(0);
  const playing = useRef(false);
  const [active, setActive] = useState<number | null>(null);
  const [failure, setFailure] = useState("");
  const [sourceTime,setSourceTime] = useState(mapping.segments[0].sourceStartSeconds);
  const cuts = mapping.segments;
  const running = active!==null;
  const sequence = useEffectEvent(() => cuts);
  const jumpTo = useEffectEvent((time: number) => jump(time));

  function updatePosition(media: HTMLVideoElement) {
    const cut = cuts[index.current];
    if (!cut || media.seeking) return;
    setSourceTime(media.currentTime);
    onPosition?.(Math.min(cut.outputEndSeconds,Math.max(cut.outputStartSeconds,
      cut.outputStartSeconds+(media.currentTime-cut.sourceStartSeconds)/cut.effectiveSpeed)));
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

  const segment = segments.find(item => item.id===cuts[index.current]?.id);
  const visible = segment?.captionsEnabled!==false ?
    segment?.captions?.filter(item => item.start<=sourceTime && sourceTime<item.end) : undefined;
  const caption = visible?.find(item => item.textMode!=="overlay")?.text;
  const overlay = visible?.find(item => item.textMode==="overlay")?.text;
  return <div className="storyPlayback">
    <div className={`sourceMonitor framing-${segment?.framing?.mode ?? "full-frame"}`}><video ref={video} src={source} preload="metadata" playsInline aria-label="Source sequence preview"
      onLoadedMetadata={() => jump(seek?.time ?? 0)} onSeeked={event => updatePosition(event.currentTarget)}
      onTimeUpdate={event => updatePosition(event.currentTarget)}
      onError={() => setFailure("The source video could not be opened. Check the local attachment.")}
      onEnded={() => {
        if (index.current+1===cuts.length) {
          playing.current = false;
          setActive(null);
        }
      }}/>{caption ? <p className="sourceCaption">{caption}</p> : null}
      {overlay ? <p className="sourceCaption sourceOverlay">{overlay}</p> : null}</div>
    <div className="monitorControls"><button className="button" type="button" onClick={() => void play()}>
      {active===null ? "Play source sequence" : "Pause"}</button>
      <span aria-live="polite">{active===null ? "Source preview" : `Playing segment ${active+1} of ${cuts.length}`}</span></div>
    {failure ? <p role="alert">{failure}</p> : null}
  </div>;
}

export function StoryEditor({ initial, duration, source, existingCaptions, mapStory, review, warning, onDirty, onSave, busy }: {
  initial: StoryTimeline; duration: number; source?: string; existingCaptions: Record<string,Cue[]>;
  mapStory: (story: StoryTimeline, signal?: AbortSignal) => Promise<StoryTimeline>;
  review?: CaptionReview | null; warning?: string;
  onDirty: () => void;
  onSave: (story: StoryTimeline) => Promise<void>; busy: boolean;
}) {
  const [draft, setDraft] = useState(initial);
  const [selected, setSelected] = useState(initial.segments[0].id);
  const [undo, setUndo] = useState<StoryTimeline[]>([]);
  const [redo, setRedo] = useState<StoryTimeline[]>([]);
  const [mapped, setMapped] = useState<{ draft: StoryTimeline; mapping?: Mapping }>();
  const [invalid, setInvalid] = useState("");
  const [seek,setSeek] = useState<Seek>();
  const [playhead,setPlayhead] = useState(0);
  const [selectedCue,setSelectedCue] = useState<number | null>(null);
  const segment = draft.segments.find((item) => item.id===selected) ?? draft.segments[0];
  const segmentIndex = draft.segments.indexOf(segment);
  const mapping = mapped?.draft===draft ? mapped.mapping : draft.mapping;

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

  function change(next: StoryTimeline, remap = true) {
    onDirty();
    setUndo((history) => [...history.slice(-39),draft]);
    setRedo([]);
    setDraft({...next,mapping:remap ? undefined : mapping});
    setInvalid("");
  }
  function edit(patch: Partial<Segment>) {
    change({...draft,segments:draft.segments.map((item) => item.id===segment.id ? {...item,...patch} : item)},
      Object.keys(patch).some(key => ["startSeconds","endSeconds","playbackSpeed"].includes(key)));
  }
  function move(offset: number) {
    const segments = [...draft.segments];
    segments.splice(segmentIndex+offset,0,...segments.splice(segmentIndex,1));
    setSeek(undefined);
    setPlayhead(0);
    change({...draft,segments});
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
    edit({captions:segment.captions?.map((cue,i) => i===index ? {...cue,...patch,words:undefined} : cue)});
  }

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

  const layoutControls = <label>Layout<select value={segment.framing?.mode ?? "full-frame"}
    onChange={event => edit({framing:{mode:event.target.value as Layout}})}>
    {layouts.map(([id,label]) => <option key={id} value={id}>{label}</option>)}
  </select></label>;
  const captions = <>
    <CaptionReviewNotice review={review}/>
    <label className="check"><input type="checkbox" checked={segment.captionsEnabled!==false}
      onChange={event => edit({captionsEnabled:event.target.checked})}/> Show captions</label>
    {segment.captionsEnabled!==false ? <>
      <label>Caption template<select value={segment.captionAppearance?.template ?? "karaoke"}
        onChange={event => edit({captionAppearance:{...segment.captionAppearance,template:event.target.value as Template}})}>
        <option value="minimal">Minimal</option><option value="karaoke">Karaoke</option>
        <option value="bold">Bold creator</option><option value="dynamic">Dynamic emphasis</option>
      </select></label>
      <p className="hint">Cue times refer to the source video.</p>
      <CaptionCueList cues={segment.captions} max={duration} selected={selectedCue} change={editCue} remove={index => {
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

  return <form className="editorWorkspace editor storyEditor" noValidate onSubmit={event => {
    event.preventDefault();
    if (!draft.title.trim() || draft.segments.some(item=>item.captions?.some(cue=>!cue.text.trim() || cue.start>=cue.end))) {
      setInvalid("Add a title and complete the caption text and timing before saving.");
      return;
    }
    if (mapping) void onSave({...draft,mapping});
  }}>
    <div className="editorBar"><div><h1>{draft.title || "Untitled story"}</h1><span>Story · {draft.segments.length} segments</span></div>
      <div className="actions">
        <button className="iconButton" type="button" title="Undo" aria-label="Undo" disabled={!undo.length} onClick={() => {
          setRedo([draft,...redo]); setDraft(undo[undo.length-1]); setUndo(undo.slice(0,-1));
        }}><Undo2 size={17}/></button>
        <button className="iconButton" type="button" title="Redo" aria-label="Redo" disabled={!redo.length} onClick={() => {
          setUndo([...undo,draft]); setDraft(redo[0]); setRedo(redo.slice(1));
        }}><Redo2 size={17}/></button>
        <button className="primary" disabled={busy || !mapping} title={!mapping ? "The timeline must validate before saving." : undefined}>Save changes</button>
      </div>
    </div>
    {invalid ? <p role="alert" className="error">{invalid}</p> : null}
    <div className="editorPanels">
      <aside className="segmentRail" aria-label="Segments">
        <h2>Segments</h2>
        <ol className="storySegments">{draft.segments.map((item,i) => <li key={item.id}>
          <button type="button" aria-pressed={item.id===segment.id} onClick={() => select(item.id)}>
            <span>{i+1}</span><div><strong>{item.purpose || `Segment ${i+1}`}</strong>
              <small>{clock(item.startSeconds,true)}–{clock(item.endSeconds,true)}</small></div>
          </button>
        </li>)}</ol>
        <div className="segmentActions">
          <button className="button" type="button" disabled={draft.segments.length>=8} onClick={() => add(false)}><Plus size={15}/> Add segment</button>
          <button className="button" type="button" disabled={draft.segments.length>=8} onClick={() => add(true)}><Copy size={15}/> Duplicate</button>
        </div>
        <div className="actions">
          <button className="iconButton" type="button" title="Move earlier" aria-label="Move earlier" disabled={segmentIndex===0}
            onClick={() => move(-1)}><ArrowUp size={16}/></button>
          <button className="iconButton" type="button" title="Move later" aria-label="Move later" disabled={segmentIndex===draft.segments.length-1}
            onClick={() => move(1)}><ArrowDown size={16}/></button>
          <button className="iconButton" type="button" title="Remove segment" aria-label="Remove segment" disabled={draft.segments.length===1}
            onClick={() => { setSelectedCue(null); change({...draft,segments:draft.segments.filter(item => item.id!==segment.id)}); }}><Trash2 size={16}/></button>
        </div>
      </aside>
      <section className="editMonitor" aria-label="Draft preview">
        <header><h2>Preview</h2><span>9:16</span></header>
        {source && mapping ? <StoryPlayback key={JSON.stringify(mapping)} source={source} mapping={mapping}
          segments={draft.segments} seek={seek} onPosition={setPlayhead}/> :
          !source ? <EmptyState title="No local source">Attach the matching video to preview the sequence.</EmptyState> :
          <LoadingState label={invalid ? "Preview unavailable for these cut times" : "Updating the timeline"}/>}
      </section>
      <aside className="inspector" aria-label="Inspector">
        <InspectorTabs panels={[
          {name:"Video",content:<><label>Story title<input value={draft.title}
            onChange={event => change({...draft,title:event.target.value},false)}/></label>
            <h3>{segment.purpose || `Segment ${segmentIndex+1}`}</h3>
            <div className="formGrid">{(["startSeconds","endSeconds","playbackSpeed"] as const).map(key =>
              <label key={key}>{{startSeconds:"Source start (s)",endSeconds:"Source end (s)",playbackSpeed:"Playback speed"}[key]}
                <input type="number" step="any" min={key==="playbackSpeed" ? .5 : 0} max={key==="playbackSpeed" ? 2 : duration}
                  value={segment[key] ?? 1} onChange={event => {
                    if (Number.isFinite(event.target.valueAsNumber)) edit({[key]:event.target.valueAsNumber});
                  }}/></label>)}</div>
            {warning ? <p className="editorialWarning">{warning}</p> : null}
            {segment.evidence && Object.keys(segment.evidence).length ? <details><summary>Segment evidence</summary>
              {Object.entries(segment.evidence).map(([key,value]) => <p key={key}>{value}</p>)}</details> : null}</>},
          {name:"Layout",content:<>{layoutControls}{segment.directorDecision?.regionOfInterest ?
            <p className="hint">Keep in frame · {segment.directorDecision.regionOfInterest}</p> : null}</>},
          {name:"Captions",content:captions},
          {name:"Audio",content:<><label className="check"><input type="checkbox" checked={!!segment.normaliseAudio}
            onChange={event => edit({normaliseAudio:event.target.checked})}/> Normalise audio</label>
            <label className="check"><input type="checkbox" checked={!!segment.audioFadeMs}
              onChange={event => edit({audioFadeMs:event.target.checked ? 12 : 0})}/> Soften discontinuous audio cuts</label></>},
        ]}/>
      </aside>
    </div>
    <section className="timelinePanel">
      <h2>Timeline {mapping ? <small>{seconds(mapping.durationSeconds)}</small> : null}</h2>
      {mapping ? <TimeRuler duration={mapping.durationSeconds} playhead={playhead} seek={source ? scrub : undefined}>
        <div className="storyTrack" role="group" aria-label="Output segments">
          {mapping.segments.map((cut,i) => <button type="button" key={cut.id} aria-pressed={segment.id===cut.id}
            aria-label={`${i+1} ${draft.segments.find(item=>item.id===cut.id)?.purpose || "Segment"}, ${seconds(cut.outputStartSeconds)} to ${seconds(cut.outputEndSeconds)}`}
            style={{flexBasis:`${100*cut.durationSeconds/mapping.durationSeconds}%`}} onClick={() => select(cut.id)}>
            <span>{i+1}</span> {draft.segments.find(item=>item.id===cut.id)?.purpose || "Segment"}</button>)}
        </div>
        <div className="captionTrack" role="group" aria-label="Caption track">
          {mapping.segments.flatMap(cut => {
            const item = draft.segments.find(value => value.id===cut.id);
            return (item?.captionsEnabled===false ? [] : item?.captions ?? []).map((cue,index) => {
              const start = Math.max(cut.sourceStartSeconds,cue.start);
              const end = Math.min(cut.sourceEndSeconds,cue.end);
              if (end<=start) return null;
              const offset = cut.outputStartSeconds+(start-cut.sourceStartSeconds)/cut.effectiveSpeed;
              const width = (end-start)/cut.effectiveSpeed;
              return <i key={`${cut.id}-${index}`} title={cue.text} style={{
                left:`${100*offset/mapping.durationSeconds}%`,width:`${100*width/mapping.durationSeconds}%`}}/>;
            });
          })}
        </div>
      </TimeRuler> : <p className="hint">The output ruler appears once the current cuts validate.</p>}
    </section>
  </form>;
}
