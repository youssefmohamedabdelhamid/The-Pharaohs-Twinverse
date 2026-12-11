"""Documentation twin (B5) and readiness-triggered crack mapping (B6)."""
from __future__ import annotations

import hashlib

from sqlalchemy import select
from sqlalchemy.orm import Session

from ...db import utcnow
from ...kernel import events
from ..artifacts.models import Capture
from ..audit import api as audit
from ..jobs import api as jobs
from ..review import api as review
from .models import Mapping, Registration, Twin


def latest_twin(db: Session, session_id: str, status: str | None = None) -> Twin | None:
    q = select(Twin).where(Twin.session_id == session_id)
    if status:
        q = q.where(Twin.status == status)
    return db.execute(q.order_by(Twin.version_no.desc()).limit(1)).scalar_one_or_none()


def analysable_captures(db: Session, session_id: str) -> list[Capture]:
    return list(db.execute(select(Capture).where(Capture.session_id == session_id, Capture.qc_status == "usable",
                                                 Capture.case_id.is_not(None))).scalars())


def masks_validated(db: Session, session_id: str) -> list | None:
    """Return the GF-validated mask set when every analysable photograph has one."""
    caps = analysable_captures(db, session_id)
    if not caps:
        return None
    vs = []
    for c in caps:
        v = review.validated_for_capture(db, c.id)
        if not v:
            return None
        vs.append(v)
    return vs


def readiness(db: Session, session_id: str) -> dict:
    twin = latest_twin(db, session_id, "validated")
    masks = masks_validated(db, session_id)
    regs = []
    if twin and masks:
        for v in masks:
            r = db.execute(select(Registration).where(Registration.twin_id == twin.id,
                                                      Registration.capture_id == v.capture_id,
                                                      Registration.status == "verified")).scalar_one_or_none()
            if r:
                regs.append(r)
    reg_ok = bool(twin and masks and len(regs) == len(masks))
    return {"validated_twin": bool(twin), "twin_id": twin.id if twin else None,
            "gf_validated_masks": masks is not None, "mask_version_ids": [v.id for v in masks or []],
            "verified_registration": reg_ok, "registration_ids": [r.id for r in regs],
            "ready": bool(twin and masks is not None and reg_ok)}


def check_and_queue(db: Session, session_id: str, actor=None, trigger: str = "") -> dict | None:
    """Run the readiness check. Whichever prerequisite arrives last queues exactly one
    version-specific mapping job; repeated checks find the same readiness key."""
    r = readiness(db, session_id)
    if not r["ready"]:
        return {"mapping": "waiting", "readiness": r, "trigger": trigger}
    mask_hash = hashlib.sha256(",".join(sorted(r["mask_version_ids"])).encode()).hexdigest()[:16]
    reg_hash = hashlib.sha256(",".join(sorted(r["registration_ids"])).encode()).hexdigest()[:16]
    key = f"map:{r['twin_id']}:{mask_hash}:{reg_hash}"
    existing = db.execute(select(Mapping).where(Mapping.readiness_key == key)).scalar_one_or_none()
    if existing:
        return {"mapping": "already_queued", "mapping_id": existing.id, "trigger": trigger}
    twin = db.get(Twin, r["twin_id"])
    m = Mapping(readiness_key=key, session_id=session_id, twin_id=twin.id, mask_version_ids=r["mask_version_ids"],
                registration_ids=r["registration_ids"])
    db.add(m)
    db.flush()
    masks = [review.get_version(db, i) for i in r["mask_version_ids"]]
    caps = [db.get(Capture, v.capture_id) for v in masks]
    job, _ = jobs.enqueue(db, job_type="crack_mapping", subject_type="mapping", subject_id=m.id, session_id=session_id,
                          payload={"case_id": caps[0].case_id, "twin_key": twin.object_key,
                                   "twin_geometry_sha256": twin.geometry_sha256,
                                   "mask_keys": [v.object_key for v in masks],
                                   "mask_pixels": sum(v.pixel_count for v in masks),
                                   "output_prefix": f"output/mapping/{session_id}/twin-v{twin.version_no}/{m.id}"},
                          idempotency_key=key, actor=actor)
    m.job_id = job.id
    audit.record(db, action="mapping.queued", actor=actor, subject_type="mapping", subject_id=m.id,
                 detail={"trigger": trigger, "readiness_key": key})
    return {"mapping": "queued", "mapping_id": m.id, "job_id": job.id, "trigger": trigger}


