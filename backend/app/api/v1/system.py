from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.user import Profile
from app.services.health_checks import collect_all_provider_statuses
from app.services.rbac import get_current_user

router = APIRouter(prefix="/api/v1/system", tags=["system"])


@router.get("/providers")
def get_provider_diagnostics(
    live: bool = False,
    _user: Profile = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Protected diagnostic endpoint returning sanitized provider statuses and latencies."""
    return {"providers": collect_all_provider_statuses(db, live_probe=live)}
