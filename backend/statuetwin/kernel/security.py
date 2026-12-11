"""Password hashing (Argon2id) and signed access tokens (HS256 JWT)."""
from __future__ import annotations

from datetime import timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, InvalidHashError

from ..config import settings
from datetime import datetime, timezone

_ph = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1)


def hash_password(pw: str) -> str:
    return _ph.hash(pw)


def verify_password(pw: str, hashed: str) -> bool:
    try:
        return _ph.verify(hashed, pw)
    except (VerifyMismatchError, InvalidHashError):
        return False


def issue_token(user_id: str, roles: list[str]) -> tuple[str, int]:
    ttl = settings.jwt_ttl_minutes * 60
    now = datetime.now(timezone.utc)
    token = jwt.encode({"sub": user_id, "roles": roles, "iat": now, "exp": now + timedelta(seconds=ttl)},
                       settings.jwt_secret, algorithm="HS256")
    return token, ttl


def decode_token(token: str) -> dict:
    return jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
