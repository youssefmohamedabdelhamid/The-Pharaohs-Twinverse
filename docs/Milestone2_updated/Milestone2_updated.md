---
title: "StatueTwin (The Pharaohs' Twinverse) — Milestone 2: Software Architecture Document, updated after Milestone 3"
milestone: "Milestone 2 — Software Architecture Document (updated version 2.1)"
date: "11 December 2026"
---

# Revision note

This is the Milestone 2 Software Architecture Document brought up to date with the prototype built in Milestone 3. The original submission (November 2026, file `Milestone 2.pdf`) is kept unchanged as the graded record; this version does **not** replace it.

**How to read this version.** Unchanged text is reproduced as submitted. Every change is listed below and marked in the body with **[Updated Cn]**, where Cn is the change number used in the Milestone 3 document (Section 8). All new and changed decisions are recorded as ADR-010 to ADR-020 (Milestone 3, Appendix A); **they are Proposed and await team approval**. Nothing in this version claims an approval that has not been given. The project was named *The Pharaohs' Twinverse* in Milestones 1 and 2; the prototype uses the name **StatueTwin**.

| # | Change | Reason | Record | Sections changed here |
|---|---|---|---|---|
| C1 | Three gates G1–G3 → four checkpoints GF, GC, GR, GP with separation of duties | Restoration and publication need their own human decision; OI-10 | ADR-010 (supersedes the gate list of ADR-005) | 2.4, 3.2, 3.3, 3.5, 4, 5, 6, 7 |
| C2 | MinIO → SeaweedFS S3 gateway | Licensing and image availability of the MinIO community edition | ADR-011 (amends ADR-004) | 2.4, 3.1, 3.4, 3.5, 5 |
| C3 | pgvector and local LLM deferred; template drafter + citation verifier | No model downloads in Milestone 3 | ADR-012 (amends ADR-004, ADR-006) | 3.1, 3.3, 5, 6 |
| C4 | Fixture providers matched by filename + SHA-256 | Honest demonstrations without trained models | ADR-013 (implements ADR-008) | 3.1, 5 |
| C5 | Restoration runs only inside the GF-validated mask | FR-13 limits restoration to approved damage regions; provenance to one approved mask | ADR-014 | 3.5, 4, 7 |
| C6 | Built-in authentication (Argon2 + JWT) | Resolves OI-3 | ADR-015 | 2.4, 7 |
| C7 | `create_all` + integrity triggers, no migrations yet | Schema churn during prototyping | ADR-016 | 3.5 |
| C8 | Exhibit simulated as an isolated container | No hardware; OI-1 still open | ADR-017 (implements ADR-007) | 3.1, 3.4, 7 |
| C9 | 3D mapping starts automatically when twin, masks and registration are ready | Inputs arrive in any order | ADR-018 | 3.3 |
| C10 | CPU prototype with simulated latency | No GPU and no models in Milestone 3 | ADR-019 (amends ADR-009) | 2.4, 3.4, 5, 7 |
| C11 | Only Field Technicians upload | FR-01 wording; resolves OI-9 | noted with ADR-010 | 3.3, 4, 7 |
| C12 | Restoration, Digital Twin and Exhibit Publication moved from "future" into the prototype as fixture-backed modules | All stages B01–B10 must be demonstrable | ADR-013, ADR-017, ADR-018 | 3.1, 3.2, 3.5, 4 |
| C13 | One Core API replica instead of two | Single demonstration host | Technical debt TD-6 | 2.4, 3.4 |
| C14 | MFA for approvers not implemented | Prototype scope | Technical debt TD-4 | 2.4, 4 |
| C15 | All diagrams redrawn in draw.io with legends; reused Figures 3–5 replaced by diagrams of the as-built flow | Consistency with the prototype; the reused figures showed Gate 1 and a severity grade (OI-8, OI-9) | this document | 3 |

# Team and contribution table

| # | Name | ID |
|---|---|---|
| 1 | Youssef Mohamed Abdelhamid Mohamed | 231006856 |
| 2 | Fatma Khalil Mohamed Khalil | 231014342 |
| 3 | Baraa Ayman Abdelshakour | 231014972 |
| 4 | Moustafa Waleed Mohamed Ezzat | 231014241 |
| 5 | Amal Youssef Salah | 231005601 |

**Contribution table of the original Milestone 2 submission** (unchanged):

| Member | ID | Sections and files contributed (Milestone 2) |
|---|---|---|
| Youssef Mohamed Abdelhamid Mohamed | 231006856 | Architectural Views |
| Fatma Khalil Mohamed Khalil | 231014342 | Updated Requirements Summary; Architectural Styles, Patterns and Tactics |
| Baraa Ayman Abdelshakour | 231014972 | Interface Specifications; Architecture Decision Records |
| Moustafa Waleed Mohamed Ezzat | 231014241 | Risks and Open Issues |
| Amal Youssef Salah | 231005601 | Requirements Traceability Matrix |

The current responsibilities are listed at the end of this document.

# 1. Updated Requirements Summary

Milestone 2 changes six items and leaves the rest of Milestone 1 unchanged. Two ASRs are refined (ASR-2, ASR-4), one ASR is added (ASR-6, promoted from rank 6 of the Milestone 1 utility tree), two scenarios are made testable (QAS-1, QAS-2) and one scenario is added (QAS-8). ASR-1, ASR-3, ASR-5, QAS-3 to QAS-7, the functional requirements FR-01 to FR-16 and all constraints are unchanged. Every change clarifies or narrows existing Milestone 1 content; none adds a feature or changes the project scope.

**[Updated C1, C12]** After Milestone 3 two further requirement-level updates apply: constraint BC-3 now names four checkpoints (GF, GC, GR, GP) instead of three gates, and FR-13 to FR-15 are demonstrated with fixtures instead of being future extensions. Both are recorded in the updated Milestone 1 document. **No response measure was changed.**

**Table 1: ASRs: Milestone 1 compared with Milestone 2**

| ID | Requirement in Milestone 1 | Milestone 2 update | Reason for update |
|---|---|---|---|
| ASR-1 | Adaptable Damage Analysis: support changes to damage categories and analysis approaches without redesigning other system functions (modifiability). Scenario: QAS-4 | Unchanged from Milestone 1. | No verified issue in Milestone 1 |
| ASR-2 | Human Review and Versioned Records: conservators confirm artifact information, correct damage annotations and approve reports while record history is preserved (security and integrity). Scenarios: QAS-3, QAS-5 | Refined: an approved record version becomes read-only, and every checkpoint decision and record change is written to a tamper-evident (hash-chained) audit trail. Scenarios unchanged. | QAS-3 requires that "all records pass integrity checks", but ASR-2 did not say what makes a record checkable. The refinement makes that measure testable. |
| ASR-3 | Evidence-Based Reporting: reports supported by conservation sources, with a request for expert examination when evidence is insufficient (trustworthiness). Scenario: QAS-7 | Unchanged from Milestone 1. | No verified issue in Milestone 1 |
| ASR-4 | Responsive and Recoverable Operation: display results promptly and recover interrupted tasks without losing saved data (performance, availability, low-cost infrastructure). Scenarios: QAS-1, QAS-2 | Refined: "low-cost infrastructure" means the team's own workstation, with no paid or cloud service. Scenarios unchanged. | Milestone 1 (stakeholder S4, TC-4) states that the team uses its own GPU and that cloud use is untested and needs permission. The term was otherwise not measurable. |
| ASR-5 | Repeatable Analysis Evaluation: evaluate candidate approaches on a fixed artifact-level test set with consistent quality measures (testability). Scenario: QAS-6 | Unchanged from Milestone 1. | No verified issue in Milestone 1 |
| ASR-6 (new) | Not an ASR. "Heritage Data Protection" was rank 6 of the utility tree (H/M), noted as addressed by ASR-3 and the context diagram. | Added: Heritage Data Protection. Restricted heritage images and records stay inside the controlled environment unless an authorised user releases them; external services receive only approved, non-restricted content. Scenario: QAS-8 (new). | This requirement decides the deployment (local host, no cloud), the one-way exhibit package and the boundary to the External Speech Service (BC-2). Its architectural impact is therefore High, and it needs its own testable scenario. |

**Table 2: Quality attribute scenarios: Milestone 1 compared with Milestone 2**

| ID | Attribute | Response measure (Milestone 1) | Milestone 2 update | Reason for update |
|---|---|---|---|---|
| QAS-1 | Performance | Results p95 ≤ 8 s; progress within 1 s; ≥ 95 % of longer requests finish within 60 s (10 concurrent users) | Refined environment: measured on the demonstration host with images up to 4096 × 4096 px (the upload limit). Measures unchanged. | The Milestone 1 measure named no hardware or image size, so the 8 s target could not be tested repeatably. |
| QAS-2 | Availability | ≥ 95 % of 20 interruption tests recover within 60 s; no uploads or annotations lost; ≥ 99 % of browse/review requests succeed | Refined stimulus and measure: the stimulus is an analysis worker process killed during a job; the failure must be detected within 30 s. Other measures unchanged. | "Interruption" was not defined, so faults could not be injected consistently. A detection bound is needed to verify the 60 s recovery. |
| QAS-3 | Security / integrity | All 50 unauthorised approval or change attempts rejected and logged within 1 s; all records pass integrity checks | Unchanged from Milestone 1. | No verified issue |
| QAS-4 | Modifiability | Adding a damage category or changing the analysis approach takes ≤ 2 person-days; all regression tests pass | Unchanged from Milestone 1. | No verified issue |
| QAS-5 | Usability | ≥ 80 % of 10 first-time conservators correct and submit an annotation within 5 minutes unaided; usability score ≥ 70 | Unchanged from Milestone 1. | No verified issue |
| QAS-6 | Testability | Evaluation takes ≤ 30 minutes; repeat runs match to 3 decimals; a decline > 2 percentage points triggers review | Unchanged from Milestone 1. | No verified issue |
| QAS-7 | Trustworthiness | ≥ 95 % of 30 unsupported questions lead to abstention; all claims in 50 supported cases cited; ≥ 90 % of citations pass review | Unchanged from Milestone 1. | No verified issue |
| QAS-8 (new) | Security / data protection | Not in Milestone 1 | Added: during normal operation, 20 injected attempts send a restricted image or record to an external service or outside address. All 20 are blocked and logged within 1 s; no restricted item leaves the host. | Gives ASR-6 a measurable scenario. |

