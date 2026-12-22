from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path
from typing import Dict, List, Type

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel

import app.database.session as db_session
from app.agents.schemas import ContentBrief, IntentAnalysis, KeywordIntelligence, OutlineSection, ResearchPlan
from app.main import create_app
from app.models.user import WorkspaceMember
from app.providers.base import BaseLLMProvider, ProviderResponse, ProviderUsage
from app.providers.router import ProviderRegistry
from app.services.migration import migrate_legacy_markdown
from app.workflows.article_graph import build_article_graph


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_path = tmp_path / "test.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_path}")
    monkeypatch.setenv("STORAGE_ROOT", str(tmp_path / "storage"))
    from app.core.config import get_settings
    get_settings.cache_clear()
    db_session._engine = None
    db_session._SessionLocal = None

    app = create_app()
    with TestClient(app) as c:
        yield c


def _register(client: TestClient, email: str, ws_name: str = "WS") -> dict:
    r = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Password123!", "full_name": "Tester", "workspace_name": ws_name},
    )
    assert r.status_code == 201, r.text
    return r.json()


def test_health_endpoints(client: TestClient) -> None:
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/health/live").json() == {"status": "alive"}
    r = client.get("/health/ready")
    assert r.status_code == 200
    assert r.json()["database"] == "ok"


def test_workspace_isolation_and_rbac(client: TestClient) -> None:
    u1 = _register(client, "alice@example.com", "Alice WS")
    u2 = _register(client, "bob@example.com", "Bob WS")
    h1 = {"Authorization": f"Bearer {u1['access_token']}"}
    h2 = {"Authorization": f"Bearer {u2['access_token']}"}

    art = client.post(
        f"/api/v1/workspaces/{u1['default_workspace_id']}/articles",
        headers=h1,
        json={"title": "Alice Private", "topic": "RAG", "markdown_content": "# Alice Private\n\nBody"},
    )
    assert art.status_code == 201
    art_id = art.json()["id"]

    # Bob cannot read Alice's workspace article
    forbidden = client.get(
        f"/api/v1/workspaces/{u1['default_workspace_id']}/articles/{art_id}",
        headers=h2,
    )
    assert forbidden.status_code == 403

    # Expired/invalid token rejected
    assert client.get("/api/v1/auth/me", headers={"Authorization": "Bearer bad.token"}).status_code == 401


def test_optimistic_concurrency_and_exports(client: TestClient) -> None:
    u1 = _register(client, "editor@example.com", "Edit WS")
    ws = u1["default_workspace_id"]
    h = {"Authorization": f"Bearer {u1['access_token']}"}

    created = client.post(
        f"/api/v1/workspaces/{ws}/articles",
        headers=h,
        json={"title": "Export Test", "topic": "LangGraph", "markdown_content": "# Export Test\n\n## Section 1\nContent."},
    ).json()
    art_id = created["id"]

    ok = client.patch(
        f"/api/v1/workspaces/{ws}/articles/{art_id}",
        headers=h,
        json={"markdown_content": "# Export Test\n\nUpdated.", "expected_lock_version": 1},
    )
    assert ok.status_code == 200
    assert ok.json()["optimistic_lock_version"] == 2

    conflict = client.patch(
        f"/api/v1/workspaces/{ws}/articles/{art_id}",
        headers=h,
        json={"markdown_content": "# Stale", "expected_lock_version": 1},
    )
    assert conflict.status_code == 409

    for fmt in ("markdown", "html", "pdf", "docx", "json", "zip"):
        resp = client.get(f"/api/v1/workspaces/{ws}/articles/{art_id}/export/{fmt}", headers=h)
        assert resp.status_code == 200
        assert len(resp.content) > 10

    z = client.get(f"/api/v1/workspaces/{ws}/articles/{art_id}/export/zip", headers=h)
    with zipfile.ZipFile(io.BytesIO(z.content), "r") as zf:
        assert any(n.endswith(".md") for n in zf.namelist())


def test_idempotent_job_and_quota_enforcement(client: TestClient) -> None:
    u1 = _register(client, "quota@example.com", "Quota WS")
    ws = u1["default_workspace_id"]
    h = {"Authorization": f"Bearer {u1['access_token']}"}

    # Same idempotency_key returns existing job without double-counting quota
    j1 = client.post(
        f"/api/v1/workspaces/{ws}/jobs",
        headers=h,
        json={"topic": "FastAPI Architecture", "idempotency_key": "same-key-1"},
    )
    j2 = client.post(
        f"/api/v1/workspaces/{ws}/jobs",
        headers=h,
        json={"topic": "FastAPI Architecture", "idempotency_key": "same-key-1"},
    )
    assert j1.status_code == 202
    assert j2.status_code == 202
    assert j1.json()["id"] == j2.json()["id"]
    assert j2.json()["deduplicated"] is True

    # SSE endpoint replays without restarting
    sse = client.get(f"/api/v1/workspaces/{ws}/jobs/{j1.json()['id']}/events", headers=h)
    assert sse.status_code == 200
    assert "text/event-stream" in sse.headers["content-type"]

    # Free tier limit is 5 articles/month; 1 used so far -> 4 more allowed, 6th rejected with 429
    for idx in range(4):
        r = client.post(
            f"/api/v1/workspaces/{ws}/jobs",
            headers=h,
            json={"topic": f"Topic {idx}", "idempotency_key": f"unique-{idx}"},
        )
        assert r.status_code == 202

    over = client.post(
        f"/api/v1/workspaces/{ws}/jobs",
        headers=h,
        json={"topic": "Over Quota", "idempotency_key": "unique-over"},
    )
    assert over.status_code == 429


