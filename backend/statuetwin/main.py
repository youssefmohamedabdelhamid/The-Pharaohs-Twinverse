"""StatueTwin core API (modular monolith). Composition: one FastAPI app, one router per
module under /api/v1, the worker-only internal API under /internal, RFC 9457 errors."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from sqlalchemy import text

from . import wiring
from .config import settings
from .db import SessionLocal, init_db
from .kernel.errors import ApiError, api_error_handler
from .modules.admin.router import router as admin_router
from .modules.analysis.router import router as analysis_router
from .modules.artifacts.router import router as artifacts_router
from .modules.auth.router import router as auth_router
from .modules.jobs import api as jobs_api
from .modules.jobs.router import internal as internal_router
from .modules.jobs.router import router as jobs_router
from .modules.measurement.router import router as measurement_router
from .modules.publication.router import router as publication_router
from .modules.reports.router import router as reports_router
from .modules.restoration.router import router as restoration_router
from .modules.review.router import router as review_router
from .modules.twin.router import router as twin_router

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("statuetwin")
VERSION = "0.3.0-m3"


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    try:
        wiring.object_store().ensure_bucket()
    except Exception as exc:  # object store may still be starting; health shows it
        log.warning("bucket check failed: %s", exc)
    if settings.seed_demo:
        from .seed import seed
        seed()
    if settings.run_reaper:
        jobs_api.start_reaper()
    yield


app = FastAPI(title="StatueTwin core API", version=VERSION, lifespan=lifespan,
              description="Architectural prototype (CSE4203 Milestone 3). AI stages use prepared fixtures.")
app.add_exception_handler(ApiError, api_error_handler)


@app.exception_handler(Exception)
async def unexpected_error(request, exc: Exception):
    """Unexpected failures still answer in RFC 9457 form; details stay in the server log."""
    log.exception("unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse({"type": "about:blank", "status": 500, "code": "internal_error",
                         "title": "Unexpected server error", "detail": exc.__class__.__name__},
                        status_code=500, media_type="application/problem+json")

for r in (auth_router, artifacts_router, analysis_router, review_router, measurement_router, twin_router,
          reports_router, restoration_router, publication_router, admin_router, jobs_router):
    app.include_router(r, prefix="/api/v1")
app.include_router(internal_router)


@app.get("/health")
def health():
    checks = {}
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception as exc:
        checks["database"] = f"error: {exc.__class__.__name__}"
    try:
        checks["queue"] = "ok" if wiring.job_queue().ping() else "error"
    except Exception as exc:
        checks["queue"] = f"error: {exc.__class__.__name__}"
    try:
        wiring.object_store().exists("health/probe")
        checks["object_store"] = "ok"
    except Exception as exc:
        checks["object_store"] = f"error: {exc.__class__.__name__}"
    ok = all(v == "ok" for v in checks.values())
    return JSONResponse({"status": "ok" if ok else "degraded", "version": VERSION, "checks": checks},
                        status_code=200 if ok else 503)
