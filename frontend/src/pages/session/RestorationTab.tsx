import { useState } from "react";
import { api } from "../../api";
import { useAuth } from "../../auth";
import CompareSlider from "../../components/CompareSlider";
import { Badge, Empty, JobProgress, ProblemBox, statusTone, useAction, useAsync } from "../../components/common";
import type { TabProps } from "../SessionWorkspace";

export default function RestorationTab({ session, tick }: TabProps) {
  const caps = session.captures.filter((c: any) => c.qc_status === "usable");
  if (!caps.length) return <Empty>No usable photograph.</Empty>;
  return (
    <div>
      <div className="note">Restoration is optional and runs only on request. It uses the photograph's <b>GF-validated mask</b>,
        so changes stay inside validated damage regions and every candidate is traceable to an approved mask version (ADR-014).
        GR is decided by a Lead Conservator who did not request the candidate.</div>
      {caps.map((c: any) => <CaptureRestoration key={c.id} capture={c} tick={tick} />)}
    </div>
  );
}

function CaptureRestoration({ capture, tick }: { capture: any; tick: number }) {
  const { me, can } = useAuth();
  const list = useAsync(() => api<any[]>(`captures/${capture.id}/restorations`), [capture.id, tick]);
  const [job, setJob] = useState<any>(null);
  const [reason, setReason] = useState("");
  const act = useAction();
  const items = list.data || [];
  return (
    <section className="card">
      <div className="row between">
        <h2>{capture.filename}</h2>
        {can("restoration.request") ? <button className="primary" disabled={act.busy} onClick={() => act.run(async () => {
          const r = await api<any>(`captures/${capture.id}/restorations`, { method: "POST" });
          setJob(r.job); list.reload();
        })}>Request restoration candidate</button> : null}
      </div>
      {job ? <JobProgress job={job} onDone={() => list.reload()} /> : null}
      <ProblemBox error={act.error} />
      {items.map((r: any) => (
        <div key={r.id} className="grid2">
          <div>
            <p><Badge tone={statusTone(r.status)}>{r.status}</Badge> <Badge tone="warn">hypothesis</Badge></p>
            <dl className="small">
              <dt>Requested by</dt><dd>{r.requested_by?.display_name}</dd>
              <dt>Source mask</dt><dd>{r.source_mask_kind} (version {r.source_mask_version_id.slice(0, 8)})</dd>
              <dt>Changed pixels outside mask</dt><dd><b>{r.outside_changed_pixels ?? "—"}</b> (must be 0)</dd>
              <dt>Changed pixels inside mask</dt><dd>{r.inside_changed_pixels ?? "—"}</dd>
              <dt>Method</dt><dd>{r.method}</dd>
            </dl>
            <p className="small muted">{r.note}</p>
            {r.status === "candidate" && can("restoration.review") ? (<>
              <input placeholder="Reason (required to reject)" value={reason} onChange={(e) => setReason(e.target.value)} />
              <div className="row">
                <button className="good" onClick={() => act.run(async () => {
                  await api(`restorations/${r.id}/gr`, { method: "POST", json: { decision: "approve", reason: reason || null } }); list.reload();
                })}>GR approve as hypothesis</button>
                <button className="bad" onClick={() => act.run(async () => {
                  await api(`restorations/${r.id}/gr`, { method: "POST", json: { decision: "reject", reason } }); list.reload();
                })}>Reject</button>
              </div>
              {r.requested_by?.id === me?.id ? <p className="muted small">You requested this candidate; an independent Lead
                Conservator must decide GR.</p> : null}</>) : null}
            {r.decisions?.map((d: any) => <div key={d.id} className="small muted">{d.checkpoint} {d.decision} · {d.actor_roles.join(", ")}</div>)}
          </div>
          {r.candidate_url ? <CompareSlider before={capture.original_url} after={r.candidate_url} /> : <div className="ph muted">no candidate yet</div>}
        </div>))}
    </section>
  );
}
