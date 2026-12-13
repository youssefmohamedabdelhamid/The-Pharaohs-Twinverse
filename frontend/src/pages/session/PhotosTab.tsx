import { useState } from "react";
import { api } from "../../api";
import { useAuth } from "../../auth";
import { AuthImg, Badge, Field, JobProgress, ProblemBox, statusTone, useAction } from "../../components/common";
import type { TabProps } from "../SessionWorkspace";

export default function PhotosTab({ session, reload }: TabProps) {
  const { can } = useAuth();
  const [file, setFile] = useState<File | null>(null);
  const [meta, setMeta] = useState({ source: "Museum photography (demo: Met Open Access)", licence: "CC0 1.0",
    contributor: "", capture_date: "", usage_notes: "" });
  const [job, setJob] = useState<any>(null);
  const [notice, setNotice] = useState<string>();
  const up = useAction();
  const conf = useAction();
  const [ident, setIdent] = useState(session.artifact.title);
  const [mat, setMat] = useState(session.artifact.catalog_material || "");
  const upload = () => up.run(async () => {
    const fd = new FormData();
    fd.append("file", file!);
    Object.entries(meta).forEach(([k, v]) => v && fd.append(k, v));
    const r = await api<any>(`sessions/${session.id}/captures`, { method: "POST", body: fd });
    setJob(r.quality_job);
    setNotice(r.duplicate ? "Identical file already in this session: the existing original was reused (no copy stored)."
      : r.capture.recognition?.message);
    setFile(null); reload();
  });
  return (
    <div className="grid2">
      <section className="card">
        <h2>Photographs</h2>
        {session.captures.length === 0 ? <p className="muted">No photographs yet.</p> : null}
        {session.captures.map((c: any) => (
          <div key={c.id} className="capture">
            <AuthImg src={c.original_url} alt={c.filename} className="thumb" />
            <div>
              <b>{c.filename}</b> <Badge tone={statusTone(c.qc_status)}>QC {c.qc_status}</Badge>{" "}
              <Badge tone={c.recognition?.status === "recognized" ? "good" : "warn"}>
                {c.recognition?.status === "recognized" ? `demo case ${c.case_id}` : "unsupported input"}</Badge>
              <div className="muted small">SHA-256 {c.sha256.slice(0, 16)}… · {c.width}×{c.height} · {c.provenance?.source} · {c.licence}</div>
              {c.qc?.reasons?.length ? <ul className="small">{c.qc.reasons.map((r: string) => <li key={r}>{r}</li>)}</ul> : null}
              {c.qc?.verdict ? <div className="small">Verdict: <b>{c.qc.verdict}</b> · sharpness {c.qc.sharpness} · scale: {c.qc.scale_status}</div> : null}
              {c.recognition?.status !== "recognized" ? <div className="note small">{c.recognition?.message}</div> : null}
            </div>
          </div>))}
      </section>
      <div>
        {can("capture.upload") ? (
          <section className="card">
            <h2>Upload a photograph (UC01)</h2>
            <input type="file" accept="image/png,image/jpeg,image/tiff" onChange={(e) => setFile(e.target.files?.[0] || null)} />
            <div className="grid2">
              {(["source", "licence", "contributor", "capture_date", "usage_notes"] as const).map((k) =>
                <Field key={k} label={k.replace("_", " ")}><input value={meta[k]}
                  onChange={(e) => setMeta({ ...meta, [k]: e.target.value })} /></Field>)}
            </div>
            <button className="primary" disabled={!file || up.busy || !meta.source || !meta.licence} onClick={upload}>
              Upload original</button>
            <p className="muted small">The original is stored write-once with its SHA-256. Format is checked by content, not extension.</p>
            {notice ? <div className="note">{notice}</div> : null}
            <ProblemBox error={up.error} />
            {job ? <JobProgress job={job} onDone={() => reload()} /> : null}
          </section>) : null}
        <section className="card">
          <h2>Catalog confirmation (workflow step)</h2>
          {session.catalog_confirmed ? (
            <p><Badge tone="good">confirmed</Badge> {session.confirmed_identity} · material: {session.confirmed_material}</p>
          ) : can("catalog.confirm") ? (
            <>
              <Field label="Identity"><input value={ident} onChange={(e) => setIdent(e.target.value)} /></Field>
              <Field label="Material"><input value={mat} onChange={(e) => setMat(e.target.value)} /></Field>
              <button className="primary" disabled={conf.busy} onClick={() => conf.run(async () => {
                await api(`sessions/${session.id}/catalog-confirmation`, { method: "POST", json: { identity: ident, material: mat } });
                reload();
              })}>Confirm identity and material</button>
              <ProblemBox error={conf.error} />
            </>
          ) : <p className="muted">Awaiting a Conservator. Crack analysis needs a usable photograph plus this confirmation.</p>}
        </section>
      </div>
    </div>
  );
}
