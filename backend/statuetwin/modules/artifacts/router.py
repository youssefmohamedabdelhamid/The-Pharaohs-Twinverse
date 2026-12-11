from __future__ import annotations

import hashlib
import io

from fastapi import APIRouter, Depends, File, Form, Header, UploadFile
from fastapi.responses import Response
from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ... import wiring
from ...config import settings
from ...db import get_db, new_id, utcnow
from ...kernel.errors import ApiError, not_found
from ..audit import api as audit
from ..auth.api import Actor, current_actor, require
from ..jobs import api as jobs
from . import api
from .models import Artifact, Capture, InspectionSession

router = APIRouter(tags=["artifacts (B1)"])

ALLOWED = {"PNG": "image/png", "JPEG": "image/jpeg", "TIFF": "image/tiff"}


def artifact_dict(a: Artifact, db: Session | None = None) -> dict:
    d = {"id": a.id, "accession_number": a.accession_number, "title": a.title, "title_ar": a.title_ar,
         "object_type": a.object_type, "catalog_material": a.catalog_material, "collection": a.collection,
         "object_date": a.object_date, "description": a.description, "data_classification": a.data_classification,
         "licence": a.licence, "usage_permissions": a.usage_permissions, "source_url": a.source_url,
         "created_at": a.created_at.isoformat() if a.created_at else None}
    if db is not None:
        d["session_count"] = db.execute(select(func.count()).select_from(InspectionSession)
                                        .where(InspectionSession.artifact_id == a.id)).scalar()
    return d


def session_dict(s: InspectionSession, db: Session) -> dict:
    caps = db.execute(select(Capture).where(Capture.session_id == s.id).order_by(Capture.created_at)).scalars().all()
    return {"id": s.id, "artifact_id": s.artifact_id, "label": s.label, "epoch_no": s.epoch_no,
            "catalog_confirmed": s.catalog_confirmed, "confirmed_identity": s.confirmed_identity,
            "confirmed_material": s.confirmed_material, "confirmed_by": s.confirmed_by,
            "confirmed_at": s.confirmed_at.isoformat() if s.confirmed_at else None, "status": s.status,
            "created_at": s.created_at.isoformat() if s.created_at else None,
            "captures": [api.capture_dict(c) for c in caps]}


class ArtifactIn(BaseModel):
    accession_number: str = Field(min_length=1, max_length=64)
    title: str = Field(min_length=1, max_length=255)
    title_ar: str | None = None
    object_type: str | None = None
    catalog_material: str | None = None
    collection: str | None = None
    object_date: str | None = None
    description: str | None = None
    data_classification: str = Field(default="restricted", pattern="^(restricted|public)$")
    licence: str | None = None
    usage_permissions: str | None = None
    source_url: str | None = None


