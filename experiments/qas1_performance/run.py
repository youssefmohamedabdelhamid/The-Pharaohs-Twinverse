"""QAS-1 Performance: 10 concurrent users.

Measures (Milestone 2, Table 2, unchanged thresholds):
  M1 results p95 <= 8 s        - crack-analysis request -> result available (job COMPLETED)
  M2 progress within 1 s       - request -> first progress event received over SSE
  M3 >= 95 % of longer requests finish within 60 s (report drafts and restoration candidates)
Also recorded: interactive browse latency during the load, worker-side first progress, and QC time
for a 4096 x 4096 upload (the upload limit). AI latency is SIMULATED (fixture providers).

Usage: python experiments/qas1_performance/run.py --label baseline_2_workers
"""
from __future__ import annotations

import argparse
import io
import json
import sys
import threading
import time
from pathlib import Path

import httpx
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import API, MANIFEST, ROOT, call, environment, hdr, ok, pct, prepared_capture, save, wait_job  # noqa: E402

OUT = Path(__file__).parent / "results"
USERS, ROUNDS = 10, 3
lock = threading.Lock()
rows, browse, longs, uploads = [], [], [], []


def big_jpeg() -> bytes:
    rng = np.random.default_rng(42)
    small = rng.integers(40, 220, (512, 512, 3), dtype=np.uint8)
    im = Image.fromarray(small).resize((4096, 4096), Image.BICUBIC)
    b = io.BytesIO()
    im.save(b, "JPEG", quality=85)
    return b.getvalue()


def sse_job(user: str, job_id: str, t0: float) -> dict:
    first = first_worker = done = None
    status = None
    with httpx.stream("GET", f"{API}/api/v1/jobs/{job_id}/events", headers=hdr(user), timeout=120) as r:
        for line in r.iter_lines():
            if not line.startswith("data:"):
                continue
            ev = json.loads(line[5:])
            now = time.time() - t0
            first = first if first is not None else now
            if ev["status"] == "RUNNING" and (ev.get("percent") or 0) > 0 and first_worker is None:
                first_worker = now
            status = ev["status"]
            if status in ("COMPLETED", "FAILED"):
                done = now
                break
    return {"first_event_s": first, "first_worker_progress_s": first_worker, "result_s": done, "status": status}


def browser(user: str, sid: str, cap: str, stop: threading.Event):
    paths = ["sessions", f"sessions/{sid}", f"captures/{cap}/mask-versions", f"sessions/{sid}/measurements",
             f"sessions/{sid}/twin", "validation-queue"]
    with httpx.Client() as c:
        i = 0
        while not stop.is_set():
            p = paths[i % len(paths)]
            t = time.time()
            try:
                code = call("co.demo", "GET", p, client=c).status_code
            except Exception:
                code = 0
            with lock:
                browse.append({"path": p.split("/")[0], "latency_s": round(time.time() - t, 4), "status": code})
            i += 1
            stop.wait(1.0)


