"""Shared helpers for the quality-attribute experiments (black-box over HTTP)."""
from __future__ import annotations

import json
import os
import platform
import subprocess
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
API = os.environ.get("STATUETWIN_API", "http://127.0.0.1:8000")
PW = os.environ.get("DEMO_PASSWORD", "StatueTwin-Demo-2026")
MANIFEST = json.loads((ROOT / "demo_assets" / "manifest.json").read_text(encoding="utf-8"))
_tokens: dict[str, str] = {}


def hdr(user: str) -> dict:
    if user not in _tokens:
        r = httpx.post(f"{API}/api/v1/auth/login", json={"username": user, "password": PW}, timeout=30)
        r.raise_for_status()
        _tokens[user] = r.json()["access_token"]
    return {"Authorization": f"Bearer {_tokens[user]}"}


def call(user, method, path, client: httpx.Client | None = None, **kw) -> httpx.Response:
    c = client or httpx
    h = {**hdr(user), **kw.pop("headers", {})} if user else kw.pop("headers", {})
    return c.request(method, f"{API}/api/v1/{path}", headers=h, timeout=kw.pop("timeout", 60), **kw)


def ok(user, method, path, **kw):
    r = call(user, method, path, **kw)
    if r.status_code >= 400:
        raise RuntimeError(f"{method} {path}: {r.status_code} {r.text[:200]}")
    return r.json()


def wait_job(job_id: str, user="lc.demo", timeout=180) -> dict:
    t0 = time.time()
    while time.time() - t0 < timeout:
        j = ok(user, "GET", f"jobs/{job_id}")
        if j["status"] in ("COMPLETED", "FAILED"):
            return j
        time.sleep(0.25)
    raise TimeoutError(job_id)


def prepared_capture(case: dict, label: str) -> dict:
    """New session for the case's artifact, upload, QC and catalog confirmation."""
    art = next(a for a in ok("lc.demo", "GET", "artifacts") if a["accession_number"] == case["artifact"]["accession_number"])
    s = ok("mc.demo", "POST", f"artifacts/{art['id']}/sessions", json={"label": label})
    data = (ROOT / "demo_assets" / "B01_Input" / case["original_filename"]).read_bytes()
    up = ok("ft.demo", "POST", f"sessions/{s['id']}/captures", files={"file": (case["original_filename"], data, "image/png")},
            data={"source": "QAS experiment", "licence": case["source"]["license"]})
    wait_job(up["quality_job"]["id"])
    ok("co.demo", "POST", f"sessions/{s['id']}/catalog-confirmation",
       json={"identity": case["artifact"]["title"], "material": case["artifact"]["medium"]})
    return {"session": s, "capture": up["capture"]}


def environment() -> dict:
    def sh(cmd: list[str]) -> str:
        try:
            return subprocess.run(cmd, capture_output=True, text=True, timeout=20).stdout.strip()
        except Exception:
            return ""
    meminfo = Path("/proc/meminfo")
    return {"host": platform.platform(), "python": platform.python_version(),
            "cpu_count": os.cpu_count(),
            "mem": meminfo.read_text().splitlines()[0] if meminfo.exists() else "",
            "docker": sh(["docker", "version", "--format", "{{.Server.Version}}"]),
            "docker_engine_cpus": sh(["docker", "info", "--format", "{{.NCPU}}"]),
            "docker_engine_mem_bytes": sh(["docker", "info", "--format", "{{.MemTotal}}"]),
            "containers": sh(["docker", "compose", "-f", str(ROOT / "docker-compose.yml"), "ps", "--format",
                              "{{.Service}} {{.Status}}"]),
            "note": "CPU only, no GPU. AI stages are fixture providers with SIMULATED latency; numbers describe the "
                    "architecture's overhead, queueing and recovery, not model inference speed."}


def pct(values, p):
    v = sorted(values)
    if not v:
        return None
    k = (len(v) - 1) * p / 100
    f = int(k)
    return v[f] + (v[min(f + 1, len(v) - 1)] - v[f]) * (k - f)


def save(folder: Path, name: str, obj) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    p = folder / name
    p.write_text(json.dumps(obj, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    return p
