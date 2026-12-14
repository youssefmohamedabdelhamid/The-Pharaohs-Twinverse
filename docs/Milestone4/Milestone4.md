---
title: "StatueTwin — Milestone 4: Architecture Evaluation"
milestone: "Milestone 4 — Architecture Evaluation (lightweight ATAM)"
date: "12 December 2026 (revised)"
---

# 1. Purpose and method

This document evaluates the final StatueTwin architecture (Milestone 2 design as built and changed in Milestone 3) with a **lightweight ATAM** [1]. It is lightweight because the stakeholders were represented by the five team members acting in their assigned roles; external stakeholders (museum conservators and curators) did not take part, so the priorities below are the team's proposal.

| ATAM step | What we did | Where |
|---|---|---|
| Present business drivers | Milestone 1 goals, constraints BC-1..BC-4, ASR-1..ASR-6 | Section 2 |
| Present the architecture | Modular monolith with asynchronous workers, as built | Section 2, Milestone 3 Section 3 |
| Identify approaches | Tactics T1–T13 (Milestone 3 Section 5) | Section 4 |
| Generate the utility tree | Quality attributes → refinements → scenarios, ranked (Importance, Difficulty) | Section 3 |
| Analyse the top scenarios | Approaches, measured evidence, sensitivity/trade-off points, risks | Section 4 |
| Present results | Sensitivity points, trade-offs, risks, non-risks, risk themes, technical debt | Sections 5–8 |
| Evolution | One change scenario with impact and effort | Section 9 |

**Evidence base.** Unlike a paper evaluation, several scenarios were measured on the running prototype (Milestone 3 Section 6). The measurement environment was a Windows 11 laptop with Docker Desktop (20 logical CPUs, no GPU), used in two memory configurations. **1.9 GB Docker engine (10–11 Dec 2026):** QAS-1 with 5 workers, QAS-8, the first QAS-1 2-worker, QAS-2 and QAS-3 runs, and two 10-worker QAS-1 attempts that ran out of memory. **4 GB Docker engine (11 Dec 2026):** the 10-worker QAS-1 run, and the QAS-1 (2 workers), QAS-2 and QAS-3 runs repeated after the workflow corrections and TD-11 (Milestone 3 Section 6.6). The results reported for QAS-1 (2 workers), QAS-2 and QAS-3 are the repeated 4 GB runs; QAS-1 with 5 workers and QAS-8 are the 1.9 GB runs. The AI stages use **simulated** inference latency, so performance figures describe queueing and overhead, not model speed.

# 2. Business drivers and architecture summary

- **Goal:** help conservators document cracks on historic statues with AI assistance, while every result that leaves the team is approved by a qualified human (BC-3) and restricted material never leaves the host (BC-2, ASR-6).
- **Key constraints:** five-person student team, low-cost single host (TC-4), no cloud runtime (ADR-009), changing AI approaches (ASR-1).
- **Architecture:** one FastAPI Core API with enforced module boundaries (ports and adapters, `wiring.py` as the composition root), worker pools fed by Redis Streams through a transactional outbox, PostgreSQL as the system of record with integrity triggers, an S3 object store, SSE for progress, and an isolated exhibit fed by Ed25519-signed one-way packages. Four governance checkpoints (GF, GC, GR, GP) with separation of duties.

![Container view](../diagrams/c4_container.png){width=100%}

# 3. Utility tree

Ranking: (Importance to stakeholders, Difficulty to achieve) with H/M/L. Scenarios marked ★ are the top-priority scenarios analysed in Section 4.

