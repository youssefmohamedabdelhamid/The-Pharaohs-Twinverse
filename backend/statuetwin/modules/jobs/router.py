from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, Depends, Header, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from ... import wiring
from ...config import settings
from ...db import get_db
from ...kernel.errors import ApiError, not_found
from ..auth.api import Actor, current_actor, require
from . import api
from .models import Job

router = APIRouter(tags=["jobs"])
internal = APIRouter(prefix="/internal", tags=["internal (workers only)"])


@router.get("/jobs/{job_id}")
def get_job(job_id: str, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    require(actor, "jobs.read")
    j = db.get(Job, job_id)
    if not j:
        raise not_found("Job")
    return api.to_dict(j)


@router.get("/jobs")
def list_jobs(session_id: str | None = None, status: str | None = None, limit: int = 100,
              actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    require(actor, "jobs.read")
    q = select(Job).order_by(Job.created_at.desc()).limit(min(limit, 500))
    if session_id:
        q = q.where(Job.session_id == session_id)
    if status:
        q = q.where(Job.status == status)
    return [api.to_dict(j) for j in db.execute(q).scalars()]


async def _sse(channel: str, request: Request, initial: dict | None):
    if initial:
        yield f"event: job.progress\ndata: {json.dumps(initial)}\n\n"
    agen = wiring.event_bus().astream(channel)
    try:
        async for data in agen:
            if await request.is_disconnected():
                break
            yield f"event: job.progress\ndata: {data}\n\n" if data else ": keep-alive\n\n"
            await asyncio.sleep(0)
    finally:
        await agen.aclose()


@router.get("/jobs/{job_id}/events")
async def job_events(job_id: str, request: Request, actor: Actor = Depends(current_actor),
                     db: Session = Depends(get_db)):
    require(actor, "jobs.read")
    j = db.get(Job, job_id)
    if not j:
        raise not_found("Job")
    return StreamingResponse(_sse(f"job:{job_id}", request, api.progress_event(j)), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.get("/sessions/{session_id}/events")
async def session_events(session_id: str, request: Request, actor: Actor = Depends(current_actor)):
    require(actor, "jobs.read")
    return StreamingResponse(_sse(f"session:{session_id}", request, None), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# ---------------------------------------------------------------- IF-18 internal worker API
def worker_auth(x_worker_token: str | None = Header(default=None)) -> None:
    if x_worker_token != settings.worker_token:
        raise ApiError(401, "unauthenticated", "Worker service token required")


class StartIn(BaseModel):
    attempt: int
    worker_id: str


class BeatIn(BaseModel):
    attempt: int
    stage: str | None = None
    percent: int | None = None


class CheckpointIn(BaseModel):
    attempt: int
    stage: str
    data: dict = {}


class ResultIn(BaseModel):
    attempt: int
    outputs: dict


class FailureIn(BaseModel):
    attempt: int
    error: str
    retryable: bool = True


@internal.post("/jobs/{job_id}/start", dependencies=[Depends(worker_auth)])
def start(job_id: str, body: StartIn, db: Session = Depends(get_db)):
    return api.worker_start(db, job_id, body.attempt, body.worker_id)


@internal.post("/jobs/{job_id}/heartbeat", dependencies=[Depends(worker_auth)])
def heartbeat(job_id: str, body: BeatIn, db: Session = Depends(get_db)):
    return api.worker_heartbeat(db, job_id, body.attempt, body.stage, body.percent)


@internal.post("/jobs/{job_id}/checkpoint", dependencies=[Depends(worker_auth)])
def checkpoint(job_id: str, body: CheckpointIn, db: Session = Depends(get_db)):
    return api.worker_checkpoint(db, job_id, body.attempt, body.stage, body.data)


@internal.post("/jobs/{job_id}/result", dependencies=[Depends(worker_auth)])
def result(job_id: str, body: ResultIn, db: Session = Depends(get_db)):
    return api.worker_result(db, job_id, body.attempt, body.outputs)


@internal.post("/jobs/{job_id}/failure", dependencies=[Depends(worker_auth)])
def failure(job_id: str, body: FailureIn, db: Session = Depends(get_db)):
    return api.worker_failure(db, job_id, body.attempt, body.error, body.retryable)


@internal.post("/reaper/run", dependencies=[Depends(worker_auth)])
def run_reaper():
    return api.reap_once()
