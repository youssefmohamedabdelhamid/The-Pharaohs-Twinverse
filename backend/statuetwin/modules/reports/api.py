"""Evidence & Retrieval and Report Generation (B7): evidence bundle, deterministic
claim verification (cite-or-abstain) and GC rules."""
from __future__ import annotations

import hashlib
import json
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..artifacts import api as artifacts
from ..artifacts.models import Capture
from ..measurement import api as measurement
from ..review import api as review
from ..twin import api as twin
from .models import CorpusSource, ReportVersion

NUM = re.compile(r"\d+(?:[.,]\d+)?")
DISCLAIMER = ("Decision support only: StatueTwin documents condition and never authorizes physical treatment. "
              "AI-derived values in this prototype come from prepared fixtures, not from a trained model.")


def build_evidence(db: Session, session_id: str) -> dict:
    """Versioned evidence bundle (S13). Restorations are excluded by construction."""
    s = artifacts.get_session(db, session_id)
    a = artifacts.get_artifact(db, s.artifact_id)
    items: list[dict] = []

    def add(kind, label, value, source):
        items.append({"id": f"E{len(items) + 1}", "kind": kind, "label": label, "value": str(value),
                      "source": source})

    add("catalog", "Title", a.title, a.source_url or "artifact record")
    add("catalog", "Accession number", a.accession_number, a.source_url or "artifact record")
    if a.object_date:
        add("catalog", "Date", a.object_date, a.source_url or "artifact record")
    add("catalog", "Catalog material (confirmed)", s.confirmed_material or a.catalog_material or "not confirmed",
        f"catalog confirmation by user {s.confirmed_by}" if s.catalog_confirmed else "artifact record")
    caps = db.execute(select(Capture).where(Capture.session_id == s.id)).scalars().all()
    for c in caps:
        add("provenance", f"Photograph {c.filename}", f"SHA-256 {c.sha256[:16]}…, source {c.provenance.get('source')}, "
            f"licence {c.licence}", f"capture {c.id}")
    for m in measurement.for_session(db, s.id):
        v = m.values
        add("measurement", f"Crack length (mask v{v.get('mask_version_no')})",
            f"{v['length']['value']} {v['length']['unit']}", f"measurement {m.id} (GF-validated mask)")
        add("measurement", f"Crack area (mask v{v.get('mask_version_no')})",
            f"{v['area']['value']} {v['area']['unit']}", f"measurement {m.id}")
        add("measurement", f"Mean / max width (mask v{v.get('mask_version_no')})",
            f"{v['mean_width']['value']} / {v['max_width']['value']} {v['mean_width']['unit']}", f"measurement {m.id}")
        add("measurement", "Crack instances", v["crack_instances"], f"measurement {m.id}")
        add("measurement", "Calibration status", v["calibration_status"], f"measurement {m.id}")
    for t in measurement.surface_for_session(db, s.id):
        tv = t.values
        src = f"twin-surface measurement {t.id} (mapping {t.mapping_id}, twin {t.twin_id})"
        if t.status != "measured" or "length_mm" not in tv:
            add("measurement", f"Twin-surface re-measurement ({t.mapping_outcome})",
                f"status {t.status}; no surface values", src)
            continue
        part = f", measured only in the mapped part ({tv['unmapped_regions']} region(s) outside it)" \
            if t.mapping_outcome == "Partial" else ""
        add("measurement", f"Twin-surface crack length ({t.mapping_outcome})",
            f"{tv['length_mm']} ± {tv['length_uncertainty_mm']} mm over {tv['mapped_regions']} region(s){part} "
            "(SIMULATED fixture scale)", src)
        add("measurement", f"Twin-surface crack width ({t.mapping_outcome})",
            f"mean {tv['mean_width_mm']} mm, max {tv['max_width_mm']} ± {tv['width_uncertainty_mm']} mm "
            "(SIMULATED fixture scale)", src)
    for mv in twin.masks_validated(db, s.id) or []:
        dec = [d for d in review.decisions_for(db, mv.id) if d["checkpoint"] == "GF"]
        add("validation", f"GF decision (mask v{mv.version_no})",
            f"{dec[-1]['decision'] if dec else 'validated'} by user {dec[-1]['actor_id'] if dec else '?'}",
            f"approval record {dec[-1]['id'] if dec else ''}")
    layer = twin.best_layer(db, s.id)
    if layer:
        add("mapping", "3D crack map", layer.outcome, f"mapping {layer.id} (prototype fixture)")
    ass = measurement.latest_assessment(db, s.id)
    add("assessment", "Severity", ass.severity if ass else "Not Assessed", "condition assessment")
    corpus = [{"id": f"S:{c.ref_key}", "ref_key": c.ref_key, "citation": c.citation, "topic": c.topic,
               "passage": c.passage, "verified": c.verified}
              for c in db.execute(select(CorpusSource).where(CorpusSource.verified.is_(True))).scalars()]
    return {"session_id": s.id, "artifact_id": a.id, "items": items, "corpus": corpus,
            "classification": a.data_classification, "mapping_included": bool(layer),
            "excluded": ["2D restoration candidates (hypotheses)"]}


def verify_claims(claims: list[dict], evidence: dict) -> list[dict]:
    """Deterministic cite-or-abstain verifier. A claim is supported only when:
      * fact / measurement: it cites existing evidence and every number in its text
        appears in the cited evidence values;
      * interpretation: it cites a verified corpus source;
      * examination_required / limitation: always allowed (abstention or system text).
    """
    ev = {i["id"]: i for i in evidence.get("items", [])}
    corpus = {c["id"]: c for c in evidence.get("corpus", []) if c.get("verified")}
    out = []
    for c in claims:
        c = {**c}
        kind = c.get("kind", "fact")
        cites = c.get("citations", [])
        reason = None
        if kind in ("examination_required", "limitation"):
            ok = True
        elif kind == "interpretation":
            ok = any(x in corpus for x in cites)
            reason = None if ok else "Interpretations need a verified conservation-corpus source."
        else:
            cited = [ev[x] for x in cites if x in ev]
            ok = bool(cited)
            if ok:
                hay = " ".join(i["value"] + " " + i["label"] for i in cited)
                nums = [n for n in NUM.findall(c.get("text", "")) if n not in hay]
                if nums:
                    ok, reason = False, f"Numbers {nums} are not in the cited evidence."
            else:
                reason = "No valid evidence citation."
        c["support"] = "supported" if ok else "unsupported"
        c["verification_note"] = reason
        out.append(c)
    return out


def content_hash(claims: list[dict]) -> str:
    return hashlib.sha256(json.dumps(claims, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def version_dict(v: ReportVersion) -> dict:
    return {"id": v.id, "report_id": v.report_id, "version_no": v.version_no, "parent_id": v.parent_id,
            "status": v.status, "claims": v.claims, "evidence": v.evidence, "last_editor_id": v.last_editor_id,
            "substantive_edit": v.substantive_edit, "content_hash": v.content_hash, "job_id": v.job_id,
            "frozen": v.frozen, "unsupported_count": v.unsupported_count, "note": v.note,
            "created_at": v.created_at.isoformat() if v.created_at else None}
