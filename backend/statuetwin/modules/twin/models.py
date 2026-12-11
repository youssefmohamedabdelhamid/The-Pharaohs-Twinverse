from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, DateTime, Float, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ...db import Base, IdMixin


class Twin(IdMixin, Base):
    """B5 actual-state documentation twin (versioned; geometry never modified)."""

    __tablename__ = "twins"
    __table_args__ = (UniqueConstraint("session_id", "version_no"),)
    session_id: Mapped[str] = mapped_column(String(36), index=True)
    version_no: Mapped[int] = mapped_column(Integer)
    source: Mapped[str] = mapped_column(String(30))  # photogrammetry | scan_import
    status: Mapped[str] = mapped_column(String(30), default="requested")
    object_key: Mapped[str | None] = mapped_column(String(255))
    geometry_sha256: Mapped[str | None] = mapped_column(String(64))
    provenance: Mapped[dict] = mapped_column(JSON, default=dict)
    validation: Mapped[dict] = mapped_column(JSON, default=dict)
    requested_by: Mapped[str | None] = mapped_column(String(36))
    validated_by: Mapped[str | None] = mapped_column(String(36))
    validated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    job_id: Mapped[str | None] = mapped_column(String(36))
    note: Mapped[str | None] = mapped_column(Text)


class Registration(IdMixin, Base):
    """Image-to-surface registration of one capture on one twin version."""

    __tablename__ = "registrations"
    __table_args__ = (UniqueConstraint("twin_id", "capture_id"),)
    twin_id: Mapped[str] = mapped_column(String(36), index=True)
    capture_id: Mapped[str] = mapped_column(String(36))
    session_id: Mapped[str] = mapped_column(String(36), index=True)
    status: Mapped[str] = mapped_column(String(20), default="verified")
    residual_px: Mapped[float | None] = mapped_column(Float)
    limit_px: Mapped[float] = mapped_column(Float, default=1.0)
    verified_by: Mapped[str | None] = mapped_column(String(36))
    method: Mapped[str] = mapped_column(String(120), default="prepared fixture residual")


class Mapping(IdMixin, Base):
    """B6 crack-mapping run. Exactly one per (twin version, mask-set hash, registration set)."""

    __tablename__ = "mappings"
    readiness_key: Mapped[str] = mapped_column(String(200), unique=True)
    session_id: Mapped[str] = mapped_column(String(36), index=True)
    twin_id: Mapped[str] = mapped_column(String(36))
    mask_version_ids: Mapped[list] = mapped_column(JSON)
    registration_ids: Mapped[list] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(30), default="queued")
    outcome: Mapped[str | None] = mapped_column(String(40))
    layer_key: Mapped[str | None] = mapped_column(String(255))
    stats: Mapped[dict] = mapped_column(JSON, default=dict)
    job_id: Mapped[str | None] = mapped_column(String(36))
