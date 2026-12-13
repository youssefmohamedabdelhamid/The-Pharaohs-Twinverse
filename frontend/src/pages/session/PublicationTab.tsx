import { useState } from "react";
import { api } from "../../api";
import { useAuth } from "../../auth";
import { AuthImg, Badge, JobProgress, ProblemBox, statusTone, useAction, useAsync } from "../../components/common";
import type { TabProps } from "../SessionWorkspace";

export default function PublicationTab({ session, tick }: TabProps) {
  const { me, can } = useAuth();
  const st = useAsync(() => api<any>(`sessions/${session.id}/publication`), [session.id, tick]);
  const [job, setJob] = useState<any>(null);
  const [reason, setReason] = useState("");
  const [pick, setPick] = useState("");
  const act = useAction();
  if (!st.data) return <ProblemBox error={st.error} />;
  const pre = st.data.prerequisites;
  return (
    <div>
      <section className="card">
        <h2>Visitor pack prerequisites (optional publication)</h2>
        <div className="readiness">
          <Badge tone={pre.report_version_id ? "good" : "neutral"}>{pre.report_version_id ? "✓" : "○"} GC-approved record</Badge>
          <Badge tone={pre.twin_id ? "good" : "neutral"}>{pre.twin_id ? "✓" : "○"} Validated twin</Badge>
          <Badge tone={pre.mapping_id ? "good" : "neutral"}>{pre.mapping_id ? "✓" : "○"} Suitable crack layer {pre.mapping_outcome ? `(${pre.mapping_outcome})` : ""}</Badge>
        </div>
        {!pre.ok ? <p className="muted">Missing: {pre.missing.join("; ")}. The condition record stays valid without publication.</p> : null}
        {can("pack.prepare") ? <button className="primary" disabled={act.busy} onClick={() => act.run(async () => {
          await api(`sessions/${session.id}/visitor-packs`, { method: "POST" }); st.reload();
        })}>Request visitor pack</button> : null}
        <ProblemBox error={act.error} />
      </section>
      {st.data.packs.map((p: any) => (
        <section key={p.id} className="card">
          <div className="row between"><h2>Visitor pack v{p.version_no} <Badge tone={statusTone(p.status)}>{p.status}</Badge></h2>
            <span className="small muted">prepared by {p.prepared_by?.display_name}</span></div>
          {p.status === "awaiting_prereqs" ? <p className="muted">Request pending. Missing: {(p.content.missing || []).join("; ")}.
            It is filled automatically when the GC approval and the crack layer are available, in either order.</p> : null}
          {p.content.title ? (<>
          <div className="grid2">
            <div><h3>{p.content.title.en}</h3><p>{p.content.story.en}</p></div>
            <div dir="rtl" lang="ar"><h3>{p.content.title.ar}</h3><p>{p.content.story.ar}</p></div>
          </div>
          <details><summary>Answer bank ({p.content.answers.length} answers + fallback refusal)</summary>
            <ul className="small">{p.content.answers.map((a: any) => <li key={a.id}><b>{a.q_en[0]}</b> — {a.a_en}</li>)}</ul>
            <p className="small muted">Fallback: {p.content.fallback_answer.en}</p></details></>) : null}
          {p.content.title ? (
            <div className="restoration-in-pack">
              <h3>Optional restoration hypothesis (B8 → B9)</h3>
              {p.content.restoration ? (<>
                <AuthImg className="pack-hyp" src={`/api/v1/files/${p.content.restoration.object_key}`}
                  alt="GR-approved restoration hypothesis" overlayText="HYPOTHESIS · not evidence" />
                <p className="small muted">{p.content.restoration.label}. Candidate {p.content.restoration.candidate_id.slice(0, 8)} ·
                  SHA-256 {p.content.restoration.sha256?.slice(0, 16)}… · source mask version {p.content.restoration.source_mask_version_id.slice(0, 8)} ·
                  GR approval {p.content.restoration.gr_approval_id.slice(0, 8)}. Packaged only after GP approval.</p>
                {p.status === "draft" && can("pack.prepare") && me?.id === p.prepared_by?.id ? <button onClick={() => act.run(async () => {
                  await api(`visitor-packs/${p.id}/restoration`, { method: "PUT", json: { candidate_id: null } }); st.reload();
                })}>Remove from pack</button> : null}
              </>) : <p className="small muted">Not included. Publication does not need a restoration.</p>}
              {p.status === "draft" && can("pack.prepare") && me?.id === p.prepared_by?.id && !p.content.restoration ? (
                (st.data.restoration_options || []).length ? (<div className="row wrap">
                  <select value={pick} onChange={(e) => setPick(e.target.value)} aria-label="GR-approved restoration">
                    <option value="">Choose a GR-approved hypothesis…</option>
                    {st.data.restoration_options.map((o: any) => <option key={o.candidate_id} value={o.candidate_id}>
                      candidate {o.candidate_id.slice(0, 8)} · SHA-256 {o.sha256?.slice(0, 10)}…</option>)}
                  </select>
                  <button disabled={!pick} onClick={() => act.run(async () => {
                    await api(`visitor-packs/${p.id}/restoration`, { method: "PUT", json: { candidate_id: pick } }); st.reload();
                  })}>Include in pack</button></div>)
                  : <p className="small muted">No GR-approved restoration hypothesis exists for this session.</p>) : null}
            </div>) : null}
          <div className="row wrap">
            {["awaiting_prereqs", "draft", "pending"].includes(p.status) && can("pack.prepare") ? <button onClick={() => act.run(async () => {
              await api(`visitor-packs/${p.id}/cancel`, { method: "POST" }); st.reload();
            })}>Cancel request</button> : null}
            {p.status === "draft" && can("pack.prepare") && me?.id === p.prepared_by?.id ? <button onClick={() => act.run(async () => {
              await api(`visitor-packs/${p.id}/submit`, { method: "POST" }); st.reload();
            })}>Submit for GP</button> : null}
            {p.status === "pending" && can("pack.approve") ? (<>
              <input placeholder="Reason (required to reject)" value={reason} onChange={(e) => setReason(e.target.value)} />
              <button className="good" onClick={() => act.run(async () => {
                await api(`visitor-packs/${p.id}/gp`, { method: "POST", json: { decision: "approve", reason: reason || null } }); st.reload();
              })}>GP approve</button>
              <button className="bad" onClick={() => act.run(async () => {
                await api(`visitor-packs/${p.id}/gp`, { method: "POST", json: { decision: "reject", reason } }); st.reload();
              })}>Reject</button>
              {p.prepared_by?.id === me?.id ? <span className="small muted">You prepared this pack; another curator must decide GP.</span> : null}
            </>) : null}
            {p.status === "approved" && can("package.build") ? <button className="primary" onClick={() => act.run(async () => {
              const r = await api<any>(`visitor-packs/${p.id}/packages`, { method: "POST" }); setJob(r.job); st.reload();
            })}>Build signed exhibit package</button> : null}
          </div>
          {job ? <JobProgress job={job} onDone={() => st.reload()} /> : null}
          {p.packages.map((k: any) => <div key={k.id} className="small"><Badge tone={statusTone(k.status)}>{k.status}</Badge>{" "}
            {k.files} files · manifest SHA-256 {k.manifest_sha256?.slice(0, 16)}… · Ed25519-signed · written to the one-way exhibit transfer volume</div>)}
        </section>))}
    </div>
  );
}