| Quality attribute | Refinement | Scenario | Rank |
|---|---|---|---|
| **Security / integrity** | Approval integrity | ★ S1 (QAS-3): 50 unauthorised approval or change attempts are all rejected and logged within 1 s; records pass integrity checks | (H, M) |
| | Tamper evidence | S2: an administrator with database access alters an audit row; the chain verification reports the first bad sequence number | (H, M) |
| **Data protection** | Restricted-data egress | ★ S3 (QAS-8): 20 attempts to send restricted data outside are blocked and logged within 1 s | (H, M) |
| **Availability** | Worker failure | ★ S4 (QAS-2): a worker crashes mid-job; detected ≤ 30 s, ≥ 95 % recover ≤ 60 s, no data lost, ≥ 99 % browse success | (H, M) |
| | Exhibit continuity | S5: a tampered or unsigned package arrives; the exhibit keeps showing the last verified package (degraded level) | (M, L) |
| **Performance** | Analysis latency | ★ S6 (QAS-1): 10 concurrent users; result p95 ≤ 8 s, progress ≤ 1 s, long requests ≤ 60 s | (H, H) |
| | Large images | S7: a 4096 × 4096 px upload passes quality control and returns a verdict within the long-request bound | (M, M) |
| **Modifiability** | Swap the analysis model | ★ S8 (QAS-4): replacing the segmentation approach or adding a damage category takes ≤ 2 person-days with all regression tests passing | (H, M) |
| | Swap infrastructure | S9: replace the object store or the queue by changing one adapter and configuration | (M, L) |
| **Trustworthiness** | Unsupported questions | S10 (QAS-7): ≥ 95 % of 30 unsupported questions lead to abstention; all claims cited | (H, H) |
| | Honest outputs | ★ S11: an unknown photograph never receives another statue's results (unsupported input is reported) | (H, L) |
| **Usability** | First-time correction | S12 (QAS-5): ≥ 80 % of 10 first-time conservators correct and submit a mask within 5 min | (H, M) |
| **Testability** | Repeatable evaluation | S13 (QAS-6): evaluation ≤ 30 min, repeat runs match to 3 decimals | (M, M) |
| **Deployability** | One command | S14: `docker compose up --build` from a clean clone gives a healthy stack | (M, L) |

# 4. Analysis of the top scenarios

## 4.1 S1 — Unauthorised approvals (QAS-3)

| | |
|---|---|
| Approaches | Authenticate (Argon2, JWT, lockout); authorise (deny-by-default RBAC in `kernel/security.py`); separation of duties (`require_independent` at GF, GC, GR, GP); append-only approval records and hash-chained audit enforced by PostgreSQL triggers; denials logged including invalid tokens |
| Evidence | 50/50 rejected (40 × 403, 10 × 401), 50/50 logged, max 0.104 s; chain valid over 1,609 events; records unchanged (repeated 11 Dec 2026; previous max 0.090 s) |
| Sensitivity | SP3: the audit write happens in the same transaction as the decision — logging latency and atomicity depend on it |
| Trade-off | TO2: separation of duties needs two qualified people per decision (security vs. operability for a small museum team) |
| Risks | RK4: the JWT secret is a single shared HS256 key in `.env`; RK5: no MFA for approver roles although Milestone 2 asked for it |
| Non-risks | NR1: approval integrity does not depend on the UI; every check is server-side and the database rejects tampering independently |

## 4.2 S3 — Restricted-data egress (QAS-8)

| | |
|---|---|
| Approaches | `backnet` declared `internal: true` (no route out) for data tier and workers; data-policy gate as the only sanctioned outbound path; edge hides `/internal` |
| Evidence | Gate 20/20 blocked and logged (max 0.122 s); 20/20 direct connections from workers failed; controls allowed |
| Sensitivity | SP4: protection of the Core API process relies on code (the gate), because the Core API is also on `frontnet` |
| Trade-off | TO3: an isolated back end means no cloud AI or speech services (BC-2) — safer, but every model must run locally (cost, performance) |
| Risk | RK6: a future feature that calls an external service from the Core API bypasses the network control unless it goes through the gate |
| Non-risk | NR2: workers cannot leak data even if a provider library tries to call home |

## 4.3 S4 — Worker crash (QAS-2)