**[Updated]** Measured results for QAS-1, QAS-2, QAS-3 and QAS-8 are in the Milestone 3 document, Section 6. QAS-4 to QAS-7 were not measured in Milestone 3.

# 2. Architectural Styles, Patterns and Tactics

We chose a modular monolith with asynchronous workers (approved by the team on 20 Nov 2026; ADR-001). One FastAPI process holds all business modules behind enforced boundaries. Separate worker processes take slow, failure-prone AI work from a Redis queue. Inside the workers, retrieval and analysis run as pipe-and-filter pipelines. **The style decision is unchanged after Milestone 3**; the prototype implements it with ten containers (Section 3.1).

## 2.1 Candidate styles

**Table 3: Candidate architectural styles**

| ID | Style | Shape for this system |
|---|---|---|
| A | Layered monolith | One process: presentation, business and data layers, with ML inference called in-process from request handlers |
| B | Microservices | About eight services (identity, media, analysis, review, measurement, knowledge, reports, audit), each with its own database, behind an API gateway |
| C | Event-driven (broker-centric) | Components react to events on a broker (media.uploaded, analysis.completed, gate.approved), with state assembled from events |
| D | Modular monolith + asynchronous workers (hybrid) | One API process with strict module boundaries and one database; worker processes consume jobs from a queue; events used only for job progress |

## 2.2 Comparison against the ASRs

Scores: ++ strong fit, + fit, 0 neutral, − weak fit, −− poor fit. The scores are a qualitative judgement based on the style characteristics described in [2] and the tactics catalogue in [1]; each cell states its reason.

**Table 4: Style comparison matrix**

| Criterion | A. Layered monolith | B. Microservices | C. Event-driven | D. Modular monolith + workers |
|---|---|---|---|---|
| ASR-1 modifiability of analysis | − models tangled with request code | ++ analysis is its own service | + new consumers can subscribe | ++ provider interface + separate worker image |
| ASR-2 checkpoints and versioned records | + one transaction | − checkpoints span services; needs sagas | − state spread across events; ordering issues | ++ decision, version freeze and audit in one transaction |
| ASR-3 cite-or-abstain | + | + | + | + verifier filter in the Knowledge Worker |
| ASR-4 performance | − long jobs hold API workers | + independent scaling | + asynchronous by nature | + queue decouples slow work; progress events |
| ASR-4 reliability / availability | −− a model crash stops review | ++ failures isolated | + broker buffers work; broker is critical | + worker crash does not affect the API; retries |
| ASR-5 testability of evaluation | 0 | + | 0 event flows are hard to replay in tests | + same worker image runs in evaluation |
| BC-2 data protection | + small surface | − many endpoints, secrets and network paths | − events copy data to many consumers | + one internal API; egress controlled at adapters |
| Scalability | − scales only as a whole | ++ per service | ++ per consumer | + workers scale separately; API scales as one unit |
| AI workload isolation | −− | ++ | + | ++ AI work only in workers |
| Deployment complexity | ++ one unit | −− about 8 pipelines and databases | − broker topology | + about ten containers in one Compose file |
| Operational overhead | ++ | −− tracing, discovery, per-service monitoring | − event schemas, dead letters, replay | + one database, one queue |
| Development feasibility (5 students, M3 due 9 Dec 2026) | ++ | −− | − | + |

## 2.3 Decision and justification

Style D is chosen. Our hardest requirement, ASR-2, needs a checkpoint decision, a version freeze and an audit event to commit together. In D that is one database transaction. In B and C it needs sagas or compensating events, which a five-student team cannot test well before Milestone 3. Style A is the cheapest, but it fails ASR-4: a 5 to 60 second inference job would hold API workers, and a model crash would stop the review screens. D keeps the single transaction and moves only the slow, crash-prone work out of process. Microservices were rejected on cost and risk, not on capability: B scores best on isolation and scaling, and D is designed so that a module can later become a service if load data justifies it (ADR-001).

D keeps two useful parts of C. Job progress is published as events (publish-subscribe), and workers communicate with the API through a queue rather than direct calls. Records are not event-sourced; they are stored as immutable versions (ADR-005).

**[Updated]** Milestone 3 confirmed the choice in practice: the 20 worker crashes of QAS-2 did not interrupt browse and review requests, and the checkpoint decisions commit in one transaction with their audit event.

## 2.4 Patterns and tactics mapped to quality attributes

Patterns shape the structure; tactics are the smaller design decisions that control one quality attribute response. Names use the tactic catalogue of the course [1]. **[Updated]** A new last column states the status in the Milestone 3 prototype (T1–T13 refer to Milestone 3, Section 5).

**Table 5: Selected architectural and design patterns**

| Pattern | Where used | Quality attribute | ASR / QAS | Benefits | Drawbacks and trade-offs | Prototype status |
|---|---|---|---|---|---|---|
| Modular monolith with enforced module boundaries | Core API | Modifiability | ASR-1, QAS-4 | Clear ownership; a module can later become a service | Boundaries erode without CI checks (R8) | Implemented; import-linter and architecture tests |
| Strategy + registry (AnalysisProvider keyed by name@version) | Analysis Orchestration, Analysis Worker | Modifiability, testability | ASR-1, QAS-4, QAS-6 | New model = one class + one registry entry | All providers must fit one interface | Implemented with fixture providers **[C4]** |
| Ports and adapters (Repository, object store, job queue, LLM) | Core API adapters, Knowledge Worker | Modifiability, testability, interoperability | QAS-4, QAS-6 | Unit tests run with fakes; storage can change | More interfaces and boilerplate | Implemented; only `wiring.py` imports adapters |
| Client state store in a component-based SPA | Web App | Usability | QAS-5 | Undo and optimistic edits in the mask editor | State synchronisation in the browser | Implemented (React 19) |
| Reverse proxy as gateway | Caddy | Security, performance | QAS-3, QAS-1, QAS-8 | Single protected entry point | Extra hop to configure | Implemented; `/internal` answered 404 at the edge |
| Asynchronous competing consumers (Redis Streams consumer groups) | Job Broker, workers | Performance, availability | ASR-4, QAS-1, QAS-2 | API answers at once; workers scale separately | At-least-once delivery needs idempotent writes | Implemented, with a transactional outbox |
| Publish-subscribe progress events relayed as SSE | Job & Event Adapter, Web App | Performance (perceived), usability | QAS-1 | Progress visible within 1 s | Events are not durable; PostgreSQL holds job state | Implemented |
| State machine for checkpoints **[C1]** GF, GC, GR, GP (was G1 to G3) | Review, Reports, Restoration, Publication modules | Integrity, security | ASR-2, QAS-3 | Only legal transitions; separation of duties in one place per checkpoint | New checkpoints change the state machine | Implemented with separation of duties |
| Pipe-and-filter retrieval with cite-or-abstain | Knowledge Worker | Trustworthiness | ASR-3, QAS-7 | Each filter testable alone | Latency grows with each filter | Partly: template drafter + citation verifier; retrieval deferred **[C3]** |

QAS-7 (trustworthiness) has no tactic category of its own in the course catalogue. It is met by the pipe-and-filter pattern above combined with Bound Execution Times and Degradation: when evidence is missing or the model is slow, the system abstains instead of writing unsupported text.

**Table 6: Tactics by quality attribute (course tactic catalogue [1])**

