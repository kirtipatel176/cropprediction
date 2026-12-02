"""Sliding-window rate limiting middleware."""

from __future__ import annotations

import os
import time
from collections import defaultdict, deque
from typing import Callable, Optional

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Per-client sliding-window rate limiter configurable via FARMPRICE_RATE_LIMIT_PER_MIN."""

    def __init__(self, app: object, requests_per_minute: Optional[int] = None) -> None:
        super().__init__(app)  # type: ignore[arg-type]
        env_limit = os.getenv("FARMPRICE_RATE_LIMIT_PER_MIN", "").strip()
        self.limit = (
            requests_per_minute
            if requests_per_minute is not None
            else (int(env_limit) if env_limit.isdigit() else 240)
        )
        self._buckets: dict[str, deque[float]] = defaultdict(deque)

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        if self.limit <= 0 or request.url.path.startswith("/health"):
            return await call_next(request)

        client_ip = request.client.host if request.client else "unknown"
        now = time.monotonic()
        cutoff = now - 60.0
        bucket = self._buckets[client_ip]
        while bucket and bucket[0] < cutoff:
            bucket.popleft()

        if len(bucket) >= self.limit:
            return JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded. Please try again shortly."},
                headers={"Retry-After": "60"},
            )

        bucket.append(now)
        return await call_next(request)
