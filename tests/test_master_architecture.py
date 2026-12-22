from __future__ import annotations

from pathlib import Path

import pytest

from app.core.config import Settings
from app.services.db_migration import migrate_sqlite_to_postgres
from src.cloud_blog.quality import evaluate_honest_quality
from src.cloud_blog.rate_limiter import ProviderRateLimitManager
from src.cloud_blog.redis_store import RedisCloudManager
from src.cloud_blog.visuals import classify_gemini_error, generate_visual_asset


def test_cloud_postgresql_mode_rejects_sqlite() -> None:
    s = Settings(database_mode="cloud_postgresql", database_url="sqlite:///./bad.db")
    with pytest.raises(RuntimeError, match="SQLite fallback is prohibited"):
        _ = s.effective_database_url


def test_sqlite_migration_dry_run_preserves_source(tmp_path: Path) -> None:
    src_db = tmp_path / "src.db"
    dst_db = tmp_path / "dst.db"
    from sqlalchemy import create_engine
    from app.database.session import Base
    import app.models  # noqa: F401

    eng = create_engine(f"sqlite:///{src_db}")
    Base.metadata.create_all(bind=eng)
    rep = migrate_sqlite_to_postgres(f"sqlite:///{src_db}", f"sqlite:///{dst_db}", dry_run=True)
    assert rep["dry_run"] is True
    assert src_db.exists()


def test_rate_limiter_learns_headers_and_adapts_concurrency() -> None:
    rl = ProviderRateLimitManager(redis_mgr=RedisCloudManager(redis_url=""))
    rl.record_headers({
        "x-ratelimit-limit-tokens": "8000",
        "x-ratelimit-remaining-tokens": "3200",
    })
    assert rl.adaptive_concurrency(5, est_tokens_per_section=900) == 1


def test_visual_zero_quota_falls_back_to_mermaid_honestly(tmp_path: Path) -> None:
    assert classify_gemini_error("429 RESOURCE_EXHAUSTED limit: 0") == "ZERO_ALLOCATED_QUOTA"

    def fail_gemini(_topic: str) -> bytes:
        raise RuntimeError("429 RESOURCE_EXHAUSTED limit: 0")

    res = generate_visual_asset(
        topic="Cloud Architecture",
        sections=[{"title": "Ingestion"}, {"title": "Inference"}],
        mode="auto",
        out_dir=tmp_path,
        gemini_fn=fail_gemini,
    )
    assert res["visual_method"] == "mermaid_diagram"
    assert res["status"] == "Completed"
    assert "```mermaid" in res["markdown_snippet"]


def test_honest_quality_evaluator_never_inflates_unverified_articles() -> None:
    poor = evaluate_honest_quality(
        markdown_text="Short text.",
        topic="Federated Learning",
        requested_words=1200,
        tolerance_pct=0.10,
        claims=[{"claim_text": "X", "status": "REQUIRES_REVIEW"}],
        seo={},
        evidence=[],
    )
    assert poor["dimensions"]["publication_readiness"] == "INCOMPLETE"
    assert poor["dimensions"]["factual_verification_coverage"] == 0.0
    assert poor["total_score"] < 40
