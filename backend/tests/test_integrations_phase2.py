from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import app.database.session as db_session
from app.core.config import Settings, get_settings
from app.main import create_app
from app.services.cache import RedisCacheService
from app.services.circuit_breaker import CircuitBreaker


def test_settings_validate_integrations_flags_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    s = Settings(
        groq_api_key="",
        tavily_api_key="",
        google_api_key="",
        gemini_api_key="",
        database_url="sqlite:///./local.db",
        supabase_url="",
        supabase_anon_key="",
        redis_url="",
    )
    rep = s.validate_integrations()
    assert rep["groq"]["configured"] is False
    assert rep["tavily"]["configured"] is False
    assert rep["gemini"]["configured"] is False
    assert rep["postgresql"]["is_postgres"] is False
    assert rep["supabase_api"]["configured"] is False
    assert rep["redis"]["configured"] is False


def test_normalize_postgres_url_adds_supabase_ssl_and_psycopg() -> None:
    url = db_session.normalize_postgres_url("postgres://user:pass@db.xyz.supabase.co:5432/postgres")
    assert url.startswith("postgresql+psycopg://")
    assert "sslmode=require" in url
    assert "connect_timeout=10" in url


def test_circuit_breaker_lifecycle() -> None:
    cb = CircuitBreaker("test", failure_threshold=2, recovery_seconds=0.01)
    assert cb.state == "closed"
    cb.record_failure()
    assert cb.state == "closed"
    cb.record_failure()
    assert cb.state == "open"
    import time
    time.sleep(0.02)
    assert cb.state == "half_open"
    cb.record_success()
    assert cb.state == "closed"


def test_redis_unconfigured_raises_clear_error() -> None:
    cache = RedisCacheService(redis_url="")
    assert cache.is_configured() is False
    with pytest.raises(RuntimeError, match="REDIS_URL is not configured"):
        cache.ping()


def test_protected_system_providers_endpoint(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    db_path = tmp_path / "sys_test.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_path}")
    monkeypatch.setenv("STORAGE_ROOT", str(tmp_path / "storage"))
    monkeypatch.setenv("GROQ_API_KEY", "")
    monkeypatch.setenv("TAVILY_API_KEY", "")
    monkeypatch.setenv("GOOGLE_API_KEY", "")
    monkeypatch.setenv("REDIS_URL", "")
    get_settings.cache_clear()
    db_session._engine = None
    db_session._SessionLocal = None

    app = create_app()
    with TestClient(app) as client:
        # Unauthenticated must be rejected
        assert client.get("/api/v1/system/providers").status_code == 401

        reg = client.post(
            "/api/v1/auth/register",
            json={"email": "diag@example.com", "password": "Password123!", "workspace_name": "Diag WS"},
        )
        token = reg.json()["access_token"]
        resp = client.get("/api/v1/system/providers", headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 200
        services = {p["service"]: p for p in resp.json()["providers"]}
        assert set(services.keys()) == {
            "groq",
            "tavily",
            "gemini",
            "postgresql",
            "supabase_api",
            "redis",
            "background_worker",
        }
        assert services["postgresql"]["status"] == "ok"
        assert services["background_worker"]["status"] == "ok"
