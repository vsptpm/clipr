"use client";

/* Batch layout controls (RFM-013): one layout for every clip of a project, recalculating Automatic framing for every
 * clip, and the layout new clips start on. Only cut layouts change: cut times, captions, edits and approvals stay, and
 * existing exports stay linked but are marked outdated. Nothing here transcribes, analyses or calls a provider. */
import { useEffect, useState } from "react";
import { FaceDetectorNote, LAYOUT_CHOICES } from "./editor-tools";

type Request = <T>(path: string, method?: string, body?: object) => Promise<T>;
type Counts = { clips: number; cuts: number; keptManual: number; considered: number; applied: boolean };

export function ProjectLayoutBatch({project, automaticClips, request, act, disabled}: {project: string;
  /** Clips with at least one Automatic cut: what "Recalculate" will plan. */ automaticClips: number;
  request: Request; act: (action: () => Promise<unknown>, message?: string) => Promise<void>; disabled: boolean}) {
  const [layout, setLayout] = useState("fit");
  const [replaceManual, setReplaceManual] = useState(false);
  const [counts, setCounts] = useState<Counts | null>(null);
  const [problem, setProblem] = useState("");
  const [confirmRecalculate, setConfirmRecalculate] = useState(false);
  const [checked, setChecked] = useState(0);
  const body = {layout, replaceManual};
  useEffect(() => {
    let current = true;
    setCounts(null); setProblem("");
    request<Counts>(`projects/${project}/layout/apply`, "POST", {layout, replaceManual, dryRun: true})
      .then(value => { if (current) setCounts(value); })
      .catch((failure: Error) => { if (current) setProblem(failure.message); });
    return () => { current = false; };
  }, [project, layout, replaceManual, request, checked]);
  return <details className="layoutBatchProject" data-layout-batch-project>
    <summary>Layout for all clips</summary>
    <div className="layoutBatchBody">
      <label>Layout<select value={layout} data-layout-batch-choice onChange={event => setLayout(event.target.value)}>
        {LAYOUT_CHOICES.map(([id, label]) => <option key={id} value={id}>{label}</option>)}</select></label>
      <label className="check"><input type="checkbox" data-layout-batch-replace checked={replaceManual}
        onChange={event => setReplaceManual(event.target.checked)}/> Also replace layouts chosen by hand</label>
      <p className="hint" data-layout-batch-count={counts ? counts.clips : undefined}>{problem ? problem : !counts ? "Counting…" :
        counts.clips ? `${counts.clips} of ${counts.considered} clips will change (${counts.cuts} ${counts.cuts===1 ? "segment" : "segments"}).` :
          "No clip would change."}
        {counts?.keptManual ? ` ${counts.keptManual} hand-chosen ${counts.keptManual===1 ? "layout is" : "layouts are"} kept.` : ""}</p>
      <div className="actions">
        <button className="button" type="button" data-layout-batch-apply disabled={disabled || !counts?.clips}
          onClick={() => void act(async () => {
            await request(`projects/${project}/layout/apply`, "POST", {...body, dryRun: false});
            setChecked(value => value+1);
          }, "Layout applied")}>{counts?.clips ? `Apply to ${counts.clips} ${counts.clips===1 ? "clip" : "clips"}` : "Apply"}</button>
      </div>
      <p className="hint">Cut times, captions, edits and approvals stay as they are. Exported videos are kept and marked outdated
        until you export again.{layout==="auto" ? " Automatic is worked out for each clip and shot on its own." : ""}</p>
      <hr/>
      {automaticClips ? confirmRecalculate ? <div className="actions" data-layout-recalculate-confirm>
        <span>Read the faces again for {automaticClips} {automaticClips===1 ? "clip" : "clips"} on this computer? This can take a few minutes.</span>
        <button className="button primary" type="button" data-layout-recalculate-yes disabled={disabled} onClick={() => void act(async () => {
          setConfirmRecalculate(false);
          const result = await request<{failed: {clip: string; error: string}[]}>(`projects/${project}/layout/recalculate`, "POST");
          if (result.failed.length) throw new Error(`${result.failed.length} clips could not be planned: ${result.failed[0].error}`);
        }, "Automatic framing recalculated")}>Recalculate</button>
        <button className="button" type="button" onClick={() => setConfirmRecalculate(false)}>Cancel</button>
      </div> : <button className="button" type="button" data-layout-recalculate-project disabled={disabled}
        onClick={() => setConfirmRecalculate(true)}>Recalculate automatic framing for {automaticClips} {automaticClips===1 ? "clip" : "clips"}</button> :
        <p className="hint">No clip uses Automatic layout.</p>}
      <p className="hint">Recalculating only re-reads the faces in the video. No transcript, analysis or Gemini request.</p>
    </div>
  </details>;
}

/** Settings: the layout new clips start on. Existing clips are not changed. */
export function DefaultLayoutSettings({request, faceReady}: {request: Request; faceReady?: boolean}) {
  const [layout, setLayout] = useState<string | null>(null);
  const [message, setMessage] = useState("");
  useEffect(() => {
    request<{defaultLayout: string}>("settings/layout").then(value => setLayout(value.defaultLayout))
      .catch((failure: Error) => setMessage(failure.message));
  }, [request]);
  return <div className="panel" data-default-layout-settings><h2>Layout for new clips</h2>
    {layout ? <label>Default layout<select value={layout} data-default-layout onChange={event => {
      const value = event.target.value;
      setLayout(value); setMessage("");
      request<{defaultLayout: string}>("settings/layout", "PUT", {layout: value})
        .then(saved => { setLayout(saved.defaultLayout); setMessage("Saved."); })
        .catch((failure: Error) => setMessage(failure.message));
    }}>{LAYOUT_CHOICES.map(([id, label]) => <option key={id} value={id}>{label}</option>)}</select></label> : null}
    {layout ? <FaceDetectorNote mode={layout} ready={faceReady}/> : null}
    <p className="hint">{message || "Clips found from now on start with this layout. Existing clips keep theirs; change them from a project's clip list."}</p>
  </div>;
}
