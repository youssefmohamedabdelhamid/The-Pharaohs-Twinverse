"""Virtual Restoration (B8) and the GR checkpoint.

Rules implemented here:
* Restoration is optional and runs only when a user requests it for one photograph.
* It uses the photograph's GF-validated mask, so modifications are restricted to validated
  damage regions and the candidate's provenance points to an approved mask version.
  It does not need 3D, a conservation report or publication.
* A validated empty mask has no damage region, so no candidate is produced.
* The candidate may change pixels only inside that mask: 0 changed pixels outside is a hard
  precondition (Sanity Checking on ingest, re-checked at GR).
* GR is decided by a Lead Conservator who did not request the candidate (separation of duties).
* Every candidate is a hypothesis. The "HYPOTHESIS" label is a display overlay drawn by clients;
  it is never burnt into the stored candidate, and candidates never feed evidence layers.
"""
from __future__ import annotations

import io

import numpy as np
from fastapi import APIRouter, Depends
from PIL import Image
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from statuetwin_imaging.masks import load_mask, outside_mask_changes

from ... import wiring
from ...db import get_db
from ...kernel.errors import ApiError, not_found
from ..artifacts import api as artifacts
from ..audit import api as audit
from ..auth.api import Actor, current_actor, require, require_independent, user_brief
from ..jobs import api as jobs
from ..review import api as review
from .models import RestorationCandidate

router = APIRouter(tags=["virtual restoration & GR (B8)"])

SOURCE_RULE = ("Restoration uses the GF-validated mask of the photograph, so changes stay inside validated "
               "damage regions and the candidate is traceable to an approved mask version (ADR-014).")


def cand_dict(db: Session, r: RestorationCandidate) -> dict:
    return {"id": r.id, "capture_id": r.capture_id, "session_id": r.session_id,
            "source_mask_version_id": r.source_mask_version_id, "source_mask_kind": r.source_mask_kind,
            "requested_by": user_brief(db, r.requested_by), "decided_by": user_brief(db, r.decided_by),
            "status": r.status, "job_id": r.job_id, "sha256": r.sha256, "provider": r.provider, "method": r.method,
            "outside_changed_pixels": r.outside_changed_pixels, "inside_changed_pixels": r.inside_changed_pixels,
            "frozen": r.frozen, "note": r.note, "label": "HYPOTHESIS - not evidence of the original appearance",
            "candidate_url": f"/api/v1/files/{r.object_key}" if r.object_key else None,
            "decisions": review.decisions_for(db, r.id), "source_rule": SOURCE_RULE,
            "created_at": r.created_at.isoformat() if r.created_at else None}


