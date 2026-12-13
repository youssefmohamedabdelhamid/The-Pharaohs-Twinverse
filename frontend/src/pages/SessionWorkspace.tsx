import { useEffect, useState } from "react";
import { NavLink, Route, Routes, useParams } from "react-router-dom";
import { api, events } from "../api";
import { useAuth } from "../auth";
import { Badge, ProblemBox, statusTone, useAsync } from "../components/common";
import PhotosTab from "./session/PhotosTab";
import MasksTab from "./session/MasksTab";
import MeasureTab from "./session/MeasureTab";
import TwinTab from "./session/TwinTab";
import ReportTab from "./session/ReportTab";
import RestorationTab from "./session/RestorationTab";
import PublicationTab from "./session/PublicationTab";
import ActivityTab from "./session/ActivityTab";

export default function SessionWorkspace() {
  const { id } = useParams();
  const { can } = useAuth();
  const s = useAsync(() => api<any>(`sessions/${id}`), [id]);
  const [tick, setTick] = useState(0);
  // Live updates: any job event for this session refreshes the workspace.
  useEffect(() => events(`sessions/${id}/events`, (e) => {
    if (["COMPLETED", "FAILED", "RETRYING"].includes(e.status)) { s.reload(); setTick((t) => t + 1); }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }), [id]);
  if (!s.data) return <div className="page"><ProblemBox error={s.error} /></div>;
  const sess = s.data;
  const tabs: [string, string, boolean][] = [
    ["", "Photographs & QC", true], ["masks", "Crack masks & GF", true], ["measure", "Measurements", can("measurement.read")],
    ["twin", "3D twin & mapping", true], ["report", "Condition report & GC", can("records.browse") || can("report.draft")],
    ["restoration", "Restoration & GR", can("restoration.request")], ["publication", "Exhibit & GP", true],
    ["activity", "Jobs", can("jobs.read")],
  ];
  const ctx = { session: sess, reload: () => { s.reload(); setTick((t) => t + 1); }, tick };
  return (
    <div className="page">
      <div className="row between">
        <div>
          <h1>{sess.artifact.title}</h1>
          <p className="muted">{sess.artifact.accession_number} · {sess.label} (epoch {sess.epoch_no}) ·{" "}
            <Badge tone={sess.catalog_confirmed ? "good" : "warn"}>{sess.catalog_confirmed ? "catalog confirmed" : "catalog not confirmed"}</Badge>{" "}
            <Badge tone={statusTone(sess.status)}>{sess.status}</Badge></p>
        </div>
      </div>
      <nav className="tabs">{tabs.filter((t) => t[2]).map(([p, l]) =>
        <NavLink key={p} end to={`/sessions/${id}/${p}`}>{l}</NavLink>)}</nav>
      <Routes>
        <Route index element={<PhotosTab {...ctx} />} />
        <Route path="masks" element={<MasksTab {...ctx} />} />
        <Route path="measure" element={<MeasureTab {...ctx} />} />
        <Route path="twin" element={<TwinTab {...ctx} />} />
        <Route path="report" element={<ReportTab {...ctx} />} />
        <Route path="restoration" element={<RestorationTab {...ctx} />} />
        <Route path="publication" element={<PublicationTab {...ctx} />} />
        <Route path="activity" element={<ActivityTab {...ctx} />} />
      </Routes>
    </div>
  );
}

export type TabProps = { session: any; reload: () => void; tick: number };
