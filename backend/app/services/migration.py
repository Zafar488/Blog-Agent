from __future__ import annotations

import shutil
import uuid
from pathlib import Path
from typing import Dict, List

from sqlalchemy.orm import Session

from app.models.content import Article, ArticleVersion
from app.services.storage import IsolatedStorageService


def migrate_legacy_markdown(
    db: Session,
    workspace_id: str,
    source_dir: Path,
    dry_run: bool = True,
) -> Dict[str, object]:
    """
    Safely import legacy root *.md articles into isolated workspace storage
    and database records without modifying or deleting existing user files.
    """
    skip_names = {"README.md", "CHANGELOG.md"}
    md_files = [p for p in source_dir.glob("*.md") if p.is_file() and p.name not in skip_names]
    planned: List[Dict[str, str]] = []
    storage = IsolatedStorageService()

    for p in md_files:
        content = p.read_text(encoding="utf-8", errors="replace")
        title = p.stem.replace("_", " ").replace("-", " ").title()
        for line in content.splitlines():
            if line.startswith("# "):
                title = line[2:].strip() or title
                break
        planned.append({"file": str(p), "title": title})
        if dry_run:
            continue

        art = Article(
            workspace_id=workspace_id,
            title=title[:500],
            slug=f"migrated-{p.stem[:80]}-{uuid.uuid4().hex[:4]}",
            topic=title,
            status="draft",
            word_count=len(content.split()),
        )
        db.add(art)
        db.flush()

        ver = ArticleVersion(
            workspace_id=workspace_id,
            article_id=art.id,
            version_number=1,
            markdown_content=content,
        )
        db.add(ver)
        db.flush()
        art.current_version_id = ver.id

        vdir = storage.version_dir(workspace_id, art.id, ver.id)
        (vdir / f"{p.stem}.md").write_text(content, encoding="utf-8")

        legacy_images = source_dir / "images"
        if legacy_images.exists() and legacy_images.is_dir():
            adir = storage.assets_dir(workspace_id, art.id, ver.id)
            for img in legacy_images.iterdir():
                if img.is_file() and img.name in content:
                    shutil.copy2(img, adir / img.name)

    if not dry_run:
        db.commit()

    return {
        "dry_run": dry_run,
        "discovered_count": len(md_files),
        "items": planned,
    }
