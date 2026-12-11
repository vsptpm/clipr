"use client";

import { useCallback, useEffect, useState } from "react";
import { LoadingState, megabytes } from "./studio-ui";

type Check = {name?: string; status: string; detail: string; available?: boolean};
type Category = {key: string; label: string; bytes: number; files: number; disposable: boolean; note: string};
type Waiting = {id: string; kind: string; kindName: string; project: string; reason: string};
export type SystemReport = {
  health: {
    worker: Check & {heartbeatAgeSeconds: number | null; active: boolean};
    tools: Check[]; models: Check[];
    database: Check & {ok: boolean; bytes: number};
    disk: {path: string; freeBytes: number | null; totalBytes: number | null; status: string};
    backup: {takenAt: string | null; verifiedAt?: string | null; destination?: string | null; result?: "ok" | "failed" | null;
      ageDays?: number | null; status: string; detail: string};
  };
  storage: {categories: Category[]; leftoverJobFolders: number; measuredAt: number; cachedSeconds: number};
  queue: {counts: Record<string, number>; renderFirst: boolean; error?: string;
    running: {kind: string; kindName: string; project: string; state: string; stage: string; detail: string} | null;
    waiting: Waiting[]};
  policy: string;
};

const GOOD = new Set(["OK"]);
const NEUTRAL = new Set(["Not recorded", "Not set up"]);

/** A text badge, so status never depends on colour alone. */
function Badge({status}: {status: string}) {
  const tone = GOOD.has(status) ? "success" : NEUTRAL.has(status) ? "neutral" : "active";
  return <span className={`statusPill ${tone}`} data-system-status={status}>{status}</span>;
}

function bytes(value: number | null | undefined) {
  if (value==null) return "Unknown";
  return value<1e6 ? `${Math.round(value/1e3)} kB` : megabytes(value);
}

const JOB_STATES = [["queued","Queued"],["running","Running"],["cancelling","Cancelling"],["completed","Completed"],["cancelled","Cancelled"],["failed","Failed"]] as const;

/** Read-only operational summary on Settings (GET /api/system). Fetched when Settings opens and on Refresh; never polls. */
export function SystemPanel() {
  const [report, setReport] = useState<SystemReport | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const load = useCallback(async (refresh: boolean) => {
    setLoading(true);
    try {
      const response = await fetch(`/api/system${refresh ? "?refresh=true" : ""}`, {cache: "no-store"});
      if (!response.ok) throw new Error(`System status is unavailable (${response.status})`);
      setReport(await response.json());
      setError("");
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "System status is unavailable");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(false); }, [load]);

  const health = report?.health;
  return <section className="systemSection" aria-labelledby="system-heading" data-system>
    <div className="sectionHead"><div><h2 id="system-heading">System</h2>
      <p className="hint">A read-only report on this computer. Nothing is deleted automatically.</p></div>
      <button className="button" disabled={loading} onClick={() => void load(true)} data-system-refresh>
        {loading ? "Refreshing…" : "Refresh"}</button></div>
    {error ? <p role="alert" className="error">{error}</p> : null}
    {!report ? (error ? null : <LoadingState label="Loading system status"/>) : <div className="systemGrid">
      <div className="panel" data-system-card="health"><h3>Health</h3><dl className="metrics">
        <div><dt>Processing worker<span className="hint">{health!.worker.detail}</span></dt><dd><Badge status={health!.worker.status}/></dd></div>
        {health!.tools.map(tool => <div key={tool.name}><dt>{tool.name==="ffmpeg" ? "FFmpeg" : "ffprobe"}<span className="hint">{tool.detail}</span></dt>
          <dd><Badge status={tool.status}/></dd></div>)}
        {health!.models.map(model => <div key={model.name}><dt>{model.name}<span className="hint">{model.detail}</span></dt>
          <dd><Badge status={model.status}/></dd></div>)}
        <div><dt>Studio database<span className="hint">{health!.database.detail} · {bytes(health!.database.bytes)}</span></dt>
          <dd><Badge status={health!.database.status}/></dd></div>
        <div><dt>Free disk space<span className="hint">{bytes(health!.disk.freeBytes)} free of {bytes(health!.disk.totalBytes)}</span></dt>
          <dd><Badge status={health!.disk.status}/></dd></div>
        <div data-system-backup><dt>Last verified backup<span className="hint">{health!.backup.detail}</span></dt>
          <dd><Badge status={health!.backup.status}/></dd></div>
      </dl><p className="hint" data-system-backup-hint>Back up: <code>python -m studio.backup snapshot &lt;folder&gt;</code></p></div>
      <div className="panel" data-system-card="storage"><h3>Storage</h3><dl className="metrics">
        {report.storage.categories.map(category => <div key={category.key} data-storage-category={category.key}>
          <dt>{category.label}<span className="hint">{category.note}</span></dt>
          <dd>{bytes(category.bytes)}<span className="hint">{category.disposable ? "Can be cleaned up" : "Kept"}</span></dd></div>)}
      </dl><p className="hint">Nothing is deleted automatically. Measured {report.storage.cachedSeconds ? `${report.storage.cachedSeconds} s ago` : "just now"}.</p></div>
      <div className="panel" data-system-card="jobs"><h3>Jobs</h3><dl className="metrics">
        {JOB_STATES.map(([key,label]) => <div key={key}><dt>{label}</dt><dd>{report.queue.counts[key] ?? 0}</dd></div>)}
        <div><dt>Render-first order (experimental)</dt><dd>{report.queue.renderFirst ? "On" : "Off"}</dd></div>
      </dl>
        <h4>Running now</h4>
        {report.queue.running ? <p data-system-running>{report.queue.running.kindName} for {report.queue.running.project}
          <span className="hint">{report.queue.running.stage}{report.queue.running.detail ? ` · ${report.queue.running.detail}` : ""}</span></p> :
          <p className="hint">No job is running.</p>}
        {report.queue.waiting.length ? <><h4>Waiting</h4><ul className="systemWaiting">{report.queue.waiting.map(job =>
          <li key={job.id}><strong>{job.kindName} for {job.project}</strong><span className="hint">{job.reason}</span></li>)}</ul></> : null}
        {report.queue.error ? <p className="hint">The queue could not be read: {report.queue.error}</p> : null}
      </div>
    </div>}
  </section>;
}
