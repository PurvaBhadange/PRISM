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
MAX_RATE_LIMIT_ENTRIES = 10000
RATE_LIMIT_REQUESTS = int(os.getenv("PRISM_GLOBAL_RATE_LIMIT", "300"))
RATE_LIMIT_WINDOW = 60  # seconds


class RateLimiter:
    """
    Sliding window rate limiter with LRU eviction and periodic cleanup.
    Prevents memory exhaustion and unauthenticated rate-limit bypassing.
    """

    def __init__(self, max_entries: int = MAX_RATE_LIMIT_ENTRIES, window_seconds: int = RATE_LIMIT_WINDOW):
        self.max_entries = max_entries
        self.window_seconds = window_seconds
        self._entries: collections.OrderedDict[str, collections.deque] = collections.OrderedDict()
        self._last_cleanup = time.time()

    def check_and_record(self, key: str, max_requests: int) -> Tuple[bool, int]:
        now = time.time()

        # Periodic cleanup of expired entries every window_seconds
        if now - self._last_cleanup >= self.window_seconds:
            self._cleanup(now)
            self._last_cleanup = now

        if key in self._entries:
            timestamps = self._entries[key]
            self._entries.move_to_end(key)
        else:
            if len(self._entries) >= self.max_entries:
                # Evict oldest entry (LRU)
                self._entries.popitem(last=False)
            timestamps = collections.deque()
            self._entries[key] = timestamps

        while timestamps and timestamps[0] < now - self.window_seconds:
            timestamps.popleft()

        if len(timestamps) >= max_requests:
            return False, max_requests

        timestamps.append(now)
        return True, max_requests

    def _cleanup(self, now: float) -> None:
        expired = [k for k, dq in self._entries.items() if not dq or dq[-1] < now - self.window_seconds]
        for k in expired:
            self._entries.pop(k, None)


_global_limiter = RateLimiter()


class SecurityHardeningMiddleware(BaseHTTPMiddleware):
    """Adds security headers, enforces body size limits, and applies rate limiting."""

    async def dispatch(self, request: Request, call_next) -> Response:
        # 1. Rate Limiting (in-memory sliding window, /health is strictly exempt)
        if request.url.path != "/health":
            client_ip = request.client.host if request.client else "127.0.0.1"
            rate_key = f"ip_{client_ip}"

            # Only key by session if the cookie signature/session is strictly validated
            session_cookie = request.cookies.get("prism_session")
            if session_cookie:
                try:
                    from backend.app.api.dependencies import get_auth_service
                    auth_svc = get_auth_service()
                    validated_session = auth_svc.validate_session(session_cookie)
                    if validated_session:
                        user_dict = validated_session[0]
                        rate_key = f"user_{user_dict['id']}"
                except Exception:
                    rate_key = f"ip_{client_ip}"

            max_rate = int(os.getenv("PRISM_GLOBAL_RATE_LIMIT", str(RATE_LIMIT_REQUESTS)))
            allowed, _ = _global_limiter.check_and_record(rate_key, max_rate)
            if not allowed:
                return JSONResponse(
                    status_code=429,
                    content={"error": "Too Many Requests", "detail": f"Rate limit exceeded ({max_rate} requests per minute)."},
                )

        # 2. Request body size limit (Content-Length and streaming/chunked count)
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

        if request.method in ("POST", "PUT", "PATCH"):
            body_bytes = bytearray()
            total_bytes = 0
            async for chunk in request.stream():
                total_bytes += len(chunk)
                if total_bytes > MAX_BODY_SIZE:
                    return JSONResponse(
                        status_code=413,
                        content={"error": "Payload Too Large", "detail": "Request body exceeds maximum allowed size of 1MB."},
                    )
                body_bytes.extend(chunk)

            cached_body = bytes(body_bytes)
            request._body = cached_body

            async def receive():
                return {"type": "http.request", "body": cached_body, "more_body": False}

            request._receive = receive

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
