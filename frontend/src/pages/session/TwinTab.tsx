import { useState } from "react";
import { api } from "../../api";
import { useAuth } from "../../auth";
import GlbViewer from "../../components/GlbViewer";
import { Badge, JobProgress, ProblemBox, statusTone, useAction, useAsync } from "../../components/common";
import type { TabProps } from "../SessionWorkspace";

export default function TwinTab({ session, tick }: TabProps) {
  const { can } = useAuth();
  const st = useAsync(() => api<any>(`sessions/${session.id}/twin`), [session.id, tick]);
  const [job, setJob] = useState<any>(null);
  const [effect, setEffect] = useState<any>(null);
  const act = useAction();
  if (!st.data) return <ProblemBox error={st.error} />;
  const { twins, mappings, registrations, readiness } = st.data;
  const twin = twins[twins.length - 1];
  const map = mappings[mappings.length - 1];
  const caps = session.captures.filter((c: any) => c.qc_status === "usable" && c.case_id);
  const req = (source: string) => act.run(async () => {
    const r = await api<any>(`sessions/${session.id}/twin-requests`, { method: "POST",
      json: { source, scan_provenance: source === "scan_import" ? "Prepared demo proxy (stands in for an imported scan)" : null } });
    setJob(r.job); st.reload();
  });
  return (
    <div className="grid2">
      <section className="card">
        <h2>Documentation twin (B5)</h2>
        <p className="muted small">3D is independent of reporting: a condition report needs only GF-validated masks.</p>
        {can("twin.manage") ? (
          <div className="row">
            <button onClick={() => req("photogrammetry")} disabled={act.busy}>Request photogrammetry</button>
            <button className="primary" onClick={() => req("scan_import")} disabled={act.busy}>Import prepared scan (fixture)</button>
          </div>) : null}
        {job ? <JobProgress job={job} onDone={() => st.reload()} /> : null}
        <table><thead><tr><th>Version</th><th>Source</th><th>Status</th></tr></thead><tbody>
          {twins.map((t: any) => <tr key={t.id}><td>v{t.version_no}</td><td>{t.source}</td>
            <td><Badge tone={statusTone(t.status)}>{t.status}</Badge></td></tr>)}</tbody></table>
        {twin?.note ? <div className="note small">{twin.note}</div> : null}
        {twin?.provenance?.honesty_note ? <div className="note small">{twin.provenance.honesty_note}</div> : null}
        {twin?.provenance?.attribution ? <p className="muted small">Model: {twin.provenance.attribution}{" "}
          {twin.provenance.license_url ? <a href={twin.provenance.license_url} target="_blank" rel="noreferrer">License</a> : null}
          {twin.provenance.texture ? <> · Texture: {twin.provenance.texture}.</> : null}</p> : null}
        {twin && twin.status === "ready_for_validation" && can("twin.manage") ? (
          <div className="row">
            <button className="good" onClick={() => act.run(async () => {
              const r = await api<any>(`twins/${twin.id}/validation`, { method: "POST", json: { decision: "validate" } });
              setEffect(r.effect); st.reload();
            })}>Validate twin</button>
            <button className="bad" onClick={() => act.run(async () => {
              await api(`twins/${twin.id}/validation`, { method: "POST", json: { decision: "reject", reason: "Rejected in review" } });
              st.reload();
            })}>Reject</button>
          </div>) : null}
        {twin?.validation?.scale_check ? <p className="muted small">{twin.validation.scale_check}</p> : null}
        <h3>Registration of photographs</h3>
        {caps.map((c: any) => {
          const r = registrations.find((x: any) => x.capture_id === c.id && x.twin_id === twin?.id);
          return (
            <div key={c.id} className="row between small">
              <span>{c.filename}</span>
              {r ? <span><Badge tone={statusTone(r.status)}>{r.status}</Badge> residual {r.residual_px}px / limit {r.limit_px}px</span> :
                twin && ["ready_for_validation", "validated"].includes(twin.status) && can("twin.manage") ?
                  <button onClick={() => act.run(async () => {
                    const x = await api<any>(`twins/${twin.id}/registrations/${c.id}`, { method: "POST" });
                    setEffect(x.effect); st.reload();
                  })}>Verify registration</button> : <span className="muted">needs a twin</span>}
            </div>);
        })}
        <p className="muted small">Registration residuals are prepared fixture values; no geometric registration is computed.</p>
        <ProblemBox error={act.error} />
      </section>
      <section className="card">
        <h2>Crack mapping (B6)</h2>
        <div className="readiness">
          {[["validated_twin", "Validated twin"], ["gf_validated_masks", "GF-validated masks"],
            ["verified_registration", "Verified registration"]].map(([k, l]) =>
            <Badge key={k} tone={readiness[k] ? "good" : "neutral"}>{readiness[k] ? "✓" : "○"} {l}</Badge>)}
        </div>
        <p className="muted small">The three prerequisites may arrive in any order; whichever completes last queues exactly
          one idempotent mapping job.</p>
        {effect ? <div className="note small">Readiness check: {effect.mapping}{effect.trigger ? ` (${effect.trigger})` : ""}</div> : null}
        {mappings.map((m: any) => (
          <div key={m.id} className="small">
            <Badge tone={statusTone(m.outcome || m.status)}>{m.outcome || m.status}</Badge> {m.stats?.note}
            {m.stats?.mapping_error_px != null ? <span className="muted"> · projection error {m.stats.mapping_error_px}px (τ {m.stats.mapping_error_tau_px}px)</span> : null}
          </div>))}
        {map?.layer_url ? <GlbViewer url={map.layer_url} label="Actual-state twin + crack layer (prototype fixture)" /> :
          twin?.model_url ? <GlbViewer url={twin.model_url} label={twin?.provenance?.kind === "imported_scan_fixture" ? "Imported scan of the same object (prototype fixture)" : "Actual-state twin (prototype fixture)"} /> : null}
      </section>
    </div>
  );
}
