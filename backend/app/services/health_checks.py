from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import httpx
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import redact_secrets
from app.services.cache import RedisCacheService
from app.services.circuit_breaker import breaker_registry


def _iso_from_ts(ts: Optional[float]) -> Optional[str]:
    if ts is None:
        return None
    return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()


def check_groq(live_generate: bool = False) -> Dict[str, Any]:
    settings = get_settings()
    breaker = breaker_registry.get("groq")
    if not settings.groq_api_key.strip():
        return {
            "service": "groq",
            "configured": False,
            "status": "not_configured",
            "latency_ms": None,
            "last_success_at": _iso_from_ts(breaker.last_success_at),
            "circuit_state": breaker.state,
            "error": "GROQ_API_KEY is not set.",
        }
    t0 = time.perf_counter()
    try:
        headers = {"Authorization": f"Bearer {settings.groq_api_key.strip()}"}
        r = httpx.get("https://api.groq.com/openai/v1/models", headers=headers, timeout=10.0)
        r.raise_for_status()
        models = [m.get("id") for m in r.json().get("data", []) if m.get("id")]
        chat_models = [
            m for m in models
            if not any(x in m.lower() for x in ("whisper", "guard", "tts", "playai", "orpheus", "safeguard"))
        ]
        if live_generate:
            chosen = (
                settings.default_llm_model
                if settings.default_llm_model in chat_models
                else ("llama-3.3-70b-versatile" if "llama-3.3-70b-versatile" in chat_models else (chat_models[0] if chat_models else "llama-3.3-70b-versatile"))
            )
            chat_r = httpx.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={**headers, "Content-Type": "application/json"},
                json={
                    "model": chosen,
                    "messages": [{"role": "user", "content": "Reply with OK"}],
                    "max_tokens": 5,
                    "temperature": 0,
                },
                timeout=15.0,
            )
            chat_r.raise_for_status()
        breaker.record_success()
        return {
            "service": "groq",
            "configured": True,
            "status": "ok",
            "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
            "last_success_at": _iso_from_ts(breaker.last_success_at),
            "circuit_state": breaker.state,
            "details": {"models_available": len(models)},
            "error": None,
        }
    except Exception as exc:
        breaker.record_failure()
        return {
            "service": "groq",
            "configured": True,
            "status": "error",
            "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
            "last_success_at": _iso_from_ts(breaker.last_success_at),
            "circuit_state": breaker.state,
            "error": redact_secrets(str(exc)),
        }


def check_tavily(live_query: bool = False) -> Dict[str, Any]:
    settings = get_settings()
    breaker = breaker_registry.get("tavily")
    if not settings.tavily_api_key.strip():
        return {
            "service": "tavily",
            "configured": False,
            "status": "not_configured",
            "latency_ms": None,
            "last_success_at": _iso_from_ts(breaker.last_success_at),
            "circuit_state": breaker.state,
            "error": "TAVILY_API_KEY is not set.",
        }
    if not live_query:
        return {
            "service": "tavily",
            "configured": True,
            "status": "configured",
            "latency_ms": None,
            "last_success_at": _iso_from_ts(breaker.last_success_at),
            "circuit_state": breaker.state,
            "error": None,
        }
    t0 = time.perf_counter()
    try:
        r = httpx.post(
            "https://api.tavily.com/search",
            json={"api_key": settings.tavily_api_key.strip(), "query": "Python FastAPI", "max_results": 1},
            timeout=15.0,
        )
        r.raise_for_status()
        results = r.json().get("results", [])
        breaker.record_success()
        return {
            "service": "tavily",
            "configured": True,
            "status": "ok",
            "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
            "last_success_at": _iso_from_ts(breaker.last_success_at),
            "circuit_state": breaker.state,
            "details": {"results_returned": len(results)},
            "error": None,
        }
    except Exception as exc:
        breaker.record_failure()
        return {
            "service": "tavily",
            "configured": True,
            "status": "error",
            "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
            "last_success_at": _iso_from_ts(breaker.last_success_at),
            "circuit_state": breaker.state,
            "error": redact_secrets(str(exc)),
        }


