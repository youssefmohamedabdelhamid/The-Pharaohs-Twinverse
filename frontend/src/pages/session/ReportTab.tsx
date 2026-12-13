import { useEffect, useState } from "react";
import { api } from "../../api";
import { useAuth } from "../../auth";
import { Badge, Empty, JobProgress, ProblemBox, statusTone, useAction, useAsync } from "../../components/common";
import type { TabProps } from "../SessionWorkspace";

export default function ReportTab({ session, tick }: TabProps) {
  const { can } = useAuth();
  const reps = useAsync(() => api<any[]>(`sessions/${session.id}/reports`), [session.id, tick]);
  const [job, setJob] = useState<any>(null);
  const act = useAction();
  const request = () => act.run(async () => {
    const r = await api<any>(`sessions/${session.id}/reports`, { method: "POST" });
    setJob(r.job); reps.reload();
  });
  return (
    <div>
      <div className="row between">
        <p className="muted">Reports cite GF-validated evidence only. Restoration candidates are excluded. Every claim is
          checked by the cite-or-abstain verifier.</p>
        {can("report.draft") ? <button className="primary" onClick={request} disabled={act.busy}>Draft condition report</button> : null}
      </div>
      <ProblemBox error={act.error || reps.error} />
      {job ? <JobProgress job={job} onDone={() => reps.reload()} /> : null}
      {(reps.data || []).length === 0 ? <Empty>No report yet.</Empty> : null}
      {(reps.data || []).map((r: any) => <ReportCard key={r.id} report={r} onChange={reps.reload} />)}
    </div>
  );
}

const GROUPS: [string, string[]][] = [["Verified facts", ["fact"]], ["Measurements", ["measurement"]],
  ["Interpretation", ["interpretation", "examination_required"]], ["Limitations", ["limitation"]]];

function ReportCard({ report, onChange }: { report: any; onChange: () => void }) {
  const { me, can } = useAuth();
  const v = report.versions[report.versions.length - 1];
  const [claims, setClaims] = useState<any[]>(v.claims);
  const [reason, setReason] = useState("");
  useEffect(() => setClaims(v.claims), [v.id, v.claims]);
  const act = useAction();
  const dirty = JSON.stringify(claims.map((c) => c.text)) !== JSON.stringify(v.claims.map((c: any) => c.text));
  const exportPdf = () => act.run(async () => {
    const b = await api<Blob>(`reports/${report.id}/versions/${v.version_no}/export.pdf`);
    const u = URL.createObjectURL(b);
    const a = document.createElement("a");
    a.href = u; a.download = `condition_report_v${v.version_no}.pdf`; a.click();
    setTimeout(() => URL.revokeObjectURL(u), 2000);
  });
  return (
    <section className="card">
      <div className="row between">
        <h2>Condition report · v{v.version_no} <Badge tone={statusTone(v.status)}>{v.status}</Badge>
          {v.unsupported_count ? <Badge tone="bad">{v.unsupported_count} unsupported</Badge> : null}</h2>
        <span className="muted small">author {report.requested_by?.display_name} · hash {v.content_hash?.slice(0, 12)}</span>
      </div>
      {v.status === "drafting" ? <p className="muted">Drafting…</p> : null}
      {GROUPS.map(([title, kinds]) => {
        const cs = claims.map((c, i) => [c, i] as const).filter(([c]) => kinds.includes(c.kind));
        if (!cs.length) return null;
        return (
          <div key={title}><h3>{title}</h3>
            {cs.map(([c, i]) => (
              <div key={c.id} className={`claim ${c.support}`}>
                {v.status === "draft" && can("report.draft") ? (
                  <textarea value={c.text} onChange={(e) => setClaims(claims.map((x, j) => j === i ? { ...x, text: e.target.value } : x))} />
                ) : <span>{c.text}</span>}
                <span className="cites">{(c.citations || []).map((x: string) => <code key={x}>[{x}]</code>)}</span>
                <Badge tone={c.support === "supported" ? "good" : "bad"}>{c.support}</Badge>
                {c.verification_note ? <div className="small muted">{c.verification_note}</div> : null}
              </div>))}
          </div>);
      })}
      <details><summary>Evidence bundle ({v.evidence?.items?.length} items)</summary>
        <table><tbody>{(v.evidence?.items || []).map((e: any) => <tr key={e.id}><td><code>{e.id}</code></td><td>{e.label}</td>
          <td>{e.value}</td><td className="small muted">{e.source}</td></tr>)}</tbody></table>
        <p className="small muted">Excluded: {(v.evidence?.excluded || []).join(", ")}</p></details>
      <div className="row wrap">
        {v.status === "draft" && can("report.draft") ? (<>
          <button disabled={!dirty || act.busy} onClick={() => act.run(async () => {
            await api(`reports/${report.id}/versions`, { method: "POST", json: { base_version_no: v.version_no, claims } });
            onChange();
          })}>Save edits as new version</button>
          <button className="primary" disabled={dirty || act.busy} onClick={() => act.run(async () => {
            await api(`reports/${report.id}/versions/${v.version_no}/submit`, { method: "POST" }); onChange();
          })}>Submit for GC</button></>) : null}
        {v.status === "pending" && can("report.approve") ? (<>
          <input placeholder="Reason (required to reject)" value={reason} onChange={(e) => setReason(e.target.value)} />
          <button className="good" disabled={act.busy} onClick={() => act.run(async () => {
            await api(`reports/${report.id}/versions/${v.version_no}/decision`, { method: "POST", json: { decision: "approve", reason: reason || null } });
            onChange();
          })}>GC approve</button>
          <button className="bad" disabled={act.busy} onClick={() => act.run(async () => {
            await api(`reports/${report.id}/versions/${v.version_no}/decision`, { method: "POST", json: { decision: "reject", reason } });
            onChange();
          })}>Reject</button>
          {report.requested_by?.id === me?.id ? <span className="muted small">You authored this report: another Lead
            Conservator must decide GC.</span> : null}</>) : null}
        {v.status === "approved" && can("report.export") ? <button onClick={exportPdf}>Export PDF</button> : null}
        {["draft", "approved", "rejected"].includes(v.status) && can("report.draft") ? <button disabled={act.busy} onClick={() => act.run(async () => {
          await api(`reports/${report.id}/evidence-refresh`, { method: "POST" }); onChange();
        })} title="New evidence opens a new version that needs its own GC decision; approved versions never change">Refresh evidence (new version)</button> : null}
      </div>
      {v.decisions?.map((d: any) => <div key={d.id} className="small muted">{d.checkpoint} {d.decision} · {d.actor_roles.join(", ")} ·
        {new Date(d.at).toLocaleString()} {d.reason ? `· ${d.reason}` : ""}</div>)}
      <ProblemBox error={act.error} />
    </section>
  );
}
