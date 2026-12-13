import { useState } from "react";
import { api } from "../../api";
import { useAuth } from "../../auth";
import MaskEditor from "../../components/MaskEditor";
import { AuthImg, Badge, Empty, JobProgress, ProblemBox, statusTone, useAction, useAsync } from "../../components/common";
import type { TabProps } from "../SessionWorkspace";

export default function MasksTab({ session, reload, tick }: TabProps) {
  const caps = session.captures.filter((c: any) => c.qc_status === "usable");
  if (!caps.length) return <Empty>No photograph has passed quality control yet.</Empty>;
  return <>{caps.map((c: any) => <CaptureMasks key={c.id} capture={c} session={session} reload={reload} tick={tick} />)}</>;
}

function CaptureMasks({ capture, session, reload, tick }: { capture: any; session: any; reload: () => void; tick: number }) {
  const { me, can } = useAuth();
  const versions = useAsync(() => api<any[]>(`captures/${capture.id}/mask-versions`), [capture.id, tick]);
  const [job, setJob] = useState<any>(null);
  const [editing, setEditing] = useState<any>(null);
  const [sel, setSel] = useState<string | null>(null);
  const [reason, setReason] = useState("");
  const act = useAction();
  const supported = capture.recognition?.status === "recognized";
  const run = () => act.run(async () => {
    const r = await api<any>(`captures/${capture.id}/analysis-jobs`, { method: "POST",
      headers: { "Idempotency-Key": `${Date.now()}-${Math.random().toString(36).slice(2)}` } });
    setJob(r.job);
  });
  const decide = (v: any, decision: string) => act.run(async () => {
    await api(`mask-versions/${v.id}/gf`, { method: "POST", json: { decision, reason: reason || null } });
    setReason(""); versions.reload(); reload();
  });
  const save = (v: any) => (png: Blob, note: string) => act.run(async () => {
    const fd = new FormData();
    fd.append("mask", png, "mask.png"); fd.append("parent_id", v.id); if (note) fd.append("note", note);
    await api(`captures/${capture.id}/mask-versions`, { method: "POST", body: fd });
    setEditing(null); versions.reload();
  });
  const vs = versions.data || [];
  const current = vs.find((v) => v.id === sel) || vs[vs.length - 1];
  const validated = vs.find((v) => v.status === "validated");
  return (
    <section className="card">
      <div className="row between">
        <h2>{capture.filename} {validated ? <Badge tone="good">GF validated (v{validated.version_no})</Badge> : null}</h2>
        {can("analysis.run") ? (
          <button className="primary" disabled={act.busy || !session.catalog_confirmed || !supported} onClick={run}
            title={!session.catalog_confirmed ? "Catalog confirmation is required first" : ""}>
            {vs.some((v) => v.kind === "ai") ? "Re-run crack analysis" : "Run crack analysis (B2)"}</button>) : null}
      </div>
      {!supported ? <div className="note">{capture.recognition?.message}</div> : null}
      {job ? <JobProgress job={job} onDone={() => versions.reload()} /> : null}
      <ProblemBox error={act.error || versions.error} />
      {vs.length ? (
        <div className="grid2">
          <div>
            <table><thead><tr><th>Version</th><th>Kind</th><th>Status</th><th>Pixels</th><th>By</th><th /></tr></thead><tbody>
              {vs.map((v) => (
                <tr key={v.id} className={current?.id === v.id ? "sel" : ""} onClick={() => setSel(v.id)}>
                  <td>v{v.version_no} {v.run_no > 1 ? <span className="muted small">run {v.run_no}</span> : null}</td>
                  <td>{v.kind === "ai" ? <Badge tone="warn">AI (simulated)</Badge> : <Badge>edited</Badge>}</td>
                  <td><Badge tone={statusTone(v.status)}>{v.status}</Badge></td><td>{v.pixel_count}</td>
                  <td className="small">{v.created_by ? (v.created_by === me?.id ? "you" : "reviewer") : v.provider}</td>
                  <td>{v.frozen ? "🔒" : ""}</td></tr>))}
            </tbody></table>
            {current ? (
              <div className="small">
                <p>{current.note}</p>
                {current.mean_confidence != null ? <p className="muted">Simulated mean confidence {current.mean_confidence}</p> : null}
                {current.decisions?.map((d: any) => <div key={d.id} className="muted">{d.checkpoint} {d.decision}
                  {d.reason ? ` — ${d.reason}` : ""} ({d.actor_roles.join(", ")}, {new Date(d.at).toLocaleString()})</div>)}
                {!current.frozen && !validated ? (
                  <div className="decide">
                    {can("mask.edit") ? <button onClick={() => setEditing(current)}>Edit in mask editor</button> : null}
                    {can("mask.validate") ? (<>
                      <input placeholder="Reason (required to reject or route)" value={reason} onChange={(e) => setReason(e.target.value)} />
                      <div className="row">
                        <button className="good" disabled={act.busy} onClick={() => decide(current, "accept")}>GF accept</button>
                        <button className="warn" disabled={act.busy} onClick={() => decide(current, "requires_further_validation")}>Needs further validation</button>
                        <button className="bad" disabled={act.busy} onClick={() => decide(current, "reject")}>Reject</button>
                      </div>
                      {current.created_by === me?.id ? <p className="muted small">You edited this version: separation of duties
                        requires another trained reviewer to decide GF.</p> : null}
                    </>) : null}
                  </div>) : null}
              </div>) : null}
          </div>
          <div>
            {editing ? (
              <MaskEditor imageUrl={capture.original_url} maskUrl={editing.mask_url} busy={act.busy} onSave={save(editing)} />
            ) : current ? (
              current.overlay_url ? <AuthImg src={current.overlay_url} alt="AI overlay (simulated)" className="large" /> :
                <AuthImg src={current.mask_url} alt="mask" className="large mask" />
            ) : null}
            {editing ? <button className="ghost" onClick={() => setEditing(null)}>Cancel editing</button> : null}
          </div>
        </div>) : <p className="muted">No mask versions yet.</p>}
    </section>
  );
}
