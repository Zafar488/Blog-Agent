from __future__ import annotations

import hashlib
import hmac
from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.session import get_db
from app.models.billing import ProviderCost, StripeWebhookEvent, Subscription
from app.models.content import Article
from app.models.user import Profile
from app.models.workflow import GenerationJob
from app.services.quota import current_period_key, get_usage_for_period, get_workspace_limits
from app.services.rbac import get_current_user, require_workspace_member

router = APIRouter(prefix="/api/v1", tags=["billing-analytics"])


@router.get("/workspaces/{workspace_id}/billing/summary")
def billing_summary(
    workspace_id: str,
    user: Profile = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_member(workspace_id, user, db, min_role="viewer")
    sub = db.query(Subscription).filter(Subscription.workspace_id == workspace_id).first()
    limits = get_workspace_limits(db, workspace_id)
    period = current_period_key()
    return {
        "plan_tier": sub.plan_tier if sub else "free",
        "status": sub.status if sub else "active",
        "period": period,
        "limits": limits,
        "usage": {
            "articles": get_usage_for_period(db, workspace_id, "articles", period),
            "research_credits": get_usage_for_period(db, workspace_id, "research_credits", period),
            "images": get_usage_for_period(db, workspace_id, "images", period),
            "tokens": get_usage_for_period(db, workspace_id, "tokens", period),
        },
    }


@router.get("/workspaces/{workspace_id}/analytics/summary")
def analytics_summary(
    workspace_id: str,
    user: Profile = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_member(workspace_id, user, db, min_role="viewer")
    total_articles = db.query(Article).filter(Article.workspace_id == workspace_id).count()
    approved_articles = (
        db.query(Article).filter(Article.workspace_id == workspace_id, Article.status == "approved").count()
    )
    published_articles = (
        db.query(Article).filter(Article.workspace_id == workspace_id, Article.status == "published").count()
    )
    total_jobs = db.query(GenerationJob).filter(GenerationJob.workspace_id == workspace_id).count()
    completed_jobs = (
        db.query(GenerationJob)
        .filter(GenerationJob.workspace_id == workspace_id, GenerationJob.status == "completed")
        .count()
    )
    total_cost = (
        db.query(func.coalesce(func.sum(GenerationJob.estimated_cost_usd), 0.0))
        .filter(GenerationJob.workspace_id == workspace_id)
        .scalar()
    )
    total_tokens = (
        db.query(func.coalesce(func.sum(GenerationJob.tokens_used), 0))
        .filter(GenerationJob.workspace_id == workspace_id)
        .scalar()
    )
    return {
        "articles_total": total_articles,
        "articles_approved": approved_articles,
        "articles_published": published_articles,
        "jobs_total": total_jobs,
        "jobs_completed": completed_jobs,
        "generation_success_rate": round(completed_jobs / total_jobs, 3) if total_jobs else None,
        "total_tokens": int(total_tokens or 0),
        "total_estimated_cost_usd": round(float(total_cost or 0.0), 4),
    }


@router.post("/webhooks/stripe")
async def stripe_webhook(
    request: Request,
    stripe_signature: str | None = Header(default=None, alias="Stripe-Signature"),
    db: Session = Depends(get_db),
):
    raw_body = await request.body()
    secret = get_settings().stripe_webhook_secret
    if secret:
        if not stripe_signature:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing Stripe-Signature")
        expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, stripe_signature):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid Stripe signature")

    payload = await request.json()
    event_id = str(payload.get("id") or "")
    event_type = str(payload.get("type") or "")
    if not event_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing event id")

    existing = db.query(StripeWebhookEvent).filter(StripeWebhookEvent.event_id == event_id).first()
    if existing:
        return {"received": True, "deduplicated": True}

    db.add(StripeWebhookEvent(event_id=event_id, event_type=event_type, processed=True))
    db.commit()
    return {"received": True, "deduplicated": False}
