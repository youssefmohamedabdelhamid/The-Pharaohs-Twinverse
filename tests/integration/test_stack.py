"""Integration tests across component boundaries, run against the live Docker stack
(web edge -> core API -> PostgreSQL / Redis Streams -> workers -> object store).

Start the stack first: docker compose up -d --build. Tests are skipped if it is not running."""
import json
import os
import subprocess
import time
import uuid
from pathlib import Path

import httpx
import pytest

API = os.environ.get("STATUETWIN_API", "http://127.0.0.1:8000")
WEB = os.environ.get("STATUETWIN_WEB", "http://localhost:8080")
PW = os.environ.get("DEMO_PASSWORD", "StatueTwin-Demo-2026")
TOKEN = os.environ.get("WORKER_SERVICE_TOKEN", "dev-worker-token-change-me")
ROOT = Path(__file__).resolve().parents[2]

try:
    httpx.get(f"{API}/health", timeout=3).raise_for_status()
except Exception:  # pragma: no cover
    pytest.skip("Docker stack is not running", allow_module_level=True)


def login(u):
    return {"Authorization": "Bearer " + httpx.post(f"{API}/api/v1/auth/login", json={"username": u, "password": PW})
            .json()["access_token"]}


def psql(sql: str) -> subprocess.CompletedProcess:
    return subprocess.run(["docker", "compose", "exec", "-T", "postgres", "psql", "-U", "statuetwin", "-d", "statuetwin",
                           "-v", "ON_ERROR_STOP=1", "-c", sql], cwd=ROOT, capture_output=True, text=True)


def test_health_reports_every_dependency():
    h = httpx.get(f"{API}/health").json()
    assert h["status"] == "ok" and set(h["checks"]) == {"database", "queue", "object_store"}


def test_errors_are_problem_json():
    r = httpx.get(f"{API}/api/v1/artifacts")
    assert r.status_code == 401
    assert r.headers["content-type"].startswith("application/problem+json")
    assert r.json()["code"] == "unauthenticated"


def test_internal_api_needs_worker_token_and_is_not_exposed_at_the_edge():
    assert httpx.post(f"{API}/internal/reaper/run").status_code == 401
    assert httpx.post(f"{API}/internal/reaper/run", headers={"X-Worker-Token": TOKEN}).status_code == 200
    assert httpx.post(f"{WEB}/internal/reaper/run", headers={"X-Worker-Token": TOKEN}).status_code == 404


def test_first_result_wins_for_completed_jobs():
    h = login("lc.demo")
    done = httpx.get(f"{API}/api/v1/jobs?status=COMPLETED&limit=1", headers=h).json()
    assert done, "run the e2e workflow first so completed jobs exist"
    j = done[0]
    r = httpx.post(f"{API}/internal/jobs/{j['id']}/result", headers={"X-Worker-Token": TOKEN},
                   json={"attempt": j["attempt"], "outputs": {"late": True}})
    assert r.status_code == 409 and r.json()["code"] == "already_completed"
    r = httpx.post(f"{API}/internal/jobs/{j['id']}/start", headers={"X-Worker-Token": TOKEN},
                   json={"attempt": j["attempt"], "worker_id": "late-worker"})
    assert r.status_code == 409


def test_database_enforces_append_only_audit_and_immutable_originals():
    r = psql("UPDATE audit_events SET action = 'tampered' WHERE seq = (SELECT min(seq) FROM audit_events);")
    assert r.returncode != 0 and "append-only" in r.stderr
    n = psql("SELECT count(*) AS n FROM approval_records;").stdout.split("\n")[2].strip()
    assert int(n) > 0, "run the e2e workflow first so approval records exist"
    r = psql("DELETE FROM approval_records WHERE id = (SELECT id FROM approval_records LIMIT 1);")
    assert r.returncode != 0
    r = psql("UPDATE captures SET sha256 = repeat('0', 64) WHERE id = (SELECT id FROM captures LIMIT 1);")
    assert r.returncode != 0 and "immutable" in r.stderr
    r = psql("UPDATE mask_versions SET pixel_count = 0 WHERE id = (SELECT id FROM mask_versions WHERE frozen LIMIT 1);")
    assert r.returncode != 0 and "frozen" in r.stderr


