from __future__ import annotations

import json
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from pydantic import BaseModel  # noqa: E402
from sqlalchemy import inspect, text  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.core.logging import redact_secrets  # noqa: E402
from app.database.session import build_engine  # noqa: E402
from app.providers.router import ProviderRegistry  # noqa: E402
from app.services.cache import RedisCacheService  # noqa: E402
from app.services.health_checks import (  # noqa: E402
    check_gemini,
    check_groq,
    check_supabase_api,
    check_tavily,
)


class PingSchema(BaseModel):
    status: str


def main() -> int:
    get_settings.cache_clear()
    settings = get_settings()
    results = {}

    # 1. Groq (auth + models + minimal text + structured output)
    groq_res = check_groq(live_generate=True)
    if groq_res["status"] == "ok":
        try:
            import httpx as _httpx
            m_resp = _httpx.get(
                "https://api.groq.com/openai/v1/models",
                headers={"Authorization": f"Bearer {settings.groq_api_key.strip()}"},
                timeout=10.0,
            )
            avail = [
                m["id"] for m in m_resp.json().get("data", [])
                if "whisper" not in m["id"].lower() and "guard" not in m["id"].lower()
            ]
            chosen = settings.default_llm_model if settings.default_llm_model in avail else (avail[0] if avail else settings.default_llm_model)
            reg = ProviderRegistry()
            prov = reg.get("groq")
            t0 = time.perf_counter()
            parsed, _ = prov.generate_structured(
                [{"role": "user", "content": 'Return JSON {"status": "ok"}'}],
                schema=PingSchema,
                model=chosen,
            )
            groq_res["structured_output"] = parsed.status
            groq_res["structured_model"] = chosen
            groq_res["structured_latency_ms"] = round((time.perf_counter() - t0) * 1000, 1)
        except Exception as exc:
            groq_res["structured_output_error"] = redact_secrets(str(exc))
    results["groq"] = groq_res

    # 2. Tavily (auth + minimal 1-result query)
    results["tavily"] = check_tavily(live_query=True)

    # 3. Gemini (auth + model discovery + image model check, no paid image gen)
    results["gemini"] = check_gemini()

    # 4. Supabase PostgreSQL (SELECT 1 + schema inspection) + Supabase API
    pg_res = {"service": "postgresql", "configured": False, "status": "not_configured", "error": None}
    if settings.database_url.startswith("postgres"):
        t0 = time.perf_counter()
        try:
            engine = build_engine(settings.database_url)
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
                schemas = inspect(conn).get_schema_names()
            pg_res = {
                "service": "postgresql",
                "configured": True,
                "status": "ok",
                "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
                "schemas": schemas,
                "error": None,
            }
        except Exception as exc:
            pg_res = {
                "service": "postgresql",
                "configured": True,
                "status": "error",
                "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
                "error": redact_secrets(str(exc)),
            }
    else:
        pg_res["error"] = "DATABASE_URL is not configured for PostgreSQL."
    results["postgresql"] = pg_res
    results["supabase_api"] = check_supabase_api()

    # 5. Redis (PING + isolated SET/GET/TTL/DELETE)
    cache = RedisCacheService()
    if not cache.is_configured():
        results["redis"] = {"service": "redis", "configured": False, "status": "not_configured", "error": "REDIS_URL is not set."}
    else:
        t0 = time.perf_counter()
        test_key = f"contentpulse:healthcheck:{uuid.uuid4().hex}"
        try:
            ping_ok = cache.ping()
            cache.set_value(test_key, "ok", ttl_seconds=30)
            val = cache.get_value(test_key)
            ttl_val = cache.ttl(test_key)
            deleted = cache.delete_key(test_key)
            results["redis"] = {
                "service": "redis",
                "configured": True,
                "status": "ok" if (ping_ok and val == "ok" and ttl_val > 0 and deleted == 1) else "error",
                "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
                "ttl_remaining": ttl_val,
                "error": None,
            }
        except Exception as exc:
            results["redis"] = {
                "service": "redis",
                "configured": True,
                "status": "error",
                "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
                "error": redact_secrets(str(exc)),
            }

    print(json.dumps(results, indent=2))
    all_ok = all(v.get("status") == "ok" for v in results.values())
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
