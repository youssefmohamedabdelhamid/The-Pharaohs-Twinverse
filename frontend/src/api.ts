// Thin REST client. Errors follow RFC 9457 (problem+json) and are surfaced verbatim.
export type Problem = { status: number; code?: string; title: string; detail?: string; [k: string]: unknown };

export class ApiProblem extends Error {
  problem: Problem;
  constructor(p: Problem) {
    super(p.title);
    this.problem = p;
  }
}

const KEY = "statuetwin.token";
export const token = {
  get: () => sessionStorage.getItem(KEY),
  set: (t: string) => sessionStorage.setItem(KEY, t),
  clear: () => sessionStorage.removeItem(KEY),
};

export async function api<T = any>(path: string, init: RequestInit & { json?: unknown } = {}): Promise<T> {
  const headers = new Headers(init.headers);
  const t = token.get();
  if (t) headers.set("Authorization", `Bearer ${t}`);
  let body = init.body;
  if (init.json !== undefined) {
    headers.set("Content-Type", "application/json");
    body = JSON.stringify(init.json);
  }
  const res = await fetch(path.startsWith("/") ? path : `/api/v1/${path}`, { ...init, headers, body });
  if (res.status === 401 && t) {
    token.clear();
    window.dispatchEvent(new Event("statuetwin:logout"));
  }
  if (!res.ok) {
    let p: Problem;
    try {
      p = await res.json();
    } catch {
      p = { status: res.status, title: res.statusText };
    }
    throw new ApiProblem({ ...p, status: res.status });
  }
  const ct = res.headers.get("content-type") || "";
  return (ct.includes("json") ? res.json() : (res.blob() as any)) as Promise<T>;
}

export async function blobUrl(url: string): Promise<string> {
  const b = await api<Blob>(url);
  return URL.createObjectURL(b);
}

export async function arrayBuffer(url: string): Promise<ArrayBuffer> {
  const b = await api<Blob>(url);
  return b.arrayBuffer();
}

// Server-sent events. EventSource cannot send headers, so the token goes in the query (SSE only).
export function events(path: string, onEvent: (e: any) => void): () => void {
  const es = new EventSource(`/api/v1/${path}?access_token=${encodeURIComponent(token.get() || "")}`);
  es.addEventListener("job.progress", (m) => onEvent(JSON.parse((m as MessageEvent).data)));
  return () => es.close();
}
