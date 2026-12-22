from __future__ import annotations

import socket
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

import httpx
from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    create_engine,
    event,
    func,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from src.cloud_blog.config import get_cloud_settings, redact_secrets


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _uuid() -> str:
    return str(uuid.uuid4())


class CBBase(DeclarativeBase):
    pass


class CBUser(CBBase):
    __tablename__ = "cb_users"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    username: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(320), unique=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, nullable=False)


class CBArticle(CBBase):
    __tablename__ = "cb_articles"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("cb_users.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    slug: Mapped[str] = mapped_column(String(250), nullable=False, index=True)
    topic: Mapped[str] = mapped_column(Text, nullable=False)
    mode: Mapped[str] = mapped_column(String(32), default="standard", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="completed", nullable=False)
    markdown_content: Mapped[str] = mapped_column(Text, default="", nullable=False)
    quality_score: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    word_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, onupdate=_utc_now, nullable=False)


class CBArticleVersion(CBBase):
    __tablename__ = "cb_article_versions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    article_id: Mapped[str] = mapped_column(String(36), ForeignKey("cb_articles.id", ondelete="CASCADE"), nullable=False, index=True)
    version_num: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    markdown_content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, nullable=False)


class CBGenerationJob(CBBase):
    __tablename__ = "cb_generation_jobs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("cb_users.id", ondelete="CASCADE"), nullable=False, index=True)
    article_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("cb_articles.id", ondelete="SET NULL"), nullable=True)
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    mode: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="running", nullable=False)
    total_duration_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    total_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    estimated_cost_usd: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class CBAgentExecution(CBBase):
    __tablename__ = "cb_agent_executions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    job_id: Mapped[str] = mapped_column(String(36), ForeignKey("cb_generation_jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    agent_name: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    duration_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    tokens_used: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    retries: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class CBResearchSource(CBBase):
    __tablename__ = "cb_research_sources"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    article_id: Mapped[str] = mapped_column(String(36), ForeignKey("cb_articles.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    url: Mapped[str] = mapped_column(String(2048), nullable=False)
    published_at: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    snippet: Mapped[str] = mapped_column(Text, default="", nullable=False)
    reliability_score: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)


class CBFactualClaim(CBBase):
    __tablename__ = "cb_factual_claims"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    article_id: Mapped[str] = mapped_column(String(36), ForeignKey("cb_articles.id", ondelete="CASCADE"), nullable=False, index=True)
    claim_text: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    evidence_url: Mapped[Optional[str]] = mapped_column(String(2048), nullable=True)
    explanation: Mapped[str] = mapped_column(Text, default="", nullable=False)


class CBGeneratedImage(CBBase):
    __tablename__ = "cb_generated_images"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    article_id: Mapped[str] = mapped_column(String(36), ForeignKey("cb_articles.id", ondelete="CASCADE"), nullable=False, index=True)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    cloud_url: Mapped[Optional[str]] = mapped_column(String(2048), nullable=True)
    alt_text: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    caption: Mapped[str] = mapped_column(String(500), default="", nullable=False)


class CBQualityReport(CBBase):
    __tablename__ = "cb_quality_reports"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    article_id: Mapped[str] = mapped_column(String(36), ForeignKey("cb_articles.id", ondelete="CASCADE"), nullable=False, index=True)
    total_score: Mapped[int] = mapped_column(Integer, nullable=False)
    breakdown_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, nullable=False)


