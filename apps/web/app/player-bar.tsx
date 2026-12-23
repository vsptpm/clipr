"use client";

import { useEffect, useState, type RefObject } from "react";
import { Maximize2, Minimize2, Pause, Play, Volume2, VolumeX, X } from "lucide-react";
import { clock } from "./studio-ui";

/** Large view of a preview (UIX-058): the monitor fills the window over everything else. Esc leaves it, and the
 *  key press goes no further, so it does not also close the panel or editor underneath. */
export function useTheatre() {
  const [on,setOn] = useState(false);
  useEffect(() => {
    if (!on) return;
    const key = (event: KeyboardEvent) => {
      if (event.key!=="Escape") return;
      event.stopPropagation(); event.preventDefault(); setOn(false);
    };
    window.addEventListener("keydown",key,true);
    const before = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => { window.removeEventListener("keydown",key,true); document.body.style.overflow = before; };
  },[on]);
  return [on,setOn] as const;
}

/** Transport for the clip previews (UIX-058): a scrubber over the output time, play and pause, sound, and the large view.
 *  `at` and `length` are output seconds; `onSeek` receives an output time. */
export function PlayerBar({media,playing,at,length,playLabel,status,disabled,onToggle,onSeek,theatre,onTheatre}: {
  media: RefObject<HTMLVideoElement | null>; playing: boolean; at: number; length: number; playLabel: string; status?: string;
  disabled?: boolean; onToggle: () => void; onSeek: (time: number) => void; theatre: boolean; onTheatre: (on: boolean) => void;
}) {
  const [muted,setMuted] = useState(false);
  const [volume,setVolume] = useState(1);
  const total = Number.isFinite(length) && length>0 ? length : 0;
  const played = total ? Math.min(100,Math.max(0,at/total*100)) : 0;
  return <div className="playerBar" data-player-bar>
    <input className="playerScrub" type="range" min={0} max={total || 1} step={0.01} value={Math.min(at,total)} disabled={disabled || !total}
      aria-label="Position in the clip" aria-valuetext={`${clock(at,true)} of ${clock(total,true)}`}
      style={{"--played":played+"%"} as React.CSSProperties} onChange={event => onSeek(Number(event.target.value))}/>
    <div className="monitorControls">
      <button className="button playerPlay" type="button" disabled={disabled} onClick={onToggle}>
        {playing ? <><Pause size={14}/><b>Pause</b></> : <><Play size={14}/><b>{playLabel}</b></>}</button>
      {status!==undefined ? <span className="playerStatus" aria-live="polite">{status}</span> : null}
      <span className="monitorTime">{clock(at,true)} / {clock(total,true)}</span>
      <span className="playerTools">
        {/* UIX-005: the volume slider opens beside the sound button on hover or keyboard focus. Zero is mute; above zero turns the sound on. */}
        <span className="playerSound">
          <input className="playerVolume" type="range" min={0} max={1} step={0.05} value={muted ? 0 : volume} data-player-volume
            aria-label="Volume" aria-valuetext={`${Math.round((muted ? 0 : volume)*100)}%`} title="Volume"
            onChange={event => {
              const next = Math.min(1,Math.max(0,Number(event.target.value)));
              if (media.current) { media.current.volume = next; media.current.muted = next===0; }
              setVolume(next); setMuted(next===0);
            }}/>
          <button className="iconButton" type="button" data-player-mute aria-pressed={muted} aria-label={muted ? "Turn sound on" : "Mute"} title={muted ? "Turn sound on" : "Mute"}
            onClick={() => {
              const next = !muted;
              // Turning the sound back on from a slider left at zero restores full volume, so the button always does something.
              const level = !next && volume===0 ? 1 : volume;
              if (media.current) { media.current.muted = next; media.current.volume = level; }
              setMuted(next); setVolume(level);
            }}>
            {muted ? <VolumeX size={16}/> : <Volume2 size={16}/>}</button>
        </span>
        <button className="iconButton" type="button" data-theatre-toggle aria-pressed={theatre} aria-label={theatre ? "Leave large view" : "Large view"}
          title={theatre ? "Leave large view (Esc)" : "Large view"} onClick={() => onTheatre(!theatre)}>
          {theatre ? <Minimize2 size={16}/> : <Maximize2 size={16}/>}</button>
      </span>
    </div>
  </div>;
}

/** The close button shown in the corner of the large view. */
export function TheatreClose({onClose}: {onClose: () => void}) {
  return <button className="iconButton theatreClose" type="button" aria-label="Leave large view" title="Leave large view (Esc)" onClick={onClose}><X size={18}/></button>;
}

/** A play mark over a paused picture, so the monitor reads as playable. Decorative: the picture itself takes the click. */
export function PlayHint({show}: {show: boolean}) {
  return show ? <span className="monitorPlayHint" aria-hidden="true"><Play size={26}/></span> : null;
}
