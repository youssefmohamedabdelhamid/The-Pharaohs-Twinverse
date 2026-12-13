import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api";
import { useAuth } from "../auth";
import { Badge, Field, ProblemBox, statusTone, useAction, useAsync } from "../components/common";

export default function ArtifactDetail() {
  const { id } = useParams();
  const { can } = useAuth();
  const a = useAsync(() => api<any>(`artifacts/${id}`), [id]);
  const hist = useAsync(() => (can("measurement.read") ? api<any[]>(`artifacts/${id}/history`) : Promise.resolve([])), [id]);
  const [label, setLabel] = useState("");
  const act = useAction();
  if (!a.data) return <div className="page"><ProblemBox error={a.error} /></div>;
  const art = a.data;
  return (
    <div className="page">
      <h1>{art.title}</h1>
      <p className="muted" dir="auto">{art.title_ar}</p>
      <div className="grid2">
        <section className="card">
          <h2>Catalog record</h2>
          <dl>
            <dt>Accession</dt><dd>{art.accession_number}</dd>
            <dt>Material (catalog)</dt><dd>{art.catalog_material}</dd>
            <dt>Date</dt><dd>{art.object_date}</dd>
            <dt>Collection</dt><dd>{art.collection}</dd>
            <dt>Data rights</dt><dd><Badge tone={art.data_classification === "public" ? "good" : "warn"}>
              {art.data_classification}</Badge> {art.usage_permissions}</dd>
            <dt>Licence</dt><dd>{art.licence}</dd>
            <dt>Source</dt><dd>{art.source_url ? <a href={art.source_url} target="_blank" rel="noreferrer">{art.source_url}</a> : "—"}</dd>
          </dl>
        </section>
        <section className="card">
          <h2>Inspection sessions (epochs)</h2>
          <table><thead><tr><th>Epoch</th><th>Session</th><th>Photographs</th><th>Status</th></tr></thead><tbody>
            {art.sessions.map((s: any) => <tr key={s.id}><td>{s.epoch_no}</td>
              <td><Link to={`/sessions/${s.id}`}>{s.label}</Link></td><td>{s.captures.length}</td>
              <td><Badge tone={statusTone(s.status)}>{s.status}</Badge></td></tr>)}
          </tbody></table>
          {can("session.create") ? (
            <div className="row"><Field label="New session label"><input value={label} onChange={(e) => setLabel(e.target.value)} /></Field>
              <button disabled={!label || act.busy} onClick={() => act.run(async () => {
                await api(`artifacts/${id}/sessions`, { method: "POST", json: { label } }); setLabel(""); a.reload();
              })}>Start session</button></div>) : null}
          <ProblemBox error={act.error} />
        </section>
      </div>
      {hist.data && hist.data.length ? (
        <section className="card">
          <h2>Inspection history (version-specific measurements)</h2>
          <table><thead><tr><th>Epoch</th><th>Mask version</th><th>Length</th><th>Area</th><th>Instances</th><th>Calibration</th></tr></thead>
            <tbody>{hist.data.flatMap((s: any) => s.measurements.map((m: any) => (
              <tr key={m.id}><td>{s.epoch_no}</td><td>v{m.values.mask_version_no}</td>
                <td>{m.values.length.value} {m.values.length.unit}</td><td>{m.values.area.value} {m.values.area.unit}</td>
                <td>{m.values.crack_instances}</td><td><Badge tone="warn">{m.values.calibration_status}</Badge></td></tr>)))}
            </tbody></table>
        </section>) : null}
    </div>
  );
}
