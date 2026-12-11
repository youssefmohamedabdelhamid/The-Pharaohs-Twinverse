---
title: "StatueTwin — Software Architecture Document (updated after Milestones 3 and 4)"
milestone: "Software Architecture Document, version 3.0"
date: "12 December 2026 (revised)"
---

# Document history

| Version | Date | Change |
|---|---|---|
| 1.0 | Milestone 1 | Requirements, quality-attribute scenarios QAS-1..QAS-7 |
| 2.0 | Nov 2026 (Milestone 2) | Views, ADR-001..ADR-009, QAS-8, risks R1–R19, open issues OI-1..OI-10 |
| 3.0 | 10 Dec 2026 | As built in the Milestone 3 prototype; ADR-010..ADR-020 (Proposed); measured QAS results; ATAM risks and debt from Milestone 4 |
| **3.1** | **11–12 Dec 2026** | **Workflow audit (W1–W7), twin-surface measurement (TD-11), repeated QAS-1/2/3, optional GR-approved restoration in the visitor pack; ADR statuses unchanged (Proposed)** |

This update records only what changed since version 2.0. Sections of version 2.0 not mentioned here remain valid. The Milestone 3 and Milestone 4 documents hold the detailed evidence.

# 1. Change log from Milestone 2

| Area | Milestone 2 | Now (as built) | Record |
|---|---|---|---|
| Review gates | G1–G3 | GF, GC, GR, GP with separation of duties; catalog confirmation is a workflow step | ADR-010 |
| Object store | MinIO | SeaweedFS 4.57 (S3 API) | ADR-011 |
| Retrieval | PostgreSQL + pgvector, local LLM | pgvector deferred; template drafter + citation verifier | ADR-012 |
| Analysis models | AnalysisProvider registry with PyTorch models | Same interfaces; fixture providers matched by filename + SHA-256 | ADR-013 |
| Restoration | Future; "limited to approved masks" | Built; runs inside the GF-validated mask | ADR-014 |
| Authentication | Open (OI-3) | Built-in Argon2 + JWT, lockout | ADR-015 |
| Schema | Not specified | `create_all` + integrity triggers; migrations deferred | ADR-016 |
| Exhibit | Future, engine open (OI-1) | Isolated offline screen simulation fed by signed packages | ADR-017 |
| 3D mapping | Future | Readiness-triggered, idempotent, four outcomes (fixtures) | ADR-018 |
| Restoration in the exhibit | Not specified | Optional: the curator who prepares a visitor pack may add one GR-approved hypothesis (the GP approver cannot change it); packaged only after GP; shown with the HYPOTHESIS label; never conservation evidence | ADR-014, ADR-017 |
| Twin-surface measurement | Not specified | Automatic after Complete or Partial mapping; mm with uncertainty from a simulated fixture scale; image-plane values unchanged | ADR-020, TD-11 |
| Deployment | GPU workstation | CPU prototype with simulated latency | ADR-019 |
| Upload role | Conservator or field technician (OI-9) | Field Technician only | ADR-010 note |
| Core API replicas | Two | One | TD-6 |
| MFA for approvers | Planned | Not implemented | TD-4 |
| Evaluation Runner | M3 (basic) | Not built | TD-1 |

# 2. Views (updated)

![System context](../diagrams/c4_context.png){width=95%}

![Container view as built](../diagrams/c4_container.png){width=100%}

![Core API components (ports and adapters)](../diagrams/c4_component_core.png){width=100%}

![Deployment: networks and volumes](../diagrams/deployment.png){width=95%}

![Governance checkpoints](../diagrams/governance_flow.png){width=100%}

![Sequence: analysis with progress](../diagrams/seq_analysis.png){width=100%}

![Sequence: worker crash and recovery](../diagrams/seq_recovery.png){width=100%}

![Sequence: readiness-triggered mapping](../diagrams/seq_mapping.png){width=100%}

# 3. Architecture decisions

