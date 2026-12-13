import { Link } from "react-router-dom";
import { api } from "../api";
import { Badge, statusTone, useAsync } from "../components/common";

export default function Reports() {
  const r = useAsync(() => api<any[]>("reports"), []);
  const s = useAsync(() => api<any[]>("sessions"), []);
  const name = (id: string) => s.data?.find((x) => x.id === id)?.artifact?.title || id.slice(0, 8);
  return (
    <div className="page"><h1>Condition reports</h1>
      <table><thead><tr><th>Artifact</th><th>Latest version</th><th>Status</th><th>Unsupported claims</th><th>Approved version</th></tr></thead>
        <tbody>{(r.data || []).map((x) => { const v = x.versions[x.versions.length - 1]; return (
          <tr key={x.id}><td><Link to={`/sessions/${x.session_id}/report`}>{name(x.session_id)}</Link></td><td>v{v.version_no}</td>
            <td><Badge tone={statusTone(v.status)}>{v.status}</Badge></td><td>{v.unsupported_count}</td>
            <td>{x.current_approved_version_id ? "yes" : "—"}</td></tr>); })}</tbody></table></div>
  );
}
