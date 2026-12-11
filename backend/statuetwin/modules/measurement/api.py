"""Measurement (B4): classical image-plane measurement from GF-validated masks, and the
twin-surface re-measurement that a Complete or Partial crack mapping (B6) triggers."""
from __future__ import annotations

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from statuetwin_imaging.masks import load_mask
from statuetwin_imaging.measure import measure_mask, measure_twin_surface

from ... import wiring
from ...kernel import events
from ..audit import api as audit
from ..review import api as review
from ..twin.models import Twin
from .models import ConditionAssessment, Measurement, TwinSurfaceMeasurement


def compute(db: Session, version) -> Measurement:
    existing = db.execute(select(Measurement).where(Measurement.mask_version_id == version.id,
                                                    Measurement.basis == "image-plane")).scalar_one_or_none()
    if existing:
        return existing
    m = load_mask(wiring.object_store().get(version.object_key))
    # The prototype has no ChArUco detector, so no valid scale exists: values stay in px (NOT CALIBRATED).
    vals = measure_mask(m, gsd_mm_per_px=None)
    vals["mask_version_no"] = version.version_no
    vals["mask_kind"] = version.kind
    vals["mask_sha256"] = version.sha256
    row = Measurement(mask_version_id=version.id, capture_id=version.capture_id, session_id=version.session_id,
                      basis="image-plane", calibrated=False, values=vals, method=vals["method"])
    db.add(row)
    db.flush()
    audit.record(db, action="measurement.compute", subject_type="measurement", subject_id=row.id,
                 detail={"mask_version_id": version.id, "length_px": vals["length"]["value"],
                         "area_px2": vals["area"]["value"], "calibrated": False})
    return row


@events.subscribe("mask_validated")
def _on_validated(db: Session, version, actor) -> dict:
    row = compute(db, version)
    return {"measurement_id": row.id}


SURFACE_METHOD = "fixture-twin-surface-measure@1.0.0 (simulated scale; prototype fixture)"


def _union_mask(db: Session, versions) -> np.ndarray | None:
    masks = [load_mask(wiring.object_store().get(v.object_key)) > 0 for v in versions]
    if not masks:
        return None
    u = masks[0].copy()
    for m in masks[1:]:
        if m.shape == u.shape:
            u |= m
    return u


@events.subscribe("mapping_completed")
def remeasure_on_surface(db: Session, mapping) -> dict | None:
    """B6 -> B4: a Complete or Partial crack layer (including a validated empty layer) triggers a
    twin-surface re-measurement in mm with a standard uncertainty. Partial layers are measured only
    inside the mapped part. A Failed mapping produces no record. Image-plane rows are never touched."""
    if mapping.outcome not in ("Complete", "Complete (empty layer)", "Partial"):
        return None
    if db.execute(select(TwinSurfaceMeasurement).where(TwinSurfaceMeasurement.mapping_id == mapping.id)).first():
        return None
    st = mapping.stats or {}
    scale = st.get("surface_scale") or {}
    versions = [v for v in (review.get_version(db, i) for i in (mapping.mask_version_ids or [])) if v]
    twin_row = db.get(Twin, mapping.twin_id)
    trace = {"twin_id": mapping.twin_id, "twin_version_no": twin_row.version_no if twin_row else None,
             "twin_geometry_sha256": twin_row.geometry_sha256 if twin_row else None,
             "mapping_id": mapping.id, "crack_layer_key": mapping.layer_key, "mapping_outcome": mapping.outcome,
             "mask_versions": [{"id": v.id, "version_no": v.version_no, "capture_id": v.capture_id,
                                "sha256": v.sha256} for v in versions]}
    mask = _union_mask(db, versions)
    if not scale.get("mm_per_px") or mask is None:
        status, vals = "not_supported", {"basis": "twin_surface", "simulated": True,
                                         "reason": "the mapping provider supplied no surface scale"}
    else:
        rows = st.get("mapped_rows") if mapping.outcome == "Partial" else None
        vals = measure_twin_surface(mask if mapping.outcome != "Complete (empty layer)" else np.zeros_like(mask),
                                    scale["mm_per_px"], scale.get("relative_uncertainty", 0.05),
                                    st.get("mapping_error_px") or 0.0, rows)
        vals["scale"].update({k: scale.get(k) for k in ("catalog_height_mm", "statue_height_px", "derivation", "label")})
        vals["mapped_fraction"] = st.get("mapped_fraction")
        vals["crack_faces"] = st.get("crack_faces")
        status = "measured"
    vals["traceability"] = trace
    row = TwinSurfaceMeasurement(mapping_id=mapping.id, session_id=mapping.session_id, twin_id=mapping.twin_id,
                                 mask_version_ids=[v.id for v in versions], mapping_outcome=mapping.outcome,
                                 status=status, calibrated=False, values=vals, method=SURFACE_METHOD)
    db.add(row)
    db.flush()
    audit.record(db, action="measurement.twin_surface", subject_type="twin_surface_measurement", subject_id=row.id,
                 detail={"mapping_id": mapping.id, "outcome": mapping.outcome, "status": row.status,
                         "length_mm": vals.get("length_mm"), "simulated": True})
    return {"twin_surface_measurement_id": row.id}


def surface_for_session(db: Session, session_id: str) -> list[TwinSurfaceMeasurement]:
    return list(db.execute(select(TwinSurfaceMeasurement).where(TwinSurfaceMeasurement.session_id == session_id)
                           .order_by(TwinSurfaceMeasurement.created_at)).scalars())


def surface_dict(t: TwinSurfaceMeasurement) -> dict:
    return {"id": t.id, "basis": "twin_surface", "mapping_id": t.mapping_id, "twin_id": t.twin_id,
            "mask_version_ids": t.mask_version_ids, "mapping_outcome": t.mapping_outcome, "status": t.status,
            "calibrated": t.calibrated, "values": t.values, "method": t.method,
            "created_at": t.created_at.isoformat() if t.created_at else None}


def for_session(db: Session, session_id: str) -> list[Measurement]:
    return list(db.execute(select(Measurement).where(Measurement.session_id == session_id)
                           .order_by(Measurement.created_at)).scalars())


def latest_assessment(db: Session, session_id: str) -> ConditionAssessment | None:
    return db.execute(select(ConditionAssessment).where(ConditionAssessment.session_id == session_id)
                      .order_by(ConditionAssessment.created_at.desc()).limit(1)).scalar_one_or_none()


def to_dict(m: Measurement) -> dict:
    return {"id": m.id, "mask_version_id": m.mask_version_id, "capture_id": m.capture_id,
            "session_id": m.session_id, "basis": m.basis, "calibrated": m.calibrated, "values": m.values,
            "method": m.method, "created_at": m.created_at.isoformat() if m.created_at else None}
