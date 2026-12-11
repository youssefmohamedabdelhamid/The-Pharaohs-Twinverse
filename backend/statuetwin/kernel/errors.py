"""RFC 9457 problem+json errors (Milestone 2, Section 4.5)."""
from __future__ import annotations

import uuid

from fastapi import Request
from fastapi.responses import JSONResponse


class ApiError(Exception):
    def __init__(self, status: int, code: str, title: str, detail: str = "", extra: dict | None = None,
                 headers: dict | None = None):
        super().__init__(title)
        self.status, self.code, self.title, self.detail = status, code, title, detail
        self.extra = extra or {}
        self.headers = headers or {}


def forbidden(code: str, title: str, detail: str = "") -> ApiError:
    return ApiError(403, code, title, detail)


def conflict(code: str, title: str, detail: str = "", extra: dict | None = None) -> ApiError:
    return ApiError(409, code, title, detail, extra)


def not_found(what: str) -> ApiError:
    return ApiError(404, "not_found", f"{what} not found")


def unprocessable(code: str, title: str, detail: str = "", extra: dict | None = None) -> ApiError:
    return ApiError(422, code, title, detail, extra)


async def api_error_handler(request: Request, exc: ApiError) -> JSONResponse:
    body = {
        "type": f"https://statuetwin.local/errors/{exc.code}",
        "title": exc.title,
        "status": exc.status,
        "code": exc.code,
        "detail": exc.detail,
        "instance": request.url.path,
        "trace_id": uuid.uuid4().hex[:16],
        **exc.extra,
    }
    return JSONResponse(body, status_code=exc.status, media_type="application/problem+json", headers=exc.headers)
