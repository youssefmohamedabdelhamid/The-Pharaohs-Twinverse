"""Contribution tables for every document, from one source.

Each document lists only its own sections (number and exact title). The prototype
responsibilities are the same in every table. Writes docs/_team/<doc>.md as pandoc grid
tables, so cells can hold one item per line in both PDF and DOCX.

    python docs/_build/team_tables.py
"""
from __future__ import annotations

import textwrap
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent
REPO_URL = "https://github.com/youssefmohamedabdelhamid/The-Pharaohs-Twinverse"

MEMBERS = [  # key, full name, student ID
    ("Y", "Youssef Mohamed Abdelhamid Mohamed", "231006856"),
    ("F", "Fatma Khalil Mohamed Khalil", "231014342"),
    ("B", "Baraa Ayman Abdelshakour", "231014972"),
    ("M", "Moustafa Waleed Mohamed Ezzat", "231014241"),
    ("A", "Amal Youssef Salah", "231005601"),
]

PROTOTYPE = {
    "Y": ["Core API domain modules: artifacts, analysis, review, measurement, reports, twin, restoration, publication, audit",
          "Governance checkpoints GF, GC, GR and GP",
          "Composition root and database models",
          "ADR-010 to ADR-020; architecture diagrams"],
    "F": ["Authentication (Argon2id, JWT) and RBAC with separation of duties",
          "Security administration: audit-chain verification, egress gate",
          "Login page, session handling, role-based navigation, user administration",
          "Unit, architecture, integration and end-to-end tests; import-linter contracts",
          "QAS-1, QAS-2, QAS-3 and QAS-8 experiments"],
    "B": ["Web application pages and session workspace",
          "Crack mask editor and restoration comparison",
          "3D twin viewer",
          "Exhibit interface and offline exhibit server",
          "Screenshot tooling"],
    "M": ["Docker Compose deployment, networks and reverse proxy",
          "Worker runtime and provider interfaces",
          "Job orchestration: outbox, Redis Streams, Job Reaper",
          "Redis, S3 and signing adapters; tool image"],
    "A": ["Demonstration dataset B01–B10 and fixture generator",
          "Fixture provider implementations",
          "Fixture recognition and demonstration seed",
          "Shared imaging library",
          "Document and presentation build"],
}

SECTIONS = {
    "M3": {
        "Y": ["Section 1 — Introduction and scope", "Section 3 — Prototype architecture",
              "Section 5 — Architectural tactics implemented", "Section 8 — Design changes since Milestone 2",
              "Section 10 — Governance checkpoints in the prototype",
              "Section 10.1 — Restoration source (ADR-014)",
              "Section 10.2 — B1–B10 workflow consistency audit",
              "Section 10.3 — Twin-surface measurement (TD-11)",
              "Appendix A — Architecture decision records ADR-010 to ADR-020",
              "Appendix C — B1–B10 workflow consistency matrix"],
        "F": ["Section 6 — Quality-attribute evidence", "Section 6.3 — QAS-3 Security and integrity",
              "Section 6.4 — QAS-8 Data protection",
              "Section 6.6 — Repeated experiments after the workflow corrections and TD-11", "Section 7 — Architecture conformance",
              "Section 7.1 — Mapping table: architecture element → code", "Section 7.2 — How erosion is prevented",
              "Section 9 — Testing", "Section 11 — Data, privacy and labelling"],
        "B": ["Section 4 — End-to-end use cases implemented", "Section 4.2 — Screenshots of the running system",
              "Appendix B — Further screenshots"],
        "M": ["Section 2 — Running the prototype", "Section 6.1 — QAS-1 Performance", "Section 6.2 — QAS-2 Availability",
              "Section 6.5 — Scenarios not measured in this milestone", "Section 12 — Repository and README"],
        "A": ["Section 4.1 — Demonstration dataset and unsupported images", "Section 13 — Limitations and honest status",
              "Section 14 — Team and contributions", "References"],
    },
    "M4": {
        "Y": ["Section 2 — Business drivers and architecture summary", "Section 5 — Sensitivity points",
              "Section 6 — Trade-off points"],
        "F": ["Section 4.1 — S1 — Unauthorised approvals (QAS-3)", "Section 4.2 — S3 — Restricted-data egress (QAS-8)"],
        "B": ["Section 4.6 — S11 — Honest outputs for unknown images", "Section 10 — Conclusion"],
        "M": ["Section 4.3 — S4 — Worker crash (QAS-2)", "Section 4.4 — S6 — Analysis latency under load (QAS-1)",
              "Section 4.5 — S8 — Swap the analysis model (QAS-4)", "Section 8 — Technical debt and what we would change next"],
        "A": ["Section 1 — Purpose and method", "Section 3 — Utility tree", "Section 4 — Analysis of the top scenarios",
              "Section 7 — Risks and non-risks", "Section 9 — Evolution scenario",
              "Section 9.1 — How the architecture accommodates it", "Section 9.2 — Effort estimate",
              "Team and contributions", "References"],
    },
    "SAD": {
        "Y": ["Section 2 — Views (updated)", "Section 3 — Architecture decisions"],
        "F": ["Section 4 — Quality-attribute scenarios: status after Milestone 3"],
        "B": ["Document history", "Section 1 — Change log from Milestone 2"],
        "M": ["Section 5 — Risks"],
        "A": ["Section 6 — Open issues", "Team and contributions"],
    },
    "M1": {  # follows the section ownership of the original Milestone 1 submission
        "Y": ["Section 1 — System overview", "Section 3 — System context (C4 Level 1)"],
        "F": ["Revision note", "Section 7 — Architecturally significant requirements (ASRs), 7.1–7.4", "References"],
        "B": ["Section 5 — Quality attribute scenarios"],
        "M": ["Section 2 — Stakeholders and concerns", "Section 6 — Constraints, 6.1–6.3"],
        "A": ["Project and team", "Proposal", "Section 4 — Functional requirements", "Team and contributions of this update"],
    },
    "M2": {  # follows the section ownership of the original Milestone 2 submission
        "Y": ["Section 3 — Architectural Views, 3.1–3.5"],
        "F": ["Section 1 — Updated Requirements Summary", "Section 2 — Architectural Styles, Patterns and Tactics, 2.1–2.4"],
        "B": ["Section 4 — Interface Specifications, 4.1–4.5", "Section 5 — Architecture Decision Records"],
        "M": ["Revision note", "Section 7 — Risks and Open Issues, 7.1–7.3", "References"],
        "A": ["Team and contribution table", "Section 6 — Requirements Traceability Matrix",
              "Team and contributions of this update"],
    },
}

