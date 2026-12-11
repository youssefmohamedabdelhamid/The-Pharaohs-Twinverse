from __future__ import annotations

from sqlalchemy import JSON, Boolean, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from ...db import Base, IdMixin


class Measurement(IdMixin, Base):
    """Derived from exactly one GF-validated mask version; recomputed, never edited."""

    __tablename__ = "measurements"
    mask_version_id: Mapped[str] = mapped_column(ForeignKey("mask_versions.id"), unique=True, index=True)
    capture_id: Mapped[str] = mapped_column(String(36), index=True)
    session_id: Mapped[str] = mapped_column(String(36), index=True)
    basis: Mapped[str] = mapped_column(String(20), default="image-plane")
    calibrated: Mapped[bool] = mapped_column(Boolean, default=False)
    values: Mapped[dict] = mapped_column(JSON)
    method: Mapped[str] = mapped_column(String(60))


class ConditionAssessment(IdMixin, Base):
    __tablename__ = "condition_assessments"
    session_id: Mapped[str] = mapped_column(String(36), index=True)
    severity: Mapped[str] = mapped_column(String(40), default="Not Assessed")
    rubric_version: Mapped[str | None] = mapped_column(String(60))
    notes: Mapped[str | None] = mapped_column(Text)
    assessed_by: Mapped[str] = mapped_column(String(36))
