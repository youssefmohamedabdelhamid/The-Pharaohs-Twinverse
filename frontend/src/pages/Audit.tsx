import { useState } from "react";
import { api } from "../api";
import { Badge, ProblemBox, statusTone, useAction, useAsync } from "../components/common";

export default function Audit() {
  const [outcome, setOutcome] = useState("");
  const [action, setAction] = useState("");
  const list = useAsync(() => api<any[]>(`audit?limit=300${outcome ? `&outcome=${outcome}` : ""}${action ? `&action=${encodeURIComponent(action)}` : ""}`), [outcome, action]);
  const [ver, setVer] = useState<any>(null);
  const act = useAction();
  return (
    <div className="page"><h1>Audit trail</h1>
      <p className="muted">Append-only (database trigger) and hash-chained: each event stores SHA-256(previous hash ‖ event).</p>
      <div className="row">
        <select value={outcome} onChange={(e) => setOutcome(e.target.value)}><option value="">all outcomes</option>
          <option value="ok">ok</option><option value="denied">denied</option><option value="error">error</option></select>
        <input placeholder="action prefix, e.g. gf." value={action} onChange={(e) => setAction(e.target.value)} />
        <button onClick={() => act.run(async () => setVer(await api("audit/verify")))}>Verify hash chain</button>
        {ver ? <Badge tone={ver.valid ? "good" : "bad"}>{ver.valid ? `chain valid · ${ver.checked} events` : `broken at seq ${ver.first_bad_seq}`}</Badge> : null}
      </div>
      <ProblemBox error={act.error || list.error} />
      <table><thead><tr><th>#</th><th>Time</th><th>Actor</th><th>Action</th><th>Outcome</th><th>Subject</th><th>Reason</th><th>Hash</th></tr></thead>
        <tbody>{(list.data || []).map((e) => (
          <tr key={e.seq}><td>{e.seq}</td><td className="small">{new Date(e.at).toLocaleString()}</td>
            <td>{e.actor || "system"} <span className="muted small">{(e.roles || []).join(",")}</span></td>
            <td><code>{e.action}</code></td><td><Badge tone={statusTone(e.outcome)}>{e.outcome}</Badge></td>
            <td className="small">{e.subject_type} {e.subject_id?.slice(0, 8)}</td><td className="small">{e.reason}</td>
            <td className="small muted"><code>{e.hash.slice(0, 10)}</code></td></tr>))}</tbody></table></div>
  );
}
