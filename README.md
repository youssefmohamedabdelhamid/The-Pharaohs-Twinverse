# StatueTwin — architectural prototype (CSE4203, Milestones 3 and 4)

**Team The Pharaohs** · Software Architecture CSE4203

StatueTwin helps conservators document cracks on historic statues: a field technician uploads a photograph, the system runs quality control and AI crack segmentation, a trained reviewer validates the mask, measurements and a cited conservation report follow, a 3D twin carries the cracks as a layer, a restoration hypothesis can be proposed, and approved content is published to an offline exhibit screen.

> **This is an architectural prototype.** All AI stage outputs (B02-B10) are *prototype fixtures* prepared in advance and returned only for the six known demo photographs (matched by filename **and** SHA-256). No model was trained or downloaded, no photogrammetry, registration or projection is computed, and no hologram hardware is integrated. Inference time is *simulated* (4 s per segmentation by default). Input photographs are CC0 images from The Metropolitan Museum of Art Open Access program.

## Run it (one command)

Requirements: Docker 24+ with Compose v2, about 4 GB RAM, ports 8080 and 8090 free.

```bash
cp .env.example .env          # optional: change secrets; defaults are for a local demo only
docker compose up --build
```

- Web application: **http://localhost:8080**
- Offline exhibit screen (simulation): **http://localhost:8090**
- Health: http://127.0.0.1:8000/health (database, queue, object store) · edge liveness: http://localhost:8080/healthz · OpenAPI: http://127.0.0.1:8000/docs (the API port is bound to 127.0.0.1 only)

The first start creates the schema, the object-store bucket, the signing key and the demo data (users, six artifacts, the reference corpus). Stop with `docker compose down`; add `-v` to delete all data.

Behind a TLS-inspecting proxy, pass its CA bundle as a build secret: `EXTRA_CA_CERT=/path/to/ca.crt docker compose build`.

### Demo accounts (fictional, local demo only)

Password for every account: `StatueTwin-Demo-2026` (set by `DEMO_PASSWORD` in `.env`).

| User | Role | Can do |
|---|---|---|
| `ft.demo` | Field Technician | Upload photographs (FR-01) |
| `co.demo`, `co2.demo` | Conservator (trusted reviewer) | Request analysis, edit masks, **GF** validation of another person's mask |
| `lc.demo`, `lc2.demo` | Lead Conservator (professional conservator) | Everything a conservator can, **GC** report approval, **GR** restoration approval, twin validation |
| `mc.demo`, `mc2.demo` | Museum Curator | Prepare visitor packs, **GP** publication approval, build exhibit packages |
| `re.demo` | Researcher | Read-only access to measurements and reports |
| `ml.demo` | ML Engineer | Model registry and evaluation views |
| `admin.demo` | Platform Administrator | Users, audit log and chain verification, system status |

Separation of duties: nobody can approve their own edit, report, request or pack (ADR-010), which is why each approving role has two accounts.

### Demo photographs

`demo_assets/B01_Input/1.png` … `6.png`, all CC0 photographs of ancient Egyptian sculpture from The Metropolitan Museum of Art (records in `demo_assets/_sources/`):

| Case | Object (Met accession) | Demonstrates |
|---|---|---|
| 1 | Large Seated Statue of Hatshepsut (27.3.163) | AI mask accepted unedited; mapping Complete; published |
| 2 | Statue of a Seated Man in a Cloak (30.8.73) | reviewer edits the mask, independent GF, mapping Complete, GR, GP, published with the GR-approved restoration hypothesis (labelled HYPOTHESIS) |
| 3 | Seated Statue of King Menkaure (37.6.1) | reviewer empties the mask; Complete (empty layer) |
| 4 | Large Kneeling Statue of Hatshepsut (*restricted*) | egress blocked; mapping Partial |
| 5 | Mentuhotep II in the Jubilee Garment | mapping Failed; publication blocked |
| 6 | Recumbent Lion | blurred on purpose: quality control rejects it |

