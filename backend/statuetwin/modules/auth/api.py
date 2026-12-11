"""Auth & Access Control (X1): authentication, role permissions, separation of duties.

The permission matrix follows the role and checkpoint rules of ADR-010 and the Milestone 2 RBAC design.
Every check runs on the server; the web client only mirrors it for usability.
"""
from __future__ import annotations

from dataclasses import dataclass

from fastapi import Depends, Header, Query, Request
from sqlalchemy.orm import Session

from ...db import SessionLocal, get_db
from ...kernel.errors import ApiError
from ...kernel.security import decode_token
from ..audit import api as audit
from .models import User

FT, CO, LC, MC, RE, ML, AD = ("field_technician", "conservator", "lead_conservator", "curator",
                              "researcher", "ml_engineer", "admin")
ROLES = [FT, CO, LC, MC, RE, ML, AD]
ROLE_LABELS = {FT: "Field Technician", CO: "Conservator", LC: "Lead Conservator", MC: "Museum Curator",
               RE: "Researcher", ML: "ML Engineer / Annotator", AD: "Administrator"}

# permission -> roles allowed (Lead Conservator inherits every Conservator permission).
PERMISSIONS: dict[str, set[str]] = {
    "artifact.create": {MC},
    "artifact.read": {FT, CO, LC, MC, RE, AD},
    "session.create": {FT, MC},
    "capture.upload": {FT},                         # UC01, UC02
    "catalog.confirm": {CO, LC},                    # UC03 (workflow step, not a checkpoint)
    "analysis.run": {CO, LC},                       # UC04
    "mask.edit": {CO, LC},                          # UC05
    "mask.validate": {CO, LC},                      # UC06 GF (+ trained_reviewer qualification)
    "measurement.read": {CO, LC, RE},               # UC07
    "assessment.record": {CO, LC},                  # UC08
    "restoration.request": {CO, LC},                # UC09
    "restoration.review": {LC},                     # UC10 GR
    "report.draft": {CO, LC},                       # UC11
    "report.approve": {LC},                         # UC16 GC
    "twin.manage": {CO, LC},                        # UC13 (validate twin)
    "twin.reference": {CO, LC, RE},                 # enter held-out reference distances
    "records.browse": {CO, LC, MC, RE},             # UC14
    "report.export": {MC, RE, LC},                  # UC15 / UC21
    "pack.prepare": {MC},                           # UC18
    "pack.approve": {MC},                           # UC19 GP
    "package.build": {MC},                          # UC20
    "users.manage": {AD},                           # UC22
    "corpus.manage": {AD},                          # UC23
    "audit.read": {AD, LC},                         # UC24
    "models.read": {ML, AD},                        # UC27 (registry view; training is offline)
    "jobs.read": {FT, CO, LC, MC, RE, AD},
}


@dataclass
class Actor:
    id: str
    username: str
    display_name: str
    roles: list[str]
    position: str | None
    qualifications: dict

    def has(self, permission: str) -> bool:
        allowed = PERMISSIONS.get(permission, set())
        roles = set(self.roles)
        if LC in roles:
            roles.add(CO)
        return bool(roles & allowed)


def actor_of(u: User) -> Actor:
    return Actor(u.id, u.username, u.display_name, list(u.roles or []), u.position, dict(u.qualifications or {}))


def log_denial(actor: Actor | None, action: str, subject_type: str | None, subject_id: str | None,
               reason: str) -> None:
    """Write the denial in its own committed transaction so it survives the failed request."""
    with SessionLocal() as s:
        audit.record(s, action=action, actor=actor, outcome="denied", subject_type=subject_type,
                     subject_id=subject_id, reason=reason)
        s.commit()


def require(actor: Actor, permission: str, *, subject_type: str | None = None, subject_id: str | None = None) -> None:
    if not actor.has(permission):
        reason = f"Role(s) {', '.join(actor.roles) or 'none'} lack permission {permission}."
        log_denial(actor, permission, subject_type, subject_id, reason)
        raise ApiError(403, "forbidden_role", f"Role lacks permission {permission}", reason)


def require_independent(actor: Actor, permission: str, conflicting_user_ids: set[str | None], rule: str, *,
                        subject_type: str, subject_id: str) -> None:
    """Separation of duties (Table 3.6): nobody decides on an item they authored or last changed."""
    if actor.id in {u for u in conflicting_user_ids if u}:
        log_denial(actor, permission, subject_type, subject_id, f"Separation of duties: {rule}")
        raise ApiError(403, "separation_of_duties", "Separation of duties violated", rule)


def require_qualification(actor: Actor, qualification: str, permission: str, subject_type: str,
                          subject_id: str) -> None:
    if not actor.qualifications.get(qualification):
        log_denial(actor, permission, subject_type, subject_id, f"Missing qualification {qualification}")
        raise ApiError(403, "missing_qualification", f"Qualification {qualification} required")


def _reject(request: Request, reason: str, token_present: bool) -> ApiError:
    # Rejected write attempts and invalid tokens are audited (QAS-3); anonymous reads are not,
    # so health probes and page loads cannot flood the trail.
    if token_present or request.method not in ("GET", "HEAD", "OPTIONS"):
        log_denial(None, "auth.rejected", "request", None, f"{reason}: {request.method} {request.url.path}")
    return ApiError(401, "unauthenticated", reason)


def current_actor(request: Request, authorization: str | None = Header(default=None),
                  access_token: str | None = Query(default=None, include_in_schema=False),
                  db: Session = Depends(get_db)) -> Actor:
    token = None
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:]
    elif access_token:  # EventSource cannot send headers (SSE only)
        token = access_token
    if not token:
        raise _reject(request, "Sign in required", False)
    try:
        claims = decode_token(token)
    except Exception:
        raise _reject(request, "Session expired or invalid", True)
    u = db.get(User, claims.get("sub"))
    if not u or not u.active:
        raise _reject(request, "Account disabled", True)
    return actor_of(u)


def user_brief(db: Session, user_id: str | None) -> dict | None:
    if not user_id:
        return None
    u = db.get(User, user_id)
    return {"id": u.id, "username": u.username, "display_name": u.display_name} if u else None
