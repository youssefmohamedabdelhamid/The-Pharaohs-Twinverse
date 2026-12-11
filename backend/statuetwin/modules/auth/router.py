from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ...config import settings
from ...db import get_db, utcnow
from ...kernel.errors import ApiError, not_found
from ...kernel.security import hash_password, issue_token, verify_password
from ..audit import api as audit
from .api import ROLE_LABELS, ROLES, Actor, actor_of, current_actor, require
from .models import User

router = APIRouter(tags=["auth"])


class LoginIn(BaseModel):
    username: str
    password: str


@router.post("/auth/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    u = db.execute(select(User).where(User.username == body.username)).scalar_one_or_none()
    now = utcnow()
    if u and u.locked_until and u.locked_until > now:
        audit.record(db, action="auth.login", actor=actor_of(u), outcome="denied", subject_type="user",
                     subject_id=u.id, reason="account locked")
        db.commit()
        raise ApiError(429, "locked", "Account temporarily locked after repeated failed sign-ins")
    if not u or not u.active or not verify_password(body.password, u.password_hash):
        if u:
            u.failed_logins += 1
            if u.failed_logins >= settings.login_lockout_attempts:
                u.locked_until = now + timedelta(minutes=5)
                u.failed_logins = 0
            audit.record(db, action="auth.login", actor=actor_of(u), outcome="denied", subject_type="user",
                         subject_id=u.id, reason="wrong password")
            db.commit()
        raise ApiError(401, "unauthenticated", "Wrong username or password")
    u.failed_logins = 0
    u.locked_until = None
    audit.record(db, action="auth.login", actor=actor_of(u), subject_type="user", subject_id=u.id)
    db.commit()
    token, ttl = issue_token(u.id, u.roles)
    return {"access_token": token, "expires_in": ttl, "user": _user_out(u)}


def _user_out(u: User) -> dict:
    return {"id": u.id, "username": u.username, "display_name": u.display_name, "roles": u.roles,
            "role_labels": [ROLE_LABELS.get(r, r) for r in u.roles], "position": u.position,
            "qualifications": u.qualifications, "active": u.active}


@router.get("/auth/me")
def me(actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    from .api import PERMISSIONS
    u = db.get(User, actor.id)
    return {**_user_out(u), "permissions": sorted(p for p in PERMISSIONS if actor.has(p))}


@router.get("/users")
def list_users(actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    require(actor, "users.manage")
    return [_user_out(u) for u in db.execute(select(User).order_by(User.username)).scalars()]


class UserIn(BaseModel):
    username: str = Field(min_length=3, max_length=64, pattern=r"^[a-z0-9._-]+$")
    display_name: str
    password: str = Field(min_length=10)
    roles: list[str]
    position: str | None = None
    qualifications: dict = {}


@router.post("/users", status_code=201)
def create_user(body: UserIn, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    require(actor, "users.manage")
    bad = [r for r in body.roles if r not in ROLES]
    if bad:
        raise ApiError(422, "validation_error", f"Unknown roles {bad}")
    if db.execute(select(User).where(User.username == body.username)).scalar_one_or_none():
        raise ApiError(409, "duplicate", "Username already exists")
    u = User(username=body.username, display_name=body.display_name, password_hash=hash_password(body.password),
             roles=body.roles, position=body.position, qualifications=body.qualifications)
    db.add(u)
    db.flush()
    audit.record(db, action="users.create", actor=actor, subject_type="user", subject_id=u.id,
                 detail={"roles": body.roles})
    db.commit()
    return _user_out(u)


class RolesIn(BaseModel):
    roles: list[str] | None = None
    active: bool | None = None
    qualifications: dict | None = None


@router.put("/users/{user_id}")
def update_user(user_id: str, body: RolesIn, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    require(actor, "users.manage", subject_type="user", subject_id=user_id)
    u = db.get(User, user_id)
    if not u:
        raise not_found("User")
    before = {"roles": u.roles, "active": u.active, "qualifications": u.qualifications}
    if body.roles is not None:
        if any(r not in ROLES for r in body.roles):
            raise ApiError(422, "validation_error", "Unknown role")
        u.roles = body.roles
    if body.active is not None:
        if u.id == actor.id and body.active is False:
            raise ApiError(409, "self_disable", "Administrators cannot disable their own account")
        u.active = body.active
    if body.qualifications is not None:
        u.qualifications = body.qualifications
    audit.record(db, action="users.update", actor=actor, subject_type="user", subject_id=u.id,
                 detail={"before": before, "after": {"roles": u.roles, "active": u.active,
                                                     "qualifications": u.qualifications}})
    db.commit()
    return _user_out(u)
