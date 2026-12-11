"""Database engine, session factory and declarative base (SQLAlchemy 2)."""
from __future__ import annotations

import uuid
from contextlib import contextmanager
from datetime import datetime, timezone

from sqlalchemy import DateTime, String, create_engine, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

from .config import settings


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_id() -> str:
    return str(uuid.uuid4())


class Base(DeclarativeBase):
    pass


class IdMixin:
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


engine = create_engine(settings.database_url, pool_pre_ping=True, pool_size=10, max_overflow=20, future=True)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False, future=True)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def session_scope():
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


# Integrity rules that the database itself enforces (ASR-2, QAS-3).
INTEGRITY_SQL = [
    # Audit rows are append-only.
    """
    CREATE OR REPLACE FUNCTION st_forbid_change() RETURNS trigger AS $$
    BEGIN RAISE EXCEPTION 'append-only table %: % refused', TG_TABLE_NAME, TG_OP; END; $$ LANGUAGE plpgsql;
    """,
    "DROP TRIGGER IF EXISTS audit_append_only ON audit_events;",
    """CREATE TRIGGER audit_append_only BEFORE UPDATE OR DELETE ON audit_events
       FOR EACH ROW EXECUTE FUNCTION st_forbid_change();""",
    "DROP TRIGGER IF EXISTS approval_append_only ON approval_records;",
    """CREATE TRIGGER approval_append_only BEFORE UPDATE OR DELETE ON approval_records
       FOR EACH ROW EXECUTE FUNCTION st_forbid_change();""",
    # Frozen (validated / approved) versions are read-only.
    """
    CREATE OR REPLACE FUNCTION st_forbid_frozen_change() RETURNS trigger AS $$
    BEGIN
      IF OLD.frozen THEN RAISE EXCEPTION 'frozen version in % cannot change', TG_TABLE_NAME; END IF;
      RETURN NEW;
    END; $$ LANGUAGE plpgsql;
    """,
    "DROP TRIGGER IF EXISTS mask_frozen ON mask_versions;",
    """CREATE TRIGGER mask_frozen BEFORE UPDATE OR DELETE ON mask_versions
       FOR EACH ROW EXECUTE FUNCTION st_forbid_frozen_change();""",
    "DROP TRIGGER IF EXISTS report_frozen ON report_versions;",
    """CREATE TRIGGER report_frozen BEFORE UPDATE OR DELETE ON report_versions
       FOR EACH ROW EXECUTE FUNCTION st_forbid_frozen_change();""",
    # Originals are write-once.
    "DROP TRIGGER IF EXISTS capture_immutable ON captures;",
    """
    CREATE OR REPLACE FUNCTION st_capture_immutable() RETURNS trigger AS $$
    BEGIN
      IF TG_OP = 'DELETE' THEN RAISE EXCEPTION 'originals cannot be deleted'; END IF;
      IF NEW.sha256 <> OLD.sha256 OR NEW.object_key <> OLD.object_key THEN
        RAISE EXCEPTION 'original image reference is immutable';
      END IF;
      RETURN NEW;
    END; $$ LANGUAGE plpgsql;
    """,
    """CREATE TRIGGER capture_immutable BEFORE UPDATE OR DELETE ON captures
       FOR EACH ROW EXECUTE FUNCTION st_capture_immutable();""",
]


def init_db() -> None:
    from . import models_registry  # noqa: F401  (imports every module's models)

    with engine.begin() as conn:
        conn.execute(text("SELECT pg_advisory_lock(424242)"))
        try:
            Base.metadata.create_all(conn)
            for stmt in INTEGRITY_SQL:
                conn.execute(text(stmt))
        finally:
            conn.execute(text("SELECT pg_advisory_unlock(424242)"))
