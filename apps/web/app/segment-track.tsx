"use client";

import { useRef, useState, type KeyboardEvent } from "react";
import { clock } from "./studio-ui";
import { dragGesture } from "./editor-tools";

export type Block = {
  id: string; label: string; sourceStart: number; sourceEnd: number; speed: number; duration: number;
};
export type Edge = "start" | "end";

/** Output segments drawn to scale. Widths are output durations; the labels and trim handles are source times.
 *  Dragging a handle trims the source range. Dragging a body reorders. Buttons and numeric fields elsewhere
 *  remain the precise alternative. */
export function SegmentTrack({blocks,selected,sourceDuration,onSelect,onTrim,onReorder}: {
  blocks: Block[]; selected: string;
  /** Length of the source in seconds: the furthest an end handle can go (UIX-002). */
  sourceDuration: number;
  onSelect: (id: string) => void;
  onTrim: (id: string, edge: Edge, sourceSeconds: number, group: string) => void;
  onReorder?: (from: number, to: number) => void;
}) {
  const track = useRef<HTMLDivElement>(null);
  const gesture = useRef(0);
  const dragged = useRef(false);
  // While a handle moves, widths keep the scale the drag started with so the pointer and the edit stay proportional.
  const [scale,setScale] = useState<number | null>(null);
  const [moving,setMoving] = useState<{from: number; to: number} | null>(null);
  const total = blocks.reduce((sum,block) => sum+block.duration,0);

  function trim(event: React.PointerEvent<HTMLElement>, block: Block, edge: Edge) {
    const width = track.current?.getBoundingClientRect().width || 1;
    const group = `drag:${++gesture.current}`;
    const origin = edge==="start" ? block.sourceStart : block.sourceEnd;
    event.stopPropagation();
    setScale(total);
    dragGesture(event,dx => onTrim(block.id,edge,origin+dx/width*total*block.speed,group),() => setScale(null));
  }

  function nudge(event: KeyboardEvent, block: Block, edge: Edge) {
    const direction = event.key==="ArrowLeft" ? -1 : event.key==="ArrowRight" ? 1 : 0;
    if (!direction) return;
    event.preventDefault();
    onTrim(block.id,edge,(edge==="start" ? block.sourceStart : block.sourceEnd)+direction*(event.shiftKey ? 1 : .1),`key:${block.id}:${edge}`);
  }

  function reorder(event: React.PointerEvent<HTMLElement>, from: number) {
    dragged.current = false;
    if (!onReorder || blocks.length<2) return;
    const edges = [...(track.current?.children ?? [])].map(child => child.getBoundingClientRect().right);
    let target = from;
    dragGesture(event,(_,x) => {
      dragged.current = true;
      const index = edges.findIndex(right => x<right);
      target = index<0 ? blocks.length-1 : index;
      setMoving({from,to:target});
    },moved => {
      setMoving(null);
      if (moved && target!==from) onReorder(from,target);
      // A drag that ends away from the block produces no click, so the flag must not wait for one.
      setTimeout(() => { dragged.current = false; });
    });
  }

  return <div className="storyTrack" ref={track} role="list" aria-label="Output segments" data-reordering={moving ? true : undefined}>
    {blocks.map((block,index) => {
      const range = `${clock(block.sourceStart,true)}–${clock(block.sourceEnd,true)}`;
      const handle = (edge: Edge) => <span className={`trimHandle ${edge}`} role="slider" tabIndex={0}
        aria-label={`${block.label} source ${edge}`} aria-orientation="horizontal"
        aria-valuemin={edge==="start" ? 0 : block.sourceStart} aria-valuemax={edge==="start" ? block.sourceEnd : Math.max(sourceDuration,block.sourceEnd)}
        aria-valuenow={edge==="start" ? block.sourceStart : block.sourceEnd}
        aria-valuetext={`${clock(edge==="start" ? block.sourceStart : block.sourceEnd,true)} in the source`}
        title={`Drag to trim the source ${edge}`} onPointerDown={event => trim(event,block,edge)} onKeyDown={event => nudge(event,block,edge)}/>;
      return <div role="listitem" className="segmentBlock" key={block.id} data-selected={block.id===selected}
        data-moving={moving?.from===index || undefined}
        data-drop={moving && moving.to===index && moving.to!==moving.from ? (moving.to<moving.from ? "before" : "after") : undefined}
        style={{flexBasis:`${total ? 100*block.duration/(scale ?? total) : 100}%`}}>
        {handle("start")}
        <button type="button" className="segmentBody" aria-pressed={block.id===selected}
          aria-description={`${block.duration.toFixed(2)} seconds of output`}
          title={`${block.label} · source ${range} · ${block.duration.toFixed(2)} s output${onReorder && blocks.length>1 ? " · drag to reorder" : ""}`}
          onPointerDown={event => reorder(event,index)}
          onClick={() => { if (!dragged.current) onSelect(block.id); dragged.current = false; }}>
          <strong>{block.label}</strong><small>src {range}</small>
        </button>
        {handle("end")}
      </div>;
    })}
  </div>;
}
