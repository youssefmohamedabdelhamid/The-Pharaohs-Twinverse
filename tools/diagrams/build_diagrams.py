"""Write the StatueTwin architecture diagrams as draw.io files and export PNG + SVG.

    python tools/diagrams/build_diagrams.py            # write .drawio and export (needs draw.io desktop)
    python tools/diagrams/build_diagrams.py --no-export

Editable sources: docs/diagrams/*.drawio (open with diagrams.net / draw.io desktop).
Every diagram has a legend; routes are explicit and orthogonal so that no two arrows cross.
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from drawio import Diagram, lbl  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "diagrams"

STD_EDGES = [("edge", "sync", "Synchronous request (REST / HTTPS / SQL)"),
             ("edge", "async", "Asynchronous message (Redis Streams, pub/sub, SSE)"),
             ("edge", "data", "Object storage access (S3 API)"),
             ("edge", "oneway", "One-way signed package (file volume)")]


# --------------------------------------------------------------------------- C4 level 1
def context() -> Diagram:
    d = Diagram("c4_context", "StatueTwin — System context (C4 level 1), as prototyped in Milestone 3", 1500, 1000,
                "Who uses StatueTwin and which systems it depends on. All staff use a browser over HTTPS.")
    ppl = [("Field Technician", "Uploads photographs with provenance"),
           ("Conservator / Lead Conservator", "Validates masks (GF), approves records (GC) and restoration hypotheses (GR)"),
           ("Museum Curator", "Registers artifacts, prepares and approves visitor packs (GP)"),
           ("Researcher", "Browses approved records"),
           ("Administrator / ML Engineer", "Users, corpus, audit, model registry")]
    W, gap, x0 = 250, 30, 60
    p_ids = []
    for i, (t, s) in enumerate(ppl):
        p_ids.append(d.node("person", lbl(t, None, s), x0 + i * (W + gap), 90, W, 150, size=11))
    core = d.node("system", lbl("StatueTwin core", "Software system",
                                "Crack documentation, governed review (GF, GC, GR, GP), 3D documentation twin, condition reports, restoration hypotheses"),
                  520, 470, 420, 150, size=12)
    # five persons -> core: fan in on the top border at distinct x, one bend each, no crossings
    tops = [560, 640, None, 820, 900]
    levels = [420, 350, None, 350, 420]  # staggered so that no two routes overlap or cross
    for i, pid in enumerate(p_ids):
        px = x0 + i * (W + gap) + W / 2
        if tops[i] is None:
            d.edge("sync", pid, core, [(px, 240), (px, 470)])
        else:
            d.edge("sync", pid, core, [(px, 240), (px, levels[i]), (tops[i], levels[i]), (tops[i], 470)])
    cat = d.node("ext_system", lbl("Museum catalog record", "External system",
                                   "Catalog facts; demo uses The Met Open Access records (CC0)"), 60, 480, 300, 130, size=11)
    d.edge("sync", cat, core, [(360, 545), (520, 545)], "catalog facts\n(seeded, cited)", label_pos=0)
    ex = d.node("exhibit", lbl("Offline exhibit runtime", "Software system, isolated",
                               "Reads signed packages only; no network route to the core; screen simulation (no hologram hardware)"),
                1100, 470, 330, 150, size=11)
    d.edge("oneway", core, ex, [(940, 545), (1100, 545)], "one-way\nsigned package", label_pos=0)
    vis = d.node("ext_person", lbl("Museum visitor", None, "Uses the exhibit screen"), 1150, 760, 230, 140, size=11)
    d.edge("sync", vis, ex, [(1265, 760), (1265, 620)], "touch screen / local browser", label_pos=0)
    d.legend(60, 700, [("node", "person", "Staff person (internal user)"), ("node", "ext_person", "External person"),
                       ("node", "system", "StatueTwin system"), ("node", "exhibit", "Isolated exhibit system"),
                       ("node", "ext_system", "External system"),
                       ("edge", "sync", "HTTPS request (browser) / data flow"), ("edge", "oneway", "One-way signed package")], w=360)
    return d


# --------------------------------------------------------------------------- C4 level 2
def container() -> Diagram:
    d = Diagram("c4_container", "StatueTwin — Container view (C4 level 2), as built in the Milestone 3 prototype", 1500, 1190,
                "Ten Docker Compose containers. Workers never touch the database; the exhibit has no network path to the core.")
    staff = d.node("person", lbl("Staff user", None, "FT, CO, LC, MC, RE, ML, AD"), 470, 80, 200, 110, size=11)
    vis = d.node("ext_person", lbl("Museum visitor"), 1190, 80, 200, 110, size=11)
    d.boundary("system", "StatueTwin core  [Docker Compose, one host]", 30, 220, 1010, 930)
    web = d.node("container", lbl("Web edge + SPA", "Caddy 2, React 19 + TypeScript, three.js",
                                  "Serves the SPA, proxies /api, answers 404 for /internal"), 440, 270, 260, 120, size=11)
    api = d.node("container", lbl("Core API (modular monolith)", "Python 3.12, FastAPI, SQLAlchemy 2",
                                  "Modules B1–B10 + X1/X2: RBAC, separation of duties, audit, job orchestration, Job Reaper"),
                 440, 480, 260, 150, size=11)
    d.boundary("workers", "Worker pools  [same image]", 60, 440, 310, 450)
    d.node("worker", lbl("Analysis workers ×2", "Python, Redis Streams consumer", "QC, crack segmentation, restoration (fixture providers)"),
           80, 480, 270, 115, size=11)
    d.node("worker", lbl("Twin worker", "Python, Redis Streams consumer", "Scan import, crack mapping (fixture providers)"),
           80, 615, 270, 115, size=11)
    d.node("worker", lbl("Knowledge worker", "Python, Redis Streams consumer", "Report drafting, exhibit package build"),
           80, 750, 270, 115, size=11)
    wk = [k for k, v in d.geo.items() if v == (60, 440, 310, 450)][0]
    rd = d.node("queue", lbl("Redis 7", "Streams + pub/sub", "jobs.analysis · jobs.twin · jobs.knowledge; progress events"),
                90, 960, 250, 120, size=11)
    pg = d.node("db", lbl("PostgreSQL 16", "Relational database", "Records, versions, approvals, hash-chained audit, jobs"),
                445, 960, 250, 140, size=11)
    s3 = d.node("db", lbl("Object store", "SeaweedFS, S3 API", "Write-once originals, masks, models, outputs"),
                760, 960, 250, 140, size=11)
    d.boundary("exhibit", "Exhibit  [isolated network]", 1080, 220, 390, 620)
    ex = d.node("exhibit", lbl("Exhibit runtime", "Python http.server, three.js",
                               "Verifies Ed25519 signature and hashes; pinned key; L0–L3 fallback"), 1130, 300, 290, 140, size=11)
    tv = d.node("exhibit_db", lbl("Transfer volume", "Docker volume, read-only for the exhibit", "Signed packages"),
                1130, 560, 290, 140, size=11)

    d.edge("sync", staff, web, [(570, 190), (570, 270)], "HTTPS", label_pos=0)
    d.edge("sync", web, api, [(570, 390), (570, 480)], "REST /api/v1 · SSE", label_pos=0)
    d.edge("sync", wk, api, [(370, 520), (440, 520)], "internal job API", label_pos=0, label_offset=(0, -14))
    d.edge("async", api, rd, [(440, 600), (405, 600), (405, 1020), (340, 1020)], "XADD jobs\nPUBLISH\nprogress", label_pos=-0.1, label_offset=(42, 0))
    d.edge("async", wk, rd, [(215, 890), (215, 960)], "XREADGROUP", label_pos=0)
    d.edge("sync", api, pg, [(570, 630), (570, 960)], "SQL", label_pos=0)
    d.edge("data", api, s3, [(700, 600), (885, 600), (885, 960)], "S3 API", label_pos=0.3)
    d.edge("data", wk, s3, [(60, 860), (45, 860), (45, 1125), (885, 1125), (885, 1100)], "S3 API (images, masks, outputs)", label_pos=0.1)
    d.edge("oneway", api, tv, [(700, 520), (1000, 520), (1000, 630), (1130, 630)], "writes signed package", label_pos=-0.55, label_offset=(0, -12))
    d.edge("sync", ex, tv, [(1275, 440), (1275, 560)], "reads (read-only)", label_pos=0)
    d.edge("sync", vis, ex, [(1290, 190), (1290, 300)], "local screen", label_pos=-0.55)
    d.legend(1080, 870, [("node", "person", "Staff person"), ("node", "container", "Core container"),
                         ("node", "worker", "Worker container"), ("node", "queue", "Message broker"),
                         ("node", "db", "Data store"), ("node", "exhibit", "Isolated exhibit")] + STD_EDGES, w=390)
    return d


# --------------------------------------------------------------------------- C4 level 3
def component() -> Diagram:
    d = Diagram("c4_component_core", "Core API — Component view (C4 level 3)", 1980, 1500,
                "Modules of the statuetwin package. Modules call each other only through api.py functions or in-process events; only wiring.py imports adapters.")
    d.boundary("system", "Core API container  [backend/statuetwin, FastAPI modular monolith]", 30, 90, 1540, 1380)
    C = [60, 460, 860, 1260]
    W, H = 280, 120
    def comp(kind, t, path, desc, col, y):
        return d.node(kind, lbl(t, path, desc), C[col], y, W, H, size=11)
    rst = comp("gate", "Restoration & GR (B8)", "modules/restoration", "Candidates inside the GF-validated mask; outside-mask check; GR", 0, 160)
    rep = comp("gate", "Reports & GC (B7)", "modules/reports", "Evidence bundle, cite-or-abstain verifier, GC, PDF", 1, 160)
    pub = comp("gate", "Publication & GP (B9/B10)", "modules/publication", "Visitor packs, GP, signed package", 2, 160)
    auth = comp("component", "Auth & Access (X1)", "modules/auth", "Login, JWT, RBAC, separation of duties, qualifications", 3, 160)
    rev = comp("gate", "Review & GF (B3)", "modules/review", "Mask versions, editor uploads, GF decisions, approval records", 0, 520)
    mea = comp("component", "Measurement (B4)", "modules/measurement", "Measurements from GF-validated masks", 1, 520)
    twn = comp("component", "Twin & Mapping (B5/B6)", "modules/twin", "Twin import/validation, registration, readiness-triggered mapping", 2, 520)
    adm = comp("component", "Administration (X1/X2)", "modules/admin", "Audit view, registry view, egress gate, system status", 3, 520)
    ana = comp("component", "Analysis Orchestration (B2)", "modules/analysis", "Segmentation jobs, idempotency, sanity check", 0, 860)
    job = comp("component", "Job Orchestrator", "modules/jobs", "Outbox, internal worker API, Job Reaper, SSE", 1, 860)
    aud = comp("component", "Audit & Provenance (X1)", "modules/audit", "Append-only, hash-chained events", 2, 860)
    art = comp("component", "Artifacts & Media (B1)", "modules/artifacts", "Artifacts, sessions, captures, QC ingest, catalog confirmation", 0, 1100)
    prt = comp("infra", "Ports", "ports/", "IObjectStore, IJobQueue, IEventBus, IInputRecognizer, ISigner", 1, 1100)
    wir = comp("infra", "Composition root", "wiring.py", "Binds ports to adapters", 2, 1100)
    adp = comp("infra", "Adapters", "adapters/", "S3 (boto3), Redis, fixture registry, Ed25519 signer", 2, 1310)

    d.edge("sync", pub, rep, [(860, 220), (740, 220)], "requires GC-\napproved record", label_pos=0)
    d.edge("sync", pub, rst, [(1000, 160), (1000, 125), (200, 125), (200, 160)],
           "optional: reads a GR-approved restoration hypothesis (B8 → B9)", label_pos=0.5)
    d.edge("sync", pub, twn, [(1000, 280), (1000, 520)], "requires validated twin + layer", label_pos=0)
    d.edge("sync", rep, mea, [(600, 280), (600, 520)], "reads measurements", label_pos=0)
    d.edge("sync", rep, twn, [(700, 280), (700, 420), (920, 420), (920, 520)], "reads best layer", label_pos=0)
    d.edge("sync", rst, rev, [(200, 280), (200, 520)], "reads GF-validated mask", label_pos=0)
    d.edge("event", rev, mea, [(340, 580), (460, 580)], "event:\nmask_validated", label_pos=0)
    d.edge("event", rev, twn, [(200, 640), (200, 760), (1000, 760), (1000, 640)], "event mask_validated → readiness check", label_pos=0)
    d.edge("sync", ana, job, [(340, 920), (460, 920)], "enqueue", label_pos=0)
    d.edge("sync", job, aud, [(740, 920), (860, 920)], "records", label_pos=0)
    d.edge("sync", adm, aud, [(1400, 640), (1400, 920), (1140, 920)], "lists, verifies chain", label_pos=0.3)
    d.edge("uses", job, prt, [(600, 980), (600, 1100)], "uses IJobQueue, IEventBus", label_pos=0)
    d.edge("uses", art, prt, [(340, 1160), (460, 1160)], "uses", label_pos=0)
    d.edge("sync", wir, adp, [(1000, 1220), (1000, 1310)], "instantiates", label_pos=0)
    d.edge("uses", adp, prt, [(860, 1370), (600, 1370), (600, 1220)], "implements", label_pos=0)
    d.text("Every router authenticates through Auth & Access and records decisions in Audit & Provenance; "
           "those calls are not drawn so that the view stays readable.", 1260, 1110, 300, 110, size=12, italic=True, color="#404040")
    d.legend(1610, 100, [("node", "gate", "Module with a human checkpoint (GF, GC, GR, GP)"),
                         ("node", "component", "Domain or cross-cutting module"),
                         ("node", "infra", "Ports, composition root, adapters"),
                         ("boundary", "system", "Container boundary"),
                         ("edge", "sync", "Function call through the module's api.py"),
                         ("edge", "event", "In-process domain event (kernel/events.py)"),
                         ("edge", "uses", "Uses / implements an interface")], w=350)
    return d


# --------------------------------------------------------------------------- deployment
def deployment() -> Diagram:
    d = Diagram("deployment", "Deployment view — one host, Docker Compose (docker compose up --build)", 2100, 1200,
                "Containers, Docker networks and volumes. backnet is internal: true (no route to the internet).")
    d.boundary("host", "Host (laptop or lab workstation) — Docker Engine", 30, 80, 1700, 1090)
    d.boundary("network", "frontnet (bridge)", 60, 130, 820, 210)
    d.boundary("network", "backnet (internal: true — no internet route)", 60, 330, 1080, 640)
    d.boundary("network", "exhibitnet (bridge, isolated)", 1180, 130, 520, 300)
    web = d.node("container", lbl("web", "Caddy 2 + React build", "host :8080 → :80; /internal → 404; SSE unbuffered"), 100, 180, 300, 110, size=11)
    api = d.node("container", lbl("core-api", "FastAPI / uvicorn :8000", "attached to frontnet AND backnet; host 127.0.0.1:8000 only"), 560, 270, 300, 130, size=11)
    wg = d.boundary("workers", "worker pools", 80, 430, 300, 420)
    for i, (t, dsc) in enumerate([("worker-analysis ×2", "QC, segmentation, restoration"), ("worker-twin", "twin import, mapping"),
                                  ("worker-knowledge", "report drafts, packages")]):
        d.node("worker", lbl(t, None, dsc), 100, 470 + i * 120, 260, 95, size=11)
    rd = d.node("queue", lbl("redis:7", "Streams + pub/sub, AOF"), 470, 560, 200, 110, size=11)
    pg = d.node("db", lbl("postgres:16", "records, audit, jobs"), 700, 560, 190, 130, size=11)
    s3 = d.node("db", lbl("seaweedfs", "S3 API :8333"), 920, 560, 180, 130, size=11)
    ex = d.node("exhibit", lbl("exhibit", "Python http.server", "host :8090 → :8080; no route to the core"), 1220, 190, 360, 120, size=11)
    keys = d.node("exhibit_db", lbl("keys", "volume", "Ed25519 private key"), 930, 150, 200, 110, size=11, extra="fillColor=#7F7F7F;strokeColor=#595959;")
    vs = {}
    for k, (t, x) in {"demo": ("./demo_assets (read-only bind)", 100), "redis": ("redisdata", 470), "pg": ("pgdata", 700),
                      "s3": ("s3data", 920), "tr": ("exhibit_transfer", 1300), "st": ("exhibit_state (pinned key, last good)", 1520)}.items():
        vs[k] = d.node("exhibit_db", lbl(t, "volume"), x, 1010, 200 if k not in ("st",) else 190, 100, size=11,
                       extra="fillColor=#BF9000;strokeColor=#7F6000;" if k in ("tr", "st") else "fillColor=#7F7F7F;strokeColor=#595959;")
    d.edge("sync", web, api, [(400, 235), (480, 235), (480, 310), (560, 310)], "/api/v1 · SSE", label_pos=-0.4, label_offset=(0, -12))
    d.edge("sync", wg, api, [(380, 470), (430, 470), (430, 370), (560, 370)], "/internal (worker token)", label_pos=0.6, label_offset=(0, -12))
    d.edge("async", api, rd, [(600, 400), (600, 560)], "jobs, progress", label_pos=0)
    d.edge("async", wg, rd, [(380, 615), (470, 615)], "XREADGROUP", label_pos=0, label_offset=(0, -14))
    d.edge("sync", api, pg, [(780, 400), (780, 560)], "SQL", label_pos=0)
    d.edge("data", api, s3, [(845, 400), (845, 460), (1010, 460), (1010, 560)], "S3 API", label_pos=0)
    d.edge("sync", api, keys, [(860, 290), (1030, 290), (1030, 260)], "signs packages", label_pos=-0.3, label_offset=(0, -12))
    d.edge("oneway", api, vs["tr"], [(860, 380), (1160, 380), (1160, 1060), (1300, 1060)], "writes signed package", label_pos=0.35)
    d.edge("oneway", ex, vs["tr"], [(1400, 310), (1400, 1010)], "reads (read-only)", label_pos=0.3)
    d.edge("sync", ex, vs["st"], [(1560, 310), (1560, 1010)], "pinned key, last good package", label_pos=0.55)
    d.edge("data", wg, vs["demo"], [(200, 850), (200, 1010)], "mounted read-only", label_pos=0)
    d.edge("data", rd, vs["redis"], [(570, 670), (570, 1010)])
    d.edge("data", pg, vs["pg"], [(795, 690), (795, 1010)])
    d.edge("data", s3, vs["s3"], [(1010, 690), (1010, 1010)])
    d.legend(1760, 90, [("boundary", "host", "Host machine"), ("boundary", "network", "Docker network"),
                        ("node", "container", "Core container"), ("node", "worker", "Worker container"),
                        ("node", "queue", "Message broker"), ("node", "db", "Data store container"),
                        ("node", "exhibit", "Exhibit container"), ("node", "exhibit_db", "Docker volume / bind mount"),
                        ("edge", "sync", "Request (HTTP / SQL)"), ("edge", "async", "Messaging"),
                        ("edge", "data", "Storage access / mount"), ("edge", "oneway", "One-way package transfer")], w=320)
    d.text("core-api is the only container on two networks. Workers and the data tier are only on backnet; "
           "the exhibit shares nothing with the core except the transfer volume (read-only for the exhibit).",
           1760, 520, 320, 120, size=12, italic=True, color="#404040")
    return d


# --------------------------------------------------------------------------- governance (activity)
def governance() -> Diagram:
    d = Diagram("governance_flow", "Governed workflow B1–B10 with the human checkpoints GF, GC, GR, GP (prototype)", 1500, 1720,
                "Activity view. Orange boxes are human checkpoints with separation of duties: nobody approves their own work. "
                "The 3D branch runs in parallel with crack analysis; joins wait for every input, in any order. "
                "B4 values are B7 evidence; twin-surface values reach a report by evidence refresh.")
    def step(kind, text, cx, y, w=300, h=62):
        return d.node(kind, text, cx - w / 2, y, w, h, size=12)
    def v(a, b, x, y0, y1, label=None, kind="flow"):
        d.edge(kind, a, b, [(x, y0), (x, y1)], label, label_pos=0)
    MX = 560
    st = d.node("terminal", "Start", MX - 35, 80, 70, 40, size=11)
    s1 = step("step", "<b>B1 Upload original</b> (Field Technician)<br>write-once, SHA-256, provenance", MX, 150)
    s2 = step("step", "<b>B1 Quality control</b><br>classical checker, no AI", MX, 250)
    dq = d.node("decision", "Usable?", MX - 60, 345, 120, 80, size=12)
    rc = step("stop_bad", "<b>Recapture required</b><br>(case 6) — analysis cannot start", 1240, 354, 280, 62)
    f1 = d.node("bar", "", 220, 470, 920, 8)
    # left: crack analysis and the governed record
    LX, TX = 400, 1010
    s3 = step("step", "<b>Catalog confirmation</b> (Conservator)<br>workflow step, not a checkpoint", LX, 510)
    s4 = step("step_ai", "<b>B2 Crack segmentation</b><br>fixture provider; AI mask = proposal", LX, 610)
    a1 = step("step", "<b>B3 Review / edit</b><br>new immutable mask version", LX, 710)
    a2 = step("gate", "<b>GF</b> — independent trained reviewer,<br>newest mask version only", LX, 810)
    f2 = d.node("bar", "", 60, 910, 760, 8)
    AX, BX, RX = 160, 440, 720
    m1 = step("step", "<b>B4 Measurements</b><br>image plane, px, NOT CALIBRATED", AX, 950, 250)
    m2 = step("step", "<b>B4 Twin-surface record</b> (mm ± u,<br>simulated scale) after Complete / Partial", AX, 1050, 250)
    b1 = step("step", "<b>B7 Evidence + draft</b><br>cites B4 values; no 3D needed", BX, 950, 250)
    b2 = step("gate", "<b>GC</b> — Lead Conservator,<br>not the author", BX, 1050, 250)
    b3 = step("step", "Approved record (frozen); evidence refresh<br>on request → new version + GC", BX, 1150, 250)
    r1 = step("step_hyp", "<b>B8 Restoration</b> (optional, on request)<br>inside the GF-validated mask", RX, 950, 250)
    r2 = step("gate", "<b>GR</b> — professional conservator,<br>not the requester", RX, 1050, 250)
    r3 = step("step_hyp", "Hypothesis: never evidence, twin unchanged;<br>0 px changed outside the mask", RX, 1150, 250)
    # right: 3D documentation twin, independent of crack analysis
    t1 = step("step", "<b>B5 Twin import</b> + validation<br>(failed / rejected → no mapping)", TX, 510, 280)
    t2 = step("step", "Registration verified<br>(rejected → no mapping)", TX, 610, 280)
    t3 = step("step", "<b>B6 Mapping</b> starts when GF masks,<br>validated twin and registration exist", TX, 950, 280)
    t4 = d.node("decision", "Layer?", TX - 60, 1040, 120, 80, size=12)
    t5 = step("step", "Suitable layer: Complete,<br>Complete (empty) or Partial", TX, 1150, 280)
    tf = step("stop_bad", "<b>Failed</b> — publication<br>request stays pending", 1320, 1049, 220, 62)
    j1 = d.node("bar", "", 380, 1260, 700, 8)
    PX = 730
    p1 = step("step", "<b>B9 Visitor pack</b> (optional; may add a GR-approved<br>hypothesis) — pending until inputs exist; cancellable", PX, 1300, 320)
    p2 = step("gate", "<b>GP</b> — Museum Curator, not the preparer", PX, 1400, 320)
    p3 = step("step", "<b>B10 Signed package</b> → offline exhibit<br>(only GP-approved, Ed25519-signed)", PX, 1500, 320)
    e1 = d.node("terminal", "End", PX - 35, 1600, 70, 40, size=11)

    v(st, s1, MX, 120, 150); v(s1, s2, MX, 212, 250); v(s2, dq, MX, 312, 345)
    d.edge("flow", dq, rc, [(MX + 60, 385), (1100, 385)], "no", label_pos=0)
    v(dq, f1, MX, 425, 470, "yes")
    v(f1, s3, LX, 478, 510); v(s3, s4, LX, 572, 610); v(s4, a1, LX, 672, 710); v(a1, a2, LX, 772, 810); v(a2, f2, LX, 872, 910)
    v(f1, t1, TX, 478, 510); v(t1, t2, TX, 572, 610); v(t2, t3, TX, 672, 950)
    d.edge("flow", f2, t3, [(820, 914), (870, 914), (870, 970)], "GF-validated masks", label_pos=0)
    v(f2, m1, AX, 918, 950); v(f2, b1, BX, 918, 950); v(f2, r1, RX, 918, 950)
    v(b1, b2, BX, 1012, 1050); v(b2, b3, BX, 1112, 1150); v(r1, r2, RX, 1012, 1050); v(r2, r3, RX, 1112, 1150)
    v(t3, t4, TX, 1012, 1040); v(t4, t5, TX, 1120, 1150, "suitable")
    d.edge("flow", t4, tf, [(TX + 60, 1080), (1210, 1080)], "Failed", label_pos=0)
    d.edge("event", t5, m2, [(870, 1200), (858, 1200), (858, 1238), (160, 1238), (160, 1112)], "mapping_completed", label_pos=0.85)
    d.edge("flow", m1, b1, [(285, 970), (315, 970)])
    d.edge("event", m2, b1, [(285, 1081), (300, 1081), (300, 995), (315, 995)])
    v(b3, j1, BX, 1212, 1260); v(t5, j1, TX, 1212, 1260)
    d.edge("event", r3, p1, [(820, 1212), (820, 1300)], "optional", label_pos=0.75)
    v(j1, p1, PX, 1268, 1300); v(p1, p2, PX, 1362, 1400); v(p2, p3, PX, 1462, 1500); v(p3, e1, PX, 1562, 1600)
    d.legend(1080, 1300, [("node", "step", "Workflow step"), ("node", "step_ai", "AI stage (prototype fixture)"),
                          ("node", "gate", "Human checkpoint with separation of duties"),
                          ("node", "step_hyp", "Hypothesis (display only)"), ("node", "stop_bad", "Stop or wait"),
                          ("node", "decision", "Decision"), ("node", "bar", "Fork / join (parallel paths)"),
                          ("edge", "flow", "Control flow"), ("edge", "event", "Domain event / optional input")], w=400)
    return d


# --------------------------------------------------------------------------- sequences
def sequence(name, title, subtitle, parts, msgs, width=1700, legend_items=None):
    """parts: list of (key, label, kind). msgs: list of tuples:
       ("m", src, dst, text, kind) message; ("self", who, text) self call; ("note", who, text, w)
       ("loop", text, n) frame around the next n entries."""
    step, top = 62, 190
    rows = 0
    for m in msgs:
        rows += {"m": 1, "self": 1.4, "note": 1.3, "loop": 0.6, "frame_end": 0}[m[0]]
    height = int(top + rows * step + 330 + 40 * 5)
    d = Diagram(name, title, width, height, subtitle)
    n = len(parts)
    gap = (width - 120 - 190) / max(n - 1, 1)
    xs = {k: 60 + 95 + i * gap for i, (k, _, _) in enumerate(parts)}
    for k, label, kind in parts:
        d.node(kind, f"<b>{escape(label).replace(chr(10), '<br>')}</b>", xs[k] - 95, 90, 190, 64, size=12)
    y = top + 10
    frames = []
    for m in msgs:
        if m[0] == "m":
            _, a, b, text, kind = m
            d.line(kind, [(xs[a], y + 22), (xs[b], y + 22)], text, label_pos=0, label_offset=(0, -14))
            y += step
        elif m[0] == "self":
            _, a, text = m
            x = xs[a]
            d.line("sync", [(x, y + 10), (x + 40, y + 10), (x + 40, y + 46), (x + 2, y + 46)])
            d.text(text, x + 50, y + 4, 330, 48, size=11)
            y += step * 1.4
        elif m[0] == "note":
            _, a, text, w = m
            d.node("note", escape(text), max(20, xs[a] - w / 2), y + 6, w, 60, size=11)
            y += step * 1.3
        elif m[0] == "loop":
            frames.append((y, m[1], m[2]))
            y += step * 0.6
    end = y + 20
    for k, _, _ in parts:
        d.line("life", [(xs[k], 154), (xs[k], end)])
    for fy, text, xr in frames:
        x0, x1, h = xr
        d._cell(d._id(), "", "rounded=0;html=1;fillColor=none;strokeColor=#7030A0;strokeWidth=1.5;dashed=1;", xs[x0] - 120, fy, xs[x1] - xs[x0] + 240, h)
        d.text(text, xs[x0] - 115, fy + 2, 420, 22, size=11, bold=True, color="#4B2069")
    items = legend_items or [("node", "lifeline", "Participant"), ("edge", "sync", "Synchronous request"),
                             ("edge", "reply", "Reply / response"), ("edge", "async", "Asynchronous message / event"),
                             ("node", "note", "Note")]
    d.legend(60, end + 30, items, w=360)
    return d


from html import escape  # noqa: E402


def seq_analysis() -> Diagram:
    P = [("u", "Conservator", "lifeline"), ("w", "Web SPA", "lifeline"), ("a", "Core API", "lifeline"),
         ("p", "PostgreSQL", "lifeline"), ("r", "Redis Streams\n+ pub/sub", "lifeline"), ("k", "Analysis worker", "lifeline"),
         ("s", "Object store", "lifeline")]
    M = [("m", "u", "w", "Run crack analysis", "sync"),
         ("m", "w", "a", "POST /captures/{id}/analysis-jobs (Idempotency-Key)", "sync"),
         ("m", "a", "p", "INSERT job QUEUED + audit event (one transaction)", "sync"),
         ("m", "a", "w", "202 job + events_url", "reply"),
         ("m", "a", "r", "after commit: XADD jobs.analysis (outbox); PUBLISH QUEUED", "async"),
         ("m", "w", "a", "GET /jobs/{id}/events (SSE)", "sync"),
         ("m", "a", "w", "event QUEUED (< 1 s)", "async"),
         ("m", "k", "r", "XREADGROUP workers", "async"),
         ("m", "k", "a", "POST /internal/jobs/{id}/start (attempt n)", "sync"),
         ("loop", "loop: every 5 s and on each stage", ("a", "k", 3 * 62 + 20)),
         ("m", "k", "a", "heartbeat (stage, %)", "sync"),
         ("m", "a", "r", "PUBLISH progress", "async"),
         ("m", "r", "w", "SSE job.progress", "async"),
         ("m", "k", "s", "write mask, overlay, confidence (fixture provider)", "data"),
         ("m", "k", "a", "POST result (attempt n)", "sync"),
         ("self", "a", "sanity check: size, input SHA-256"),
         ("m", "a", "p", "MaskVersion proposed (simulated=true); job COMPLETED; audit", "sync"),
         ("m", "a", "k", "200 OK (a late or stale attempt gets 409)", "reply"),
         ("m", "k", "r", "XACK", "async"),
         ("m", "r", "w", "SSE COMPLETED", "async")]
    items = [("node", "lifeline", "Participant"), ("edge", "sync", "Synchronous request"), ("edge", "reply", "Reply"),
             ("edge", "async", "Asynchronous message / event"), ("edge", "data", "Object storage write")]
    return sequence("seq_analysis", "Dynamic view — crack analysis with progress (QAS-1) and first result wins",
                    "Transactional outbox → Redis Streams → worker → internal API → pub/sub → Server-Sent Events.", P, M, 2000, items)


def seq_mapping() -> Diagram:
    P = [("g", "GF decision", "lifeline"), ("rg", "Registration", "lifeline"), ("t", "Twin validation", "lifeline"),
         ("c", "Readiness check\n(modules/twin)", "lifeline"), ("p", "PostgreSQL", "lifeline"), ("w", "Twin worker", "lifeline")]
    M = [("m", "g", "c", "event mask_validated", "async"),
         ("self", "c", "validated twin? GF masks? verified registration?"),
         ("m", "c", "g", "waiting (prerequisites missing)", "reply"),
         ("m", "rg", "c", "registration verified", "async"),
         ("m", "c", "rg", "waiting", "reply"),
         ("m", "t", "c", "twin validated (last prerequisite)", "async"),
         ("m", "c", "p", "INSERT mapping, UNIQUE readiness_key (twin + mask-set hash + registration hash)", "sync"),
         ("m", "c", "w", "one crack_mapping job (idempotency key = readiness_key)", "async"),
         ("m", "t", "c", "manual re-check", "sync"),
         ("m", "c", "t", "already_queued (same key)", "reply"),
         ("m", "w", "c", "outcome: Complete | Complete (empty) | Partial | Failed", "reply"),
         ("note", "w", "Twin geometry hash must be unchanged", 300)]
    return sequence("seq_mapping", "Dynamic view — readiness-triggered 3D crack mapping (any arrival order)",
                    "Mapping starts exactly once, when the twin, the GF-validated masks and a verified registration all exist (ADR-018).", P, M, 1900)


def seq_recovery() -> Diagram:
    P = [("a", "Worker A", "lifeline"), ("b", "Worker B", "lifeline"), ("c", "Core API +\nJob Reaper", "lifeline"),
         ("r", "Redis Streams", "lifeline"), ("d", "Docker engine", "lifeline")]
    M = [("m", "a", "c", "heartbeat (every 5 s)", "sync"),
         ("note", "a", "Process killed (crash)", 220),
         ("m", "d", "a", "restart policy restarts the container", "sync"),
         ("self", "c", "reaper every 10 s: heartbeat older than 20 s?"),
         ("self", "c", "attempt := attempt + 1 (max 3); RETRYING; audit job.retry"),
         ("m", "c", "r", "XACK old message; XADD new message", "async"),
         ("m", "b", "r", "XREADGROUP", "async"),
         ("m", "b", "c", "start (attempt 2) — resumes from checkpoint", "sync"),
         ("m", "b", "c", "result (attempt 2)", "sync"),
         ("self", "c", "COMPLETED (first result wins)"),
         ("note", "a", "A late result from attempt 1 would get 409 stale_attempt and be ignored", 320)]
    return sequence("seq_recovery", "Dynamic view — worker crash and recovery (QAS-2 tactics T1–T5)",
                    "Heartbeat + Job Reaper detect the crash; a bounded retry runs on another worker; the first result wins.", P, M, 1800)


# --------------------------------------------------------------------------- data view (ER)
ENTITY_COLORS = {"core": ("#1F4E79", "#DEEBF7"), "gov": ("#C55A11", "#FBE5D6"), "twin": ("#548235", "#E2F0D9"),
                 "pub": ("#BF9000", "#FFF2CC"), "x": ("#595959", "#EDEDED")}


def data_view() -> Diagram:
    d = Diagram("data_view", "Data view — main entities of the StatueTwin database (PostgreSQL, as built)", 2000, 1460,
                "Crow's-foot style cardinalities on each line. Files live in the S3 object store and are referenced by key + SHA-256.")
    def ent(key, name, fields, x, y, group, w=250):
        stroke, fill = ENTITY_COLORS[group]
        rows = "".join(f"<div style='text-align:left;padding:1px 6px'>{f}</div>" for f in fields)
        label = (f"<div style='background:{stroke};color:#fff;font-weight:bold;padding:4px;width:{w - 2}px;box-sizing:border-box'>{name}</div>{rows}")
        h = 30 + 17 * len(fields)
        return d.node("infra", label, x, y, w, h, size=11,
                      extra=f"fillColor={fill};strokeColor={stroke};verticalAlign=top;spacing=0;arcSize=3;")
    E = {}
    E["art"] = ent("art", "ARTIFACT", ["<b>PK</b> id", "<b>UK</b> accession_number", "title, title_ar, object_type",
                                         "catalog_material, object_date", "data_classification, licence"], 60, 100, "core")
    E["ses"] = ent("ses", "INSPECTION_SESSION", ["<b>PK</b> id", "<b>FK</b> artifact_id", "epoch_no, label",
                                                   "catalog_confirmed, confirmed_by", "status"], 60, 330, "core")
    E["cap"] = ent("cap", "CAPTURE", ["<b>PK</b> id", "<b>FK</b> session_id", "object_key, <b>sha256</b>",
                                       "provenance, licence, uploaded_by", "case_id, recognition", "qc_status, qc"], 60, 560, "core")
    E["mask"] = ent("mask", "MASK_VERSION", ["<b>PK</b> id", "<b>FK</b> capture_id", "version_no, kind (ai | edited)",
                                              "parent_id, object_key, sha256", "status, frozen, simulated"], 400, 560, "gov")
    E["appr"] = ent("appr", "APPROVAL_RECORD", ["<b>PK</b> id", "checkpoint (GF | GC | GR | GP)", "subject_type, subject_id",
                                                 "subject_version, subject_hash", "decision, reason, actor_id"], 740, 330, "gov")
    E["meas"] = ent("meas", "MEASUREMENT", ["<b>PK</b> id", "<b>FK UK</b> mask_version_id", "basis, calibrated = false",
                                             "values (px), method"], 400, 820, "core")
    E["cond"] = ent("cond", "CONDITION_ASSESSMENT", ["<b>PK</b> id", "<b>FK</b> session_id → INSPECTION_SESSION", "severity = Not Assessed", "rubric_version, assessed_by"], 60, 820, "core", w=280)
    E["rep"] = ent("rep", "REPORT", ["<b>PK</b> id", "<b>FK</b> session_id → INSPECTION_SESSION", "requested_by (author)", "current_approved_version_id"], 740, 820, "gov", w=280)
    E["repv"] = ent("repv", "REPORT_VERSION", ["<b>PK</b> id", "<b>FK</b> report_id", "version_no, status, frozen",
                                               "claims, evidence, content_hash", "unsupported_count"], 740, 1040, "gov")
    E["src"] = ent("src", "CORPUS_SOURCE", ["<b>PK</b> id", "<b>UK</b> ref_key", "citation, licence, passage", "verified, verified_by"], 400, 1040, "core")
    E["rst"] = ent("rst", "RESTORATION_CANDIDATE", ["<b>PK</b> id", "capture_id, source_mask_version_id", "source = GF-validated mask",
                                                     "outside_changed_pixels = 0", "status, frozen"], 400, 300, "gov", w=270)
    E["twin"] = ent("twin", "TWIN", ["<b>PK</b> id", "session_id, version_no", "source, geometry_sha256", "status, validation"], 1080, 100, "twin")
    E["reg"] = ent("reg", "REGISTRATION", ["<b>PK</b> id", "twin_id, capture_id", "residual_px ≤ limit_px", "status, verified_by"], 1080, 330, "twin")
    E["map"] = ent("map", "MAPPING", ["<b>PK</b> id", "<b>UK</b> readiness_key", "twin_id, mask_version_ids", "registration_ids",
                                       "outcome, layer_key"], 1080, 560, "twin")
    E["pack"] = ent("pack", "VISITOR_PACK", ["<b>PK</b> id", "session_id, version_no", "report_version_id, twin_id, mapping_id",
                                              "content (+ optional GR-approved", "restoration ref), content_hash", "status (awaiting_prereqs … cancelled), frozen"], 1080, 820, "pub", w=270)
    E["exh"] = ent("exh", "EXHIBIT_PACKAGE", ["<b>PK</b> id", "pack_id", "manifest, manifest_sha256", "signature_b64 (Ed25519)", "transfer_path"], 1080, 1060, "pub", w=270)
    E["job"] = ent("job", "JOB", ["<b>PK</b> id", "<b>UK</b> idempotency_key", "type, stream, status", "attempt ≤ max_attempts (3)",
                                   "heartbeat_at, checkpoint", "worker_id, history"], 1420, 560, "x")
    E["aud"] = ent("aud", "AUDIT_EVENT", ["<b>PK</b> seq", "at, actor_id, actor_roles", "action, outcome", "subject_type, subject_id",
                                           "prev_hash, <b>hash</b>"], 1420, 820, "x")
    E["usr"] = ent("usr", "USER", ["<b>PK</b> id", "<b>UK</b> username", "password_hash (Argon2)", "roles, qualifications",
                                    "failed_logins, locked_until"], 1420, 330, "x")

    E["tsm"] = ent("tsm", "TWIN_SURFACE_MEASUREMENT", ["<b>PK</b> id", "<b>FK UK</b> mapping_id → MAPPING",
                                                      "mapping_outcome, status", "values: length/width mm ± u,", "regions, trace (SIMULATED scale)"],
                   60, 1040, "core", w=300)
    def rel(a, b, pts, card):
        d.edge("uses", E[a], E[b], pts, card, label_pos=0)
    rel("art", "ses", [(185, 215), (185, 330)], "1 → 1..*")
    rel("ses", "cap", [(185, 445), (185, 560)], "1 → 0..*")
    rel("cap", "mask", [(310, 620), (400, 620)], "1 → 0..*")
    rel("mask", "meas", [(525, 675), (525, 820)], "1 → 0..1")
    rel("mask", "rst", [(470, 560), (470, 415)], "validated mask\n1 → 0..*")
    rel("mask", "appr", [(650, 600), (700, 600), (700, 380), (740, 380)], "GF")
    rel("rst", "appr", [(670, 340), (740, 340)], "GR")
    rel("rep", "repv", [(865, 935), (865, 1040)], "1 → 1..*")
    rel("repv", "appr", [(990, 1080), (1030, 1080), (1030, 420), (990, 420)], "GC")
    rel("repv", "src", [(740, 1110), (650, 1110)], "cites")
    rel("twin", "reg", [(1205, 198), (1205, 330)], "1 → 0..*")
    rel("reg", "map", [(1205, 428), (1205, 560)], "verified")
    rel("map", "pack", [(1205, 675), (1205, 820)], "best layer")
    rel("pack", "exh", [(1215, 935), (1215, 1060)], "1 → 0..*")
    rel("pack", "appr", [(1080, 860), (1050, 860), (1050, 450), (990, 450)], "GP")
    d.text("CONDITION_ASSESSMENT and REPORT belong to an INSPECTION_SESSION (foreign key shown in the box). JOB, AUDIT_EVENT and USER are shared services: every module writes jobs and audit events, and every "
           "decision stores the acting user. Those links are not drawn to keep the view readable.",
           1420, 1040, 300, 150, size=12, italic=True, color="#404040")
    d.legend(1760, 100, [("node", "step", "Inspection record (blue)"), ("node", "gate", "Governed entity / decision (orange)"),
                         ("node", "step_ai", "3D documentation twin (green)"), ("node", "step_hyp", "Publication (gold)"),
                         ("node", "infra", "Shared service table (grey)"), ("edge", "uses", "Relationship, labelled with cardinality")], w=220)
    return d


def seq_upload_qc() -> Diagram:
    P = [("f", "Field\nTechnician", "lifeline"), ("w", "Web SPA", "lifeline"), ("a", "Core API\n(Artifacts & Media)", "lifeline"),
         ("s", "Object store", "lifeline"), ("p", "PostgreSQL", "lifeline"), ("k", "Analysis worker\n(QC job)", "lifeline"),
         ("c", "Conservator", "lifeline")]
    M = [("m", "f", "w", "choose photograph + provenance, licence", "sync"),
         ("m", "w", "a", "POST /sessions/{id}/captures (multipart)", "sync"),
         ("self", "a", "check role FT; sniff content (PNG/JPEG/TIFF); size limit"),
         ("self", "a", "SHA-256; same hash in this session → return existing (no 2nd copy)"),
         ("m", "a", "s", "write original once (key derived from SHA-256)", "data"),
         ("m", "a", "p", "INSERT capture + recognition result + QC job + audit (one transaction)", "sync"),
         ("m", "a", "w", "202 capture + quality_job", "reply"),
         ("m", "k", "a", "QC job via Redis Streams → start, heartbeat", "async"),
         ("m", "k", "s", "read original", "data"),
         ("self", "k", "classical checks: blur, exposure, resolution (no AI)"),
         ("m", "k", "a", "result: usable | usable without valid scale | unusable", "sync"),
         ("m", "a", "w", "SSE: QC verdict and reasons", "async"),
         ("note", "f", "unusable → recapture required; analysis is refused (409 qc_failed)", 330),
         ("m", "c", "a", "POST /sessions/{id}/catalog-confirmation (identity, material)", "sync"),
         ("m", "a", "p", "session.catalog_confirmed = true; audit", "sync")]
    items = [("node", "lifeline", "Participant"), ("edge", "sync", "Synchronous request"), ("edge", "reply", "Reply"),
             ("edge", "async", "Asynchronous message / event"), ("edge", "data", "Object storage read / write"), ("node", "note", "Note")]
    return sequence("seq_upload_qc", "Dynamic view — upload a photograph, quality control and catalog confirmation (FR-01, FR-02)",
                    "Replaces Milestone 2 Figure 3. Only Field Technicians upload; catalog confirmation is a workflow step, not a checkpoint.",
                    P, M, 2000, items)


def seq_report_gc() -> Diagram:
    P = [("c", "Conservator\n(author)", "lifeline"), ("a", "Core API\n(Reports)", "lifeline"), ("p", "PostgreSQL", "lifeline"),
         ("k", "Knowledge worker", "lifeline"), ("l", "Lead Conservator\n(not the author)", "lifeline")]
    M = [("m", "c", "a", "POST /sessions/{id}/reports", "sync"),
         ("self", "a", "requires GF-validated masks (else 409 gf_missing)"),
         ("m", "a", "p", "evidence bundle: masks, measurements (px), verified sources; job; audit", "sync"),
         ("m", "a", "k", "report_draft job (Redis Streams)", "async"),
         ("self", "k", "template drafter writes claims, each pointing to evidence"),
         ("m", "k", "a", "draft claims", "sync"),
         ("self", "a", "citation verifier: claim → evidence; else 'examination required'"),
         ("m", "c", "a", "submit version (refused while unsupported claims remain)", "sync"),
         ("m", "l", "a", "GC decision: approve | reject (reason)", "sync"),
         ("self", "a", "separation of duties: author or editor cannot decide (403)"),
         ("m", "a", "p", "approval record + version frozen + audit (one transaction)", "sync"),
         ("m", "a", "l", "200 approved; record_hash", "reply")]
    return sequence("seq_report_gc", "Dynamic view — cited condition report and checkpoint GC (FR-07 to FR-09, QAS-7 design)",
                    "Replaces Milestone 2 Figure 5. pgvector and a local LLM are deferred (ADR-012): drafts come from a template drafter plus a citation verifier.",
                    P, M, 1900)


def export(names: list[str]) -> None:
    exe = os.environ.get("DRAWIO") or shutil.which("draw.io") or r"C:\Program Files\draw.io\draw.io.exe"
    for n in names:
        src = OUT / f"{n}.drawio"
        for fmt, extra in (("png", ["-s", "2", "-b", "16"]), ("svg", ["-b", "16"])):
            subprocess.run([exe, "-x", "-f", fmt, *extra, "-o", str(OUT / f"{n}.{fmt}"), str(src)],
                           check=True, capture_output=True)
        print("exported", n)


BUILDERS = [context, container, component, deployment, governance, seq_analysis, seq_mapping, seq_recovery,
            data_view, seq_upload_qc, seq_report_gc]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-export", action="store_true")
    ap.add_argument("only", nargs="*")
    a = ap.parse_args()
    names = []
    for b in BUILDERS:
        d = b()
        if a.only and d.name not in a.only:
            continue
        (OUT / f"{d.name}.drawio").write_text(d.xml(), encoding="utf-8")
        names.append(d.name)
    if not a.no_export:
        export(names)


if __name__ == "__main__":
    main()