Case 2 replaced an earlier non-Egyptian demonstration statue in December 2026; all its fixtures, hashes and measurements were regenerated with `python tools/fixtures/prepare_demo_assets.py --cases 2`.

Any other image is accepted and stored, but analysis answers "unsupported input: no prototype fixture for this image" instead of inventing a result.

## Architecture in one paragraph

A **modular monolith with asynchronous workers** (ADR-001). The Core API (FastAPI) holds the domain modules (auth, artifacts, analysis, review, measurement, reports, twin, restoration, publication, jobs, audit, admin) behind ports; `wiring.py` is the only composition root that binds adapters (PostgreSQL via SQLAlchemy, Redis Streams, S3 store, Ed25519 signer, fixture registry). Long work runs in worker pools (analysis ×2, twin, knowledge) that consume Redis Streams through a transactional outbox, report heartbeats and progress, and post results back over an internal API. Progress reaches the browser over Server-Sent Events. The offline exhibit is a separate container on an isolated network that only reads signed packages from a one-way volume.

```
browser ──► web (Caddy + React) ──► core-api (FastAPI modules) ──► postgres / redis / objectstore
                                        ▲  internal API           ▲ backnet (internal: no internet route)
                         worker-analysis ×2, worker-twin, worker-knowledge
core-api ──(signed package, one-way volume)──► exhibit (offline screen simulation, own network)
```

Diagrams: `docs/diagrams/` (C4 context, container, component, deployment, sequences). Decisions: `docs/adr/`.

## Repository layout

| Path | Contents |
|---|---|
| `backend/statuetwin/` | Core API: `kernel/` (errors, events, security), `ports/`, `adapters/`, `modules/<name>/` (models, api, router), `wiring.py`, `main.py` |
| `workers/statuetwin_workers/` | Worker runtime (queue, heartbeat, checkpoints), provider interfaces and fixture providers, job handlers |
| `shared/` | Code shared by API and workers (imaging QC, measurement, recognition) |
| `frontend/` | React + TypeScript (Vite): staff app and exhibit page |
| `exhibit/` | Offline exhibit server: signature and hash verification, key pinning, last-good package |
| `deploy/` | Caddy configuration |
| `demo_assets/` | Demo dataset B01-B10 and `manifest.json` (fixtures, labelled) |
| `tests/` | `unit/`, `integration/` (live stack), `architecture/` (conformance), `e2e/` |
| `experiments/` | QAS-1, QAS-2, QAS-3, QAS-8 scripts, raw results and charts |
| `docs/` | Milestone 3 and 4 documents, updated SAD, ADRs, diagrams, screenshots, slides |
| `tools/` | Fixture preparation and screenshot scripts |

## Tests

Windows (PowerShell):

```powershell
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r tests/requirements.txt
python -m pytest tests/unit tests/architecture -q
cd backend; lint-imports --config ..\.importlinter; cd ..
docker compose up -d --build
python tests/e2e/run_demo_workflow.py
python -m pytest tests/integration -q
cd frontend; npm ci; npx tsc --noEmit; npm run build; cd ..
```

Linux/macOS:

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r tests/requirements.txt
python -m pytest tests/unit tests/architecture -q          # no stack needed
(cd backend && lint-imports --config ../.importlinter)     # import-linter contracts
docker compose up -d --build                               # then, with the stack running:
python tests/e2e/run_demo_workflow.py                      # every demo case through B01-B10 (run first)
python -m pytest tests/integration -q                      # uses records created by the e2e run
```

**Last full run (12 Dec 2026, Windows 11 + Docker Desktop, after the optional restoration input to the visitor pack and the final audit):** 31 unit + 10 architecture tests passed, import-linter 2 contracts kept, integration 8 passed, end-to-end 238/238 checks. Raw output: `experiments/test_results/`.

On Windows, use `http://127.0.0.1:8000` rather than `localhost` for scripts (the defaults already do): `localhost` tries IPv6 first and adds about 2 s to every new connection.

