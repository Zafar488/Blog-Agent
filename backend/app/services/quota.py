from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.billing import Subscription, UsageRecord

PLAN_LIMITS: Dict[str, Dict[str, int]] = {
    "free": {"articles": 5, "research_credits": 20, "images": 10, "tokens": 200_000},
    "starter": {"articles": 30, "research_credits": 150, "images": 60, "tokens": 2_000_000},
    "professional": {"articles": 120, "research_credits": 600, "images": 300, "tokens": 10_000_000},
    "business": {"articles": 500, "research_credits": 2500, "images": 1200, "tokens": 50_000_000},
    "agency": {"articles": 2000, "research_credits": 10000, "images": 5000, "tokens": 200_000_000},
}


def current_period_key() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m")


def get_workspace_limits(db: Session, workspace_id: str) -> Dict[str, int]:
    sub = db.query(Subscription).filter(Subscription.workspace_id == workspace_id).first()
    tier = sub.plan_tier if sub else "free"
    defaults = dict(PLAN_LIMITS.get(tier, PLAN_LIMITS["free"]))
    if sub and sub.limits_json:
        for k, v in sub.limits_json.items():
            if isinstance(v, int):
                defaults[k] = v
    return defaults


def get_usage_for_period(db: Session, workspace_id: str, metric: str, period: str | None = None) -> int:
    pkey = period or current_period_key()
    total = (
        db.query(func.coalesce(func.sum(UsageRecord.quantity), 0))
        .filter(
            UsageRecord.workspace_id == workspace_id,
            UsageRecord.metric == metric,
            UsageRecord.period_key == pkey,
        )
        .scalar()
    )
    return int(total or 0)


def reserve_quota(
    db: Session,
    workspace_id: str,
    metric: str,
    quantity: int,
    job_id: str | None = None,
) -> UsageRecord:
    """Enforce and record quota usage atomically within the DB transaction."""
    limits = get_workspace_limits(db, workspace_id)
    limit = limits.get(metric)
    if limit is not None:
        used = get_usage_for_period(db, workspace_id, metric)
        if used + quantity > limit:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Monthly quota exceeded for '{metric}' ({used}/{limit}).",
            )
    rec = UsageRecord(
        workspace_id=workspace_id,
        metric=metric,
        quantity=quantity,
        period_key=current_period_key(),
        job_id=job_id,
    )
    db.add(rec)
    db.flush()
    return rec
