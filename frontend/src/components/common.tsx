import { useEffect, useState, type ReactNode } from "react";
import { ApiProblem, blobUrl, events } from "../api";

export function ProblemBox({ error }: { error: unknown }) {
  if (!error) return null;
  const p = error instanceof ApiProblem ? error.problem : { status: 0, title: String(error) };
  return (
    <div className="problem" role="alert">
      <b>{p.title}</b> {p.status ? <span className="muted">({p.status}{p.code ? ` · ${p.code}` : ""})</span> : null}
      {p.detail ? <div>{String(p.detail)}</div> : null}
    </div>
  );
}

export function useAsync<T>(fn: () => Promise<T>, deps: unknown[] = []) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [tick, setTick] = useState(0);
  useEffect(() => {
    let live = true;
    fn().then((d) => live && (setData(d), setError(null))).catch((e) => live && setError(e));
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, tick]);
  return { data, error, reload: () => setTick((t) => t + 1), setData };
}

export function useAction() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const run = async <T,>(fn: () => Promise<T>): Promise<T | undefined> => {
    setBusy(true); setError(null);
    try { return await fn(); } catch (e) { setError(e); return undefined; } finally { setBusy(false); }
  };
  return { busy, error, run, setError };
}

export function AuthImg({ src, alt, className, overlayText }: { src: string; alt: string; className?: string;
  overlayText?: string }) {
  const [url, setUrl] = useState<string>();
  useEffect(() => {
    let u: string | undefined;
    blobUrl(src).then((x) => { u = x; setUrl(x); }).catch(() => setUrl(undefined));
    return () => { if (u) URL.revokeObjectURL(u); };
  }, [src]);
  return (
    <div className={`imgwrap ${className || ""}`}>
      {url ? <img src={url} alt={alt} /> : <div className="ph muted">loading…</div>}
      {overlayText ? <div className="hyp-overlay">{overlayText}</div> : null}
    </div>
  );
}

export function Badge({ children, tone = "neutral" }: { children: ReactNode; tone?: string }) {
  return <span className={`badge ${tone}`}>{children}</span>;
}

export function statusTone(s?: string | null) {
  if (!s) return "neutral";
  if (/(COMPLETED|validated|approved|usable|verified|Complete|published|ok)/i.test(s)) return "good";
  if (/(FAILED|unusable|rejected|failed|Failed|denied|error)/i.test(s)) return "bad";
  if (/(RUNNING|RETRYING|QUEUED|pending|proposed|draft|Partial|importing|requires)/i.test(s)) return "warn";
  return "neutral";
}

export function JobProgress({ job, onDone }: { job: any; onDone?: (j: any) => void }) {
  const [j, setJ] = useState(job);
  useEffect(() => {
    setJ(job);
    if (!job || ["COMPLETED", "FAILED"].includes(job.status)) return;
    return events(`jobs/${job.id}/events`, (e) => {
      setJ((prev: any) => ({ ...prev, status: e.status, progress: e.percent, stage: e.stage, attempt: e.attempt,
        error: e.error }));
      if (["COMPLETED", "FAILED"].includes(e.status)) onDone?.(e);
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [job?.id]);
  if (!j) return null;
  return (
    <div className="job">
      <div className="row between">
        <span><b>{j.type}</b> <Badge tone={statusTone(j.status)}>{j.status}</Badge>
          {j.attempt > 1 ? <Badge tone="warn">attempt {j.attempt}</Badge> : null}</span>
        <span className="muted">{j.stage}</span>
      </div>
      <div className="bar"><div style={{ width: `${j.progress || 0}%` }} /></div>
      {j.error && j.status !== "COMPLETED" ? <div className="muted small">{j.error}</div> : null}
    </div>
  );
}

export function Field({ label, children }: { label: string; children: ReactNode }) {
  return <label className="field"><span>{label}</span>{children}</label>;
}

export function Empty({ children }: { children: ReactNode }) {
  return <div className="empty muted">{children}</div>;
}
