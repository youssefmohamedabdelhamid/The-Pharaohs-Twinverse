from __future__ import annotations

import os
import socket


def env(name: str, default: str) -> str:
    return os.environ.get(name, default)


CORE_URL = env("CORE_INTERNAL_URL", "http://core-api:8000")
WORKER_TOKEN = env("WORKER_SERVICE_TOKEN", "dev-worker-token")
REDIS_URL = env("REDIS_URL", "redis://localhost:6379/0")
STREAMS = [s.strip() for s in env("WORKER_STREAMS", "jobs.analysis").split(",") if s.strip()]
GROUP = "workers"
WORKER_ID = env("WORKER_ID", "") or f"{env('WORKER_POOL', 'worker')}-{socket.gethostname()}"
HEARTBEAT_SECONDS = float(env("HEARTBEAT_SECONDS", "5"))
DEMO_ASSETS_DIR = env("DEMO_ASSETS_DIR", "/demo_assets")
S3_ENDPOINT = env("S3_ENDPOINT", "http://objectstore:8333")
S3_ACCESS_KEY = env("S3_ACCESS_KEY", "statuetwin")
S3_SECRET_KEY = env("S3_SECRET_KEY", "change-me-local-only")
S3_BUCKET = env("S3_BUCKET", "statuetwin")
# Simulated processing time per job type (seconds). Labelled SIMULATED: fixture providers are
# instantaneous, so latency is injected to exercise progress reporting and crash recovery.
SIM_LATENCY = {
    "quality_check": float(env("SIM_LATENCY_QC", "0.5")),
    "crack_segmentation": float(env("SIM_LATENCY_SEGMENTATION", "4")),
    "restoration": float(env("SIM_LATENCY_RESTORATION", "3")),
    "twin_import": float(env("SIM_LATENCY_TWIN", "3")),
    "crack_mapping": float(env("SIM_LATENCY_MAPPING", "3")),
    "report_draft": float(env("SIM_LATENCY_REPORT", "2")),
    "package_build": float(env("SIM_LATENCY_PACKAGE", "2")),
}
