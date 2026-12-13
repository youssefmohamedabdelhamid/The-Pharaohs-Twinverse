import { Link } from "react-router-dom";
import { api } from "../api";
import { Badge, Empty, statusTone, useAsync } from "../components/common";

export default function ValidationQueue() {
  const q = useAsync(() => api<any[]>("validation-queue"), []);
  return (
    <div className="page"><h1>Validation queue (GF)</h1>
      <p className="muted">AI proposals and edited versions waiting for an independent trained reviewer.</p>
      {(q.data || []).length === 0 ? <Empty>Nothing waiting.</Empty> : null}
      <table><thead><tr><th>Artifact</th><th>Photograph</th><th>Version</th><th>Status</th><th>You can decide</th></tr></thead>
        <tbody>{(q.data || []).map((v) => (
          <tr key={v.id}><td>{v.artifact} <span className="muted small">{v.accession_number}</span></td>
            <td><Link to={`/sessions/${v.session_id}/masks`}>{v.filename}</Link></td>
            <td>v{v.version_no} {v.kind === "ai" ? <Badge tone="warn">AI (simulated)</Badge> : <Badge>edited</Badge>}</td>
            <td><Badge tone={statusTone(v.status)}>{v.status}</Badge></td>
            <td>{v.you_can_validate ? "yes" : <span className="muted">no (role, qualification or you edited it)</span>}</td></tr>))}
        </tbody></table></div>
  );
}