def test_stripe_webhook_and_publishing_idempotency(client: TestClient) -> None:
    u1 = _register(client, "pub@example.com", "Pub WS")
    ws = u1["default_workspace_id"]
    h = {"Authorization": f"Bearer {u1['access_token']}"}

    # Duplicate Stripe webhook idempotency
    w1 = client.post("/api/v1/webhooks/stripe", json={"id": "evt_123", "type": "invoice.paid"})
    w2 = client.post("/api/v1/webhooks/stripe", json={"id": "evt_123", "type": "invoice.paid"})
    assert w1.json()["deduplicated"] is False
    assert w2.json()["deduplicated"] is True

    art_id = client.post(
        f"/api/v1/workspaces/{ws}/articles",
        headers=h,
        json={"title": "Publish Me", "topic": "CMS"},
    ).json()["id"]
    conn_id = client.post(
        f"/api/v1/workspaces/{ws}/publishing/connections",
        headers=h,
        json={"provider": "wordpress", "name": "WP", "base_url": "https://example.com", "api_token": "tok_secret"},
    ).json()["id"]

    # Requires explicit approval
    unapproved = client.post(
        f"/api/v1/workspaces/{ws}/publishing/publish",
        headers=h,
        json={"article_id": art_id, "connection_id": conn_id, "approved": False},
    )
    assert unapproved.status_code == 400

    p1 = client.post(
        f"/api/v1/workspaces/{ws}/publishing/publish",
        headers=h,
        json={"article_id": art_id, "connection_id": conn_id, "approved": True, "idempotency_key": "pub-1"},
    )
    p2 = client.post(
        f"/api/v1/workspaces/{ws}/publishing/publish",
        headers=h,
        json={"article_id": art_id, "connection_id": conn_id, "approved": True, "idempotency_key": "pub-1"},
    )
    assert p1.status_code == 202
    assert p2.json()["deduplicated"] is True


def test_workflow_with_mock_provider_and_citation_validation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("STORAGE_ROOT", str(tmp_path))

    class MockProvider(BaseLLMProvider):
        name = "mock"

        def is_configured(self) -> bool:
            return True

        def generate(self, messages, model, temperature=0.5, max_tokens=2048):
            # Include a fabricated citation URL to verify our deterministic validator catches it
            return ProviderResponse(
                content="## Intro\nThis section cites a [Fake](https://fabricated.invalid/source).",
                usage=ProviderUsage(provider="mock", model=model, input_tokens=100, output_tokens=50, cost_usd=0.01),
            )

        def generate_structured(self, messages, schema: Type[BaseModel], model, temperature=0.2):
            usage = ProviderUsage(provider="mock", model=model, input_tokens=80, output_tokens=40, cost_usd=0.01)
            if schema is IntentAnalysis:
                return IntentAnalysis(topic="RAG", freshness_mode="closed_book"), usage
            if schema is ResearchPlan:
                return ResearchPlan(search_queries=[]), usage
            if schema is KeywordIntelligence:
                return KeywordIntelligence(primary_keyword="RAG"), usage
            if schema is ContentBrief:
                return (
                    ContentBrief(
                        blog_title="RAG Guide",
                        audience="Engineers",
                        tone="Technical",
                        sections=[
                            OutlineSection(id=1, title="Intro", goal="Introduce RAG", bullets=["What is RAG", "Why RAG"]),
                        ],
                    ),
                    usage,
                )
            raise ValueError(f"Unexpected schema {schema}")

    reg = ProviderRegistry()
    reg.resolve_for_task = lambda *args, **kwargs: (MockProvider(), "mock-model")

    graph = build_article_graph(registry=reg)
    out = graph.invoke(
        {
            "job_id": "j1",
            "workspace_id": "ws1",
            "article_id": "art1",
            "version_id": "v1",
            "topic": "RAG",
            "as_of": "2026-12-20",
            "mode": "quick",
            "tokens_used": 0,
            "estimated_cost_usd": 0.0,
            "sections": [],
            "warnings": [],
        }
    )

    assert "RAG Guide" in out["final_md"]
    assert any(c["status"] == "unsupported" for c in out["claims"])
    assert out["quality_report"]["label"] == "Internal Editorial Assessment"
    assert out["keywords"]["metrics_available"] is False


def test_legacy_migration_preserves_existing_files(client: TestClient, tmp_path: Path) -> None:
    u1 = _register(client, "mig@example.com", "Mig WS")
    src = tmp_path / "legacy"
    src.mkdir()
    (src / "sample_post.md").write_text("# Sample Post\n\nHello world.", encoding="utf-8")

    db = db_session.get_session_factory()()
    try:
        dry = migrate_legacy_markdown(db, u1["default_workspace_id"], src, dry_run=True)
        assert dry["discovered_count"] == 1
        real = migrate_legacy_markdown(db, u1["default_workspace_id"], src, dry_run=False)
        assert real["discovered_count"] == 1
        assert (src / "sample_post.md").exists()  # Never deletes user data
    finally:
        db.close()
