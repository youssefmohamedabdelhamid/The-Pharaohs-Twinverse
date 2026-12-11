import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { api, token } from "./api";

export type Me = {
  id: string; username: string; display_name: string; roles: string[]; role_labels: string[];
  position?: string; qualifications: Record<string, boolean>; permissions: string[];
};
type Ctx = { me: Me | null; loading: boolean; login: (u: string, p: string) => Promise<void>; logout: () => void;
  can: (perm: string) => boolean };
const AuthCtx = createContext<Ctx>(null as unknown as Ctx);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<Me | null>(null);
  const [loading, setLoading] = useState(true);
  const load = useCallback(async () => {
    if (!token.get()) { setMe(null); setLoading(false); return; }
    try { setMe(await api<Me>("auth/me")); } catch { setMe(null); } finally { setLoading(false); }
  }, []);
  useEffect(() => {
    load();
    const off = () => setMe(null);
    window.addEventListener("statuetwin:logout", off);
    return () => window.removeEventListener("statuetwin:logout", off);
  }, [load]);
  const login = async (username: string, password: string) => {
    const r = await api<{ access_token: string }>("auth/login", { method: "POST", json: { username, password } });
    token.set(r.access_token);
    await load();
  };
  const logout = () => { token.clear(); setMe(null); };
  const can = (p: string) => !!me?.permissions.includes(p);
  return <AuthCtx.Provider value={{ me, loading, login, logout, can }}>{children}</AuthCtx.Provider>;
}

export const useAuth = () => useContext(AuthCtx);
