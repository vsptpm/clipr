"use client";

import { useEffect, useEffectEvent, useRef, useState } from "react";
import { CaptionModeSelect, type Cue } from "./caption-review";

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

export function StoryPlayback({ source, mapping, segments }: { source: string; mapping: Mapping; segments: Segment[] }) {
  const video = useRef<HTMLVideoElement>(null);
  const index = useRef(0);
  const playing = useRef(false);
  const [active, setActive] = useState<number | null>(null);
  const [failure, setFailure] = useState("");
  const [caption, setCaption] = useState("");
  const [overlay, setOverlay] = useState("");
  const cuts = mapping.segments;
  const running = active!==null;
  const sequence = useEffectEvent(() => ({cuts,segments}));

  useEffect(() => {
    if (!running) return;
    let animation = 0;
    const media = video.current;
    function tick() {
      const {cuts,segments} = sequence();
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
      if (media && playing.current && !media.seeking) {
        const segment = segments[index.current];
        const visible = segment?.captionsEnabled!==false
          ? segment?.captions?.filter((item) => item.start<=media.currentTime && media.currentTime<item.end)
          : undefined;
        setCaption(visible?.find((item) => item.textMode!=="overlay")?.text ?? "");
        setOverlay(visible?.find((item) => item.textMode==="overlay")?.text ?? "");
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
    const first = cuts[0];
    try {
      index.current = 0;
      media.currentTime = first.sourceStartSeconds;
      media.playbackRate = first.effectiveSpeed;
      playing.current = true;
      await media.play();
      setActive(0);
    } catch {
      playing.current = false;
      setFailure("The local video could not be played in this browser.");
    }
  }

  return <div className="storyPlayback">
    <div className="sourceMonitor"><video ref={video} src={source} preload="metadata" playsInline aria-label="Source sequence preview"
      onEnded={() => {
        if (index.current+1===cuts.length) {
          playing.current = false;
          setActive(null);
        }
      }}/>{running && caption ? <p className="sourceCaption">{caption}</p> : null}
      {running && overlay ? <p className="sourceCaption sourceOverlay">{overlay}</p> : null}</div>
    <div className="actions"><button type="button" onClick={() => void play()}>{active===null ? "Play source sequence" : "Stop preview"}</button>
      <span aria-live="polite">{active===null ? "Source preview" : `Playing segment ${active+1} of ${cuts.length}`}</span></div>
    {failure ? <p role="alert">{failure}</p> : null}
  </div>;
}

export function StoryEditor({ initial, duration, source, existingCaptions, mapStory, onSave, busy }: {
  initial: StoryTimeline; duration: number; source?: string; existingCaptions: Record<string,Cue[]>;
  mapStory: (story: StoryTimeline, signal?: AbortSignal) => Promise<StoryTimeline>;
  onSave: (story: StoryTimeline) => Promise<void>; busy: boolean;
}) {
  const [draft, setDraft] = useState(initial);
  const [selected, setSelected] = useState(initial.segments[0].id);
  const [undo, setUndo] = useState<StoryTimeline[]>([]);
  const [redo, setRedo] = useState<StoryTimeline[]>([]);
  const [mapped, setMapped] = useState<{ draft: StoryTimeline; mapping?: Mapping }>();
  const [invalid, setInvalid] = useState("");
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

  function change(next: StoryTimeline) {
    setUndo((history) => [...history.slice(-39),draft]);
    setRedo([]);
    setDraft({...next,mapping:undefined});
    setInvalid("");
  }
  function edit(patch: Partial<Segment>) {
    change({...draft,segments:draft.segments.map((item) => item.id===segment.id ? {...item,...patch} : item)});
  }
  function move(offset: number) {
    const segments = [...draft.segments];
    segments.splice(segmentIndex+offset,0,...segments.splice(segmentIndex,1));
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
  }
  function editCue(index: number, patch: Partial<Cue>) {
    edit({captions:segment.captions?.map((cue,i) => i===index ? {...cue,...patch,words:undefined} : cue)});
  }

  return <form className="panel editor storyEditor" onSubmit={(event) => {
    event.preventDefault();
    if (mapping) void onSave({...draft,mapping});
  }}>
    <h2>Edit story</h2>
    <label>Title<input value={draft.title} required onChange={(event) => change({...draft,title:event.target.value})}/></label>
    <div className="actions">
      <button type="button" disabled={!undo.length} onClick={() => {
        setRedo([draft,...redo]); setDraft(undo[undo.length-1]); setUndo(undo.slice(0,-1));
      }}>Undo</button>
      <button type="button" disabled={!redo.length} onClick={() => {
        setUndo([...undo,draft]); setDraft(redo[0]); setRedo(redo.slice(1));
      }}>Redo</button>
      <button type="button" disabled={draft.segments.length>=8} onClick={() => add(false)}>Add segment</button>
      <button type="button" disabled={draft.segments.length>=8} onClick={() => add(true)}>Duplicate segment</button>
    </div>
    {mapping ? <>
      <p className="storyDuration">Total output {seconds(mapping.durationSeconds)}</p>
      <div className="storyTrack" aria-label="Output timeline">
        {mapping.segments.map((cut,i) => <button type="button" key={cut.id} aria-pressed={segment.id===cut.id}
          aria-label={`Segment ${i+1}, ${seconds(cut.outputStartSeconds)} to ${seconds(cut.outputEndSeconds)}`}
          style={{flexGrow:cut.durationSeconds}} onClick={() => setSelected(cut.id)}>{i+1}</button>)}
      </div>
    </> : null}
    <ol className="storySegments">
      {draft.segments.map((item,i) => {
        const cut = mapping?.segments.find((value) => value.id===item.id);
        return <li key={item.id}><button type="button" aria-pressed={item.id===segment.id} onClick={() => setSelected(item.id)}>
          <strong>Segment {i+1}{item.purpose ? " · "+item.purpose : ""}</strong>
          <span>Source {seconds(item.startSeconds)}–{seconds(item.endSeconds)}</span>
          {cut ? <span>Output {seconds(cut.outputStartSeconds)}–{seconds(cut.outputEndSeconds)} · {seconds(cut.durationSeconds)}</span> : null}
        </button></li>;
      })}
    </ol>
    <div className="actions">
      <button type="button" disabled={segmentIndex===0} onClick={() => move(-1)}>Move earlier</button>
      <button type="button" disabled={segmentIndex===draft.segments.length-1} onClick={() => move(1)}>Move later</button>
      <button type="button" disabled={draft.segments.length===1} onClick={() => {
        change({...draft,segments:draft.segments.filter((item) => item.id!==segment.id)});
      }}>Remove segment</button>
    </div>
    <fieldset>
      <legend>Segment {segmentIndex+1}</legend>
      <div className="formGrid">
        {(["startSeconds","endSeconds","playbackSpeed"] as const).map((key) => <label key={key}>
          {{startSeconds:"Source start (s)",endSeconds:"Source end (s)",playbackSpeed:"Playback speed"}[key]}
          <input type="number" step="any" min={key==="playbackSpeed" ? .5 : 0} max={key==="playbackSpeed" ? 2 : duration}
            value={segment[key] ?? 1} onChange={(event) => {
              if (Number.isFinite(event.target.valueAsNumber)) edit({[key]:event.target.valueAsNumber});
            }}/>
        </label>)}
        <label>Layout<select value={segment.framing?.mode ?? "full-frame"}
          onChange={(event) => edit({framing:{mode:event.target.value as Layout}})}>
          {layouts.map(([id,label]) => <option key={id} value={id}>{label}</option>)}
        </select></label>
        <label className="check"><input type="checkbox" checked={!!segment.normaliseAudio}
          onChange={(event) => edit({normaliseAudio:event.target.checked})}/>Normalise audio</label>
        <label className="check"><input type="checkbox" checked={!!segment.audioFadeMs}
          onChange={(event) => edit({audioFadeMs:event.target.checked ? 12 : 0})}/>Soften discontinuous audio cuts</label>
        <label className="check"><input type="checkbox" checked={segment.captionsEnabled!==false}
          onChange={(event) => edit({captionsEnabled:event.target.checked})}/>Show captions</label>
      </div>
      {segment.directorDecision?.regionOfInterest ? <p>Keep in frame · {segment.directorDecision.regionOfInterest}</p> : null}
      {segment.evidence?.visual ? <p>Picture evidence · {segment.evidence.visual}</p> : null}
      {segment.evidence?.speech ? <p>Speech evidence · {segment.evidence.speech}</p> : null}
      {segment.evidence?.audioEvent ? <p>Sound evidence · {segment.evidence.audioEvent}</p> : null}
      {segment.captionsEnabled!==false ? <>
        <label>Caption template<select value={segment.captionAppearance?.template ?? "karaoke"}
          onChange={(event) => edit({captionAppearance:{...segment.captionAppearance,template:event.target.value as Template}})}>
          <option value="minimal">Minimal</option><option value="karaoke">Karaoke</option>
          <option value="bold">Bold creator</option><option value="dynamic">Dynamic emphasis</option>
        </select></label>
        <h3>Caption cues in source time</h3>
        {segment.captions?.map((cue,i) => <div className="cue" key={i}>
          <div><input aria-label={`Cue ${i+1} text`} required value={cue.text} onChange={(event) => editCue(i,{text:event.target.value})}/>
            <CaptionModeSelect mode={cue.textMode} onChange={(textMode) => editCue(i,{textMode})}/></div>
          {(["start","end"] as const).map((key) => <input key={key} aria-label={`Cue ${i+1} source ${key}`}
            type="number" step="any" min={0} max={duration} value={cue[key]} onChange={(event) => {
              if (Number.isFinite(event.target.valueAsNumber)) editCue(i,{[key]:event.target.valueAsNumber});
            }}/>)}
          <button type="button" onClick={() => edit({captions:segment.captions?.filter((_,index) => index!==i)})}>Remove cue</button>
        </div>)}
        <div className="actions">
          {!segment.captions && existingCaptions[segment.id]?.length ? <button type="button"
            onClick={() => edit({captions:existingCaptions[segment.id].map((cue) => ({
              ...cue,start:Math.round(cue.start*1000)/1000,end:Math.round(cue.end*1000)/1000}))})}>Load rendered captions</button> : null}
          <button type="button" onClick={() => {
            const start = Math.max(segment.startSeconds,segment.captions?.at(-1)?.end ?? 0);
            if (start<segment.endSeconds) edit({captions:[...(segment.captions ?? []),{
              start,end:Math.min(start+2,segment.endSeconds),text:"",
            }]});
          }}>Add cue</button>
        </div>
      </> : null}
    </fieldset>
    {source && mapping ? <StoryPlayback key={JSON.stringify(mapping)} source={source} mapping={mapping} segments={draft.segments}/> : null}
    <div className="actions"><button className="primary" disabled={busy || !mapping}>Save changes</button></div>
    {invalid ? <p role="alert">{invalid}</p> : null}
  </form>;
}
