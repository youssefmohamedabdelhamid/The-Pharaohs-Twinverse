"""Job Orchestrator (IEnqueueJob / IJobQueue). Implements the asynchronous job
contract of Milestone 2 (Section 4.2): idempotency keys, at-least-once delivery
with first-result-wins, heartbeats, bounded retries, checkpoints and a Job Reaper.
"""
from __future__ import annotations

import logging
import threading
import time
from datetime import timedelta
from typing import Callable

from sqlalchemy import event, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ... import wiring
from ...config import settings
from ...db import SessionLocal, utcnow
from ...kernel.errors import ApiError
from ..audit import api as audit
from .models import Job

log = logging.getLogger("statuetwin.jobs")

STREAMS = {
    "quality_check": "jobs.analysis",
    "crack_segmentation": "jobs.analysis",
    "restoration": "jobs.analysis",
    "twin_import": "jobs.twin",
    "crack_mapping": "jobs.twin",
    "report_draft": "jobs.knowledge",
    "package_build": "jobs.knowledge",
}
FINAL = {"COMPLETED", "FAILED"}

_result_handlers: dict[str, Callable] = {}
_failure_handlers: dict[str, Callable] = {}


def on_result(job_type: str):
    def deco(fn):
        _result_handlers[job_type] = fn
        return fn
    return deco


def on_failure(job_type: str):
    def deco(fn):
        _failure_handlers[job_type] = fn
        return fn
    return deco


def _message(job: Job) -> dict:
    return {"schema": f"{job.type}.requested/v1", "job_id": job.id, "type": job.type, "attempt": job.attempt,
            "requested_at": utcnow().isoformat()}


@event.listens_for(Session, "after_commit")
def _flush_outbox(session: Session):
    """Publish queued messages only after the job row is committed (transactional outbox)."""
    pending = session.info.pop("job_outbox", [])
    for stream, msg, job_id in pending:
        try:
            mid = wiring.job_queue().enqueue(stream, msg)
            with SessionLocal() as s:
                j = s.get(Job, job_id)
                if j:
                    j.message_id = mid
                    s.commit()
        except Exception as exc:  # broker down: the reaper re-publishes QUEUED jobs later
            log.warning("enqueue failed for %s: %s", job_id, exc)
    for channel, ev in session.info.pop("event_outbox", []):
        wiring.event_bus().publish(channel, ev)


def emit(db: Session, channel: str, ev: dict) -> None:
    db.info.setdefault("event_outbox", []).append((channel, ev))


def progress_event(job: Job) -> dict:
    return {"schema": "job.progress/v1", "job_id": job.id, "type": job.type, "status": job.status,
            "stage": job.stage, "percent": job.progress, "attempt": job.attempt, "subject_id": job.subject_id,
            "session_id": job.session_id, "error": job.error, "at": utcnow().isoformat()}


def _emit_progress(db: Session, job: Job) -> None:
    ev = progress_event(job)
    emit(db, f"job:{job.id}", ev)
    if job.session_id:
        emit(db, f"session:{job.session_id}", ev)


def enqueue(db: Session, *, job_type: str, subject_type: str, subject_id: str, payload: dict,
            idempotency_key: str | None = None, actor=None, session_id: str | None = None) -> tuple[Job, bool]:
    """Create a job (or return the existing one for the same idempotency key)."""
    if idempotency_key:
        existing = db.execute(select(Job).where(Job.idempotency_key == idempotency_key)).scalar_one_or_none()
        if existing:
            return existing, False
    stream = STREAMS[job_type]
    try:
        backlog = db.execute(select(Job.id).where(Job.stream == stream, Job.status == "QUEUED")).all()
    except Exception:
        backlog = []
    if len(backlog) >= settings.queue_max_length:
        raise ApiError(503, "worker_unavailable", "Job queue is full", headers={"Retry-After": "10"})
    job = Job(type=job_type, stream=stream, subject_type=subject_type, subject_id=subject_id, payload=payload,
              idempotency_key=idempotency_key, requested_by=getattr(actor, "id", None),
              max_attempts=settings.max_attempts, session_id=session_id,
              history=[{"at": utcnow().isoformat(), "event": "QUEUED", "attempt": 1}])
    db.add(job)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        existing = db.execute(select(Job).where(Job.idempotency_key == idempotency_key)).scalar_one()
        return existing, False
    audit.record(db, action=f"job.enqueue.{job_type}", actor=actor, subject_type=subject_type, subject_id=subject_id,
                 detail={"job_id": job.id, "idempotency_key": idempotency_key})
    db.info.setdefault("job_outbox", []).append((stream, _message(job), job.id))
    _emit_progress(db, job)
    return job, True


