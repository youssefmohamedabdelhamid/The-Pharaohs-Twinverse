import { api } from "../../api";
import { JobsTable } from "../Jobs";
import { useAsync } from "../../components/common";
import type { TabProps } from "../SessionWorkspace";

export default function ActivityTab({ session, tick }: TabProps) {
  const jobs = useAsync(() => api<any[]>(`jobs?session_id=${session.id}`), [session.id, tick]);
  return <section className="card"><h2>Jobs for this session</h2><JobsTable jobs={jobs.data || []} /></section>;
}