| | |
|---|---|
| Approaches | Heartbeat every 5 s; Job Reaper (stale after 20 s, every 10 s); bounded retry (3 attempts); first result wins; idempotency keys; restart policy; competing consumers |
| Evidence | Repeated run: 20/20 recovered (max 34.33 s); 19/20 detected within 30 s, **one trial at 30.06 s, so detection is not met as measured** (previous run: 30.18 s); 0 duplicates; 3,138/3,138 browse requests succeeded |
| Sensitivity | SP2: detection time = stale threshold + reaper period (20 + 10 = 30 s worst case) |
| Trade-off | TO1: a shorter stale threshold detects faster but risks retrying slow-but-healthy jobs (duplicate GPU work) |
| Risks | RK2: detection worst case equals the 30 s requirement, no margin, and the re-run exceeded it once; RK3: one Core API replica, so a Core API crash was not covered |
| Non-risks | NR3: duplicate results cannot corrupt records (first result wins, measured 0 duplicates); NR4: originals are immutable and hashed |

## 4.4 S6 — Analysis latency under load (QAS-1)

| | |
|---|---|
| Approaches | Asynchronous processing, queue, worker pool, SSE progress, outbox |
| Evidence | Progress max 0.14–0.81 s (met); long requests completed successfully within 60 s: 20/20 in the first run and 18/18 applicable in the repeated run (met; restoration on an empty validated mask is not applicable); an intermediate run with the old workload had all 20 finish within 60 s but only 16/20 complete successfully (80 %, not met; Milestone 3 Section 6.6); result p95 with the designed 2 workers: **21.21 s** in the repeated run of 11 Dec (4 GB engine, after the workflow corrections and TD-11), 21.23 s in the first run (1.9 GB) (**not met**). Historical sensitivity runs, not repeated because the analysis path did not change: 9.35 s with 5 workers (1.9 GB, not met) and 4.50 s with 10 workers (4 GB, met; on 1.9 GB the host ran out of memory: see RK9) |
| Sensitivity | SP1: result latency is governed by the number of analysis workers relative to concurrent requests (queue wait 17 s → 0.1 s) |
| Trade-off | TO4: more workers = lower latency but more GPU memory on one workstation; TO5: asynchronous design keeps the UI responsive but makes the result path longer (queue + callback) than a synchronous call |
| Risks | RK1: with 2 workers the 8 s target is missed even with simulated 4 s inference; real GPU inference time is unknown (OI-2, R6) |
| Non-risk | NR5: browse and review stay fast under analysis load with 2 and 5 workers (p95 ≤ 0.25 s, 100 % success) because analysis never runs in the API process. With 10 workers they also did on a 4 GB Docker engine (290/290, p95 0.16 s), but not on 1.9 GB (98.0 %, p95 1.01 s): that is RK9, a capacity risk, not an isolation failure |

## 4.5 S8 — Swap the analysis model (QAS-4)

| | |
|---|---|
| Approaches | Provider interfaces (`ICrackSegmenter`, `IRestorer`, `ITwinProvider`, `ICrackMapper`, `IReportDrafter`, `INarrationProvider`), selection by `PROVIDER_*` setting, composition root, import-linter and AST rules |
| Evidence | Structural only: conformance 10/10, contracts 2/2. **No timed change exercise was run**, so QAS-4 is not yet evidenced |
| Sensitivity | SP5: the mask contract (PNG, same size as the photograph, binary) between providers and the core; changing it touches measurement, review, mapping and restoration |
| Risk | RK7: real models need GPU drivers and larger images in the worker container; the image and health checks will change |
| Non-risk | NR6: domain modules cannot import a model library or adapter (enforced by tests), so a model swap cannot leak into business rules |

## 4.6 S11 — Honest outputs for unknown images

| | |
|---|---|
| Approaches | Input recognition by filename **and** SHA-256; non-retryable `UnsupportedInput`; labels on every fixture |
| Evidence | Unit tests (same name/different content, same content/different name, unknown); e2e 238/238 including unsupported and disguised files |
| Non-risk | NR7: a renamed photograph cannot receive another statue's crack map. Twin-surface values (TD-11) are stored with basis `twin_surface`, labelled SIMULATED and traced to their inputs; the residual risk that a reader takes them as real measurements is RK10 |

# 5. Sensitivity points

