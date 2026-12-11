"""Analysis Orchestration (B2): request/re-run crack segmentation and ingest AI masks."""
from __future__ import annotations

import io
import uuid

from fastapi import APIRouter, Depends, Header
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from statuetwin_imaging.masks import load_mask

from ... import wiring
from ...db import get_db
from ...kernel.errors import ApiError
from ..artifacts import api as artifacts
from ..audit import api as audit
from ..auth.api import Actor, current_actor, require
from ..jobs import api as jobs
from ..jobs.models import Job
from ..review import api as review
from ..review.models import MaskVersion

router = APIRouter(tags=["crack analysis (B2)"])


@router.post("/captures/{capture_id}/analysis-jobs", status_code=202)
def request_analysis(capture_id: str, idempotency_key: str | None = Header(default=None),
                     actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    require(actor, "analysis.run", subject_type="capture", subject_id=capture_id)
    c, s, a = artifacts.require_analysis_ready(db, capture_id)
    case_id = artifacts.require_supported_case(c, "Crack segmentation")
    key = f"seg:{c.id}:{idempotency_key or uuid.uuid4().hex}"
    existing = db.execute(select(Job).where(Job.idempotency_key == key)).scalar_one_or_none()
    if existing:
        return {"job": jobs.to_dict(existing), "created": False}
    run_no = (db.execute(select(func.count()).select_from(Job).where(Job.subject_id == c.id,
                                                                    Job.type == "crack_segmentation")).scalar() or 0) + 1
    job, created = jobs.enqueue(
        db, job_type="crack_segmentation", subject_type="capture", subject_id=c.id, session_id=s.id,
        payload={"object_key": c.object_key, "sha256": c.sha256, "case_id": case_id, "run_no": run_no,
                 "filename": c.filename, "classification": a.data_classification,
                 "output_prefix": f"{artifacts.output_prefix(db, c.id, 'B02_segmentation')}/run-{run_no}"},
        idempotency_key=key, actor=actor)
    db.commit()
    return {"job": jobs.to_dict(job), "created": created}


@jobs.on_result("crack_segmentation")
def _ingest(db: Session, job, outputs: dict) -> dict:
    c = artifacts.get_capture(db, job.subject_id)
    store = wiring.object_store()
    raw = store.get(outputs["mask_key"])
    # Sanity Checking tactic: the result must honour the job contract before it is stored.
    try:
        m = load_mask(raw, size=(c.width, c.height))
    except Exception as exc:
        raise ApiError(422, "contract_violation", "Worker result does not match the capture", str(exc))
    if outputs.get("input_sha256") != c.sha256:
        raise ApiError(422, "contract_violation", "Worker analysed a different input")
    v = MaskVersion(capture_id=c.id, session_id=c.session_id, version_no=review.next_version_no(db, c.id),
                    run_no=job.payload.get("run_no", 1), kind="ai", object_key=outputs["mask_key"],
                    sha256=outputs["mask_sha256"], overlay_key=outputs.get("overlay_key"),
                    confidence_key=outputs.get("confidence_key"), mean_confidence=outputs.get("mean_confidence"),
                    provider=outputs.get("provider"), fixture_version=outputs.get("fixture_version"), job_id=job.id,
                    created_by=None, status="proposed", pixel_count=int(m.sum()), simulated=True,
                    note="SIMULATED AI OUTPUT: prepared fixture returned by the mock segmentation provider.")
    db.add(v)
    db.flush()
    audit.record(db, action="analysis.ai_mask_ingested", subject_type="mask_version", subject_id=v.id,
                 detail={"provider": v.provider, "fixture_version": v.fixture_version, "run_no": v.run_no,
                         "version": v.version_no})
    return {"mask_version_id": v.id, "version_no": v.version_no}
