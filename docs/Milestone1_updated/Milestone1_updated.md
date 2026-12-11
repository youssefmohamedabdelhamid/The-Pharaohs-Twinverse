---
title: "StatueTwin (The Pharaohs' Twinverse) — Milestone 1: Proposal and Architectural Requirements, updated after Milestones 2 and 3"
milestone: "Milestone 1 — Proposal & Architectural Requirements (updated version 1.2)"
date: "11 December 2026"
---

# Revision note

This is the Milestone 1 document brought up to date with the decisions taken in Milestone 2 and the prototype built in Milestone 3. The original submission (October 2026, file `Milestone1 & Proposal.pdf`) is kept unchanged as the graded record; this version does **not** replace it.

**How to read this version.** Text that is unchanged from the original is reproduced as submitted. Every change is listed in the table below and is marked in the body with **[Updated]** and the change number. The project was named *The Pharaohs' Twinverse* in Milestones 1 and 2; the prototype and the later documents use the name **StatueTwin** for the same project.

| # | Where | Original Milestone 1 | Updated | Source of the change |
|---|---|---|---|---|
| U1 | Scope (Proposal, §1, §4) | Image restoration, 3D reconstruction and the talking statue are future extensions | Demonstrated in the prototype as *fixture-backed* stages: restoration hypothesis, 3D documentation twin with a crack layer, and an offline exhibit screen with prepared narration. No AI model is trained or run | M3 change C12; ADR-013, ADR-017, ADR-018 |
| U2 | Review gates (Proposal, BC-3, FR-02/04/09, ASR-2) | Three human review gates: confirm artifact and material, review the annotation, approve the report | Four human checkpoints with separation of duties: **GF** (validate the crack mask), **GC** (approve the condition record), **GR** (review a restoration hypothesis), **GP** (approve visitor content). Catalog confirmation stays a required workflow step but is no longer a gate | M3 change C1; ADR-010 |
| U3 | Roles (Proposal, §2, FR-01) | Five primary roles; conservator or field technician may upload | Seven prototype roles: Field Technician, Conservator, **Lead Conservator** (decides GC and GR), Museum Curator (decides GP), Researcher, ML Engineer / Annotator, Administrator. **Only Field Technicians upload** | M3 change C11; resolves M2 OI-9 |
| U4 | FR table | FR-15 printed twice; "In M3 prototype" column was a plan | Duplicate FR-15 removed (the second, current wording is kept); last column now states what the prototype actually does | M2 OI-7; M3 results |
| U5 | ASR-2, ASR-4 | As in Milestone 1 | Refined in Milestone 2 (read-only approved versions and a hash-chained audit; "low-cost infrastructure" = the team's own workstation) | M2 Table 1 |
| U6 | ASR-6, QAS-8 | Heritage data protection was rank 6 of the utility tree, not an ASR | Promoted to **ASR-6** with the new scenario **QAS-8** | M2 Table 1 and Table 2 |
| U7 | QAS-1, QAS-2 | As in Milestone 1 | Environment and stimulus made testable (hardware and image size; a killed worker process, detection within 30 s). Measures unchanged | M2 Table 2 |
| U8 | Context diagram (§3) | Single image | Redrawn in draw.io with a legend; shows the isolated offline exhibit and the catalog source used by the demo | M3 views |
| U9 | Measurement (FR-05) | Units with a scale | The prototype reports **pixels, marked NOT CALIBRATED**; millimetres need a scale reference | M2 risk R3; M3 §4 |
| U10 | Severity (FR-06) | Agreed categories later | Severity is recorded as "Not Assessed" unless a professional conservator enters it | M2 OI-8 resolved |

# Project and team

| Item | Value |
|---|---|
| Course | CSE4203: Principles of Software Architecture |
| Project | StatueTwin (submitted as *The Pharaohs' Twinverse*) |
| Team name | The Pharaohs |
| Milestone | M1: Proposal & architectural requirements (updated version) |
| Instructor | Dr. Nada Mahmoud Hassan |
| Teaching assistant | Eng. Mohamed Fareh |

| # | Name | ID |
|---|---|---|
| 1 | Youssef Mohamed Abdelhamid Mohamed | 231006856 |
| 2 | Fatma Khalil Mohamed Khalil | 231014342 |
| 3 | Baraa Ayman Abdelshakour | 231014972 |
| 4 | Moustafa Waleed Mohamed Ezzat | 231014241 |
| 5 | Amal Youssef Salah | 231005601 |

**Contribution table of the original Milestone 1 submission** (unchanged). The current responsibilities are listed at the end of this document.

| Member | Contribution (Milestone 1) |
|---|---|
| Youssef Mohamed | Section 1 (System overview), Section 3 (Context diagram) |
| Moustafa Waleed | Section 2 (Stakeholders), Section 6 (Constraints) |
| Amal Youssef | Section 4 (Functional requirements) |
| Baraa Ayman | Section 5 (Quality attribute scenarios) |
| Fatma Khalil | Section 7 (ASRs and utility tree), references |

# Proposal

## Project idea

StatueTwin is a heritage-conservation platform that helps conservators and museum teams assess damage on statues and other heritage objects. Field staff upload photos, videos or scans with provenance details; the system checks media quality, detects and segments damage (cracks first) and calculates basic measurements. Conservators confirm the object and material, correct the marked damage and approve every record at human checkpoints, so no AI output becomes a record without expert sign-off. Reports are built from verified conservation sources and cite them; when the evidence is weak, the system requests expert examination instead of recommending a treatment. All artifact records, annotations and decisions are versioned and audited.

**[Updated U1, U2]** The Milestone 3 prototype also demonstrates, with prepared fixtures instead of trained models, a restoration *hypothesis* limited to the damaged area, a 3D documentation twin that carries the cracks as a separate layer, and an offline exhibit screen that plays approved visitor content. Four checkpoints (GF, GC, GR, GP) replace the original three gates.

## How the idea meets the five approval requirements

| # | Requirement | How StatueTwin meets it |
|---|---|---|
| 1 | User roles | **[Updated U3]** Seven roles in the prototype: field technician (uploads media), conservator (confirms the catalog, corrects masks, validates at GF), lead conservator (approves condition records at GC and restoration hypotheses at GR), museum curator (artifact records, visitor content and its approval at GP), researcher (reads approved records and measurements), ML engineer / annotator (model registry view) and administrator (users, audit). Museum visitors use only the offline exhibit. (Sections 2 and 4) |
| 2 | Competing attributes | Performance vs trustworthiness: evidence checks add response time, but reports must stay trustworthy. Security and integrity vs usability: checkpoints and protected records add steps for users. Modifiability vs performance: flexible analysis capabilities must still deliver timely results. (Section 7.4; QAS-1, 3, 4, 5, 7) |
| 3 | External integration | Heritage reference sources (verified, licence-checked conservation manuals and papers) ground the cited reports, and camera / 3D scanner devices supply artifact images and scans. **[Updated U8]** The demonstration imports catalog facts from The Metropolitan Museum of Art Open Access records (CC0). The institution's collection system (FR-12) and an external speech service remain future integrations. (Section 3 context diagram) |
| 4 | Separated parts | Core responsibilities are kept separate: media intake, damage analysis, review, reports, and records with access control. Damage analysis is deliberately isolated from review and reporting (ASR-1) so it can change on its own, and the user-facing interface is separate from the analysis, evidence and record-keeping parts. **[Updated U1]** The public exhibit is a separate system with no network route to the core. (Sections 1 and 7.3) |
| 5 | Realistic scope | **[Updated U1]** The prototype covers media intake and quality checks, crack segmentation, basic measurements, expert review, cited reports, versioned records and access control (FR-01 to FR-05 and FR-07 to FR-10), and demonstrates FR-13 to FR-15 with fixtures. Multi-class damage (FR-06), the evaluation runner (FR-11) and collection-system import (FR-12) stay out of scope. (Sections 1, 4 and 6) |

# 1. System overview

**Problem.** Conservators and museum teams often assess damage on statues and heritage objects by visual inspection and manual records. Assessments can be slow, subjective, and difficult to compare over time, while evidence and review history may be scattered.

**Solution.** StatueTwin supports heritage conservation by allowing staff to upload artifact media, review damage analysis, record measurements, consult verified references, and prepare cited reports. Conservators can correct results and approve records at human checkpoints. When evidence is insufficient, the system requests expert examination rather than making unsupported treatment recommendations. Artifact records and decisions are versioned.

**Users.** Field technicians upload media; conservators review results; lead conservators approve condition records and restoration hypotheses; curators and collection managers maintain artifact records and approve visitor content; administrators manage users and permissions; ML engineers and annotators support analysis and evaluation. Heritage authorities oversee data rights. Researchers view artifact, damage and conservation data. Visitors use the offline exhibit only. **[Updated U3]**

**Why it is architecturally interesting.**

- **Adaptability.** Analysis needs and supported damage categories may evolve; changes should not require redesigning unrelated functions.
- **Competing qualities.** Responsiveness, service recovery, and low cost must be balanced with expert review, record integrity, and evidence-based reporting.
- **Trust built in.** The system supports human approval, versioned records, traceable sources, clear uncertainty, and abstention when evidence is weak.
- **System responsibilities.** Media intake, analysis, review, reports, and records form the core responsibilities.

**Scope for this course.** **[Updated U1]** The prototype covers media intake and quality checks, damage analysis, basic measurements, expert review, cited reports, versioned records and access control, and demonstrates the restoration hypothesis, the 3D documentation twin and the offline exhibit with prepared fixtures. A real trained model, photogrammetry, image registration and hologram hardware remain future work.

# 2. Stakeholders and concerns

| # | Stakeholder | Role in the project | Key concerns |
|---|---|---|---|
| S1 | Conservator / Lead Conservator **[Updated U3]** | Primary user. Conservators validate masks at GF; a lead conservator decides GC and GR. No conservator advisor is identified yet. | Results must be explainable and masks easy to correct. No agreed severity scale. Every claim sourced. Never pushed into a treatment. Professional liability. Nobody approves their own work. |
| S2 | Field technician / photographer | Captures and uploads images (the only uploading role). | Fast, simple upload. Clear feedback on bad photos, since thin cracks vanish at low resolution. Provenance and licence recorded at upload. Works with unstable connectivity. |
| S3 | Museum curator / collection manager | Business owner; approves visitor content (GP). | Artifact safety and ethics. Condition history over time (needs an agreed severity scale). Fit with existing collection records. Cost. Verified facts kept apart from uncertain findings. |
| S4 | Platform administrator / operator | Runs and oversees the platform. | Ease of operation. Recovery from failures. Backups. Cost control (near-zero budget). User management. Cloud use needs permission before heritage images are uploaded. |
| S5 | ML engineer / annotator | Supports analysis, evaluation and annotation. | A fixed artifact-level test split (not by image, to avoid leakage). Complete experiment records. Consistent annotation. |
| S6 | Heritage authority / data-rights holder | Regulator. | Image licences and institutional restrictions: several candidate datasets have blank, unspecified or closed licences, and some model licences restrict regions. No unauthorised data leaving the institution. Audit trail. No unauthorised physical intervention: AI-proposed parts are never printed or attached. |
| S7 | Course team and instructor | Developers and assessor. | Architecture documented with C4/4+1 views and ADRs, and a prototype that conforms to it. Realistic scope. Deadlines. |
| S8 | Researcher | Explores artifacts and reads technical data, with more privileges than a visitor. | Same use cases as a visitor, plus damage measurements and maps, conservation history, technical reports and provenance. AI output and proposals clearly labelled. Data-rights limits respected when exporting reports. |
| S9 | Museum visitor | End user of the offline exhibit. **[Updated U1]** | Uses only the common use cases (browse, 3D, narration, approved answers), with no technical data. The prototype simulates the exhibit on a screen; hologram hardware is future work. |

# 3. System context (C4 Level 1)

**[Updated U8]** The context diagram is redrawn in draw.io (source `docs/diagrams/c4_context.drawio`). Colours and arrow styles are explained in the legend inside the figure.

![Figure 1. C4 Level 1 context diagram for StatueTwin (updated).](../diagrams/c4_context.png){width=100%}

# 4. Functional requirements

Requirements are prioritised with MoSCoW. The user stories are adapted from the project definition and mapped to the stakeholder roles listed in Section 2. **[Updated U4]** The last column states what the Milestone 3 prototype actually does (it was a plan in the original).

| ID | User story | Role | MoSCoW | In the M3 prototype |
|---|---|---|---|---|
| FR-01 | As a field technician/photographer, I want to upload artifact photos, videos, or scans with provenance and licence details and receive media-quality feedback so that I can keep each capture documented and recapture unsuitable media when needed. | Field technician / photographer | Must | Yes: photographs only; quality control by a classical checker; Field Technician only **[U3]** |
| FR-02 | As a conservator, I want to confirm the artifact type and material before analysis so that I can ensure the assessment uses the correct context. | Conservator | Must | Yes: catalog confirmation, a required workflow step (no longer "Gate 1") **[U2]** |
| FR-03 | As a conservator, I want to request damage detection and segmentation and review the marked damage areas so that I can identify where an artifact appears to be damaged. | Conservator | Must | Yes: crack masks from prepared fixtures, labelled as such |
| FR-04 | As a conservator, I want to correct and approve damage annotations and retain each accepted edit as a new version so that I can ensure the recorded damage is accurate and traceable. | Conservator | Must | Yes: immutable mask versions; checkpoint **GF** by an independent trained reviewer **[U2]** |
| FR-05 | As a conservator, I want to view damage area, affected surface percentage, and crack length and width with clearly labelled units so that I can assess the extent of visible damage. | Conservator | Should | Yes (basic): pixels, marked NOT CALIBRATED **[U9]** |
| FR-06 | As a conservator, I want to classify damage using agreed categories and flag uncertain or unclassified cases for review so that I can distinguish identified damage from cases requiring further examination. | Conservator | Should | No: severity is "Not Assessed" unless a professional records it **[U10]** |
| FR-07 | As a conservator, I want to receive an assessment supported by cited conservation sources, or a request for expert examination when evidence is insufficient, so that I can make decisions based on traceable evidence rather than unsupported claims. | Conservator | Must | Yes: template drafter plus citation verifier; no language model (ADR-012) |
| FR-08 | As a museum curator/collection manager, I want to generate conservation reports that separate verified facts from uncertain findings and show supporting evidence and review status so that I can maintain clear and reliable artifact documentation. | Museum curator / collection manager | Must | Yes: report versions with evidence and status; PDF export |
| FR-09 | As a conservator, I want to approve or reject each report and retain my decision with the report version so that I can ensure a conservation record is not finalized without expert review. | Conservator | Must | Yes: checkpoint **GC** by a lead conservator who is not the author **[U2]** |
| FR-10 | As a platform administrator/operator, I want to manage user accounts and role permissions and review audit logs so that I can control access and trace important actions. | Platform administrator / operator | Must | Yes (basic): users, roles, hash-chained audit with verification |
| FR-11 | As an ML engineer/annotator, I want to evaluate candidate damage-analysis approaches on a fixed set of artifacts using agreed quality measures so that I can compare results consistently and support future design decisions. | ML engineer / annotator | Should | No: model registry view only |
| FR-12 | As a museum curator/collection manager, I want to import artifact information from the institution's collection system so that I can keep platform records consistent with existing collection records. | Museum curator / collection manager | Could | No: demo catalog facts are seeded from public Met records |
| FR-13 | As a conservator, I want to review virtual restoration proposals limited to the approved damaged areas so that I can compare possible visual outcomes without mistaking them for the artifact's confirmed original appearance. | Conservator | Could | Demonstrated with fixtures: restoration hypothesis, checkpoint **GR**, 0 pixels changed outside the mask. Open question ADR-014: the prototype uses the raw AI mask **[U1]** |
| FR-14 | As a conservator, I want to explore a 3D digital representation of an artifact with its damage information so that I can examine the object and the location of damage in three dimensions. | Conservator | Could | Demonstrated with fixtures: twin import and validation, readiness-triggered crack mapping, crack layer as a separate node **[U1]** |
| FR-15 | As a museum visitor or researcher, I want to search artifacts, view details and the 3D model, view the statue in hologram or AR, choose a language and listen to narration, and ask the talking statue so that I can explore heritage objects immersively. | Museum visitor / Researcher | Won't (this release) | Partly demonstrated: offline exhibit screen simulation with EN/AR narration and approved answers; checkpoint **GP**; no hologram hardware **[U1, U4]** |
| FR-16 | As a researcher, I want to view damage measurements and maps, conservation history, technical reports, and artifact provenance and metadata, and optionally export a technical report, so that I can study an artifact's condition and context. | Researcher | Could | Partly: browse approved records, read measurements, export approved reports |

# 5. Quality attribute scenarios

Seven scenarios in the six-part form cover seven quality attributes; **[Updated U6]** QAS-8 was added in Milestone 2. Every response measure is concrete and testable. **Response measures are unchanged**; only the environment or stimulus of QAS-1 and QAS-2 was made precise **[U7]**.

| ID | Attribute | Source | Stimulus | Artifact | Environment | Response | Response measure |
|---|---|---|---|---|---|---|---|
| QAS-1 | Performance | Conservator | Submits an artifact image for analysis. | Damage analysis | Normal; 10 concurrent users. **[U7]** Measured on the demonstration host with images up to 4096 × 4096 px. | Displays results and progress for longer requests. | Results p95 ≤ 8 s; progress within 1 s; ≥ 95 % of longer requests finish within 60 s. |
| QAS-2 | Availability | Service failure | **[U7]** An analysis worker process is killed during a job. | Analysis and saved records | Active work in progress. | Recovers the task without losing saved work; review remains available. | **[U7]** Failure detected within 30 s; ≥ 95 % of 20 interruption tests recover within 60 s; no uploads or annotations lost; ≥ 99 % of browse/review requests succeed. |
| QAS-3 | Security / integrity | User without approval permission | Attempts to approve a report or change an approved record. | Access and records | Normal operation. | Rejects and audits the action; approved history remains protected. | All 50 tests are rejected and logged within 1 s; all records tested pass integrity checks. |
| QAS-4 | Modifiability | ML engineer / annotator | Adds a damage category or changes an analysis approach. | Analysis capability | Planned development. | Change does not require redesigning review or reporting. | A scoped change takes ≤ 2 person-days and all regression tests pass. |
| QAS-5 | Usability | First-time conservator | Corrects an annotation and submits it for review. | Review workflow | Desktop browser. | Provides clear correction and undo; saves the accepted edit as a new version. | ≥ 80 % of 10 users finish within 5 minutes unaided; usability score ≥ 70. |
| QAS-6 | Testability | ML engineer / evaluation team | Repeats an evaluation after a change. | Evaluation process | Fixed artifact-level test set available. | Records test data and settings and reports agreed quality measures. | Evaluation takes ≤ 30 minutes; repeat runs match to 3 decimals; a decline > 2 percentage points triggers review. |
| QAS-7 | Trustworthiness | Conservator | Requests an assessment without sufficient evidence. | Assessment and report | Verified conservation references available. | Cites supported claims; abstains and requests expert review when support is weak. | ≥ 95 % of 30 unsupported questions lead to abstention; all claims in 50 supported cases are cited; ≥ 90 % of citations pass review. |
| QAS-8 **[U6]** | Security / data protection | Internal user or faulty component | 20 injected attempts send a restricted image or record to an external service or outside address. | Data-policy gate, networks | Normal operation. | Blocks and logs every attempt. | All 20 are blocked and logged within 1 s; no restricted item leaves the host. |

The measured results of QAS-1, QAS-2, QAS-3 and QAS-8 are reported in the Milestone 3 document, Section 6.

# 6. Constraints

## 6.1 Technical constraints

| ID | Constraint |
|---|---|
| TC-1 | The initial prototype focuses on crack detection and segmentation. Supporting additional damage categories requires appropriate labelled data and validation. |
| TC-2 | Candidate analysis approaches must be evaluated using a common, fixed test set. |
| TC-3 | The system must operate within free or low-cost infrastructure and the team's available computing resources. Any paid services require careful budget consideration. |
| TC-4 | The prototype must be demonstrable in an agreed controlled environment. |
| TC-5 | Selected tools, datasets, and services must have licenses suitable for the project. |

## 6.2 Business and domain constraints

| ID | Constraint |
|---|---|
| BC-1 | StatueTwin supports professional decisions and never authorizes physical treatment. Every digital restoration is labelled as a proposal (hypothesis) with its evidence, uncertainty, and review status. |
| BC-2 | Heritage images and records may be subject to license and institutional restrictions. They must not be shared with external services without the required permission. |
| BC-3 | **[Updated U2]** Human checkpoints are mandatory, with separation of duties: GF (validate the crack mask), GC (approve the condition record), GR (review a restoration hypothesis) and GP (approve visitor content). Catalog confirmation of the artifact and material is a required step before analysis. |
| BC-4 | The conservation reference collection must contain verified, license-checked sources, and source permissions must be recorded. |

## 6.3 Organizational constraints

| ID | Constraint |
|---|---|
| OC-1 | No conservator advisor is identified yet. The team should find one to validate the review workflow and the report template. |

# 7. Architecturally significant requirements (ASRs)

## 7.1 Prioritized requirements

BV = business value, AI = architectural impact (H = high, M = medium, L = low).

| Rank | Requirement | BV | AI | ASR |
|---|---|---|---|---|
| 1 | Adaptable Damage Analysis: support changes to damage categories and analysis approaches without redesigning other system functions. Modifiability. | H | H | ASR-1: Adaptable Damage Analysis |
| 2 | Human Review and Versioned Records: allow conservators to confirm artifact information, correct damage annotations, and approve records while preserving record history. Security and Integrity. **[Updated U5]** An approved version becomes read-only, and every checkpoint decision and record change is written to a hash-chained audit trail. | H | H | ASR-2: Human Review and Versioned Records |
| 3 | Evidence-Based Reporting: generate reports supported by conservation sources and request expert examination when evidence is insufficient. Trustworthiness. | H | H | ASR-3: Evidence-Based Reporting |
| 4 | Responsive and Recoverable Operation: display analysis results promptly and recover interrupted tasks without losing saved data. Performance, Availability, and Low-Cost Infrastructure. **[Updated U5]** Low-cost infrastructure means the team's own workstation, with no paid or cloud service. | M | H | ASR-4: Responsive and Recoverable Operation |
| 5 | Repeatable Analysis Evaluation: evaluate candidate analysis approaches using a fixed artifact-level test set and consistent quality measures. Testability and Evaluation Baseline. | M | H | ASR-5: Repeatable Analysis Evaluation |
| 6 | Heritage Data Protection: protect restricted heritage images and records from unauthorized sharing. Data Licensing and Institutional Restrictions. **[Updated U6]** | H | H (raised in M2) | ASR-6: Heritage Data Protection (QAS-8) |
| 7 | Usable Review Workflow: make damage annotation correction and report review clear and easy to complete. Usability. | H | M | No |
| 8 | Additional Damage Categories: support more damage categories and flag uncertain cases for further review. | M | M | No (affects ASR-1) |
| 9 | Media Intake and Quality Control: accept artifact photos, videos, and scans with provenance information and quality checks. | H | L | No |
| 10 | Damage Measurement and Reporting: provide damage measurements and reports that distinguish verified facts from uncertain findings. | M | L | No |

## 7.2 Utility tree

| Quality attribute | Refinement (scenario) | Scenario | (BV, AI) |
|---|---|---|---|
| Trustworthiness | Cite-or-abstain assessments | QAS-7: evidence-based reporting with source citations and expert review when evidence is insufficient | (H, H) |
| | Human approval and versioned records | FR-02/04/09, QAS-3: catalog confirmation, mask correction and validation (GF), record approval (GC), versioned records **[U2]** | (H, H) |
| Modifiability | Introduce an analysis capability without redesigning unrelated functions | QAS-4: add damage categories or change analysis approaches without redesigning other functions | (H, H) |
| Data protection **[U6]** | Restricted data never leaves the host | QAS-8: 20 egress attempts blocked and logged within 1 s | (H, H) |
| Performance | Display supported results promptly | QAS-1: display analysis results promptly and show progress for longer requests | (M, H) |
| Availability | Recover interrupted tasks without data loss | QAS-2: recover interrupted analysis tasks without losing saved data | (M, H) |
| Testability | Repeatable evaluation of analysis quality | QAS-6: repeat analysis evaluation using a fixed artifact-level test set and consistent quality measures | (M, H) |
| Security | Role permissions reject unauthorised actions | QAS-3: enforce role-based access and record unauthorized actions in the audit log | (H, M) |
| Usability | Correct annotation within 5 minutes; usability score ≥ 70 | QAS-5: enable conservators to correct and submit damage annotations easily, within five minutes | (H, M) |

## 7.3 Why the top requirements shape the architecture

**ASR-1: Adaptable damage-analysis capability (modifiability)**

- Why: damage categories and analysis approaches may evolve as evidence grows. The system should support change without redesigning unrelated functions.
- Architectural implication: keep analysis responsibilities distinct from review, reporting, and record management.

**ASR-2: Human review checkpoints and versioned records (trustworthiness, security)**

- Why: incorrect results can mislead conservation decisions, so expert review and traceability are mandatory.
- Architectural implication: enforce the human checkpoints with separation of duties **[U2]**, role permissions, version history, and audit records.

**ASR-3: Evidence-based reporting with abstention (trustworthiness)**

- Why: unsupported conservation claims can mislead users. Reports must cite sources, separate facts from uncertainty, and avoid unsupported advice.
- Architectural implication: evidence retrieval and reporting must provide traceable sources and abstain when reliable support is missing.

**ASR-4: Responsive and recoverable operation within budget (performance, availability, cost)**

- Why: users need timely feedback, but analysis takes time and resources. Failures must not lose uploads or approved work.
- Architectural implication: show progress, recover interrupted work, and keep saved records accessible.
- Trade-off: recovery features increase complexity, while limited resources restrict concurrent work.

**ASR-5: Repeatable evaluation of analysis quality (testability)**

- Why: the team needs comparable evidence to evaluate candidate analysis approaches and justify design choices.
- Architectural implication: use a fixed artifact-level test set, documented criteria, and recorded results.

**ASR-6: Heritage data protection [Updated U6]**

- Why: restricted heritage images and records must not leave the institution without permission (BC-2).
- Architectural implication: local deployment without cloud services, an internal network for workers and data stores, a single audited data-policy gate for outbound transfers, and a one-way signed package to the public exhibit.

## 7.4 Competing quality attributes

Quality attributes may compete.

- Performance vs trustworthiness: evidence checks can increase response time, but reports must remain trustworthy.
- Security and integrity vs usability: checkpoints and protected records add steps for users.
- Modifiability vs performance: flexible analysis capabilities must be balanced against timely results.

# References

[1] V. Vergès-Belmin, Ed., *Illustrated Glossary on Stone Deterioration Patterns*. Monuments and Sites, vol. XV. Paris, France: ICOMOS, 2008. Available: https://openarchive.icomos.org/434/

[2] U.S. National Park Service, *Museum Handbook, Part I: Museum Collections, Chapter 8: Conservation Treatment*. Washington, DC, USA: National Park Service, 2012. Available: https://home.nps.gov/subjects/museums/upload/MHI_Ch8_ConservationTreatment.pdf

[3] U.S. National Park Service, *Museum Handbook, Part I: Museum Collections, Appendix P: Curatorial Care of Ceramic, Glass, and Stone Objects*. National Park Service, 2000. Available: https://www.nps.gov/subjects/museums/upload/MHI_AppP_CeramicGlassStoneObjects.pdf

[4] Canadian Conservation Institute, "Preventive Conservation Guidelines for Collections." Government of Canada. Available: https://www.canada.ca/en/conservation-institute/services/preventive-conservation/guidelines-collections.html

[5] Canadian Conservation Institute, "Canadian Conservation Institute Notes." Government of Canada. Available: https://www.canada.ca/en/conservation-institute/services/conservation-preservation-publications/canadian-conservation-institute-notes.html

[6] Department of Materials Conservation, Western Australian Museum, *Conservation and Care of Collections*, revised ed., 2017. Available: https://manual.museum.wa.gov.au/conservation-and-care-collections-2017/index.html

[7] Y. H. Jo, S. Hong, S. Y. Jo, et al., "Noncontact restoration of missing parts of stone Buddha statue based on three-dimensional virtual modeling and assembly simulation," *Heritage Science*, vol. 8, Art. no. 103, 2020, doi: 10.1186/s40494-020-00450-8.

[8] The Pharaohs, "StatueTwin, Milestone 3: Architectural prototype," CSE4203, Dec. 2026 (source of the updates U1–U10).

# Team and contributions of this update

!include ../_team/M1.md