@router.get("/artifacts")
def search_artifacts(q: str | None = None, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    require(actor, "artifact.read")
    stmt = select(Artifact).order_by(Artifact.accession_number)
    if q:
        like = f"%{q.lower()}%"
        stmt = stmt.where(or_(func.lower(Artifact.title).like(like), func.lower(Artifact.accession_number).like(like),
                              func.lower(Artifact.catalog_material).like(like)))
    return [artifact_dict(a, db) for a in db.execute(stmt).scalars()]


@router.post("/artifacts", status_code=201)
def create_artifact(body: ArtifactIn, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    require(actor, "artifact.create")
    if db.execute(select(Artifact).where(Artifact.accession_number == body.accession_number)).scalar_one_or_none():
        raise ApiError(409, "duplicate", "An artifact with this accession number exists")
    a = Artifact(**body.model_dump(), created_by=actor.id)
    db.add(a)
    db.flush()
    audit.record(db, action="artifact.create", actor=actor, subject_type="artifact", subject_id=a.id,
                 detail={"accession_number": a.accession_number})
    db.commit()
    return artifact_dict(a, db)


@router.get("/artifacts/{artifact_id}")
def get_artifact(artifact_id: str, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    require(actor, "artifact.read")
    a = api.get_artifact(db, artifact_id)
    sessions = db.execute(select(InspectionSession).where(InspectionSession.artifact_id == a.id)
                          .order_by(InspectionSession.epoch_no)).scalars().all()
    return {**artifact_dict(a, db), "sessions": [session_dict(s, db) for s in sessions]}


class SessionIn(BaseModel):
    label: str = Field(min_length=1, max_length=120)


@router.post("/artifacts/{artifact_id}/sessions", status_code=201)
def create_session(artifact_id: str, body: SessionIn, actor: Actor = Depends(current_actor),
                   db: Session = Depends(get_db)):
    require(actor, "session.create", subject_type="artifact", subject_id=artifact_id)
    a = api.get_artifact(db, artifact_id)
    n = db.execute(select(func.count()).select_from(InspectionSession)
                   .where(InspectionSession.artifact_id == a.id)).scalar() + 1
    s = InspectionSession(artifact_id=a.id, label=body.label, epoch_no=n, created_by=actor.id)
    db.add(s)
    db.flush()
    audit.record(db, action="session.create", actor=actor, subject_type="session", subject_id=s.id,
                 detail={"artifact": a.accession_number, "epoch": n})
    db.commit()
    return session_dict(s, db)


@router.get("/sessions")
def list_sessions(actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    require(actor, "artifact.read")
    rows = db.execute(select(InspectionSession, Artifact).join(Artifact, Artifact.id == InspectionSession.artifact_id)
                      .order_by(InspectionSession.created_at.desc())).all()
    out = []
    for s, a in rows:
        d = session_dict(s, db)
        d["artifact"] = {"id": a.id, "accession_number": a.accession_number, "title": a.title}
        out.append(d)
    return out


@router.get("/sessions/{session_id}")
def get_session(session_id: str, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    require(actor, "artifact.read")
    s = api.get_session(db, session_id)
    a = api.get_artifact(db, s.artifact_id)
    return {**session_dict(s, db), "artifact": artifact_dict(a)}


@router.post("/sessions/{session_id}/captures", status_code=202)
async def upload_capture(session_id: str, file: UploadFile = File(...), source: str = Form(...),
                         capture_date: str | None = Form(None), contributor: str | None = Form(None),
                         licence: str = Form(...), usage_notes: str | None = Form(None),
                         idempotency_key: str | None = Header(default=None),
                         actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    require(actor, "capture.upload", subject_type="session", subject_id=session_id)
    s = api.get_session(db, session_id)
    a = api.get_artifact(db, s.artifact_id)
    data = await file.read(settings.max_upload_bytes + 1)
    if len(data) > settings.max_upload_bytes:
        raise ApiError(413, "too_large", f"File exceeds {settings.max_upload_bytes // (1024 * 1024)} MB")
    if not data:
        raise ApiError(400, "validation_error", "Empty file")
    try:
        with Image.open(io.BytesIO(data)) as im:
            fmt = im.format
            im.verify()
    except (UnidentifiedImageError, OSError, SyntaxError):
        raise ApiError(415, "unsupported_media", "The file is not a readable image (checked by content)")
    if fmt not in ALLOWED:
        raise ApiError(415, "unsupported_media", f"Image format {fmt} is not accepted; use PNG, JPEG or TIFF")
    digest = hashlib.sha256(data).hexdigest()
    dup = db.execute(select(Capture).where(Capture.session_id == s.id, Capture.sha256 == digest)).scalar_one_or_none()
    if dup:
        job = jobs.latest_for(db, dup.id, "quality_check")
        return {"capture": api.capture_dict(dup), "quality_job": jobs.to_dict(job) if job else None,
                "duplicate": True}
    recog = wiring.recognizer().recognize(file.filename or "upload", digest)
    ext = {"PNG": "png", "JPEG": "jpg", "TIFF": "tif"}[fmt]
    cid = new_id()
    key = f"input/{a.accession_number}/{s.id}/{cid}/{digest}.{ext}"
    # Immutable original preservation: written once, before the row that references it commits.
    wiring.object_store().put(key, data, ALLOWED[fmt], write_once=True)
    c = Capture(id=cid, session_id=s.id, filename=file.filename or "upload", object_key=key, sha256=digest,
                size_bytes=len(data), content_type=ALLOWED[fmt],
                provenance={"source": source, "capture_date": capture_date, "contributor": contributor,
                            "usage_notes": usage_notes, "uploaded_at": utcnow().isoformat()},
                licence=licence, uploaded_by=actor.id, case_id=recog.get("case_id"), recognition=recog)
    db.add(c)
    db.flush()
    audit.record(db, action="capture.upload", actor=actor, subject_type="capture", subject_id=c.id,
                 detail={"sha256": digest, "filename": c.filename, "recognition": recog["status"],
                         "case_id": recog.get("case_id"), "licence": licence})
    job, _ = jobs.enqueue(db, job_type="quality_check", subject_type="capture", subject_id=c.id,
                          payload={"object_key": c.object_key, "sha256": digest,
                                   "classification": a.data_classification},
                          idempotency_key=idempotency_key or f"qc:{c.id}", actor=actor, session_id=s.id)
    db.commit()
    return {"capture": api.capture_dict(c), "quality_job": jobs.to_dict(job), "duplicate": False}


@router.get("/captures/{capture_id}")
def get_capture(capture_id: str, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    require(actor, "artifact.read")
    c = api.get_capture(db, capture_id)
    job = jobs.latest_for(db, c.id, "quality_check")
    return {**api.capture_dict(c), "quality_job": jobs.to_dict(job) if job else None}


@router.get("/captures/{capture_id}/original")
def get_original(capture_id: str, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    require(actor, "artifact.read")
    c = api.get_capture(db, capture_id)
    data = wiring.object_store().get(c.object_key)
    if hashlib.sha256(data).hexdigest() != c.sha256:  # NFR-20: verify on every read
        audit.record(db, action="integrity.original_mismatch", outcome="error", subject_type="capture",
                     subject_id=c.id)
        db.commit()
        raise ApiError(409, "hash_mismatch", "Stored original failed its SHA-256 check")
    return Response(data, media_type=c.content_type, headers={"Cache-Control": "private, max-age=86400",
                                                              "X-Content-SHA256": c.sha256})


class ConfirmIn(BaseModel):
    identity: str = Field(min_length=1)
    material: str = Field(min_length=1)
    comment: str | None = None


@router.post("/sessions/{session_id}/catalog-confirmation")
def confirm_catalog(session_id: str, body: ConfirmIn, actor: Actor = Depends(current_actor),
                    db: Session = Depends(get_db)):
    """S3 manual catalog confirmation: an audited workflow step, not a governance checkpoint."""
    require(actor, "catalog.confirm", subject_type="session", subject_id=session_id)
    s = api.get_session(db, session_id)
    if s.catalog_confirmed:
        raise ApiError(409, "already_confirmed", "Catalog identity and material are already confirmed")
    s.catalog_confirmed, s.confirmed_identity, s.confirmed_material = True, body.identity, body.material
    s.confirmed_by, s.confirmed_at = actor.id, utcnow()
    audit.record(db, action="catalog.confirm", actor=actor, subject_type="session", subject_id=s.id,
                 detail={"identity": body.identity, "material": body.material}, reason=body.comment)
    db.commit()
    return session_dict(s, db)


@router.get("/files/{key:path}")
def get_file(key: str, actor: Actor = Depends(current_actor)):
    require(actor, "artifact.read")
    if not key.startswith("output/"):
        raise not_found("File")
    try:
        data = wiring.object_store().get(key)
    except Exception:
        raise not_found("File")
    ct = "image/png" if key.endswith(".png") else ("model/gltf-binary" if key.endswith(".glb") else
                                                    "application/json" if key.endswith(".json") else
                                                    "audio/wav" if key.endswith(".wav") else
                                                    "application/octet-stream")
    return Response(data, media_type=ct, headers={"Cache-Control": "private, max-age=86400"})
