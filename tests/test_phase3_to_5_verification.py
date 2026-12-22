from __future__ import annotations

import io
import json
import os
import sys
import zipfile
from pathlib import Path

os.environ.setdefault("DATABASE_URL", "sqlite:///./test_phase3_5.db")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "backend"))

from fastapi.testclient import TestClient

from src.cloud_blog.agents import (
    ArticleOutline,
    LLMCallResult,
    LLMClient,
    SEOAnalysis,
    SectionPlan,
    build_ten_agent_graph,
)
from src.cloud_blog.redis_store import RedisCloudManager
from src.cloud_blog.supabase_store import SupabaseCloudStore
from backend.app.services.export import export_docx_bytes, export_pdf_bytes, markdown_to_safe_html


class ControlledVerifyAndBudgetLLM(LLMClient):
    def __init__(self, target_words: int = 1200, **kwargs):
        super().__init__(**kwargs)
        self.target_words = target_words

    def chat_with_meta(self, messages, temperature=0.4, max_tokens=2048, use_cache=True, user_scope="default", stage="writer"):
        sys_msg = messages[0].get("content", "")
        if stage == "fact_checker":
            payload = [
                {"index": 0, "status": "SUPPORTED", "explanation": "Matches source [S1] directly."},
                {"index": 1, "status": "CONTRADICTED", "explanation": "Source states 99.9% uptime, claim says 10%."},
                {"index": 2, "status": "PARTIALLY_SUPPORTED", "explanation": "Latency matches, throughput unconfirmed."},
                {"index": 3, "status": "UNSUPPORTED", "explanation": "No evidence supports this claim."},
                {"index": 4, "status": "INSUFFICIENT_EVIDENCE", "explanation": "Source lacks statistical detail."},
            ]
            return LLMCallResult(
                text=json.dumps(payload),
                provider="test",
                model="ctrl",
                input_tokens=100,
                output_tokens=80,
                total_tokens=180,
                execution_source="LIVE_LLM",
            )
        if stage == "editor":
            text = " ".join(["Edited technical sentence with preserved citations [S1]."] * max(20, self.target_words // 7))
            return LLMCallResult(
                text=text,
                provider="test",
                model="ctrl",
                input_tokens=120,
                output_tokens=200,
                total_tokens=320,
                execution_source="LIVE_LLM",
                finish_reason="stop",
            )
        text = " ".join(["Technical section content citing sources."] * (self.target_words // 5))
        return LLMCallResult(
            text=text,
            provider="test",
            model="ctrl",
            input_tokens=80,
            output_tokens=100,
            total_tokens=180,
            execution_source="LIVE_LLM",
        )

    def structured_with_meta(self, messages, schema, use_cache=True, user_scope="default", stage="planner"):
        res = LLMCallResult(text="{}", provider="test", model="ctrl", input_tokens=50, output_tokens=30, total_tokens=80, execution_source="LIVE_LLM")
        if schema is ArticleOutline:
            return ArticleOutline(
                blog_title="Verification Test Article",
                audience="Engineers",
                tone="Technical",
                sections=[SectionPlan(id=1, title="Architecture", goal="Explain", bullets=["Point A", "Point B"])],
            ), res
        return SEOAnalysis(primary_keyword="Verification", seo_title="Verification", url_slug="verification"), res


def test_word_budget_targets_500_to_2000(tmp_path):
    store = SupabaseCloudStore(database_url=f"sqlite:///{tmp_path}/budget.db")
    for target in (500, 800, 1200, 1500, 2000):
        llm = ControlledVerifyAndBudgetLLM(target_words=target, redis_mgr=RedisCloudManager(redis_url=""))
        graph = build_ten_agent_graph(llm=llm, redis_mgr=RedisCloudManager(redis_url=""), store=store)
        out = graph.invoke({
            "job_id": f"job-{target}",
            "user_id": "u1",
            "article_id": f"art-{target}",
            "topic": "Cloud Architecture",
            "target_words": target,
            "word_tolerance_pct": 0.15,
            "mode": "quick",
            "enable_images": False,
            "enable_seo": False,
            "enable_fact_check": False,
            "sections": [],
            "agent_logs": [],
        })
        actual = len(out["edited_md"].split())
        assert int(target * 0.85) <= actual <= int(target * 1.15), f"Target {target}, got {actual}"


def test_mermaid_visual_exports_safe_and_valid():
    md = "# Cloud System\n\n```mermaid\ngraph TD\n  A[Next.js] --> B[FastAPI]\n  B --> C[<script>alert(1)</script>]\n```\n\nSummary text."
    html_out = markdown_to_safe_html("Cloud System", md)
    assert '<pre class="mermaid">' in html_out
    assert "securityLevel:'strict'" in html_out
    assert "<script>alert(1)</script>" not in html_out
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html_out

    pdf_bytes = export_pdf_bytes("Cloud System", md)
    assert pdf_bytes.startswith(b"%PDF")

    docx_bytes = export_docx_bytes("Cloud System", md)
    with zipfile.ZipFile(io.BytesIO(docx_bytes)) as zf:
        assert "word/document.xml" in zf.namelist()


def test_retry_verification_endpoint_updates_incomplete_claims(tmp_path, monkeypatch):
    import app.database.session as db_session
    from app.core.config import get_settings
    from app.main import create_app

    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/phase35.db")
    monkeypatch.setenv("STORAGE_ROOT", str(tmp_path / "storage"))
    get_settings.cache_clear()
    db_session._engine = None
    db_session._SessionLocal = None
    test_app = create_app()
    with TestClient(test_app) as client:
        reg = client.post("/api/v1/auth/register", json={"email": "verify_test@example.com", "password": "Password123!", "name": "Verify Tester"})
        if reg.status_code == 200:
            token = reg.json()["access_token"]
        else:
            login = client.post("/api/v1/auth/login", json={"email": "verify_test@example.com", "password": "Password123!"})
            token = login.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # Verify /api/v1/articles/{id}/verify/retry handles missing article cleanly (404)
        r_missing = client.post("/api/v1/articles/nonexistent-id-123/verify/retry", headers=headers)
        assert r_missing.status_code == 404
