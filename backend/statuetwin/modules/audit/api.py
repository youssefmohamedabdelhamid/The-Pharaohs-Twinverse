"""Public interface of the Audit & Provenance module (IAudit)."""
from __future__ import annotations

import hashlib
import json

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from ...db import utcnow
from .models import AuditEvent

GENESIS = "0" * 64


def _canonical(ev: dict) -> str:
    return json.dumps(ev, sort_keys=True, separators=(",", ":"), default=str)


def _payload(e: AuditEvent) -> dict:
    return {
        "at": e.at.isoformat(), "actor_id": e.actor_id, "actor_roles": e.actor_roles, "action": e.action,
        "outcome": e.outcome, "subject_type": e.subject_type, "subject_id": e.subject_id,
        "detail": e.detail, "reason": e.reason,
    }


def record(db: Session, *, action: str, actor=None, outcome: str = "ok", subject_type: str | None = None,
           subject_id: str | None = None, detail: dict | None = None, reason: str | None = None) -> AuditEvent:
    """Append one event to the chain inside the caller's transaction.

    hash = SHA-256(prev_hash || canonical(event)). A transaction-level advisory lock
    serializes appends so the chain has no forks even with two API replicas.
    """
    db.execute(text("SELECT pg_advisory_xact_lock(7001)"))
    last = db.execute(select(AuditEvent.hash).order_by(AuditEvent.seq.desc()).limit(1)).scalar()
    prev = last or GENESIS
    e = AuditEvent(
        at=utcnow(), actor_id=getattr(actor, "id", None), actor_username=getattr(actor, "username", None),
        actor_roles=list(getattr(actor, "roles", []) or []), actor_position=getattr(actor, "position", None),
        action=action, outcome=outcome, subject_type=subject_type, subject_id=subject_id,
        detail=detail or {}, reason=reason, prev_hash=prev,
    )
    e.hash = hashlib.sha256((prev + _canonical(_payload(e))).encode()).hexdigest()
    db.add(e)
    db.flush()
    return e


def verify_chain(db: Session) -> dict:
    prev = GENESIS
    checked = 0
    for e in db.execute(select(AuditEvent).order_by(AuditEvent.seq)).scalars():
        expected = hashlib.sha256((prev + _canonical(_payload(e))).encode()).hexdigest()
        if e.prev_hash != prev or e.hash != expected:
            return {"valid": False, "checked": checked, "first_bad_seq": e.seq}
        prev = e.hash
        checked += 1
    return {"valid": True, "checked": checked, "first_bad_seq": None, "head": prev}


def to_dict(e: AuditEvent) -> dict:
    return {"seq": e.seq, "at": e.at.isoformat(), "actor": e.actor_username, "roles": e.actor_roles,
            "position": e.actor_position, "action": e.action, "outcome": e.outcome,
            "subject_type": e.subject_type, "subject_id": e.subject_id, "detail": e.detail, "reason": e.reason,
            "hash": e.hash, "prev_hash": e.prev_hash}
