from __future__ import annotations

import socket
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Generator
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from sqlalchemy import DateTime, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, mapped_column, Mapped, sessionmaker

from app.core.config import get_settings


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def new_uuid() -> str:
    return str(uuid.uuid4())


class Base(DeclarativeBase):
    pass


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )


def normalize_postgres_url(raw_url: str) -> str:
    """Ensure psycopg v3 dialect, SSL for Supabase hosts, and IPv4 fallback if needed."""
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

    # Prefer IPv4 hostaddr if DNS returns IPv6-only or dual-stack issues on Windows
    if parsed.hostname and "hostaddr" not in qs:
        try:
            infos = socket.getaddrinfo(parsed.hostname, parsed.port or 5432, family=socket.AF_INET, type=socket.SOCK_STREAM)
            if infos:
                qs["hostaddr"] = infos[0][4][0]
        except OSError:
            pass

    return urlunparse(parsed._replace(query=urlencode(qs)))


def build_engine(database_url: str | None = None):
    settings = get_settings()
    raw_url = database_url or settings.effective_database_url
    url = normalize_postgres_url(raw_url)
    is_sqlite = url.startswith("sqlite")

    kwargs: Dict[str, Any] = {"pool_pre_ping": True}
    if is_sqlite:
        kwargs["connect_args"] = {"check_same_thread": False}
    else:
        kwargs["pool_size"] = settings.db_pool_size
        kwargs["max_overflow"] = settings.db_max_overflow
        kwargs["pool_recycle"] = 1800

    engine = create_engine(url, **kwargs)
    if is_sqlite:
        @event.listens_for(engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()
    return engine


_engine = None
_SessionLocal = None


def get_engine():
    global _engine
    if _engine is None:
        _engine = build_engine()
    return _engine


def get_session_factory():
    global _SessionLocal
    if _SessionLocal is None:
        _SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=get_engine())
    return _SessionLocal


def get_db() -> Generator[Session, None, None]:
    db = get_session_factory()()
    try:
        yield db
    finally:
        db.close()


def get_database_info() -> Dict[str, Any]:
    settings = get_settings()
    eng = get_engine()
    return {
        "database_mode": settings.database_mode,
        "database_dialect": eng.dialect.name,
        "is_cloud_postgresql": eng.dialect.name == "postgresql" and settings.database_mode == "cloud_postgresql",
    }


def init_db() -> None:
    import app.models  # noqa: F401
    try:
        Base.metadata.create_all(bind=get_engine(), checkfirst=True)
    except Exception as exc:
        if "pg_type_typname_nsp_index" not in str(exc) and "already exists" not in str(exc):
            raise
