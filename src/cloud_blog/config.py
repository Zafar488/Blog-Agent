from __future__ import annotations

import os
import re
from functools import lru_cache
from pathlib import Path
from typing import Dict

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

_SECRET_PATTERNS = [
    re.compile(r"(gsk_[A-Za-z0-9_-]{8,})"),
    re.compile(r"(tvly-[A-Za-z0-9_-]{8,})"),
    re.compile(r"(AIza[A-Za-z0-9_-]{8,})"),
    re.compile(r"(eyJ[A-Za-z0-9_.-]{12,})"),
    re.compile(r"(://[^:\s]+:)([^@\s]+)(@)"),
]


def redact_secrets(text: str) -> str:
    out = text
    for pat in _SECRET_PATTERNS:
        if pat.groups == 3:
            out = pat.sub(r"\1[REDACTED]\3", out)
        else:
            out = pat.sub("[REDACTED]", out)
    return out


class CloudBlogSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "Cloud-Based Multi-Agent AI Blogging System"
    app_env: str = Field(default="development")
    app_auth_passcode: str = Field(default="cloudblog-demo-2026")
    storage_root: Path = Field(default=Path("storage"))

    groq_api_key: str = Field(default="")
    tavily_api_key: str = Field(default="")
    google_api_key: str = Field(default="")
    gemini_api_key: str = Field(default="")
    default_groq_model: str = Field(default="llama-3.3-70b-versatile")

    database_url: str = Field(default="sqlite:///./cloud_blog_local.db")
    supabase_url: str = Field(default="")
    supabase_anon_key: str = Field(default="")
    supabase_service_role_key: str = Field(default="")
    supabase_storage_bucket: str = Field(default="blog-assets")

    redis_url: str = Field(default="")

    request_timeout_seconds: float = Field(default=30.0)
    max_retries: int = Field(default=2)
    rate_limit_per_minute: int = Field(default=10)
    default_token_budget: int = Field(default=30000)

    @property
    def effective_google_key(self) -> str:
        return (self.google_api_key or self.gemini_api_key).strip()

    def status_summary(self) -> Dict[str, bool]:
        return {
            "groq": bool(self.groq_api_key.strip()),
            "tavily": bool(self.tavily_api_key.strip()),
            "gemini": bool(self.effective_google_key),
            "postgresql": self.database_url.strip().startswith("postgres"),
            "supabase_storage": bool(self.supabase_url.strip() and self.supabase_service_role_key.strip()),
            "redis": bool(self.redis_url.strip()),
        }


@lru_cache
def get_cloud_settings() -> CloudBlogSettings:
    return CloudBlogSettings()
