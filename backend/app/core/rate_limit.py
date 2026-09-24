import logging
from functools import cache

import redis

from app.core.config import get_settings
from app.core.errors import AppError

logger = logging.getLogger(__name__)

WINDOW_SECONDS = 60


class RateLimitedError(AppError):
    status_code = 429
    code = "rate_limited"


@cache
def _client() -> redis.Redis:
    return redis.Redis.from_url(
        get_settings().redis_url, socket_connect_timeout=1, socket_timeout=1
    )


def check_login_rate(audience: str, email: str) -> None:
    """Design §11: at most N login attempts per minute per email (fixed window).

    Fails open if Redis is unreachable: locking every doctor out because the cache is down
    is worse than briefly losing brute-force protection. The failure is logged.
    """
    key = f"rl:login:{audience}:{email}"
    try:
        client = _client()
        attempts = client.incr(key)
        if attempts == 1:
            client.expire(key, WINDOW_SECONDS)
    except redis.RedisError:
        logger.warning("login_rate_limit_unavailable", extra={"audience": audience})
        return
    if attempts > get_settings().login_attempts_per_minute:
        raise RateLimitedError("Too many login attempts. Try again in a minute.")


def check_ai_rate(audience: str, user_id: str, limit: int) -> None:
    """Bound paid medical-AI calls. Fail closed if the counter is unavailable."""
    key = f"rl:ai:{audience}:{user_id}"
    try:
        client = _client()
        attempts = client.incr(key)
        if attempts == 1:
            client.expire(key, WINDOW_SECONDS)
    except redis.RedisError as exc:
        logger.warning("ai_rate_limit_unavailable", extra={"audience": audience})
        raise AppError(
            "AI xizmati vaqtincha ishlamayapti.", code="ai_unavailable", status_code=503
        ) from exc
    if attempts > limit:
        raise RateLimitedError(
            "AI soʻrovlari chegarasiga yetdingiz. Bir daqiqadan keyin urinib koʻring."
        )