## Quality-attribute experiments

Each script writes raw JSON to `experiments/<qas>/results/`; `python experiments/make_charts.py` draws the charts into `experiments/charts/`.

| Scenario | Command |
|---|---|
| QAS-1 performance (10 concurrent users) | `python experiments/qas1_performance/run.py --label baseline_2_analysis_workers` |
| QAS-2 availability (20 worker crashes) | `python experiments/qas2_recovery/run.py` (needs access to the Docker host) |
| QAS-3 security (50 unauthorised attempts) | `python experiments/qas3_security/run.py` |
| QAS-8 data protection (20 egress attempts) | `python experiments/qas8_egress/run.py` |

Docker Desktop's memory limit matters: with about 2 GB, a run with 10 analysis workers and 4096 px uploads made the kernel stop the object store (see Milestone 3, Section 6.1); with 4 GB the same run was clean. Raise the limit in Docker Desktop (Settings → Resources → Memory) before scaling workers.

## Building the documents, diagrams and screenshots

- Diagrams: `python tools/diagrams/build_diagrams.py` writes the `.drawio` sources in `docs/diagrams/` and exports PNG/SVG with the draw.io Desktop command line.
- PDFs and DOCX (Milestones 1–4 and SAD): needs pandoc and Chromium. On any OS, build the tool image once and run the builder in it:

```bash
docker build -t statuetwin/tools -f tools/docker/Dockerfile.tools tools/docker
docker run --rm -v "$PWD:/repo" -w /repo statuetwin/tools python docs/_build/build_docs.py
```

- Screenshots (stack running): `python tools/screenshots/prepare.py`, then `node tools/screenshots/capture.mjs` inside the same image (set `WEB` and `EXHIBIT` to `http://host.docker.internal:8080` and `:8090`).
- Presentation: `python docs/presentation/build_pptx.py`.

## Contributing

See `CONTRIBUTING.md`. Team repository: https://github.com/youssefmohamedabdelhamid/The-Pharaohs-Twinverse. The work is divided into five member areas; each member commits their own reviewed work from their own GitHub account.

## Team

| Member | Student ID | Assigned prototype responsibility |
|---|---|---|
| Youssef Mohamed Abdelhamid Mohamed | 231006856 | Core API domain modules; governance checkpoints GF, GC, GR, GP; composition root and database models; ADR-010 to ADR-020; architecture diagrams |
| Fatma Khalil Mohamed Khalil | 231014342 | Authentication and RBAC; security administration; login page, session handling, role-based navigation and user administration; tests and import-linter contracts; QAS experiments |
| Baraa Ayman Abdelshakour | 231014972 | Web application pages, mask editor, restoration comparison, 3D twin viewer, exhibit interface and server, screenshot tooling |
| Moustafa Waleed Mohamed Ezzat | 231014241 | Docker Compose deployment, networks and reverse proxy; worker runtime and provider interfaces; job orchestration; Redis, S3 and signing adapters |
| Amal Youssef Salah | 231005601 | Demonstration dataset and fixture generator; fixture providers; fixture recognition and seed; shared imaging library; document and presentation build |

These are assigned responsibilities; completed contributions are the members' own commits in this repository. The file-level assignment and the report sections of each member are in `CONTRIBUTION_MATRIX.md` and in the contribution table of each report.

## Acknowledgements

The demonstration photographs are CC0 images from The Metropolitan Museum of Art Open Access programme (records in `demo_assets/_sources/`).

## Known limitations

See Milestone 3 document, Section 13, and Milestone 4 technical debt. In short: fixtures instead of models; simulated latency on CPU; no migrations; single host; QAS-4 to QAS-7 not measured in this milestone; twin-surface values in mm use a simulated fixture scale (TD-11).
