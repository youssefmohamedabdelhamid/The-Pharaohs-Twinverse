import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { useAuth } from "../auth";
import { Badge, Field, ProblemBox, useAction, useAsync } from "../components/common";

export default function Artifacts() {
  const { can } = useAuth();
  const [q, setQ] = useState("");
  const list = useAsync(() => api<any[]>(`artifacts${q ? `?q=${encodeURIComponent(q)}` : ""}`), [q]);
  const [form, setForm] = useState<any>({ data_classification: "restricted" });
  const act = useAction();
  const create = () => act.run(async () => {
    await api("artifacts", { method: "POST", json: form });
    setForm({ data_classification: "restricted" }); list.reload();
  });
  return (
    <div className="page">
      <h1>Artifacts</h1>
      <div className="row"><input className="grow" placeholder="Search by title, accession number or material"
        value={q} onChange={(e) => setQ(e.target.value)} /></div>
      <ProblemBox error={list.error} />
      <div className="cards">
        {(list.data || []).map((a: any) => (
          <Link key={a.id} to={`/artifacts/${a.id}`} className="card art">
            <div className="row between"><b>{a.title}</b><Badge tone={a.data_classification === "public" ? "good" : "warn"}>
              {a.data_classification}</Badge></div>
            <div className="muted">{a.accession_number} · {a.catalog_material} · {a.object_date}</div>
            <div className="muted small">{a.session_count} session(s)</div>
          </Link>))}
      </div>
      {can("artifact.create") ? (
        <section className="card">
          <h2>Register an artifact (UC: curator)</h2>
          <div className="grid2">
            {["accession_number", "title", "title_ar", "catalog_material", "object_date", "collection", "licence", "source_url"]
              .map((k) => <Field key={k} label={k.replace("_", " ")}><input value={form[k] || ""}
                onChange={(e) => setForm({ ...form, [k]: e.target.value })} /></Field>)}
            <Field label="data classification"><select value={form.data_classification}
              onChange={(e) => setForm({ ...form, data_classification: e.target.value })}>
              <option value="restricted">restricted (never leaves the institution)</option>
              <option value="public">public</option></select></Field>
          </div>
          <button className="primary" disabled={act.busy || !form.accession_number || !form.title} onClick={create}>
            Register artifact</button>
          <ProblemBox error={act.error} />
        </section>) : null}
    </div>
  );
}
