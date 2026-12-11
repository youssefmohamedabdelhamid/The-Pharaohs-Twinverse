from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ...db import get_db
from ...kernel.errors import ApiError
from ..artifacts import api as artifacts
from ..audit import api as audit
from ..auth.api import Actor, current_actor, require
from . import api
from .models import ConditionAssessment, Measurement

router = APIRouter(tags=["measurement (B4)"])


@router.get("/sessions/{session_id}/measurements")
def session_measurements(session_id: str, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    require(actor, "measurement.read", subject_type="session", subject_id=session_id)
    a = api.latest_assessment(db, session_id)
    return {"measurements": [api.to_dict(m) for m in api.for_session(db, session_id)],
            "twin_surface": [api.surface_dict(t) for t in api.surface_for_session(db, session_id)],
            "assessment": {"severity": a.severity, "rubric_version": a.rubric_version, "notes": a.notes,
                           "assessed_by": a.assessed_by} if a else {"severity": "Not Assessed"}}


@router.get("/artifacts/{artifact_id}/history")
def inspection_history(artifact_id: str, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    """FR-13: inspection history across epochs, one row per version-specific measurement."""
    require(actor, "measurement.read", subject_type="artifact", subject_id=artifact_id)
    art = artifacts.get_artifact(db, artifact_id)
    from ..artifacts.models import InspectionSession
    out = []
    for s in db.execute(select(InspectionSession).where(InspectionSession.artifact_id == art.id)
                        .order_by(InspectionSession.epoch_no)).scalars():
        out.append({"session_id": s.id, "label": s.label, "epoch_no": s.epoch_no,
                    "measurements": [api.to_dict(m) for m in api.for_session(db, s.id)]})
    return out


SEVERITY = "^(Not Assessed|Stable|Minor|Moderate|Severe)$"


class AssessmentIn(BaseModel):
    """Severity is optional. "Not Assessed" is the default; a grade is recorded only by a
    professional conservator against a named institutional rubric. The system never infers it."""
    severity: str = Field(default="Not Assessed", pattern=SEVERITY)
    rubric_version: str | None = None
    notes: str | None = None


@router.post("/sessions/{session_id}/assessment", status_code=201)
def record_assessment(session_id: str, body: AssessmentIn, actor: Actor = Depends(current_actor),
                      db: Session = Depends(get_db)):
    require(actor, "assessment.record", subject_type="session", subject_id=session_id)
    if body.severity != "Not Assessed":
        if not actor.qualifications.get("professional_conservator"):
            raise ApiError(403, "missing_qualification",
                           "A severity grade requires the professional-conservator qualification; record Not Assessed")
        if not body.rubric_version:
            raise ApiError(422, "validation_error", "A severity grade needs the institution's rubric version")
    a = ConditionAssessment(session_id=session_id, severity=body.severity, rubric_version=body.rubric_version,
                            notes=body.notes, assessed_by=actor.id)
    db.add(a)
    db.flush()
    audit.record(db, action="assessment.record", actor=actor, subject_type="session", subject_id=session_id,
                 detail={"severity": body.severity})
    db.commit()
    return {"id": a.id, "severity": a.severity}
