"""QAS-2 Availability: 20 fault-injection trials.

Stimulus (Milestone 2): an analysis worker process is killed (SIGKILL from the host, i.e. a crash)
while it is running a crack-analysis job. Measures (unchanged thresholds):
  detection within 30 s  - kill -> Job Reaper marks the attempt RETRYING (stale heartbeat)
  >= 95 % of trials recover within 60 s - kill -> job COMPLETED by a surviving or restarted worker
  no uploads or annotations lost - originals re-verified by SHA-256, mask versions and audit chain intact
  >= 99 % of browse/review requests succeed during the trials
Tactic parameters: heartbeat 5 s, stale after 20 s, reaper every 10 s, max 3 attempts, restart policy.
"""
from __future__ import annotations

import hashlib
import json
import random
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import MANIFEST, ROOT, call, environment, ok, pct, prepared_capture, save, wait_job  # noqa: E402

OUT = Path(__file__).parent / "results"
TRIALS = 20
browse: list[dict] = []


def ts(iso: str) -> float:
    return datetime.fromisoformat(iso).timestamp()


HELPER_IMAGE = "redis:7-alpine"  # already pulled for the stack; any image with `kill` works


def container_of(worker_id: str) -> str:
    return worker_id.split("-", 1)[1]  # WORKER_ID = <pool>-<container hostname (short id)>


def crash(container: str) -> float:
    """SIGKILL the worker's main process from outside the container (a crash, not a manual stop).

    On a Linux Docker host the PID is a host PID and is killed directly. On Docker Desktop (Windows or macOS)
    the PID belongs to the Docker VM, so a short-lived helper container that shares the VM's PID namespace
    sends the same SIGKILL. `docker kill` is not used: Docker treats it as a manual stop and skips the restart policy."""
    pid = subprocess.run(["docker", "inspect", "-f", "{{.State.Pid}}", container], capture_output=True, text=True).stdout.strip()
    if sys.platform.startswith("linux"):
        t = time.time()
        subprocess.run(["kill", "-9", pid], check=True)
    else:
        t = time.time()
        subprocess.run(["docker", "run", "--rm", "--privileged", "--pid=host", HELPER_IMAGE, "kill", "-9", pid], check=True)
    return t


def browser(stop: threading.Event, sid: str, cap: str):
    paths = ["sessions", f"sessions/{sid}", f"captures/{cap}/mask-versions", "validation-queue", f"sessions/{sid}/measurements"]
    i = 0
    with httpx.Client() as c:
        while not stop.is_set():
            p = paths[i % len(paths)]
            t = time.time()
            try:
                code = call("co.demo", "GET", p, client=c, timeout=10).status_code
            except Exception as e:
                code = f"error {e.__class__.__name__}"
            browse.append({"t": t, "path": p.split("/")[0], "status": code, "latency_s": round(time.time() - t, 4)})
            i += 1
            stop.wait(0.2)


def main():
    case = next(c for c in MANIFEST["cases"] if c["case_id"] == "2")
    prep = prepared_capture(case, "QAS-2 fault injection")
    sid, cap = prep["session"]["id"], prep["capture"]["id"]
    stop = threading.Event()
    bt = threading.Thread(target=browser, args=(stop, sid, cap), daemon=True)
    bt.start()
    trials = []
    for n in range(TRIALS):
        t_req = time.time()
        job = ok("co.demo", "POST", f"captures/{cap}/analysis-jobs", headers={"Idempotency-Key": f"qas2-{n}-{t_req}"})["job"]
        while True:
            j = ok("co.demo", "GET", f"jobs/{job['id']}")
            if j["status"] == "RUNNING" and j["worker_id"]:
                break
            time.sleep(0.1)
        time.sleep(random.uniform(0.5, 2.5))
        victim = container_of(j["worker_id"])
        restarts_before = int(subprocess.run(["docker", "inspect", "-f", "{{.RestartCount}}", victim],
                                             capture_output=True, text=True).stdout.strip() or 0)
        t_kill = crash(victim)
        final = wait_job(job["id"], timeout=180)
        retry = next((h for h in final["history"] if h["event"] == "RETRYING"), None)
        detect = ts(retry["at"]) - t_kill if retry else None
        recover = ts(final["finished_at"]) - t_kill if final["status"] == "COMPLETED" else None
        time.sleep(1)
        restarts_after = int(subprocess.run(["docker", "inspect", "-f", "{{.RestartCount}}", victim],
                                            capture_output=True, text=True).stdout.strip() or 0)
        row = {"trial": n + 1, "job_id": job["id"], "killed_worker": j["worker_id"], "kill_at_progress": j["progress"],
               "detected_s": round(detect, 2) if detect is not None else None,
               "recovered_s": round(recover, 2) if recover is not None else None,
               "final_status": final["status"], "attempts": final["attempt"],
               "completed_by": final["worker_id"], "container_restarted": restarts_after > restarts_before,
               "history": [h["event"] for h in final["history"]]}
        trials.append(row)
        print(json.dumps({k: row[k] for k in ("trial", "detected_s", "recovered_s", "final_status", "attempts")}))
        # let the killed worker come back so that two analysis workers run before the next trial
        time.sleep(3)
    stop.set()
    bt.join()
    # Data-loss checks
    vs = ok("co.demo", "GET", f"captures/{cap}/mask-versions")
    orig = call("co.demo", "GET", f"captures/{cap}/original")
    original_ok = hashlib.sha256(orig.content).hexdigest() == prep["capture"]["sha256"]
    chain = ok("admin.demo", "GET", "audit/verify")
    det = [t["detected_s"] for t in trials if t["detected_s"] is not None]
    rec = [t["recovered_s"] for t in trials if t["recovered_s"] is not None]
    within = sum(1 for t in trials if t["recovered_s"] is not None and t["recovered_s"] <= 60)
    b_ok = [b for b in browse if b["status"] == 200]
    summary = {
        "trials": TRIALS, "detected_all": len(det) == TRIALS,
        "detection_max_s": max(det) if det else None, "detection_p95_s": round(pct(det, 95), 2) if det else None,
        "detection_mean_s": round(sum(det) / len(det), 2) if det else None,
        "detection_pass": bool(det) and len(det) == TRIALS and max(det) <= 30,
        "recovered_within_60s": within, "recovery_share": within / TRIALS,
        "recovery_max_s": max(rec) if rec else None, "recovery_mean_s": round(sum(rec) / len(rec), 2) if rec else None,
        "recovery_pass": within / TRIALS >= 0.95,
        "ai_mask_versions_after_trials": sum(1 for v in vs if v["kind"] == "ai"),
        "expected_ai_mask_versions": TRIALS, "duplicate_results": sum(1 for v in vs if v["kind"] == "ai") - TRIALS,
        "original_sha256_intact": original_ok, "audit_chain_valid": chain["valid"],
        "no_data_lost_pass": original_ok and chain["valid"] and sum(1 for v in vs if v["kind"] == "ai") == TRIALS,
        "browse_requests": len(browse), "browse_success_share": round(len(b_ok) / max(len(browse), 1), 5),
        "browse_pass": len(b_ok) / max(len(browse), 1) >= 0.99,
        "containers_restarted": sum(1 for t in trials if t["container_restarted"]),
        "environment": environment(),
    }
    save(OUT, "summary.json", summary)
    save(OUT, "trials.json", trials)
    save(OUT, "browse_requests.json", browse)
    print(json.dumps({k: v for k, v in summary.items() if k != "environment"}, indent=2))


if __name__ == "__main__":
    main()
