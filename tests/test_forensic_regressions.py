from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List

import pytest

from src.cloud_blog.agents import (
    ArticleOutline,
    FactCheckBatch,
    FactClaim,
    LLMCallResult,
    LLMClient,
    SEOAnalysis,
    SectionPlan,
    build_ten_agent_graph,
)
from src.cloud_blog.redis_store import RedisCloudManager
from src.cloud_blog.supabase_store import SupabaseCloudStore


class InMemoryRedis(RedisCloudManager):
    def __init__(self) -> None:
        super().__init__(redis_url="")
        self._store: Dict[str, str] = {}

    def get_json(self, namespace: str, key_material: str):
        k = self._hash_key(namespace, key_material)
        if k not in self._store:
            self.misses += 1
            return None
        self.hits += 1
        return json.loads(self._store[k])

    def set_json(self, namespace: str, key_material: str, value, ttl_seconds: int = 3600) -> bool:
        k = self._hash_key(namespace, key_material)
        self._store[k] = json.dumps(value, default=str)
        return True


def test_missing_usage_metadata_reports_none_not_zero(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeResp:
        status_code = 200
        headers = {}
        def json(self):
            return {"id": "req_1", "choices": [{"message": {"content": "Hello"}}]}

    monkeypatch.setenv("GROQ_API_KEY", "gsk_test_key_123456")
    from src.cloud_blog.config import get_cloud_settings
    get_cloud_settings.cache_clear()

    import httpx
    monkeypatch.setattr(httpx, "post", lambda *a, **kw: FakeResp())
    client = LLMClient(redis_mgr=InMemoryRedis())
    client._resolved_model = "openai/gpt-oss-20b"
    res = client.chat_with_meta([{"role": "user", "content": "Hi"}], use_cache=False)
    assert res.execution_source == "LIVE_LLM"
    assert res.input_tokens is None
    assert res.output_tokens is None
    assert res.total_tokens is None


def test_user_isolated_cache_prevents_cross_user_leak(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = {"count": 0}
    class FakeResp:
        status_code = 200
        headers = {}
        def json(self):
            calls["count"] += 1
            return {
                "id": f"req_{calls['count']}",
                "choices": [{"message": {"content": f"Response {calls['count']}"}}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
            }

    monkeypatch.setenv("GROQ_API_KEY", "gsk_test_key_123456")
    from src.cloud_blog.config import get_cloud_settings
    get_cloud_settings.cache_clear()
    import httpx
    monkeypatch.setattr(httpx, "post", lambda *a, **kw: FakeResp())

    redis = InMemoryRedis()
    client = LLMClient(redis_mgr=redis)
    client._resolved_model = "openai/gpt-oss-20b"

    r1 = client.chat_with_meta([{"role": "user", "content": "Same prompt"}], user_scope="user_a")
    r2 = client.chat_with_meta([{"role": "user", "content": "Same prompt"}], user_scope="user_a")
    r3 = client.chat_with_meta([{"role": "user", "content": "Same prompt"}], user_scope="user_b")

    assert r1.execution_source == "LIVE_LLM" and r1.total_tokens == 15
    assert r2.execution_source == "CACHE_HIT" and r2.cache_hit is True and r2.total_tokens == 0
    assert r3.execution_source == "LIVE_LLM" and r3.text == "Response 2"
    assert calls["count"] == 2
    changed = client.chat_with_meta([{"role": "user", "content": "Same prompt"}], max_tokens=77, user_scope="user_a")
    assert not changed.cache_hit and calls["count"] == 3


@pytest.mark.parametrize("limited", [False, True])
def test_parallel_token_accumulation_and_semantic_fact_checker(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, limited: bool) -> None:
    monkeypatch.setenv("STORAGE_ROOT", str(tmp_path / "storage"))
    from src.cloud_blog.config import get_cloud_settings
    get_cloud_settings.cache_clear()

    stages = []

    class CountingLLM(LLMClient):
        def chat_with_meta(self, messages, temperature=0.4, max_tokens=2048, use_cache=True, user_scope="default", stage="writer"):
            if limited and stage == "editor":
                raise RuntimeError("Groq HTTP 429")
            stages.append(stage)
            return LLMCallResult(
                text=("Body text describes how distributed services schedule work and publish results for downstream consumers. " * 23
                      + messages[1]["content"].split("\n")[1] + " [Bad](https://bad.invalid/x)."),
                provider="groq",
                model="openai/gpt-oss-20b",
                input_tokens=30,
                output_tokens=20,
                total_tokens=50,
                execution_source="LIVE_LLM",
            )

        def structured_with_meta(self, messages, schema, use_cache=True, user_scope="default"):
            res = LLMCallResult(text="{}", provider="groq", model="openai/gpt-oss-20b", input_tokens=20, output_tokens=10, total_tokens=30, execution_source="LIVE_LLM")
            if schema is ArticleOutline:
                return ArticleOutline(
                    blog_title="Test",
                    audience="Devs",
                    tone="Tech",
                    sections=[
                        SectionPlan(id=1, title="S1", goal="G1", bullets=["A", "B"]),
                        SectionPlan(id=2, title="S2", goal="G2", bullets=["C", "D"]),
                    ],
                ), res
            if schema is SEOAnalysis:
                return SEOAnalysis(primary_keyword="Test", seo_title="Test", url_slug="test"), res
            if schema is FactCheckBatch:
                return FactCheckBatch(claims=[FactClaim(claim_text="Claim 1", status="CONTRADICTED", explanation="Conflicts")]), res
            raise ValueError(schema)

    store = SupabaseCloudStore(database_url=f"sqlite:///{tmp_path / 'reg.db'}")
    graph = build_ten_agent_graph(llm=CountingLLM(redis_mgr=InMemoryRedis()), redis_mgr=InMemoryRedis(), store=store)
    out = graph.invoke({
        "job_id": "j1",
        "user_id": "u1",
        "article_id": "a1",
        "topic": "Federated Learning",
        "mode": "quick",
        "enable_images": False,
        "enable_seo": True,
        "enable_fact_check": True,
        "sections": [],
        "agent_logs": [],
    })
    # The short draft requires a second, distinct editor request for expansion.
    assert stages.count("editor") == (0 if limited else 2)
    assert len(stages) == (2 if limited else 4)
    if limited:
        assert "Body text" in out["final_md"]
        assert any(log["execution_source"] == "DEGRADED_FALLBACK" for log in out["agent_logs"])
    assert out["tokens_used"] == 2 * 30 + len(stages) * 50
    assert sum(log.get("tokens_used") or 0 for log in out["agent_logs"]) == out["tokens_used"]
    assert any(c["status"] in ("UNSUPPORTED", "INSUFFICIENT_EVIDENCE", "CONTRADICTED", "REQUIRES_REVIEW") for c in out["claims"])


def test_truncated_sections_only_are_retried(tmp_path):
    from src.cloud_blog.content_validation import assemble_sections, prose_words

    recorded = []
    fail_section = True

    class Writer(LLMClient):
        def chat_with_meta(self, messages, **options):
            prompt = messages[1]["content"]
            if options.get("stage") == "editor":
                return LLMCallResult(prompt, "controlled", "test")
            target = "Training" if "Section: Training" in prompt else "Inference"
            recorded.append(target)
            if fail_section and target == "Inference":
                return LLMCallResult("", "controlled", "test", total_tokens=1024, finish_reason="length")
            return LLMCallResult(f"{target} uses distributed processors and isolated work queues. " * 15,
                                 "controlled", "test", total_tokens=200, finish_reason="stop")

    redis = InMemoryRedis()
    graph = build_ten_agent_graph(llm=Writer(redis_mgr=redis), redis_mgr=redis,
                                 store=SupabaseCloudStore(database_url=f"sqlite:///{tmp_path / 'recover.db'}"))
    outline = {"blog_title": "Distributed ML", "sections": [
        {"id": 1, "title": "Training", "goal": "Training design", "bullets": ["queues"], "target_words": 120},
        {"id": 2, "title": "Inference", "goal": "Inference design", "bullets": ["workers"], "target_words": 120},
    ]}
    initial = {"job_id": "recover", "article_id": "a", "user_id": "test", "topic": "Distributed ML",
               "resume_sections": True, "target_words": 240, "outline": outline,
               "enable_images": False, "enable_fact_check": False}
    partial = graph.invoke(initial)
    assert partial["missing_section_ids"] == [2]
    assert "edited_md" not in partial and "## Training" in partial["final_md"]
    assert [log["finish_reason"] for log in partial["agent_logs"] if log["section_status"] in ("FAILED", "RETRYING")] == ["length"] * 3
    _, _, accepted = assemble_sections(outline, partial["sections"])
    assert len(accepted) == 1
    fail_section = False
    recovered = graph.invoke({**initial, "sections": accepted})
    assert not recovered["missing_section_ids"]
    assert recorded.count("Training") == 1 and recorded.count("Inference") == 4
    assert recovered["final_md"].count("## Training") == 1
    assert recovered["final_md"].count("## Inference") == 1
    assert prose_words("## Heading\n\nThree prose words.\n\n```mermaid\nflowchart LR\n```") == 3
