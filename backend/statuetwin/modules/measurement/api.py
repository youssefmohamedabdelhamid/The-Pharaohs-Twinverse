"""Measurement (B4): classical image-plane measurement from GF-validated masks."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from statuetwin_imaging.masks import load_mask
from statuetwin_imaging.measure import measure_mask

from ... import wiring
from ...kernel import events
from ..audit import api as audit
from .models import ConditionAssessment, Measurement


def compute(db: Session, version) -> Measurement:
    existing = db.execute(select(Measurement).where(Measurement.mask_version_id == version.id)).scalar_one_or_none()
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
