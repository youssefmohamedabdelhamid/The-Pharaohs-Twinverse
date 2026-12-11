from __future__ import annotations

from sqlalchemy import JSON, Boolean, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from ...db import Base, IdMixin


class VisitorPack(IdMixin, Base):
    """B9 visitor content pack (EN/AR story, narration, answer bank). Approved at GP."""

    __tablename__ = "visitor_packs"
    session_id: Mapped[str] = mapped_column(String(36), index=True)
    version_no: Mapped[int] = mapped_column(Integer, default=1)
    # awaiting_prereqs | draft | pending | approved | rejected | cancelled
    status: Mapped[str] = mapped_column(String(20), default="draft")
    content: Mapped[dict] = mapped_column(JSON, default=dict)
    content_hash: Mapped[str | None] = mapped_column(String(64))
    prepared_by: Mapped[str] = mapped_column(String(36))
    approved_by: Mapped[str | None] = mapped_column(String(36))
    report_version_id: Mapped[str] = mapped_column(String(36))
    twin_id: Mapped[str] = mapped_column(String(36))
    mapping_id: Mapped[str] = mapped_column(String(36))
    frozen: Mapped[bool] = mapped_column(Boolean, default=False)


class ExhibitPackage(IdMixin, Base):
    """Signed, self-contained package written to the one-way exhibit transfer volume."""

    __tablename__ = "exhibit_packages"
    pack_id: Mapped[str] = mapped_column(String(36), index=True)
    session_id: Mapped[str] = mapped_column(String(36), index=True)
    status: Mapped[str] = mapped_column(String(20), default="building")  # building|published|failed
    job_id: Mapped[str | None] = mapped_column(String(36))
    built_by: Mapped[str] = mapped_column(String(36))
    manifest: Mapped[dict] = mapped_column(JSON, default=dict)
    manifest_sha256: Mapped[str | None] = mapped_column(String(64))
    signature_b64: Mapped[str | None] = mapped_column(Text)
    transfer_path: Mapped[str | None] = mapped_column(String(255))
    note: Mapped[str | None] = mapped_column(Text)
