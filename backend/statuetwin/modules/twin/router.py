from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ... import wiring
from ...db import get_db, utcnow
from ...kernel.errors import ApiError, not_found
from ..artifacts import api as artifacts
from ..audit import api as audit
from ..auth.api import Actor, current_actor, require
from ..jobs import api as jobs
from . import api
from .models import Mapping, Registration, Twin

router = APIRouter(tags=["3D twin & mapping (B5, B6)"])

MIN_OVERLAPPING_VIEWS = 20


class TwinRequestIn(BaseModel):
    source: str = Field(pattern="^(photogrammetry|scan_import)$")
    scan_provenance: str | None = None


@router.get("/sessions/{session_id}/twin")
def twin_state(session_id: str, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    require(actor, "artifact.read")
    twins = db.execute(select(Twin).where(Twin.session_id == session_id).order_by(Twin.version_no)).scalars().all()
    maps = db.execute(select(Mapping).where(Mapping.session_id == session_id).order_by(Mapping.created_at)).scalars()
    regs = db.execute(select(Registration).where(Registration.session_id == session_id)).scalars()
    return {"twins": [api.twin_dict(t) for t in twins], "mappings": [api.mapping_dict(m) for m in maps],
            "registrations": [{"id": r.id, "twin_id": r.twin_id, "capture_id": r.capture_id, "status": r.status,
                               "residual_px": r.residual_px, "limit_px": r.limit_px, "method": r.method}
                              for r in regs],
            "readiness": api.readiness(db, session_id),
            "min_overlapping_views": MIN_OVERLAPPING_VIEWS}


@router.post("/sessions/{session_id}/twin-requests", status_code=202)
def request_twin(session_id: str, body: TwinRequestIn, actor: Actor = Depends(current_actor),
                 db: Session = Depends(get_db)):
    require(actor, "twin.manage", subject_type="session", subject_id=session_id)
    s = artifacts.get_session(db, session_id)
    caps = api.analysable_captures(db, session_id)
    usable = [c for c in caps]
    no = (db.execute(select(func.max(Twin.version_no)).where(Twin.session_id == s.id)).scalar() or 0) + 1
    if body.source == "photogrammetry":
        # Rule: 3D needs enough suitable overlapping views; one photograph is never sufficient.
        t = Twin(session_id=s.id, version_no=no, source="photogrammetry", status="needs_more_views",
                 requested_by=actor.id,
                 note=(f"Photogrammetric reconstruction needs at least {MIN_OVERLAPPING_VIEWS} suitable overlapping "
                       f"views; this session has {len(usable)} usable photograph(s). Supplementary capture requested. "
                       "The prototype never reconstructs geometry from a single photograph."))
        db.add(t)
        db.flush()
        audit.record(db, action="twin.supplementary_capture_requested", actor=actor, subject_type="twin",
                     subject_id=t.id, detail={"usable_views": len(usable), "required": MIN_OVERLAPPING_VIEWS})
        db.commit()
        return {"twin": api.twin_dict(t), "job": None}
    case_ids = sorted({c.case_id for c in caps if c.case_id})
    if not case_ids:
        raise ApiError(422, "unsupported_input", "No prepared scan fixture exists for this session",
                       "Scan import in the prototype loads a prepared fixture for a recognized demonstration case.")
    t = Twin(session_id=s.id, version_no=no, source="scan_import", status="importing", requested_by=actor.id,
             provenance={"declared_scan_provenance": body.scan_provenance or "not stated",
                         "fixture_case": case_ids[0],
                         "honesty_note": "PROTOTYPE FIXTURE: a prepared 2.5D relief proxy stands in for an imported "
                                         "scan. StatueTwin did not reconstruct it from the uploaded photograph."})
    db.add(t)
    db.flush()
    job, _ = jobs.enqueue(db, job_type="twin_import", subject_type="twin", subject_id=t.id, session_id=s.id,
                          payload={"case_id": case_ids[0], "output_prefix": f"output/twin/{s.id}/v{no}"},
                          idempotency_key=f"twin:{t.id}", actor=actor)
    t.job_id = job.id
    db.commit()
    return {"twin": api.twin_dict(t), "job": jobs.to_dict(job)}


class ValidateIn(BaseModel):
    decision: str = Field(pattern="^(validate|reject)$")
    reference_distances: list[dict] = []
    reason: str | None = None


@router.post("/twins/{twin_id}/validation")
def validate_twin(twin_id: str, body: ValidateIn, actor: Actor = Depends(current_actor),
                  db: Session = Depends(get_db)):
    require(actor, "twin.manage", subject_type="twin", subject_id=twin_id)
    t = db.get(Twin, twin_id)
    if not t:
        raise not_found("Twin")
    if t.status != "ready_for_validation":
        raise ApiError(409, "invalid_state", f"Twin is {t.status}; only an imported, not yet validated twin can be decided")
    t.status = "validated" if body.decision == "validate" else "rejected"
    t.validated_by, t.validated_at = actor.id, utcnow()
    t.validation = {"decision": body.decision, "reference_distances": body.reference_distances,
                    "scale_check": "SIMULATED in the prototype: the fixture proxy has no metric scale, so the "
                                   "<= 1% held-out scale-error rule (NFR-07) was not evaluated.",
                    "reason": body.reason}
    audit.record(db, action=f"twin.{body.decision}", actor=actor, subject_type="twin", subject_id=t.id,
                 reason=body.reason)
    effect = api.check_and_queue(db, t.session_id, actor, trigger="twin validated") if t.status == "validated" else None
    db.commit()
    return {"twin": api.twin_dict(t), "effect": effect}


@router.post("/twins/{twin_id}/registrations/{capture_id}")
def verify_registration(twin_id: str, capture_id: str, actor: Actor = Depends(current_actor),
                        db: Session = Depends(get_db)):
    require(actor, "twin.manage", subject_type="twin", subject_id=twin_id)
    t = db.get(Twin, twin_id)
    c = artifacts.get_capture(db, capture_id)
    if not t or t.session_id != c.session_id:
        raise ApiError(422, "validation_error", "Twin and photograph belong to different sessions")
    if t.status not in ("ready_for_validation", "validated"):
        raise ApiError(409, "invalid_state", "Registration needs an imported twin")
    r = db.execute(select(Registration).where(Registration.twin_id == t.id,
                                              Registration.capture_id == c.id)).scalar_one_or_none()
    if r:
        raise ApiError(409, "already_verified", "Registration for this photograph is already recorded")
    residual = 0.64  # prepared check-point residual (fixture); limit 1.0 px (Section 3.4)
    r = Registration(twin_id=t.id, capture_id=c.id, session_id=t.session_id, residual_px=residual, limit_px=1.0,
                     status="verified" if residual <= 1.0 else "rejected", verified_by=actor.id,
                     method="PROTOTYPE FIXTURE residual; no geometric registration was computed")
    db.add(r)
    db.flush()
    audit.record(db, action="registration.verify", actor=actor, subject_type="registration", subject_id=r.id,
                 detail={"residual_px": residual, "status": r.status})
    effect = api.check_and_queue(db, t.session_id, actor, trigger="registration verified")
    db.commit()
    return {"registration_id": r.id, "status": r.status, "residual_px": residual, "effect": effect}


@router.post("/sessions/{session_id}/mapping-readiness")
def recheck(session_id: str, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    require(actor, "twin.manage", subject_type="session", subject_id=session_id)
    eff = api.check_and_queue(db, session_id, actor, trigger="manual re-check")
    db.commit()
    return eff
