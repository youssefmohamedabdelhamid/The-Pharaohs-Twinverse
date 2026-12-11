"""Review & Approval (X1) and Mask Filtration & Validation (B3, GF): IApprovalRecords, IValidatedMasks."""
from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ...db import new_id, utcnow
from .models import ApprovalRecord, MaskVersion


def record_decision(db: Session, *, checkpoint: str, subject_type: str, subject_id: str, decision: str,
                    actor, reason: str | None, subject_version: int | None = None,
                    subject_hash: str | None = None) -> ApprovalRecord:
    r = ApprovalRecord(id=new_id(), at=utcnow(), checkpoint=checkpoint, subject_type=subject_type,
                       subject_id=subject_id, subject_version=subject_version, subject_hash=subject_hash,
                       decision=decision, reason=reason, actor_id=actor.id, actor_roles=list(actor.roles),
                       actor_position=actor.position)
    db.add(r)
    db.flush()
    return r


def decisions_for(db: Session, subject_id: str) -> list[dict]:
    rows = db.execute(select(ApprovalRecord).where(ApprovalRecord.subject_id == subject_id)
                      .order_by(ApprovalRecord.at)).scalars()
    return [{"id": r.id, "at": r.at.isoformat(), "checkpoint": r.checkpoint, "decision": r.decision,
             "reason": r.reason, "actor_id": r.actor_id, "actor_roles": r.actor_roles, "version": r.subject_version,
             "subject_hash": r.subject_hash} for r in rows]


def next_version_no(db: Session, capture_id: str) -> int:
    return (db.execute(select(func.max(MaskVersion.version_no)).where(MaskVersion.capture_id == capture_id))
            .scalar() or 0) + 1


def latest_ai(db: Session, capture_id: str) -> MaskVersion | None:
    return db.execute(select(MaskVersion).where(MaskVersion.capture_id == capture_id, MaskVersion.kind == "ai")
                      .order_by(MaskVersion.version_no.desc()).limit(1)).scalar_one_or_none()


def newer_open_version(db: Session, v: MaskVersion) -> MaskVersion | None:
    """The newest later version of the same photograph that has not been rejected, if any."""
    return db.execute(select(MaskVersion).where(MaskVersion.capture_id == v.capture_id,
                                                MaskVersion.version_no > v.version_no,
                                                MaskVersion.status != "rejected")
                      .order_by(MaskVersion.version_no.desc()).limit(1)).scalar_one_or_none()


def get_version(db: Session, version_id: str) -> MaskVersion | None:
    return db.get(MaskVersion, version_id)


def validated_for_capture(db: Session, capture_id: str) -> MaskVersion | None:
    return db.execute(select(MaskVersion).where(MaskVersion.capture_id == capture_id,
                                                MaskVersion.status == "validated")
                      .order_by(MaskVersion.version_no.desc()).limit(1)).scalar_one_or_none()


def validated_for_session(db: Session, session_id: str) -> list[MaskVersion]:
    rows = db.execute(select(MaskVersion).where(MaskVersion.session_id == session_id,
                                                MaskVersion.status == "validated")
                      .order_by(MaskVersion.capture_id, MaskVersion.version_no.desc())).scalars().all()
    seen, out = set(), []
    for r in rows:
        if r.capture_id not in seen:
            seen.add(r.capture_id)
            out.append(r)
    return out


def version_dict(v: MaskVersion) -> dict:
    return {"id": v.id, "capture_id": v.capture_id, "session_id": v.session_id, "version_no": v.version_no,
            "run_no": v.run_no, "kind": v.kind, "parent_id": v.parent_id, "sha256": v.sha256,
            "provider": v.provider, "fixture_version": v.fixture_version, "job_id": v.job_id,
            "created_by": v.created_by, "status": v.status, "frozen": v.frozen, "pixel_count": v.pixel_count,
            "mean_confidence": v.mean_confidence, "note": v.note, "simulated": v.simulated,
            "mask_url": f"/api/v1/mask-versions/{v.id}/mask.png",
            "overlay_url": f"/api/v1/files/{v.overlay_key}" if v.overlay_key else None,
            "confidence_url": f"/api/v1/files/{v.confidence_key}" if v.confidence_key else None,
            "created_at": v.created_at.isoformat() if v.created_at else None}