def to_dict(j: Job) -> dict:
    return {"id": j.id, "type": j.type, "status": j.status, "attempt": j.attempt, "max_attempts": j.max_attempts,
            "progress": j.progress, "stage": j.stage, "subject_type": j.subject_type, "subject_id": j.subject_id,
            "session_id": j.session_id, "result": j.result, "error": j.error, "worker_id": j.worker_id,
            "created_at": j.created_at.isoformat() if j.created_at else None,
            "started_at": j.started_at.isoformat() if j.started_at else None,
            "first_progress_at": j.first_progress_at.isoformat() if j.first_progress_at else None,
            "finished_at": j.finished_at.isoformat() if j.finished_at else None,
            "history": j.history, "events_url": f"/api/v1/jobs/{j.id}/events"}


def latest_for(db: Session, subject_id: str, job_type: str) -> Job | None:
    return db.execute(select(Job).where(Job.subject_id == subject_id, Job.type == job_type)
                      .order_by(Job.created_at.desc()).limit(1)).scalar_one_or_none()


# ------------------------------------------------------------------ worker side (IF-18)
def _locked(db: Session, job_id: str) -> Job:
    job = db.execute(select(Job).where(Job.id == job_id).with_for_update()).scalar_one_or_none()
    if not job:
        raise ApiError(404, "not_found", "Job not found")
    return job


def _check_attempt(job: Job, attempt: int) -> None:
    if job.status in FINAL:
        raise ApiError(409, "already_completed", f"Job is {job.status}")
    if attempt != job.attempt:
        raise ApiError(409, "stale_attempt", f"Attempt {attempt} superseded by attempt {job.attempt}")


def worker_start(db: Session, job_id: str, attempt: int, worker_id: str) -> dict:
    job = _locked(db, job_id)
    _check_attempt(job, attempt)
    now = utcnow()
    job.status, job.worker_id, job.heartbeat_at = "RUNNING", worker_id, now
    job.started_at = job.started_at or now
    job.stage = job.stage or "started"
    job.history = job.history + [{"at": now.isoformat(), "event": "RUNNING", "attempt": attempt, "worker": worker_id}]
    _emit_progress(db, job)
    db.commit()
    return {"job": to_dict(job), "payload": job.payload, "checkpoint": job.checkpoint}


def worker_heartbeat(db: Session, job_id: str, attempt: int, stage: str | None, percent: int | None) -> dict:
    job = _locked(db, job_id)
    _check_attempt(job, attempt)
    now = utcnow()
    job.heartbeat_at = now
    if stage:
        job.stage = stage
    if percent is not None and percent != job.progress:
        job.progress = max(0, min(100, int(percent)))
        job.first_progress_at = job.first_progress_at or now
    _emit_progress(db, job)
    db.commit()
    return {"ok": True}


def worker_checkpoint(db: Session, job_id: str, attempt: int, stage: str, data: dict) -> dict:
    job = _locked(db, job_id)
    _check_attempt(job, attempt)
    job.checkpoint = {**(job.checkpoint or {}), stage: data, "_last": stage}
    job.heartbeat_at = utcnow()
    db.commit()
    return {"ok": True}


def worker_result(db: Session, job_id: str, attempt: int, outputs: dict) -> dict:
    job = _locked(db, job_id)
    if job.status in FINAL:
        raise ApiError(409, "already_completed", "First result wins; this result was ignored")
    if attempt != job.attempt:
        raise ApiError(409, "stale_attempt", f"Attempt {attempt} superseded by attempt {job.attempt}")
    handler = _result_handlers.get(job.type)
    ingested = handler(db, job, outputs) if handler else None
    now = utcnow()
    job.status, job.progress, job.stage, job.finished_at = "COMPLETED", 100, "completed", now
    job.first_progress_at = job.first_progress_at or now
    job.result = {"outputs": outputs, "ingested": ingested}
    job.history = job.history + [{"at": now.isoformat(), "event": "COMPLETED", "attempt": attempt}]
    audit.record(db, action=f"job.completed.{job.type}", subject_type=job.subject_type, subject_id=job.subject_id,
                 detail={"job_id": job.id, "attempt": attempt, "provider": outputs.get("provider")})
    _emit_progress(db, job)
    db.commit()
    return {"ok": True, "ingested": ingested}


