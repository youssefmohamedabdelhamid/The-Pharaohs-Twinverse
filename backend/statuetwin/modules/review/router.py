from __future__ import annotations

import hashlib

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from statuetwin_imaging.masks import load_mask, mask_to_png

from ... import wiring
from ...db import get_db
from ...kernel import events
from ...kernel.errors import ApiError, not_found
from ..artifacts import api as artifacts
from ..audit import api as audit
from ..auth.api import Actor, current_actor, require, require_independent, require_qualification
from . import api
from .models import MaskVersion

router = APIRouter(tags=["mask review & GF (B3)"])


@router.get("/captures/{capture_id}/mask-versions")
def list_versions(capture_id: str, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    require(actor, "artifact.read")
    rows = db.execute(select(MaskVersion).where(MaskVersion.capture_id == capture_id)
                      .order_by(MaskVersion.version_no)).scalars()
    return [{**api.version_dict(v), "decisions": api.decisions_for(db, v.id)} for v in rows]


@router.get("/mask-versions/{version_id}/mask.png")
def mask_png(version_id: str, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    require(actor, "artifact.read")
    v = api.get_version(db, version_id)
    if not v:
        raise not_found("Mask version")
    data = wiring.object_store().get(v.object_key)
    if hashlib.sha256(data).hexdigest() != v.sha256:
        raise ApiError(409, "hash_mismatch", "Stored mask failed its SHA-256 check")
    return Response(data, media_type="image/png", headers={"Cache-Control": "private, max-age=86400"})


@router.post("/captures/{capture_id}/mask-versions", status_code=201)
async def submit_edit(capture_id: str, parent_id: str = Form(...), note: str | None = Form(None),
                      mask: UploadFile = File(...), actor: Actor = Depends(current_actor),
                      db: Session = Depends(get_db)):
    """Save the reviewer's actual edited mask as a new version (FR-09). Never overwrites."""
    require(actor, "mask.edit", subject_type="capture", subject_id=capture_id)
    c, s, a = artifacts.context(db, capture_id)
    if api.validated_for_capture(db, c.id):
        raise ApiError(409, "already_validated",
                       "This photograph already has a GF-validated mask; validated evidence is frozen",
                       "Open a new inspection session to document a changed condition.")
    parent = api.get_version(db, parent_id)
    if not parent or parent.capture_id != c.id:
        raise ApiError(422, "validation_error", "Parent mask version does not belong to this photograph")
    raw = await mask.read()
    try:
        m = load_mask(raw, size=(c.width, c.height))
    except Exception as exc:
        raise ApiError(422, "invalid_mask", "Mask must be a PNG with the photograph's exact size", str(exc))
    png = mask_to_png(m)
    digest = hashlib.sha256(png).hexdigest()
    no = api.next_version_no(db, c.id)
    key = f"{artifacts.output_prefix(db, c.id, 'B03_masks')}/v{no}/{digest}.png"
    wiring.object_store().put(key, png, "image/png", write_once=True)
    v = MaskVersion(capture_id=c.id, session_id=s.id, version_no=no, run_no=parent.run_no, kind="edited",
                    parent_id=parent.id, object_key=key, sha256=digest, created_by=actor.id, status="submitted",
                    pixel_count=int(m.sum()), note=note, simulated=False, provider=f"edited-by:{actor.username}")
    db.add(v)
    db.flush()
    audit.record(db, action="mask.edit", actor=actor, subject_type="mask_version", subject_id=v.id,
                 detail={"capture_id": c.id, "parent_version": parent.version_no, "version": no, "sha256": digest,
                         "pixels": v.pixel_count, "parent_pixels": parent.pixel_count})
    db.commit()
    return api.version_dict(v)


class GFIn(BaseModel):
    decision: str = Field(pattern="^(accept|reject|requires_further_validation)$")
    reason: str | None = None


@router.post("/mask-versions/{version_id}/gf")
def gf_decision(version_id: str, body: GFIn, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    """GF: an authorized trained reviewer who is not the last editor decides (Table 3.6)."""
    require(actor, "mask.validate", subject_type="mask_version", subject_id=version_id)
    require_qualification(actor, "trained_reviewer", "mask.validate", "mask_version", version_id)
    v = db.execute(select(MaskVersion).where(MaskVersion.id == version_id).with_for_update()).scalar_one_or_none()
    if not v:
        raise not_found("Mask version")
    require_independent(actor, "mask.validate", {v.created_by},
                        "The last editor of a mask version cannot validate it; an independent reviewer must.",
                        subject_type="mask_version", subject_id=v.id)
    if v.frozen or v.status in ("validated", "rejected"):
        audit.record(db, action="gf.decide", actor=actor, outcome="denied", subject_type="mask_version",
                     subject_id=v.id, reason="version already decided (frozen)")
        db.commit()
        raise ApiError(409, "frozen", f"Mask version is already {v.status}")
    if body.decision != "accept" and not body.reason:
        raise ApiError(422, "validation_error", "A reason is required when rejecting or routing a mask")
    if body.decision == "accept" and db.execute(select(MaskVersion).where(
            MaskVersion.capture_id == v.capture_id, MaskVersion.status == "validated")).first():
        raise ApiError(409, "already_validated", "Another version of this photograph is already validated")
    newer = api.newer_open_version(db, v)
    if body.decision == "accept" and newer:
        # GF decides the current head of the version chain; an older version may only be
        # accepted after every newer version of the same photograph has been rejected.
        raise ApiError(409, "superseded", f"Mask v{v.version_no} is superseded by v{newer.version_no}",
                       "Decide the latest version, or reject it first.")
    v.status = {"accept": "validated", "reject": "rejected",
                "requires_further_validation": "requires_further_validation"}[body.decision]
    rec = api.record_decision(db, checkpoint="GF", subject_type="mask_version", subject_id=v.id,
                              decision=body.decision, actor=actor, reason=body.reason, subject_version=v.version_no,
                              subject_hash=v.sha256)
    audit.record(db, action="gf.decide", actor=actor, subject_type="mask_version", subject_id=v.id,
                 detail={"decision": body.decision, "version": v.version_no, "approval_id": rec.id},
                 reason=body.reason)
    effects = []
    if body.decision in ("accept", "reject"):
        v.frozen = True
    db.flush()
    if body.decision == "accept":
        effects = events.publish(db, "mask_validated", version=v, actor=actor)
    db.commit()
    return {**api.version_dict(v), "effects": [e for e in effects if e]}


@router.get("/validation-queue")
def validation_queue(actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    require(actor, "mask.edit")
    rows = db.execute(select(MaskVersion).where(MaskVersion.status.in_(
        ["proposed", "submitted", "requires_further_validation"])).order_by(MaskVersion.created_at)).scalars().all()
    out = []
    for v in rows:
        if db.execute(select(MaskVersion.id).where(MaskVersion.capture_id == v.capture_id,
                                                   MaskVersion.status == "validated")).first():
            continue
        c, s, a = artifacts.context(db, v.capture_id)
        out.append({**api.version_dict(v), "artifact": a.title, "accession_number": a.accession_number,
                    "session_label": s.label, "filename": c.filename,
                    "you_can_validate": actor.has("mask.validate") and bool(actor.qualifications.get("trained_reviewer"))
                    and v.created_by != actor.id})
    return out