def user(u: int, prep: dict, big: bytes, barrier: threading.Barrier):
    sid, cap = prep["session"]["id"], prep["capture"]["id"]
    stop = threading.Event()
    th = threading.Thread(target=browser, args=("co.demo", sid, cap, stop), daemon=True)
    th.start()
    barrier.wait()
    # 4096 x 4096 upload (unsupported content -> QC only): time to QC verdict
    t = time.time()
    up = ok("ft.demo", "POST", f"sessions/{sid}/captures", files={"file": (f"max_{u}.jpg", big, "image/jpeg")},
            data={"source": "QAS-1 synthetic 4096 px image", "licence": "test"}, timeout=120)
    j = wait_job(up["quality_job"]["id"])
    with lock:
        uploads.append({"user": u, "bytes": len(big), "upload_s": None, "qc_total_s": round(time.time() - t, 3),
                        "qc_status": j["status"], "verdict": (j.get("result") or {}).get("outputs", {}).get("qc", {}).get("verdict")})
    for rnd in range(ROUNDS):
        t0 = time.time()
        r = call("co.demo", "POST", f"captures/{cap}/analysis-jobs", headers={"Idempotency-Key": f"qas1-{u}-{rnd}-{t0}"})
        accept = time.time() - t0
        job = r.json()["job"]
        m = sse_job("co.demo", job["id"], t0)
        jj = ok("co.demo", "GET", f"jobs/{job['id']}")
        with lock:
            rows.append({"user": u, "round": rnd, "job_id": job["id"], "http_accept_s": round(accept, 4), **m,
                         "attempts": jj["attempt"], "worker": jj["worker_id"]})
    # Review as in the case's scenario (corrected workflow): edited cases submit the prepared
    # validated mask as a new version, and an independent reviewer accepts the newest version.
    vs = ok("co.demo", "GET", f"captures/{cap}/mask-versions")
    case = prep["case"]
    b2 = (ROOT / "demo_assets" / case["stages"]["B02_Crack_Segmentation"]["mask"]).read_bytes()
    b3 = (ROOT / "demo_assets" / case["stages"]["B03_Validated_Masks"]["mask"]).read_bytes()
    target = vs[-1]
    if b2 != b3:
        target = ok("co.demo", "POST", f"captures/{cap}/mask-versions", files={"mask": ("mask.png", b3, "image/png")},
                    data={"parent_id": vs[-1]["id"], "note": "QAS-1 review edit"})
    ok("co2.demo", "POST", f"mask-versions/{target['id']}/gf", json={"decision": "accept"})
    for kind in ("report_draft", "restoration"):
        t0 = time.time()
        if kind == "report_draft":
            jid = ok("co.demo", "POST", f"sessions/{sid}/reports")["job"]["id"]
        else:
            r = call("co.demo", "POST", f"captures/{cap}/restorations")
            if r.status_code == 409:  # validated empty mask: restoration is not applicable (B8 rule)
                with lock:
                    longs.append({"user": u, "type": kind, "seconds": None, "status": "NOT_APPLICABLE",
                                  "reason": r.json().get("code") or r.json().get("error")})
                continue
            jid = r.json()["job"]["id"]
        j = wait_job(jid)
        with lock:
            longs.append({"user": u, "type": kind, "seconds": round(time.time() - t0, 3), "status": j["status"]})
    stop.set()
    th.join()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", default="baseline")
    a = ap.parse_args()
    cases = [c for c in MANIFEST["cases"] if c["computed_qc"] != "unusable"]
    print("preparing sessions…")
    preps = [{**prepared_capture(cases[i % len(cases)], f"QAS-1 {a.label} user {i}"), "case": cases[i % len(cases)]}
             for i in range(USERS)]
    big = big_jpeg()
    barrier = threading.Barrier(USERS)
    t_start = time.time()
    ths = [threading.Thread(target=user, args=(i, preps[i], big, barrier)) for i in range(USERS)]
    [t.start() for t in ths]
    [t.join() for t in ths]
    res = [r["result_s"] for r in rows if r["status"] == "COMPLETED"]
    first = [r["first_event_s"] for r in rows]
    fw = [r["first_worker_progress_s"] for r in rows if r["first_worker_progress_s"] is not None]
    applicable = [x for x in longs if x["status"] != "NOT_APPLICABLE"]
    long_ok = [x for x in applicable if x["status"] == "COMPLETED" and x["seconds"] <= 60]
    b_ok = [b for b in browse if b["status"] == 200]
    summary = {
        "label": a.label, "users": USERS, "rounds": ROUNDS, "wall_s": round(time.time() - t_start, 1),
        "analysis_jobs": len(rows), "completed": len(res),
        "M1_result_p50_s": round(pct(res, 50), 3), "M1_result_p95_s": round(pct(res, 95), 3),
        "M1_result_max_s": round(max(res), 3), "M1_pass": pct(res, 95) <= 8.0 and len(res) == len(rows),
        "M2_first_event_p95_s": round(pct(first, 95), 3), "M2_first_event_max_s": round(max(first), 3),
        "M2_pass": max(first) <= 1.0,
        "worker_first_progress_p95_s": round(pct(fw, 95), 3) if fw else None,
        "M3_long_requests": len(applicable), "M3_not_applicable": len(longs) - len(applicable),
        "M3_within_60s": len(long_ok),
        "M3_share": round(len(long_ok) / max(len(applicable), 1), 3),
        "M3_pass": len(long_ok) / max(len(applicable), 1) >= 0.95,
        "browse_requests": len(browse), "browse_success_share": round(len(b_ok) / max(len(browse), 1), 4),
        "browse_p95_s": round(pct([b["latency_s"] for b in b_ok], 95), 4),
        "qc_4096_p95_s": round(pct([x["qc_total_s"] for x in uploads], 95), 3),
        "qc_4096_verdicts": sorted({str(x["verdict"]) for x in uploads}),
        "environment": environment(),
    }
    folder = OUT / a.label
    save(folder, "summary.json", summary)
    save(folder, "analysis_jobs.json", rows)
    save(folder, "long_requests.json", longs)
    save(folder, "browse_requests.json", browse)
    save(folder, "uploads_4096.json", uploads)
    print(json.dumps({k: v for k, v in summary.items() if k != "environment"}, indent=2))


if __name__ == "__main__":
    main()
