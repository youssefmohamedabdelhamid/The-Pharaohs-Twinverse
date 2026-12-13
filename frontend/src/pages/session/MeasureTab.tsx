import { useState } from "react";
import { api } from "../../api";
import { useAuth } from "../../auth";
import { Badge, Empty, Field, ProblemBox, useAction, useAsync } from "../../components/common";
import type { TabProps } from "../SessionWorkspace";

export default function MeasureTab({ session, tick }: TabProps) {
  const { me, can } = useAuth();
  const m = useAsync(() => api<any>(`sessions/${session.id}/measurements`), [session.id, tick]);
  const [sev, setSev] = useState("Not Assessed");
  const [rubric, setRubric] = useState("");
  const [notes, setNotes] = useState("");
  const act = useAction();
  if (!m.data) return <ProblemBox error={m.error} />;
  return (
    <div className="grid2">
      <section className="card">
        <h2>Measurements from GF-validated masks</h2>
        {m.data.measurements.length === 0 ? <Empty>Measurements appear when a mask passes GF.</Empty> : null}
        {m.data.measurements.map((x: any) => {
          const v = x.values;
          return (
            <dl key={x.id}>
              <dt>Mask version</dt><dd>v{v.mask_version_no}</dd>
              <dt>Calibration</dt><dd><Badge tone="warn">{v.calibration_status}</Badge> ({v.basis})</dd>
              <dt>Crack instances</dt><dd>{v.crack_instances}</dd>
              <dt>Total length</dt><dd>{v.length.value} {v.length.unit}</dd>
              <dt>Mean / max width</dt><dd>{v.mean_width.value} / {v.max_width.value} {v.mean_width.unit}</dd>
              <dt>Area</dt><dd>{v.area.value} {v.area.unit}</dd>
              <dt>Affected</dt><dd>{v.affected_percent_of_image}% of image <span className="muted small">({v.affected_percent_note})</span></dd>
              <dt>Method</dt><dd className="small">{x.method}</dd>
            </dl>);
        })}
        <h2>Twin-surface re-measurement (simulated, mm)</h2>
        {(m.data.twin_surface ?? []).length === 0 ? <Empty>Runs when a crack mapping finishes Complete or Partial. A Failed mapping keeps the image-plane basis only.</Empty> : null}
        {(m.data.twin_surface ?? []).map((t: any) => {
          const v = t.values ?? {};
          const tr = v.traceability ?? {};
          return (
          <dl key={t.id}>
            <dt>Basis</dt><dd><Badge tone="warn">SIMULATED</Badge> {t.basis} · {t.mapping_outcome}</dd>
            {t.status !== "measured" || v.length_mm === undefined ? <><dt>Status</dt><dd>{t.status}: {v.reason ?? "no surface values"}</dd></> : <>
              <dt>Crack length</dt><dd>{v.length_mm} ± {v.length_uncertainty_mm} mm</dd>
              <dt>Mean / max width</dt><dd>{v.mean_width_mm} / {v.max_width_mm} ± {v.width_uncertainty_mm} mm</dd>
              <dt>Regions</dt><dd>{v.mapped_regions} measured{t.mapping_outcome === "Partial" ? `, ${v.unmapped_regions} outside the mapped part (not measured)` : ""}</dd>
              <dt>Scale</dt><dd className="small">{v.scale?.mm_per_px} mm/px ± {Math.round((v.scale?.relative_uncertainty ?? 0) * 100)}% — {v.scale?.derivation}</dd>
            </>}
            <dt>Traceability</dt><dd className="small">twin v{tr.twin_version_no} · layer {tr.crack_layer_key ? "stored" : "none"} · masks {(tr.mask_versions ?? []).map((x: any) => `v${x.version_no}`).join(", ")}</dd>
            <dt>Note</dt><dd className="small muted">{v.label ?? "Prototype fixture values, not a scientific measurement."}</dd>
          </dl>);
        })}
      </section>
      <section className="card">
        <h2>Condition severity</h2>
        <p><Badge tone="warn">{m.data.assessment.severity}</Badge> {m.data.assessment.rubric_version ? `· rubric ${m.data.assessment.rubric_version}` : ""}</p>
        <p className="muted small">Severity stays “Not Assessed” unless a professional conservator grades it with a named rubric.</p>
        {can("assessment.record") ? (<>
          <Field label="Severity"><select value={sev} onChange={(e) => setSev(e.target.value)}>
            {["Not Assessed", "Stable", "Minor", "Moderate", "Severe"].map((x) => <option key={x}>{x}</option>)}</select></Field>
          <Field label="Rubric version (required for a grade)"><input value={rubric} onChange={(e) => setRubric(e.target.value)} /></Field>
          <Field label="Notes"><textarea value={notes} onChange={(e) => setNotes(e.target.value)} /></Field>
          <button disabled={act.busy} onClick={() => act.run(async () => {
            await api(`sessions/${session.id}/assessment`, { method: "POST", json: { severity: sev, rubric_version: rubric || null, notes } });
            m.reload();
          })}>Record assessment</button>
          {!me?.qualifications?.professional_conservator ? <p className="muted small">Your account lacks the professional-conservator
            qualification; grades other than “Not Assessed” will be refused.</p> : null}
          <ProblemBox error={act.error} />
        </>) : null}
      </section>
    </div>
  );
}
