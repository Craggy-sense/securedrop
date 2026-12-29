from collections import defaultdict, deque
from time import monotonic

from fastapi import HTTPException, Request, status
import redis

from .config import settings


class InMemoryRateLimiter:
    def __init__(self, limit: int = 10, window_seconds: int = 60):
        self.limit = limit
        self.window_seconds = window_seconds
        self.requests: dict[tuple[str, str], deque[float]] = defaultdict(deque)

    def check(self, request: Request) -> None:
        client = request.client.host if request.client else "unknown"
        key = (client, request.url.path)
        now = monotonic()
        recent = self.requests[key]
        while recent and recent[0] <= now - self.window_seconds:
            recent.popleft()
        if len(recent) >= self.limit:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many attempts; try again later",
                headers={"Retry-After": str(self.window_seconds)},
            )
        recent.append(now)


class RedisRateLimiter:
    def __init__(self, client, limit: int = 10, window_seconds: int = 60):
        self.client = client
        self.limit = limit
        self.window_seconds = window_seconds

    def check(self, request: Request) -> None:
        client = request.client.host if request.client else "unknown"
        key = f"securedrop:rate-limit:{client}:{request.url.path}"
        try:
            count = self.client.incr(key)
            if count == 1:
                self.client.expire(key, self.window_seconds)
            retry_after = self.client.ttl(key)
        except redis.RedisError as error:
            raise RuntimeError("Redis rate limiter is unavailable") from error
        if count > self.limit:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many attempts; try again later",
                headers={"Retry-After": str(max(retry_after, 1))},
            )


def build_rate_limiter(configuration=settings):
    if configuration.rate_limit_backend == "memory":
        return InMemoryRateLimiter()
    if configuration.rate_limit_backend == "redis":
        client = redis.Redis.from_url(configuration.redis_url, decode_responses=True)
        try:
            client.ping()
        except redis.RedisError as error:
            raise RuntimeError("Redis rate limiter is unavailable") from error
        return RedisRateLimiter(client)
    raise RuntimeError(f"Unsupported rate-limit backend: {configuration.rate_limit_backend}")


_rate_limiter = None


def get_rate_limiter():
    global _rate_limiter
    if _rate_limiter is None:
        _rate_limiter = build_rate_limiter()
    return _rate_limiter
