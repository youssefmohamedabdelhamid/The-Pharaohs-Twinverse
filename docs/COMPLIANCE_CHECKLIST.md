# StatueTwin: Milestone 3 and 4 compliance checklist

Checked on 12 December 2026 against the course document "SW Arch Milestone 2, 3 & 4". Every "Fully satisfied" entry names the evidence that was re-run or inspected during this revision.

Status values: **Fully satisfied**, **Partially satisfied**, **Not satisfied**, **Pending manual team action**.

## Milestone 3: Architectural prototype

| # | Requirement (course text, shortened) | Status | Evidence / what is missing |
|---|---|---|---|
| 1.1 | At least 3 end-to-end use cases from the Milestone 1 "Must" list | Fully satisfied | M3 §4: UC-1 (FR-01), UC-2 (FR-02), UC-3 (FR-03), UC-4 (FR-04), UC-6 (FR-07–09), UC-7 (FR-10), all Must. `tests/e2e/run_demo_workflow.py`: 238/238 checks (12 Dec 2026, after the optional restoration input to the visitor pack and the final audit; 222/222 after the twin-surface measurement; 205/205 after the workflow audit; earlier 177/177 on fresh databases, 10 and 11 Dec 2026). |
| 1.2 | Real service/layer boundaries and communication mechanisms, not one file | Fully satisfied | 10 containers; modular monolith with module `api.py` boundaries; Redis Streams with transactional outbox; internal worker REST API; SSE. M3 §3, Figures in `docs/diagrams/`. |
| 1.3 | At least two architectural tactics for the top quality attributes | Fully satisfied | 13 tactics T1–T13 (M3 §5), e.g. message queue, heartbeat + Job Reaper, bounded retry, authentication/authorisation with separation of duties, network isolation, hash-chained audit. Each has a test or experiment. |
| 1.4 | Runs with a single documented command | Fully satisfied | `docker compose up --build` (README "Run it", M3 §2). Verified on Windows 11 + Docker Desktop: build exit 0, 10/10 containers healthy. |
| 2 | Measurable evidence for at least two QAS (method, results, interpretation) | Fully satisfied | Four scenarios measured (M3 §6). QAS-3 met; QAS-8 met; QAS-1 result time **not met** with the designed 2 workers (21.21 s in the repeated run vs 8 s), met with 10 workers on a 4 GB Docker engine (4.50 s); QAS-2 recovery met, detection **not met** in 1 of 20 trials (30.06 s in the repeated run, 30.18 s before, vs 30 s). QAS-1, QAS-2 and QAS-3 repeated after TD-11 (M3 §6.6). Thresholds unchanged; raw JSON in `experiments/*/results/`, charts in `experiments/charts/`. The requirement is to report met *or* not met, so it is satisfied. |
| 3 | Conformance: mapping table and erosion prevention | Fully satisfied | M3 §7.1 mapping table; §7.2: import-linter (2 contracts kept), 10 architecture tests (AST rules R1–R8 + planted-violation test), all passing. |
| 4 | Design changes since Milestone 2 recorded as new or superseded ADRs | Fully satisfied | ADR-010 to ADR-020 (`docs/adr/ADR-010-to-019.md`, M3 Appendix A); supersessions noted in the updated Milestone 2 document (Table 18). All are **Proposed**; ADR-014 is left open for the supervisor; no supervisor approval is claimed. |
| 5 | Automated unit tests and at least one integration test, with instructions | Fully satisfied | 31 unit, 10 architecture, 8 integration tests: 49 passed (`experiments/test_results/pytest_junit.xml`, 12 Dec 2026). Instructions: README "Tests". |
| 6a | Clean repository structure | Fully satisfied | README "Repository layout"; `.gitignore` excludes `.env`, keys, venvs, `node_modules`, build output and model weights. Obsolete PlantUML sources removed (copies in the backup). |
| 6b | README: overview, architecture summary, setup and run, demo credentials | Fully satisfied | `README.md` sections "Run it", "Demo accounts", "Architecture in one paragraph", "Tests", "Quality-attribute experiments", "Building the documents". |
| 6c | Commit history shows contributions from all team members | **Pending manual team action** | Team repository https://github.com/youssefmohamedabdelhamid/The-Pharaohs-Twinverse holds the Milestone 1–2 history (9 commits). Each member adds their assigned package from their own account by branch and pull request (`INTEGRATION_ORDER.md`, `GITHUB_UPLOAD_GUIDE.md`). Not yet done at the time of writing. |

## Milestone 4: Architecture evaluation

