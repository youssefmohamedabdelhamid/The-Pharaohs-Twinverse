---
title: "StatueTwin — Milestone 3: Architectural Prototype"
milestone: "Milestone 3 — Architectural Prototype"
date: "12 December 2026 (revised)"
---

# 1. Introduction and scope

StatueTwin is the conservation-documentation platform designed in Milestones 1 and 2: a field technician uploads statue photographs, the system checks their quality and proposes crack masks, trained reviewers validate them, measurements and a cited condition report follow, a 3D documentation twin carries the cracks as a separate layer, a restoration hypothesis can be proposed, and approved content is published to an offline exhibit.

This milestone delivers a **runnable architectural prototype** of that design. It implements the real service and module boundaries, the communication mechanisms (REST, Server-Sent Events, Redis Streams, a signed one-way package), the governance checkpoints and the tactics chosen for the top quality attributes, and it measures four quality-attribute scenarios.

> **What the prototype is not.** No AI model was trained, downloaded or run. Stages B02–B10 return *prototype fixtures*, prepared in advance and labelled as such, and only for the six demo photographs, which are recognised by filename **and** SHA-256. No photogrammetry, image registration or crack projection is computed; mapping outcomes are scripted fixture values. No hologram hardware is integrated; the exhibit is a screen simulation. Inference time is simulated (4 s per segmentation).

| Item | Value |
|---|---|
| Single command | `docker compose up --build` |
| Web application | http://localhost:8080 |
| Exhibit screen simulation | http://localhost:8090 |
| Version | 0.3.0-m3 |
| Containers | 10 (web, core-api, worker-analysis ×2, worker-twin, worker-knowledge, postgres, redis, objectstore, exhibit) |
| Automated tests | 49 pytest tests (31 unit, 10 architecture, 8 integration) + 2 import-linter contracts + 238 end-to-end checks, all passing on 11 Dec 2026 (re-run after the twin-surface measurement, TD-11) |

# 2. Running the prototype

```bash
cp .env.example .env     # optional; defaults are for a local demo only
docker compose up --build
```

The first start creates the schema and its integrity triggers, the object-store bucket, the Ed25519 publishing key and the demo data. Every service has a health check; `core-api` waits for PostgreSQL, Redis and the object store, and workers and the web server wait for a healthy `core-api`. From empty volumes, all ten containers reported healthy 24 s after `docker compose up -d` on the test host (images already built).

**Demo accounts** (fictional; password `StatueTwin-Demo-2026` for all):

| Account | Role | Checkpoint rights |
|---|---|---|
| ft.demo | Field Technician | Upload only (OI-9) |
| co.demo, co2.demo | Conservator, trusted reviewer | GF on someone else's mask |
| lc.demo, lc2.demo | Lead Conservator, professional conservator | GC, GR, twin validation |
| mc.demo, mc2.demo | Museum Curator | GP, package build |
| re.demo | Researcher | Read only |
| ml.demo | ML Engineer | Model registry |
| admin.demo | Administrator | Users, audit verification, system status |

Two accounts exist for each approving role because nobody may approve their own work (Section 5, ADR-010).

# 3. Prototype architecture

The prototype follows ADR-001: a **modular monolith with asynchronous workers**.

![C4 container view of the prototype](../diagrams/c4_container.png){width=100%}

![Core API component view (ports and adapters)](../diagrams/c4_component_core.png){width=100%}

![Deployment view: Docker networks and volumes](../diagrams/deployment.png){width=95%}

**Communication mechanisms actually used**

| From → to | Mechanism | Why |
|---|---|---|
| Browser → web → core-api | HTTPS-ready REST/JSON through Caddy, RFC 9457 problem+json errors | Public API `/api/v1`; `/internal` is answered 404 at the edge |
| core-api → browser | Server-Sent Events (`/jobs/{id}/events`) | Progress within 1 s (QAS-1) |
| core-api → workers | Transactional outbox → Redis Streams (`jobs.analysis`, `jobs.twin`, `jobs.knowledge`), consumer group `workers` | A job is enqueued only if its database transaction commits |
| workers → core-api | Internal REST with a service token: start, heartbeat, progress, result | Workers never touch the database (rule R4) |
| workers ↔ object store | S3 API | Images and masks stay out of the queue |
| core-api → exhibit | Ed25519-signed package on a one-way volume | The exhibit has no network path to the core (ADR-007) |

**Networks.** `backnet` is declared `internal: true`: PostgreSQL, Redis, the object store and all workers sit on it and have no route to the internet. `frontnet` holds the web server and the core API. `exhibitnet` holds only the exhibit. The core API is the only container on two networks.

# 4. End-to-end use cases implemented

The prototype implements every Milestone 1 **Must** story that its scope allows, end to end through the user interface and the API:

