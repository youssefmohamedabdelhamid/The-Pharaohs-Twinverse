# Contributing to StatueTwin

## Commit history must show each member's own work
The course requires that the commit history shows contributions from all five members. **Each member commits their own work from their own Git account.** Nobody commits on behalf of another member, nobody creates empty commits, and nobody rewrites or force-pushes shared history.

Team repository: https://github.com/youssefmohamedabdelhamid/The-Pharaohs-Twinverse (contains the Milestone 1 and 2 history; keep it). The prototype is added at the repository root by five pull requests, one per member, in this order (dependencies first; see `INTEGRATION_ORDER.md` in the contribution packages):

| Order | Member | Area |
|---|---|---|
| 1 | Moustafa | deployment, networks, reverse proxy, worker runtime, provider interfaces, job orchestration, infrastructure adapters |
| 2 | Youssef | Core API, domain modules, governance checkpoints, ADRs, diagrams, SAD |
| 3 | Fatma | authentication, RBAC and security administration (backend and frontend), tests, conformance checks, experiments |
| 4 | Amal | demonstration dataset, fixture providers, fixture recognition, seed, imaging library, document and presentation build |
| 5 | Baraa | web application, mask editor, 3D viewer, restoration comparison, exhibit interface and server, screenshots |

Each member then opens further pull requests with their own review and improvement work.

## Branches, pull requests and checks
- Branch from the latest `main`: `feature/<short-name>`, `fix/<short-name>`, `test/<short-name>`, `docs/<short-name>`.
- Every pull request is reviewed and merged by **another** member (mirrors the separation-of-duties rule in ADR-010). Use a normal merge so that authors keep their commits.
- Before pushing: `python -m pytest tests/unit tests/architecture -q` and `cd backend; lint-imports --config ../.importlinter`.
- With the stack running: `python tests/e2e/run_demo_workflow.py`, then `python -m pytest tests/integration -q`.
- Frontend changes: `cd frontend; npm ci; npx tsc --noEmit; npm run build`.

## Never commit
`.env`, keys (`*.pem`), tokens, real passwords, virtual environments, `node_modules`, model weights or external datasets. Never open and re-save the demo images: they are recognised by SHA-256.