@router.post("/captures/{capture_id}/restorations", status_code=202)
def request_restoration(capture_id: str, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    require(actor, "restoration.request", subject_type="capture", subject_id=capture_id)
    c, s, a = artifacts.context(db, capture_id)
    if c.qc_status != "usable":
        raise ApiError(409, "qc_failed", "Restoration needs a photograph that passed quality control")
    case_id = artifacts.require_supported_case(c, "Virtual restoration")
    src = review.validated_for_capture(db, c.id)
    if not src:
        raise ApiError(409, "gf_missing", "Restoration needs a GF-validated mask for this photograph",
                       "Validate the crack mask at GF first; restoration never uses an unreviewed mask.")
    if not src.pixel_count:
        raise ApiError(409, "empty_mask", "The GF-validated mask is empty, so there is no damage region to restore")
    existing = db.execute(select(RestorationCandidate).where(RestorationCandidate.capture_id == c.id,
                                                             RestorationCandidate.source_mask_version_id == src.id,
                                                             RestorationCandidate.requested_by == actor.id,
                                                             RestorationCandidate.status.in_(["queued", "candidate"])))\
        .scalar_one_or_none()
    if existing:
        return {"candidate": cand_dict(db, existing), "created": False}
    r = RestorationCandidate(capture_id=c.id, session_id=s.id, source_mask_version_id=src.id,
                             source_mask_kind=src.kind, requested_by=actor.id)
    db.add(r)
    db.flush()
    job, _ = jobs.enqueue(db, job_type="restoration", subject_type="restoration", subject_id=r.id, session_id=s.id,
                          payload={"case_id": case_id, "object_key": c.object_key, "sha256": c.sha256,
                                   "mask_key": src.object_key, "mask_sha256": src.sha256,
                                   "output_prefix": f"{artifacts.output_prefix(db, c.id, 'B08_restoration')}/{r.id}"},
                          idempotency_key=f"rest:{r.id}", actor=actor)
    r.job_id = job.id
    db.commit()
    return {"candidate": cand_dict(db, r), "job": jobs.to_dict(job), "created": True}


def _check_outside(db: Session, r: RestorationCandidate, candidate_bytes: bytes) -> tuple[int, int]:
    c = artifacts.get_capture(db, r.capture_id)
    store = wiring.object_store()
    orig = np.asarray(Image.open(io.BytesIO(store.get(c.object_key))).convert("RGB"))
    cand = np.asarray(Image.open(io.BytesIO(candidate_bytes)).convert("RGB"))
    mask = load_mask(store.get(review.get_version(db, r.source_mask_version_id).object_key),
                     size=(orig.shape[1], orig.shape[0]))
    outside = outside_mask_changes(orig, cand, mask)
    inside = int((np.any(orig != cand, axis=-1) & (mask > 0)).sum())
    return outside, inside


@jobs.on_result("restoration")
def _ingest(db: Session, job, outputs: dict) -> dict:
    r = db.get(RestorationCandidate, job.subject_id)
    data = wiring.object_store().get(outputs["candidate_key"])
    try:
        outside, inside = _check_outside(db, r, data)
    except ValueError as exc:
        raise ApiError(422, "contract_violation", "Restoration candidate does not match the photograph", str(exc))
    r.outside_changed_pixels, r.inside_changed_pixels = outside, inside
    r.object_key, r.sha256 = outputs["candidate_key"], outputs.get("candidate_sha256")
    r.provider, r.method = outputs.get("provider"), outputs.get("method")
    if outside != 0:
        r.status = "failed"
        r.note = f"Rejected on ingest: {outside} pixel(s) changed outside the mask (rule requires 0)."
        audit.record(db, action="restoration.sanity_failed", outcome="error", subject_type="restoration",
                     subject_id=r.id, detail={"outside_changed_pixels": outside})
    else:
        r.status = "candidate"
        r.note = "PROTOTYPE FIXTURE: classical inpainting prepared offline; hypothesis only."
    return {"restoration_id": r.id, "outside_changed_pixels": outside, "status": r.status}


@jobs.on_failure("restoration")
def _failed(db: Session, job):
    r = db.get(RestorationCandidate, job.subject_id)
    if r:
        r.status, r.note = "failed", job.error


@router.get("/captures/{capture_id}/restorations")
def list_for_capture(capture_id: str, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    require(actor, "records.browse") if not actor.has("restoration.request") else None
    rows = db.execute(select(RestorationCandidate).where(RestorationCandidate.capture_id == capture_id)
                      .order_by(RestorationCandidate.created_at)).scalars()
    return [cand_dict(db, r) for r in rows]


@router.get("/restorations")
def list_all(actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    if not (actor.has("restoration.request") or actor.has("records.browse")):
        require(actor, "restoration.request")
    rows = db.execute(select(RestorationCandidate).order_by(RestorationCandidate.created_at.desc())).scalars()
    return [cand_dict(db, r) for r in rows]


@router.get("/restorations/{rid}")
def get_one(rid: str, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    if not (actor.has("restoration.request") or actor.has("records.browse")):
        require(actor, "restoration.request")
    r = db.get(RestorationCandidate, rid)
    if not r:
        raise not_found("Restoration candidate")
    return cand_dict(db, r)


class GrIn(BaseModel):
    decision: str = Field(pattern="^(approve|reject)$")
    reason: str | None = None


@router.post("/restorations/{rid}/gr")
def gr_decision(rid: str, body: GrIn, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    require(actor, "restoration.review", subject_type="restoration", subject_id=rid)
    r = db.execute(select(RestorationCandidate).where(RestorationCandidate.id == rid).with_for_update())\
        .scalar_one_or_none()
    if not r:
        raise not_found("Restoration candidate")
    require_independent(actor, "restoration.review", {r.requested_by},
                        "The requester of a restoration candidate cannot decide GR on it.",
                        subject_type="restoration", subject_id=r.id)
    if r.status != "candidate" or r.frozen:
        raise ApiError(409, "invalid_state", f"Candidate is {r.status}")
    if body.decision == "reject" and not body.reason:
        raise ApiError(422, "validation_error", "A reason is required when rejecting")
    # GR precondition re-checked on the stored bytes (not on the stored number).
    data = wiring.object_store().get(r.object_key)
    outside, _ = _check_outside(db, r, data)
    if outside != 0:
        raise ApiError(409, "outside_mask_changes", f"{outside} pixel(s) changed outside the mask; GR refused")
    r.status = "approved" if body.decision == "approve" else "rejected"
    r.frozen, r.decided_by = True, actor.id
    rec = review.record_decision(db, checkpoint="GR", subject_type="restoration", subject_id=r.id,
                                 decision=body.decision, actor=actor, reason=body.reason, subject_hash=r.sha256)
    audit.record(db, action="gr.decide", actor=actor, subject_type="restoration", subject_id=r.id,
                 detail={"decision": body.decision, "approval_id": rec.id, "outside_changed_pixels": outside,
                         "label": "hypothesis"}, reason=body.reason)
    db.commit()
    return cand_dict(db, r)
