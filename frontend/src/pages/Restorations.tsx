import { Link } from "react-router-dom";
import { api } from "../api";
import { Badge, statusTone, useAsync } from "../components/common";

export default function Restorations() {
  const r = useAsync(() => api<any[]>("restorations"), []);
  return (
    <div className="page"><h1>Restoration candidates (hypotheses)</h1>
      <p className="muted">Candidates never enter measurements, reports, mapping or the exhibit evidence layer.</p>
      <table><thead><tr><th>Session</th><th>Status</th><th>Outside-mask changes</th><th>Requested by</th><th>Decided by</th></tr></thead>
        <tbody>{(r.data || []).map((x) => (
          <tr key={x.id}><td><Link to={`/sessions/${x.session_id}/restoration`}>{x.session_id.slice(0, 8)}</Link></td>
            <td><Badge tone={statusTone(x.status)}>{x.status}</Badge></td><td>{x.outside_changed_pixels ?? "—"}</td>
            <td>{x.requested_by?.display_name}</td><td>{x.decided_by?.display_name || "—"}</td></tr>))}</tbody></table></div>
  );
}