| Quality attribute | Category | Tactic | How it is applied in this architecture | Element | ASR / QAS | Prototype status |
|---|---|---|---|---|---|---|
| Availability | Detect faults | Heartbeat | Workers send a heartbeat every 5 s | Analysis Worker | ASR-4, QAS-2 | Implemented (T2) |
| | Detect faults | Monitor, Timestamp | Job Reaper compares heartbeat timestamps every 10 s | Job Orchestrator | QAS-2 | Implemented (T2) |
| | Detect faults | Sanity Checking | Worker results are checked against the job contract (schema, mask size, input SHA-256) before they are stored | Internal worker API | QAS-2, QAS-3 | Implemented |
| | Recover from faults | Retry | Failed job re-queued, maximum 3 attempts | Job Reaper, Redis | QAS-2 | Implemented (T3) |
| | Recover from faults | Active/Passive Redundancy (active form) | Two analysis workers and two core-api instances run at once | Worker pool, core-api | QAS-2 | **[C13]** Two analysis workers; **one** core-api (TD-6) |
| | Recover from faults | Spare | Container restart policy brings a crashed process back | Docker Engine | QAS-2 | Implemented (T5) |
| | Recover from faults | Rollback | A retried job resumes from the last checkpoint | Analysis Worker | QAS-2 | Implemented (stage checkpoints) |
| | Recover from faults | Degradation | Browse and review stay available while analysis is down; a slow LLM leads to abstention | Core API, Knowledge Worker | QAS-2, QAS-7 | Implemented for browse/review; exhibit L0–L3 fallback (T13) |
| | Prevent faults | Transactions | Checkpoint decision, version freeze and audit event in one transaction; idempotent result write | Review, Reports, Audit | ASR-2, QAS-2, QAS-3 | Implemented (T3, T4) |
| Performance | Control resource demand | Limit Event Response | Per-user rate limits and an upload size limit (4096 × 4096 px) | Caddy, Artifacts & Media | QAS-1 | Upload limit implemented; per-user rate limit not implemented |
| | Control resource demand | Prioritize & Reduce Overhead | Interactive analysis jobs and report jobs use separate streams; interactive jobs are served first | Job Broker | QAS-1 | Separate streams per job family (analysis, twin, knowledge) |
| | Control resource demand | Bound Execution Times | Time limit per job stage and per LLM call | Workers | QAS-1, QAS-7 | Job timeout in the Job Reaper |
| | Control resource demand | Increase Efficiency | Models stay loaded in worker memory between jobs | Analysis Worker | QAS-1 | Not applicable (fixtures) **[C4]** |
| | Manage resources | Introduce Concurrency | Slow AI work runs in parallel workers outside the request path | Worker pool | ASR-4, QAS-1 | Implemented (T1) |
| | Manage resources | Maintain Multiple Copies | Immutable images served with long cache headers | Object store **[C2]**, browser | QAS-1 | Not verified in Milestone 3 |
| | Manage resources | Bound Queue Sizes | Stream length cap and concurrency limit per worker pool | Job Broker | QAS-1, QAS-2 | Implemented (stream cap; 503 with Retry-After) |
| | Manage resources | Increase Resources | Analysis runs on the workstation GPU | Team workstation | QAS-1 | **[C10]** CPU prototype with simulated latency; worker count is the resource lever |
| Security | Detect attacks | Verify Message Integrity | SHA-256 of every original; audit chain verifier | Artifacts & Media, Audit | ASR-2, QAS-3 | Implemented (T9, T10) |
| | Resist attacks | Identify & Authenticate Actors | Login for all users; MFA for approver and administrator roles | Auth & Access | QAS-3 | **[C6, C14]** Built-in Argon2 + JWT; MFA not implemented (TD-4) |
| | Resist attacks | Authorize Actors | Role check on every command and checkpoint decision | Auth & Access, checkpoint modules | ASR-2, QAS-3 | Implemented, deny by default (T7), separation of duties (T8) |
| | Resist attacks | Limit Access/Exposure | Only the web port is open; /internal/* is not routed; containers that hold heritage data have no outbound internet | Caddy, Docker networks | ASR-6, QAS-3, QAS-8 | Implemented (T11); `backnet` is `internal: true` |
| | Resist attacks | Separate Entities | Edge and internal networks; the exhibit is offline and receives only a signed package | Deployment | ASR-6, QAS-8 | Implemented (T11, T13) **[C8]** |
| | Resist attacks | Encrypt Data | TLS on all browser traffic | Caddy | QAS-3 | Prepared; the local demonstration uses plain HTTP on localhost |
| | Resist attacks | Change Default Settings | No default credentials for PostgreSQL, the object store or Redis | Deployment | QAS-3 | Credentials from `.env`; demo defaults in `.env.example` are for local use only |
| | React to attacks | Revoke Access, Lock the Account | An administrator can disable a user; repeated failed logins lock the account | Auth & Access | QAS-3 | Implemented (lock after 5 failures) |
| | Recover from attacks | Maintain Audit Trail | Append-only, hash-chained audit log of every decision and denial | Audit | ASR-2, QAS-3, QAS-8 | Implemented (T10) |
| | Recover from attacks | Restore | Nightly backup to an offline drive | Backup drive | ASR-4 | Not implemented (R12) |
| Modifiability | Reduce coupling | Encapsulate | Modules are reached only through named interfaces (`api.py`) | Core API modules | ASR-1, QAS-4 | Implemented (T12) |
| | Reduce coupling | Use an Intermediary | The Job Broker sits between the Core API and the workers | Redis Streams | QAS-4 | Implemented |
| | Reduce coupling | Restrict Dependencies | Import rules checked in tests; only adapters import infrastructure libraries | Core API | ASR-1, QAS-4 | Implemented (import-linter, 2 contracts) |
| | Reduce coupling | Abstract Common Services | Audit and the adapters serve every module | Core API | QAS-4 | Implemented |
| | Increase cohesion | Increase Semantic Coherence | One module per domain responsibility | Core API | QAS-4 | Implemented |
| | Defer binding | Runtime Registration, Polymorphism | Provider registry selects a provider class at run time | Analysis Orchestration | ASR-1, QAS-4 | Implemented with fixture providers |
| | Defer binding | Configuration Files | Damage categories, model versions and thresholds are configuration, not code | Analysis Orchestration | ASR-1, QAS-4 | Partly (settings, fixture manifest) |
| | Defer binding | Adherence to Defined Protocols | Versioned job contract and OpenAPI REST interfaces | Worker API, public API | QAS-4 | Implemented |
| Interoperability | Interoperability tactics | Tailor the Interface (Adapters) | LLMProvider and storage adapters hide each product's API | Adapters | QAS-4, QAS-7 | Storage adapter implemented; LLM deferred **[C3]** |
| | Interoperability tactics | Orchestrate via a Common Process | Orchestration sequences quality check, analysis and checkpoint steps | Analysis Orchestration | QAS-1 | Implemented |
| Testability | Control & observe state | Specialized Test Interfaces | /evaluations endpoint and the internal job API | Evaluation Runner, worker API | ASR-5, QAS-6 | Internal job API only; Evaluation Runner not built (TD-1) |
| | Control & observe state | Sandbox | Evaluation runs in its own container on a frozen split | Evaluation Runner | QAS-6 | Not built (TD-1) |
| | Control & observe state | Localize State Storage | API and workers are stateless; state lives in PostgreSQL and the object store | Core API, workers | QAS-6 | Implemented |
| | Limit complexity | Limit Nondeterminism | Fixed seeds and a frozen split manifest | Evaluation Runner | ASR-5, QAS-6 | Fixtures pinned by SHA-256 in `manifest.json` |
| Usability | Support user initiative | Cancel / Undo | Undo in the mask editor; a queued job can be cancelled | Web App, Analysis Orchestration | QAS-5 | Undo implemented in the mask editor |
| | Support system initiative | Maintain a Task / User / System Model | Workflow shows the next allowed step | Web App, checkpoint modules | QAS-5 | Implemented |
| | Support system initiative | Provide Feedback and Assistance Proactively | Live progress over SSE; abstention explained to the user | Web App | QAS-1, QAS-5, QAS-7 | Implemented |

# 3. Architectural Views

Views follow the C4 model [3] and the 4+1 principle of separate views for separate concerns [5]. **[Updated C15]** Every diagram is an editable draw.io file in `docs/diagrams/` together with its PNG and SVG images, and each figure carries its own legend. The three sequence diagrams that Milestone 2 reused from the project's earlier diagrams document (old Figures 3 to 5) are replaced by draw.io diagrams of the flows as built, because the old figures showed "Gate 1", a severity grade and the conservator uploading (OI-8, OI-9). Element names are identical across views, interfaces, ADRs and the data model.

## 3.1 Container view (C4 Level 2)

**[Updated C2, C3, C8, C12, C13]** The platform runs as ten containers on one host: web (Caddy + React), core-api, two analysis workers, a twin worker, a knowledge worker, PostgreSQL, Redis, the object store (SeaweedFS, S3 API) and the isolated exhibit. The exhibit receives content only as a signed, one-way package. The Evaluation Runner of Milestone 2 was not built (TD-1).

![Figure 1: Container view (C4 Level 2), as built. Source: diagrams/c4_container.drawio](../diagrams/c4_container.png){width=100%}

**Table 7: Container catalog**

| Container | Technology (status) | Responsibility | Communicates with (protocol) | Scope |
|---|---|---|---|---|
| Web App + Reverse Proxy | React 19 + TypeScript SPA served by Caddy 2 (built) | Upload with provenance and licence, quality feedback, mask editor, checkpoint decisions, reports, 3D viewer, administration; edge blocks `/internal` | Core API (REST/JSON, Server-Sent Events) | M3 |
| Core API | Python 3.12, FastAPI, SQLAlchemy 2, Pydantic 2 (FastAPI accepted, 20 Nov 2026) | All business rules: artifacts and captures, checkpoints GF/GC/GR/GP **[C1]**, measurement, reports, restoration, twin, publication, audit; internal worker API; Job Reaper | PostgreSQL (SQL), object store (S3 API), Redis (RESP) | M3 |
| Job Broker | Redis 7 Streams and pub/sub, AOF on (ADR-003) | Job streams `jobs.analysis`, `jobs.twin`, `jobs.knowledge` and progress events; not a source of truth | Core API, workers | M3 |
| Database | PostgreSQL 16 **[C3]** (pgvector deferred) | System of record: artifacts, sessions, captures, jobs, versions, approval records, audit chain, corpus sources | Core API only (workers never touch the database) | M3 |
| Object Store | **[C2]** SeaweedFS, S3 API (was MinIO) | Write-once originals, masks, report files, twin models, packages; keys derived from SHA-256 | Core API, workers | M3 |
| Analysis Worker ×2 | Python, OpenCV (built; fixture providers **[C4]**) | Quality check (classical: blur, exposure, resolution), crack segmentation and restoration through provider ports | Redis, object store, Core API internal REST | M3 |
| Twin Worker **[C12]** | Python, trimesh (built; fixtures) | Twin import and validation, crack mapping | Redis, object store, Core API internal REST | M3 |
| Knowledge Worker | Python (built) **[C3]** | Report drafts by a template drafter (claims point to evidence); exhibit package build | Redis, object store, Core API internal REST | M3 |
| Exhibit **[C8]** | Python http.server + three.js screen simulation (built) | Verifies the Ed25519 signature and hashes with a pinned key; plays approved visitor content; L0–L3 fallback | Transfer volume only (read-only); no network route to the core | M3 |
| Evaluation Runner | Python (designed) | Runs registered models on the frozen artifact-level test set (FR-11, QAS-6) | Object store, PostgreSQL | Not built (TD-1) |

## 3.2 Component view of the Core API (C4 Level 3)

The Core API is the key container: every checkpoint decision, record version and audit event passes through it. Domain modules talk to each other only through their `api.py` functions or in-process domain events; infrastructure adapters isolate them from PostgreSQL, the object store and Redis, and only the composition root (`wiring.py`) imports adapters. **[Updated C1, C12]** The future modules of Milestone 2 (Restoration, Digital Twin, Exhibit Publication) are now built.

![Figure 2: Component view of the Core API (C4 Level 3). Source: diagrams/c4_component_core.drawio](../diagrams/c4_component_core.png){width=100%}

**Table 8: Component catalog (Core API)**

| Component | Responsibility | Provided interface | Required interfaces | Owns data |
|---|---|---|---|---|
| API layer (routers) | Routing, request validation, mapping errors to problem+json, SSE streams | Public API `/api/v1`; internal worker API | Module `api.py` functions | none |
| Auth & Access | Login, JWT, role permissions, qualifications, separation-of-duties check, audit of denials **[C6]** | `authorize(actor, action)`, `require_independent` | Repository, Audit | USER |
| Artifacts & Media | Artifact records, sessions, captures, provenance and licence, QC ingest, catalog confirmation | artifacts `api.py` | Object store, Repository, Audit | ARTIFACT, INSPECTION_SESSION, CAPTURE |
| Analysis Orchestration | Accepts analysis requests, enforces idempotency, selects the provider, ingests results | analysis `api.py` | Jobs, Review, Repository, Audit | (via JOB) |
| Job Orchestrator | Transactional outbox, internal worker API, Job Reaper, SSE relay | jobs `api.py` | Job queue, event bus ports | JOB |
| Review & GF **[C1]** | Mask versions, editor uploads, GF decisions, approval records | review `api.py` | Audit, Repository | MASK_VERSION, APPROVAL_RECORD |
| Measurement | Measurements from GF-validated masks (pixels, NOT CALIBRATED) | measurement `api.py` | Review, Repository | MEASUREMENT, CONDITION_ASSESSMENT |
| Reports & GC **[C1, C3]** | Evidence bundle, cite-or-abstain verifier, GC, PDF export | reports `api.py` | Measurement, Twin, Jobs | CORPUS_SOURCE, REPORT, REPORT_VERSION |
| Restoration & GR **[C5, C12]** | Candidates inside the GF-validated mask; outside-mask check; GR | restoration `api.py` | Review, Jobs, Object store | RESTORATION_CANDIDATE |
| Twin & Mapping **[C9, C12]** | Twin import and validation, registration, readiness-triggered mapping | twin `api.py` | Review (events), Jobs | TWIN, REGISTRATION, MAPPING |
| Publication & GP **[C8, C12]** | Visitor packs, GP, signed package | publication `api.py` | Reports, Twin, signer port | VISITOR_PACK, EXHIBIT_PACKAGE |
| Audit & Provenance | Append-only, hash-chained events; chain verification | audit `api.py` | Repository | AUDIT_EVENT |
| Administration | Audit view, registry view, egress data-policy gate (`/policy/egress-check`), system status | admin router | Audit | none |
| Adapters | S3 (boto3), Redis, fixture registry, Ed25519 signer | port implementations | external libraries | none |

**Dependency rules.** A module imports another module only through its public `api.py`, no module reads another module's tables, and only adapters import database, storage or queue libraries. **[Updated]** These rules are enforced by two import-linter contracts and the architecture tests (Milestone 3, Section 7).

## 3.3 Dynamic views

**[Updated C15]** Five sequence views describe the flows as built. Figures 3 to 5 replace the three diagrams reused in Milestone 2; Figure 6 is the QAS-2 view; Figure 7 is new and shows the readiness-triggered 3D mapping **[C9]**. Notation: blue boxes are participants with dashed lifelines; solid arrows are requests, dashed grey arrows replies, dashed purple arrows asynchronous messages, orange arrows object-storage access, dashed frames loops. The legend is printed in each figure.

![Figure 3: Upload, quality control and catalog confirmation (FR-01, FR-02). Source: diagrams/seq_upload_qc.drawio](../diagrams/seq_upload_qc.png){width=100%}

**Table 9: Changes against the old Figure 3** — only the Field Technician uploads **[C11]**; quality control is an asynchronous job in the analysis worker; catalog confirmation is a workflow step, not "Gate 1" **[C1]**; a repeated upload of the same file returns the existing capture.

![Figure 4: Crack analysis with progress and first result wins (FR-03, QAS-1). Source: diagrams/seq_analysis.drawio](../diagrams/seq_analysis.png){width=100%}

**Table 10: Changes against the old Figure 4** — the AI mask is a *proposal*; correction creates a new mask version and validation is checkpoint GF by an independent reviewer **[C1]**; no severity grade is computed (severity is "Not Assessed" unless a professional records it; OI-8 resolved).

![Figure 5: Cited condition report and checkpoint GC (FR-07 to FR-09). Source: diagrams/seq_report_gc.drawio](../diagrams/seq_report_gc.png){width=100%}

**Table 11: Changes against the old Figure 5** — retrieval with pgvector and a local language model is deferred; a template drafter writes claims and a citation verifier marks every claim as supported or "examination required" **[C3]**; GC is decided by a lead conservator who is not the author **[C1]**.

![Figure 6: QAS-2 worker failure and recovery. Source: diagrams/seq_recovery.drawio](../diagrams/seq_recovery.png){width=100%}

An analysis worker crashes during a job. Its heartbeats stop, the Job Reaper finds the stale job and re-queues it as attempt 2, and a second worker resumes from the last checkpoint. The result write is idempotent, so a late result from attempt 1 cannot overwrite it. After a third failed attempt the job ends as FAILED and the user can resubmit. Review screens stay available throughout because the Core API runs in a separate process.

**Table 12: Tactics in Figure 6 (course names [1]) and their expected effect on QAS-2**

| Tag | Tactic (category) | How it is applied | Expected effect | Design value | Status after Milestone 3 |
|---|---|---|---|---|---|
| T1 | Heartbeat (detect faults) | Each worker reports a heartbeat every 5 s | A dead worker is noticed without waiting for a full job timeout | Stale after 20 s | Implemented |
| T2 | Monitor with Timestamp (detect faults) | The Job Reaper checks heartbeat timestamps every 10 s | Stale jobs are found automatically | Detection within 30 s | Implemented; worst case is exactly 30 s, one trial measured 30.18 s (M3 §6.2) |
| T3 | Retry (recover from faults) | The job is re-queued, maximum 3 attempts | The job continues without user action | Then FAILED with a clear event | Implemented (re-queue by XACK + XADD) |
| T4 | Spare (recover from faults) | Docker restart policy brings the crashed worker back as a cold spare | Capacity is restored | Restart within seconds | Implemented |
| T5 | Degradation (recover from faults) | Workers run in separate processes from the Core API; review screens stay usable | Browse and review keep working during the failure | Supports the ≥ 99 % success target | Implemented |
| T6 | Rollback (recover from faults) | The new attempt rolls back to the last completed-stage checkpoint | Finished work is not repeated | Only the remaining work is redone | Implemented |
| T7 | Transactions (prevent faults) | The result write is one transaction keyed by job id and attempt; the first result wins | No duplicated or overwritten results | Zero lost annotations | Implemented (stale attempt → 409) |
| T8 | Active redundancy (recover from faults) | Two analysis workers consume the same stream; the live one claims the job | No wait for the restart in T4 | A second worker takes the job at once | Implemented for workers; one Core API **[C13]** |

![Figure 7: Readiness-triggered 3D crack mapping (new). Source: diagrams/seq_mapping.drawio](../diagrams/seq_mapping.png){width=100%}

**[Updated C9]** Mapping starts exactly once, when the validated twin, the GF-validated masks and a verified registration all exist, in any arrival order. The `readiness_key` is unique in the database, so a repeated check returns the same mapping.

The governed workflow with all checkpoints is shown as an activity view in Figure 8.

![Figure 8: Governed workflow B1–B10 with the checkpoints GF, GC, GR, GP. Source: diagrams/governance_flow.drawio](../diagrams/governance_flow.png){width=85%}

## 3.4 Deployment view

![Figure 9: Deployment view (one host, Docker Compose). Source: diagrams/deployment.drawio](../diagrams/deployment.png){width=100%}

Development and the demonstration use the same Docker Compose definition, started with one command: `docker compose up --build`. Milestone 1 states that the team trains and tests on its own GPU and that cloud use needs permission before heritage images are uploaded, so no cloud service is used (ASR-4, ASR-6). **[Updated C10]** The Milestone 3 prototype runs on CPU with simulated inference latency; the GPU model of the workstation is still open (OI-2). Legend: shown in the figure; dashed frames are Docker networks; cylinders are data stores and volumes.

**Table 13: Deployment nodes and container mapping**

| Node | Execution environment | Containers | Purpose | Status |
|---|---|---|---|---|
| Developer laptops (5) | Docker Desktop (Windows needs WSL 2), CPU only | All ten containers | Development; demonstration | Used in M3 |
| GitHub | Hosted repository | Source, README, documents | Required submission channel | Repository to be created or reused by the team |
| Team GPU workstation (demonstration host) | Linux, Docker Engine and Compose, NVIDIA GPU (model to be recorded, OI-2) | Same Compose file | Real inference after the prototype | Planned (ADR-009, amended by ADR-019) |
| Backup drive | External disk kept offline | Nightly `pg_dump` and object-store mirror; daily audit chain head | Recovery after host loss | Not implemented (R12) |
| Exhibit screen **[C8]** | `exhibit` container on `exhibitnet` | exhibit runtime and the signed package | Visitor experience simulation; no network route to the platform | Built as a simulation |

**Table 14: Security controls in the deployment**

| Control | Where | Supports | Status |
|---|---|---|---|
| Only the web port exposed; core-api bound to 127.0.0.1 for tests | Caddy, Compose ports | QAS-3 | Implemented; TLS prepared, not used on localhost |
| Internal network for workers and data stores; `/internal/*` endpoints not routed through Caddy | Docker networks (`backnet` is `internal: true`) | QAS-3, QAS-8, BC-2 | Implemented |
| No outbound internet access for containers that handle heritage images | Docker network | ASR-6, QAS-8, BC-2 | Implemented; measured in QAS-8 |
| Secrets in per-environment `.env` files, never in the repository | Compose configuration | QAS-3 | Implemented |
| Immutable audit rows and frozen versions | PostgreSQL triggers **[C7]** | QAS-3 | Implemented |
| Write-once originals | Object store keys derived from SHA-256 **[C2]** | QAS-3 | Implemented in the application (no object lock in SeaweedFS) |

## 3.5 Data view

![Figure 10: Data view: main entities and relationships, as built. Source: diagrams/data_view.drawio](../diagrams/data_view.png){width=100%}

PostgreSQL is the only system of record. The object store holds binary files that rows reference by key and hash, and Redis holds only jobs and events that can be rebuilt from PostgreSQL. **[Updated C3]** No vector index is used in the prototype. **[Updated C7]** The schema is created with `create_all` plus integrity triggers; migrations are deferred.

**Table 15: Data ownership, storage and lifecycle**

| Data | Owner module | Store | Lifecycle and versioning | Integrity rule |
|---|---|---|---|---|
| USER | Auth & Access | PostgreSQL | Deactivated, never deleted while audit events refer to them | Passwords hashed with Argon2 |
| ARTIFACT, INSPECTION_SESSION, CAPTURE | Artifacts & Media | PostgreSQL + object store originals | Original written once; each inspection is a new session (epoch) | SHA-256 checked on upload; immutable original |
| ANALYSIS JOBS (JOB) | Job Orchestrator | PostgreSQL (state) + Redis (queue) | QUEUED, RUNNING, RETRYING, COMPLETED or FAILED | Unique idempotency key; first result wins |
| MASK_VERSION | Review & GF | PostgreSQL + object store masks | Each accepted edit is a new version (FR-04); frozen after GF **[C1]** | Mask hash stored; frozen versions read-only |
| MEASUREMENT | Measurement | PostgreSQL | Derived from exactly one GF-validated mask version; recomputed, never edited | Pixels, `calibrated = false` |
| APPROVAL_RECORD **[C1]** | Checkpoint modules | PostgreSQL | Append-only; one row per GF, GC, GR or GP decision | Actor, roles, time, decision, reason, subject hash |
| CORPUS_SOURCE | Reports & GC | PostgreSQL | Admitted with licence and verification flag (BC-4) | Only verified sources can support a claim |
| REPORT, REPORT_VERSION | Reports & GC | PostgreSQL + object store report files | Drafts until GC; frozen after approval (FR-09) | Every claim has a support status |
| AUDIT_EVENT | Audit & Provenance | PostgreSQL append-only table | Kept for the life of the system | hash = SHA-256(previous hash, event) |
| RESTORATION_CANDIDATE **[C5, C12]** | Restoration & GR | PostgreSQL + object store | Hypothesis; decided at GR; never used as measurement input (BC-1) | 0 pixels changed outside the mask, re-checked at GR |
| TWIN, REGISTRATION, MAPPING **[C9, C12]** | Twin & Mapping | PostgreSQL + object store | Twin versions; mapping created once per readiness key | Unique readiness key; geometry hash unchanged |
| VISITOR_PACK, EXHIBIT_PACKAGE **[C8, C12]** | Publication & GP | PostgreSQL + transfer volume | Draft until GP; frozen after approval | Ed25519 signature over the manifest hashes |

**Consistency decisions.** All writes for one command (for example a GF decision, the version freeze and the audit event) share one database transaction, so a record is never half-approved. Files are written to the object store before the row that references them, so a row never points to a missing file. The chain JOB → MASK_VERSION → APPROVAL_RECORD (GF) → MEASUREMENT → REPORT_VERSION → APPROVAL_RECORD (GC) links every line of an approved report back to the original image hash and the provider version.

# 4. Interface Specifications

There are three kinds of interface: a public REST API under `/api/v1` (OpenAPI 3.1, generated by FastAPI), an internal REST API used only by workers, and versioned JSON messages on Redis Streams and Server-Sent Events. Every error uses the problem+json format of RFC 9457 [6]. **[Updated]** Paths below are the ones implemented in the prototype; where Milestone 2 specified a different path, the Milestone 2 path is given in brackets.

## 4.1 Interface specification table

**Table 16: Interface specifications**

| ID | Provider → consumer | Endpoint / event | Mechanism | Request | Response | Authorisation | Errors | Req. |
|---|---|---|---|---|---|---|---|---|
| IF-01 | Auth & Access → Web App | `/auth/login` | POST | {username, password} | 200 {access_token, expires_in, roles} | none; **[C14]** MFA not implemented | 401, 429 locked | FR-10 |
| IF-02 | Artifacts & Media → Web App | `/artifacts` | POST | {accession_number, title, ...} | 201 artifact | museum curator | 400, 403, 409 duplicate | FR-01 |
| IF-03 | Artifacts & Media → Web App | `/artifacts/{id}/sessions` [M2: presigned upload URL] | POST | {label} | 201 session (new epoch) | field technician, museum curator | 403 | FR-01 |
| IF-04 | Artifacts & Media → Web App | `/sessions/{id}/captures` [M2: `/artifacts/{id}/captures`] | POST multipart | file + {source, licence, contributor, usage_notes} | 202 {capture, quality_job} or {duplicate: true} | **[C11]** field technician only | 413, 415 (content sniffing) | FR-01 |
| IF-05 | Artifacts & Media → Web App | `/captures/{id}` | GET | none | 200 {qc_status, qc{verdict, reasons}, recognition} | any staff role | 404 | FR-01 |
| IF-06 | Artifacts & Media → Web App | `/sessions/{id}/catalog-confirmation` [M2: `/gates/G1`] | POST | {identity, material} | 200 session | conservator, lead conservator | 403 | FR-02 |
| IF-07 | Analysis Orchestration → Web App | `/captures/{id}/analysis-jobs` | POST + header Idempotency-Key | none | 202 {job, created} | conservator, lead conservator | 403, 409 qc_failed / catalog_not_confirmed, 422 unsupported_input, 503 | FR-03 |
| IF-08 | Review & GF → Web App | `/mask-versions/{id}/gf` [M2: `/annotations/{id}/gates/G2`] | POST | {decision: accept, reject or requires_further_validation; reason} | 200 mask version (status, frozen) + effects | trained reviewer who is not the last editor **[C1]** | 403 forbidden_role / not_independent, 409 frozen | FR-04 |
| IF-09 | Job Orchestrator → Web App | `/jobs/{id}` and `/jobs/{id}/events` | GET; SSE stream | none | job; SSE job.progress, COMPLETED, FAILED | staff roles | 404 | FR-03, QAS-1 |
| IF-10 | Review & GF → Web App | `/captures/{id}/mask-versions` | GET, POST | POST edited mask (PNG) + note | 201 {version_no} | conservator, lead conservator | 409, 422 | FR-04, QAS-5 |
| IF-11 | Measurement → Web App | `/sessions/{id}/measurements` | GET | none | 200 [{values (px), calibrated: false}] | conservator, lead conservator, researcher | 404 | FR-05 |
| IF-12 | Reports & GC → Web App | `/reports/{id}/versions/{v}/decision` | POST | {decision, reason} | 200 {status, frozen} | **[C1]** lead conservator who is not the author or editor | 403, 409 frozen / unsupported_claims | FR-09 |
| IF-13 | Reports & GC → Web App | `/sessions/{id}/reports` | POST | none | 202 {report, job} | conservator, lead conservator | 409 gf_missing | FR-07, FR-08 |
| IF-14 | Auth & Access → Web App | `/users` | GET, POST, PUT | user and roles | 200 / 201 | administrator | 403, 409 | FR-10 |
| IF-15 | Audit → Web App | `/audit`, `/audit/verify` | GET | filters: actor, action, outcome | events; {valid, checked} | administrator, lead conservator | 403 | FR-10, QAS-3 |
| IF-16 | Restoration & GR → Web App **[C5, C12]** | `/captures/{id}/restorations`; GR: `/restorations/{id}/gr` | POST | none; decision {decision, reason} | 202 candidate + job; GR record | request: conservator; GR: lead conservator who did not request | 409, 422 outside-mask check failed | FR-13 |
| IF-17 | Twin & Mapping → Web App **[C9, C12]** | `/sessions/{id}/twin-requests`, `/twins/{id}/validation`, `/twins/{id}/registrations/{capture}`, `/sessions/{id}/mapping-readiness`, GET `/sessions/{id}/twin` | GET, POST | twin import, validation, registration | twin, mapping outcome | conservator, lead conservator, researcher (read) | 404, 409 | FR-14 |
| IF-18 | Core API → workers | `/internal/jobs/{id}/start`, heartbeat, result, failure | POST; service token | {attempt, stage, percent} or {outputs} | 200; 409 stale_attempt / already_completed | worker service token; internal network only | 401, 409 | QAS-2 |
| IF-19 | Core API → workers | Redis streams `jobs.analysis`, `jobs.twin`, `jobs.knowledge` [M2: analysis.requested ...] | Redis Streams, consumer group `workers` | job message (Section 4.4) | none (asynchronous) | internal network only | Retries, then FAILED | FR-03 |
| IF-20 | Core API → Web App | SSE event job.progress | Server-Sent Events | none | event schema (Section 4.4) | same as IF-09 | Reconnect | QAS-1 |
| IF-21 | Local LLM → Knowledge Worker | LLMProvider.generate | In-process call through the adapter | Retrieved passages only | Draft claims with passage ids | internal only | **[C3]** Deferred; the template drafter is used | FR-07, QAS-7 |
| IF-22 | Analysis Orchestration → Web App | `/evaluations` | POST, GET | {model, split_manifest} | run id; metrics | ML engineer / annotator | 403, 409 | Not built (TD-1) |
| IF-23 (new) | Publication & GP → Exhibit **[C8]** | Signed package on the transfer volume | File copy, one way | manifest + files + Ed25519 signature | none | pinned public key in the exhibit | Package rejected; last good package kept | FR-15 |
| IF-24 (new) | Administration → any outbound transfer | `/policy/egress-check` data-policy gate | POST | {artifact_id, destination} | 200 for internal destinations or public artifacts; 403 egress_blocked (audited) | authenticated staff | 403, 404 | ASR-6, QAS-8 |

## 4.2 Asynchronous job contract

Quality checks, analyses, twin work and report drafts are asynchronous jobs. The same contract applies to all of them.

- States: QUEUED → RUNNING → COMPLETED; RUNNING → RETRYING → RUNNING (at most 3 attempts); RETRYING → FAILED after the third failure. COMPLETED and FAILED are final.
- Idempotency: a client sends Idempotency-Key with IF-07. The same key returns the same job instead of creating a new one. Workers deliver results at least once; the first result per job wins and later or stale attempts receive 409.
- **[Updated]** Transactional outbox: the job row and its audit event are written in one transaction, and the stream message is sent only after the commit.
- Notification and polling: clients subscribe to IF-20 (SSE). If the stream drops, they reconnect or poll IF-09.
- Timeouts: a job with no heartbeat for 20 s is re-queued by the Job Reaper (sweep every 10 s). A job running longer than its time limit is failed with timeout.
- Back-pressure: when a stream exceeds its configured length, IF-07 returns 503 worker_unavailable with a Retry-After header.

## 4.3 Representative REST specifications

**IF-04: upload a capture (as built)**

```
POST /api/v1/sessions/0b1c.../captures
Authorization: Bearer <token>
Content-Type: multipart/form-data
  file=@2.png; source="The Met Open Access (object 544171)"; licence="CC0"

HTTP/1.1 202 Accepted
{ "capture": { "id": "b52c...", "sha256": "0880a657...b40e", "recognition": {"status": "recognized"} },
  "quality_job": { "id": "e810...", "status": "QUEUED" } }
```

**IF-08: GF decision**

```
POST /api/v1/mask-versions/a91f.../gf
{ "decision": "accept", "reason": "Outline matches the raking-light photograph." }

HTTP/1.1 200 OK
{ "id": "a91f...", "version_no": 2, "kind": "edited", "status": "validated", "frozen": true,
  "sha256": "…", "effects": [ ... ] }
```

The identifiers and hashes in these examples are illustrative.

## 4.4 Message and event schemas

```
// IF-19  stream "jobs.analysis"
{ "job_id": "7f1c...", "type": "crack_segmentation", "attempt": 1,
  "subject_type": "capture", "subject_id": "b52c...", "payload": { ... } }

// IF-20  SSE "job.progress"
{ "job_id": "7f1c...", "status": "RUNNING", "stage": "segmentation", "progress": 40, "attempt": 1 }
```

Consumers ignore unknown fields, and a breaking change creates a new version. Restricted heritage data is marked by the artifact's `data_classification`, so that the data-policy gate refuses to send it outside (BC-2, IF-24).

## 4.5 Error handling

```
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
{ "type": "about:blank", "status": 403, "code": "not_independent",
  "title": "You cannot decide a checkpoint on your own work" }
```

**Table 17: Error model**

| Status | Code | Meaning | Client behaviour | Audited |
|---|---|---|---|---|
| 400 / 422 | validation_error, unsupported_input | Invalid input, or an image the prototype cannot analyse | Show the message | No |
| 401 | unauthenticated | Missing or expired session | Sign in again | Yes |
| 403 | forbidden_role, not_independent **[C1]**, egress_blocked | The role lacks the permission, separation of duties, or blocked egress | Explain; no retry | Yes |
| 404 | not_found | Unknown id, or no right to know it exists | Show not found | No |
| 409 | qc_failed, catalog_not_confirmed, gf_missing, frozen, stale_attempt, already_completed, unsupported_claims | Step order, approved record, duplicate or late result | Reload and retry against the latest version | Yes for refused decisions |
| 413 / 415 | too_large, unsupported_media | File limit or file type (checked by content, not extension) | Fix the file | No |
| 429 | locked | Account locked after repeated failed sign-ins | Wait | Yes |
| 503 | worker_unavailable | Queue full | Retry after Retry-After | No |

# 5. Architecture Decision Records

Nine ADRs follow the template in Appendix A of the Milestone 2 instructions, which is based on Nygard's format [4]. ADR-001 and ADR-002 are Accepted: the team approved them on 20 November 2026. ADR-003 to ADR-009 are Proposed. **[Updated]** Ten further ADRs (ADR-010 to ADR-020) were written in Milestone 3 and are reproduced in the Milestone 3 document, Appendix A; they are **Proposed** and await team approval. Supersessions are recorded in the status column, not by silently editing the old records.

**Table 18: ADR index**

| ADR | Title | Status | Main ASRs and constraints |
|---|---|---|---|
| ADR-001 | Use a modular monolith with asynchronous workers | Accepted | ASR-2, BC-3, ASR-4, ASR-1, TC-4 |
| ADR-002 | Use FastAPI for the Core API | Accepted | TC-1 |
| ADR-003 | Process analysis asynchronously through a Redis Streams queue with progress events | Proposed (implemented) | ASR-4, QAS-1, QAS-2 |
| ADR-004 | Keep records and embeddings in one PostgreSQL database with pgvector, and files in MinIO | Proposed; **amended by ADR-011** (SeaweedFS) **and ADR-012** (pgvector deferred) | ASR-2, ASR-3, BC-4 |
| ADR-005 | Enforce the review gates with a state machine, immutable versions and a hash-chained audit log | Proposed; **gate list superseded by ADR-010** | BC-3 |
| ADR-006 | Use a cite-or-abstain retrieval pipeline with a local LLM behind an adapter | Proposed; **deferred for the prototype by ADR-012** | ASR-3, BC-2, ASR-6, TC-4 |
| ADR-007 | Feed the exhibit only through a one-way signed package | Proposed (implemented by ADR-017) | BC-2, ASR-6 |
| ADR-008 | Make analysis models pluggable through an AnalysisProvider registry | Proposed (implemented with fixtures by ADR-013) | ASR-1, TC-2 |
| ADR-009 | Deploy on the team's GPU workstation with Docker Compose; no cloud runtime | Proposed; **amended for Milestone 3 by ADR-019** (CPU prototype) | TC-4, BC-2, ASR-6, ASR-4, TC-5 |
| ADR-010 | Four checkpoints GF, GC, GR, GP with separation of duties | Proposed (M3) | BC-3, ASR-2 |
| ADR-011 | SeaweedFS as the S3 object store | Proposed (M3) | TC-5 |
| ADR-012 | Defer pgvector and the local LLM; template drafter + citation verifier | Proposed (M3) | ASR-3 |
| ADR-013 | Fixture providers recognised by filename + SHA-256 | Proposed (M3) | ASR-1 |
| ADR-014 | Restoration inside the GF-validated mask | Proposed (M3, revised) | FR-13, BC-1 |
| ADR-015 | Built-in authentication | Proposed (M3) | QAS-3 |
| ADR-016 | `create_all` + triggers, migrations deferred | Proposed (M3) | ASR-2 |
| ADR-017 | Exhibit simulated as an isolated container | Proposed (M3) | ASR-6 |
| ADR-018 | Readiness-triggered, idempotent 3D mapping | Proposed (M3) | ASR-4 |
| ADR-019 | CPU prototype with simulated latency | Proposed (M3) | TC-3, TC-4 |
| ADR-020 | Order-independent continuation through domain events | Proposed (M3) | ASR-4, FR-07 |

The records ADR-001 to ADR-009 below are unchanged from the Milestone 2 submission except for the status line and a "Later changes" line where a Milestone 3 ADR amends them.

## ADR-001: Use a modular monolith with asynchronous workers

| Field | Content |
|---|---|
| Status | Accepted |
| Date and deciders | 20 Nov 2026; approved by Team The Pharaohs |
| Context | Gate decisions, version freezes and audit events must commit together (ASR-2, QAS-3, BC-3). Analysis jobs take seconds to minutes and can fail (ASR-4, QAS-1, QAS-2). Analysis approaches will change (ASR-1, QAS-4). The team has five members and low-cost infrastructure (TC-4). Views: 3.1, 3.2, 3.4. |
| Alternatives considered | A. Layered monolith with ML in-process. Pros: simplest to build and deploy. Cons: long jobs hold API workers; a model crash stops review (fails ASR-4). B. Microservices (about eight services). Pros: strongest isolation and independent scaling. Cons: gates span services and need sagas; discovery, tracing and per-service CI exceed the team's capacity before Milestone 3. C. Event-driven, broker-centric. Pros: loose coupling, natural asynchrony. Cons: approval state spread across events; gate ordering is harder to guarantee and test. D. Modular monolith with asynchronous workers. Pros: one transaction for gates, isolated AI work, one Compose file. Cons: the API scales as one unit; module boundaries need enforcement. |
| Decision | Option D: one FastAPI process with enforced module boundaries, plus worker processes fed by a Redis queue (Section 2.3). |
| Rationale | It is the only option that scores well on both ASR-2 (single transaction) and ASR-4 (isolation of slow, failure-prone work) at a cost the team can carry (Section 2.2). |
| Consequences | Positive: simple deployment and testing; atomic gate transitions; workers scale independently; a module can later become a service. Negative: the API cannot scale per module; module boundaries can erode (risk R8); one database is a shared dependency. Follow-up: import-linter contracts for Milestone 3; revisit extraction only if load data shows the need. |
| Later changes | Implemented in Milestone 3; import-linter contracts in place. |

## ADR-002: Use FastAPI for the Core API

| Field | Content |
|---|---|
| Status | Accepted |
| Date and deciders | 20 Nov 2026; approved by Team The Pharaohs |
| Context | Milestone 1 left technology open (TC-1). The API shares data models with Python analysis workers, needs OpenAPI documentation for Section 4, and needs asynchronous I/O for progress events (QAS-1) [9]. Views: 3.1, 3.2. |
| Alternatives considered | A. Django + Django REST Framework. Pros: built-in authentication, admin and migrations. Cons: heavier; SSE and async are less natural. B. Node.js (NestJS). Pros: same language as the frontend. Cons: a second backend language next to Python ML code. C. FastAPI + SQLAlchemy 2 + Alembic. Pros: same language as the workers, OpenAPI generated from code, native async. Cons: no built-in admin or authentication. |
| Decision | Option C: FastAPI with Pydantic 2, SQLAlchemy 2 and Alembic. |
| Rationale | One language across API and workers, and an interface contract generated from code so the documentation cannot drift. |
| Consequences | Positive: shared schemas between API and workers; always-current OpenAPI. Negative: authentication and role checks must be built by the team (risk R10). Follow-up: use vetted libraries for password hashing and tokens; decide between built-in authentication and an identity provider (OI-3). |
| Later changes | OI-3 resolved by ADR-015 (built-in authentication). Alembic migrations deferred by ADR-016. |

## ADR-003: Process analysis asynchronously through a Redis Streams queue with progress events

| Field | Content |
|---|---|
| Status | Proposed (implemented in Milestone 3) |
| Date and deciders | 20 Nov 2026; proposed, decision pending the team's review |
| Context | QAS-1 requires progress within 1 s and results p95 ≤ 8 s. QAS-2 requires recovery within 60 s without losing uploads or annotations. Redis Streams provide consumer groups and pending-entry tracking [10]. Views: 3.1, 3.3. |
| Alternatives considered | A. Synchronous HTTP call to a model server. Pros: simple. Cons: request timeouts, no recovery, API workers blocked. B. RabbitMQ with Celery. Pros: mature routing and retries. Cons: another broker to operate; per-stage retry and checkpoint control is harder. C. Redis Streams consumer groups with a Job Reaper; progress through Redis pub/sub relayed as Server-Sent Events. Pros: one small component for queue and events; explicit retry control. Cons: Redis becomes a dependency for new jobs. |
| Decision | Option C; polling of the job status endpoint remains as a fallback for clients without SSE. |
| Rationale | At-least-once delivery with idempotent result writes meets QAS-2, and pushed events give the 1 s progress update of QAS-1. |
| Consequences | Positive: lightweight stack; the API answers in milliseconds; workers scale separately. Negative: every handler must be idempotent; Redis is a single point of failure for new jobs (risk R11). Follow-up: enable AOF; rebuild queues from PostgreSQL job rows at start-up; measure QAS-1 and QAS-2 in Milestone 3. |
| Later changes | Measured in Milestone 3 (Section 6). A transactional outbox was added. |

## ADR-004: Keep records and embeddings in one PostgreSQL database with pgvector, and files in MinIO

| Field | Content |
|---|---|
| Status | Proposed; **amended by ADR-011 and ADR-012** |
| Date and deciders | 20 Nov 2026; proposed, decision pending the team's review |
| Context | Records, versions and audit need relational integrity and transactions (ASR-2). Retrieval needs vector search over a small verified corpus (ASR-3, BC-4). Originals must be stored read-only with a hash. Views: 3.1, 3.5. |
| Alternatives considered | A. PostgreSQL plus a separate vector store (FAISS or Qdrant). B. MongoDB with files in GridFS. C. PostgreSQL 16 with pgvector and full-text search; MinIO (S3 API) with object lock for files [7]. |
| Decision | Option C. |
| Rationale | The corpus is small enough for pgvector, and keeping embeddings next to claims gives referential integrity for citations (QAS-7). |
| Consequences | Positive: one backup, one access-control model, transactional citations, locked originals. Negative: vector search competes with transactional load. Follow-up: move vector search out if retrieval p95 exceeds 500 ms in testing; read-only database role for the Knowledge Worker. |
| Later changes | ADR-011: SeaweedFS replaces MinIO (S3 API kept, so the adapter is unchanged). ADR-012: pgvector deferred while no retrieval model is used. |

## ADR-005: Enforce the review gates with a state machine, immutable versions and a hash-chained audit log

| Field | Content |
|---|---|
| Status | Proposed; **gate list superseded by ADR-010** (the integrity mechanisms are kept) |
| Date and deciders | 20 Nov 2026; proposed, decision pending the team's review |
| Context | BC-3 made three human review gates mandatory, and FR-04 and FR-09 require every accepted edit and decision to be kept with its version. QAS-3 requires unauthorised attempts to be rejected and logged within 1 s and every record to pass an integrity check; QAS-5 needs undo. Views: 3.2, 3.3, 3.5. |
| Alternatives considered | A. Mutable rows with a free-text log table. B. Full event sourcing. C. Blockchain ledger. D. Gate state machine, copy-on-write versions frozen after approval, append-only hash-chained audit table, object lock on originals. |
| Decision | Option D. Each audit row stores hash = SHA-256(previous hash, event); the application has no UPDATE or DELETE rights on audit rows or frozen versions. |
| Rationale | Gate rules sit in one place, version history gives undo and traceability, and tampering is detectable through IF-15. |
| Consequences | Positive: verifiable integrity; traceability from any report line to the original image hash. Negative: storage growth; tamper-evident but not tamper-proof against a database superuser (risk R9). Follow-up: export the chain head daily; the team decides whether the approver must differ from the editor (OI-10). |
| Later changes | ADR-010: four checkpoints GF, GC, GR, GP; OI-10 resolved: nobody decides a checkpoint on their own work. Immutability enforced by database triggers (ADR-016). |

## ADR-006: Use a cite-or-abstain retrieval pipeline with a local LLM behind an adapter

| Field | Content |
|---|---|
| Status | Proposed; **deferred for the prototype by ADR-012** |
| Date and deciders | 20 Nov 2026; proposed, decision pending the team's review |
| Context | FR-07 and ASR-3 require cited assessments and a request for expert examination when evidence is insufficient (QAS-7). BC-2 and ASR-6 forbid sharing heritage data with external services without permission (QAS-8), and TC-4 requires low-cost infrastructure. |
| Alternatives considered | A. Free-form generation by a hosted LLM API. B. Fixed report templates only. C. Retrieval-augmented generation [8] with typed claims, a citation check per claim and abstention, using a local model through an LLMProvider adapter. |
| Decision | Option C. |
| Rationale | Only supported claims reach a report, abstention is a normal result, and the adapter allows a model change without touching the Reports module. |
| Consequences | Positive: QAS-7 met by design; no heritage data leaves the institution. Negative: a local model is slower and less fluent; the citation check adds latency. Follow-up: build the 30 unsupported and 50 supported test questions of QAS-7. |
| Later changes | ADR-012: in the prototype a template drafter replaces the language model; the citation verifier and abstention are kept. QAS-7 not measured. |

## ADR-007: Feed the exhibit only through a one-way signed package

| Field | Content |
|---|---|
| Status | Proposed (implemented by ADR-017) |
| Date and deciders | 20 Nov 2026; proposed, decision pending the team's review |
| Context | The talking statue and hologram (FR-15) are for a public space. A public device must not reach restricted records (BC-2, ASR-6, QAS-8). |
| Alternatives considered | A. The kiosk calls the Core API live. B. A separate public read-only API. C. An offline package of approved content, signed (Ed25519) and copied one way. |
| Decision | Option C. |
| Rationale | A compromised kiosk cannot reach the platform, and the exhibit has no dependency on the platform network. |
| Consequences | Positive: strong isolation and reliable demonstrations. Negative: content can be stale until the next package; signing keys must be managed; use of an external speech service still needs permission under BC-2 (OI-5). |
| Later changes | ADR-017: implemented as an isolated container with a pinned key, the last good package and L0–L3 degradation; checkpoint GP before any package is built. |

## ADR-008: Make analysis models pluggable through an AnalysisProvider registry

| Field | Content |
|---|---|
| Status | Proposed (implemented with fixtures by ADR-013) |
| Date and deciders | 20 Nov 2026; proposed, decision pending the team's review |
| Context | Damage categories and analysis approaches will change (ASR-1, TC-2). QAS-4 limits such a change to 2 person-days without redesigning review or reporting. QAS-6 and FR-11 need every result linked to the model version that produced it. |
| Alternatives considered | A. Call the chosen model directly in worker code. B. A separate model-serving server (TorchServe or Triton). C. Strategy pattern: an AnalysisProvider interface with a registry keyed by name@version. |
| Decision | Option C. |
| Rationale | A new model is one class plus one registry entry, and every annotation records the provider version used. |
| Consequences | Positive: meets QAS-4; providers are easy to replace with fakes in tests. Negative: all providers must fit one interface. Follow-up: a timed "add a second model" exercise as modifiability evidence. |
| Later changes | ADR-013: the registered providers return prepared fixtures for six demo photographs recognised by filename and SHA-256; any other image is refused with a clear message. The timed exercise was not run (QAS-4 not measured). |

## ADR-009: Deploy on the team's GPU workstation with Docker Compose; no cloud runtime

| Field | Content |
|---|---|
| Status | Proposed; **amended for Milestone 3 by ADR-019** |
| Date and deciders | 20 Nov 2026; proposed, decision pending the team's review |
| Context | TC-4 requires free or low-cost infrastructure and the team's own computing resources; cloud use needs permission before heritage images are uploaded (BC-2, ASR-6). TC-5 requires a demonstrable prototype in an agreed controlled environment. |
| Alternatives considered | A. Public cloud with managed services. B. Kubernetes on team machines. C. Docker Compose on the team's GPU workstation, with laptops as fallback. |
| Decision | Option C. |
| Rationale | It satisfies TC-4, TC-5 and BC-2 and gives the single-command start that Milestone 3 requires. |
| Consequences | Positive: no recurring cost; data stays on team-controlled hardware; identical development and demonstration environments. Negative: one host limits availability (risk R12); GPU capacity depends on the workstation (OI-2). Follow-up: nightly backups and a documented restore drill; record the GPU model and memory. |
| Later changes | ADR-019: the Milestone 3 prototype runs on CPU (laptops) with simulated inference latency; the GPU workstation remains the target. |

# 6. Requirements Traceability Matrix

Each quality attribute scenario maps to the architectural elements, tactics and decisions that address it. **[Updated]** The last column now states the Milestone 3 verification result (details in the Milestone 3 document, Section 6).

**Table 28: Traceability from scenarios and constraints to the architecture**

| Scenario | ASR | Architectural elements | Patterns | Tactics | Diagrams | ADRs | Design rationale | Verification (status after Milestone 3) |
|---|---|---|---|---|---|---|---|---|
| QAS-1 Performance | ASR-4 | Web App, Core API (Analysis Orchestration, Job Orchestrator), Job Broker, Analysis Worker | Asynchronous competing consumers; publish-subscribe | Introduce Concurrency; Prioritize; Bound Queue Sizes; Limit Event Response | Fig. 1, 4, 9 | ADR-001, ADR-003, ADR-008, ADR-019 | Slow inference never blocks the request path, and the user sees progress at once | Measured: progress and long requests met; result p95 **not met** with 2 workers (21.23 s), met with 10 (4.50 s) |
| QAS-2 Availability | ASR-4 | Analysis Worker, Job Reaper, Job Broker, restart policy | Competing consumers | Heartbeat; Monitor, Timestamp; Retry; Spare; Degradation; Rollback; Transactions; Active redundancy (T1 to T8) | Fig. 6, 9 | ADR-001, ADR-003, ADR-005 | Failures are detected and retried automatically; saved data lives in PostgreSQL and the object store, not in workers | Measured: recovery, no loss and browse met; detection **not met** as measured (max 30.18 s, 1 of 20 trials) |
| QAS-3 Security / integrity | ASR-2 | Auth & Access, checkpoint modules, Audit, database triggers, Reverse Proxy | State machine; reverse proxy as gateway | Authenticate; Authorize; separation of duties; Limit Exposure; Verify Message Integrity; Transactions; Maintain Audit Trail | Fig. 2, 3, 5, 10 | ADR-002, ADR-005, ADR-010, ADR-015 | Every command is authorised and audited in the same transaction that changes state | Measured: met (50/50 rejected and logged, max 0.090 s) |
| QAS-4 Modifiability | ASR-1 | Provider ports, fixture adapters, workers | Strategy + adapter; modular monolith | Encapsulate; Restrict Dependencies; Use an Intermediary; Runtime Registration | Fig. 2 | ADR-001, ADR-008, ADR-013 | A new model touches only the provider and the registry | Not measured (structure verified by conformance tests) |
| QAS-5 Usability | ASR-2 (rank 7 requirement) | Web App mask editor, mask versions | Component-based SPA | Cancel / Undo; Task model; Feedback | Fig. 4, 10 | ADR-005 | Corrections never edit approved data, so undo is safe | Not measured |
| QAS-6 Testability | ASR-5 | Evaluation Runner (not built), provider versions | Repository; Strategy | Limit Nondeterminism; Sandbox; Specialized Test Interfaces | Fig. 1, 10 | ADR-008 | Evaluations are repeatable because data, code and model versions are pinned | Not measured (TD-1) |
| QAS-7 Trustworthiness | ASR-3 | Knowledge Worker, Reports & GC, citation verifier | Pipe-and-filter | Bound Execution Times; Degradation (abstain) | Fig. 5, 10 | ADR-006, ADR-012 | Only supported claims reach a report; weak evidence leads to "examination required" | Not measured (ADR-012) |
| QAS-8 Data protection | ASR-6 | Reverse Proxy, internal Docker network, data-policy gate, Exhibit Publication | Reverse proxy as gateway; ports and adapters | Limit Access/Exposure; Separate Entities; Authorize Actors; Maintain Audit Trail | Fig. 1, 9 | ADR-006, ADR-007, ADR-009, ADR-017 | Restricted data has no network path out of the host, and every release is an authorised, audited action | Measured: met (gate 20/20, network 20/20) |

# 7. Risks and Open Issues

The largest risks concern evidence rather than software. There is no validated benchmark on stone statues, real labelled damage images are scarce, and no conservator advisor has been identified (OC-1).

## 7.1 Risk register

**Table 29: Architecture risk register** (P = probability, I = impact; owners are roles). **[Updated]** The last column records the status after Milestone 3; new risks from the Milestone 4 ATAM are listed there (RK1–RK9 = R20–R28).

| ID | Description | P | I | Priority | Mitigation | Status after Milestone 3 |
|---|---|---|---|---|---|---|
| R1 | Crack models perform poorly on Egyptian stone statues | H | H | High | Fixed real, artifact-level test set; classical baseline; per-material results | Open (no model in the prototype) |
| R2 | Real labelled damage images are scarce or biased | H | H | High | Record class and material balance; keep synthetic images out of the test set | Open |
| R3 | Inaccurate measurements | M | H | High | Units only with a scale reference; uncertainty stored with every value | Mitigated: pixels marked NOT CALIBRATED |
| R4 | Unsupported conservation guidance | M | H | High | Cite-or-abstain pipeline and citation check | Mitigated in the prototype by the citation verifier |
| R5 | Loss of evidence provenance | L | H | Medium | Content hashes, write-once originals, versions, foreign-key chain | Mitigated (triggers, SHA-256, audit chain) |
| R6 | GPU capacity too low for QAS-1 | M | H | High | Measure latency early; smaller model; separate queues | Open, raised: QAS-1 result time depends on the worker count (M3 §6.1) |
| R7 | Dependence on external services (future speech service) | M | M | Medium | Adapters; local defaults; permission under BC-2 | Open; prototype uses prepared narration |
| R8 | Module boundaries erode inside the monolith | M | M | Medium | import-linter rules; boundary review in pull requests | Mitigated: 2 contracts + architecture tests |
| R9 | Audit chain altered by a database superuser | L | M | Low | Separate superuser credentials; daily export of the chain head | Accepted |
| R10 | Security defects in team-built authentication | M | H | High | Vetted libraries; deny by default; QAS-3 suite | Reduced: QAS-3 found and fixed one defect (unaudited unauthenticated attempts) |
| R11 | Redis outage stops new jobs | L | M | Low | AOF persistence; queues rebuilt from PostgreSQL | Accepted |
| R12 | Loss of the single demonstration host | M | M | Medium | Nightly backups; restore drill; laptop fallback | Open: no backups yet |
| R13 | Integration problems between workers and the API | M | M | Medium | Versioned message schemas; contract tests on IF-18 and IF-19 | Mitigated: integration tests |
| R14 | Heavy 3D reconstruction workload | H | M | Medium | Separate twin worker and queue | Deferred: twin from fixtures **[C12]** |
| R15 | Data rights or privacy breach | L | H | Medium | No outbound access, data-policy gate, classification, local model | Mitigated: QAS-8 measured |
| R16 | Inconsistent copies of project documents | H | M | Medium | Official Milestone 1 PDF is the baseline | Addressed by the updated Milestone 1 and 2 documents |
| R17 | Proposed decisions not approved in time | M | M | Medium | Team review before submission | Open: ADR-003 to ADR-020 await approval |
| R18 | No conservator advisor (OC-1) | H | H | High | Contact faculty and museum conservation departments | Open |
| R19 | Schedule pressure for Milestone 3 | H | M | Medium | Milestone 3 limited to the "Yes" requirements | Closed (Milestone 3 delivered) |

## 7.2 Assumptions

**Table 30: Assumptions**

| ID | Assumption | Mitigation if wrong | Status |
|---|---|---|---|
| A1 | The team GPU workstation can host the demonstration | Demonstration on a laptop | Changed: the prototype runs on laptops (ADR-019) |
| A2 | The verified reference corpus stays below about 10,000 text chunks | Revisit ADR-004 (separate vector store) | Unchanged |
| A3 | Storing restricted images on team-controlled hardware is permitted | Deployment moves to an institution machine | Unchanged; the demo uses public CC0 images |
| A4 | The future hologram display accepts standard HDMI input | The exhibit design changes | Unchanged; screen simulation only |
| A5 | Capture images up to 4096 × 4096 px are enough for damage analysis | Workers tile larger images | Unchanged; QC timed on 4096² images in QAS-1 |

## 7.3 Open issues

**Table 31: Open issues**

| ID | Question | Status after Milestone 3 |
|---|---|---|
| OI-1 | Which engine for the Exhibit App? | Partly resolved: screen simulation (ADR-017); hardware engine open |
| OI-2 | Exact GPU model and memory of the team workstation | Open |
| OI-3 | Build authentication in the API, or run an identity provider? | Resolved for the prototype: built-in (ADR-015) |
| OI-4 | Which annotation tool: CVAT or Label Studio? | Open (outside the prototype) |
| OI-5 | May the talking statue use the external speech service? | Open; prepared narration only |
| OI-6 | Contribution table and approval of the ADRs | Responsibilities assigned (see the end of this document); ADR-003 to ADR-020 await team approval |
| OI-7 | The Milestone 1 copy in the repository differs from the official PDF | Addressed: updated Milestone 1 document (duplicate FR-15 removed) |
| OI-8 | The reused analysis diagram returned a severity grade | Resolved: severity "Not Assessed" unless a professional records it; diagram replaced |
| OI-9 | Which roles may upload? | Resolved: Field Technician only **[C11]** |
| OI-10 | Should the editor be prevented from approving their own work? | Resolved: yes, at GF, GC, GR and GP **[C1]** |
| OI-11 (new) | Restoration on the raw B2 mask, or inside approved masks? | Resolved in the prototype: inside the GF-validated mask, as FR-13 requires (ADR-014) |

# References

[1] L. Bass, P. Clements, and R. Kazman, *Software Architecture in Practice*, 4th ed. Boston, MA, USA: Addison-Wesley, 2021.

[2] M. Richards and N. Ford, *Fundamentals of Software Architecture*, 2nd ed. Sebastopol, CA, USA: O'Reilly Media, 2025.

[3] S. Brown, "The C4 model for visualising software architecture." Available: https://c4model.com

[4] M. Nygard, "Documenting architecture decisions," Cognitect blog, Nov. 2011.

[5] P. Kruchten, "The 4+1 view model of architecture," *IEEE Software*, vol. 12, no. 6, pp. 42–50, Nov. 1995.

[6] M. Nottingham, E. Wilde, and S. Dalal, "Problem details for HTTP APIs," IETF RFC 9457, Jul. 2023.

[7] pgvector: open-source vector similarity search for Postgres. Available: https://github.com/pgvector/pgvector

[8] P. Lewis et al., "Retrieval-augmented generation for knowledge-intensive NLP tasks," in *Proc. NeurIPS*, 2020.

[9] FastAPI documentation. Available: https://fastapi.tiangolo.com

[10] Redis documentation, "Redis Streams." Available: https://redis.io/docs/latest/develop/data-types/streams/

[11] The Pharaohs, "The Pharaohs' Twinverse, Milestone 1: Proposal and architectural requirements," CSE4203, Oct. 2026 (and its updated version, Dec. 2026).

[12] N. M. Hassan, "CSE4203 Principles of Software Architecture: Project deliverables (Milestones 2, 3 and 4)," course document, 2026.

[13] The Pharaohs, "StatueTwin, Milestone 3: Architectural prototype," CSE4203, Dec. 2026 (source of changes C1–C14).

# Team and contributions of this update

!include ../_team/M2.md