@events.subscribe("mask_validated")
def _after_gf(db: Session, version, actor):
    return check_and_queue(db, version.session_id, actor, trigger="GF completed")


@jobs.on_result("twin_import")
def _ingest_twin(db: Session, job, outputs: dict) -> dict:
    t = db.get(Twin, job.subject_id)
    t.object_key = outputs["model_key"]
    t.geometry_sha256 = outputs["geometry_sha256"]
    t.provenance = {**t.provenance, **outputs.get("provenance", {})}
    t.status = "ready_for_validation"
    return {"twin_id": t.id}


@jobs.on_failure("twin_import")
def _twin_failed(db: Session, job):
    t = db.get(Twin, job.subject_id)
    if t:
        t.status = "failed"


@jobs.on_result("crack_mapping")
def _ingest_mapping(db: Session, job, outputs: dict) -> dict:
    m = db.get(Mapping, job.subject_id)
    twin = db.get(Twin, m.twin_id)
    if outputs.get("twin_geometry_sha256") != twin.geometry_sha256:
        raise ValueError("Mapping changed the actual-state twin geometry")  # rule: the twin is never modified
    m.status, m.outcome = "done", outputs["outcome"]
    m.layer_key = outputs.get("layer_key")
    m.stats = outputs.get("stats", {})
    db.flush()
    effects = [e for e in events.publish(db, "mapping_completed", mapping=m) if e]
    return {"mapping_id": m.id, "outcome": m.outcome, "effects": effects}


@jobs.on_failure("crack_mapping")
def _mapping_failed(db: Session, job):
    m = db.get(Mapping, job.subject_id)
    if m:
        m.status, m.outcome = "done", "Failed"
        m.stats = {**(m.stats or {}), "error": job.error}


def best_layer(db: Session, session_id: str, twin_id: str | None = None) -> Mapping | None:
    """A suitable crack layer for reporting/exhibit: Complete (incl. empty) or Partial,
    optionally restricted to the layer computed on one twin version."""
    q = select(Mapping).where(Mapping.session_id == session_id,
                              Mapping.outcome.in_(["Complete", "Complete (empty layer)", "Partial"]))
    if twin_id:
        q = q.where(Mapping.twin_id == twin_id)
    return db.execute(q.order_by(Mapping.created_at.desc()).limit(1)).scalar_one_or_none()


def twin_dict(t: Twin) -> dict:
    return {"id": t.id, "session_id": t.session_id, "version_no": t.version_no, "source": t.source,
            "status": t.status, "geometry_sha256": t.geometry_sha256, "provenance": t.provenance,
            "validation": t.validation, "requested_by": t.requested_by, "validated_by": t.validated_by,
            "validated_at": t.validated_at.isoformat() if t.validated_at else None, "job_id": t.job_id,
            "note": t.note, "model_url": f"/api/v1/files/{t.object_key}" if t.object_key else None,
            "created_at": t.created_at.isoformat() if t.created_at else None}


def mapping_dict(m: Mapping) -> dict:
    return {"id": m.id, "session_id": m.session_id, "twin_id": m.twin_id, "status": m.status,
            "outcome": m.outcome, "stats": m.stats, "job_id": m.job_id, "readiness_key": m.readiness_key,
            "layer_url": f"/api/v1/files/{m.layer_key}" if m.layer_key else None,
            "mask_version_ids": m.mask_version_ids, "created_at": m.created_at.isoformat() if m.created_at else None}


def now():
    return utcnow()
