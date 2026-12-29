import pytest
from fastapi import HTTPException
from starlette.requests import Request

from app.rate_limit import InMemoryRateLimiter, RedisRateLimiter


def request_for(path: str) -> Request:
    return Request(
        {
            "type": "http",
            "http_version": "1.1",
            "method": "POST",
            "path": path,
            "raw_path": path.encode(),
            "root_path": "",
            "scheme": "http",
            "query_string": b"",
            "headers": [],
            "client": ("127.0.0.1", 1234),
            "server": ("testserver", 80),
        }
    )


def test_rate_limiter_rejects_after_limit():
    limiter = InMemoryRateLimiter(limit=2, window_seconds=60)
    request = request_for("/auth/login")

    limiter.check(request)
    limiter.check(request)
    with pytest.raises(HTTPException) as error:
        limiter.check(request)

    assert error.value.status_code == 429


def test_redis_rate_limiter_uses_shared_counter():
    class FakeRedis:
        def __init__(self):
            self.count = 0
            self.expiry = None

        def incr(self, _key):
            self.count += 1
            return self.count

        def expire(self, _key, seconds):
            self.expiry = seconds

        def ttl(self, _key):
            return self.expiry or 0

    client = FakeRedis()
    limiter = RedisRateLimiter(client, limit=1, window_seconds=60)
    request = request_for("/auth/login")

    limiter.check(request)
    with pytest.raises(HTTPException) as error:
        limiter.check(request)

    assert error.value.status_code == 429
    assert client.expiry == 60
