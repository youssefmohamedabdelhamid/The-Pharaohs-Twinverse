from __future__ import annotations

from sqlalchemy import JSON, Boolean, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ...db import Base, IdMixin


class CorpusSource(IdMixin, Base):
    """Admitted conservation reference (BC-4). Only verified passages may be cited."""

    __tablename__ = "corpus_sources"
    ref_key: Mapped[str] = mapped_column(String(40), unique=True)
    citation: Mapped[str] = mapped_column(Text)
    url: Mapped[str | None] = mapped_column(String(255))
    licence: Mapped[str | None] = mapped_column(String(160))
    topic: Mapped[str | None] = mapped_column(String(80))
    passage: Mapped[str | None] = mapped_column(Text)
    passage_kind: Mapped[str] = mapped_column(String(40), default="team paraphrase")
    verified: Mapped[bool] = mapped_column(Boolean, default=False)
    verified_by: Mapped[str | None] = mapped_column(String(36))
    note: Mapped[str | None] = mapped_column(Text)


class Report(IdMixin, Base):
    __tablename__ = "reports"
    session_id: Mapped[str] = mapped_column(String(36), index=True)
    requested_by: Mapped[str] = mapped_column(String(36))   # author for separation of duties
    language: Mapped[str] = mapped_column(String(4), default="en")
    current_approved_version_id: Mapped[str | None] = mapped_column(String(36))


class ReportVersion(IdMixin, Base):
    __tablename__ = "report_versions"
    __table_args__ = (UniqueConstraint("report_id", "version_no"),)
    report_id: Mapped[str] = mapped_column(ForeignKey("reports.id"), index=True)
    version_no: Mapped[int] = mapped_column(Integer)
    parent_id: Mapped[str | None] = mapped_column(String(36))
    status: Mapped[str] = mapped_column(String(20), default="drafting")  # drafting|draft|pending|approved|rejected
    claims: Mapped[list] = mapped_column(JSON, default=list)
    evidence: Mapped[dict] = mapped_column(JSON, default=dict)
    last_editor_id: Mapped[str | None] = mapped_column(String(36))
    substantive_edit: Mapped[bool] = mapped_column(Boolean, default=False)
    content_hash: Mapped[str | None] = mapped_column(String(64))
    job_id: Mapped[str | None] = mapped_column(String(36))
    frozen: Mapped[bool] = mapped_column(Boolean, default=False)
    unsupported_count: Mapped[int] = mapped_column(Integer, default=0)
    note: Mapped[str | None] = mapped_column(Text)
