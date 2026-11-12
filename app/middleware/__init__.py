"""Security middleware: CSP, HSTS, X-Frame-Options, request-ID, structured logging."""
import time
import uuid
from typing import Callable

import structlog
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp

from ..config import settings

logger = structlog.get_logger(__name__)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Adds security headers to every response (Helmet-equivalent for FastAPI)."""

    CSP = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://cdnjs.cloudflare.com; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com https://cdnjs.cloudflare.com; "
        "font-src 'self' https://fonts.gstatic.com https://cdnjs.cloudflare.com; "
        "img-src 'self' data:; "
        "connect-src 'self'; "
        "frame-ancestors 'none';"
    )

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        response = await call_next(request)

        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = (
            "geolocation=(), microphone=(), camera=()"
        )
        response.headers["Content-Security-Policy"] = self.CSP

        if settings.is_production:
            response.headers["Strict-Transport-Security"] = (
                "max-age=31536000; includeSubDomains"
            )

        # Remove headers that leak server info
        response.headers.pop("Server", None)
        response.headers.pop("X-Powered-By", None)

        return response


class RequestIDMiddleware(BaseHTTPMiddleware):
    """Attaches a unique request-ID to every request and response for tracing."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        req_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
        request.state.request_id = req_id
        response = await call_next(request)
        response.headers["X-Request-ID"] = req_id
        return response


class LoggingMiddleware(BaseHTTPMiddleware):
    """Structured access log for every request."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        t0 = time.perf_counter()
        req_id = getattr(request.state, "request_id", "-")

        response = await call_next(request)

        elapsed = round((time.perf_counter() - t0) * 1000, 1)
        log = logger.bind(
            req_id=req_id,
            method=request.method,
            path=request.url.path,
            status=response.status_code,
            ms=elapsed,
            ip=request.client.host if request.client else "-",
        )
        if response.status_code >= 500:
            log.error("request")
        elif response.status_code >= 400:
            log.warning("request")
        else:
            log.info("request")

        return response
