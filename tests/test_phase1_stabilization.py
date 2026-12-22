from __future__ import annotations

import io
import zipfile
from pathlib import Path
from unittest.mock import MagicMock

import pytest

import blog_agent_backend as backend
import blog_agent_frontend as frontend


def test_backend_imports_without_groq_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setattr(backend, "_llm_instance", None)
    with pytest.raises(RuntimeError, match="GROQ_API_KEY is not set"):
        backend.get_llm()


def test_try_stream_executes_once_without_duplicate_invoke() -> None:
    class FakeGraph:
        def __init__(self) -> None:
            self.stream_calls = 0
            self.invoke_calls = 0

        def stream(self, inputs, stream_mode="updates"):
            self.stream_calls += 1
            yield {"router": {"mode": "closed_book", "needs_research": False}}
            yield {"orchestrator": {"plan": {"blog_title": "Test"}}}
            yield {"worker": {"sections": [(1, "## Intro\nHello")]}}
            yield {"reducer": {"final": "# Test\n\n## Intro\nHello"}}

        def invoke(self, inputs):
            self.invoke_calls += 1
            return {"final": "should not be called"}

    g = FakeGraph()
    events = list(frontend.try_stream(g, {"topic": "Test"}))

    assert g.stream_calls == 1
    assert g.invoke_calls == 0
    kinds = [k for k, _ in events]
    assert kinds[-1] == "final"
    final_state = events[-1][1]
    assert final_state["final"] == "# Test\n\n## Intro\nHello"
    assert len(final_state["sections"]) == 1


def test_try_stream_does_not_restart_after_partial_failure() -> None:
    class FailingMidStreamGraph:
        def __init__(self) -> None:
            self.stream_calls = 0
            self.invoke_calls = 0

        def stream(self, inputs, stream_mode="updates"):
            self.stream_calls += 1
            yield {"router": {"mode": "hybrid"}}
            raise RuntimeError("Rate limit mid-stream")

        def invoke(self, inputs):
            self.invoke_calls += 1
            return {}

    g = FailingMidStreamGraph()
    events = list(frontend.try_stream(g, {"topic": "Test"}))

    assert g.stream_calls == 1
    assert g.invoke_calls == 0
    assert events[-1][0] == "error"
    assert "Rate limit mid-stream" in events[-1][1]


def test_isolated_storage_and_zip_isolation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("STORAGE_ROOT", str(tmp_path))

    dir_a = backend.get_isolated_version_dir("ws1", "art_a", "v1", storage_root=tmp_path)
    dir_b = backend.get_isolated_version_dir("ws2", "art_b", "v1", storage_root=tmp_path)

    assets_a = dir_a / "assets"
    assets_b = dir_b / "assets"
    assets_a.mkdir(parents=True, exist_ok=True)
    assets_b.mkdir(parents=True, exist_ok=True)

    (assets_a / "a_diagram.png").write_bytes(b"PNG_A")
    (assets_b / "b_secret.png").write_bytes(b"PNG_B")

    zip_bytes = frontend.bundle_zip("# Article A", "article_a.md", assets_a)
    with zipfile.ZipFile(io.BytesIO(zip_bytes), "r") as zf:
        names = zf.namelist()
        assert "article_a.md" in names
        assert "assets/a_diagram.png" in names
        assert not any("b_secret.png" in n for n in names)

    img_zip_bytes = frontend.images_zip(assets_a)
    assert img_zip_bytes is not None
    with zipfile.ZipFile(io.BytesIO(img_zip_bytes), "r") as zf:
        assert zf.namelist() == ["a_diagram.png"]


def test_sanitize_filename_blocks_traversal() -> None:
    assert backend._sanitize_filename("../../etc/passwd") == "passwd.png"
    assert backend._sanitize_filename("../diagram.png") == "diagram.png"
    assert backend._sanitize_filename("   ") == "image.png"


def test_resolve_image_path_blocks_traversal(tmp_path: Path) -> None:
    assert frontend._resolve_image_path("../../secret.txt", base_dir=tmp_path) is None
    safe = frontend._resolve_image_path("assets/chart.png", base_dir=tmp_path)
    assert safe == (tmp_path / "assets" / "chart.png").resolve()


def test_generate_and_place_images_uses_placeholders_and_isolates_assets(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("STORAGE_ROOT", str(tmp_path))
    monkeypatch.setattr(backend, "_gemini_generate_image_bytes", lambda prompt: b"FAKE_PNG_BYTES")

    plan = backend.Plan(
        blog_title="Isolated Graph Test",
        audience="Engineers",
        tone="Technical",
        tasks=[
            backend.Task(
                id=1,
                title="Intro",
                goal="Explain isolation.",
                bullets=["Point 1", "Point 2", "Point 3"],
                target_words=150,
            )
        ],
    )
    state: backend.State = {
        "topic": "Isolation",
        "mode": "closed_book",
        "needs_research": False,
        "queries": [],
        "evidence": [],
        "plan": plan,
        "as_of": "2026-12-20",
        "recency_days": 3650,
        "sections": [(1, "## Intro\nBody text.")],
        "merged_md": "# Isolated Graph Test\n\n## Intro\nBody text.",
        "md_with_placeholders": "# Isolated Graph Test\n\n## Intro\n[[IMAGE_1]]\nBody text.",
        "image_specs": [
            {
                "placeholder": "[[IMAGE_1]]",
                "filename": "../evil_name.png",
                "alt": "Flowchart",
                "caption": "Isolated flow",
                "prompt": "Draw a flowchart",
            }
        ],
        "workspace_id": "ws_test",
        "article_id": "art_123",
        "version_id": "v1",
        "run_id": "run_1",
        "assets_dir": "",
        "article_path": "",
        "final": "",
    }

    out = backend.generate_and_place_images(state)
    assert "![Flowchart](assets/evil_name.png)" in out["final"]
    assert "*Isolated flow*" in out["final"]
    assert Path(out["article_path"]).exists()
    assert (Path(out["assets_dir"]) / "evil_name.png").read_bytes() == b"FAKE_PNG_BYTES"
