import { useState } from "react";
import { api } from "../api";
import { useAuth } from "../auth";
import { Badge, Field, ProblemBox, useAction, useAsync } from "../components/common";

export default function Admin() {
  const { can } = useAuth();
  return (
    <div className="page"><h1>Administration</h1>
      {can("users.manage") ? <Users /> : null}
      {can("models.read") ? <Registry /> : null}
      {can("corpus.manage") ? <Corpus /> : null}
      {can("users.manage") ? <Egress /> : null}
    </div>
  );
}

function Users() {
  const u = useAsync(() => api<any[]>("users"), []);
  const act = useAction();
  return (
    <section className="card"><h2>Users and roles</h2>
      <table><thead><tr><th>User</th><th>Roles</th><th>Qualifications</th><th>Active</th><th /></tr></thead>
        <tbody>{(u.data || []).map((x) => (
          <tr key={x.id}><td>{x.display_name} <span className="muted small">{x.username}</span></td>
            <td>{x.role_labels.join(", ")}</td><td className="small">{Object.keys(x.qualifications || {}).join(", ") || "—"}</td>
            <td>{x.active ? <Badge tone="good">active</Badge> : <Badge tone="bad">disabled</Badge>}</td>
            <td><button className="ghost" onClick={() => act.run(async () => {
              await api(`users/${x.id}`, { method: "PUT", json: { active: !x.active } }); u.reload();
            })}>{x.active ? "Disable" : "Enable"}</button></td></tr>))}</tbody></table>
      <ProblemBox error={act.error} /></section>
  );
}

function Registry() {
  const m = useAsync(() => api<any>("models"), []);
  return (
    <section className="card"><h2>Model & provider registry (X2)</h2>
      <p className="muted small">{m.data?.rule}</p>
      <table><thead><tr><th>Provider</th><th>Stage</th><th>Kind</th><th>Status</th><th>Note</th></tr></thead>
        <tbody>{(m.data?.providers || []).map((p: any) => (
          <tr key={p.name}><td>{p.name} {p.version ? <span className="muted small">@{p.version}</span> : null}</td><td>{p.stage}</td>
            <td>{p.kind}</td><td><Badge tone={p.status === "Production" ? "good" : p.status === "Prototype" ? "warn" : "neutral"}>{p.status}</Badge></td>
            <td className="small">{p.note}</td></tr>))}</tbody></table>
      <p className="muted small">{m.data?.offline_pipeline}</p></section>
  );
}

function Corpus() {
  const c = useAsync(() => api<any[]>("corpus"), []);
  const act = useAction();
  return (
    <section className="card"><h2>Conservation corpus (cite-or-abstain sources)</h2>
      <p className="muted small">Interpretive claims may cite only verified sources. Verify a passage only after checking it against the source.</p>
      <table><thead><tr><th>Key</th><th>Citation</th><th>Passage</th><th>Status</th><th /></tr></thead>
        <tbody>{(c.data || []).map((s) => (
          <tr key={s.id}><td><code>{s.ref_key}</code></td><td className="small">{s.citation}</td><td className="small">{s.passage}</td>
            <td>{s.verified ? <Badge tone="good">verified</Badge> : <Badge tone="warn">unverified</Badge>}</td>
            <td><button className="ghost" onClick={() => act.run(async () => {
              await api(`corpus/${s.id}/verification`, { method: "POST", json: { verified: !s.verified } }); c.reload();
            })}>{s.verified ? "Withdraw" : "Mark verified"}</button></td></tr>))}</tbody></table>
      <ProblemBox error={act.error} /></section>
  );
}

function Egress() {
  const arts = useAsync(() => api<any[]>("artifacts"), []);
  const [aid, setAid] = useState("");
  const [dest, setDest] = useState("https://partner.example.org/upload");
  const [res, setRes] = useState<any>(null);
  const act = useAction();
  return (
    <section className="card"><h2>Data-policy gate (QAS-8)</h2>
      <div className="row wrap">
        <Field label="Artifact"><select value={aid} onChange={(e) => setAid(e.target.value)}><option value="">choose…</option>
          {(arts.data || []).map((a) => <option key={a.id} value={a.id}>{a.title} ({a.data_classification})</option>)}</select></Field>
        <Field label="Destination"><input value={dest} onChange={(e) => setDest(e.target.value)} /></Field>
        <button disabled={!aid} onClick={() => act.run(async () => {
          setRes(null); setRes(await api("policy/egress-check", { method: "POST", json: { artifact_id: aid, destination: dest } }));
        })}>Check transfer</button>
      </div>
      {res ? <Badge tone="good">allowed ({res.classification}, {res.internal ? "internal" : "external"})</Badge> : null}
      <ProblemBox error={act.error} /></section>
  );
}