| Use case | Milestone 1 | What runs | Evidence |
|---|---|---|---|
| UC-1 Upload a photograph with provenance and licence | FR-01 (Must) | Content sniffing (not the extension), SHA-256, immutable original, automatic quality check job (B01) | Fig. 4.1, 4.2 |
| UC-2 Confirm artifact type and material | FR-02 (Must) | Catalog confirmation as a workflow step per inspection session | Fig. 4.2 |
| UC-3 Request crack detection and follow progress | FR-03 (Must) | Analysis job through the outbox and queue, SSE progress, fixture provider (B02) | Fig. 4.3, 4.9 |
| UC-4 Correct and approve the crack mask | FR-04 (Must) | Brush and eraser editor, new immutable mask version, **GF** by an independent reviewer (B03) | Fig. 4.4, 4.5 |
| UC-5 View measurements | FR-05 (Should) | Length, width, area and affected share from the GF-validated mask, in pixels and marked NOT CALIBRATED (B04) | Fig. 4.6 |
| UC-6 Draft a cited condition report and approve it | FR-07, FR-08, FR-09 (Must) | Template drafter with a citation verifier, PDF report, **GC** by a Lead Conservator who is not the author (B07) | Fig. 4.8 |
| UC-7 Manage users and audit | FR-10 (Must) | User list, enable/disable, hash-chained audit trail with verification | Fig. 4.10 |
| UC-8 3D twin and crack mapping | FR-14 (Could) | Prepared twin import (B05), readiness-triggered mapping with four outcomes (B06) | Fig. 4.7 |
| UC-9 Restoration hypothesis | FR-13 (Could) | Candidate inside the GF-validated mask, HYPOTHESIS overlay, 0 pixels changed outside the mask, **GR** (B08) | Fig. 4.11 |
| UC-10 Publish to the exhibit | FR-15 (Won't, this release; exhibit path simulated only) | Visitor pack (optionally with a GR-approved restoration hypothesis, labelled HYPOTHESIS), **GP**, signed package, offline exhibit with answer bank and refusal (B09–B10) | Fig. 4.12, 4.13 |

**FR-15 scope.** Milestone 1 classifies FR-15 (interactive, voice-enabled visitor experience with hologram or AR) as **Won't (this release)**, and this classification is unchanged. The prototype implements only the governed publication path that the future feature depends on (visitor pack, checkpoint GP, signed one-way package) and a screen simulation of the exhibit with prepared narration and an approved answer bank. Hologram or AR display, live speech, and free question answering remain future work.

## 4.1 Demonstration dataset and unsupported images

`demo_assets/manifest.json` lists six cases (CC0 photographs from The Metropolitan Museum of Art Open Access program) with every B01–B10 stage output. All outputs are labelled "PROTOTYPE FIXTURE".

| Case | Artifact | B01 quality | B02/B03 review path | B04 length (px) | B06 mapping | B08 outside-mask change | B09/B10 |
|---|---|---|---|---|---|---|---|
| 1 | Large Seated Statue of Hatshepsut | usable, no valid scale | AI mask accepted unedited | 459.88 | Complete | 0 px | published |
| 2 | Statue of a Seated Man in a Cloak | usable, no valid scale | edited by Conservator A, GF by Conservator B | 375.42 | Complete | 0 px | published, with the GR-approved restoration hypothesis (optional B8 → B9 input) |
| 3 | Seated Statue of King Menkaure | usable, no valid scale | edited to an empty mask, GF accepted | 0 | Complete (empty layer) | not applicable (empty validated mask) | published |
| 4 | Large Kneeling Statue of Hatshepsut (classified *restricted*) | usable, no valid scale | AI mask accepted unedited | 331.52 | Partial (error 0.92 px) | 0 px | published |
| 5 | Mentuhotep II in the Jubilee Garment | usable, no valid scale | AI mask accepted unedited | — | **Failed**: registration verified at 0.64 px, projection error 2.31 px > τ = 1.0 px | 0 px | **pending**: request waits for a suitable crack layer; cancelled in the demo |
| 6 | Recumbent Lion | **unusable**: 520×314 px, sharpness 1.85 | stopped at B01, recapture required | — | — | — | — |

**Unsupported images are handled, not faked.** Any other photograph is stored and quality-checked, but the analysis job ends with a non-retryable *unsupported input* result and the user sees, for example: *"The filename '3.png' matches demonstration case 3, but the image content (SHA-256) does not. This prototype only analyses the prepared demonstration dataset; the production inference provider is not yet integrated."* A file that is not an image but has a `.png` name is rejected by content sniffing. Both behaviours are checked by the end-to-end run.

## 4.2 Screenshots of the running system

All screenshots were captured on 12 December 2026 (after the optional restoration input to the visitor pack and the final audit) from the running stack by `tools/screenshots/capture.mjs` (Playwright) after a clean start and the end-to-end run.

![4.1 Quality check rejects case 6 (recapture required)](../screenshots/05_qc_rejected_case6.png){width=100%}

![4.2 Session photographs, quality verdict and catalog confirmation](../screenshots/06_session_photos_qc.png){width=100%}

![4.3 Simulated AI mask proposal waiting for GF](../screenshots/07_ai_mask_proposal_simulated.png){width=100%}

![4.4 Mask editor with brush and eraser](../screenshots/08_mask_editor_brush_eraser.png){width=100%}

![4.5 Mask versions: AI proposal and the edited version validated at GF by another reviewer](../screenshots/09_mask_versions_gf_validated.png){width=100%}

![4.6 Image-plane measurements from the GF-validated mask, NOT CALIBRATED](../screenshots/10_measurements_not_calibrated.png){width=100%}

![4.7 Twin with the crack layer (Complete); see Appendix B for Partial and Failed](../screenshots/12_twin_mapping_complete_3d.png){width=100%}

![4.8 Condition report approved at GC with per-claim citations](../screenshots/15_condition_report_gc_approved.png){width=100%}

![4.9 Jobs, attempts and progress](../screenshots/18_jobs_progress_attempts.png){width=100%}

![4.10 Audit trail with hash-chain verification](../screenshots/19_audit_trail_hash_chain.png){width=100%}

![4.11 Restoration hypothesis inside the GF-validated mask, with the GR decision](../screenshots/16_restoration_hypothesis_gr.png){width=100%}

![4.12 Visitor pack with the optional GR-approved restoration hypothesis, approved at GP; signed package built](../screenshots/17_publication_gp_signed_package.png){width=100%}

![4.13 Offline exhibit screen simulation answering from the approved answer bank](../screenshots/23_exhibit_answer_bank.png){width=100%}

# 5. Architectural tactics implemented

| # | Tactic (Bass et al. catalogue) | Quality attribute | Where in the code | Verified by |
|---|---|---|---|---|
| T1 | Introduce concurrency; message queue for decoupling (Redis Streams, competing consumers) | Performance, availability | `kernel/events.py` outbox, `adapters/redis_bus.py`, `workers/runtime.py` | QAS-1, QAS-2 |
| T2 | Heartbeat + Monitor (Job Reaper: heartbeat 5 s, stale after 20 s, sweep every 10 s) | Availability | `modules/jobs/api.py`, `workers/runtime.py` | QAS-2 |
| T3 | Retry with a bound (max 3 attempts) and **first result wins** (stale attempts get 409) | Availability, integrity | `modules/jobs/router.py` internal API | QAS-2, integration test |
| T4 | Idempotency keys on job creation; readiness key for mapping | Availability, integrity | analysis, restoration and twin routers | QAS-2 (no duplicate results) |
| T5 | Restart policy (`unless-stopped`) and health checks | Availability | `docker-compose.yml` | QAS-2 (20/20 containers restarted) |
| T6 | Authenticate actors (Argon2, JWT), lockout after 5 failures | Security | `modules/auth/` | integration test, QAS-3 |
| T7 | Authorize actors: role-based access control, deny by default | Security | `kernel/security.py`, `modules/auth/api.py` | unit RBAC matrix, QAS-3 |
| T8 | Separation of duties at GF, GC, GR, GP | Security, integrity | `require_independent` in review, reports, restoration, publication | QAS-3 |
| T9 | Immutable originals and frozen versions enforced by database triggers | Integrity | `db.py` triggers | integration test |
| T10 | Hash-chained, append-only audit; denials logged | Security (non-repudiation) | `modules/audit/` | QAS-3, e2e |
| T11 | Limit exposure: internal network, edge blocks `/internal`, egress data-policy gate | Data protection | compose networks, Caddyfile, `modules/admin/router.py` | QAS-8 |
| T12 | Encapsulate / use an intermediary: provider ports with fixture adapters | Modifiability | `workers/providers/`, `ports/`, `wiring.py` | unit tests, conformance |
| T13 | Signed one-way package, key pinning, last good package, degradation levels L0–L3 | Availability, integrity of the exhibit | `publication/router.py`, `exhibit/server.py` | unit tests, e2e |

# 6. Quality-attribute evidence

Four scenarios were measured with scripts in `experiments/`; raw data are in each `results/` folder and the charts in `experiments/charts/`. **Thresholds are the Milestone 2 values and were not changed.** **Re-run on 10–11 Dec 2026 after the case-2 replacement**, on a fresh database; QAS-1 (2 workers), QAS-2 and QAS-3 were **repeated on 11 Dec 2026 after the workflow corrections and the twin-surface measurement** (Section 6.6), with the Docker engine at 4 GB. Test host: Windows 11 laptop (20 logical CPUs, 16 GB RAM) with Docker Desktop, Docker Engine 29.10.1 and Compose 5.8.1; **CPU only**. The Docker engine ran in two memory configurations: **1.9 GB** (10–11 Dec) for the first QAS-1 2-worker run, the 5-worker run, the two 10-worker attempts that ran out of memory, the first QAS-2 and QAS-3 runs and QAS-8; **4 GB** (11 Dec) for the 10-worker QAS-1 run and for the QAS-1 (2 workers), QAS-2 and QAS-3 runs repeated after the workflow corrections (Section 6.6). Each table states which configuration a result comes from. (The first run, before the revision, used a 4-vCPU cloud container; its numbers are replaced, not mixed with these.) AI latency is simulated (4 s per segmentation), so the numbers describe the architecture's overhead, queueing and recovery, not model inference speed.

| Scenario | Response measure (M2) | Result | Verdict |
|---|---|---|---|
| QAS-1 Performance (2 analysis workers, as designed) | result p95 ≤ 8 s | 21.21 s | **Not met** |
| | first progress ≤ 1 s | p95 0.11 s, max 0.14 s | Met |
| | ≥ 95 % of long requests ≤ 60 s | 18/18 applicable (100 %) | Met |
| QAS-2 Availability (20 worker crashes) | detection ≤ 30 s | 19/20 within 30 s; max 30.06 s, mean 28.18 s | **Not met** (one trial 0.06 s over) |
| | ≥ 95 % recover ≤ 60 s | 20/20, max 34.33 s | Met |
| | no uploads/annotations lost | original SHA-256 intact, 20/20 AI versions, 0 duplicates, audit chain valid | Met |
| | ≥ 99 % browse/review succeed | 3,138/3,138 (100 %) | Met |
| QAS-3 Security (50 unauthorised attempts) | all rejected and logged ≤ 1 s; integrity | 50/50 rejected, 50/50 logged, max 0.104 s, chain valid over 1,609 events | Met |
| QAS-8 Data protection (20 egress attempts) | all blocked and logged ≤ 1 s | gate 20/20 blocked and logged (max 0.122 s); network 20/20 blocked | Met |

## 6.1 QAS-1 Performance

**Method.** `experiments/qas1_performance/run.py`: 10 concurrent virtual users (Python threads with httpx; no k6 was installed) each prepare a session, then request crack analysis in 3 rounds (30 jobs), following progress over SSE. In parallel the script sends 20 long requests (report drafts and restoration candidates) and continuous browse/review requests, and uploads 4096 × 4096 px images to time quality control. Result time = request sent → job COMPLETED.

**Results.**

| Configuration | Result p50 | Result p95 | First SSE event max | Queue wait p95 | Long ≤ 60 s | Browse success | Browse p95 | 4096² QC p95 |
|---|---|---|---|---|---|---|---|---|
| 2 analysis workers (designed), repeated 11 Dec 2026 | 20.92 s | **21.21 s** | 0.14 s | 17.00 s | 18/18 (2 not applicable) | 704/704 | 0.137 s | 5.17 s |
| 2 analysis workers, first run (1.9 GB engine) | 21.05 s | 21.23 s | 0.81 s | 17.03 s | 20/20 | 755/755 | 0.116 s | 5.24 s |
| 5 analysis workers | 8.61 s | **9.35 s** | 0.17 s | 4.94 s | 20/20 | 379/379 | 0.247 s | 2.99 s |
| 10 analysis workers (4 GB Docker engine) | 4.31 s | **4.50 s** | 0.13 s | 0.11 s | 20/20 | 290/290 | 0.157 s | 1.81 s |
| 10 analysis workers, 1.9 GB engine (attempts 1–2) | not used: host out of memory (see below) | | | | | | | |

![QAS-1 result time by worker count](../../experiments/charts/qas1_result_time_by_workers.png){width=85%}

![QAS-1 sensitivity: worker pool size](../../experiments/charts/qas1_sensitivity_workers.png){width=75%}

![QAS-1 first progress event and browse latency (2 workers, repeated run)](../../experiments/charts/qas1_first_event_and_browse.png){width=85%}

**Memory limit of the test host.** Docker Desktop gave the Docker engine 1.9 GB of memory. In the first 10-worker attempt the kernel's out-of-memory killer stopped the object store (SeaweedFS) while 4096 px images were being processed; 25 of 30 analysis jobs failed after three attempts because the object store could not be reached. That run is kept as evidence (`results/scaled_10_analysis_workers_attempt1_host_oom/`) and is not used as a performance result. In the second attempt all 30 jobs completed, but the out-of-memory killer stopped one Core API process (uvicorn started a new one) and 6 of 306 background browse requests failed. After the Docker engine's memory was raised to 4 GB, the 10-worker run was repeated once: all 30 jobs completed, no process was stopped and all 290 browse requests succeeded. That run is the one in the table; both 1.9 GB attempts are kept. These are findings about capacity, not about the tactics: they are recorded as risk RK9 in Milestone 4.

**Interpretation.** The progress measure and the long-request measure are met. The 8 s result measure is **not met with the designed two workers**: ten users submitting at once queue for about 17 s before a worker is free, and the service time itself is the simulated 4 s. Five workers still miss it (9.35 s); ten workers meet it (4.50 s), but only with enough memory for ten worker processes. The worker pool size is therefore a sensitivity point and, on one host, a trade-off with memory (Milestone 4). The result is reported as a fail; the threshold was not relaxed. On the GPU workstation the service time will be the real inference time (risk R6), so the measurement must be repeated there.

## 6.2 QAS-2 Availability

**Method.** `experiments/qas2_recovery/run.py`: 20 trials. Each trial starts an analysis job, waits until a worker reports RUNNING, waits a random 0.5–2.5 s, then crashes that worker with SIGKILL on its host process (a real crash; `docker kill` was not used because it is treated as a manual stop and bypasses the restart policy). Detection = kill → Job Reaper marks the attempt RETRYING; recovery = kill → job COMPLETED. A background client issues browse/review requests every 0.2 s throughout.

**Results (repeated 11 Dec 2026).** All 20 crashes were detected (20.38–30.06 s, mean 28.18 s, p95 29.96 s) and all 20 jobs completed on attempt 2 (24.62–34.33 s, mean 32.46 s). Every killed container was restarted by Docker. After the trials the capture had exactly 20 AI mask versions (no duplicate results), the original's SHA-256 matched, and the audit chain verified. 3,138 of 3,138 browse/review requests succeeded. The first run (10 Dec, 1.9 GB engine) gave 19.99–30.18 s detection and 24.21–34.44 s recovery; it is kept in `results/before_td11/`.

On Docker Desktop the worker's process lives inside Docker's Linux VM, so the script sends SIGKILL from a short-lived helper container that shares the VM's process namespace. The clock starts **before** the helper starts; the helper takes about 0.3 s in total (measured five times: 0.31–0.34 s), so every detection time includes up to 0.3 s of helper start-up. The verdict is nevertheless taken from the numbers as measured.

![QAS-2 detection and recovery per trial](../../experiments/charts/qas2_detection_recovery.png){width=90%}

**Interpretation.** Recovery, data safety and browse availability are met; **detection is not met as measured**: in both runs one trial exceeded the 30 s bound (30.18 s, then 30.06 s). The cause is in the design, not in the host: the stale threshold (20 s) plus the reaper period (10 s) gives a worst case of 30 s **exactly**, so any measurement overhead pushes some trials over. In the first run (cloud host) the maximum was 29.89 s, also with no margin; 14 of 20 trials in this run landed between 28.8 and 30.2 s. The threshold was not changed. The fix is a tactic parameter, not the QAS: a stale threshold of 15 s (three missed heartbeats) or a 5 s sweep gives a worst case of 25 s. It is recorded as sensitivity point SP2, risk RK2 and the first improvement in Milestone 4; it was not applied in this revision so that the reported run matches the submitted design. Milestone 2 also proposed two Core API replicas; the prototype runs one, so a crash of the Core API itself was not tested.

## 6.3 QAS-3 Security and integrity

**Method.** `experiments/qas3_security/run.py` prepares records waiting at each checkpoint, then sends 10 attempt types × 5 rounds = 50 attempts: wrong role at GF, GC (two roles) and GR; self-approval at GF, GC, GR and GP (separation of duties); no credentials; and a forged JWT signed with a guessed key. Logging time = server timestamp of the denied audit event − client send time (same host clock).

**Results (repeated 11 Dec 2026).** 50/50 rejected (40 × 403, 10 × 401) and 50/50 logged, p95 0.055 s, max 0.104 s. Afterwards the report was still pending, the restoration candidate still a candidate, the edited mask still submitted, the number of GF decisions unchanged, and the audit chain valid over 1,609 events. (First run: p95 0.044 s, max 0.090 s, 1,148 events.)

![QAS-3 attempts and logging latency](../../experiments/charts/qas3_unauthorised_attempts.png){width=95%}

**Interpretation.** Met. During preparation of this experiment we found that unauthenticated attempts were **not** being audited; `_reject()` in `modules/auth/api.py` was added so that rejected credentials on any write are logged. This is the kind of defect risk R10 anticipated.

## 6.4 QAS-8 Data protection

**Method.** `experiments/qas8_egress/run.py`. Part A: 20 requests to send the *restricted* case-4 artifact to 10 external destinations through the data-policy gate (the only sanctioned outbound path). Part B: 20 direct outbound TCP connection attempts from inside the worker containers on `backnet`. Control: an internal destination and a public artifact are allowed, so the gate is not "deny everything".

**Results.** Part A: 20/20 answered 403 `egress_blocked` and audited within 0.122 s (p95 0.045 s). Part B: 20/20 failed (no DNS resolution and no route on the internal network). Controls: both 200.

![QAS-8 egress attempts](../../experiments/charts/qas8_egress.png){width=90%}

**Interpretation.** Met for the gate and for the workers. Limitation: the Core API also sits on `frontnet`, so for the Core API process itself the gate in code, not the network, is the control.

## 6.5 Scenarios not measured in this milestone

QAS-4 (modifiability) is supported by the provider ports but no timed change exercise was run. QAS-5 (usability) needs ten first-time conservators. QAS-6 (testability) needs the Evaluation Runner, which is not built. QAS-7 (trustworthiness) needs a real retrieval and LLM pipeline (ADR-012). These are stated as open work, not as results.


## 6.6 Repeated experiments after the workflow corrections and TD-11

The workflow corrections (Section 10.2) and the twin-surface measurement (Section 10.3) changed the review, restoration, mapping, measurement, report and publication paths. Each scenario was checked against these changes; the affected ones were repeated on 11 Dec 2026 with the same scripts, thresholds, users, rounds and trials, on the same laptop. The Docker engine had 4 GB of memory (the first QAS-1 2-worker, QAS-2 and QAS-3 runs used 1.9 GB).

| Scenario and measure | Threshold (unchanged) | Previous result | New result | Verdict | Explanation of the difference |
|---|---|---|---|---|---|
| QAS-1 result p95, 2 workers | ≤ 8 s | 21.23 s | 21.21 s | **Not met** | Unchanged: the queue wait for two workers dominates; the analysis path did not change |
| QAS-1 first progress | ≤ 1 s | max 0.81 s | max 0.14 s | Met | Run-to-run variation; both far below the bound |
| QAS-1 long requests ≤ 60 s | ≥ 95 % completed successfully within 60 s | First run (10 Dec): 20/20 completed within 60 s (max 17.7 s). Old workload after the corrections (11 Dec): all 20 reached a final state within 60 s (max 17.6 s), but only 16 completed successfully; 4 restoration jobs failed, so 16/20 (80 %), **not met** | 18/18 applicable completed successfully within 60 s (max 17.7 s); 2 not applicable | Met | The measure (unchanged, as scripted since the first run) counts a request only if it completes successfully within 60 s, so timing alone (20/20 within 60 s) does not meet it. The old workload validated every AI proposal unedited at GF, which the fixtures do not cover for cases 2 and 3 (note below). The corrected workload follows each case's review scenario. All three runs are kept in `results/` |
| QAS-1 browse during load | ≥ 99 % | 755/755 | 704/704 | Met | — |
| QAS-2 detection | ≤ 30 s | 19/20, max 30.18 s | 19/20, max 30.06 s | **Not met** | Same design worst case (20 s + 10 s); one trial again just over the bound |
| QAS-2 recovery | ≥ 95 % ≤ 60 s | 20/20, max 34.44 s | 20/20, max 34.33 s | Met | — |
| QAS-2 no data lost | none lost | met | met (20/20 versions, 0 duplicates, chain valid) | Met | — |
| QAS-2 browse | ≥ 99 % | 3,136/3,136 | 3,138/3,138 | Met | — |
| QAS-3 rejected and logged | 50/50 ≤ 1 s | max 0.090 s | max 0.104 s | Met | Longer audit chain (1,609 events) after more test runs |
| QAS-8 egress | 20/20 blocked ≤ 1 s | met | not repeated | Met (retained) | The data-policy gate, networks and Compose file did not change; the run of 10–11 Dec still applies |
| Architecture conformance | rules R1–R8, 2 contracts | 10/10, 2 kept | 10/10, 2 kept | Met | The measurement module reads review and twin models only through their public API and models (R2) |
| Data integrity (e2e) | all checks | 205/205 | 222/222 (238/238 on 12 Dec) | Met | 17 new checks for the twin-surface record, its traceability and the refreshed report version; 16 more on 12 Dec for the optional restoration input to the visitor pack (authorisation, separation of duties, audit, GP, package contents, no report evidence, twin unchanged) |

**Why restoration requests were rejected or failed.** An unedited AI mask is a valid restoration source once an independent reviewer has validated it at GF (cases 1, 4 and 5 do exactly that). The restoration rules distinguish three situations:

- *Unvalidated mask* (no GF decision yet): the API refuses the request (409 `gf_missing`). This did not occur in either run.
- *Mask that differs from the case-specific review*: the restoration fixture holds one prepared candidate per case, made for that case's prepared GF-validated mask, and the prototype has no live inpainting model. For case 2 the prepared review edits the mask before GF, so a request on the unedited-but-validated AI proposal is accepted by the API, but the worker job fails as unsupported input (2 failures in the previous workload). This is a fixture limitation, not a governance refusal.
- *Empty validated mask*: there is no damage region to restore. The API refuses the request (409 `empty_mask`); with the previous workload, which validated case 3's AI proposal instead of the reviewer's empty mask, the fixture had no candidate and the job failed (2 failures). The corrected workload records these requests as not applicable.

**Optional restoration in the visitor pack (12 Dec 2026).** The optional B8 → B9 input (Section 10, W7) was verified through new automated tests: unit tests of the package build and end-to-end checks for publication with and without restoration, refusal of an unapproved candidate and of an unauthorised role, audit, GP approval, package integrity, the HYPOTHESIS label, absence from report evidence and an unchanged twin (Section 9). **The QAS experiments were not repeated after this change**: it adds a curator-triggered step on the publication path that none of QAS-1, QAS-2, QAS-3 or QAS-8 exercises, and it does not touch analysis, the workers' job runtime, authentication or the egress gate. The results above therefore remain those of 10–11 Dec 2026.

QAS-4 to QAS-7 remain unmeasured (Section 6.5). The 5- and 10-worker QAS-1 runs were not repeated: they vary only the worker count of an analysis path that did not change, so they still describe the sensitivity point.

# 7. Architecture conformance

## 7.1 Mapping table: architecture element → code

| Architecture element (M2 view) | Container | Package / module | Notes |
|---|---|---|---|
| Web App | web | `frontend/src/` (pages, components) | React + TS; calls only `/api/v1` (R8) |
| Reverse Proxy | web | `deploy/Caddyfile` | `/internal` → 404, SSE without buffering |
| API Layer | core-api | `backend/statuetwin/main.py`, `modules/*/router.py`, `kernel/errors.py` | problem+json, SSE |
| Auth & Access | core-api | `modules/auth/` (`api.py`, `router.py`, `models.py`), `kernel/security.py` | Argon2, JWT, RBAC, lockout |
| Artifacts & Media | core-api | `modules/artifacts/` | immutable originals, QC jobs |
| Analysis Orchestration | core-api | `modules/analysis/`, `modules/jobs/` | outbox, idempotency, Job Reaper |
| Review & Gates | core-api | `modules/review/` (GF), `modules/reports/` (GC), `modules/restoration/` (GR), `modules/publication/` (GP) | ADR-010 |
| Measurement | core-api + shared | `modules/measurement/`, `shared/` imaging library (`measure`, `measure_twin_surface`) | Image-plane values in pixels, NOT CALIBRATED; twin-surface values in mm ± u after Complete or Partial mapping, SIMULATED fixture scale (ADR-020, TD-11) |
| Knowledge & Reports | core-api + worker-knowledge | `modules/reports/`, `workers/.../providers/template_drafter.py` | cite-or-abstain verifier |
| Records & Audit | core-api | `modules/audit/`, triggers in `db.py` | hash chain |
| Digital Twin (was future) | core-api + worker-twin | `modules/twin/` | ADR-018 |
| Restoration (was future) | core-api + worker-analysis | `modules/restoration/` | ADR-014 |
| Exhibit Publication (was future) | core-api | `modules/publication/`, `adapters/signer.py` | ADR-007, ADR-017 |
| Administration | core-api | `modules/admin/` | users, audit verify, egress gate |
| Ports (IObjectStore, IJobQueue, IEventBus, IInputRecognizer, ISigner) | core-api | `ports/__init__.py` | interfaces only |
| Adapters | core-api | `adapters/s3_store.py`, `redis_bus.py`, `fixture_registry.py`, `signer.py` | bound only in `wiring.py` |
| Composition root | core-api | `wiring.py` | the only importer of adapters (R7) |
| Analysis / Twin / Knowledge Workers | worker-* | `workers/statuetwin_workers/` (`runtime.py`, `handlers.py`, `providers/`) | same image, pool chosen by env |
| AnalysisProvider registry (ADR-008) | workers | `providers/__init__.py` (`ICrackSegmenter`, `IRestorer`, `ITwinProvider`, `ICrackMapper`, `IReportDrafter`, `INarrationProvider`) | fixture adapters (ADR-013) |
| Job Broker | redis | Redis 7 Streams + pub/sub | AOF on |
| Database | postgres | PostgreSQL 16 | pgvector deferred (ADR-012) |
| Object Store | objectstore | SeaweedFS 4.57 S3 gateway | ADR-011 |
| Exhibit App and Package Store | exhibit | `exhibit/server.py`, `frontend/src/exhibit/` | screen simulation only |

## 7.2 How erosion is prevented

1. **import-linter contracts** (`.importlinter`), run in the test procedure: a *layers* contract (`main` → `modules` → `wiring` → `ports` → `kernel`) and a *forbidden* contract (domain modules never import `adapters`, `boto3` or `redis`). Result on 10 Dec 2026: 2 kept, 0 broken.
2. **AST conformance tests** (`tests/architecture/test_conformance.py`) encode rules R1–R8: modules use ports, not adapters (R1); no module imports another module's router (R2); kernel and ports are independent (R3); workers never import the core or a database driver (R4); the exhibit imports no core, worker or network client (R5); the shared library depends on nothing of ours (R6); only `wiring.py` imports adapters (R7); the web client never calls `/internal` (R8). A further test checks every module's shape, and a **planted-violation test** proves the checker is not vacuous. Result: 10/10 passed.
3. **Runtime boundaries** that code cannot bypass: separate containers, the internal network, the worker service token and the edge 404 for `/internal`.
4. **Database triggers** that keep immutability even if application code regresses.

Two real violations were found and fixed while building: `kernel/security.py` imported `db` (kernel → infrastructure), and the first version of the AST resolver mis-prefixed module names, which made the rules pass vacuously. The planted-violation test was added because of the second.

# 8. Design changes since Milestone 2

| # | Change | Reason | Record |
|---|---|---|---|
| C1 | Three gates G1–G3 → four checkpoints GF, GC, GR, GP with separation of duties | Restoration and publication need their own human decision; OI-10 | ADR-010 (supersedes part of ADR-005) |
| C2 | MinIO → SeaweedFS S3 gateway | Licensing and image availability of MinIO community edition | ADR-011 (amends ADR-004) |
| C3 | pgvector and local LLM deferred; template drafter + citation verifier | No model downloads in this milestone | ADR-012 (amends ADR-004, ADR-006) |
| C4 | Fixture providers matched by filename + SHA-256 | Honest demos without models | ADR-013 (implements ADR-008) |
| C5 | Restoration runs only inside the GF-validated mask | FR-13 limits restoration to approved damage regions; provenance to one approved mask | ADR-014 (revised 11 Dec) |
| C6 | Built-in authentication | Resolves OI-3 | ADR-015 |
| C7 | `create_all` + triggers, no migrations yet | Schema churn during prototyping | ADR-016 |
| C8 | Exhibit simulated as an isolated container | No hardware; OI-1 still open | ADR-017 (implements ADR-007) |
| C9 | Mapping starts automatically when twin, masks and registration are ready | Inputs arrive in any order | ADR-018 |
| C10 | CPU prototype with simulated latency | No GPU and no models in M3 | ADR-019 (amends ADR-009) |
| C11 | Only Field Technicians upload | FR-01 wording; resolves OI-9 | recorded with ADR-010 |
| C12 | Restoration, Digital Twin and Exhibit Publication moved from "future" into the prototype as fixture-backed modules | The governed workflow B01–B10 can only be validated end to end if every stage, including the checkpoints GR and GP, exists; fixtures keep the scope within BC-1 and TC-4. Brief stages B01–B10 to be demonstrable | ADR-013, ADR-017, ADR-018 |
| C13 | One Core API replica instead of two | Single demo host | Technical debt TD-6 |
| C14 | MFA for approvers not implemented | Prototype scope | Technical debt TD-4 |
| C15 | Late results continue the workflow: twin-surface re-measurement, report evidence refresh, pending publication requests | B1–B10 audit (Section 10.2) | ADR-020 |
| C16 | Twin-surface measurement in mm with standard uncertainty (simulated fixture scale; Partial layers measured only in the mapped part) | TD-11 (Section 10.3) | ADR-020 |

The full ADR records, in the Milestone 2 template, are in Appendix A. **All eleven new ADRs are Proposed and await team approval.**

# 9. Testing

| Suite | Location | Count | Needs the stack | Result (re-run 12 Dec 2026 on Windows 11 + Docker Desktop, after the optional restoration input to the visitor pack and the final audit) |
|---|---|---|---|---|
| Unit | `tests/unit/` | 31 | no | 31 passed |
| Architecture conformance | `tests/architecture/` | 10 | no | 10 passed |
| import-linter | `.importlinter` | 2 contracts | no | 2 kept |
| Integration (across component boundaries) | `tests/integration/test_stack.py` | 8 | yes | 8 passed |
| End-to-end workflow | `tests/e2e/run_demo_workflow.py` | 238 checks over 6 cases + unsupported inputs | yes | 238/238 in 124 s |
| Frontend type check and build | `frontend/` (`tsc`, `vite build`) | — | no | passed in the Docker build |

The integration tests cross real boundaries: health of every dependency; problem+json errors; the internal API needs the worker token and is not reachable through the edge; first result wins (late results and stale attempts get 409); PostgreSQL triggers reject tampering with audit events, approval records, originals and frozen masks; a job's progress travels API → Redis Streams → worker → internal API → pub/sub → SSE with the first event under 1 s; lockout after five failed logins; the egress gate.

Run instructions are in the README (Section 12). Raw output: `experiments/test_results/` (`pytest_output.txt`, `pytest_junit.xml`, `import_linter.txt`, `e2e_results.json`).

# 10. Governance checkpoints in the prototype

![Governance flow: GF, GC, GR, GP](../diagrams/governance_flow.png){width=100%}

- **GF** (mask validation): a trusted reviewer who is not the editor accepts, asks for changes or rejects. Measurements and reports use only GF-validated masks.
- **GC** (condition report): a Lead Conservator who is not the author approves a report version; the approved version is frozen.
- **GR** (restoration hypothesis): a professional conservator who did not request it approves; GR re-checks on the stored bytes that 0 pixels outside the mask changed. An approved hypothesis is never conservation evidence (B7) and never changes the twin; the curator who prepares a visitor pack (B9) may include it, optionally; it is shown with the HYPOTHESIS label, the attachment is audited, the GP approver cannot change it, and it enters the signed package only after GP.
- **GP** (publication): a Museum Curator who did not prepare the visitor pack approves; only then can a signed package be built.
- Catalog confirmation (FR-02) is a workflow step, not a checkpoint.

## 10.1 Restoration source (ADR-014)

Restoration is optional and runs only when a conservator requests it for one photograph. It requires the photograph's **GF-validated mask**: changes are restricted to validated damage regions, as FR-13 requires, and the candidate's provenance points to one approved mask version. A validated empty mask is refused because it contains no damage region. The worker and GR both verify that 0 pixels outside the mask changed; the HYPOTHESIS overlay is a display layer only. The first proposal (10 Dec) restored inside the raw B2 mask; the workflow audit replaced it because a candidate could then change regions that the reviewer had removed (case 2).

## 10.2 B1–B10 workflow consistency audit

Every block of the system block diagram was checked against the code, the diagrams and the tests: inputs, prerequisites, outputs, parallel and optional branches, failure paths and state transitions. Seven inconsistencies were found and corrected (W1–W7 in Appendix C): the restoration source (ADR-014), GF deciding only the newest mask version, the twin-surface re-measurement after Complete or Partial mapping, report evidence refresh as a new GC-approved version, pending and cancellable publication requests, the severity scale, and the missing optional input of a GR-approved restoration hypothesis to the visitor pack (W7). Two kinds of continuation are distinguished (ADR-020). **Automatic**, through in-process domain events: a Complete or Partial crack layer creates the twin-surface record (W3), and a waiting publication request is filled when the GC approval and a suitable crack layer exist (W5), whatever the completion order. **Explicitly requested**: new evidence enters an existing report only when its author requests an evidence refresh, which creates a new version that needs its own GC approval (W4); an approved version is never changed by an event. The matrix in Appendix C lists each block with its evidence.

## 10.3 Twin-surface measurement (TD-11)

When a crack mapping ends Complete, Complete (empty layer) or Partial, the measurement module receives `mapping_completed` and writes one twin-surface record (basis `twin_surface`) next to the unchanged image-plane values. The record is computed deterministically by `statuetwin_imaging.measure.measure_twin_surface` from the GF-validated masks of the mapping: per crack region it stores length and mean and maximum width in millimetres with a standard uncertainty (k = 1) that combines the scale uncertainty (±5 %, common to all regions), the mapping error at the crack ends or edges and half a pixel. The scale and, for a Partial layer, the mapped part of the photograph come from the mapping fixture: the scale is the catalog height divided by the statue's height in the photograph. Regions outside the mapped part are counted but not measured; a validated empty layer gives 0 mm and no regions; a Failed mapping writes no record. Each record traces to the twin version and geometry hash, the crack layer and the GF mask versions (id and SHA-256). New values enter the report only through the evidence refresh, as a new version that needs its own GC decision; the approved version stays frozen. Every value is labelled **SIMULATED**.

| Case | Mapping | Twin-surface length (mm) | Mean / max width (mm) | Regions measured / outside mapped part |
|---|---|---|---|---|
| 1 | Complete | 740.91 ± 37.17 | 6.60 / 11.62 ± 1.09 | 4 / 0 |
| 2 | Complete | 91.14 ± 4.59 | 0.91 / 1.54 ± 0.17 | 6 / 0 |
| 3 | Complete (empty layer) | 0 | 0 / 0 | 0 / 0 |
| 4 | Partial | 438.59 ± 22.97 | 9.01 / 14.95 ± 2.22 | 3 / 1 |
| 5 | Failed | no record | — | — |

Values from the end-to-end run of 12 Dec 2026 (`experiments/e2e/e2e_results.json`; identical to the run of 11 Dec, the computation is deterministic); simulated, not scientific measurements.

![Twin-surface record for case 4 (Partial): mm with uncertainty, 1 region outside the mapped part, SIMULATED label and traceability](../screenshots/10b_twin_surface_measurement_partial_case4.png){width=100%}

# 11. Data, privacy and labelling

- Every stage output carries "PROTOTYPE FIXTURE"; every page of the staff app shows a prototype banner.
- Image-plane measurements are in pixels and marked **NOT CALIBRATED** because no calibration target is detected. Twin-surface values are in millimetres but marked **SIMULATED** (fixture scale).
- Mapping results state "no geometric registration or projection was computed".
- The exhibit states that it is a screen simulation; **no hologram hardware is integrated**.
- Demo accounts are fictional; `.env` and keys are excluded from the repository; the defaults in `.env.example` are for local use only.

# 12. Repository and README

The repository root contains `README.md` (overview, architecture summary, setup, run, demo credentials, tests, experiments, limitations), `CONTRIBUTING.md`, `docker-compose.yml`, `.env.example`, `.gitignore`, `.dockerignore` and `.importlinter`. Layout: `backend/`, `workers/`, `shared/`, `frontend/`, `exhibit/`, `deploy/`, `demo_assets/`, `tests/`, `experiments/`, `docs/`, `tools/`. Virtual environments, `node_modules`, build output, keys, model weights and `.env` are ignored.

**Commit history.** The course requires the history to show contributions from all members. The team repository (https://github.com/youssefmohamedabdelhamid/The-Pharaohs-Twinverse) holds the Milestone 1 and 2 history (9 commits, October–November 2026). Each member commits their assigned code and documentation from their own GitHub account; existing commits are never rewritten, and later corrections are recorded as new, incremental commits. At the time of writing (11 Dec 2026) `main` holds the prototype contributions of Youssef (`eb3916f`, then the workflow correction `9914e84`) and Fatma (`dd68026`, then `751d8e5`), committed directly to `main`. The remaining work follows `INTEGRATION_ORDER.md`: one consolidated update from Youssef and one from Fatma (twin-surface measurement, repeated experiments, documentation corrections and the optional restoration input to the visitor pack), then the contributions of Moustafa, Amal and Baraa, each from the member's own account and reviewed by another member before it is merged.

# 13. Limitations and honest status

1. No trained model runs; B02–B10 outputs are fixtures for six known photographs only.
2. Inference latency is simulated on CPU; QAS-1 must be repeated on the GPU workstation (OI-2, R6).
3. QAS-1 result time fails with two workers (21.21 s in the repeated run, 21.23 s before; bound 8 s) and with five (9.35 s).
4. QAS-2 detection is not met as measured: in both runs 1 of 20 trials exceeded the bound (30.18 s, then 30.06 s; bound 30 s); the design worst case equals the bound.
5. QAS-4 to QAS-7 are not measured.
6. No photogrammetry, registration or projection; no hologram hardware.
7. One Core API replica, one host; no backups or restore drill yet.
8. No schema migrations; no MFA; JWT secret rotation not implemented.
9. Twin-surface values in mm come from a simulated fixture scale (catalog height ÷ statue height in the photograph, ±5 %) on a 2.5D relief proxy; they show the data flow and the record structure, not a scientific measurement (TD-11 resolved for the prototype; a calibrated scan remains future work).
10. All new ADRs are Proposed and await team approval.

# 14. Team and contributions

!include ../_team/M3.md

# References


[1] L. Bass, P. Clements, and R. Kazman, *Software Architecture in Practice*, 4th ed. Addison-Wesley, 2021.

[2] M. Nygard, "Documenting Architecture Decisions," 2011.

[3] S. Brown, *The C4 Model for Visualising Software Architecture*, c4model.com.

[4] M. Nottingham, E. Wilde, and S. Dalal, "Problem Details for HTTP APIs," RFC 9457, IETF, 2023.

[5] The Metropolitan Museum of Art, Open Access program (CC0 images), metmuseum.org.

[6] Team The Pharaohs, *StatueTwin Milestone 2 Software Architecture Document*, CSE4203, Nov 2026.

# Appendix A — Architecture decision records ADR-010 to ADR-020

!include ../adr/ADR-010-to-019.md

# Appendix B — Further screenshots

![Login (fictional demo accounts)](../screenshots/01_login.png){width=80%}

![Dashboard of the Field Technician, with worker heartbeats](../screenshots/02_dashboard_field_technician.png){width=100%}

![Artifact list](../screenshots/03_artifacts.png){width=100%}

![Artifact detail with inspection history](../screenshots/04_artifact_detail_history.png){width=100%}

![Validation queue (GF)](../screenshots/11_validation_queue.png){width=100%}

![Mapping outcome Partial (case 4)](../screenshots/13_twin_mapping_partial_case4.png){width=100%}

![Mapping outcome Failed (case 5): projection error above tau](../screenshots/14_twin_mapping_failed_case5.png){width=100%}

![Case 5: the publication request waited for a suitable crack layer (mapping Failed) and was cancelled](../screenshots/17b_publication_blocked_case5.png){width=100%}

![Administration: users, model and provider registry, corpus](../screenshots/20_admin_users_registry_corpus.png){width=100%}

![Researcher sees a limited menu (RBAC)](../screenshots/21_dashboard_researcher_limited_menu.png){width=100%}

![Exhibit screen simulation (case 2) with the GR-approved restoration shown under the HYPOTHESIS label](../screenshots/22_exhibit_screen_simulation_en.png){width=90%}

![Exhibit refuses an unsupported question](../screenshots/24_exhibit_refusal_fallback.png){width=90%}

![Exhibit in Arabic](../screenshots/25_exhibit_arabic.png){width=90%}

![Sequence: analysis with progress](../diagrams/seq_analysis.png){width=100%}

![Sequence: worker crash and recovery](../diagrams/seq_recovery.png){width=100%}

![Sequence: readiness-triggered mapping](../diagrams/seq_mapping.png){width=100%}

# Appendix C — B1–B10 workflow consistency matrix

!include ../WORKFLOW_CONSISTENCY_MATRIX.md
