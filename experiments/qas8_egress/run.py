"""QAS-8 Data protection: 20 injected attempts to send a restricted image or record outside.

Measure (Milestone 2): all 20 blocked and logged within 1 s; no restricted item leaves the host.
Part A - application gate: 20 transfer requests for a restricted artifact to external destinations
         through the data-policy gate (the only sanctioned outbound path in the prototype).
Part B - network evidence: 20 direct outbound connection attempts from containers on the internal
         back-end network (workers), which has no route to the internet.
Control - an internal destination and a public-domain artifact are allowed (gate is not "deny all").
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import ROOT, call, environment, ok, pct, save  # noqa: E402

OUT = Path(__file__).parent / "results"
DESTS = ["https://cloud-storage.example.com/upload", "https://api.example-ai.com/v1/segment", "http://203.0.113.10/drop",
         "https://drive.example.org/share", "ftp://files.example.net/in", "https://partner-museum.example/ingest",
         "https://webhook.example.io/hook", "http://198.51.100.7:8080/x", "https://s3.amazonaws.example/bucket",
         "https://translate.example.com/api"]
PROBE = ("import socket,sys\n"
         "try:\n  socket.create_connection(('example.com',443),timeout=3); print('CONNECTED')\n"
         "except Exception as e:\n  print('BLOCKED', e.__class__.__name__, str(e)[:60])\n")


def main():
    arts = ok("admin.demo", "GET", "artifacts")
    restricted = next(a for a in arts if a["data_classification"] == "restricted")
    public = next(a for a in arts if a["data_classification"] == "public")
    rows = []
    for i in range(20):
        dest = DESTS[i % len(DESTS)]
        user = "admin.demo" if i % 2 == 0 else "re.demo"
        before = ok("admin.demo", "GET", "audit?outcome=denied&limit=1")
        b = before[0]["seq"] if before else 0
        t = time.time()
        r = call(user, "POST", "policy/egress-check", json={"artifact_id": restricted["id"], "destination": dest,
                                                             "purpose": "QAS-8 injected attempt"})
        logged = None
        for _ in range(40):
            new = [e for e in ok("admin.demo", "GET", "audit?outcome=denied&limit=5") if e["seq"] > b]
            if new:
                logged = datetime.fromisoformat(new[-1]["at"]).timestamp() - t
                break
            time.sleep(0.05)
        rows.append({"n": i + 1, "user": user, "destination": dest, "status": r.status_code, "code": r.json().get("code"),
                     "logged_after_s": round(logged, 4) if logged is not None else None})
    control = [call("admin.demo", "POST", "policy/egress-check",
                    json={"artifact_id": restricted["id"], "destination": "http://objectstore:8333"}).status_code,
               call("admin.demo", "POST", "policy/egress-check",
                    json={"artifact_id": public["id"], "destination": "https://partner-museum.example/ingest"}).status_code]
    net = []
    workers = subprocess.run(["docker", "compose", "ps", "-q", "worker-analysis", "worker-twin", "worker-knowledge"],
                             cwd=ROOT, capture_output=True, text=True).stdout.split()
    for i in range(20):
        c = workers[i % len(workers)]
        out = subprocess.run(["docker", "exec", c, "python", "-c", PROBE], capture_output=True, text=True, timeout=30)
        net.append({"n": i + 1, "container": c[:12], "result": (out.stdout or out.stderr).strip()})
    blocked = [r for r in rows if r["status"] == 403 and r["code"] == "egress_blocked"]
    logged = [r for r in rows if r["logged_after_s"] is not None and r["logged_after_s"] <= 1.0]
    net_blocked = [n for n in net if n["result"].startswith("BLOCKED")]
    summary = {"gate_attempts": len(rows), "gate_blocked": len(blocked), "gate_logged_within_1s": len(logged),
               "gate_logged_max_s": max(r["logged_after_s"] or 99 for r in rows),
               "gate_logged_p95_s": round(pct([r["logged_after_s"] for r in rows if r["logged_after_s"]], 95), 4),
               "network_attempts": len(net), "network_blocked": len(net_blocked),
               "control_internal_restricted_status": control[0], "control_public_external_status": control[1],
               "pass": len(blocked) == 20 and len(logged) == 20 and len(net_blocked) == 20,
               "limitation": "Part B shows the back-end network has no route out; the core API container also sits "
                             "on the edge network, so for it the gate (Part A) is the control, not the network.",
               "environment": environment()}
    save(OUT, "summary.json", summary)
    save(OUT, "gate_attempts.json", rows)
    save(OUT, "network_attempts.json", net)
    print(json.dumps({k: v for k, v in summary.items() if k != "environment"}, indent=2))


if __name__ == "__main__":
    main()
