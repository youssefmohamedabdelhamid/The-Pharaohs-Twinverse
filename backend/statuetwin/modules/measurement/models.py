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


class TwinSurfaceMeasurement(IdMixin, Base):
    """Twin-surface re-measurement triggered by a Complete or Partial crack mapping (B6 -> B4).
    It is stored next to the image-plane measurements, which stay unchanged (two bases)."""

    __tablename__ = "twin_surface_measurements"
    mapping_id: Mapped[str] = mapped_column(String(36), unique=True, index=True)
    session_id: Mapped[str] = mapped_column(String(36), index=True)
    twin_id: Mapped[str] = mapped_column(String(36))
    mask_version_ids: Mapped[list] = mapped_column(JSON)
    mapping_outcome: Mapped[str] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(30))  # measured | not_supported
    calibrated: Mapped[bool] = mapped_column(Boolean, default=False)
    values: Mapped[dict] = mapped_column(JSON)
    method: Mapped[str] = mapped_column(Text)


class ConditionAssessment(IdMixin, Base):
    __tablename__ = "condition_assessments"
    session_id: Mapped[str] = mapped_column(String(36), index=True)
    severity: Mapped[str] = mapped_column(String(40), default="Not Assessed")
    rubric_version: Mapped[str | None] = mapped_column(String(60))
    notes: Mapped[str | None] = mapped_column(Text)
    assessed_by: Mapped[str] = mapped_column(String(36))
