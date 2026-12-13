import { Link } from "react-router-dom";
import { api } from "../api";
import { useAuth } from "../auth";
import { Badge, statusTone, useAsync } from "../components/common";

export default function Dashboard() {
  const { me, can } = useAuth();
  const sessions = useAsync(() => (can("artifact.read") ? api<any[]>("sessions") : Promise.resolve([])), []);
  const queue = useAsync(() => (can("mask.edit") ? api<any[]>("validation-queue") : Promise.resolve([])), []);
  const status = useAsync(() => (can("jobs.read") ? api<any>("system/status") : Promise.resolve(null)), []);
  const reports = useAsync(() => (can("records.browse") ? api<any[]>("reports") : Promise.resolve([])), []);
  const pendingGC = (reports.data || []).flatMap((r: any) => r.versions.filter((v: any) => v.status === "pending"));
  return (
    <div className="page">
      <h1>Welcome, {me?.display_name}</h1>
      <p className="muted">{me?.role_labels.join(", ")} · permissions are enforced on the server for every request.</p>
      <div className="grid4">
        <div className="stat"><b>{sessions.data?.length ?? "–"}</b><span>inspection sessions</span></div>
        <div className="stat"><b>{queue.data?.length ?? "–"}</b><span>masks awaiting GF</span></div>
        <div className="stat"><b>{pendingGC.length}</b><span>reports awaiting GC</span></div>
        <div className="stat"><b>{status.data ? (status.data.jobs_by_status.RUNNING || 0) : "–"}</b><span>jobs running</span></div>
      </div>
      {status.data ? (
        <section className="card">
          <h2>Asynchronous workers</h2>
          <div className="row wrap">{Object.entries(status.data.jobs_by_status).map(([k, v]) =>
            <Badge key={k} tone={statusTone(k)}>{k}: {String(v)}</Badge>)}</div>
          <table><thead><tr><th>Worker</th><th>Last heartbeat</th><th>Age</th></tr></thead><tbody>
            {status.data.workers.map((w: any) => <tr key={w.worker_id}><td>{w.worker_id}</td><td>{w.last_heartbeat}</td>
              <td>{w.age_seconds}s</td></tr>)}
          </tbody></table>
        </section>) : null}
      <section className="card">
        <h2>Recent sessions</h2>
        <table><thead><tr><th>Artifact</th><th>Session</th><th>Photographs</th><th>Catalog</th><th>Status</th></tr></thead>
          <tbody>{(sessions.data || []).slice(0, 12).map((s: any) => (
            <tr key={s.id}><td>{s.artifact?.title}</td><td><Link to={`/sessions/${s.id}`}>{s.label}</Link></td>
              <td>{s.captures.length}</td><td>{s.catalog_confirmed ? <Badge tone="good">confirmed</Badge> :
                <Badge tone="warn">not confirmed</Badge>}</td><td><Badge tone={statusTone(s.status)}>{s.status}</Badge></td></tr>))}
          </tbody></table>
      </section>
    </div>
  );
}