| ID | Sensitivity point | Parameter | Affects | Evidence |
|---|---|---|---|---|
| SP1 | Analysis worker pool size | replicas of `worker-analysis` | Performance (S6) | p95 21.21 s → 9.35 s → 4.50 s for 2 → 5 → 10 workers |
| SP2 | Heartbeat stale threshold + reaper period | `HEARTBEAT_STALE_SECONDS`, `REAPER_INTERVAL_SECONDS` | Availability (S4) | detection 20.38–30.06 s (repeated), 19.99–30.18 s (first); design worst case 20 + 10 = 30 s |
| SP3 | Audit write inside the decision transaction | transaction scope | Security (S1), performance | logged ≤ 0.104 s; a slow audit insert would slow every approval |
| SP4 | Network placement of the Core API | networks of `core-api` | Data protection (S3) | Core API on two networks; gate is its only egress control |
| SP5 | Mask contract between providers and core | format, size, binarisation | Modifiability (S8), integrity | used by measurement, GF, mapping, restoration |
| SP6 | Mapping tolerance τ | `mapping_error_tau_px` = 1.0 px | Trustworthiness of the twin | case 5 fails at 2.31 px; case 4 partial at 0.92 px |

# 6. Trade-off points

| ID | Trade-off | Attributes in tension | Current choice |
|---|---|---|---|
| TO1 | Stale-heartbeat threshold | Availability (fast detection) vs. performance/cost (false retries of slow jobs) | 20 s stale, 10 s sweep (worst case exactly 30 s; one of 20 trials over in each run: 0.18 s, then 0.06 s) |
| TO2 | Separation of duties at four checkpoints | Security/integrity vs. usability and staffing | Enforced; two qualified people per decision |
| TO3 | Isolated back end, local models only | Data protection vs. performance and cost | Isolated (BC-2) |
| TO4 | Number of workers on one host | Performance vs. memory and cost on one machine (10 workers met the 8 s target with 4 GB but exhausted a 1.9 GB Docker engine) | 2 in the design; must be re-sized after GPU measurement |
| TO5 | Asynchronous jobs with callbacks | Availability/responsiveness vs. latency and complexity | Asynchronous (ADR-001, ADR-003) |
| TO6 | Modular monolith instead of services | Simplicity and transactional integrity vs. independent scaling of modules | Monolith + workers (ADR-001) |

# 7. Risks and non-risks

**Risks** (new IDs continue after the Milestone 2 register R1–R19):

| ID | Risk | From scenario | Likelihood / impact | Mitigation |
|---|---|---|---|---|
| RK1 (R20) | Result latency target missed with the designed 2 workers; GPU time unknown | S6 | H / H | Measure on the GPU workstation; size workers from SP1; consider batching |
| RK2 (R21) | Failure detection has no margin against the 30 s bound; exceeded once in each of the last two runs | S4 | H / M | Stale 15 s + sweep 5 s (worst case 20 s); re-run QAS-2 |
| RK3 (R22) | Single Core API replica and single host | S4 | M / H | Second replica behind Caddy; backups and restore drill (R12) |
| RK4 (R23) | One shared HS256 secret, no rotation | S1 | L / H | Asymmetric keys or OIDC provider (TD-4) |
| RK5 (R24) | No MFA for approver and administrator roles | S1 | M / H | TOTP for GC/GR/GP/admin |
| RK6 (R25) | Core API egress controlled only in code | S3 | L / H | Move outbound calls to a dedicated egress worker on its own network |
| RK7 (R26) | Real models change worker images, memory and health checks | S8 | H / M | Spike one real provider early (TD-1) |
| RK8 (R27) | Domain-event subscribers run synchronously in the publisher's transaction (ADR-020): a failing subscriber rolls back the GC decision or the mapping ingest that published the event | S4, S8 | L / M | Unit and e2e checks per subscriber; move subscribers to the transactional outbox if they grow |
| RK9 (R28) | No memory limits or reservations per container: when the host runs out of memory, the kernel may stop the object store or a Core API process (observed twice on a 1.9 GB Docker engine with 10 workers; none after raising it to 4 GB) | S6, S4 | M / H | `mem_limit`/reservations in Compose, size workers to the host, health-based restart of the object store; repeat QAS-1 on the target host |
| RK10 (R29) | Simulated twin-surface values in mm could be read as real measurements | S11 | M / M | Basis `twin_surface`, SIMULATED label in API, UI and report limitation claim; values enter a report only through a new version that needs GC (TD-11) |