def worker_failure(db: Session, job_id: str, attempt: int, error: str, retryable: bool) -> dict:
    job = _locked(db, job_id)
    _check_attempt(job, attempt)
    _fail_or_retry(db, job, error, retryable)
    db.commit()
    return {"status": job.status, "attempt": job.attempt}


def _fail_or_retry(db: Session, job: Job, error: str, retryable: bool) -> None:
    now = utcnow()
    if retryable and job.attempt < job.max_attempts:
        job.attempt += 1
        job.status, job.error, job.worker_id, job.heartbeat_at = "RETRYING", error, None, None
        job.history = job.history + [{"at": now.isoformat(), "event": "RETRYING", "attempt": job.attempt,
                                      "reason": error}]
        audit.record(db, action=f"job.retry.{job.type}", subject_type=job.subject_type, subject_id=job.subject_id,
                     detail={"job_id": job.id, "attempt": job.attempt, "reason": error})
        db.info.setdefault("job_outbox", []).append((job.stream, _message(job), job.id))
    else:
        job.status, job.error, job.finished_at = "FAILED", error, now
        job.history = job.history + [{"at": now.isoformat(), "event": "FAILED", "attempt": job.attempt,
                                      "reason": error}]
        audit.record(db, action=f"job.failed.{job.type}", outcome="error", subject_type=job.subject_type,
                     subject_id=job.subject_id, detail={"job_id": job.id, "reason": error})
        fh = _failure_handlers.get(job.type)
        if fh:
            fh(db, job)
    _emit_progress(db, job)


# ------------------------------------------------------------------ Job Reaper (T1-T3)
def reap_once() -> dict:
    """Detect RUNNING jobs whose heartbeat is stale and retry or fail them.
    Also re-publishes QUEUED/RETRYING jobs whose message may have been lost."""
    stats = {"stale": 0, "republished": 0, "timed_out": 0}
    now = utcnow()
    stale_before = now - timedelta(seconds=settings.heartbeat_stale_seconds)
    with SessionLocal() as db:
        rows = db.execute(select(Job).where(Job.status == "RUNNING", Job.heartbeat_at < stale_before)
                          .with_for_update(skip_locked=True)).scalars().all()
        for job in rows:
            stats["stale"] += 1
            if job.message_id:
                wiring.job_queue().ack(job.stream, job.message_id)
            _fail_or_retry(db, job, f"Worker {job.worker_id} stopped sending heartbeats (detected by Job Reaper)",
                           retryable=True)
        timeout_before = now - timedelta(seconds=settings.job_timeout_seconds)
        for job in db.execute(select(Job).where(Job.status == "RUNNING", Job.started_at < timeout_before)
                              .with_for_update(skip_locked=True)).scalars().all():
            stats["timed_out"] += 1
            _fail_or_retry(db, job, "timeout", retryable=False)
        lost_before = now - timedelta(seconds=max(30, settings.heartbeat_stale_seconds * 2))
        for job in db.execute(select(Job).where(Job.status.in_(["QUEUED", "RETRYING"]), Job.created_at < lost_before,
                                                Job.heartbeat_at.is_(None))
                              .with_for_update(skip_locked=True)).scalars().all():
            last = job.history[-1]["at"] if job.history else None
            if last and last > lost_before.isoformat():
                continue
            stats["republished"] += 1
            job.history = job.history + [{"at": now.isoformat(), "event": "REPUBLISHED", "attempt": job.attempt}]
            db.info.setdefault("job_outbox", []).append((job.stream, _message(job), job.id))
        db.commit()
    return stats


def start_reaper() -> threading.Thread:
    def loop():
        while True:
            try:
                s = reap_once()
                if any(s.values()):
                    log.info("reaper: %s", s)
            except Exception as exc:  # keep running
                log.warning("reaper error: %s", exc)
            time.sleep(settings.reaper_interval_seconds)

    t = threading.Thread(target=loop, name="job-reaper", daemon=True)
    t.start()
    return t