def check_gemini() -> Dict[str, Any]:
    settings = get_settings()
    breaker = breaker_registry.get("gemini")
    key = settings.effective_google_api_key
    if not key:
        return {
            "service": "gemini",
            "configured": False,
            "status": "not_configured",
            "latency_ms": None,
            "last_success_at": _iso_from_ts(breaker.last_success_at),
            "circuit_state": breaker.state,
            "error": "GOOGLE_API_KEY is not set.",
        }
    t0 = time.perf_counter()
    try:
        from google import genai

        client = genai.Client(api_key=key)
        models = [m.name for m in client.models.list()]
        has_image_model = any("gemini-2.5-flash-image" in m or "imagen" in m for m in models)
        breaker.record_success()
        return {
            "service": "gemini",
            "configured": True,
            "status": "ok",
            "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
            "last_success_at": _iso_from_ts(breaker.last_success_at),
            "circuit_state": breaker.state,
            "details": {"models_count": len(models), "image_model_available": has_image_model},
            "error": None,
        }
    except Exception as exc:
        breaker.record_failure()
        return {
            "service": "gemini",
            "configured": True,
            "status": "error",
            "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
            "last_success_at": _iso_from_ts(breaker.last_success_at),
            "circuit_state": breaker.state,
            "error": redact_secrets(str(exc)),
        }


def check_postgresql(db: Session) -> Dict[str, Any]:
    breaker = breaker_registry.get("postgresql")
    t0 = time.perf_counter()
    try:
        db.execute(text("SELECT 1"))
        dialect = db.bind.dialect.name if db.bind else "unknown"
        breaker.record_success()
        return {
            "service": "postgresql",
            "configured": True,
            "status": "ok",
            "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
            "last_success_at": _iso_from_ts(breaker.last_success_at),
            "circuit_state": breaker.state,
            "details": {"dialect": dialect},
            "error": None,
        }
    except Exception as exc:
        breaker.record_failure()
        return {
            "service": "postgresql",
            "configured": True,
            "status": "error",
            "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
            "last_success_at": _iso_from_ts(breaker.last_success_at),
            "circuit_state": breaker.state,
            "error": redact_secrets(str(exc)),
        }


def check_supabase_api() -> Dict[str, Any]:
    settings = get_settings()
    breaker = breaker_registry.get("supabase_api")
    if not settings.supabase_url.strip() or not settings.supabase_anon_key.strip():
        return {
            "service": "supabase_api",
            "configured": False,
            "status": "not_configured",
            "latency_ms": None,
            "last_success_at": _iso_from_ts(breaker.last_success_at),
            "circuit_state": breaker.state,
            "error": "SUPABASE_URL or SUPABASE_ANON_KEY is not set.",
        }
    t0 = time.perf_counter()
    try:
        url = f"{settings.supabase_url.rstrip('/')}/auth/v1/health"
        r = httpx.get(url, headers={"apikey": settings.supabase_anon_key.strip()}, timeout=10.0)
        r.raise_for_status()
        breaker.record_success()
        return {
            "service": "supabase_api",
            "configured": True,
            "status": "ok",
            "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
            "last_success_at": _iso_from_ts(breaker.last_success_at),
            "circuit_state": breaker.state,
            "error": None,
        }
    except Exception as exc:
        breaker.record_failure()
        return {
            "service": "supabase_api",
            "configured": True,
            "status": "error",
            "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
            "last_success_at": _iso_from_ts(breaker.last_success_at),
            "circuit_state": breaker.state,
            "error": redact_secrets(str(exc)),
        }


def check_redis() -> Dict[str, Any]:
    breaker = breaker_registry.get("redis")
    cache = RedisCacheService()
    if not cache.is_configured():
        return {
            "service": "redis",
            "configured": False,
            "status": "not_configured",
            "latency_ms": None,
            "last_success_at": _iso_from_ts(breaker.last_success_at),
            "circuit_state": breaker.state,
            "error": "REDIS_URL is not set.",
        }
    t0 = time.perf_counter()
    try:
        ok = cache.ping()
        breaker.record_success()
        return {
            "service": "redis",
            "configured": True,
            "status": "ok" if ok else "error",
            "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
            "last_success_at": _iso_from_ts(breaker.last_success_at),
            "circuit_state": breaker.state,
            "error": None if ok else "PING returned false",
        }
    except Exception as exc:
        breaker.record_failure()
        return {
            "service": "redis",
            "configured": True,
            "status": "error",
            "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
            "last_success_at": _iso_from_ts(breaker.last_success_at),
            "circuit_state": breaker.state,
            "error": redact_secrets(str(exc)),
        }


def collect_all_provider_statuses(db: Session, live_probe: bool = False) -> List[Dict[str, Any]]:
    return [
        check_groq(live_generate=live_probe),
        check_tavily(live_query=live_probe),
        check_gemini(),
        check_postgresql(db),
        check_supabase_api(),
        check_redis(),
        {
            "service": "background_worker",
            "configured": True,
            "status": "ok",
            "latency_ms": 0.0,
            "details": {"mode": "fastapi_background_tasks_with_db_state"},
            "error": None,
        },
    ]
