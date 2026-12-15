import logging

from fastapi import HTTPException, Request, status
from redis.asyncio import Redis
from redis.exceptions import RedisError

logger = logging.getLogger(__name__)


async def hit(redis: Redis, key: str, limit: int, window_seconds: int) -> None:
    redis_key = f"rate_limit:{key}"
    try:
        async with redis.pipeline(transaction=True) as pipe:
            pipe.incr(redis_key)
            pipe.expire(redis_key, window_seconds, nx=True)
            pipe.ttl(redis_key)
            count, _, ttl = await pipe.execute()
    except RedisError:
        logger.exception("Rate limiter unavailable, allowing request for %s", key)
        return

    if count > limit:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many attempts, please try again later",
            headers={"Retry-After": str(max(ttl, 1))},
        )


async def rate_limit(request: Request, key: str, limit: int, window_seconds: int):
    await hit(request.app.state.redis, key, limit, window_seconds)
