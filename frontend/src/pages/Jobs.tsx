import { useEffect } from "react";
import { api } from "../api";
import { Badge, statusTone, useAsync } from "../components/common";

export function JobsTable({ jobs }: { jobs: any[] }) {
  return (
    <table><thead><tr><th>Type</th><th>Status</th><th>Attempt</th><th>Progress</th><th>Worker</th><th>Queued → first progress</th><th>Duration</th><th>History</th></tr></thead>
      <tbody>{jobs.map((j) => {
        const q = new Date(j.created_at).getTime();
        const fp = j.first_progress_at ? ((new Date(j.first_progress_at).getTime() - q) / 1000).toFixed(2) + "s" : "—";
        const dur = j.finished_at ? ((new Date(j.finished_at).getTime() - q) / 1000).toFixed(1) + "s" : "—";
        return (
          <tr key={j.id}><td>{j.type}</td><td><Badge tone={statusTone(j.status)}>{j.status}</Badge></td>
            <td>{j.attempt}/{j.max_attempts}</td><td>{j.progress}% <span className="muted small">{j.stage}</span></td>
            <td className="small">{j.worker_id || "—"}</td><td>{fp}</td><td>{dur}</td>
            <td className="small muted">{j.history.map((h: any) => h.event).join(" → ")}</td></tr>);
      })}</tbody></table>
  );
}

export default function Jobs() {
  const jobs = useAsync(() => api<any[]>("jobs?limit=200"), []);
  useEffect(() => { const t = setInterval(jobs.reload, 3000); return () => clearInterval(t); }, []); // eslint-disable-line
  return <div className="page"><h1>Jobs & progress</h1>
    <p className="muted">Asynchronous work runs in separate worker containers. Heartbeats every 5 s; a job whose heartbeat is
      older than 20 s is retried by the Job Reaper (max 3 attempts); the first result wins.</p>
    <section className="card"><JobsTable jobs={jobs.data || []} /></section></div>;
}
