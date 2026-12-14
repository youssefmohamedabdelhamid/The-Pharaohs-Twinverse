# StatueTwin course presentation: compliance and feedback checklist

Deck: `The Pharaohs_StatueTwin.pptx` (38 slides, PDF copy alongside), built by `build_pptx.py`.
Course: CSE4203 Principles of Software Architecture, Team The Pharaohs, December 2026.

Sources: the course milestone requirements, the four milestone documents (original and revised),
the running prototype with its measured evidence, and the parts of Dr. Nada's comments that apply
to a software architecture course presentation.

## 1. Milestone compliance (requirement → slide)

### Milestone 1: requirements

| Requirement | Slide |
|---|---|
| Overview, problem, objectives, scope | 2 |
| Stakeholders and concerns (S1–S9) | 3 |
| System context (C4 Level 1) | 4 |
| Functional requirements with MoSCoW (original priority kept; M3 status and later ADR changes in a separate column) | 5 |
| Eight measurable QASs with complete response measures | 6 |
| Constraints (TC, BC, OC) and prioritised ASRs | 7 |
| Utility tree (ranked) and competing quality attributes | 8 |

### Milestone 2: architecture design

| Requirement | Slide |
|---|---|
| Style comparison (A–D) and selection rationale (ADR-001, Accepted) | 9 |
| System block diagram B1–B10 with GF, GC, GR, GP, parallel branch, optional restoration, offline exhibit (full slide, reference style) | 10 |
| Modular monolith + asynchronous workers: C4 container view | 11 |
| C4 component view (ports and adapters, rules R1, R2, R7) | 12 |
| Patterns and tactics by quality attribute | 13 |
| Dynamic view 1: analysis with progress (QAS-1) | 14 |
| Dynamic view 2: worker crash and recovery (QAS-2) | 15 |
| Deployment view (three networks, ten containers, volumes) | 16 |
| Data view | 17 |
| Interfaces and error handling | 18 |
| ADR-001 to ADR-009: rejected alternatives, consequences, statuses | 19 |
| Requirements Traceability Matrix (QAS → ASR → elements → tactics → ADRs → verification) | 20 |
| Security, risks and open issues | 21 |

### Milestone 3: prototype and evidence

| Requirement | Slide |
|---|---|
| Actual prototype; single-command Docker deployment; GitHub, README, test commands | 22 |
| At least three Must use cases end to end (six shown) with genuine screenshots | 23 |
| Tactics T1–T13 and communication mechanisms | 24 |
| Architecture-to-code mapping | 25 |
| Conformance and erosion prevention; automated test results | 26 |
| Design changes C1–C16 (M2 design versus M3) and new ADR-010 to ADR-020 (all Proposed) | 27 |
| QA experiment results, each with its run date and Docker memory setting | 28 |
| Interpretation of the experiments (charts with correct per-run configuration) | 29 |
| Live demonstration plan | 30 |

### Milestone 4: evaluation

| Requirement | Slide |
|---|---|
| Lightweight ATAM steps and prioritised utility tree S1–S14 | 31 |
| Scenario analysis S1, S3, S4 (approaches, evidence, SP, TO, risks, non-risks) | 32 |
| Scenario analysis S6, S8, S11 | 33 |
| Sensitivity points SP1–SP6 and trade-off points TO1–TO6 | 34 |
| Risks RK1–RK10, non-risks and risk themes | 35 |
| Prioritised technical debt TD-1 to TD-11 | 36 |
| Evolution scenario E1 with element impact and effort (≈ 30 person-days) | 37 |
| Conclusions and limitations | 38 |

## 2. Corrections requested for this revision

| Correction | Resolution |
|---|---|
| Missing RTM | Added (slide 20), updated with M3 verification |
| Missing architecture-to-code mapping | Added (slide 25), from M3 §7.1 |
| Weak ADR explanations | ADR table now gives the rejected alternative with its reason and the main consequence (slides 19, 27); full text in the notes and the ADR documents |
| Incomplete QAS response measures | All eight QASs show the complete M1 response measure (slide 6) |
| Experiment dates and memory configurations | Each result row shows its own run date and Docker memory: repeated runs 11 Dec, 4 GB; QAS-8 10–11 Dec, 1.9 GB (slide 28). Chart notes give the configuration per worker count: 2 workers 4 GB, 5 workers 1.9 GB, 10 workers 4 GB (slide 29) |
| ATAM scenario analysis too short | Six analysed scenarios over two slides, with approaches, evidence, sensitivity/trade-off points, risks and non-risks (slides 32, 33) |
| Omitted risks and technical debt | All ten M4 risks (RK1–RK10), non-risks, themes and all eleven debt items (slides 35, 36) |
| Upside-down 3D viewer screenshots | Removed. The deck uses only upright, genuine prototype screenshots (mask editor, approved condition report). See note in section 4 |
| Original requirements versus later changes | FR slide keeps the original MoSCoW priority and lists the M3 status with the ADR that changed it (slide 5); design-change slide contrasts the M2 design with the M3 prototype (slide 27) |
| Preserve actual results, limitations and ADR statuses | Unmet results stay "Not met"; thresholds unchanged; ADR-001/002 Accepted, ADR-003 to ADR-020 Proposed; limitations on slide 38 |

