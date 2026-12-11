"""End-to-end demonstration run against the running Docker stack (black-box, HTTP only).

For every demonstration case it uploads the original, waits for the asynchronous jobs and
drives the governed workflow through B1-B10 with the right roles, checking the business
rules on the way (QC rejection, unsupported input, idempotency, separation of duties, GF/GC/
GR/GP, mapping outcomes, restoration outside-mask = 0, data rights, signed exhibit package).

Usage:  python tests/e2e/run_demo_workflow.py [--base http://127.0.0.1:8000] [--out experiments/e2e]
Exit code 0 only if every check passed. Results are written as JSON (raw evidence).
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "demo_assets"
PASSWORD = os.environ.get("DEMO_PASSWORD", "StatueTwin-Demo-2026")


class Run:
    def __init__(self, base: str):
        self.base = base.rstrip("/")
        self.tokens: dict[str, str] = {}
        self.checks: list[dict] = []
        self.http = httpx.Client(timeout=60)

    def login(self, user: str) -> str:
        if user not in self.tokens:
            r = self.http.post(f"{self.base}/api/v1/auth/login", json={"username": user, "password": PASSWORD})
            r.raise_for_status()
            self.tokens[user] = r.json()["access_token"]
        return self.tokens[user]

    def req(self, user: str, method: str, path: str, **kw) -> httpx.Response:
        h = kw.pop("headers", {})
        h["Authorization"] = f"Bearer {self.login(user)}"
        return self.http.request(method, f"{self.base}/api/v1/{path}", headers=h, **kw)

    def ok(self, user, method, path, **kw):
        r = self.req(user, method, path, **kw)
        if r.status_code >= 400:
            raise RuntimeError(f"{user} {method} {path} -> {r.status_code} {r.text[:300]}")
        return r.json() if "json" in r.headers.get("content-type", "") else r.content

    def check(self, case: str, name: str, passed: bool, detail=None):
        self.checks.append({"case": case, "check": name, "passed": bool(passed), "detail": detail})
        print(f"  [{'PASS' if passed else 'FAIL'}] case {case}: {name}" + (f" — {detail}" if detail and not passed else ""))

    def expect_status(self, case, name, r: httpx.Response, status: int, code: str | None = None):
        body = r.json() if "json" in r.headers.get("content-type", "") else {}
        self.check(case, name, r.status_code == status and (code is None or body.get("code") == code),
                   {"status": r.status_code, "code": body.get("code"), "title": body.get("title")})

    def wait_job(self, user: str, job_id: str, timeout: float = 120) -> dict:
        t0 = time.time()
        while time.time() - t0 < timeout:
            j = self.ok(user, "GET", f"jobs/{job_id}")
            if j["status"] in ("COMPLETED", "FAILED"):
                return j
            time.sleep(0.5)
        raise TimeoutError(job_id)


def run_case(R: Run, case: dict, sessions: dict) -> dict:
    cid = case["case_id"]
    out = {"case_id": cid, "title": case["artifact"]["title"]}
    art = sessions[case["artifact"]["accession_number"]]["artifact"]
    # Each run opens a new inspection session (a new epoch) so earlier runs are never modified.
    s = R.ok("mc.demo", "POST", f"artifacts/{art['id']}/sessions", json={"label": f"E2E run {time.strftime('%H:%M:%S')}"})
    sid = s["id"]
    out["session_id"], out["epoch_no"] = sid, s["epoch_no"]
    path = ASSETS / "B01_Input" / case["original_filename"]
    data = path.read_bytes()
    up = R.ok("ft.demo", "POST", f"sessions/{sid}/captures",
              files={"file": (case["original_filename"], data, "image/png")},
              data={"source": f"{case['source']['provider']} (object {case['source']['object_id']})",
                    "licence": case["source"]["license"], "contributor": "Demo Field Technician",
                    "usage_notes": case["source"]["usage"]})
    cap = up["capture"]
    R.check(cid, "original stored with matching SHA-256", cap["sha256"] == hashlib.sha256(data).hexdigest())
    R.check(cid, "recognized by filename + SHA-256", cap["recognition"]["status"] == "recognized")
    qj = R.wait_job("ft.demo", up["quality_job"]["id"]) if up.get("quality_job") else None
    cap = R.ok("ft.demo", "GET", f"captures/{cap['id']}")
    out["qc"] = cap["qc"]
    R.check(cid, f"QC verdict = {case['computed_qc']}", cap["qc"].get("verdict") == case["computed_qc"],
            cap["qc"].get("verdict"))
    if qj:
        out["qc_job_seconds"] = qj["finished_at"] and (
            time.mktime(time.strptime(qj["finished_at"][:19], "%Y-%m-%dT%H:%M:%S"))
            - time.mktime(time.strptime(qj["created_at"][:19], "%Y-%m-%dT%H:%M:%S")))
    dup = R.ok("ft.demo", "POST", f"sessions/{sid}/captures", files={"file": (case["original_filename"], data, "image/png")},
               data={"source": "duplicate check", "licence": "CC0"})
    R.check(cid, "duplicate upload reuses the original (no second copy)", dup.get("duplicate") is True)
    if case["computed_qc"] == "unusable":
        r = R.req("co.demo", "POST", f"sessions/{sid}/catalog-confirmation",
                  json={"identity": case["artifact"]["title"], "material": case["artifact"]["medium"]})
        r = R.req("co.demo", "POST", f"captures/{cap['id']}/analysis-jobs")
        R.expect_status(cid, "analysis refused for an unusable photograph", r, 409, "qc_failed")
        out["outcome"] = "rejected at B1 QC (recapture required)"
        return out
    r = R.req("co.demo", "POST", f"captures/{cap['id']}/analysis-jobs")
    R.expect_status(cid, "analysis blocked before catalog confirmation", r, 409, "catalog_not_confirmed")
    r = R.req("ft.demo", "POST", f"sessions/{sid}/catalog-confirmation", json={"identity": "x", "material": "y"})
    R.expect_status(cid, "Field Technician cannot confirm the catalog (RBAC)", r, 403, "forbidden_role")
    R.ok("co.demo", "POST", f"sessions/{sid}/catalog-confirmation",
         json={"identity": case["artifact"]["title"], "material": case["artifact"]["medium"]})
    key = f"e2e-{cid}-{int(time.time())}"
    a1 = R.ok("co.demo", "POST", f"captures/{cap['id']}/analysis-jobs", headers={"Idempotency-Key": key})
    a2 = R.ok("co.demo", "POST", f"captures/{cap['id']}/analysis-jobs", headers={"Idempotency-Key": key})
    R.check(cid, "same Idempotency-Key returns the same job", a1["job"]["id"] == a2["job"]["id"] and not a2["created"])
    j = R.wait_job("co.demo", a1["job"]["id"])
    R.check(cid, "segmentation job completed", j["status"] == "COMPLETED", j.get("error"))
    out["segmentation_job"] = {k: j[k] for k in ("created_at", "started_at", "first_progress_at", "finished_at",
                                                  "attempt", "worker_id")}
    vs = R.ok("co.demo", "GET", f"captures/{cap['id']}/mask-versions")
    ai = vs[-1]
    R.check(cid, "AI mask is labelled simulated and proposed", ai["simulated"] and ai["status"] == "proposed")
    b2 = (ASSETS / case["stages"]["B02_Crack_Segmentation"]["mask"]).read_bytes()
    b3 = (ASSETS / case["stages"]["B03_Validated_Masks"]["mask"]).read_bytes()
    if hashlib.sha256(b2).digest() == hashlib.sha256(b3).digest():
        gf = R.ok("co.demo", "POST", f"mask-versions/{ai['id']}/gf", json={"decision": "accept"})
        final = gf
        out["review"] = "AI proposal accepted unedited by one trained reviewer"
    else:
        ed = R.ok("co.demo", "POST", f"captures/{cap['id']}/mask-versions",
                  files={"mask": ("mask.png", b3, "image/png")},
                  data={"parent_id": ai["id"], "note": case["review_scenario"]})
        R.check(cid, "edit saved as a new version (parent unchanged)", ed["version_no"] == ai["version_no"] + 1
                and ed["parent_id"] == ai["id"])
        r = R.req("co.demo", "POST", f"mask-versions/{ed['id']}/gf", json={"decision": "accept"})
        R.expect_status(cid, "editor cannot validate own edit (separation of duties)", r, 403, "separation_of_duties")
        r = R.req("co2.demo", "POST", f"mask-versions/{ai['id']}/gf", json={"decision": "accept"})
        R.expect_status(cid, "GF cannot accept a superseded mask version", r, 409, "superseded")
        final = R.ok("co2.demo", "POST", f"mask-versions/{ed['id']}/gf", json={"decision": "accept"})
        out["review"] = "edited by Conservator A, GF-accepted by independent Conservator B"
    R.check(cid, "GF froze the validated version", final["status"] == "validated" and final["frozen"])
    r = R.req("co2.demo", "POST", f"mask-versions/{final['id']}/gf", json={"decision": "reject", "reason": "x"})
    R.expect_status(cid, "validated version cannot be decided again", r, 409, "frozen")
    meas = R.ok("co.demo", "GET", f"sessions/{sid}/measurements")
    m = meas["measurements"][0]["values"] if meas["measurements"] else None
    expect = json.loads((ASSETS / case["stages"]["B04_Measurements"]["data"]).read_text(encoding="utf-8"))
    R.check(cid, "measurement equals the prepared B04 value (same algorithm)",
            m and m["length"]["value"] == expect["length"]["value"], {"got": m and m["length"], "expected": expect["length"]})
    R.check(cid, "measurement is NOT CALIBRATED, severity Not Assessed",
            m and m["calibration_status"] == "NOT CALIBRATED" and meas["assessment"]["severity"] == "Not Assessed")
    out["measurement"] = m
    # Reporting does not need 3D: draft before the twin exists.
    rep = R.ok("co.demo", "POST", f"sessions/{sid}/reports")
    rj = R.wait_job("co.demo", rep["job"]["id"])
    rr = R.ok("co.demo", "GET", f"reports/{rep['report']['id']}")
    v = rr["versions"][-1]
    R.check(cid, "report drafted without 3D, all claims supported", rj["status"] == "COMPLETED" and v["unsupported_count"] == 0,
            v["unsupported_count"])
    bad = [dict(c) for c in v["claims"]]
    meas_claim = next((c for c in bad if c["kind"] == "measurement"), None)
    if meas_claim:
        meas_claim["text"] = "Crack length: 99999 px (image-plane)."
        ed = R.ok("co.demo", "POST", f"reports/{rr['id']}/versions", json={"base_version_no": v["version_no"], "claims": bad})
        v2 = ed["versions"][-1]
        R.check(cid, "edited claim with an uncited number is flagged unsupported", v2["unsupported_count"] >= 1)
        r = R.req("co.demo", "POST", f"reports/{rr['id']}/versions/{v2['version_no']}/submit")
        R.expect_status(cid, "submission blocked while claims are unsupported", r, 409, "unsupported_claims")
        ed = R.ok("co.demo", "POST", f"reports/{rr['id']}/versions",
                  json={"base_version_no": v2["version_no"], "claims": v["claims"]})
        v = ed["versions"][-1]
    R.ok("co.demo", "POST", f"reports/{rr['id']}/versions/{v['version_no']}/submit")
    r = R.req("co.demo", "POST", f"reports/{rr['id']}/versions/{v['version_no']}/decision", json={"decision": "approve"})
    R.expect_status(cid, "Conservator cannot approve GC (role)", r, 403, "forbidden_role")
    gc = R.ok("lc.demo", "POST", f"reports/{rr['id']}/versions/{v['version_no']}/decision", json={"decision": "approve"})
    R.check(cid, "GC approved by an independent Lead Conservator", gc["current_approved_version_id"] == v["id"])
    approved_v1 = v
    # Publication requested before 3D exists: the request stays pending instead of failing.
    early = R.ok("mc.demo", "POST", f"sessions/{sid}/visitor-packs")
    R.check(cid, "publication request waits for missing prerequisites", early["status"] == "awaiting_prereqs",
            early["content"].get("missing"))
    pdf = R.req("mc.demo", "GET", f"reports/{rr['id']}/versions/{v['version_no']}/export.pdf")
    R.check(cid, "approved report exports as PDF", pdf.status_code == 200 and pdf.content[:4] == b"%PDF")
    out["report_pdf_bytes"] = len(pdf.content)
    rre = R.req("re.demo", "GET", f"reports/{rr['id']}/versions/{v['version_no']}/export.pdf")
    restricted = case["case_id"] == "4"
    R.check(cid, "researcher export follows data rights", rre.status_code == (403 if restricted else 200),
            rre.status_code)
    # 3D: photogrammetry from one photo is refused; scan import uses the fixture.
    ph = R.ok("lc.demo", "POST", f"sessions/{sid}/twin-requests", json={"source": "photogrammetry"})
    R.check(cid, "photogrammetry from one photograph -> needs more views", ph["twin"]["status"] == "needs_more_views")
    tw = R.ok("lc.demo", "POST", f"sessions/{sid}/twin-requests",
              json={"source": "scan_import", "scan_provenance": "prepared relief proxy (fixture)"})
    tj = R.wait_job("lc.demo", tw["job"]["id"])
    R.check(cid, "twin import job completed", tj["status"] == "COMPLETED", tj.get("error"))
    reg = R.ok("lc.demo", "POST", f"twins/{tw['twin']['id']}/registrations/{cap['id']}")
    R.check(cid, "registration before twin validation does not start mapping", reg["effect"]["mapping"] == "waiting")
    val = R.ok("lc.demo", "POST", f"twins/{tw['twin']['id']}/validation", json={"decision": "validate"})
    R.check(cid, "last prerequisite queues exactly one mapping job", val["effect"]["mapping"] == "queued")
    again = R.ok("lc.demo", "POST", f"sessions/{sid}/mapping-readiness")
    R.check(cid, "re-check finds the same mapping (idempotent)", again["mapping"] == "already_queued")
    mj = R.wait_job("lc.demo", val["effect"]["job_id"])
    st = R.ok("lc.demo", "GET", f"sessions/{sid}/twin")
    mp = st["mappings"][-1]
    R.check(cid, f"mapping outcome = {case.get('mapping_outcome')}", mp["outcome"] == case.get("mapping_outcome"),
            mp["outcome"])
    out["mapping"] = {"outcome": mp["outcome"], "stats": mp["stats"], "job": mj["status"]}
    mapped = mp["outcome"] in ("Complete", "Complete (empty layer)", "Partial")
    # B6 -> B4: Complete/Partial mapping triggers a twin-surface record; image-plane values stay.
    meas2 = R.ok("co.demo", "GET", f"sessions/{sid}/measurements")
    R.check(cid, "twin-surface re-measurement only after Complete/Partial mapping",
            len(meas2["twin_surface"]) == (1 if mapped else 0), [t["status"] for t in meas2["twin_surface"]])
    R.check(cid, "image-plane measurement unchanged next to the twin-surface basis",
            meas2["measurements"][0]["values"] == m)
    if mapped:
        ts = meas2["twin_surface"][0]
        tv = ts["values"]
        R.check(cid, "twin-surface record measured in mm with uncertainty, labelled simulated",
                ts["status"] == "measured" and ts["basis"] == "twin_surface" and tv["unit"] == "mm"
                and tv["simulated"] is True and "SIMULATED" in tv["label"] and tv["length_uncertainty_mm"] >= 0,
                {k: tv.get(k) for k in ("length_mm", "length_uncertainty_mm", "max_width_mm", "width_uncertainty_mm")})
        tr = tv["traceability"]
        R.check(cid, "twin-surface record traces to the validated twin, crack layer and GF mask versions",
                tr["twin_id"] == tw["twin"]["id"] and tr["mapping_id"] == mp["id"] and tr["crack_layer_key"]
                and [x["id"] for x in tr["mask_versions"]] == [final["id"]])
        if mp["outcome"] == "Complete (empty layer)":
            R.check(cid, "validated empty layer gives 0 mm and no regions",
                    tv["length_mm"] == 0 and tv["mapped_regions"] == 0)
        elif mp["outcome"] == "Partial":
            R.check(cid, "partial layer: only regions in the mapped part are measured",
                    tv["mapped_regions"] >= 1 and tv["unmapped_regions"] >= 1
                    and all(rg["bbox_px"][3] < tv["scale"]["mapped_rows"] for rg in tv["regions"]),
                    (tv["mapped_regions"], tv["unmapped_regions"], tv["scale"]["mapped_rows"]))
        else:
            R.check(cid, "complete layer: every validated crack region measured",
                    tv["mapped_regions"] >= 1 and tv["unmapped_regions"] == 0 and tv["length_mm"] > 0)
        out["twin_surface"] = {k: tv[k] for k in ("length_mm", "length_uncertainty_mm", "mean_width_mm", "max_width_mm",
                                                  "width_uncertainty_mm", "mapped_regions", "unmapped_regions")}
    else:
        R.check(cid, "failed mapping creates no twin-surface measurement", meas2["twin_surface"] == [])
    # B7: new evidence never changes the approved version; it opens a new version for GC.
    r = R.req("co.demo", "POST", f"reports/{rr['id']}/evidence-refresh")
    if mapped:
        rv = r.json()
        R.wait_job("co.demo", rv["job"]["id"])
        rr2 = R.ok("co.demo", "GET", f"reports/{rr['id']}")
        v3 = rr2["versions"][-1]
        R.check(cid, "new evidence creates a new report version with the crack layer",
                v3["version_no"] > approved_v1["version_no"] and v3["evidence"]["mapping_included"]
                and rr2["current_approved_version_id"] == approved_v1["id"])
        R.check(cid, "new report version includes the twin-surface measurement",
                any(i["label"].startswith("Twin-surface crack length") for i in v3["evidence"]["items"]))
        old = next(x for x in rr2["versions"] if x["id"] == approved_v1["id"])
        R.check(cid, "approved report version stays frozen and unchanged",
                old["frozen"] and old["content_hash"] == approved_v1["content_hash"])
        R.ok("co.demo", "POST", f"reports/{rr['id']}/versions/{v3['version_no']}/submit")
        gc2 = R.ok("lc.demo", "POST", f"reports/{rr['id']}/versions/{v3['version_no']}/decision",
                   json={"decision": "approve"})
        R.check(cid, "refreshed version needs and receives its own GC approval",
                gc2["current_approved_version_id"] == v3["id"])
    else:
        R.expect_status(cid, "failed mapping adds no new report evidence", r, 409, "no_new_evidence")
    # Restoration (optional, on request): GF-validated mask, independent GR, 0 pixels outside.
    rs = R.req("co.demo", "POST", f"captures/{cap['id']}/restorations")
    if final["pixel_count"] == 0:
        R.expect_status(cid, "restoration refused for a validated empty mask", rs, 409, "empty_mask")
        out["restoration"] = "not applicable (validated empty mask)"
    else:
        rs = rs.json()
        rsj = R.wait_job("co.demo", rs["job"]["id"])
        cand = R.ok("co.demo", "GET", f"restorations/{rs['candidate']['id']}")
        R.check(cid, "restoration candidate changes 0 pixels outside the mask",
                rsj["status"] == "COMPLETED" and cand["outside_changed_pixels"] == 0, cand["outside_changed_pixels"])
        R.check(cid, "restoration source is the GF-validated mask", cand["source_mask_version_id"] == final["id"])
        r = R.req("co.demo", "POST", f"restorations/{cand['id']}/gr", json={"decision": "approve"})
        R.expect_status(cid, "Conservator cannot decide GR (role)", r, 403, "forbidden_role")
        gr = R.ok("lc.demo", "POST", f"restorations/{cand['id']}/gr", json={"decision": "approve"})
        R.check(cid, "GR approved (as hypothesis) by Lead Conservator", gr["status"] == "approved")
        out["restoration"] = {"outside_changed_pixels": cand["outside_changed_pixels"],
                              "inside_changed_pixels": cand["inside_changed_pixels"]}
        approved_cand = cand
        if cid == "2" and mapped:  # a second candidate that is not GR-approved, for the B8 -> B9 refusal check
            rs2 = R.ok("co.demo", "POST", f"captures/{cap['id']}/restorations")
            R.wait_job("co.demo", rs2["job"]["id"])
            unapproved = R.ok("co.demo", "GET", f"restorations/{rs2['candidate']['id']}")
    # Publication (optional): the early request is filled once GC record + twin + layer exist.
    pack = next(p for p in R.ok("mc.demo", "GET", f"sessions/{sid}/publication")["packs"] if p["id"] == early["id"])
    if not mapped:
        R.check(cid, "request still pending: crack layer Failed", pack["status"] == "awaiting_prereqs"
                and any("crack layer" in x for x in pack["content"]["missing"]))
        c = R.ok("mc.demo", "POST", f"visitor-packs/{pack['id']}/cancel")
        R.check(cid, "pending publication request cancelled", c["status"] == "cancelled")
        out["publication"] = "not published (crack layer Failed; request cancelled)"
        return out
    R.check(cid, "pending request filled when prerequisites arrived", pack["status"] == "draft", pack["status"])
    twin_before = [(t["id"], t.get("geometry_sha256"), t.get("model_url")) for t in
                   R.ok("lc.demo", "GET", f"sessions/{sid}/twin")["twins"]]
    with_restoration = cid == "2"
    if with_restoration:  # optional B8 -> B9: only a GR-approved hypothesis may enter the pack
        r = R.req("mc.demo", "PUT", f"visitor-packs/{pack['id']}/restoration",
                  json={"candidate_id": unapproved["id"]})
        R.expect_status(cid, "visitor pack refuses a restoration hypothesis without GR approval", r, 409,
                        "restoration_not_approved")
        r = R.req("co.demo", "PUT", f"visitor-packs/{pack['id']}/restoration", json={"candidate_id": approved_cand["id"]})
        R.expect_status(cid, "only the Museum Curator attaches restoration to a visitor pack (role)", r, 403, "forbidden_role")
        pk = R.ok("mc.demo", "PUT", f"visitor-packs/{pack['id']}/restoration", json={"candidate_id": approved_cand["id"]})
        ref = pk["content"].get("restoration") or {}
        R.check(cid, "GR-approved hypothesis attached with provenance and HYPOTHESIS label",
                ref.get("candidate_id") == approved_cand["id"] and ref.get("sha256") == approved_cand["sha256"]
                and ref.get("source_mask_version_id") == final["id"] and ref.get("gr_approval_id")
                and ref.get("label", "").startswith("HYPOTHESIS"), ref)
        ev = R.ok("admin.demo", "GET", f"audit?subject_id={pack['id']}&limit=100")
        acts = {(e["action"], e["outcome"]) for e in ev}
        R.check(cid, "restoration refusal and attachment are both audited",
                ("pack.restoration_refused", "denied") in acts and any(a == "pack.restoration_set" for a, _ in acts), sorted(acts))
        r = R.req("mc2.demo", "PUT", f"visitor-packs/{pack['id']}/restoration", json={"candidate_id": None})
        R.expect_status(cid, "the GP curator cannot change the pack's restoration (separation of duties)", r, 403,
                        "separation_of_duties")
    R.ok("mc.demo", "POST", f"visitor-packs/{pack['id']}/submit")
    r = R.req("mc.demo", "POST", f"visitor-packs/{pack['id']}/gp", json={"decision": "approve"})
    R.expect_status(cid, "preparing curator cannot approve GP (separation of duties)", r, 403, "separation_of_duties")
    gp = R.ok("mc2.demo", "POST", f"visitor-packs/{pack['id']}/gp", json={"decision": "approve"})
    if with_restoration:
        R.check(cid, "GP approves the content hash that covers the restoration reference",
                gp["status"] == "approved" and gp["content"].get("restoration", {}).get("sha256") == approved_cand["sha256"])
        r = R.req("mc.demo", "PUT", f"visitor-packs/{pack['id']}/restoration", json={"candidate_id": None})
        R.expect_status(cid, "restoration is locked after GP (frozen pack)", r, 409, "invalid_state")
    b = R.ok("mc.demo", "POST", f"visitor-packs/{pack['id']}/packages")
    bj = R.wait_job("mc.demo", b["job"]["id"])
    R.check(cid, "signed exhibit package built", bj["status"] == "COMPLETED", bj.get("error"))
    pub = R.ok("mc.demo", "GET", f"sessions/{sid}/publication")
    built = next(k for p in pub["packs"] for k in p["packages"] if k["id"] == b["package_id"])
    if with_restoration:
        R.check(cid, "signed package includes the GR-approved hypothesis after GP",
                "restoration_hypothesis" in built["file_roles"], built["file_roles"])
        latest = R.ok("co.demo", "GET", f"reports/{rr['id']}")["versions"][-1]
        R.check(cid, "restoration hypothesis never enters B7 conservation evidence",
                not any("restor" in (i.get("label", "") + str(i.get("source", ""))).lower()
                        for i in latest["evidence"]["items"]))
    else:
        R.check(cid, "publication without restoration: package has no hypothesis",
                "restoration_hypothesis" not in built["file_roles"], built["file_roles"])
    twin_after = [(t["id"], t.get("geometry_sha256"), t.get("model_url")) for t in
                  R.ok("lc.demo", "GET", f"sessions/{sid}/twin")["twins"]]
    R.check(cid, "publication leaves the documentation twin unchanged", twin_before == twin_after)
    out["publication"] = {"package_id": b["package_id"], "job": bj["status"], "file_roles": built["file_roles"],
                          "restoration_included": with_restoration}
    return out


def unsupported_inputs(R: Run, sessions: dict, cases: list[dict]) -> dict:
    # Use a fresh, catalog-confirmed session so the check exercises the unsupported-input rule and does not
    # depend on which seeded session the database happens to list first (a fresh database lists unconfirmed ones).
    art = next(iter(sessions.values()))["artifact"]
    s = R.ok("mc.demo", "POST", f"artifacts/{art['id']}/sessions", json={"label": f"E2E unsupported input {time.strftime('%H:%M:%S')}"})
    R.ok("co.demo", "POST", f"sessions/{s['id']}/catalog-confirmation", json={"identity": "synthetic test", "material": "n/a"})
    from PIL import Image
    import numpy as np
    rng = np.random.default_rng(7)  # textured synthetic image: sharp enough to pass QC
    im = Image.fromarray(rng.integers(40, 220, (1200, 1600, 3), dtype=np.uint8), "RGB")
    buf = io.BytesIO()
    im.save(buf, "PNG")
    r = R.ok("ft.demo", "POST", f"sessions/{s['id']}/captures", files={"file": ("3.png", buf.getvalue(), "image/png")},
             data={"source": "synthetic test image", "licence": "test"})
    R.check("X", "unrelated image named 3.png is NOT treated as case 3",
            r["capture"]["recognition"]["status"] == "unsupported", r["capture"]["recognition"]["message"])
    R.wait_job("ft.demo", r["quality_job"]["id"])
    rr = R.req("co.demo", "POST", f"captures/{r['capture']['id']}/analysis-jobs")
    R.expect_status("X", "analysis of an unsupported image is refused professionally (422)", rr, 422, "unsupported_input")
    bad = R.req("ft.demo", "POST", f"sessions/{s['id']}/captures",
                files={"file": ("statue.png", b"MZ\x90\x00 not an image" * 20, "image/png")},
                data={"source": "x", "licence": "x"})
    R.expect_status("X", "non-image content with a .png name is rejected by content sniffing", bad, 415)
    return {"unsupported_message": r["capture"]["recognition"]["message"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8000")
    ap.add_argument("--out", default=str(ROOT / "experiments" / "e2e"))
    a = ap.parse_args()
    R = Run(a.base)
    manifest = json.loads((ASSETS / "manifest.json").read_text(encoding="utf-8"))
    sessions = {}
    for s in R.ok("lc.demo", "GET", "sessions"):
        sessions.setdefault(s["artifact"]["accession_number"], s)
    t0 = time.time()
    results = []
    for case in manifest["cases"]:
        print(f"Case {case['case_id']}: {case['artifact']['title']}")
        try:
            results.append(run_case(R, case, sessions))
        except Exception as exc:
            R.check(case["case_id"], "case ran to completion", False, str(exc))
            results.append({"case_id": case["case_id"], "error": str(exc)})
    print("Unsupported inputs")
    extra = unsupported_inputs(R, sessions, manifest["cases"])
    v = R.ok("admin.demo", "GET", "audit/verify")
    R.check("X", "audit hash chain verifies", v["valid"], v)
    denied = R.ok("admin.demo", "GET", "audit?outcome=denied&limit=1000")
    R.check("X", "every refused action was audited", len(denied) >= sum(1 for c in R.checks if "cannot" in c["check"]))
    passed = sum(c["passed"] for c in R.checks)
    summary = {"base": a.base, "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t0)),
               "seconds": round(time.time() - t0, 1), "checks_total": len(R.checks), "checks_passed": passed,
               "cases": results, "unsupported": extra, "audit_chain": v, "checks": R.checks}
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "e2e_results.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n{passed}/{len(R.checks)} checks passed in {summary['seconds']} s -> {out / 'e2e_results.json'}")
    sys.exit(0 if passed == len(R.checks) else 1)


if __name__ == "__main__":
    main()
