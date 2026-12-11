"""Public interface of Artifact & Media (B1): IArtifacts."""
from __future__ import annotations

from sqlalchemy.orm import Session

from ...kernel.errors import ApiError, not_found
from ..jobs import api as jobs
from .models import Artifact, Capture, InspectionSession


def get_capture(db: Session, capture_id: str) -> Capture:
    c = db.get(Capture, capture_id)
    if not c:
        raise not_found("Capture")
    return c


def get_session(db: Session, session_id: str) -> InspectionSession:
    s = db.get(InspectionSession, session_id)
    if not s:
        raise not_found("Inspection session")
    return s


def get_artifact(db: Session, artifact_id: str) -> Artifact:
    a = db.get(Artifact, artifact_id)
    if not a:
        raise not_found("Artifact")
    return a


def context(db: Session, capture_id: str) -> tuple[Capture, InspectionSession, Artifact]:
    c = get_capture(db, capture_id)
    s = get_session(db, c.session_id)
    return c, s, get_artifact(db, s.artifact_id)


def output_prefix(db: Session, capture_id: str, stage: str) -> str:
    """Runtime outputs: output/<artifact>/<session>/<stage>/<capture>/ (run and version appended by callers)."""
    c, s, a = context(db, capture_id)
    return f"output/{a.accession_number}/{s.id}/{stage}/{c.id}"


def require_analysis_ready(db: Session, capture_id: str) -> tuple[Capture, InspectionSession, Artifact]:
    """Rule: one usable photograph plus catalog confirmation starts crack analysis (S4)."""
    c, s, a = context(db, capture_id)
    if c.qc_status == "pending":
        raise ApiError(409, "qc_pending", "Quality control has not finished for this photograph")
    if c.qc_status == "unusable":
        raise ApiError(409, "qc_failed", "The photograph failed quality control; recapture is required",
                       "; ".join(c.qc.get("reasons", [])))
    if not s.catalog_confirmed:
        raise ApiError(409, "catalog_not_confirmed",
                       "Catalog identity and material must be confirmed by a Conservator before analysis")
    return c, s, a


def require_supported_case(c: Capture, stage: str) -> str:
    rec = c.recognition or {}
    if rec.get("status") != "recognized" or not c.case_id:
        raise ApiError(422, "unsupported_input",
                       f"{stage} is not available for this image in the prototype",
                       rec.get("message") or "The production inference provider is not yet integrated.",
                       {"recognition": rec})
    return c.case_id


@jobs.on_result("quality_check")
def _ingest_qc(db: Session, job, outputs: dict) -> dict:
    c = db.get(Capture, job.subject_id)
    q = outputs.get("qc", {})
    c.qc = q
    c.width, c.height = q.get("width"), q.get("height")
    c.qc_status = "unusable" if q.get("verdict") == "unusable" else "usable"
    return {"capture_id": c.id, "verdict": q.get("verdict")}


def capture_dict(c: Capture) -> dict:
    return {"id": c.id, "session_id": c.session_id, "filename": c.filename, "sha256": c.sha256,
            "size_bytes": c.size_bytes, "content_type": c.content_type, "width": c.width, "height": c.height,
            "provenance": c.provenance, "licence": c.licence, "uploaded_by": c.uploaded_by,
            "case_id": c.case_id, "recognition": c.recognition, "qc_status": c.qc_status, "qc": c.qc,
            "original_url": f"/api/v1/captures/{c.id}/original",
            "created_at": c.created_at.isoformat() if c.created_at else None}
