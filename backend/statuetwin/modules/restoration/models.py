from __future__ import annotations

from sqlalchemy import Boolean, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from ...db import Base, IdMixin


class RestorationCandidate(IdMixin, Base):
    """B8 virtual-restoration candidate. It is a HYPOTHESIS, never evidence: it is not
    read by measurement, reports, mapping or the exhibit evidence layer."""

    __tablename__ = "restoration_candidates"
    capture_id: Mapped[str] = mapped_column(String(36), index=True)
    session_id: Mapped[str] = mapped_column(String(36), index=True)
    # The source is the photograph's GF-validated mask version (ADR-014); kind is "ai" or "edited".
    source_mask_version_id: Mapped[str] = mapped_column(String(36))
    source_mask_kind: Mapped[str] = mapped_column(String(20), default="validated")
    requested_by: Mapped[str] = mapped_column(String(36))
    job_id: Mapped[str | None] = mapped_column(String(36))
    status: Mapped[str] = mapped_column(String(30), default="queued")  # queued|candidate|approved|rejected|failed
    object_key: Mapped[str | None] = mapped_column(String(255))
    sha256: Mapped[str | None] = mapped_column(String(64))
    preview_key: Mapped[str | None] = mapped_column(String(255))
    outside_changed_pixels: Mapped[int | None] = mapped_column(Integer)
    inside_changed_pixels: Mapped[int | None] = mapped_column(Integer)
    provider: Mapped[str | None] = mapped_column(String(80))
    method: Mapped[str | None] = mapped_column(Text)
    frozen: Mapped[bool] = mapped_column(Boolean, default=False)
    decided_by: Mapped[str | None] = mapped_column(String(36))
    note: Mapped[str | None] = mapped_column(Text)
