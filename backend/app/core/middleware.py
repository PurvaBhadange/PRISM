"""
PRISM Security & Hardening Middleware
Implements strict security headers, in-memory rate limiting, request size limits,
and sanitized correlation-tracked error handling.
"""

from __future__ import annotations

import collections
import logging
import os
import time
import uuid
from typing import Dict, Tuple
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

logger = logging.getLogger("PRISM.Middleware")

MAX_BODY_SIZE = 1 * 1024 * 1024  # 1 MB

# Sliding window rate limiter: IP/User -> deque of timestamps
_rate_limits: Dict[str, collections.deque] = collections.defaultdict(collections.deque)
RATE_LIMIT_REQUESTS = int(os.getenv("PRISM_GLOBAL_RATE_LIMIT", "300"))
RATE_LIMIT_WINDOW = 60  # seconds


class SecurityHardeningMiddleware(BaseHTTPMiddleware):
    """Adds security headers, enforces body size limits, and applies rate limiting."""

    async def dispatch(self, request: Request, call_next) -> Response:
        # 1. Rate Limiting (in-memory sliding window, /health is strictly exempt)
        if request.url.path != "/health":
            client_ip = request.client.host if request.client else "127.0.0.1"
            # If user is in cookie or state, rate limit per user, else per IP
            rate_key = client_ip
            session_cookie = request.cookies.get("prism_session")
            if session_cookie:
                rate_key = f"sess_{session_cookie[:16]}"

            now = time.time()
            timestamps = _rate_limits[rate_key]
            while timestamps and timestamps[0] < now - RATE_LIMIT_WINDOW:
                timestamps.popleft()

            # Check rate limit (allow up to configured requests/minute, default 300)
            max_rate = int(os.getenv("PRISM_GLOBAL_RATE_LIMIT", "300"))
            if len(timestamps) >= max_rate:
                return JSONResponse(
                    status_code=429,
                    content={"error": "Too Many Requests", "detail": f"Rate limit exceeded ({max_rate} requests per minute)."},
                )
            timestamps.append(now)

        # 2. Request body size limit
        content_length = request.headers.get("content-length")
        if content_length:
            try:
                if int(content_length) > MAX_BODY_SIZE:
                    return JSONResponse(
                        status_code=413,
                        content={"error": "Payload Too Large", "detail": "Request body exceeds maximum allowed size of 1MB."},
                    )
            except ValueError:
                pass

        # 3. Correlation ID tracking and error sanitization
        correlation_id = str(uuid.uuid4())
        request.state.correlation_id = correlation_id

        try:
            response = await call_next(request)
        except Exception as exc:
            logger.exception(f"Unhandled server error [correlation_id={correlation_id}]: {exc}")
            response = JSONResponse(
                status_code=500,
                content={
                    "error": "Internal server error",
                    "correlation_id": correlation_id,
                },
            )

        # 4. Inject Strict Security Headers
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; "
            "connect-src 'self'; "
            "font-src 'self'; "
            "object-src 'none'; "
            "frame-ancestors 'none'; "
            "base-uri 'self'; "
            "form-action 'self';"
        )
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "geolocation=(), camera=(), microphone=(), payment=()"
        response.headers["X-Correlation-ID"] = correlation_id

        return response