**Non-risks:** NR1 server-side approval integrity with database enforcement; NR2 workers have no route out; NR3 duplicate results cannot corrupt records; NR4 originals immutable and hashed; NR5 browsing unaffected by analysis load; NR6 model code cannot reach domain modules; NR7 unknown photographs never receive fixture results.

**Risk themes.** (1) *Capacity of the single host* (RK1, RK3, RK9, TO4) threatens performance and availability together. (2) *Identity hardening* (RK4, RK5) is the main gap in the otherwise well-evidenced security story. (3) *Unproven AI integration* (RK7, QAS-4/6/7 not measured) is where the prototype's fixtures hide real cost.

# 8. Technical debt and what we would change next

| Priority | ID | Debt | Why it matters | Next step | Effort |
|---|---|---|---|---|---|
| 1 | TD-1 | Fixture providers instead of real models; simulated latency | The prototype's architectural performance (queueing, progress events, recovery, browse latency) is measured (QAS-1, QAS-2); real-model inference time and accuracy remain unverified, and QAS-4 and QAS-6 cannot be evidenced yet | Real `ICrackSegmenter` adapter on the GPU workstation; timed QAS-4 exercise | 5–8 person-days |
| 2 | TD-2 | No schema migrations (`create_all`) | No upgrade path once real data exists | Alembic baseline from the current schema, triggers as migrations | 2 person-days |
| 3 | TD-3 | No retrieval/LLM pipeline (ADR-012); QAS-7 unmeasured | FR-07 trust claims rely on templates | Local embedding model + pgvector + verifier already in place | 6–10 person-days |
| 4 | TD-4 | Built-in auth: shared secret, no MFA, no refresh tokens | RK4, RK5 | OIDC (e.g. Keycloak) or TOTP + asymmetric JWT | 3–4 person-days |
| 5 | TD-5 | Detection margin (SP2); detection exceeded 30 s once in each of the last two runs | RK2 | Tune to 15 s/5 s, re-run QAS-2 | 0.5 person-day |
| 6 | TD-6 | One Core API replica; no backups | RK3, R12 | Second replica, `pg_dump` schedule, restore drill | 2–3 person-days |
| 7 | TD-7 | Measurements uncalibrated (pixels) | Conservators need millimetres | Calibration-target detection in B01 | 3 person-days |
| 8 | TD-8 | SeaweedFS and other images pinned by tag only | Supply-chain reproducibility | Pin by digest, record SBOM | 0.5 person-day |
| 9 | TD-9 | Load test uses a Python script, not k6/JMeter | Comparability with course tools | Port QAS-1 to k6 | 1 person-day |
| 10 | TD-10 | No container memory limits or reservations | RK9 | Add limits and reservations; document host sizing | 0.5 person-day |
| 11 | TD-11 | **Resolved for the prototype (11 Dec 2026).** Was: twin-surface record held crack-face counts only. Now: deterministic twin-surface length and width in mm with standard uncertainty, per region, Partial limited to the mapped part, traced to twin, layer and GF masks (M3 Section 10.3). Remaining: the scale is a simulated fixture (catalog height ÷ statue height in the photograph) on a 2.5D proxy | Values show the data flow and record structure, not real surface geometry (RK10) | Metric twin from a calibrated scan; geodesic length on the crack layer; replace the fixture scale without changing the subscriber | 3 person-days |

# 9. Evolution scenario

**Scenario E1: "Five partner museums join: the user base grows tenfold (100 concurrent conservators instead of 10) and the real crack-segmentation model replaces the fixture provider."**

## 9.1 How the architecture accommodates it