## 2a. Final accuracy pass (14 Dec 2026)

| Correction | Resolution |
|---|---|
| FR-13 history | Slide 5 notes: the original M1 FR-13 already limited restoration to approved damaged areas; the raw-mask idea was a later design question (U1), settled by ADR-014 (Proposed) |
| QAS-8 origin | Slide 6 chip: QAS-1 to QAS-7 from M1, QAS-8 introduced in M2 with ASR-6 |
| Fixtures | Slides 1, 2, 10 and 38 state that all AI outputs (crack masks, restoration, 3D twin, twin scale) are fixture-backed |
| HTTPS vs HTTP | Slides 4, 11, 16 and 22: HTTPS is the intended deployment (TLS prepared in Caddy); the local demonstration uses plain HTTP on localhost:8080 and :8090 |
| Slide 22 commands | Match the README: clone, `cd The-Pharaohs-Twinverse`, optional `.env`, `docker compose up --build`; PowerShell venv, `cd backend; lint-imports ...; cd ..`, e2e and integration commands |
| Slide 29 stale-threshold proposal | 15 s + 5 s = 20 s theoretical bound; marked as TD-5 proposal, not implemented or measured |
| Slide 29 worker count | "10 workers met 8 s in the tested 4 GB setup"; notes say 4 GB is not a general minimum |
| Slide 37 evolution | Banner shows Scenario E1: 10 → 100 concurrent conservators across five museums |
| Team contributions | Slide 1 lists each member with ID and assigned prototype responsibility; notes give upload status without claiming unfinished work |
| Diagrams 10–17 | Crack-layer edge rerouted on slide 10; sequence view 1 reduced to 12 messages with wider spacing; larger labels on slides 11–17 |
| Unchanged | Measured results, thresholds, ADR statuses, ATAM findings and limitations |

## 3. Applicable instructor feedback (Dr. Nada)

| Feedback | Resolution |
|---|---|
| Simple, concise slides with short points | One idea per slide; short table cells; explanations moved to speaker notes |
| Abstract, clear, readable diagrams | Context, container, component, two sequence, deployment and data views redrawn natively at readable size (≥ 10 pt labels); full draw.io sources referenced in the notes |
| Correct notation, connections, arrow directions, legends | Every diagram has a legend; arrow styles distinguish request, reply, asynchronous message, object storage and one-way package; C4 notation for persons, systems and containers |
| Explain objectives, scope, decisions, trade-offs, results, limitations | Slides 2, 9, 19, 27, 34, 28–29 and 38 respectively |
| Consistency between requirements, architecture, implementation and evaluation | Same IDs throughout (FR, QAS, ASR, B1–B10, ADR, T, SP, TO, RK, TD); RTM (20) and mapping (25) connect them |
| No overlapping text or unreadable labels | All 38 slides rendered at 1600×900 and inspected; overlaps and clipping fixed. Tables use 14–15 pt body text (the practical maximum for 9–12-row tables on one slide), cards and bullets 15–18 pt, diagram boxes 13 pt, sequence messages 12 pt, edge labels 10.5–11.5 pt; secondary details are in the speaker notes |
| Navy, gold and cream identity | Kept |

Not applied because they concern the graduation project rather than this course: UML use case,
class, state machine and extra activity diagrams; AI model details; dataset evaluation; research
methodology; project management content. None of these appear in the deck.

## 4. Known prototype display defect (disclosed, not fixed)

The prototype's 3D viewer (web twin view and exhibit) shows the twin model upside down. The
screenshots `docs/screenshots/12_*` and `22_*` to `25_*` show this. They are not used in the
deck. Fixing it would change the prototype source, which was out of scope for this revision.

## 5. Scope of this revision

Only presentation files changed: `docs/presentation/build_pptx.py`, the PPTX, the PDF, this
checklist, and the copy in `Presentation/`. The prototype, source code, milestone documents and
experiments were not changed.