def test_sse_streams_progress_for_a_new_job():
    """API -> Redis Streams -> worker -> internal API -> pub/sub -> SSE (QAS-1 progress path)."""
    lc, mc, ft, co = login("lc.demo"), login("mc.demo"), login("ft.demo"), login("co.demo")
    case = json.loads((ROOT / "demo_assets" / "manifest.json").read_text(encoding="utf-8"))["cases"][0]
    art = next(a for a in httpx.get(f"{API}/api/v1/artifacts", headers=lc).json()
               if a["accession_number"] == case["artifact"]["accession_number"])
    s = httpx.post(f"{API}/api/v1/artifacts/{art['id']}/sessions", headers=mc, json={"label": "integration SSE"}).json()
    data = (ROOT / "demo_assets" / "B01_Input" / case["original_filename"]).read_bytes()
    up = httpx.post(f"{API}/api/v1/sessions/{s['id']}/captures", headers=ft, timeout=30,
                    files={"file": (case["original_filename"], data, "image/png")},
                    data={"source": "integration test", "licence": "CC0"}).json()
    for _ in range(60):
        c = httpx.get(f"{API}/api/v1/captures/{up['capture']['id']}", headers=ft).json()
        if c["qc_status"] != "pending":
            break
        time.sleep(0.5)
    httpx.post(f"{API}/api/v1/sessions/{s['id']}/catalog-confirmation", headers=co,
               json={"identity": "t", "material": "granite"}).raise_for_status()
    t0 = time.time()
    job = httpx.post(f"{API}/api/v1/captures/{c['id']}/analysis-jobs", headers=co).json()["job"]
    seen, first = [], None
    with httpx.stream("GET", f"{API}/api/v1/jobs/{job['id']}/events", headers=co, timeout=60) as r:
        for line in r.iter_lines():
            if line.startswith("data:"):
                ev = json.loads(line[5:])
                first = first or time.time() - t0
                seen.append(ev["status"])
                if ev["status"] in ("COMPLETED", "FAILED"):
                    break
    assert first is not None and first < 1.0
    assert seen[-1] == "COMPLETED" and "RUNNING" in seen


def test_login_lockout_after_five_failures():
    adm = login("admin.demo")
    name = f"lock.{uuid.uuid4().hex[:6]}"
    httpx.post(f"{API}/api/v1/users", headers=adm, json={"username": name, "display_name": "Lockout test",
               "password": "Correct-Horse-1", "roles": ["researcher"]}).raise_for_status()
    codes = [httpx.post(f"{API}/api/v1/auth/login", json={"username": name, "password": "wrong-pass"}).status_code
             for _ in range(5)]
    assert codes == [401] * 5
    r = httpx.post(f"{API}/api/v1/auth/login", json={"username": name, "password": "Correct-Horse-1"})
    assert r.status_code == 429


def test_egress_gate_blocks_restricted_data():
    adm = login("admin.demo")
    arts = httpx.get(f"{API}/api/v1/artifacts", headers=adm).json()
    restricted = next(a for a in arts if a["data_classification"] == "restricted")
    r = httpx.post(f"{API}/api/v1/policy/egress-check", headers=adm,
                   json={"artifact_id": restricted["id"], "destination": "https://cloud.example.com/upload"})
    assert r.status_code == 403 and r.json()["code"] == "egress_blocked"
    r = httpx.post(f"{API}/api/v1/policy/egress-check", headers=adm,
                   json={"artifact_id": restricted["id"], "destination": "http://objectstore:8333"})
    assert r.status_code == 200
