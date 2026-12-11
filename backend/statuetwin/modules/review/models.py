from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ...db import Base, IdMixin, utcnow


class MaskVersion(IdMixin, Base):
    """A versioned crack mask on one original photograph. AI versions come from B2;
    edited versions from the mask editor. Validated versions are frozen (trigger-enforced)."""

    __tablename__ = "mask_versions"
    __table_args__ = (UniqueConstraint("capture_id", "version_no"),)
    capture_id: Mapped[str] = mapped_column(ForeignKey("captures.id"), index=True)
    session_id: Mapped[str] = mapped_column(String(36), index=True)
    version_no: Mapped[int] = mapped_column(Integer)
    run_no: Mapped[int] = mapped_column(Integer, default=1)
    kind: Mapped[str] = mapped_column(String(10))  # ai | edited
    parent_id: Mapped[str | None] = mapped_column(String(36))
    object_key: Mapped[str] = mapped_column(String(255))
    sha256: Mapped[str] = mapped_column(String(64))
    overlay_key: Mapped[str | None] = mapped_column(String(255))
    confidence_key: Mapped[str | None] = mapped_column(String(255))
    mean_confidence: Mapped[float | None] = mapped_column(Float)
    provider: Mapped[str | None] = mapped_column(String(80))
    fixture_version: Mapped[str | None] = mapped_column(String(60))
    job_id: Mapped[str | None] = mapped_column(String(36))
    created_by: Mapped[str | None] = mapped_column(String(36))   # None = AI proposal
    status: Mapped[str] = mapped_column(String(32), default="proposed")
    frozen: Mapped[bool] = mapped_column(Boolean, default=False)
    pixel_count: Mapped[int] = mapped_column(Integer, default=0)
    note: Mapped[str | None] = mapped_column(Text)
    simulated: Mapped[bool] = mapped_column(Boolean, default=True)


class ApprovalRecord(Base):
    """Append-only decision at a governance checkpoint (GF, GC, GR, GP)."""

    __tablename__ = "approval_records"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    checkpoint: Mapped[str] = mapped_column(String(4), index=True)
    subject_type: Mapped[str] = mapped_column(String(40))
    subject_id: Mapped[str] = mapped_column(String(36), index=True)
    subject_version: Mapped[int | None] = mapped_column(Integer)
    subject_hash: Mapped[str | None] = mapped_column(String(64))
    decision: Mapped[str] = mapped_column(String(32))
    reason: Mapped[str | None] = mapped_column(Text)
    actor_id: Mapped[str] = mapped_column(String(36))
    actor_roles: Mapped[list] = mapped_column(JSON, default=list)
    actor_position: Mapped[str | None] = mapped_column(String(120))
