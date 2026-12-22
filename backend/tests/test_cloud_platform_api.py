from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import app.database.session as db_session
from app.core.config import get_settings
from app.main import create_app


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_path = tmp_path / "cloud_api.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_path}")
    monkeypatch.setenv("STORAGE_ROOT", str(tmp_path / "storage"))
    get_settings.cache_clear()
    db_session._engine = None
    db_session._SessionLocal = None
    app = create_app()
    with TestClient(app) as c:
        yield c


def test_cloud_platform_endpoints(client: TestClient) -> None:
    # Public health endpoint
    h = client.get("/api/v1/system/health")
    assert h.status_code == 200
    assert h.json()["status"] == "ok"

    # Protected routes require auth
    assert client.get("/api/v1/dashboard").status_code == 401
    assert client.get("/api/v1/cloud/metrics").status_code == 401

    reg = client.post(
        "/api/v1/auth/register",
        json={"email": "cloud@example.com", "password": "Password123!", "workspace_name": "Cloud WS"},
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    dash = client.get("/api/v1/dashboard", headers=headers)
    assert dash.status_code == 200
    assert "total_articles" in dash.json()

    metrics = client.get("/api/v1/cloud/metrics", headers=headers)
    assert metrics.status_code == 200
    assert "cpu_percent" in metrics.json()
    assert "ram_percent" in metrics.json()

    bench = client.post("/api/v1/benchmarks/run", headers=headers, json={"kind": "sequential_vs_parallel"})
    assert bench.status_code == 200
    assert bench.json()["measured_speedup_x"] > 0

    agents = client.get("/api/v1/agents/status", headers=headers)
    assert agents.status_code == 200
    assert "agents" in agents.json()


def test_generation_attempt_ownership(client, monkeypatch):
    from app.api.v1 import cloud_platform as api
    from app.models.workflow import GenerationJob, WorkflowEvent

    reg = client.post("/api/v1/auth/register", json={
        "email": "attempt@example.com", "password": "Password123!", "workspace_name": "Attempt",
    })
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    monkeypatch.setattr(api._redis_mgr, "check_rate_limit", lambda *args: True)
    monkeypatch.setattr(api, "SupabaseCloudStore", lambda **kwargs: None)
    payload = {"topic": "Distributed computing", "idempotency_key": "one"}
    attempts = []

    class Graph:
        def invoke(self, state):
            jid = state["job_id"]
            attempts.append(jid)
            endpoint = f"/api/v1/jobs/{jid}"
            assert client.post(endpoint + "/retry", headers=headers).status_code == 409
            if len(attempts) == 1:
                client.post(endpoint + "/cancel", headers=headers).raise_for_status()
                return {"final_md": "Discard this late result"}
            if len(attempts) == 2:
                return {"final_md": ""}
            return {"final_md": "Saved content", "quality_report": {"dimensions": {"publication_readiness": "NEEDS_REVIEW"}}}

    monkeypatch.setattr(api, "build_ten_agent_graph", lambda **kw: Graph())
    result = client.post("/api/v1/articles/generate", headers=headers, json=payload).json()
    jid = result["job_id"]
    endpoint = f"/api/v1/jobs/{jid}"
    article = "/api/v1/articles/" + result["article_id"]
    assert client.get(endpoint, headers=headers).json()["status"] == "cancelled"
    assert not client.get(article, headers=headers).json()["markdown_content"]
    assert client.post("/api/v1/articles/generate", headers=headers, json=payload).json()["deduplicated"]
    for expected in ("failed", "completed_with_warnings"):
        client.post(endpoint + "/retry", headers=headers).raise_for_status()
        assert client.get(endpoint, headers=headers).json()["status"] == expected
    assert client.post(endpoint + "/cancel", headers=headers).json()["status"] == "completed_with_warnings"
    assert client.post(endpoint + "/retry", headers=headers).status_code == 409
    api._execute_ten_agent_job(jid, payload)
    assert attempts == [jid] * 3
    assert client.get(article, headers=headers).json()["markdown_content"] == "Saved content"
    with db_session.get_session_factory()() as db:
        events = db.query(WorkflowEvent).filter_by(job_id=jid).order_by(WorkflowEvent.sequence_num).all()
        assert [e.sequence_num for e in events] == [0, 1, 2]
        assert db.get(GenerationJob, jid).completed_at

    for kind in ("normal_vs_recovery", "single_vs_multi_agent", "concurrent_requests"):
        result = client.post("/api/v1/benchmarks/run", headers=headers, json={"kind": kind}).json()
        assert result["kind"] == kind and result["workload"] == "synthetic_io"
        assert result["comparison_ms"] > 0

    from src.cloud_blog.agents import LLMClient, LLMCallResult
    monkeypatch.setattr(LLMClient, "chat_with_meta", lambda *args, **kw: LLMCallResult(
        text="Edited passage", provider="controlled", model="test"))
    revision = {"action": "Simplify", "selection": "Selected passage"}
    assert client.post(article + "/revision", headers=headers, json=revision).json()["suggested"] == "Edited passage"
    assert client.post(article + "/revision", json=revision).status_code == 401
    assert client.get(article, headers=headers).json()["markdown_content"] == "Saved content"

def test_incomplete_job_persists_and_resumes_only_missing_content(client, monkeypatch):
    from app.api.v1 import cloud_platform as api

    account = client.post("/api/v1/auth/register", json={
        "email": "checkpoint@example.com", "password": "Password123!", "workspace_name": "Checkpoint",
    }).json()
    headers = {"Authorization": f"Bearer {account['access_token']}"}
    first_section = "## Training\n\n" + "Training needs dependable distributed compute and stable queues. " * 20
    outline = {"blog_title": "Cloud ML", "sections": [
        {"id": 1, "title": "Training", "target_words": 180},
        {"id": 2, "title": "Inference", "target_words": 180},
    ]}

    class Graph:
        def invoke(self, state):
            if state["resume_sections"]:
                assert state["sections"] == [[1, first_section]]
                assert state["outline"] == outline
                return {"final_md": "# Cloud ML\n\n" + first_section + "\n\n## Inference\n\nInference now works."}
            return {"final_md": "# Cloud ML\n\n" + first_section, "sections": [(1, first_section)],
                    "outline": outline, "missing_section_ids": [2]}

    monkeypatch.setattr(api, "build_ten_agent_graph", lambda **kwargs: Graph())
    monkeypatch.setattr(api, "SupabaseCloudStore", lambda **kwargs: None)
    monkeypatch.setattr(api._redis_mgr, "check_rate_limit", lambda *args: True)
    response = client.post("/api/v1/articles/generate", headers=headers, json={"topic": "Cloud ML"})
    assert response.status_code == 202
    job = "/api/v1/jobs/" + response.json()["job_id"]
    article = "/api/v1/articles/" + response.json()["article_id"]
    assert client.get(job, headers=headers).json()["missing_section_ids"] == [2]
    assert client.get(article + "/export/markdown", headers=headers).status_code == 409
    assert client.post(job + "/retry", headers=headers).status_code == 200
    saved = client.get(article, headers=headers).json()
    assert len(saved["versions"]) == 2 and saved["markdown_content"].count("## Training") == 1
    assert client.post(job + "/retry", headers=headers).status_code == 409


def test_pdf_download_follows_the_saved_version(client):
    import pymupdf
    from app.database.session import get_session_factory
    from app.models.content import Article, ArticleVersion
    from app.models.user import Profile, WorkspaceMember

    owner = client.post("/api/v1/auth/register", json={
        "email": "pdf-version@example.com", "password": "Password123!", "workspace_name": "PDF",
    }).json()
    headers = {"Authorization": f"Bearer {owner['access_token']}"}
    with get_session_factory()() as db:
        user = db.query(Profile).filter_by(email="pdf-version@example.com").one()
        member = db.query(WorkspaceMember).filter_by(user_id=user.id).first()
        art = Article(workspace_id=member.workspace_id, created_by_id=user.id,
                      title="Deep Learning in the Cloud", slug="deep-learning", topic="Deep Learning", status="completed")
        db.add(art)
        db.flush()
        version = ArticleVersion(workspace_id=member.workspace_id, article_id=art.id, created_by_id=user.id,
                                 version_number=1, markdown_content="The first saved explanation.")
        db.add(version)
        db.flush()
        art.current_version_id = version.id
        aid = art.id
        db.commit()
    url = "/api/v1/articles/" + aid
    first = client.get(url + "/export/pdf", headers=headers)
    assert first.status_code == 200 and "Deep_Learning_in_the_Cloud.pdf" in first.headers["Content-Disposition"]
    assert client.get(url + "/export/pdf").status_code == 401
    assert client.patch(url, headers=headers, json={"markdown_content": "This updated explanation belongs to version two."}).status_code == 200
    updated = client.get(url + "/export/pdf", headers=headers)
    assert updated.status_code == 200 and updated.content != first.content
    with pymupdf.open(stream=updated.content, filetype="pdf") as pdf:
        assert "This updated explanation belongs to version two." in pdf[0].get_text()
        assert "The first saved explanation." not in pdf[0].get_text()