| ADR | Title | Status |
|---|---|---|
| ADR-001 | Modular monolith with asynchronous workers | Accepted (20 Nov 2026) |
| ADR-002 | FastAPI for the Core API | Accepted (20 Nov 2026) |
| ADR-003 | Redis Streams queue with progress events | Proposed (implemented) |
| ADR-004 | PostgreSQL + pgvector, files in MinIO | Proposed; amended by ADR-011 and ADR-012 |
| ADR-005 | Gates with state machine, immutable versions, hash-chained audit | Proposed; gate list superseded by ADR-010 |
| ADR-006 | Cite-or-abstain retrieval with a local LLM | Proposed; deferred for the prototype by ADR-012 |
| ADR-007 | One-way signed package to the exhibit | Proposed (implemented, ADR-017) |
| ADR-008 | Pluggable AnalysisProvider registry | Proposed (implemented with fixtures, ADR-013) |
| ADR-009 | GPU workstation, Docker Compose, no cloud | Proposed; amended for M3 by ADR-019 |
| ADR-010 … ADR-020 | See Milestone 3, Appendix A | Proposed, team approval pending |

# 4. Quality-attribute scenarios: status after Milestone 3

| ID | Measure (unchanged) | Status | Evidence |
|---|---|---|---|
| QAS-1 | p95 ≤ 8 s; progress ≤ 1 s; long ≤ 60 s | **Partly met**: progress and long requests met; result p95 21.21 s with 2 workers (fail; repeated 11 Dec), historical sensitivity runs 9.35 s with 5 (1.9 GB engine) and 4.50 s with 10 (4 GB engine) | M3 §6.1, §6.6 |
| QAS-2 | detect ≤ 30 s; ≥ 95 % recover ≤ 60 s; no loss; ≥ 99 % browse | **Partly met**: recovery 20/20 (max 34.33 s), no loss, browse 100 %; detection 19/20 within 30 s, max 30.06 s (**not met** as measured; repeated 11 Dec) | M3 §6.2, §6.6 |
| QAS-3 | 50 attempts rejected and logged ≤ 1 s | **Met** (50/50, max 0.104 s; repeated 11 Dec) | M3 §6.3, §6.6 |
| QAS-4 | change ≤ 2 person-days | Not measured (structure in place) | M4 §4.5 |
| QAS-5 | usability study | Not measured | — |
| QAS-6 | evaluation repeatability | Not measured (no Evaluation Runner) | — |
| QAS-7 | abstention and citations | Not measured (ADR-012) | — |
| QAS-8 | 20 egress attempts blocked and logged ≤ 1 s | **Met** (gate 20/20, network 20/20) | M3 §6.4 |

# 5. Risks

| ID | Milestone 2 risk | Status now |
|---|---|---|
| R6 | GPU capacity too low for QAS-1 | Open, raised: QAS-1 fails with 2 workers even with simulated inference (see R20) |
| R8 | Module boundaries erode | Mitigated: import-linter (2 contracts) and AST rules R1–R8 in the test suite |
| R10 | Security defects in team-built authentication | Open, reduced: QAS-3 passed; one defect (unaudited unauthenticated attempts) found and fixed |
| R11 | Redis outage stops new jobs | Accepted (unchanged; AOF on) |
| R12 | Loss of the single host | Open (no backups yet, TD-6) |
| R20–R29 | New from the ATAM | See Milestone 4 §7 (RK1–RK10) |

Other Milestone 2 risks are unchanged.

# 6. Open issues

| ID | Question | Status |
|---|---|---|
| OI-1 | Exhibit engine | Partly resolved: screen simulation (ADR-017); hardware engine still open |
| OI-2 | GPU model of the workstation | Open |
| OI-3 | Build auth or identity provider | Resolved for the prototype: built-in (ADR-015); OIDC is TD-4 |
| OI-4 | CVAT or Label Studio | Open (outside the prototype) |
| OI-5 | External speech service permission | Open; the prototype uses prepared narration only |
| OI-6 | Contribution table and ADR approvals | Responsibilities assigned (see "Team and contributions"); ADR-003..ADR-020 await team approval |
| OI-7 | Milestone 1 copy differs from the official PDF | Open (team decision) |
| OI-8 | Severity grade in the reused diagram | Resolved in the prototype: severity is "Not Assessed" unless a professional conservator records it |
| OI-9 | Which roles may upload | Resolved: Field Technician only |
| OI-10 | May an editor approve their own work | Resolved: no, enforced at GF, GC, GR, GP |
| OI-11 (new) | Restoration on the raw B2 mask vs. inside approved masks | Resolved in the prototype: inside the GF-validated mask (ADR-014) |

# Team and contributions

!include ../_team/SAD.md
