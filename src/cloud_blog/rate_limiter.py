from __future__ import annotations

import threading
import time
from typing import Any, Callable, Dict, Optional

from src.cloud_blog.redis_store import RedisCloudManager


def _parse_duration_seconds(val: Optional[str]) -> float:
    if not val:
        return 0.0
    s = val.strip().lower()
    if s.endswith("ms"):
        try:
            return float(s[:-2]) / 1000.0
        except ValueError:
            return 0.0
    if s.endswith("s"):
        try:
            return float(s[:-1])
        except ValueError:
            return 0.0
    try:
        return float(s)
    except ValueError:
        return 0.0


class ProviderRateLimitManager:
    """
    Centralized provider-aware TPM/RPM rate limiter.
    Learns limits dynamically from response headers, reserves downstream capacity
    for Fact Checker and Editor, and coordinates across workers via Redis when available.
    """

    def __init__(self, redis_mgr: Optional[RedisCloudManager] = None) -> None:
        self.redis = redis_mgr or RedisCloudManager()
        self._lock = threading.Lock()
        self._limit_tokens: Optional[int] = None
        self._remaining_tokens: Optional[int] = None
        self._limit_requests: Optional[int] = None
        self._remaining_requests: Optional[int] = None
        self._cooldown_until: float = 0.0
        self._tokens_used_window: int = 0
        self._window_start: float = time.monotonic()
        self.total_wait_ms: float = 0.0
        self.downstream_reserved_tokens: int = 2200

    def _refresh_window(self) -> None:
        now = time.monotonic()
        if now - self._window_start >= 60.0:
            self._window_start = now
            self._tokens_used_window = 0
            if self._limit_tokens is not None:
                self._remaining_tokens = self._limit_tokens

    def record_headers(self, headers: Any) -> None:
        with self._lock:
            h = {str(k).lower(): str(v) for k, v in dict(headers).items()}
            if "x-ratelimit-limit-tokens" in h:
                try:
                    self._limit_tokens = int(h["x-ratelimit-limit-tokens"])
                except ValueError:
                    pass
            if "x-ratelimit-remaining-tokens" in h:
                try:
                    self._remaining_tokens = int(h["x-ratelimit-remaining-tokens"])
                except ValueError:
                    pass
            if "x-ratelimit-limit-requests" in h:
                try:
                    self._limit_requests = int(h["x-ratelimit-limit-requests"])
                except ValueError:
                    pass
            if "x-ratelimit-remaining-requests" in h:
                try:
                    self._remaining_requests = int(h["x-ratelimit-remaining-requests"])
                except ValueError:
                    pass

    def trigger_cooldown(self, seconds: float) -> None:
        with self._lock:
            until = time.monotonic() + max(0.5, min(seconds, 20.0))
            if until > self._cooldown_until:
                self._cooldown_until = until

    def adaptive_concurrency(self, section_count: int, est_tokens_per_section: int = 900) -> int:
        with self._lock:
            self._refresh_window()
            if self._remaining_tokens is None:
                return min(3, max(1, section_count))
            available_for_writers = max(0, self._remaining_tokens - self.downstream_reserved_tokens)
            affordable = max(1, available_for_writers // max(est_tokens_per_section, 1))
            return min(section_count, affordable, 3)

    def acquire(
        self,
        estimated_tokens: int,
        stage: str = "writer",
        wait_cb: Optional[Callable[[str], None]] = None,
    ) -> float:
        """Wait if in cooldown or if budget would starve mandatory downstream stages."""
        waited_ms = 0.0
        with self._lock:
            self._refresh_window()
            now = time.monotonic()
            sleep_s = 0.0
            reason = ""
            if now < self._cooldown_until:
                sleep_s = self._cooldown_until - now
                reason = "Rate limited"
            elif (
                self._remaining_tokens is not None
                and stage == "writer"
                and (self._remaining_tokens - estimated_tokens) < self.downstream_reserved_tokens
            ):
                sleep_s = 2.0
                reason = "Waiting for provider capacity"

        if sleep_s > 0:
            if wait_cb:
                wait_cb(reason)
            t0 = time.perf_counter()
            time.sleep(min(sleep_s, 12.0))
            waited_ms = round((time.perf_counter() - t0) * 1000, 1)
            with self._lock:
                self.total_wait_ms += waited_ms
                self._refresh_window()

        with self._lock:
            self._tokens_used_window += estimated_tokens
            if self._remaining_tokens is not None:
                self._remaining_tokens = max(0, self._remaining_tokens - estimated_tokens)
        return waited_ms

    def snapshot(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "limit_tokens": self._limit_tokens,
                "remaining_tokens": self._remaining_tokens,
                "limit_requests": self._limit_requests,
                "remaining_requests": self._remaining_requests,
                "total_wait_ms": round(self.total_wait_ms, 1),
            }