class CBTokenUsage(CBBase):
    __tablename__ = "cb_token_usage"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    job_id: Mapped[str] = mapped_column(String(36), ForeignKey("cb_generation_jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    provider: Mapped[str] = mapped_column(String(64), nullable=False)
    model: Mapped[str] = mapped_column(String(128), nullable=False)
    input_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    cost_usd: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)


class CBSystemLog(CBBase):
    __tablename__ = "cb_system_logs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    level: Mapped[str] = mapped_column(String(16), nullable=False)
    component: Mapped[str] = mapped_column(String(64), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, nullable=False)


def normalize_db_url(raw_url: str) -> str:
    url = raw_url.strip()
    if url.startswith("postgres://"):
        url = "postgresql+psycopg://" + url[len("postgres://") :]
    elif url.startswith("postgresql://") and "+psycopg" not in url:
        url = "postgresql+psycopg://" + url[len("postgresql://") :]
    parsed = urlparse(url)
    if not parsed.scheme.startswith("postgresql"):
        return url
    qs = dict(parse_qsl(parsed.query))
    if parsed.hostname and "supabase." in parsed.hostname and "sslmode" not in qs:
        qs["sslmode"] = "require"
    if "connect_timeout" not in qs:
        qs["connect_timeout"] = "10"
    if parsed.hostname and "hostaddr" not in qs:
        try:
            infos = socket.getaddrinfo(parsed.hostname, parsed.port or 5432, family=socket.AF_INET, type=socket.SOCK_STREAM)
            if infos:
                qs["hostaddr"] = infos[0][4][0]
        except OSError:
            pass
    return urlunparse(parsed._replace(query=urlencode(qs)))


class SupabaseCloudStore:
    """Manages Supabase PostgreSQL persistence and Supabase Storage asset uploads."""

    def __init__(self, database_url: Optional[str] = None) -> None:
        settings = get_cloud_settings()
        self.db_url = normalize_db_url(database_url or settings.database_url)
        self.supabase_url = settings.supabase_url.rstrip("/")
        self.service_key = settings.supabase_service_role_key.strip()
        self.bucket = settings.supabase_storage_bucket

        is_sqlite = self.db_url.startswith("sqlite")
        kwargs: Dict[str, Any] = {"pool_pre_ping": True}
        if is_sqlite:
            kwargs["connect_args"] = {"check_same_thread": False}
        else:
            kwargs["pool_size"] = 5
            kwargs["max_overflow"] = 10
            kwargs["pool_recycle"] = 1800

        self.engine = create_engine(self.db_url, **kwargs)
        self.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=self.engine)
        CBBase.metadata.create_all(bind=self.engine)

    def ping_db(self) -> tuple[bool, Optional[float], Optional[str]]:
        t0 = time.perf_counter()
        try:
            with self.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return True, round((time.perf_counter() - t0) * 1000, 1), None
        except Exception as exc:
            return False, round((time.perf_counter() - t0) * 1000, 1), redact_secrets(str(exc))

    def get_or_create_user(self, username: str, email: Optional[str] = None) -> CBUser:
        with self.SessionLocal() as db:
            user = db.query(CBUser).filter(CBUser.username == username).first()
            if user:
                return user
            user = CBUser(username=username, email=email or f"{username}@local.edu")
            db.add(user)
            db.commit()
            db.refresh(user)
            return user

    def upload_image_to_supabase(self, object_path: str, data: bytes, content_type: str = "image/png") -> Optional[str]:
        """Upload asset to Supabase Storage if configured; return signed/public URL or None."""
        if not self.supabase_url or not self.service_key:
            return None
        try:
            url = f"{self.supabase_url}/storage/v1/object/{self.bucket}/{object_path}"
            resp = httpx.post(
                url,
                headers={
                    "Authorization": f"Bearer {self.service_key}",
                    "apikey": self.service_key,
                    "Content-Type": content_type,
                    "x-upsert": "true",
                },
                content=data,
                timeout=15.0,
            )
            if resp.status_code in (200, 201):
                sign_url = f"{self.supabase_url}/storage/v1/object/sign/{self.bucket}/{object_path}"
                sresp = httpx.post(
                    sign_url,
                    headers={"Authorization": f"Bearer {self.service_key}", "apikey": self.service_key},
                    json={"expiresIn": 604800},
                    timeout=10.0,
                )
                if sresp.status_code == 200 and sresp.json().get("signedURL"):
                    return f"{self.supabase_url}/storage/v1{sresp.json()['signedURL']}"
            return None
        except Exception:
            return None
