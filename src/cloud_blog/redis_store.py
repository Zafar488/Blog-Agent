from __future__ import annotations

import hashlib
import json
import time
from typing import Any, Dict, Optional

from src.cloud_blog.config import get_cloud_settings


class RedisCloudManager:
    """
    Redis Cloud manager for research caching, LLM caching, job progress,
    rate limiting, distributed locking, and hit/miss telemetry.
    Degrades gracefully if Redis is unconfigured or temporarily unreachable.
    """

    def __init__(self, redis_url: Optional[str] = None) -> None:
        self.redis_url = (redis_url if redis_url is not None else get_cloud_settings().redis_url).strip()
        self._client = None
        self.hits = 0
        self.misses = 0
        self.last_error: Optional[str] = None

    def is_configured(self) -> bool:
        return bool(self.redis_url)

    def _get_client(self):
        if not self.redis_url:
            return None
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

    def ping(self) -> tuple[bool, Optional[float]]:
        t0 = time.perf_counter()
        try:
            c = self._get_client()
            if c is None:
                return False, None
            ok = bool(c.ping())
            self.last_error = None
            return ok, round((time.perf_counter() - t0) * 1000, 1)
        except Exception as exc:
            self.last_error = str(exc)
            return False, round((time.perf_counter() - t0) * 1000, 1)

    def _hash_key(self, namespace: str, raw: str) -> str:
        digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]
        return f"cb:{namespace}:{digest}"

    def get_json(self, namespace: str, key_material: str) -> Optional[Any]:
        key = self._hash_key(namespace, key_material)
        try:
            c = self._get_client()
            if c is None:
                self.misses += 1
                return None
            val = c.get(key)
            if val is None:
                self.misses += 1
                return None
            self.hits += 1
            return json.loads(val)
        except Exception as exc:
            self.misses += 1
            self.last_error = str(exc)
            return None

    def set_json(self, namespace: str, key_material: str, value: Any, ttl_seconds: int = 3600) -> bool:
        key = self._hash_key(namespace, key_material)
        try:
            c = self._get_client()
            if c is None:
                return False
            c.set(name=key, value=json.dumps(value, default=str), ex=ttl_seconds)
            return True
        except Exception as exc:
            self.last_error = str(exc)
            return False

    def invalidate(self, namespace: str, key_material: str) -> bool:
        key = self._hash_key(namespace, key_material)
        try:
            c = self._get_client()
            if c is None:
                return False
            c.delete(key)
            return True
        except Exception as exc:
            self.last_error = str(exc)
            return False

    def check_rate_limit(self, user_id: str, limit_per_minute: int = 10) -> bool:
        """Return True if allowed, False if rate limit exceeded. Fails open if Redis is down."""
        try:
            c = self._get_client()
            if c is None:
                return True
            bucket = int(time.time() // 60)
            key = f"cb:rl:{user_id}:{bucket}"
            count = c.incr(key)
            if count == 1:
                c.expire(key, 65)
            return int(count) <= limit_per_minute
        except Exception as exc:
            self.last_error = str(exc)
            return True

    def acquire_lock(self, lock_name: str, ttl_seconds: int = 120) -> bool:
        try:
            c = self._get_client()
            if c is None:
                return True
            return bool(c.set(f"cb:lock:{lock_name}", "1", nx=True, ex=ttl_seconds))
        except Exception as exc:
            self.last_error = str(exc)
            return True

    def release_lock(self, lock_name: str) -> None:
        try:
            c = self._get_client()
            if c is not None:
                c.delete(f"cb:lock:{lock_name}")
        except Exception:
            pass

    def set_job_progress(self, job_id: str, payload: Dict[str, Any]) -> None:
        self.set_json("job_progress", job_id, payload, ttl_seconds=86400)

    def get_job_progress(self, job_id: str) -> Optional[Dict[str, Any]]:
        return self.get_json("job_progress", job_id)

    def stats(self) -> Dict[str, Any]:
        total = self.hits + self.misses
        return {
            "configured": self.is_configured(),
            "hits": self.hits,
            "misses": self.misses,
            "hit_ratio": round(self.hits / total, 3) if total else 0.0,
            "last_error": self.last_error,
        }
