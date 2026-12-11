"""Administration (X1/X2): audit trail and chain verification, model/provider registry view,
data-policy egress gate (QAS-8) and a system-status view for the dashboard."""
from __future__ import annotations

from urllib.parse import urlparse

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ... import wiring
from ...db import get_db, utcnow
from ...kernel.errors import ApiError
from ..artifacts.models import Artifact
from ..audit import api as audit
from ..audit.models import AuditEvent
from ..auth.api import Actor, current_actor, log_denial, require
from ..jobs.api import STREAMS
from ..jobs.models import Job

router = APIRouter(tags=["administration (X1, X2)"])

# Destinations inside the institution. Everything else is external (BC-2: restricted data never leaves).
INTERNAL_HOSTS = {"core-api", "worker-analysis", "worker-twin", "worker-knowledge", "postgres", "redis",
                  "objectstore", "localhost", "exhibit-transfer"}


@router.get("/audit")
def audit_list(action: str | None = None, outcome: str | None = None, subject_id: str | None = None,
               limit: int = 200, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    require(actor, "audit.read")
    q = select(AuditEvent).order_by(AuditEvent.seq.desc()).limit(min(limit, 1000))
    if action:
        q = q.where(AuditEvent.action.like(f"{action}%"))
    if outcome:
        q = q.where(AuditEvent.outcome == outcome)
    if subject_id:
        q = q.where(AuditEvent.subject_id == subject_id)
    return [audit.to_dict(e) for e in db.execute(q).scalars()]


@router.get("/audit/verify")
def audit_verify(actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    require(actor, "audit.read")
    r = audit.verify_chain(db)
    audit.record(db, action="audit.verify", actor=actor, detail=r)
    db.commit()
    return r


@router.get("/models")
def model_registry(actor: Actor = Depends(current_actor)):
    require(actor, "models.read")
    return {"providers": wiring.recognizer().registered_providers(),
            "rule": "Only Production versions are loaded by B2/B8 in the target system. The prototype registers "
                    "fixture providers only; no model is trained or downloaded.",
            "offline_pipeline": "M1-M5 (dataset curation, training, evaluation, promotion) is outside the prototype."}


class EgressIn(BaseModel):
    artifact_id: str
    destination: str
    purpose: str | None = None


@router.post("/policy/egress-check")
def egress_check(body: EgressIn, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    """QAS-8 data-policy gate: every outbound transfer of artifact data is decided here.
    Restricted artifact data may only go to internal destinations."""
    a = db.get(Artifact, body.artifact_id)
    if not a:
        raise ApiError(404, "not_found", "Artifact not found")
    host = urlparse(body.destination).hostname or body.destination
    internal = host in INTERNAL_HOSTS or host.endswith(".internal")
    allowed = internal or a.data_classification == "public"
    detail = {"destination": body.destination, "host": host, "classification": a.data_classification,
              "internal": internal, "purpose": body.purpose}
    if not allowed:
        log_denial(actor, "data.egress", "artifact", a.id,
                   f"Restricted artifact data may not leave the institution (destination {host})")
        raise ApiError(403, "egress_blocked", "Data policy blocks this transfer",
                       "Restricted artifact data never leaves the institution (BC-2, QAS-8).", {"decision": detail})
    audit.record(db, action="data.egress", actor=actor, subject_type="artifact", subject_id=a.id, detail=detail)
    db.commit()
    return {"allowed": True, **detail}


@router.get("/system/status")
def system_status(actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    require(actor, "jobs.read")
    q = wiring.job_queue()
    streams = {}
    for s in sorted(set(STREAMS.values())):
        try:
            streams[s] = q.length(s)
        except Exception:
            streams[s] = None
    by_status = dict(db.execute(select(Job.status, func.count()).group_by(Job.status)).all())
    workers = db.execute(select(Job.worker_id, func.max(Job.heartbeat_at)).where(Job.worker_id.is_not(None))
                         .group_by(Job.worker_id)).all()
    now = utcnow()
    return {"streams": streams, "jobs_by_status": by_status,
            "workers": [{"worker_id": w, "last_heartbeat": h.isoformat() if h else None,
                         "age_seconds": round((now - h).total_seconds(), 1) if h else None} for w, h in workers],
            "at": now.isoformat()}
