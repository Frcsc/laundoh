import asyncio
import uuid

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import ValidationError
from redis.asyncio import Redis

from app.core.rate_limit import hit
from app.core.settings import settings
from app.main import app
from app.schemas.user import LoginSchema, UserSchema


def test_register_rejects_short_password():
    with pytest.raises(ValidationError):
        UserSchema(email="a@b.com", password="short")


def test_register_keeps_password_whitespace():
    assert UserSchema(email="a@b.com", password="  secret pw  ").password == (
        "  secret pw  "
    )


def test_register_rejects_non_string_password():
    with pytest.raises(ValidationError):
        UserSchema(email="a@b.com", password=12345678)


def test_login_accepts_existing_short_password():
    assert LoginSchema(email="a@b.com", password="abc").password == "abc"


async def _hit_until_blocked(redis_url, limit):
    redis = Redis.from_url(redis_url)
    key = f"test:{uuid.uuid4()}"
    try:
        for _ in range(limit):
            await hit(redis, key, limit, 10)
        with pytest.raises(HTTPException) as exc:
            await hit(redis, key, limit, 10)
        return exc.value
    finally:
        await redis.aclose()


def test_rate_limit_blocks_after_limit():
    exc = asyncio.run(_hit_until_blocked(settings.REDIS_URL, 3))

    assert exc.status_code == 429
    assert int(exc.headers["Retry-After"]) > 0


def test_rate_limit_allows_requests_when_redis_is_down():
    async def run():
        redis = Redis.from_url("redis://localhost:1/0")
        try:
            for _ in range(5):
                await hit(redis, "test:down", 1, 10)
        finally:
            await redis.aclose()

    asyncio.run(run())


def test_cors_rejects_unknown_origin():
    response = TestClient(app).options(
        "/user/token",
        headers={
            "Origin": "https://evil.example",
            "Access-Control-Request-Method": "POST",
        },
    )

    assert "access-control-allow-origin" not in response.headers


@pytest.mark.parametrize("schema", [UserSchema, LoginSchema])
def test_email_is_lowercased(schema):
    assert schema(email="Alice@Example.COM", password="longenough").email == (
        "alice@example.com"
    )


@pytest.mark.parametrize("body", [5, "abc", [1, 2], None])
def test_non_object_body_is_rejected_with_422(body):
    response = TestClient(app).post("/user/token", json=body)

    assert response.status_code == 422