| Element | Impact | Change |
|---|---|---|
| Worker pools (analysis) | High | Scale replicas from SP1 measurements; move to a second GPU host; Redis Streams consumer groups already support competing consumers across hosts. Deployment: Compose runs on one host, so two hosts need Docker Swarm or k3s, secrets distributed to both hosts and one restart policy per service |
| `ICrackSegmenter` provider | Medium | New adapter wrapping the trained model; select with `PROVIDER_SEGMENTATION=model`; fixture adapter stays for tests (ADR-013) |
| Core API | Medium | Run 2–3 stateless replicas behind Caddy (JWT is stateless; SSE uses Redis pub/sub, so any replica can stream) |
| PostgreSQL | Medium | Connection pooling (PgBouncer); add `museum_id` to artifacts and row-level filtering; migrations needed (TD-2) |
| Auth & Access | Medium | Museum as a tenant claim in the token; roles per museum; OIDC per partner (TD-4) |
| Object store | Low | Bucket per museum or prefix; SeaweedFS scales by volume servers |
| Governance checkpoints | Low | Unchanged; reviewers drawn from the same museum (separation of duties already enforced) |
| Exhibit publishing | Low | One signing key per museum; exhibit pins its museum's key |
| Network/data protection | Medium | Today restricted data never leaves one host. With a second GPU host, photographs and masks travel between hosts, so the `backnet` boundary must become a private inter-host network (dedicated LAN or VPN, no internet route) with TLS for Redis, PostgreSQL and the object store; the egress data-policy gate and the internal-network rule must hold on both hosts, and QAS-8 must be re-run across hosts. Restricted data stays inside the museum's private network, never in a cloud service (BC-2) |

What does **not** change: module boundaries, ports, the outbox/queue pattern, the audit chain and the checkpoint state machine. This is the benefit of TO6 being taken in favour of a modular monolith with externalised workers: the parts that must scale (workers) already scale independently.

## 9.2 Effort estimate

| Work item | Person-days |
|---|---|
| Real segmentation provider + GPU worker image + health checks | 6 |
| Multi-tenant data model (`museum_id`), migrations, row filtering, tests | 5 |
| OIDC per museum, tenant claim, admin UI | 4 |
| Core API replicas, PgBouncer, Caddy load balancing | 2 |
| Second GPU host: Compose → Docker Swarm or k3s; private inter-host network with TLS for Redis, PostgreSQL and the object store; egress rules on both hosts | 5 |
| Re-run QAS-1 (100 users, k6), QAS-2, QAS-3, QAS-8 and add a tenant-isolation test | 4 |
| Documentation, ADRs, contingency (≈ 15 %) | 4 |
| **Total** | **≈ 30 person-days** (about 6 calendar weeks for two members, or 3 weeks for the full team of five working part-time) |

Assumptions: a GPU host is available on the museum's private network; the trained model exists and exports to a format loadable in the worker; partner museums accept the same governance roles. The estimate is the team's judgement, not a measured value.

# 10. Conclusion

The architecture meets its security and data-protection scenarios with measured evidence, recovers from every injected worker crash without losing data, and its structure resists erosion through automated rules. Its main weakness is **capacity and timing on a single host**: the designed worker count misses the 8 s result target, ten workers meet it only when the host has enough memory for them (RK9), and failure detection has no margin, so one of 20 trials exceeded the 30 s bound in each of the last two runs (RK2). The twin-surface measurement (TD-11) is now part of the prototype, with simulated values clearly labelled (RK10). The cheapest fixes are tactic parameters and container limits (TD-5, TD-10, about one person-day together); the larger priorities are real model integration (TD-1), migrations (TD-2) and identity hardening (TD-4).

# Team and contributions

!include ../_team/M4.md

# References


[1] R. Kazman, M. Klein, and P. Clements, "ATAM: Method for Architecture Evaluation," CMU/SEI-2000-TR-004, Software Engineering Institute, 2000.

[2] L. Bass, P. Clements, and R. Kazman, *Software Architecture in Practice*, 4th ed. Addison-Wesley, 2021.

[3] M. Richards and N. Ford, *Fundamentals of Software Architecture*, 2nd ed. O'Reilly, 2025.

[4] Team The Pharaohs, *StatueTwin Milestone 3: Architectural Prototype*, CSE4203, Dec 2026.
