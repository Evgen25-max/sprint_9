"""Sliding window log по IP. Redis лёг -> пропускаем."""

import logging
import math
import time
import uuid

from redis.asyncio import Redis
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from core.http import trusted_client_ip

logger = logging.getLogger(__name__)


class RateLimitMiddleware(BaseHTTPMiddleware):
    EXEMPT_PREFIXES = (
        '/health',
        '/api/v1/ugc-content/docs',
        '/api/v1/ugc-content/redoc',
        '/api/v1/ugc-content/openapi.json',
    )

    def __init__(self, app, max_requests: int = 300, window_seconds: int = 60) -> None:
        super().__init__(app)
        self.max_requests = max_requests
        self.window = window_seconds

    async def dispatch(self, request: Request, call_next):
        if any(request.url.path.startswith(p) for p in self.EXEMPT_PREFIXES):
            return await call_next(request)

        redis_client: Redis | None = getattr(request.app.state, 'ratelimit_redis', None)
        if redis_client is None:
            return await call_next(request)

        key = f'ratelimit:ugc-content:{trusted_client_ip(request)}'
        try:
            allowed, remaining, reset_at = await self._check(key, redis_client)
        except Exception as exc:  # noqa: BLE001
            logger.warning('Rate-limit Redis недоступен, fail-open: %s', exc)
            return await call_next(request)

        if not allowed:
            retry_after = max(1, math.ceil(reset_at - time.time()))
            return JSONResponse(
                status_code=429,
                content={'detail': 'Too Many Requests', 'retry_after': retry_after},
                headers={
                    'Retry-After': str(retry_after),
                    'X-RateLimit-Limit': str(self.max_requests),
                    'X-RateLimit-Remaining': '0',
                },
            )

        response = await call_next(request)
        response.headers['X-RateLimit-Limit'] = str(self.max_requests)
        response.headers['X-RateLimit-Remaining'] = str(remaining)
        return response

    async def _check(self, key: str, redis_client: Redis) -> tuple[bool, int, float]:
        now = time.time()
        member = f'{now}:{uuid.uuid4().hex[:8]}'
        pipe = redis_client.pipeline(transaction=True)
        pipe.zremrangebyscore(key, 0, now - self.window)
        pipe.zadd(key, {member: now})
        pipe.zcard(key)
        pipe.expire(key, self.window + 1)
        pipe.zrange(key, 0, 0, withscores=True)
        results = await pipe.execute()

        count = int(results[2])
        oldest = results[4]
        reset_at = float(oldest[0][1]) + self.window if oldest else now + self.window
        return count <= self.max_requests, max(0, self.max_requests - count), reset_at
