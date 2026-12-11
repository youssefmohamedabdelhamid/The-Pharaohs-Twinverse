import { useState } from "react";
import { useAuth } from "../auth";
import { ProblemBox } from "../components/common";

const DEMO = [
  ["ft.demo", "Field Technician"], ["co.demo", "Conservator A"], ["co2.demo", "Conservator B"],
  ["lc.demo", "Lead Conservator A"], ["lc2.demo", "Lead Conservator B"], ["mc.demo", "Curator A"],
  ["mc2.demo", "Curator B"], ["re.demo", "Researcher"], ["ml.demo", "ML Engineer"], ["admin.demo", "Administrator"],
];

export default function Login() {
  const { login } = useAuth();
  const [u, setU] = useState("ft.demo");
  const [p, setP] = useState("");
  const [err, setErr] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const submit = async (e: React.FormEvent) => {
    e.preventDefault(); setBusy(true); setErr(null);
    try { await login(u, p); } catch (x) { setErr(x); } finally { setBusy(false); }
  };
  return (
    <div className="login">
      <form className="card" onSubmit={submit}>
        <div className="brand big"><img src="/favicon.svg" alt="" width={48} height={48} />
          <div><b>StatueTwin</b><small>Crack documentation & digital twin for stone statues</small></div></div>
        <label className="field"><span>Username</span>
          <select value={u} onChange={(e) => setU(e.target.value)}>
            {DEMO.map(([n, l]) => <option key={n} value={n}>{n} — {l}</option>)}
          </select></label>
        <label className="field"><span>Password</span>
          <input type="password" value={p} onChange={(e) => setP(e.target.value)} autoFocus
            placeholder="Demo password from README / .env" /></label>
        <button className="primary" disabled={busy}>Sign in</button>
        <ProblemBox error={err} />
        <p className="muted small">Fictional demo accounts (not real people). Five failed attempts lock an account for
          five minutes; every sign-in is audited.</p>
      </form>
    </div>
  );
}