EDITOR = {"M1": "Fatma Khalil Mohamed Khalil", "M2": "Moustafa Waleed Mohamed Ezzat", "SAD": "Youssef Mohamed Abdelhamid Mohamed"}
WIDTHS = [21, 10, 42, 44]
HEAD = ["Member", "Student ID", "Assigned prototype responsibility", "Assigned report sections"]
ACK = ("Image credit: CC0 photographs from The Metropolitan Museum of Art Open Access programme "
       "(`demo_assets/_sources/`).")


def cell(items: list[str] | str, w: int) -> list[str]:
    if isinstance(items, str):
        return textwrap.wrap(items, w, break_on_hyphens=False) or [""]
    out: list[str] = []
    for it in items:
        wrapped = textwrap.wrap(it, w - 2, break_on_hyphens=False)
        out += ["- " + wrapped[0]] + ["  " + l for l in wrapped[1:]]
    return out


def grid(rows: list[list], widths: list[int] | None = None) -> str:
    WIDTHS = widths or globals()["WIDTHS"]
    sep = "+" + "+".join("-" * (w + 2) for w in WIDTHS) + "+"
    hsep = sep.replace("-", "=")

    def line(r):
        cells = [cell(c, w) for c, w in zip(r, WIDTHS)]
        h = max(len(c) for c in cells)
        return "\n".join("| " + " | ".join((c[i] if i < len(c) else "").ljust(w) for c, w in zip(cells, WIDTHS)) + " |"
                         for i in range(h))
    body = [sep, line(HEAD), hsep]
    for r in rows:
        body += [line(r), sep]
    return "\n".join(body)


def table(doc: str) -> str:
    rows = [[n, i, PROTOTYPE[k], SECTIONS[doc][k]] for k, n, i in MEMBERS]
    longest = max(len(x) for k in SECTIONS[doc] for x in SECTIONS[doc][k]) + 2
    sec_w = max(30, min(WIDTHS[3], longest))
    widths = [WIDTHS[0], WIDTHS[1], WIDTHS[2] + WIDTHS[3] - sec_w, sec_w]
    note = ("Responsibilities are assigned; completed contributions are the members' own commits in the team "
            f"repository ({REPO_URL}). File-level assignment: `CONTRIBUTION_MATRIX.md`.")
    if doc in EDITOR:
        note += f" Document editor: {EDITOR[doc]}."
    credit = f" {ACK}" if doc == "M3" else ""  # only M3 shows the museum photographs
    return f"{grid(rows, widths)}\n\n{note}{credit}\n"


def main() -> None:
    out = DOCS / "_team"
    out.mkdir(exist_ok=True)
    for doc in SECTIONS:
        (out / f"{doc}.md").write_text(table(doc), encoding="utf-8")
    print("written", ", ".join(SECTIONS))


if __name__ == "__main__":
    main()
