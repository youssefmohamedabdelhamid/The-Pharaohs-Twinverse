"""Internal job API client (IF-18). Workers never touch the database directly."""
from __future__ import annotations

import httpx

from . import config


class Conflict(Exception):
    """409 from the core: the job finished or this attempt was superseded."""


class CoreClient:
    def __init__(self, base: str | None = None):
        self.http = httpx.Client(base_url=base or config.CORE_URL, timeout=30,
                                 headers={"X-Worker-Token": config.WORKER_TOKEN})

    def _post(self, path: str, body: dict) -> dict:
        r = self.http.post(path, json=body)
        if r.status_code == 409:
            raise Conflict(r.json().get("title", "conflict"))
        r.raise_for_status()
        return r.json()

    def start(self, job_id: str, attempt: int) -> dict:
        return self._post(f"/internal/jobs/{job_id}/start", {"attempt": attempt, "worker_id": config.WORKER_ID})

    def heartbeat(self, job_id: str, attempt: int, stage: str | None, percent: int | None) -> dict:
        return self._post(f"/internal/jobs/{job_id}/heartbeat", {"attempt": attempt, "stage": stage, "percent": percent})

    def checkpoint(self, job_id: str, attempt: int, stage: str, data: dict) -> dict:
        return self._post(f"/internal/jobs/{job_id}/checkpoint", {"attempt": attempt, "stage": stage, "data": data})

    def result(self, job_id: str, attempt: int, outputs: dict) -> dict:
        return self._post(f"/internal/jobs/{job_id}/result", {"attempt": attempt, "outputs": outputs})

    def failure(self, job_id: str, attempt: int, error: str, retryable: bool) -> dict:
        return self._post(f"/internal/jobs/{job_id}/failure", {"attempt": attempt, "error": error,
                                                               "retryable": retryable})