| # | Requirement | Status | Evidence / what is missing |
|---|---|---|---|
| 1.1 | Utility tree with prioritised scenarios | Fully satisfied | M4 §3: attributes → refinements → 14 scenarios ranked (Importance, Difficulty). |
| 1.2 | Analysis of how the architecture responds to the top scenarios | Fully satisfied | M4 §4: S1, S3, S4, S6, S8, S11 with approaches, measured evidence (re-run numbers), sensitivity, trade-offs, risks, non-risks. |
| 1.3a | At least 3 sensitivity points | Fully satisfied | 6 (SP1–SP6), M4 §5. |
| 1.3b | At least 3 trade-off points | Fully satisfied | 6 (TO1–TO6), M4 §6. |
| 1.3c | At least 3 risks | Fully satisfied | 10 (RK1–RK10 = R20–R29), M4 §7; RK9 (no container memory limits) is new from the re-run; RK10 (simulated twin-surface values read as real) is new with TD-11. |
| 1.3d | At least 3 non-risks | Fully satisfied | 7 (NR1–NR7), M4 §7. |
| 1.4 | Technical debt and a prioritised list of what to change next | Fully satisfied | M4 §8: TD-1 to TD-10 with priority, next step and effort. |
| 2 | One evolution scenario: how it is accommodated, affected elements, effort | Fully satisfied | M4 §9: E1 "five partner museums, tenfold users, real model", affected elements and effort table. |
| – | Presentation updated | Fully satisfied | `docs/presentation/The Pharaohs_StatueTwin.pptx` (15 slides) rebuilt with the re-run numbers and the new case-2 statue. |
| – | ATAM stakeholder participation | Partially satisfied | Lightweight ATAM: stakeholders represented by the five team members; external stakeholders (conservators and curators) did not take part (stated in M4 §1). |

## Project-specific requirements

| Requirement | Status | Evidence |
|---|---|---|
| Replace the nude Case 2 statue with a clothed CC0 ancient Egyptian statue, everywhere | Fully satisfied | Met 544171 "Statue of a Seated Man in a Cloak" (Dynasty 13, limestone, CC0). All seven museum views inspected; fully cloaked. New SHA-256 `0880a657…b40e`; masks, measurements (375.42 px), restoration (0 px changed outside the mask), twin, mapping, visitor pack, EN/AR narration, seed, manifest, tests, screenshots, reports, deck and diagrams regenerated. A text scan of the repository and all built PDFs finds no reference to the old statue. |
| Other demo statues checked | Fully satisfied | Cases 1, 3, 4, 5, 6 inspected: kilts, cloak and a lion; no exposed anatomy. |
| Case 2 keeps its purpose (edited mask, independent GF, mapping, restoration approval, publication) | Fully satisfied | e2e checks for case 2 all pass; screenshots 07–09, 12, 15–17. |
| Screenshots regenerated from the running app | Fully satisfied | 27 screenshots captured with Playwright from the running stack on 12 Dec 2026, after the end-to-end run (`docs/screenshots/`). |
| Diagrams in draw.io with colours, legends and no crossing arrows | Fully satisfied | 11 `.drawio` sources + PNG/SVG in `docs/diagrams/`, generated by `tools/diagrams/build_diagrams.py`. |
| Updated Milestone 1 and Milestone 2 files | Fully satisfied | `docs/Milestone1_updated/`, `docs/Milestone2_updated/` (Markdown, PDF, DOCX), each with a change table; the original submissions are unchanged. |
| Five member contribution packages, matrix, upload guide, integration order | Fully satisfied (prepared locally) | `TEAM_GITHUB_CONTRIBUTIONS/` on the team's computer: `01_Youssef.zip` … `05_Amal.zip`, `CONTRIBUTION_MATRIX.md`, `GITHUB_UPLOAD_GUIDE.md`, `INTEGRATION_ORDER.md`. Together the five packages rebuild the complete repository. |
| No fabricated results, commits, approvals or contributions | Fully satisfied | Two "not met" results reported as such; the out-of-memory runs are kept and labelled; no commits or pushes were made on any member's behalf; ADRs remain Proposed. |
| No AI model trained, downloaded or integrated | Fully satisfied | Fixture providers only (ADR-013). |
| B1–B10 workflow consistency (block diagram vs. implementation) | Fully satisfied | M3 Section 10.2 and Appendix C (`docs/WORKFLOW_CONSISTENCY_MATRIX.md`); seven findings corrected (W1–W7: ADR-014 revised, ADR-020, optional GR-approved restoration in the visitor pack); twin-surface measurement in mm (TD-11, M3 Section 10.3); e2e 238/238. |
| Team approval of ADR-003 to ADR-020 | **Pending manual team action** | All are Proposed. |
