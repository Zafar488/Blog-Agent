from __future__ import annotations

import time
from pathlib import Path

import pytest

from blog_agent_frontend import build_workflow_diagram
from src.cloud_blog.agents import ArticleOutline, LLMCallResult, LLMClient, SEOAnalysis, SectionPlan, build_ten_agent_graph
from src.cloud_blog.benchmark import benchmark_to_csv, benchmark_to_json, run_controlled_benchmark
from src.cloud_blog.redis_store import RedisCloudManager
from src.cloud_blog.supabase_store import CBArticle, SupabaseCloudStore


class MockLLMClient(LLMClient):
    def __init__(self) -> None:
        super().__init__(redis_mgr=RedisCloudManager(redis_url=""))

    def chat_with_meta(self, messages, temperature=0.4, max_tokens=2048, use_cache=True, user_scope="default", stage="writer"):
        sys_msg = messages[0].get("content", "")
        if "search queries" in str(messages):
            return LLMCallResult(text='["cloud computing", "aws langgraph"]', provider="mock", model="mock", total_tokens=20, execution_source="LIVE_LLM")
        if "Polish grammar" in sys_msg:
            return LLMCallResult(text=messages[1]["content"], provider="mock", model="mock", total_tokens=50, execution_source="LIVE_LLM")
        return LLMCallResult(
            text=("Cloud workers process independent tasks and emit progress so operators can inspect bottlenecks. " * 18
                  + messages[1]["content"].split("\n")[1]
                  + " See [Source](https://example.com/valid) and [Bad](https://fake.invalid/x)."),
            provider="mock",
            model="mock",
            total_tokens=40,
            execution_source="LIVE_LLM",
        )

    def structured_with_meta(self, messages, schema, use_cache=True, user_scope="default"):
        res = LLMCallResult(text="{}", provider="mock", model="mock", total_tokens=30, execution_source="LIVE_LLM")
        if schema is ArticleOutline:
            return (
                ArticleOutline(
                    blog_title="Cloud Multi-Agent Architecture",
                    audience="Engineers",
                    tone="Technical",
                    sections=[
                        SectionPlan(id=1, title="Overview", goal="Explain overview", bullets=["A", "B"]),
                        SectionPlan(id=2, title="Parallelism", goal="Explain fan-out", bullets=["C", "D"]),
                    ],
                ),
                res,
            )
        if schema is SEOAnalysis:
            return SEOAnalysis(primary_keyword="Cloud", seo_title="Cloud Guide", url_slug="cloud-guide"), res
        raise ValueError(f"Unexpected schema {schema}")


def test_ten_agent_graph_and_graceful_image_recovery(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("STORAGE_ROOT", str(tmp_path / "storage"))
    from src.cloud_blog.config import get_cloud_settings
    get_cloud_settings.cache_clear()

    store = SupabaseCloudStore(database_url=f"sqlite:///{tmp_path / 'cb.db'}")
    redis = RedisCloudManager(redis_url="")
    graph = build_ten_agent_graph(llm=MockLLMClient(), redis_mgr=redis, store=store)

    out = graph.invoke(
        {
            "job_id": "job-1",
            "user_id": "student_1",
            "article_id": "art-1",
            "idempotency_key": "idem-1",
            "topic": "Cloud Computing on AWS",
            "audience": "Students",
            "language": "English",
            "tone": "Academic",
            "article_type": "Explainer",
            "target_words": 800,
            "mode": "quick",
            "as_of": "2026-12-20",
            "enable_images": True,
            "enable_seo": True,
            "enable_fact_check": True,
            "sections": [],
            "agent_logs": [],
        }
    )

    assert "Cloud Multi-Agent Architecture" in out["final_md"]
    assert out["quality_report"]["total_score"] > 0
    assert any(c["status"].upper() == "UNSUPPORTED" for c in out["claims"])
    assert len(out["agent_logs"]) >= 8

    # Verify workflow diagram builds cleanly
    fig = build_workflow_diagram(out["agent_logs"])
    assert len(fig.data) == 1


def test_user_data_isolation_in_supabase_store(tmp_path: Path) -> None:
    store = SupabaseCloudStore(database_url=f"sqlite:///{tmp_path / 'iso.db'}")
    u1 = store.get_or_create_user("alice")
    u2 = store.get_or_create_user("bob")

    with store.SessionLocal() as db:
        db.add(CBArticle(id="a1", user_id=u1.id, title="Alice Art", slug="alice-art", topic="T1", markdown_content="Hi"))
        db.commit()
        alice_arts = db.query(CBArticle).filter(CBArticle.user_id == u1.id).all()
        bob_arts = db.query(CBArticle).filter(CBArticle.user_id == u2.id).all()
        assert len(alice_arts) == 1
        assert len(bob_arts) == 0


def test_redis_graceful_degradation() -> None:
    redis = RedisCloudManager(redis_url="")
    assert redis.get_json("tavily", "q1") is None
    assert redis.set_json("tavily", "q1", {"ok": True}) is False
    assert redis.check_rate_limit("u1", 5) is True
    assert redis.stats()["misses"] == 1


def test_controlled_benchmark_and_exports() -> None:
    res = run_controlled_benchmark(["a", "b", "c"], lambda x: (time.sleep(0.02), x)[1])
    assert res["tasks_count"] == 3
    assert res["sequential_ms"] >= res["parallel_ms"] * 0.8
    csv_bytes = benchmark_to_csv([res])
    json_bytes = benchmark_to_json([res])
    assert b"sequential_ms" in csv_bytes
    assert b"parallel_ms" in json_bytes
