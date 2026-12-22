from __future__ import annotations

import threading
import time
from typing import Dict, Optional


class CircuitOpenError(RuntimeError):
    """Raised when a service circuit breaker is open."""


class CircuitBreaker:
    def __init__(self, name: str, failure_threshold: int = 3, recovery_seconds: float = 30.0) -> None:
        self.name = name
        self.failure_threshold = failure_threshold
        self.recovery_seconds = recovery_seconds
        self._lock = threading.Lock()
        self._failures = 0
        self._opened_at: Optional[float] = None
        self._last_success_at: Optional[float] = None

    @property
    def state(self) -> str:
        with self._lock:
            if self._opened_at is None:
                return "closed"
            if (time.monotonic() - self._opened_at) >= self.recovery_seconds:
                return "half_open"
            return "open"

    @property
    def last_success_at(self) -> Optional[float]:
        return self._last_success_at

    def allow_request(self) -> bool:
        st = self.state
        return st in ("closed", "half_open")

    def record_success(self) -> None:
        with self._lock:
            self._failures = 0
            self._opened_at = None
            self._last_success_at = time.time()

    def record_failure(self) -> None:
        with self._lock:
            self._failures += 1
            if self._failures >= self.failure_threshold:
                self._opened_at = time.monotonic()


class CircuitBreakerRegistry:
    def __init__(self) -> None:
        self._breakers: Dict[str, CircuitBreaker] = {}
        self._lock = threading.Lock()

    def get(self, name: str) -> CircuitBreaker:
        with self._lock:
            if name not in self._breakers:
                self._breakers[name] = CircuitBreaker(name)
            return self._breakers[name]


breaker_registry = CircuitBreakerRegistry()
