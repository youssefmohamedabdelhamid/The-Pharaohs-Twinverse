from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, BigInteger, Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from ...db import Base, IdMixin


class Artifact(IdMixin, Base):
    __tablename__ = "artifacts"
    accession_number: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(255))
    title_ar: Mapped[str | None] = mapped_column(String(255))
    object_type: Mapped[str | None] = mapped_column(String(80))
    catalog_material: Mapped[str | None] = mapped_column(String(120))
    collection: Mapped[str | None] = mapped_column(String(160))
    object_date: Mapped[str | None] = mapped_column(String(120))
    description: Mapped[str | None] = mapped_column(Text)
    # Data rights (BC-2, ASR-6): restricted data never leaves the institution.
    data_classification: Mapped[str] = mapped_column(String(20), default="restricted")
    licence: Mapped[str | None] = mapped_column(String(160))
    usage_permissions: Mapped[str | None] = mapped_column(Text)
    source_url: Mapped[str | None] = mapped_column(String(255))
    created_by: Mapped[str | None] = mapped_column(String(36))


class InspectionSession(IdMixin, Base):
    __tablename__ = "inspection_sessions"
    artifact_id: Mapped[str] = mapped_column(ForeignKey("artifacts.id"), index=True)
    label: Mapped[str] = mapped_column(String(120))
    epoch_no: Mapped[int] = mapped_column(Integer)
    created_by: Mapped[str | None] = mapped_column(String(36))
    catalog_confirmed: Mapped[bool] = mapped_column(Boolean, default=False)
    confirmed_identity: Mapped[str | None] = mapped_column(String(255))
    confirmed_material: Mapped[str | None] = mapped_column(String(120))
    confirmed_by: Mapped[str | None] = mapped_column(String(36))
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(40), default="open")  # open | record_approved


class Capture(IdMixin, Base):
    """An original photograph. The bytes are stored write-once; the row reference is immutable."""

    __tablename__ = "captures"
    session_id: Mapped[str] = mapped_column(ForeignKey("inspection_sessions.id"), index=True)
    filename: Mapped[str] = mapped_column(String(255))
    object_key: Mapped[str] = mapped_column(String(255))
    sha256: Mapped[str] = mapped_column(String(64), index=True)
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    content_type: Mapped[str] = mapped_column(String(60))
    width: Mapped[int | None] = mapped_column(Integer)
    height: Mapped[int | None] = mapped_column(Integer)
    provenance: Mapped[dict] = mapped_column(JSON, default=dict)
    licence: Mapped[str | None] = mapped_column(String(160))
    uploaded_by: Mapped[str | None] = mapped_column(String(36))
    case_id: Mapped[str | None] = mapped_column(String(16))
    recognition: Mapped[dict] = mapped_column(JSON, default=dict)
    qc_status: Mapped[str] = mapped_column(String(40), default="pending")
    qc: Mapped[dict] = mapped_column(JSON, default=dict)
