from __future__ import annotations

import io
import re
import zipfile
from pathlib import Path
from typing import Optional

from app.core.config import get_settings


def sanitize_id(value: str, fallback: str = "default") -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]", "", (value or "").strip())
    return cleaned or fallback


def sanitize_filename(filename: str, default: str = "asset.bin") -> str:
    name = Path(filename or "").name
    name = re.sub(r"[^a-zA-Z0-9._-]", "_", name).strip("._")
    if not name or name in {".", ".."}:
        return default
    return name


class IsolatedStorageService:
    """Manages workspace/article/version/assets isolated filesystem storage."""

    def __init__(self, root: Optional[Path] = None) -> None:
        self.root = (root or get_settings().storage_root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def version_dir(self, workspace_id: str, article_id: str, version_id: str) -> Path:
        ws = sanitize_id(workspace_id)
        art = sanitize_id(article_id)
        ver = sanitize_id(version_id)
        target = (self.root / ws / art / ver).resolve()
        if self.root not in target.parents:
            raise ValueError("Unsafe storage path")
        target.mkdir(parents=True, exist_ok=True)
        return target

    def assets_dir(self, workspace_id: str, article_id: str, version_id: str) -> Path:
        vdir = self.version_dir(workspace_id, article_id, version_id)
        adir = (vdir / "assets").resolve()
        adir.mkdir(parents=True, exist_ok=True)
        return adir

    def write_asset(
        self,
        workspace_id: str,
        article_id: str,
        version_id: str,
        filename: str,
        data: bytes,
    ) -> Path:
        adir = self.assets_dir(workspace_id, article_id, version_id)
        safe_name = sanitize_filename(filename)
        out = (adir / safe_name).resolve()
        if adir not in out.parents:
            raise ValueError("Path traversal blocked")
        out.write_bytes(data)
        return out

    def read_asset(
        self,
        workspace_id: str,
        article_id: str,
        version_id: str,
        filename: str,
    ) -> bytes:
        adir = self.assets_dir(workspace_id, article_id, version_id)
        safe_name = sanitize_filename(filename)
        target = (adir / safe_name).resolve()
        if adir not in target.parents or not target.exists():
            raise FileNotFoundError(safe_name)
        return target.read_bytes()

    def build_article_zip(
        self,
        workspace_id: str,
        article_id: str,
        version_id: str,
        slug: str,
        markdown_text: str,
    ) -> bytes:
        adir = self.assets_dir(workspace_id, article_id, version_id)
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr(f"{sanitize_id(slug, 'article')}.md", markdown_text.encode("utf-8"))
            for p in adir.rglob("*"):
                if p.is_file():
                    rel = p.resolve().relative_to(adir)
                    zf.write(p, arcname=str(Path("assets") / rel))
        return buf.getvalue()
