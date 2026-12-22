from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Literal
from urllib.parse import urlparse

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_env: str = Field(default="development")
    app_name: str = Field(default="ContentPulse AI")
    app_secret_key: str = Field(default="dev-secret-change-me-in-production-32bytes")
    cors_origins: str = Field(
        default="http://localhost:3000,http://127.0.0.1:3000,http://localhost:3010,http://127.0.0.1:3010"
    )
    storage_root: Path = Field(default=Path("storage"))
    log_level: str = Field(default="INFO")

    database_mode: Literal["isolated_test", "local_development", "cloud_postgresql"] = Field(
        default="local_development"
    )
    database_url: str = Field(default="sqlite:///./contentpulse_dev.db")
    db_pool_size: int = Field(default=5, ge=1, le=50)
    db_max_overflow: int = Field(default=10, ge=0, le=100)
    redis_url: str = Field(default="")

    groq_api_key: str = Field(default="")
    openai_api_key: str = Field(default="")
    google_api_key: str = Field(default="")
    gemini_api_key: str = Field(default="")
    anthropic_api_key: str = Field(default="")
    openrouter_api_key: str = Field(default="")
    ollama_base_url: str = Field(default="http://localhost:11434")
    tavily_api_key: str = Field(default="")

    default_llm_provider: str = Field(default="groq")
    default_llm_model: str = Field(default="llama-3.3-70b-versatile")

    jwt_secret_key: str = Field(default="dev-jwt-secret-change-me-in-production-32b")
    jwt_algorithm: str = Field(default="HS256")
    access_token_expire_minutes: int = Field(default=60)

    supabase_url: str = Field(default="")
    supabase_anon_key: str = Field(default="")
    supabase_service_role_key: str = Field(default="")

    stripe_secret_key: str = Field(default="")
    stripe_webhook_secret: str = Field(default="")

    max_upload_bytes: int = Field(default=25 * 1024 * 1024)
    default_job_timeout_seconds: int = Field(default=300)

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def effective_google_api_key(self) -> str:
        return (self.google_api_key or self.gemini_api_key).strip()

    @property
    def effective_database_url(self) -> str:
        url = self.database_url.strip()
        if self.database_mode == "cloud_postgresql":
            if not url.startswith("postgres"):
                raise RuntimeError(
                    "cloud_postgresql mode requires a PostgreSQL DATABASE_URL; SQLite fallback is prohibited."
                )
            return url
        if self.database_mode == "isolated_test":
            return url or "sqlite:///:memory:"
        return url or "sqlite:///./contentpulse_dev.db"

    def validate_integrations(self) -> Dict[str, Dict[str, object]]:
        """Validate configuration presence and URL format without exposing secret values."""
        report: Dict[str, Dict[str, object]] = {}

        report["groq"] = {
            "configured": bool(self.groq_api_key.strip()),
            "valid_format": self.groq_api_key.strip().startswith("gsk_") if self.groq_api_key.strip() else False,
            "missing": [] if self.groq_api_key.strip() else ["GROQ_API_KEY"],
        }
        report["tavily"] = {
            "configured": bool(self.tavily_api_key.strip()),
            "valid_format": self.tavily_api_key.strip().startswith("tvly-") if self.tavily_api_key.strip() else False,
            "missing": [] if self.tavily_api_key.strip() else ["TAVILY_API_KEY"],
        }
        gkey = self.effective_google_api_key
        report["gemini"] = {
            "configured": bool(gkey),
            "valid_format": gkey.startswith("AIza") if gkey else False,
            "missing": [] if gkey else ["GOOGLE_API_KEY (or GEMINI_API_KEY)"],
        }

        db_parsed = urlparse(self.database_url)
        is_pg = db_parsed.scheme.startswith("postgres")
        report["postgresql"] = {
            "configured": bool(self.database_url.strip()),
            "valid_format": bool(db_parsed.scheme),
            "is_postgres": is_pg,
            "missing": [] if is_pg else ["DATABASE_URL (PostgreSQL)"],
        }

        supa_ok = bool(self.supabase_url.strip() and self.supabase_anon_key.strip())
        supa_parsed = urlparse(self.supabase_url) if self.supabase_url else None
        report["supabase_api"] = {
            "configured": supa_ok,
            "valid_format": bool(supa_parsed and supa_parsed.scheme == "https" and supa_parsed.netloc) if supa_ok else False,
            "missing": [
                k for k, v in [("SUPABASE_URL", self.supabase_url), ("SUPABASE_ANON_KEY", self.supabase_anon_key)] if not v.strip()
            ],
        }

        red_parsed = urlparse(self.redis_url) if self.redis_url else None
        report["redis"] = {
            "configured": bool(self.redis_url.strip()),
            "valid_format": bool(red_parsed and red_parsed.scheme in ("redis", "rediss") and red_parsed.netloc) if self.redis_url.strip() else False,
            "tls": bool(red_parsed and red_parsed.scheme == "rediss"),
            "missing": [] if self.redis_url.strip() else ["REDIS_URL"],
        }

        return report


@lru_cache
def get_settings() -> Settings:
    return Settings()
