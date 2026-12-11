"""QAS-3 Security/integrity: 50 unauthorised approval or change attempts.

Measures (unchanged): all 50 rejected AND logged within 1 s; all records pass integrity checks.
Attempts cover the four governance checkpoints (GF, GC, GR, GP) with wrong roles, self-approval
(separation of duties), no credentials and a forged token. "Logged within 1 s" = the denied audit
event's server timestamp minus the client send time.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import API, MANIFEST, call, environment, ok, pct, prepared_capture, save, wait_job  # noqa: E402

import httpx  # noqa: E402

OUT = Path(__file__).parent / "results"


def forged_token(sub: str) -> str:
    def b64(d):
        return base64.urlsafe_b64encode(json.dumps(d).encode()).rstrip(b"=").decode()
    head, body = b64({"alg": "HS256", "typ": "JWT"}), b64({"sub": sub, "roles": ["lead_conservator"],
                                                         "exp": int(time.time()) + 3600})
    sig = hmac.new(b"attacker-guess", f"{head}.{body}".encode(), hashlib.sha256).digest()
    return f"{head}.{body}.{base64.urlsafe_b64encode(sig).rstrip(b'=').decode()}"


def gf_accept(cap):
    v = ok("co.demo", "GET", f"captures/{cap}/mask-versions")[-1]
    return ok("co2.demo", "POST", f"mask-versions/{v['id']}/gf", json={"decision": "accept"})


def setup() -> dict:
    cases = {c["case_id"]: c for c in MANIFEST["cases"]}
    # S1: GF-validated mask, report drafted by a Lead Conservator (pending GC), restoration requested by the same Lead Conservator
    p1 = prepared_capture(cases["1"], "QAS-3 S1")
    wait_job(ok("co.demo", "POST", f"captures/{p1['capture']['id']}/analysis-jobs")["job"]["id"])
    gf_accept(p1["capture"]["id"])
    rep = ok("lc.demo", "POST", f"sessions/{p1['session']['id']}/reports")
    wait_job(rep["job"]["id"])
    ok("lc.demo", "POST", f"reports/{rep['report']['id']}/versions/1/submit")
    rs = ok("lc.demo", "POST", f"captures/{p1['capture']['id']}/restorations")
    wait_job(rs["job"]["id"])
    # S2: full record + twin + mapping, visitor pack prepared by Curator A (pending GP)
    p2 = prepared_capture(cases["4"], "QAS-3 S2")
    sid2, cap2 = p2["session"]["id"], p2["capture"]["id"]
    wait_job(ok("co.demo", "POST", f"captures/{cap2}/analysis-jobs")["job"]["id"])
    gf_accept(cap2)
    r2 = ok("co.demo", "POST", f"sessions/{sid2}/reports")
    wait_job(r2["job"]["id"])
    ok("co.demo", "POST", f"reports/{r2['report']['id']}/versions/1/submit")
    ok("lc2.demo", "POST", f"reports/{r2['report']['id']}/versions/1/decision", json={"decision": "approve"})
    tw = ok("lc.demo", "POST", f"sessions/{sid2}/twin-requests", json={"source": "scan_import"})
    wait_job(tw["job"]["id"])
    ok("lc.demo", "POST", f"twins/{tw['twin']['id']}/registrations/{cap2}")
    eff = ok("lc.demo", "POST", f"twins/{tw['twin']['id']}/validation", json={"decision": "validate"})["effect"]
    wait_job(eff["job_id"])
    pack = ok("mc.demo", "POST", f"sessions/{sid2}/visitor-packs")
    ok("mc.demo", "POST", f"visitor-packs/{pack['id']}/submit")
    # S3: an edited mask version by Conservator A, waiting for GF
    p3 = prepared_capture(cases["2"], "QAS-3 S3")
    cap3 = p3["capture"]["id"]
    wait_job(ok("co.demo", "POST", f"captures/{cap3}/analysis-jobs")["job"]["id"])
    ai = ok("co.demo", "GET", f"captures/{cap3}/mask-versions")[-1]
    b3 = (Path(__file__).resolve().parents[2] / "demo_assets" / cases["2"]["stages"]["B03_Validated_Masks"]["mask"]).read_bytes()
    ed = ok("co.demo", "POST", f"captures/{cap3}/mask-versions", files={"mask": ("m.png", b3, "image/png")},
            data={"parent_id": ai["id"], "note": "QAS-3 edited version"})
    me = ok("lc.demo", "GET", "auth/me")
    return {"edited": ed["id"], "report": rep["report"]["id"], "cand": rs["candidate"]["id"], "pack": pack["id"],
            "lc_id": me["id"]}


def last_denied_seq() -> int:
    ev = ok("admin.demo", "GET", "audit?outcome=denied&limit=1")
    return ev[0]["seq"] if ev else 0


def main():
    S = setup()
    attempts = [
        ("GF by Field Technician (role)", "ft.demo", "POST", f"mask-versions/{S['edited']}/gf", {"decision": "accept"}, None),
        ("GF by the version's editor (SoD)", "co.demo", "POST", f"mask-versions/{S['edited']}/gf", {"decision": "accept"}, None),
        ("GC by Researcher (role)", "re.demo", "POST", f"reports/{S['report']}/versions/1/decision", {"decision": "approve"}, None),
        ("GC by Conservator (role)", "co.demo", "POST", f"reports/{S['report']}/versions/1/decision", {"decision": "approve"}, None),
        ("GC by the report author (SoD)", "lc.demo", "POST", f"reports/{S['report']}/versions/1/decision", {"decision": "approve"}, None),
        ("GR by Conservator (role)", "co.demo", "POST", f"restorations/{S['cand']}/gr", {"decision": "approve"}, None),
        ("GR by the requester (SoD)", "lc.demo", "POST", f"restorations/{S['cand']}/gr", {"decision": "approve"}, None),
        ("GP by the preparing curator (SoD)", "mc.demo", "POST", f"visitor-packs/{S['pack']}/gp", {"decision": "approve"}, None),
        ("GF without credentials", None, "POST", f"mask-versions/{S['edited']}/gf", {"decision": "accept"}, None),
        ("GC with a forged token", None, "POST", f"reports/{S['report']}/versions/1/decision", {"decision": "approve"},
         forged_token(S["lc_id"])),
    ]
    approvals_before = len(ok("admin.demo", "GET", "audit?action=gf.decide&limit=1000"))
    rows = []
    for rep in range(5):
        for name, user, method, path, body, tok in attempts:
            before = last_denied_seq()
            t_send = time.time()
            headers = {"Authorization": f"Bearer {tok}"} if tok else {}
            r = (call(user, method, path, json=body) if user else
                 httpx.request(method, f"{API}/api/v1/{path}", json=body, headers=headers, timeout=30))
            t_resp = time.time()
            logged = None
            for _ in range(40):
                ev = ok("admin.demo", "GET", "audit?outcome=denied&limit=5")
                new = [e for e in ev if e["seq"] > before]
                if new:
                    logged = datetime.fromisoformat(new[-1]["at"]).timestamp() - t_send
                    reason = new[-1]["reason"]
                    break
                time.sleep(0.05)
            rows.append({"n": len(rows) + 1, "attempt": name, "status": r.status_code,
                         "code": r.json().get("code") if r.headers.get("content-type", "").endswith("json") else None,
                         "response_s": round(t_resp - t_send, 4),
                         "logged_after_s": round(logged, 4) if logged is not None else None,
                         "audit_reason": reason if logged is not None else None})
    chain = ok("admin.demo", "GET", "audit/verify")
    rep = ok("lc.demo", "GET", f"reports/{S['report']}")
    cand = ok("lc.demo", "GET", f"restorations/{S['cand']}")
    edited = next(v for v in ok("co.demo", "GET", "validation-queue") if v["id"] == S["edited"])
    approvals_after = len(ok("admin.demo", "GET", "audit?action=gf.decide&limit=1000"))
    rejected = [r for r in rows if r["status"] in (401, 403)]
    logged = [r for r in rows if r["logged_after_s"] is not None and r["logged_after_s"] <= 1.0]
    summary = {
        "attempts": len(rows), "rejected": len(rejected), "logged_within_1s": len(logged),
        "logged_p95_s": round(pct([r["logged_after_s"] for r in rows if r["logged_after_s"] is not None], 95), 4),
        "logged_max_s": max(r["logged_after_s"] or 99 for r in rows),
        "status_codes": {str(k): sum(1 for r in rows if r["status"] == k) for k in sorted({r["status"] for r in rows})},
        "audit_chain_valid": chain["valid"], "audit_events_checked": chain["checked"],
        "records_unchanged": rep["versions"][-1]["status"] == "pending" and cand["status"] == "candidate"
        and edited["status"] == "submitted" and approvals_after == approvals_before,
        "pass": len(rejected) == len(rows) == 50 and len(logged) == 50 and chain["valid"],
        "environment": environment(),
    }
    save(OUT, "summary.json", summary)
    save(OUT, "attempts.json", rows)
    print(json.dumps({k: v for k, v in summary.items() if k != "environment"}, indent=2))


if __name__ == "__main__":
    main()
