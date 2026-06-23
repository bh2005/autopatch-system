"""Centralized exception handlers for FastAPI."""

import logging

from fastapi import (
    HTTPException,
    Request,
    status,
)
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

_log = logging.getLogger(__name__)


def _body(code: int, message: str, details=None) -> dict:
    out = {"error": True, "status": code, "message": message}
    if details is not None:
        out["details"] = details
    return out


async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content=_body(exc.status_code, str(exc.detail)),
        headers=getattr(exc, "headers", None),
    )


async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    details = []
    for err in exc.errors():
        loc = [str(x) for x in err["loc"] if x not in ("body", "query", "path")]
        field = " → ".join(loc) if loc else "request"
        msg = err["msg"].removeprefix("Value error, ").removeprefix("value error, ")
        details.append({"field": field, "message": msg})
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content=_body(422, "Validierungsfehler in der Anfrage", details),
    )


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    _log.exception("Unhandled exception on %s %s: %s", request.method, request.url.path, exc)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=_body(500, "Interner Serverfehler"),
    )
