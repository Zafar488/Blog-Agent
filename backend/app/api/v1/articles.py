from __future__ import annotations

import re
import secrets
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.content import Approval, Article, ArticleVersion
from app.models.user import Profile
from app.services.export import (
    export_docx_bytes,
    export_json_bytes,
    export_pdf_bytes,
    markdown_to_safe_html,
)
from app.services.rbac import get_current_user, require_workspace_member
from app.services.storage import IsolatedStorageService

router = APIRouter(prefix="/api/v1/workspaces/{workspace_id}/articles", tags=["articles"])

VALID_TRANSITIONS = {
    "draft": {"researching", "generating", "review_required", "archived"},
    "researching": {"generating", "failed", "draft"},
    "generating": {"review_required", "approved", "failed"},
    "review_required": {"approved", "draft", "archived"},
    "approved": {"scheduled", "published", "review_required", "archived"},
    "scheduled": {"published", "failed", "approved"},
    "published": {"archived", "review_required"},
    "failed": {"draft", "generating", "archived"},
    "archived": {"draft"},
}


class ArticleCreateRequest(BaseModel):
    title: str = Field(min_length=2, max_length=500)
    topic: str = Field(min_length=2)
    generation_mode: str = Field(default="standard", pattern="^(quick|standard|deep_research|custom)$")
    markdown_content: str = ""


class ArticleUpdateRequest(BaseModel):
    title: Optional[str] = None
    markdown_content: Optional[str] = None
    status: Optional[str] = None
    expected_lock_version: int = Field(ge=1)


def _slugify(title: str) -> str:
    s = re.sub(r"[^a-z0-9-]+", "-", title.lower().strip()).strip("-")
    return f"{s or 'article'}-{secrets.token_hex(3)}"


@router.post("", status_code=status.HTTP_201_CREATED)
def create_article(
    workspace_id: str,
    payload: ArticleCreateRequest,
    user: Profile = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_member(workspace_id, user, db, min_role="writer")
    art = Article(
        workspace_id=workspace_id,
        created_by_id=user.id,
        title=payload.title,
        slug=_slugify(payload.title),
        topic=payload.topic,
        generation_mode=payload.generation_mode,
        word_count=len(payload.markdown_content.split()),
    )
    db.add(art)
    db.flush()

    ver = ArticleVersion(
        workspace_id=workspace_id,
        article_id=art.id,
        version_number=1,
        markdown_content=payload.markdown_content,
        created_by_id=user.id,
    )
    db.add(ver)
    db.flush()
    art.current_version_id = ver.id
    db.commit()
    return {
        "id": art.id,
        "workspace_id": art.workspace_id,
        "title": art.title,
        "slug": art.slug,
        "status": art.status,
        "current_version_id": ver.id,
        "optimistic_lock_version": art.optimistic_lock_version,
    }


@router.get("")
def list_articles(
    workspace_id: str,
    status_filter: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
    user: Profile = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_member(workspace_id, user, db, min_role="viewer")
    q = db.query(Article).filter(Article.workspace_id == workspace_id)
    if status_filter:
        q = q.filter(Article.status == status_filter)
    items = q.order_by(Article.updated_at.desc()).offset(offset).limit(min(limit, 100)).all()
    return [
        {
            "id": a.id,
            "title": a.title,
            "slug": a.slug,
            "status": a.status,
            "generation_mode": a.generation_mode,
            "word_count": a.word_count,
            "quality_score": a.quality_score,
            "optimistic_lock_version": a.optimistic_lock_version,
            "updated_at": a.updated_at,
        }
        for a in items
    ]


@router.get("/{article_id}")
def get_article(
    workspace_id: str,
    article_id: str,
    user: Profile = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_member(workspace_id, user, db, min_role="viewer")
    art = db.query(Article).filter(Article.id == article_id, Article.workspace_id == workspace_id).first()
    if not art:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Article not found")
    ver = db.get(ArticleVersion, art.current_version_id) if art.current_version_id else None
    return {
        "id": art.id,
        "workspace_id": art.workspace_id,
        "title": art.title,
        "slug": art.slug,
        "topic": art.topic,
        "status": art.status,
        "word_count": art.word_count,
        "quality_score": art.quality_score,
        "optimistic_lock_version": art.optimistic_lock_version,
        "current_version_id": art.current_version_id,
        "markdown_content": ver.markdown_content if ver else "",
    }


@router.patch("/{article_id}")
def update_article(
    workspace_id: str,
    article_id: str,
    payload: ArticleUpdateRequest,
    user: Profile = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_member(workspace_id, user, db, min_role="writer")
    art = db.query(Article).filter(Article.id == article_id, Article.workspace_id == workspace_id).first()
    if not art:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Article not found")

    if payload.expected_lock_version != art.optimistic_lock_version:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Concurrent edit conflict: article was modified by another user or job.",
        )

    if payload.status and payload.status != art.status:
        allowed = VALID_TRANSITIONS.get(art.status, set())
        if payload.status not in allowed:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Invalid status transition from '{art.status}' to '{payload.status}'",
            )
        art.status = payload.status

    if payload.title:
        art.title = payload.title

    if payload.markdown_content is not None:
        latest_num = (
            db.query(ArticleVersion)
            .filter(ArticleVersion.article_id == art.id)
            .count()
        )
        ver = ArticleVersion(
            workspace_id=workspace_id,
            article_id=art.id,
            version_number=latest_num + 1,
            markdown_content=payload.markdown_content,
            created_by_id=user.id,
        )
        db.add(ver)
        db.flush()
        art.current_version_id = ver.id
        art.word_count = len(payload.markdown_content.split())

    art.optimistic_lock_version += 1
    db.commit()
    return {
        "id": art.id,
        "status": art.status,
        "optimistic_lock_version": art.optimistic_lock_version,
        "current_version_id": art.current_version_id,
    }


@router.get("/{article_id}/export/{fmt}")
def export_article(
    workspace_id: str,
    article_id: str,
    fmt: str,
    user: Profile = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_member(workspace_id, user, db, min_role="viewer")
    art = db.query(Article).filter(Article.id == article_id, Article.workspace_id == workspace_id).first()
    if not art:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Article not found")
    ver = db.get(ArticleVersion, art.current_version_id) if art.current_version_id else None
    md = ver.markdown_content if ver else ""
    ver_id = ver.id if ver else "v1"

    if fmt == "markdown":
        return Response(content=md.encode("utf-8"), media_type="text/markdown")
    if fmt == "html":
        return Response(content=markdown_to_safe_html(art.title, md).encode("utf-8"), media_type="text/html")
    if fmt == "pdf":
        return Response(content=export_pdf_bytes(art.title, md), media_type="application/pdf")
    if fmt == "docx":
        return Response(
            content=export_docx_bytes(art.title, md),
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )
    if fmt == "json":
        return Response(
            content=export_json_bytes({"id": art.id, "title": art.title, "slug": art.slug, "markdown": md}),
            media_type="application/json",
        )
    if fmt == "zip":
        data = IsolatedStorageService().build_article_zip(workspace_id, art.id, ver_id, art.slug, md)
        return Response(content=data, media_type="application/zip")
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unsupported export format: {fmt}")
