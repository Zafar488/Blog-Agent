from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.security import encrypt_credential
from app.database.session import get_db
from app.models.content import Article
from app.models.publishing import ContentCalendarItem, PublishingConnection, PublishingJob
from app.models.user import Profile
from app.services.rbac import get_current_user, require_workspace_member

router = APIRouter(prefix="/api/v1/workspaces/{workspace_id}", tags=["publishing"])


class CalendarCreateRequest(BaseModel):
    title: str = Field(min_length=2, max_length=300)
    article_id: Optional[str] = None
    scheduled_at: datetime
    timezone: str = "UTC"
    campaign: Optional[str] = None


class ConnectionCreateRequest(BaseModel):
    provider: str = Field(pattern="^(wordpress|ghost|webflow|shopify)$")
    name: str = Field(min_length=2, max_length=120)
    base_url: str = Field(min_length=8, max_length=1024)
    api_token: str = Field(min_length=4)


class PublishArticleRequest(BaseModel):
    article_id: str
    connection_id: str
    idempotency_key: Optional[str] = None
    approved: bool = False


@router.post("/calendar", status_code=status.HTTP_201_CREATED)
def create_calendar_item(
    workspace_id: str,
    payload: CalendarCreateRequest,
    user: Profile = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_member(workspace_id, user, db, min_role="writer")
    item = ContentCalendarItem(
        workspace_id=workspace_id,
        article_id=payload.article_id,
        title=payload.title,
        scheduled_at=payload.scheduled_at,
        timezone=payload.timezone,
        campaign=payload.campaign,
    )
    db.add(item)
    db.commit()
    return {"id": item.id, "title": item.title, "scheduled_at": item.scheduled_at, "timezone": item.timezone}


@router.get("/calendar")
def list_calendar_items(
    workspace_id: str,
    user: Profile = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_member(workspace_id, user, db, min_role="viewer")
    items = (
        db.query(ContentCalendarItem)
        .filter(ContentCalendarItem.workspace_id == workspace_id)
        .order_by(ContentCalendarItem.scheduled_at.asc())
        .all()
    )
    return [
        {
            "id": i.id,
            "title": i.title,
            "article_id": i.article_id,
            "scheduled_at": i.scheduled_at,
            "timezone": i.timezone,
            "status": i.status,
            "campaign": i.campaign,
        }
        for i in items
    ]


@router.post("/publishing/connections", status_code=status.HTTP_201_CREATED)
def create_publishing_connection(
    workspace_id: str,
    payload: ConnectionCreateRequest,
    user: Profile = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_member(workspace_id, user, db, min_role="admin")
    conn = PublishingConnection(
        workspace_id=workspace_id,
        provider=payload.provider,
        name=payload.name,
        base_url=payload.base_url.rstrip("/"),
        encrypted_credentials=encrypt_credential(payload.api_token),
        is_verified=False,
    )
    db.add(conn)
    db.commit()
    return {"id": conn.id, "provider": conn.provider, "name": conn.name, "base_url": conn.base_url}


@router.post("/publishing/publish", status_code=status.HTTP_202_ACCEPTED)
def publish_article(
    workspace_id: str,
    payload: PublishArticleRequest,
    user: Profile = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_member(workspace_id, user, db, min_role="editor")
    if not payload.approved:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Explicit publishing approval is required before external publication.",
        )

    idem = payload.idempotency_key or f"pub-{payload.article_id}-{payload.connection_id}"
    existing = db.query(PublishingJob).filter(PublishingJob.idempotency_key == idem).first()
    if existing:
        return {"id": existing.id, "status": existing.status, "deduplicated": True}

    art = db.query(Article).filter(Article.id == payload.article_id, Article.workspace_id == workspace_id).first()
    conn = (
        db.query(PublishingConnection)
        .filter(PublishingConnection.id == payload.connection_id, PublishingConnection.workspace_id == workspace_id)
        .first()
    )
    if not art or not conn:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Article or publishing connection not found")

    pjob = PublishingJob(
        workspace_id=workspace_id,
        article_id=art.id,
        connection_id=conn.id,
        idempotency_key=idem,
        status="queued_for_publish",
        approved_by_id=user.id,
        payload_json={"provider": conn.provider, "title": art.title},
    )
    db.add(pjob)
    db.commit()
    return {"id": pjob.id, "status": pjob.status, "deduplicated": False}
