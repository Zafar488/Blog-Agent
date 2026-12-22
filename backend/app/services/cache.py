from __future__ import annotations

from typing import Optional

from app.core.config import get_settings


class RedisCacheService:
    """Pooled Redis client supporting TLS (rediss://) and graceful recovery."""

    def __init__(self, redis_url: Optional[str] = None) -> None:
        self.redis_url = (redis_url if redis_url is not None else get_settings().redis_url).strip()
        self._client = None

    def is_configured(self) -> bool:
        return bool(self.redis_url)

    def _get_client(self):
        if not self.redis_url:
            raise RuntimeError("REDIS_URL is not configured.")
        if self._client is None:
            import redis

            pool = redis.ConnectionPool.from_url(
                self.redis_url,
                decode_responses=True,
                socket_connect_timeout=5.0,
                socket_timeout=5.0,
                retry_on_timeout=True,
                max_connections=20,
            )
            self._client = redis.Redis(connection_pool=pool)
        return self._client

    def ping(self) -> bool:
        return bool(self._get_client().ping())

    def set_value(self, key: str, value: str, ttl_seconds: int = 60) -> bool:
        return bool(self._get_client().set(name=key, value=value, ex=ttl_seconds))

    def get_value(self, key: str) -> Optional[str]:
        return self._get_client().get(name=key)

    def delete_key(self, key: str) -> int:
        return int(self._get_client().delete(key))

    def ttl(self, key: str) -> int:
        return int(self._get_client().ttl(key))
