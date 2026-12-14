# StatueTwin final revision: summary of changes (10–12 December 2026)

This document records the changes made to the Milestone 3 and 4 deliverables in the final revision. The state before the revision is archived outside the repository.

## 1. Demonstration statue replaced (Case 2)

- **Removed:** Met 253370, a nude Greek kouros.
- **New:** Met 544171 "Statue of a Seated Man in a Cloak", Egyptian, Middle Kingdom, Dynasty 13 (ca. 1802–1640 B.C.), limestone, CC0. All seven museum views were inspected; the figure is cloaked from neck to ankles.
- **Regenerated for Case 2:** photograph, SHA-256 (`0880a657…b40e`), manifest, seed, B2 mask, edited mask, measurements (375.42 px, NOT CALIBRATED), restoration candidate (0 pixels changed outside the mask), twin and crack layer, mapping, visitor pack, English and Arabic narration, tests, screenshots, reports, presentation and diagrams.
- Cases 1 and 3–6 were checked and are unchanged (byte-identical outputs).

## 2. Re-verification on Windows 11 + Docker Desktop

| Suite | Result |
|---|---|
| Unit / architecture / integration | 21 / 10 / 8 passed (39) |
| import-linter | 2 contracts kept, 0 broken |
| End-to-end workflow | 238/238 checks (12 Dec 2026, after the optional restoration input to the visitor pack and the final audit; 222/222 after the twin-surface measurement; earlier 205/205 after the workflow audit and 177/177 on fresh databases) |

Fixes found during the re-run: the e2e "unsupported input" check now opens its own confirmed session (it failed on a fresh database), and scripts use `127.0.0.1` because `localhost` added about 2 s per connection on Windows.

## 3. Experiments re-run (thresholds unchanged)

| Scenario | Before (cloud container) | Now (Windows laptop, Docker engine 1.9 GB; 10-worker run at 4 GB) |
|---|---|---|
| QAS-1 result p95, 2 / 5 / 10 workers | 21.25 / 8.62 / 4.54 s | 21.23 / 9.35 / 4.50 s (not met / not met / met) |
| QAS-2 detection ≤ 30 s | max 29.89 s (met) | max 30.18 s, 1 of 20 over (**not met**) |
| QAS-2 recovery, no loss, browse | met | met (max 34.44 s; 3,136/3,136) |
| QAS-3 | met (max 0.078 s) | met (max 0.090 s) |
| QAS-8 | met | met (gate 20/20, network 20/20) |

**Repeated on 11 Dec 2026 after the workflow corrections and the twin-surface measurement (TD-11)**, 4 GB Docker engine (M3 Section 6.6): QAS-1 2 workers 21.21 s (not met), long requests 18/18 applicable completed successfully (met; with the old workload all 20 finished within 60 s but only 16/20 completed successfully: every user validated the unedited AI proposal at GF, which is allowed, but the restoration fixture has a prepared candidate only for each case's prepared GF-validated mask, edited in case 2 and empty in case 3); QAS-2 detection max 30.06 s, 1 of 20 over (not met), recovery 20/20 max 34.33 s; QAS-3 max 0.104 s (met). QAS-8 not repeated (gate and networks unchanged).

## 3a. Twin-surface measurement (TD-11)

Complete or Partial mapping now writes a twin-surface record in mm with a standard uncertainty per region (simulated fixture scale), Partial measured only in the mapped part, traced to twin, crack layer and GF mask versions; new values reach a report only as a new GC-approved version (M3 Section 10.3, ADR-020). Tests: 27 unit, 10 architecture, 8 integration passed; import-linter 2 kept; end-to-end 222/222.

With the Docker engine at 1.9 GB, both 10-worker attempts ran out of memory: in the first the kernel stopped the object store (25 of 30 jobs failed), in the second a Core API process (6 of 306 browse requests failed). Both are kept and labelled in `experiments/qas1_performance/results/`. After Docker's memory was raised to 4 GB, the 10-worker run was repeated once and was clean (4.50 s, 290/290 browse). This produced a new ATAM risk (RK9) and debt item (TD-10).

## 4. Documents

- **Milestone 3:** new test counts and dates, re-run numbers, new host description, honest verdicts, memory-limit finding, updated limitations.
- **Milestone 4:** evidence updated; RK2 raised; RK9 and TD-10 added; ATAM risks renumbered R20–R28 to follow the Milestone 2 register (R1–R19); conclusion rewritten.
- **SAD v3.0:** QAS status table and risk references updated.
- **New: Milestone 1 (updated v1.2)** and **Milestone 2 (updated v2.1)** in `docs/Milestone1_updated/` and `docs/Milestone2_updated/`. Each has a change table (U1–U10; C1–C15) and the new diagrams. The original submissions are unchanged.
- **New:** `docs/COMPLIANCE_CHECKLIST.md`.
- **Presentation** rebuilt (15 slides).
- **README:** last test run, Windows note, Docker memory note, how to build documents, diagrams and screenshots.

## 5. Diagrams

All diagrams were redrawn in draw.io with colours, a legend in every figure and no crossing arrows. There are 11 sources in `docs/diagrams/*.drawio` with PNG and SVG exports:

- **C4 views:** context, container, component
- **Infrastructure and data:** deployment, data view
- **Process:** governance flow
- **Sequence diagrams:** five (upload/QC, analysis, report/GC, recovery, mapping)

They are generated by `tools/diagrams/build_diagrams.py`. The old PlantUML sources were removed; copies are in the backup.

## 6. Tooling added

- `tools/docker/Dockerfile.tools`: an image with pandoc, Chromium/Playwright, espeak-ng and the Python imaging libraries, so the documents, screenshots and narration build on any OS.
- `tools/fixtures/prepare_demo_assets.py --narration-only`
- `experiments/make_charts.py` now skips runs with failed jobs. `experiments/common.py` records the real host and Docker memory.

## 7. Team packages

`TEAM_CONTRIBUTIONS/` holds five member packages, the contribution matrix and the GitHub submission guide. Contributions are marked **proposed** until each member confirms them.

## 8. Still open (manual team actions)

1. Each member reviews, tests and commits their package from their own GitHub account to the team repository, in the order of `INTEGRATION_ORDER.md`.
2. The team approves or amends ADR-003 to ADR-020.
3. Optional: apply TD-5 (stale threshold 15 s) and TD-10 (memory limits), then re-run QAS-2.
