import { NavLink, Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./auth";
import Login from "./pages/Login";
import Dashboard from "./pages/Dashboard";
import Artifacts from "./pages/Artifacts";
import ArtifactDetail from "./pages/ArtifactDetail";
import SessionWorkspace from "./pages/SessionWorkspace";
import ValidationQueue from "./pages/ValidationQueue";
import Jobs from "./pages/Jobs";
import Reports from "./pages/Reports";
import Audit from "./pages/Audit";
import Admin from "./pages/Admin";
import Restorations from "./pages/Restorations";

const NAV: [string, string, string | null][] = [
  ["/", "Dashboard", null],
  ["/artifacts", "Artifacts & sessions", "artifact.read"],
  ["/validation", "Validation queue (GF)", "mask.edit"],
  ["/reports", "Condition reports (GC)", "records.browse"],
  ["/restorations", "Restoration (GR)", "restoration.request"],
  ["/jobs", "Jobs & progress", "jobs.read"],
  ["/audit", "Audit trail", "audit.read"],
  ["/admin", "Administration", "users.manage"],
];

export default function App() {
  const { me, loading, logout, can } = useAuth();
  if (loading) return <div className="center muted">Loading…</div>;
  if (!me) return <Login />;
  return (
    <div className="shell">
      <aside className="side">
        <div className="brand">
          <img src="/favicon.svg" alt="" width={34} height={34} />
          <div>
            <b>StatueTwin</b>
            <small>Conservation workspace</small>
          </div>
        </div>
        <nav>
          {NAV.filter(([, , p]) => !p || can(p) || (p === "users.manage" && can("models.read"))).map(([to, label]) => (
            <NavLink key={to} to={to} end={to === "/"}>{label}</NavLink>
          ))}
        </nav>
        <div className="who">
          <div>{me.display_name}</div>
          <small>{me.role_labels.join(", ")}</small>
          <button className="ghost" onClick={logout}>Sign out</button>
        </div>
      </aside>
      <main>
        <div className="demo-banner" role="note">
          PROTOTYPE · AI, 3D and restoration outputs are prepared fixtures for the demonstration dataset, not results
          of trained models. Image-plane measurements are pixels (NOT CALIBRATED); twin-surface millimetres are SIMULATED.
        </div>
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/artifacts" element={<Artifacts />} />
          <Route path="/artifacts/:id" element={<ArtifactDetail />} />
          <Route path="/sessions/:id/*" element={<SessionWorkspace />} />
          <Route path="/validation" element={<ValidationQueue />} />
          <Route path="/reports" element={<Reports />} />
          <Route path="/restorations" element={<Restorations />} />
          <Route path="/jobs" element={<Jobs />} />
          <Route path="/audit" element={<Audit />} />
          <Route path="/admin" element={<Admin />} />
          <Route path="*" element={<Navigate to="/" />} />
        </Routes>
      </main>
    </div>
  );
}
